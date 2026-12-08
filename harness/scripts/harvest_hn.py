#!/usr/bin/env python3
"""Hacker News Algolia harvester for the Agent Harness Anecdata Arena (2025-2026).

Fetches HN comments & launch/comparison story trees covering 10 coding agent harnesses:
  claude-code, codex, antigravity, pi, opencode, cursor, windsurf, aider, cline, copilot

Outputs:
  - harness/evidence/hn_raw.jsonl        (cleaned candidate records with full provenance)
  - harness/evidence/_cand_shard_{1..4}.jsonl (when run with --make-shards)
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import html
import json
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import requests

HARNESS_ROOT = Path(__file__).resolve().parents[1]
RAW_OUT = HARNESS_ROOT / "evidence" / "hn_raw.jsonl"
ALGOLIA_SEARCH = "https://hn.algolia.com/api/v1/search_by_date"
ALGOLIA_SEARCH_REL = "https://hn.algolia.com/api/v1/search"
ALGOLIA_ITEM = "https://hn.algolia.com/api/v1/items/{item_id}"

# Launch-date Unix timestamps (UTC)
FEB_24_2025_TS = 1740355200  # 2025-02-24 (Claude Code launch)
APR_16_2025_TS = 1744761600  # 2025-04-16 (OpenAI Codex CLI launch)
MAY_01_2025_TS = 1746057600  # 2025-05-01 (OpenCode launch window)
NOV_01_2025_TS = 1761955200  # 2025-11-01 (Pi coding agent launch window)
NOV_18_2025_TS = 1763424000  # 2025-11-18 (Google Antigravity launch)
DEC_09_2026_TS = 1796860799  # 2026-12-09 upper bound

HARNESSES = [
    "claude-code",
    "codex",
    "antigravity",
    "pi",
    "opencode",
    "cursor",
    "windsurf",
    "aider",
    "cline",
    "copilot",
]

LAUNCH_TS = {
    "claude-code": FEB_24_2025_TS,
    "codex": APR_16_2025_TS,
    "antigravity": NOV_18_2025_TS,
    "pi": NOV_01_2025_TS,
    "opencode": MAY_01_2025_TS,
    "cursor": FEB_24_2025_TS,
    "windsurf": FEB_24_2025_TS,
    "aider": FEB_24_2025_TS,
    "cline": FEB_24_2025_TS,
    "copilot": FEB_24_2025_TS,
}

# Major HN discussion story IDs
STORY_IDS = [
    43163011,  # Claude 3.7 Sonnet and Claude Code
    43708025,  # OpenAI Codex CLI
    45967814,  # Google Antigravity
    46048996,  # Google Antigravity exfiltrates data
    46250332,  # OpenAI skills in Codex CLI
    47444748,  # Anthropic takes legal action against OpenCode
    47460525,  # OpenCode – Open source AI coding agent
    48222529,  # Google's Antigravity bait and switch
    48883275,  # Claude Code sends 33k tokens; OpenCode sends 7k
    50060694,  # Codex CLI background daemon
    50094994,  # OpenCode 2.0
    50133401,  # OpenCode Hacked
    50686688,  # Google Antigravity ACP 4x quota
    50795509,  # Show HN: The Reset Wars (Codex, Antigravity, Claude Code)
]

# Pairwise and comparative Algolia queries: (query, min_ts, max_pages)
SEARCH_SPECS: list[tuple[str, int, int]] = [
    # Core Claude Code / Codex / Cursor / OpenCode / Pi / Antigravity pairs
    ('"Claude Code" "Codex" "prefer"', APR_16_2025_TS, 3),
    ('"Claude Code" "Codex" "switched"', APR_16_2025_TS, 3),
    ('"Claude Code" "Codex" "better"', APR_16_2025_TS, 3),
    ('"Claude Code" "Cursor" "switched"', FEB_24_2025_TS, 3),
    ('"Claude Code" "Cursor" "prefer"', FEB_24_2025_TS, 3),
    ('"Claude Code" "opencode" "prefer"', MAY_01_2025_TS, 3),
    ('"Claude Code" "opencode" "switched"', MAY_01_2025_TS, 3),
    ('"Claude Code" "opencode" "better"', MAY_01_2025_TS, 3),
    # Pi coding agent queries (high priority so Pi has rich genuine coverage!)
    ('"pi" "opencode"', NOV_01_2025_TS, 5),
    ('"pi" "Claude Code"', NOV_01_2025_TS, 5),
    ('"pi" "Codex"', NOV_01_2025_TS, 4),
    ('"pi" "aider"', NOV_01_2025_TS, 3),
    ('"pi" "cursor" "agent"', NOV_01_2025_TS, 3),
    ('"pi-coding-agent"', NOV_01_2025_TS, 3),
    ('"mariozechner" "pi"', NOV_01_2025_TS, 3),
    ('"pi" "Antigravity"', NOV_18_2025_TS, 3),
    # Antigravity queries
    ('"Antigravity" "Claude Code"', NOV_18_2025_TS, 4),
    ('"Antigravity" "Cursor"', NOV_18_2025_TS, 4),
    ('"Antigravity" "Codex"', NOV_18_2025_TS, 4),
    ('"Antigravity" "opencode"', NOV_18_2025_TS, 3),
    ('"Antigravity" "Windsurf"', NOV_18_2025_TS, 3),
    ('"Antigravity" "Copilot"', NOV_18_2025_TS, 3),
    ('"Antigravity" "Cline"', NOV_18_2025_TS, 3),
    ('"Antigravity" "Aider"', NOV_18_2025_TS, 3),
    # Aider / Cline / Windsurf / Copilot pairs across 2025-2026
    ('"Aider" "Claude Code"', FEB_24_2025_TS, 4),
    ('"Aider" "Cursor"', FEB_24_2025_TS, 4),
    ('"Aider" "Cline"', FEB_24_2025_TS, 3),
    ('"Aider" "Codex"', APR_16_2025_TS, 3),
    ('"Aider" "opencode"', MAY_01_2025_TS, 3),
    ('"Aider" "Windsurf"', FEB_24_2025_TS, 3),
    ('"Cline" "Cursor"', FEB_24_2025_TS, 4),
    ('"Cline" "Claude Code"', FEB_24_2025_TS, 4),
    ('"Cline" "Windsurf"', FEB_24_2025_TS, 3),
    ('"Cline" "Codex"', APR_16_2025_TS, 3),
    ('"Cline" "opencode"', MAY_01_2025_TS, 3),
    ('"Cline" "Copilot"', FEB_24_2025_TS, 3),
    ('"Windsurf" "Cursor" "better"', FEB_24_2025_TS, 3),
    ('"Windsurf" "Cursor" "switched"', FEB_24_2025_TS, 3),
    ('"Windsurf" "Claude Code"', FEB_24_2025_TS, 4),
    ('"Windsurf" "Codex"', APR_16_2025_TS, 3),
    ('"Windsurf" "Copilot"', FEB_24_2025_TS, 3),
    ('"Copilot" "Cursor" "switched"', FEB_24_2025_TS, 3),
    ('"Copilot" "Cursor" "better"', FEB_24_2025_TS, 3),
    ('"Copilot" "Claude Code" "prefer"', FEB_24_2025_TS, 3),
    ('"Copilot" "Claude Code" "switched"', FEB_24_2025_TS, 3),
    ('"Copilot" "Codex"', APR_16_2025_TS, 3),
    ('"Copilot" "opencode"', MAY_01_2025_TS, 3),
    ('"Codex" "Cursor" "prefer"', APR_16_2025_TS, 3),
    ('"Codex" "Cursor" "switched"', APR_16_2025_TS, 3),
    ('"Codex" "opencode"', MAY_01_2025_TS, 4),
    ('"Cursor" "opencode"', MAY_01_2025_TS, 4),
    # Same-model / BYOK bridge queries (crucial for model-preference de-confounding!)
    ('"same model" "Claude Code" "Cursor"', FEB_24_2025_TS, 2),
    ('"same model" "Claude Code" "opencode"', MAY_01_2025_TS, 2),
    ('"same model" "Claude Code" "Aider"', FEB_24_2025_TS, 2),
    ('"same model" "Claude Code" "Cline"', FEB_24_2025_TS, 2),
    ('"harness" "Claude Code" "Codex"', APR_16_2025_TS, 3),
    ('"harness" "Claude Code" "opencode"', MAY_01_2025_TS, 3),
    ('"harness" "pi" "Claude Code"', NOV_01_2025_TS, 3),
    ('"harness" "Cursor" "Claude Code"', FEB_24_2025_TS, 3),
    ('"Opus" "Cursor" "Claude Code"', FEB_24_2025_TS, 3),
    ('"Sonnet" "Cursor" "Claude Code"', FEB_24_2025_TS, 3),
    ('"Opus" "opencode" "Claude Code"', MAY_01_2025_TS, 3),
]

AGENT_CTX_RE = re.compile(
    r"\b(claude\s+code|codex|antigravity|opencode|cursor|windsurf|aider|cline|"
    r"copilot|agent|harness|coding\s+agent|cli|tui|ide|llm|opus|sonnet|gpt|gemini|"
    r"anthropic|openai|deepmind|prompt|context\s+window|mcp|subagent|token|tokens)\b",
    re.I,
)
NON_PI_AGENT_RE = re.compile(
    r"\b(raspberry\s+pi|rpi|orange\s+pi|banana\s+pi|pi-?hole|pi\s+zero|pi\s*[345]|"
    r"pi\s+day|math\.pi|3\.14|pi\s+network|pi\s+wallet|inflection\s+pi|pi\.ai)\b",
    re.I,
)
NON_AGY_RE = re.compile(r"\b(import\s+antigravity|xkcd|anti-gravity\s+propulsion|ufo)\b", re.I)
NON_CODEX_RE = re.compile(r"\b(warhammer|medieval|manuscript|vaticanus|sinaiticus|davinci|code-davinci)\b", re.I)
NON_CURSOR_RE = re.compile(r"\b(mouse\s+cursor|blink(?:ing)?\s+cursor|sql\s+cursor|database\s+cursor|postgres\s+cursor|text\s+cursor)\b", re.I)
NON_WINDSURF_RE = re.compile(r"\b(windsurfing|kitesurf|surfboard|sail)\b", re.I)
NON_CLINE_RE = re.compile(r"\b(patsy\s+cline|ernest\s+cline|ready\s+player)\b", re.I)
NON_COPILOT_RE = re.compile(r"\b(flight|cockpit|pilot\s+and\s+co-?pilot|airline|boeing|airbus)\b", re.I)

COMPARATIVE_RE = re.compile(
    r"\b(prefer|preferred|prefers|better\s+than|worse\s+than|switched\s+(?:from|to)|"
    r"moved\s+(?:from|to)|migrated\s+(?:from|to)|went\s+back\s+to|back\s+to|"
    r"beats|outperforms|superior|inferior|over\s+|instead\s+of|rather\s+than|"
    r"compared\s+to|versus|\bvs\.?\b|dropped|replaced|ditched|abandoned|"
    r"far\s+ahead|miles\s+ahead|much\s+(?:better|faster|cleaner|nicer|simpler|worse)|"
    r"more\s+(?:reliable|productive|flexible|extensible)|less\s+bloated|blows\s+.*away|"
    r"on\s+par|tie|about\s+equal|both\s+are\s+good|use\s+.*for\s+.*and\s+.*for)\b",
    re.I,
)


def clean_hn_html(raw_html: str | None) -> str:
    if not raw_html:
        return ""
    s = raw_html
    s = re.sub(r"<p\s*/?>", "\n\n", s, flags=re.I)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"</?pre>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)
    return s.replace("\r\n", "\n").replace("\r", "\n").strip()


def ts_to_iso(ts: int) -> str:
    return datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def detect_harnesses(text: str, full_ctx: str, created_i: int) -> list[str]:
    found: set[str] = set()
    has_ctx = bool(AGENT_CTX_RE.search(full_ctx))

    # 1. claude-code
    if created_i >= LAUNCH_TS["claude-code"]:
        if re.search(r"\b(claude\s+code|claude-code)\b", text, re.I):
            found.add("claude-code")

    # 2. codex
    if created_i >= LAUNCH_TS["codex"]:
        if re.search(r"\b(codex\s+cli|openai\s+codex|codex)\b", text, re.I):
            if has_ctx and not NON_CODEX_RE.search(text):
                found.add("codex")

    # 3. antigravity
    if created_i >= LAUNCH_TS["antigravity"]:
        if re.search(r"\b(antigravity|anti-gravity)\b", text, re.I):
            if has_ctx and not NON_AGY_RE.search(text):
                found.add("antigravity")

    # 4. pi (strict!)
    if created_i >= LAUNCH_TS["pi"]:
        if re.search(r"\b(pi-coding-agent|pi-mono|mario\s+zechner|badlogic)\b", text, re.I) and re.search(r"\bpi\b", text, re.I):
            found.add("pi")
        elif re.search(r"\bpi\b", text, re.I) and not NON_PI_AGENT_RE.search(text):
            # Require co-occurrence with coding-harness peers directly in comment text
            if re.search(r"\b(opencode|claude\s+code|codex|aider|cline|antigravity|cursor|harness|coding\s+agent|tui|cli)\b", text, re.I):
                found.add("pi")

    # 5. opencode
    if created_i >= LAUNCH_TS["opencode"]:
        if re.search(r"\b(opencode|open\s+code|opecode)\b", text, re.I):
            if has_ctx:
                found.add("opencode")

    # 6. cursor
    if created_i >= LAUNCH_TS["cursor"]:
        if re.search(r"\bcursor\b", text, re.I):
            if has_ctx and not NON_CURSOR_RE.search(text):
                found.add("cursor")

    # 7. windsurf
    if created_i >= LAUNCH_TS["windsurf"]:
        if re.search(r"\bwindsurf\b", text, re.I):
            if has_ctx and not NON_WINDSURF_RE.search(text):
                found.add("windsurf")

    # 8. aider
    if created_i >= LAUNCH_TS["aider"]:
        if re.search(r"\baider\b", text, re.I):
            if has_ctx:
                found.add("aider")

    # 9. cline
    if created_i >= LAUNCH_TS["cline"]:
        if re.search(r"\bcline\b", text, re.I):
            if has_ctx and not NON_CLINE_RE.search(text):
                found.add("cline")

    # 10. copilot
    if created_i >= LAUNCH_TS["copilot"]:
        if re.search(r"\b(github\s+copilot|copilot)\b", text, re.I):
            if has_ctx and not NON_COPILOT_RE.search(text):
                found.add("copilot")

    return sorted(found)


def fetch_json_with_retry(session: requests.Session, url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    for attempt in range(5):
        try:
            resp = session.get(url, params=params, timeout=25)
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code in (429, 500, 502, 503, 504):
                time.sleep(1.5 * (attempt + 1))
                continue
            resp.raise_for_status()
        except Exception as exc:
            if attempt == 4:
                print(f"[WARN] Failed {url} params={params}: {exc}", file=sys.stderr)
                return {}
            time.sleep(1.5 * (attempt + 1))
    return {}


def run_search(spec: tuple[str, int, int]) -> tuple[str, list[dict[str, Any]]]:
    query, min_ts, max_pages = spec
    session = requests.Session()
    session.headers.update({"User-Agent": "anecdata-arena-harness-harvester/1.0"})
    hits: list[dict[str, Any]] = []
    nf = f"created_at_i>={min_ts},created_at_i<={DEC_09_2026_TS}"
    for page in range(max_pages):
        data = fetch_json_with_retry(
            session,
            ALGOLIA_SEARCH,
            params={"query": query, "tags": "comment", "numericFilters": nf, "hitsPerPage": 100, "page": page},
        )
        page_hits = data.get("hits") or []
        hits.extend(page_hits)
        if page + 1 >= (data.get("nbPages") or 0) or not page_hits:
            break
    return query, hits


def fetch_tree(story_id: int) -> tuple[int, dict[str, Any]]:
    session = requests.Session()
    session.headers.update({"User-Agent": "anecdata-arena-harness-harvester/1.0"})
    return story_id, fetch_json_with_retry(session, ALGOLIA_ITEM.format(item_id=story_id))


def flatten_tree(
    node: dict[str, Any],
    story_id: int,
    story_title: str,
    parent_text: str | None = None,
    out: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    if out is None:
        out = []
    node_id = node.get("id")
    node_type = node.get("type")
    created_i = node.get("created_at_i") or 0
    author = node.get("author")
    raw_html = node.get("text") or ""
    text = clean_hn_html(raw_html)
    if node_type == "comment" and author and text and FEB_24_2025_TS <= created_i <= DEC_09_2026_TS:
        out.append(
            {
                "objectID": str(node_id),
                "item_type": "comment",
                "story_id": story_id,
                "story_title": story_title,
                "parent_id": node.get("parent_id"),
                "parent_text": parent_text[:400] if parent_text else None,
                "author": author,
                "created_at": node.get("created_at") or ts_to_iso(created_i),
                "created_at_i": created_i,
                "url": f"https://news.ycombinator.com/item?id={node_id}",
                "text": text,
                "source": "story_tree",
                "matched_queries": [f"tree:{story_id}"],
            }
        )
    next_parent = text if node_type == "comment" and text else story_title
    for child in node.get("children") or []:
        flatten_tree(child, story_id, story_title, next_parent, out)
    return out


def make_balanced_shards(candidates: list[dict[str, Any]], n_shards: int = 4, target_total: int = 1000) -> None:
    """Select balanced, highest-signal comparative candidates across all 45 pairs and split into shards."""
    scored: list[tuple[float, dict[str, Any]]] = []
    pair_buckets: dict[tuple[str, str], list[tuple[float, dict[str, Any]]]] = defaultdict(list)

    for rec in candidates:
        det = rec["detected_self"]
        if len(det) < 2:
            continue
        txt = rec["text"]
        # Filter obvious hiring posts or Show HN self-ads
        if re.search(r"\b(remote:\s*yes|willing\s+to\s+relocate|visa\s+sponsorship|we\s+are\s+hiring|apply\s+at)\b", txt, re.I):
            continue
        if len(txt) < 60 or len(txt) > 3500:
            continue
        comp_hits = len(COMPARATIVE_RE.findall(txt))
        if comp_hits == 0:
            continue
        # Boost rare harnesses (pi, antigravity, aider, cline, windsurf, copilot) and same-model cues
        score = min(comp_hits, 4) * 2.0
        if re.search(r"\b(same\s+model|opus|sonnet|gpt-?6|gpt-?5|gemini|neon|astra|harness|byok)\b", txt, re.I):
            score += 2.0
        if "pi" in det or "antigravity" in det:
            score += 3.0
        if 120 <= len(txt) <= 1200:
            score += 1.0
        scored.append((score, rec))
        for i in range(len(det)):
            for j in range(i + 1, len(det)):
                pair_buckets[(det[i], det[j])].append((score, rec))

    # Round-robin across all pairs (rarest pairs first) to maximize 45-pair connectivity!
    selected_ids: set[str] = set()
    selected: list[dict[str, Any]] = []
    sorted_pairs = sorted(pair_buckets.keys(), key=lambda p: len(pair_buckets[p]))
    for p in sorted_pairs:
        pair_buckets[p].sort(key=lambda x: (-x[0], -x[1]["created_at_i"]))

    # Pass 1: take up to 24 per pair (rarest pairs first)
    for cap in (12, 24, 40):
        for p in sorted_pairs:
            taken = 0
            for _, rec in pair_buckets[p]:
                if len(selected) >= target_total:
                    break
                oid = rec["objectID"]
                if oid in selected_ids:
                    continue
                selected_ids.add(oid)
                selected.append(rec)
                taken += 1
                if taken >= cap:
                    break

    # Distribute round-robin across n_shards so each shard has balanced pairs & eras
    selected.sort(key=lambda r: (tuple(r["detected_self"]), r["created_at_i"]))
    shards: list[list[dict[str, Any]]] = [[] for _ in range(n_shards)]
    for idx, rec in enumerate(selected):
        shards[idx % n_shards].append(rec)

    shard_dir = HARNESS_ROOT / "evidence"
    for s_idx, items in enumerate(shards, start=1):
        out_p = shard_dir / f"_cand_shard_{s_idx}.jsonl"
        with out_p.open("w", encoding="utf-8") as fh:
            for r in items:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"  wrote {out_p.name}: {len(items)} candidates")

    ent_counts = Counter()
    for r in selected:
        for h in r["detected_self"]:
            ent_counts[h] += 1
    print(f"Selected {len(selected)} balanced comparative candidates across {len(pair_buckets)} pairs:")
    for h in HARNESSES:
        print(f"  {h:14s}: {ent_counts[h]}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Harvest HN Agent Harness comparisons via Algolia.")
    parser.add_argument("--make-shards", action="store_true", help="Also emit 4 balanced candidate shards for curation.")
    parser.add_argument("--target-cands", type=int, default=960, help="Total candidates across shards.")
    args = parser.parse_args()

    RAW_OUT.parent.mkdir(parents=True, exist_ok=True)
    records: dict[str, dict[str, Any]] = {}

    print(f"Fetching {len(STORY_IDS)} HN harness story trees...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for sid, tree in ex.map(fetch_tree, STORY_IDS):
            if not tree:
                continue
            stitle = clean_hn_html(tree.get("title") or "")
            items = flatten_tree(tree, sid, stitle)
            for it in items:
                oid = it["objectID"]
                if oid not in records:
                    records[oid] = it
            print(f"  tree {sid}: {len(items):4d} comments | {stitle[:55]}")

    print(f"Running {len(SEARCH_SPECS)} Algolia search_by_date queries...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for label, hits in ex.map(run_search, SEARCH_SPECS):
            added = 0
            for h in hits:
                oid = str(h.get("objectID") or "")
                if not oid:
                    continue
                created_i = h.get("created_at_i") or 0
                if not (FEB_24_2025_TS <= created_i <= DEC_09_2026_TS):
                    continue
                author = h.get("author")
                raw_html = h.get("comment_text") or ""
                text = clean_hn_html(raw_html)
                if not author or not text:
                    continue
                stitle = clean_hn_html(h.get("story_title") or "")
                if oid in records:
                    if label not in records[oid]["matched_queries"]:
                        records[oid]["matched_queries"].append(label)
                else:
                    records[oid] = {
                        "objectID": oid,
                        "item_type": "comment",
                        "story_id": h.get("story_id"),
                        "story_title": stitle,
                        "parent_id": h.get("parent_id"),
                        "parent_text": None,
                        "author": author,
                        "created_at": h.get("created_at") or ts_to_iso(created_i),
                        "created_at_i": created_i,
                        "url": f"https://news.ycombinator.com/item?id={oid}",
                        "text": text,
                        "source": "search",
                        "matched_queries": [label],
                    }
                    added += 1
            print(f"  query {label:40s}: {len(hits):4d} hits ({added:4d} new)")

    candidates: list[dict[str, Any]] = []
    pair_counts = Counter()
    ent_counts = Counter()
    for rec in sorted(records.values(), key=lambda r: (r["created_at_i"], r["objectID"])):
        full_ctx = f"{rec.get('story_title') or ''}\n{rec.get('parent_text') or ''}\n{rec['text']}"
        det_self = detect_harnesses(rec["text"], full_ctx, rec["created_at_i"])
        if len(det_self) < 2:
            continue
        rec["detected_self"] = det_self
        candidates.append(rec)
        for h in det_self:
            ent_counts[h] += 1
        for i in range(len(det_self)):
            for j in range(i + 1, len(det_self)):
                pair_counts[(det_self[i], det_self[j])] += 1

    with RAW_OUT.open("w", encoding="utf-8") as fh:
        for rec in candidates:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"\nTotal unique fetched comments: {len(records)}")
    print(f"Saved multi-harness raw candidates to {RAW_OUT}: {len(candidates)} ({len(pair_counts)}/45 pairs)")
    for h in HARNESSES:
        print(f"  {h:14s}: {ent_counts[h]}")

    if args.make_shards:
        make_balanced_shards(candidates, n_shards=4, target_total=args.target_cands)


if __name__ == "__main__":
    main()
