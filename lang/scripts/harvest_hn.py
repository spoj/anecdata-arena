#!/usr/bin/env python3
"""Hacker News Algolia harvester for the Programming Languages Anecdata Arena (2024-2026).

Fetches HN comments comparing 10 major programming languages:
  rust, go, python, typescript, zig, c, cpp, csharp, java, kotlin

Outputs:
  - lang/evidence/hn_raw.jsonl        (cleaned candidate records with full provenance)
  - lang/evidence/_cand_shard_{1..4}.jsonl (when run with --make-shards)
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

LANG_ROOT = Path(__file__).resolve().parents[1]
RAW_OUT = LANG_ROOT / "evidence" / "hn_raw.jsonl"
ALGOLIA_SEARCH = "https://hn.algolia.com/api/v1/search_by_date"

JAN_01_2024_TS = 1704067200  # 2024-01-01
JAN_01_2025_TS = 1735689600  # 2025-01-01
DEC_09_2026_TS = 1796860799  # 2026-12-09

LANGUAGES = [
    "rust",
    "go",
    "python",
    "typescript",
    "zig",
    "c",
    "cpp",
    "csharp",
    "java",
    "kotlin",
]

# Targeted pairwise practitioner comparison queries across all 10 languages
SEARCH_SPECS: list[tuple[str, int, int]] = [
    # Rust pairs
    ('"Rust" "Go" "prefer"', JAN_01_2025_TS, 3),
    ('"Rust" "Go" "switched"', JAN_01_2024_TS, 3),
    ('"Rust" "C++" "switched"', JAN_01_2024_TS, 3),
    ('"Rust" "C++" "prefer"', JAN_01_2025_TS, 3),
    ('"Rust" "Zig" "prefer"', JAN_01_2024_TS, 3),
    ('"Rust" "Zig" "switched"', JAN_01_2024_TS, 3),
    ('"Rust" "Python" "rewrote"', JAN_01_2024_TS, 3),
    ('"Rust" "TypeScript" "prefer"', JAN_01_2024_TS, 3),
    ('"Rust" "C" "prefer" "compiler"', JAN_01_2025_TS, 3),
    ('"Rust" "Java" "switched"', JAN_01_2024_TS, 2),
    ('"Rust" "C#" "prefer"', JAN_01_2024_TS, 2),
    ('"Rust" "Kotlin" "prefer"', JAN_01_2024_TS, 2),
    # Go pairs
    ('"Go" "Python" "switched"', JAN_01_2024_TS, 3),
    ('"Go" "Python" "prefer" "backend"', JAN_01_2025_TS, 3),
    ('"Go" "TypeScript" "prefer"', JAN_01_2025_TS, 3),
    ('"Go" "TypeScript" "switched"', JAN_01_2024_TS, 3),
    ('"Go" "Java" "switched"', JAN_01_2024_TS, 3),
    ('"Go" "Java" "prefer"', JAN_01_2025_TS, 3),
    ('"Go" "C#" "prefer"', JAN_01_2024_TS, 3),
    ('"Go" "Kotlin" "prefer"', JAN_01_2024_TS, 3),
    ('"Go" "Zig" "prefer"', JAN_01_2024_TS, 3),
    ('"Go" "C++" "switched"', JAN_01_2024_TS, 3),
    ('"Golang" "C" "prefer"', JAN_01_2024_TS, 2),
    # Python & TypeScript pairs
    ('"Python" "TypeScript" "prefer"', JAN_01_2025_TS, 3),
    ('"Python" "TypeScript" "switched"', JAN_01_2024_TS, 3),
    ('"Python" "C++" "prefer"', JAN_01_2024_TS, 2),
    ('"Python" "Java" "prefer"', JAN_01_2024_TS, 2),
    ('"Python" "C#" "prefer"', JAN_01_2024_TS, 2),
    ('"Python" "Kotlin" "prefer"', JAN_01_2024_TS, 2),
    ('"TypeScript" "Java" "prefer"', JAN_01_2024_TS, 3),
    ('"TypeScript" "C#" "prefer"', JAN_01_2024_TS, 3),
    ('"TypeScript" "Kotlin" "prefer"', JAN_01_2024_TS, 3),
    # Zig & C & C++ systems triangle
    ('"Zig" "C" "prefer"', JAN_01_2024_TS, 3),
    ('"Zig" "C" "switched"', JAN_01_2024_TS, 3),
    ('"Zig" "C++" "prefer"', JAN_01_2024_TS, 3),
    ('"Zig" "C++" "switched"', JAN_01_2024_TS, 3),
    ('"C++" "C" "prefer" "compiler"', JAN_01_2024_TS, 3),
    ('"C++" "C" "switched" "memory"', JAN_01_2024_TS, 2),
    ('"C++" "C#" "prefer"', JAN_01_2024_TS, 3),
    ('"C++" "Java" "prefer"', JAN_01_2024_TS, 2),
    # JVM / .NET enterprise triangle (Java, C#, Kotlin)
    ('"C#" "Java" "prefer"', JAN_01_2024_TS, 3),
    ('"C#" "Java" "switched"', JAN_01_2024_TS, 3),
    ('"Kotlin" "Java" "prefer"', JAN_01_2024_TS, 3),
    ('"Kotlin" "Java" "switched"', JAN_01_2024_TS, 3),
    ('"Kotlin" "C#" "prefer"', JAN_01_2024_TS, 3),
    ('"Kotlin" "Go" "switched"', JAN_01_2024_TS, 2),
    ('"C#" "Go" "switched"', JAN_01_2024_TS, 2),
    ('"Zig" "Python" "rewrote"', JAN_01_2024_TS, 2),
]

PROG_CTX_RE = re.compile(
    r"\b(programming|compiler|runtime|type\s+system|types|garbage\s+collect|gc\b|borrow\s+checker|"
    r"async|concurrency|goroutine|memory\s+safety|binary|static\s+typing|dynamic\s+typing|"
    r"backend|frontend|systems\s+programming|codebase|ecosystem|tooling|refactor|maintain|"
    r"production|developer|language|languages|sdk|jvm|dotnet|\.net|cargo|maven|gradle|npm|pip)\b",
    re.I,
)

NON_RUST_RE = re.compile(r"\b(rust\s+belt|iron\s+oxide|rusty\s+car|rust\s+server|facepunch)\b", re.I)
NON_C_AROUND_RE = re.compile(
    r"(?:ctrl-c|usb-c|type-c|vitamin\s+c|objective-c|c-suite|c-level|c\s+section|option\s+c|grade\s+c|class\s+c|plan\s+c|section\s+c|part\s+c|item\s+c|appendix\s+c)",
    re.I,
)
COMPARATIVE_RE = re.compile(
    r"\b(prefer|preferred|prefers|better\s+than|worse\s+than|switched\s+(?:from|to)|"
    r"moved\s+(?:from|to)|migrated\s+(?:from|to)|rewrote\s+.*in|rewriting\s+.*in|"
    r"went\s+back\s+to|beats|superior|inferior|instead\s+of|rather\s+than|"
    r"compared\s+to|versus|\bvs\.?\b|productive|ergonomics|much\s+(?:better|faster|cleaner|nicer|simpler|easier|safer)|"
    r"more\s+(?:productive|enjoyable|maintainable|readable|reliable|pleasant)|"
    r"would\s+choose|chose\s+.*over|pick\s+.*over|picking\s+.*over)\b",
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


def detect_languages(text: str, full_ctx: str) -> list[str]:
    if not PROG_CTX_RE.search(full_ctx):
        return []
    found: set[str] = set()

    if re.search(r"\bRust\b|\brust\b", text) and not NON_RUST_RE.search(text):
        found.add("rust")
    # Case-sensitive Go or explicit Golang to avoid English verb "go"
    if re.search(r"\bGolang\b|\bgolang\b", text) or re.search(r"(?<![A-Za-z0-9_])Go(?![A-Za-z0-9_])", text):
        # Avoid sentence-start imperative "Go ahead", "Go to", "Go with", "Go back", "Go look", "Go read", "Go try"
        if re.search(r"\bGolang\b|\bgolang\b", text) or re.search(
            r"(?<!\.\s)(?<!\n)(?<!^)\bGo\b|\bGo\s+(?:is|was|has|code|compiler|runtime|binaries|devs|developers|services|backend|channels|goroutines|generics|ecosystem|tooling|vs|or|and|,|\))",
            text,
        ):
            found.add("go")
    if re.search(r"\bPython\b|\bpython\b", text):
        found.add("python")
    if re.search(r"\bTypeScript\b|\btypescript\b", text):
        found.add("typescript")
    if re.search(r"\bZig\b|\bzig\b", text):
        found.add("zig")
    if re.search(r"(?<![A-Za-z0-9_])C\+\+(?![A-Za-z0-9_+])", text):
        found.add("cpp")
    if re.search(r"(?<![A-Za-z0-9_])C#(?![A-Za-z0-9_#])|\bcsharp\b", text, re.I):
        found.add("csharp")
    # Strict Java (never JavaScript)
    if re.search(r"\bJava\b(?!Script|script)|\bjava\b(?!script)", text):
        found.add("java")
    if re.search(r"\bKotlin\b|\bkotlin\b", text):
        found.add("kotlin")
    # Strict standalone uppercase C (exclude C++, C#, Objective-C, Ctrl-C, USB-C, etc.)
    cleaned_for_c = NON_C_AROUND_RE.sub(" ", text)
    cleaned_for_c = re.sub(r"C\+\+|C#|C/C\+\+", " ", cleaned_for_c)
    if re.search(r"(?<![A-Za-z0-9_\-/])C(?![A-Za-z0-9_+#\-/])", cleaned_for_c):
        # Require systems/C-language peer or explicit C language cues
        if re.search(r"\b(C\s+(?:code|compiler|codebase|abi|interop|libraries|style|syntax|programmer|memory|pointers|is|was|has|vs|or|and)|in\s+C\b|than\s+C\b|from\s+C\b|to\s+C\b|over\s+C\b|like\s+C\b|replace\s+C\b|replacing\s+C\b|C\s+and\s+(?:C\+\+|Rust|Zig))\b", cleaned_for_c):
            found.add("c")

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
    session.headers.update({"User-Agent": "anecdata-arena-lang-harvester/1.0"})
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


def make_balanced_shards(candidates: list[dict[str, Any]], n_shards: int = 4, target_total: int = 960) -> None:
    pair_buckets: dict[tuple[str, str], list[tuple[float, dict[str, Any]]]] = defaultdict(list)

    for rec in candidates:
        det = rec["detected_self"]
        if len(det) < 2 or len(det) > 5:
            continue
        txt = rec["text"]
        if re.search(r"\b(remote:\s*yes|willing\s+to\s+relocate|visa\s+sponsorship|we\s+are\s+hiring|apply\s+at|who\s+is\s+hiring)\b", txt, re.I):
            continue
        if len(txt) < 80 or len(txt) > 3000:
            continue
        comp_hits = len(COMPARATIVE_RE.findall(txt))
        if comp_hits == 0:
            continue
        score = min(comp_hits, 4) * 2.0
        if re.search(r"\b(production|team|company|codebase|rewrote|switched|years\s+of|daily|experience)\b", txt, re.I):
            score += 2.0
        if rec["created_at_i"] >= JAN_01_2025_TS:
            score += 1.0
        if 140 <= len(txt) <= 1200:
            score += 1.0
        for i in range(len(det)):
            for j in range(i + 1, len(det)):
                pair_buckets[(det[i], det[j])].append((score, rec))

    selected_ids: set[str] = set()
    selected: list[dict[str, Any]] = []
    sorted_pairs = sorted(pair_buckets.keys(), key=lambda p: len(pair_buckets[p]))
    for p in sorted_pairs:
        pair_buckets[p].sort(key=lambda x: (-x[0], -x[1]["created_at_i"]))

    for cap in (12, 22, 36):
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

    shard_dir = LANG_ROOT / "evidence"
    for s_idx, items in enumerate(shards, start=1):
        out_p = shard_dir / f"_cand_shard_{s_idx}.jsonl"
        with out_p.open("w", encoding="utf-8") as fh:
            for r in items:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"  wrote {out_p.name}: {len(items)} candidates")

    ent_counts = Counter()
    for r in selected:
        for l in r["detected_self"]:
            ent_counts[l] += 1
    print(f"Selected {len(selected)} balanced comparative candidates across {len(pair_buckets)} pairs:")
    for l in LANGUAGES:
        print(f"  {l:12s}: {ent_counts[l]}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Harvest HN Programming Language comparisons via Algolia.")
    parser.add_argument("--make-shards", action="store_true", help="Also emit 4 balanced candidate shards for curation.")
    parser.add_argument("--target-cands", type=int, default=960, help="Total candidates across shards.")
    args = parser.parse_args()

    RAW_OUT.parent.mkdir(parents=True, exist_ok=True)
    records: dict[str, dict[str, Any]] = {}

    print(f"Running {len(SEARCH_SPECS)} Algolia search_by_date queries for programming languages...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for label, hits in ex.map(run_search, SEARCH_SPECS):
            added = 0
            for h in hits:
                oid = str(h.get("objectID") or "")
                if not oid:
                    continue
                created_i = h.get("created_at_i") or 0
                if not (JAN_01_2024_TS <= created_i <= DEC_09_2026_TS):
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
            print(f"  query {label:36s}: {len(hits):4d} hits ({added:4d} new)")

    candidates: list[dict[str, Any]] = []
    pair_counts = Counter()
    ent_counts = Counter()
    for rec in sorted(records.values(), key=lambda r: (r["created_at_i"], r["objectID"])):
        full_ctx = f"{rec.get('story_title') or ''}\n{rec['text']}"
        det_self = detect_languages(rec["text"], full_ctx)
        if len(det_self) < 2:
            continue
        rec["detected_self"] = det_self
        candidates.append(rec)
        for l in det_self:
            ent_counts[l] += 1
        for i in range(len(det_self)):
            for j in range(i + 1, len(det_self)):
                pair_counts[(det_self[i], det_self[j])] += 1

    with RAW_OUT.open("w", encoding="utf-8") as fh:
        for rec in candidates:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"\nTotal unique fetched comments: {len(records)}")
    print(f"Saved multi-language raw candidates to {RAW_OUT}: {len(candidates)} ({len(pair_counts)}/45 pairs)")
    for l in LANGUAGES:
        print(f"  {l:12s}: {ent_counts[l]}")

    if args.make_shards:
        make_balanced_shards(candidates, n_shards=4, target_total=args.target_cands)


if __name__ == "__main__":
    main()
