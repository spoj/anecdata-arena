#!/usr/bin/env python3
"""Hacker News Algolia harvester for the Personal Agents Anecdata Arena (2026).

Fetches HN comments & launch/comparison story trees covering 7 personal/always-on agents:
  dots, duet, grokbot, muse, openclaw, hermes, claude-code

Outputs:
  - personal/evidence/hn_raw.jsonl        (cleaned candidate records with full provenance)
  - personal/evidence/_cand_shard_{1..4}.jsonl (when run with --make-shards)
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

PERSONAL_ROOT = Path(__file__).resolve().parents[1]
RAW_OUT = PERSONAL_ROOT / "evidence" / "hn_raw.jsonl"
ALGOLIA_SEARCH = "https://hn.algolia.com/api/v1/search_by_date"
ALGOLIA_SEARCH_REL = "https://hn.algolia.com/api/v1/search"
ALGOLIA_ITEM = "https://hn.algolia.com/api/v1/items/{item_id}"

# Launch-date Unix timestamps (UTC)
JAN_01_2026_TS = 1767225600  # 2026-01-01 (personal-agent era floor for Claude Code DIY)
JAN_25_2026_TS = 1769299200  # 2026-01-25 (OpenClaw / Clawdbot launch window)
FEB_25_2026_TS = 1771977600  # 2026-02-25 (Nous Research Hermes Agent initial launch)
AUG_11_2026_TS = 1786406400  # 2026-08-11 (xAI Grok Bot launch)
SEP_08_2026_TS = 1788825600  # 2026-09-08 (Meta Muse launch)
SEP_29_2026_TS = 1790640000  # 2026-09-29 (OpenAI Dots DevDay launch)
OCT_21_2026_TS = 1792540800  # 2026-10-21 (Anthropic Claude Duet preview launch)
DEC_12_2026_TS = 1797120000  # 2026-12-12 upper bound

CONTENDERS = [
    "dots",
    "duet",
    "grokbot",
    "muse",
    "openclaw",
    "hermes",
    "claude-code",
]

LAUNCH_TS = {
    "claude-code": JAN_01_2026_TS,
    "openclaw": JAN_25_2026_TS,
    "hermes": FEB_25_2026_TS,
    "grokbot": AUG_11_2026_TS,
    "muse": SEP_08_2026_TS,
    "dots": SEP_29_2026_TS,
    "duet": OCT_21_2026_TS,
}

# Major HN discussion story IDs -> optional implicit single-product subject
STORY_SUBJECTS: dict[int, str | None] = {
    # Claude Duet
    50186037: "duet",       # Claude Duet (539c)
    50292727: "duet",       # Claude Duet is the first personal-assistant-type harness that feels useful (143c)
    50841937: "duet",       # Claude Duet exits research preview, available in 150 countries
    # OpenAI Dots
    49896604: "dots",       # Dots: Always-on agents (647c)
    50768834: "dots",       # My OpenAI Dot made a discovery without me asking (439c)
    # Meta Muse
    49615537: "muse",       # Muse - Meta's personal AI agent (742c)
    49977588: "muse",       # Meta's Muse is an adorable privacy and security dumpster fire (290c)
    49946526: "muse",       # What Meta got right with Muse (222c)
    50174687: "muse",       # Muse exposes users' personal and business secrets (180c)
    49802871: "muse",       # I asked Meta's Muse for its filesystem and it sent me 6.8GB (172c)
    49789982: "muse",       # Amazon blocks Meta's new Muse AI agent (162c)
    49929970: "muse",       # Meta's Muse is fantastic for web scraping (74c)
    49893709: "muse",       # Meta's new Muse AI agent blatantly ignores users permissions (43c)
    # Grok Bot
    49261514: "grokbot",    # Grok Bot (334c)
    50033517: "grokbot",    # My personal AI agent posted my bank details on company Slack (70c)
    50169169: "grokbot",    # Whoops: Grok Bot Spills Tech CEO's Bank Data in Public Slack (15c)
    # Hermes Agent
    48419000: "hermes",     # Hermes Agent - Open-source AI agent with persistent memory (42c)
    # OpenClaw (Clawdbot / Moltbot / OpenClaw)
    46760237: "openclaw",   # Clawdbot - open source personal AI assistant (261c)
    46820783: "openclaw",   # OpenClaw - Moltbot Renamed Again (382c)
    46838946: "openclaw",   # Ask HN: Any real OpenClaw users? What's your experience? (189c)
    46872465: "openclaw",   # A sane but bull case on Clawdbot / OpenClaw (481c)
    46893970: "openclaw",   # OpenClaw is what Apple intelligence should have been (417c)
    46931805: "openclaw",   # OpenClaw is changing my life (513c)
    47129647: "openclaw",   # You are not supposed to install OpenClaw on your personal computer (184c)
    47479962: "openclaw",   # OpenClaw is a security nightmare dressed up as a daydream (297c)
    47633396: "openclaw",   # Tell HN: Anthropic no longer allowing Claude Code subscriptions to use OpenClaw (827c)
    47721955: "openclaw",   # OpenClaw's memory is unreliable (177c)
    47783940: "openclaw",   # Ask HN: Who is using OpenClaw? (383c)
    47831437: "openclaw",   # OpenClaw isn't fooling me. I remember MS-DOS (333c)
    47844269: "openclaw",   # Anthropic says OpenClaw-style Claude CLI usage is allowed again (293c)
    48586005: "openclaw",   # Migrate from OpenClaw (105c)
    49505310: "openclaw",   # OpenClaw 2.0, Accidentally (175c)
    # Cross-cutting / multi-product threads
    50366117: None,         # Ask HN: What's your current AI agentic setup? (718c)
    46850205: None,         # Show HN: NanoClaw (224c)
    50031614: None,         # Talorys - self-hosted personal AI agent (155c)
}

# Comprehensive pairwise Algolia queries across all 21 pairs of the 7 contenders
SEARCH_SPECS: list[tuple[str, int, int]] = [
    # Duet pairs (highest priority since Duet is newest)
    ('"duet" "dots"', OCT_21_2026_TS, 4),
    ('"duet" "dot"', OCT_21_2026_TS, 4),
    ('"duet" "muse"', OCT_21_2026_TS, 4),
    ('"duet" "grokbot"', OCT_21_2026_TS, 3),
    ('"duet" "grok bot"', OCT_21_2026_TS, 3),
    ('"duet" "openclaw"', OCT_21_2026_TS, 3),
    ('"duet" "hermes"', OCT_21_2026_TS, 3),
    ('"duet" "claude code"', OCT_21_2026_TS, 3),
    ('"duet" "claude"', OCT_21_2026_TS, 4),
    ('"duet" "grok"', OCT_21_2026_TS, 3),
    ('"claude duet"', OCT_21_2026_TS, 4),
    # Dots pairs (both plural 'dots' and singular 'dot')
    ('"dots" "muse"', SEP_29_2026_TS, 5),
    ('"dot" "muse"', SEP_29_2026_TS, 4),
    ('"dot" "muse" "openai"', SEP_29_2026_TS, 4),
    ('"dots" "grokbot"', SEP_29_2026_TS, 4),
    ('"dots" "grok bot"', SEP_29_2026_TS, 4),
    ('"dots" "grok"', SEP_29_2026_TS, 4),
    ('"dot" "grokbot"', SEP_29_2026_TS, 4),
    ('"dot" "grok bot"', SEP_29_2026_TS, 4),
    ('"dots" "openclaw"', SEP_29_2026_TS, 4),
    ('"dot" "openclaw"', SEP_29_2026_TS, 3),
    ('"dot" "openclaw" "openai"', SEP_29_2026_TS, 3),
    ('"dots" "hermes"', SEP_29_2026_TS, 4),
    ('"dot" "hermes"', SEP_29_2026_TS, 3),
    ('"dot" "hermes" "openai"', SEP_29_2026_TS, 3),
    ('"dots" "claude code"', SEP_29_2026_TS, 4),
    ('"dot" "claude code"', SEP_29_2026_TS, 4),
    ('"openai dots"', SEP_29_2026_TS, 4),
    ('"openai dot"', SEP_29_2026_TS, 4),
    ('"chatgpt dot"', SEP_29_2026_TS, 3),
    ('"chatgpt dots"', SEP_29_2026_TS, 3),
    # Grok Bot pairs
    ('"grokbot" "muse"', SEP_08_2026_TS, 4),
    ('"grok bot" "muse"', SEP_08_2026_TS, 4),
    ('"muse" "grok"', SEP_08_2026_TS, 4),
    ('"grokbot" "openclaw"', AUG_11_2026_TS, 4),
    ('"grok bot" "openclaw"', AUG_11_2026_TS, 4),
    ('"grokbot" "hermes"', AUG_11_2026_TS, 4),
    ('"grok bot" "hermes"', AUG_11_2026_TS, 4),
    ('"grokbot" "claude code"', AUG_11_2026_TS, 4),
    ('"grok bot" "claude code"', AUG_11_2026_TS, 4),
    ('"grokbot"', AUG_11_2026_TS, 4),
    ('"grok bot"', AUG_11_2026_TS, 5),
    # Muse pairs
    ('"muse" "openclaw"', SEP_08_2026_TS, 5),
    ('"muse" "hermes"', SEP_08_2026_TS, 4),
    ('"muse" "claude code"', SEP_08_2026_TS, 4),
    ('"meta muse" "better"', SEP_08_2026_TS, 3),
    ('"meta muse" "switched"', SEP_08_2026_TS, 3),
    # Hermes & OpenClaw & Claude Code pairs
    ('"hermes" "openclaw"', FEB_25_2026_TS, 6),
    ('"hermes" "clawdbot"', FEB_25_2026_TS, 3),
    ('"hermes" "claude code"', FEB_25_2026_TS, 5),
    ('"hermes agent" "claude code"', FEB_25_2026_TS, 4),
    ('"hermes" "switched" "openclaw"', FEB_25_2026_TS, 3),
    ('"hermes" "prefer" "openclaw"', FEB_25_2026_TS, 3),
    ('"openclaw" "claude code" "prefer"', JAN_25_2026_TS, 4),
    ('"openclaw" "claude code" "switched"', JAN_25_2026_TS, 4),
    ('"openclaw" "claude code" "better"', JAN_25_2026_TS, 4),
    ('"openclaw" "claude code" "instead"', JAN_25_2026_TS, 4),
    ('"openclaw" "claude code" "cron"', JAN_25_2026_TS, 3),
    ('"openclaw" "claude code" "telegram"', JAN_25_2026_TS, 3),
    ('"openclaw" "claude code" "personal"', JAN_25_2026_TS, 3),
    ('"openclaw" "claude code" "mac mini"', JAN_25_2026_TS, 2),
    ('"openclaw" "claude code" "vps"', JAN_25_2026_TS, 2),
    ('"openclaw" "claude code" "vs"', JAN_25_2026_TS, 3),
    ('"clawdbot" "claude code"', JAN_25_2026_TS, 4),
]

REL_SEARCH_SPECS: list[tuple[str, int, int]] = [
    ("duet", OCT_21_2026_TS, 6),
    ("openai dot", SEP_29_2026_TS, 5),
    ("meta muse", SEP_08_2026_TS, 6),
    ("grok bot", AUG_11_2026_TS, 6),
    ("hermes agent", FEB_25_2026_TS, 6),
]

PERSONAL_CTX_RE = re.compile(
    r"\b(openclaw|clawdbot|moltbot|hermes|grok\s*bot|meta'?s?\s+muse|claude\s+duet|"
    r"openai\s+dots?|chatgpt\s+dots?|always-?on|personal\s+(?:ai\s+)?agent|"
    r"personal\s+assistant|proactive\s+agent|background\s+agent|cron|telegram|"
    r"whatsapp|imessage|slack|calendar|email|vm|sandbox|self-?host|daemon|agent)\b",
    re.I,
)

NON_DOTS_RE = re.compile(
    r"\b(dot\s+product|connect(?:ing)?\s+the\s+dots|polka\s+dots?|red\s+dot|dot-?com|"
    r"dotfile|dotfiles|graphviz|department\s+of\s+transportation|dot\s+matrix|"
    r"quantum\s+dot|dot\s+notation|braille\s+dot)\b",
    re.I,
)
NON_DUET_RE = re.compile(
    r"\b(google\s+duet|duet\s+display|musical\s+duet|piano\s+duet|sing(?:ing)?\s+a?\s*duet)\b",
    re.I,
)
NON_MUSE_RE = re.compile(
    r"\b(musescore|muse\s+glimmer|muse\s+spark|muse\s+ember|muse\s+wonder|muse\s+voyage|"
    r"muse\s+code|rock\s+band\s+muse|matt\s+bellamy|museum)\b",
    re.I,
)
NON_HERMES_RE = re.compile(
    r"\b(hermes\s+bag|birkin|react\s+native|js\s+engine|javascript\s+engine|"
    r"hermes\s+parcel|greek\s+god|hermes\s+[234]\b|nous-hermes)\b",
    re.I,
)
NON_GROKBOT_RE = re.compile(r"\b(nutrition\s+bot|rectal)\b", re.I)

COMPARATIVE_RE = re.compile(
    r"\b(prefer|preferred|prefers|better\s+than|worse\s+than|switched\s+(?:from|to)|"
    r"moved\s+(?:from|to)|migrated\s+(?:from|to)|went\s+back\s+to|back\s+to|"
    r"beats|outperforms|superior|inferior|over\s+|instead\s+of|rather\s+than|"
    r"compared\s+to|versus|\bvs\.?\b|dropped|replaced|ditched|abandoned|gave\s+up|"
    r"far\s+ahead|miles\s+ahead|much\s+(?:better|faster|cleaner|nicer|simpler|worse|easier)|"
    r"more\s+(?:reliable|useful|polished|secure|private|capable|flexible)|less\s+bloated|"
    r"frustrating\s+compared|clunky\s+compared|best\s+by\s+far|clicked|stick(?:ing)?\s+with|"
    r"settled\s+on|miss\s+from|unlock\s+compared|not\s+having\s+good\s+luck|"
    r"on\s+par|tie|about\s+equal|both\s+are\s+good|use\s+.*for\s+.*and\s+.*for|"
    r"just\s+use\s+claude\s+code|just\s+using\s+claude\s+code|don'?t\s+need\s+openclaw|"
    r"why\s+use\s+openclaw|replaced\s+openclaw)\b",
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


def detect_contenders(text: str, full_ctx: str, created_i: int, story_subject: str | None = None) -> list[str]:
    found: set[str] = set()
    has_ctx = bool(PERSONAL_CTX_RE.search(full_ctx))

    # 1. openclaw (includes original names Clawdbot / Moltbot)
    if created_i >= LAUNCH_TS["openclaw"]:
        if re.search(r"\b(openclaw|open\s+claw|clawdbot|clawd\s+bot|moltbot|molt\s+bot)\b", text, re.I):
            found.add("openclaw")

    # 2. hermes (Hermes Agent)
    if created_i >= LAUNCH_TS["hermes"]:
        if re.search(r"\b(hermes\s+agent|hermes)\b", text, re.I):
            if has_ctx and not NON_HERMES_RE.search(text):
                # Require strong agent context in comment or story title
                if re.search(r"\b(hermes\s+agent|openclaw|clawdbot|grok\s*bot|muse|dots?|duet|claude\s+code|agent|nous|skills|memory|self-?host|cron|vps|daemon)\b", full_ctx, re.I):
                    found.add("hermes")

    # 3. grokbot (xAI Grok Bot)
    if created_i >= LAUNCH_TS["grokbot"]:
        if re.search(r"\b(grok\s*bots?|grokbot)\b", text, re.I):
            if not NON_GROKBOT_RE.search(text):
                found.add("grokbot")

    # 4. muse (Meta Muse personal AI agent)
    if created_i >= LAUNCH_TS["muse"]:
        if re.search(r"\b(meta'?s?\s+muse|muse)\b", text, re.I):
            if has_ctx and not NON_MUSE_RE.search(text):
                if re.search(r"\b(meta|dots?|duet|grok\s*bot|openclaw|hermes|instinct|claude\s+code|personal\s+agent|vm|whatsapp|always-?on|assistant|privacy|security|browser)\b", full_ctx, re.I):
                    found.add("muse")

    # 5. dots (OpenAI Dots / ChatGPT Dot)
    if created_i >= LAUNCH_TS["dots"]:
        if re.search(r"\b(open\s*ai'?s?\s+dots?|chatgpt'?s?\s+dots?)\b", text, re.I):
            if not NON_DOTS_RE.search(text):
                found.add("dots")
        elif re.search(r"\b(dots|dot)\b", text, re.I) and not NON_DOTS_RE.search(text):
            # Require explicit peer contender or OpenAI/ChatGPT always-on context
            if story_subject == "dots" or re.search(
                r"\b(open\s*ai|chatgpt|duet|muse|grok\s*bot|openclaw|hermes|instinct|always-?on|dot\s+computer|dot\s+vm)\b",
                full_ctx,
                re.I,
            ):
                # Avoid matching stray "a dot" when story_subject is NOT dots and no explicit Dots phrasing
                if story_subject == "dots" or re.search(
                    r"\b(open\s*ai|chatgpt|duet|muse|grok\s*bot|openclaw|hermes|instinct)\b", text, re.I
                ):
                    found.add("dots")

    # 6. duet (Anthropic Claude Duet)
    if created_i >= LAUNCH_TS["duet"]:
        if re.search(r"\b(claude\s+duet|duet)\b", text, re.I):
            if has_ctx and not NON_DUET_RE.search(text):
                if story_subject == "duet" or re.search(
                    r"\b(claude|anthropic|dots?|muse|grok\s*bot|openclaw|hermes|always-?on|personal\s+agent|channels|assistant)\b",
                    full_ctx,
                    re.I,
                ):
                    found.add("duet")

    # 7. claude-code (DIY personal agent / compared against personal agents)
    if created_i >= LAUNCH_TS["claude-code"]:
        if re.search(r"\b(claude\s+code|claude-code)\b", text, re.I):
            found.add("claude-code")

    # Add implicit single-product story subject when comment explicitly mentions >= 1 OTHER contender
    if story_subject and created_i >= LAUNCH_TS[story_subject]:
        other = found - {story_subject}
        if len(other) >= 1:
            found.add(story_subject)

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


def run_search(spec: tuple[str, int, int], endpoint: str = ALGOLIA_SEARCH) -> tuple[str, list[dict[str, Any]]]:
    query, min_ts, max_pages = spec
    session = requests.Session()
    session.headers.update({"User-Agent": "anecdata-arena-personal-harvester/1.0"})
    hits: list[dict[str, Any]] = []
    nf = f"created_at_i>={min_ts},created_at_i<={DEC_12_2026_TS}"
    for page in range(max_pages):
        data = fetch_json_with_retry(
            session,
            endpoint,
            params={"query": query, "tags": "comment", "numericFilters": nf, "hitsPerPage": 100, "page": page},
        )
        page_hits = data.get("hits") or []
        hits.extend(page_hits)
        if page + 1 >= (data.get("nbPages") or 0) or not page_hits:
            break
    return query, hits


def run_rel_search(spec: tuple[str, int, int]) -> tuple[str, list[dict[str, Any]]]:
    q, hits = run_search(spec, endpoint=ALGOLIA_SEARCH_REL)
    return f"rel:{q}", hits


def fetch_tree(story_id: int) -> tuple[int, dict[str, Any]]:
    session = requests.Session()
    session.headers.update({"User-Agent": "anecdata-arena-personal-harvester/1.0"})
    return story_id, fetch_json_with_retry(session, ALGOLIA_ITEM.format(item_id=story_id))


def flatten_tree(
    node: dict[str, Any],
    story_id: int,
    story_title: str,
    story_subject: str | None,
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
    if node_type == "comment" and author and text and JAN_01_2026_TS <= created_i <= DEC_12_2026_TS:
        out.append(
            {
                "objectID": str(node_id),
                "item_type": "comment",
                "story_id": story_id,
                "story_title": story_title,
                "story_subject": story_subject,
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
        flatten_tree(child, story_id, story_title, story_subject, next_parent, out)
    return out


def infer_subject_from_title(title: str) -> str | None:
    tl = title.lower()
    if "claude duet" in tl or tl.strip() == "duet":
        return "duet"
    if "openai dot" in tl or "dots: always-on" in tl or "chatgpt dot" in tl:
        return "dots"
    if "meta" in tl and "muse" in tl and not NON_MUSE_RE.search(title):
        return "muse"
    if "grok bot" in tl or "grokbot" in tl:
        return "grokbot"
    if "hermes agent" in tl:
        return "hermes"
    if any(k in tl for k in ("openclaw", "clawdbot", "moltbot")) and "claude code" not in tl and "nanoclaw" not in tl:
        return "openclaw"
    return None


def make_balanced_shards(candidates: list[dict[str, Any]], n_shards: int = 4, target_total: int = 900) -> None:
    """Select balanced, highest-signal comparative candidates across all 21 pairs and split into shards."""
    pair_buckets: dict[tuple[str, str], list[tuple[float, dict[str, Any]]]] = defaultdict(list)

    for rec in candidates:
        det = rec["detected_self"]
        if len(det) < 2:
            continue
        txt = rec["text"]
        if re.search(r"\b(remote:\s*yes|willing\s+to\s+relocate|visa\s+sponsorship|we\s+are\s+hiring|apply\s+at)\b", txt, re.I):
            continue
        if len(txt) < 55 or len(txt) > 4000:
            continue
        comp_hits = len(COMPARATIVE_RE.findall(txt))
        # Always include duet/grokbot/dots comparative candidates even with softer phrasing
        rare_hit = any(e in det for e in ("duet", "grokbot", "dots"))
        if comp_hits == 0 and not rare_hit:
            continue
        if comp_hits == 0 and not re.search(r"\b(tried|use|using|used|love|hate|like|good|bad|great|terrible|prefer|better|worse|compared|vs|switch|move|setup|privacy|security)\b", txt, re.I):
            continue

        score = min(comp_hits, 4) * 2.0
        if "duet" in det:
            score += 5.0
        if "grokbot" in det:
            score += 3.0
        if "dots" in det or "muse" in det:
            score += 2.0
        if re.search(r"\b(i'?ve\s+been\s+using|i\s+tried|i\s+switched|i\s+moved|i\s+use|i\s+used|my\s+setup|been\s+using|daily)\b", txt, re.I):
            score += 2.5
        if 100 <= len(txt) <= 1400:
            score += 1.0

        for i in range(len(det)):
            for j in range(i + 1, len(det)):
                pair_buckets[(det[i], det[j])].append((score, rec))

    selected_ids: set[str] = set()
    selected: list[dict[str, Any]] = []
    sorted_pairs = sorted(pair_buckets.keys(), key=lambda p: len(pair_buckets[p]))
    for p in sorted_pairs:
        pair_buckets[p].sort(key=lambda x: (-x[0], -x[1]["created_at_i"]))

    # Multi-pass round-robin across all 21 pairs (rarest pairs first!)
    for cap in (20, 45, 80, 140):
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

    selected.sort(key=lambda r: (tuple(r["detected_self"]), r["created_at_i"]))
    shards: list[list[dict[str, Any]]] = [[] for _ in range(n_shards)]
    for idx, rec in enumerate(selected):
        shards[idx % n_shards].append(rec)

    shard_dir = PERSONAL_ROOT / "evidence"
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
    print(f"Selected {len(selected)} balanced comparative candidates across {len(pair_buckets)}/21 pairs:")
    for c in CONTENDERS:
        print(f"  {c:14s}: {ent_counts[c]}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Harvest HN Personal Agents comparisons via Algolia.")
    parser.add_argument("--make-shards", action="store_true", help="Also emit 4 balanced candidate shards for curation.")
    parser.add_argument("--make-wave2", action="store_true", help="Emit supplemental Wave 2 shard(s) excluding existing _cand_shard_*.jsonl IDs.")
    parser.add_argument("--target-cands", type=int, default=900, help="Total candidates across shards.")
    args = parser.parse_args()

    RAW_OUT.parent.mkdir(parents=True, exist_ok=True)
    records: dict[str, dict[str, Any]] = {}

    story_ids = list(STORY_SUBJECTS.keys())
    print(f"Fetching {len(story_ids)} HN personal-agent story trees...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for sid, tree in ex.map(fetch_tree, story_ids):
            if not tree:
                continue
            stitle = clean_hn_html(tree.get("title") or "")
            subj = STORY_SUBJECTS[sid]
            items = flatten_tree(tree, sid, stitle, subj)
            for it in items:
                oid = it["objectID"]
                if oid not in records:
                    records[oid] = it
            print(f"  tree {sid}: {len(items):4d} comments | subj={str(subj):8s} | {stitle[:55]}")

    print(f"Running {len(SEARCH_SPECS)} Algolia search_by_date + {len(REL_SEARCH_SPECS)} relevance queries...")
    all_search_results: list[tuple[str, list[dict[str, Any]]]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(run_search, sp) for sp in SEARCH_SPECS] + [ex.submit(run_rel_search, sp) for sp in REL_SEARCH_SPECS]
        for f in futs:
            all_search_results.append(f.result())
    for label, hits in all_search_results:
            added = 0
            for h in hits:
                oid = str(h.get("objectID") or "")
                if not oid:
                    continue
                created_i = h.get("created_at_i") or 0
                if not (JAN_01_2026_TS <= created_i <= DEC_12_2026_TS):
                    continue
                author = h.get("author")
                raw_html = h.get("comment_text") or ""
                text = clean_hn_html(raw_html)
                if not author or not text:
                    continue
                stitle = clean_hn_html(h.get("story_title") or "")
                sid = h.get("story_id")
                subj = STORY_SUBJECTS.get(sid) if isinstance(sid, int) else None
                if subj is None:
                    subj = infer_subject_from_title(stitle)
                if oid in records:
                    if label not in records[oid]["matched_queries"]:
                        records[oid]["matched_queries"].append(label)
                else:
                    records[oid] = {
                        "objectID": oid,
                        "item_type": "comment",
                        "story_id": sid,
                        "story_title": stitle,
                        "story_subject": subj,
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
            print(f"  query {label:38s}: {len(hits):4d} hits ({added:4d} new)")

    candidates: list[dict[str, Any]] = []
    pair_counts = Counter()
    ent_counts = Counter()
    for rec in sorted(records.values(), key=lambda r: (r["created_at_i"], r["objectID"])):
        full_ctx = f"{rec.get('story_title') or ''}\n{rec.get('parent_text') or ''}\n{rec['text']}"
        det_self = detect_contenders(rec["text"], full_ctx, rec["created_at_i"], rec.get("story_subject"))
        if len(det_self) < 2:
            continue
        rec["detected_self"] = det_self
        candidates.append(rec)
        for c in det_self:
            ent_counts[c] += 1
        for i in range(len(det_self)):
            for j in range(i + 1, len(det_self)):
                pair_counts[(det_self[i], det_self[j])] += 1

    with RAW_OUT.open("w", encoding="utf-8") as fh:
        for rec in candidates:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"\nTotal unique fetched comments: {len(records)}")
    print(f"Saved multi-contender raw candidates to {RAW_OUT}: {len(candidates)} ({len(pair_counts)}/21 pairs)")
    for c in CONTENDERS:
        print(f"  {c:14s}: {ent_counts[c]}")
    print("\nPair breakdown:")
    for (a, b), n in sorted(pair_counts.items(), key=lambda kv: -kv[1]):
        print(f"  {a:12s} vs {b:12s}: {n:4d}")

    if args.make_shards:
        make_balanced_shards(candidates, n_shards=4, target_total=args.target_cands)
    if args.make_wave2:
        shard_dir = PERSONAL_ROOT / "evidence"
        already: set[str] = set()
        for p in sorted(shard_dir.glob("_cand_shard_*.jsonl")):
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    already.add(str(json.loads(line)["objectID"]))
        soft_re = re.compile(
            r"\b(i'?ve\s+been\s+using|i\s+tried|i\s+switched|i\s+moved|i\s+use|i\s+used|"
            r"prefer|better|worse|compared|vs\.?|instead|rather|replaced|ditched|gave\s+up|"
            r"frustrat|clunky|privacy|security|setup|trust|limit|quota|like\s+more|love|hate)\b",
            re.I,
        )
        wave2 = [
            r for r in candidates
            if r["objectID"] not in already
            and 55 <= len(r["text"]) <= 4000
            and not re.search(r"\b(remote:\s*yes|willing\s+to\s+relocate|visa\s+sponsorship|we\s+are\s+hiring|apply\s+at)\b", r["text"], re.I)
            and (soft_re.search(r["text"]) or any(e in r["detected_self"] for e in ("duet", "dots", "grokbot")))
        ]
        wave2.sort(key=lambda r: (0 if "duet" in r["detected_self"] else (1 if any(e in r["detected_self"] for e in ("dots", "grokbot", "muse")) else 2), r["created_at_i"]))
        half = (len(wave2) + 1) // 2
        for idx, chunk in enumerate((wave2[:half], wave2[half:]), start=1):
            out_p = shard_dir / f"_cand_wave2_{idx}.jsonl"
            with out_p.open("w", encoding="utf-8") as fh:
                for r in chunk:
                    fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            print(f"  wrote {out_p.name}: {len(chunk)} incremental candidates")
        c2 = Counter()
        for r in wave2:
            for e in r["detected_self"]:
                c2[e] += 1
        print(f"Wave 2 incremental total: {len(wave2)} -> {dict(c2.most_common())}")


if __name__ == "__main__":
    main()
