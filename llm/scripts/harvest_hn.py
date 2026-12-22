"""
Legacy HN search, not the current review (see ../data/README.md).

Fetches post-2026-11-01 HN items via the Algolia API:
  1. Exhaustive paginated `search_by_date` across single-model and pairwise queries.
  2. Full comment trees (`api/v1/items/<story_id>`) for major launch/comparison stories
     so comments preserve story_title and parent_text context.

Writes cleaned, deduplicated candidate records to `evidence/_candidates.jsonl` and prints
candidate breakdown statistics for manual pairwise classification.
"""

from __future__ import annotations

import concurrent.futures
import datetime
import html
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

import requests

LLM_ROOT = Path(__file__).resolve().parents[1]
BASE_DIR = LLM_ROOT
RAW_OUT = LLM_ROOT / "evidence" / "_candidates.jsonl"

# Exact Unix timestamps (UTC)
SEP_22_2026_TS = 1790035200
SEP_28_2026_TS = 1790553600
OCT_17_2026_TS = 1792195200
OCT_28_2026_TS = 1793145600
NOV_1_2026_TS = 1793491200
NOV_9_2026_TS = 1794182400
NOV_12_2026_TS = 1794441600
NOV_17_2026_TS = 1794873600
NOV_18_2026_TS = 1794960000
NOV_19_2026_TS = 1795046400
ASTRA_63_TS = 1797015468  # GPT-6.3 Astra launch thread (11 Dec 2026, UTC)

ALGOLIA_SEARCH = "https://hn.algolia.com/api/v1/search_by_date"
ALGOLIA_ITEM = "https://hn.algolia.com/api/v1/items/{item_id}"

# (query, min_ts, max_ts_or_None)
SEARCH_SPECS: list[tuple[str, int, int | None]] = [
    # Pairwise queries
    ('"Astra" "Opus"', NOV_1_2026_TS, None),
    ('"Astra" "Neon"', NOV_1_2026_TS, None),
    ('"Astra" "Fable"', NOV_1_2026_TS, None),
    ('"Sol" "Astra"', NOV_1_2026_TS, None),
    ('"Sol" "Neon"', NOV_1_2026_TS, None),
    ('"Sol" "Opus"', NOV_1_2026_TS, None),
    ('"Sol" "Fable"', NOV_1_2026_TS, None),
    ('"Neon" "Opus"', NOV_1_2026_TS, None),
    ('"Neon" "Fable"', NOV_1_2026_TS, None),
    ('"Fable" "Opus"', NOV_1_2026_TS, None),
    ('"Neon" "GPT-6.2"', NOV_1_2026_TS, None),
    ('"Fable" "GPT-6.2"', NOV_1_2026_TS, None),
    ('"Opus" "GPT-6.2"', NOV_1_2026_TS, None),
    ('"Neon" "GPT 6.2"', NOV_1_2026_TS, None),
    ('"Fable" "GPT 6.2"', NOV_1_2026_TS, None),
    ('"Opus" "GPT 6.2"', NOV_1_2026_TS, None),
    # Specific model queries
    ('"Gemini 4 Neon"', NOV_1_2026_TS, None),
    ('"4 Neon"', NOV_1_2026_TS, None),
    ('"Gemini Neon"', NOV_1_2026_TS, None),
    ('"gemini-4-neon"', NOV_1_2026_TS, None),
    ('"Fable 5.2"', NOV_1_2026_TS, None),
    ('"Fable 52"', NOV_1_2026_TS, None),
    ('"Claude Fable"', NOV_1_2026_TS, None),
    ('"claude-fable-5-2"', NOV_1_2026_TS, None),
    ('"GPT-6.3"', ASTRA_63_TS, None),
    ('"6.3 Astra"', ASTRA_63_TS, None),
    ('"Astra 6.3"', ASTRA_63_TS, None),
    ('"gpt-6.3-astra"', ASTRA_63_TS, None),
    ('"GPT-6.2"', NOV_1_2026_TS, None),
    ('"6.2 Astra"', NOV_1_2026_TS, None),
    ('"Astra 6.2"', NOV_1_2026_TS, None),
    ('"gpt-6.2-astra"', NOV_1_2026_TS, None),
    ('"6.2 Sol"', NOV_1_2026_TS, None),
    ('"Sol 6.2"', NOV_1_2026_TS, None),
    ('"gpt-6.2-sol"', NOV_1_2026_TS, None),
    ('"Opus 55"', NOV_1_2026_TS, None),
    ('"Claude 5.5 Opus"', NOV_1_2026_TS, None),
    ('"claude-opus-5-5"', NOV_1_2026_TS, None),
    # Split Opus 5.5 across two date windows to stay well under Algolia's 1000-hit cap
    ('"Opus 5.5"', NOV_1_2026_TS, NOV_19_2026_TS),
    ('"Opus 5.5"', NOV_19_2026_TS, None),
]

STORY_IDS: list[int] = [
    50429068,  # Claude Fable 5.2 and Mythos 5.2
    50535230,  # GPT-6.2 Astra and Sol
    50857431,  # GPT-6.3 Astra
    50859326,  # GPT-6.3 Astra vs Claude Fable 5.2
    50552424,  # Gemini 4 Neon
    50422069,  # Is Opus 5.5 nerfed? Thinking patterns changed on November 3
    50433659,  # Fable 5.2 one-shotted my nephew's dream game
    50643158,  # GPT 6.2 Astra Solves a Historical Mystery
    50431144,  # Claude Fable 5.2 scores 65 on Artificial Analysis
    50651117,  # OpenAI cuts GPT-6.2 usage: Astra hits limits 40% faster, Sol 25% faster
    50568130,  # Gemini 4 Neon is the new #1 on the Models Engineering Index
    50588916,  # Astra 6.2 and Sol 6.2 flop at Simple Bench
    50601280,  # GPT-6.2 Astra is the first model to beat Googlers' code golf records
    50788570,  # Opus 5.5 quietly changed business instructions in 42.8% of enterprise prompts
    50707829,  # Opus 5.5 is the most condescending model
    50444850,  # Saltline: First-person shooter built by Fable 5.2
    50554374,  # Gemini 4 Neon looks like an Opus 5.5 competitor
    50635698,  # Fable 5.2 tries less on some hard tasks when a shortcut is available
    50558559,  # Two stealth models just appeared on the leaderboard, both ahead of Fable 5.2
    50691356,  # GPT Sol 6.2 feels Nerfed
    50725366,  # Ask HN: Which model do you use for writing?
    50536410,  # I hate GPT-6.2 Astra
    50671220,  # Opus 5.5 and Fable 5.2 made my overoptimized Rust code more overoptimized
    50419019,  # Tell HN: A flood of reports of Opus 5.5 being nerfed
    50655798,  # Testers think they're hitting Claude Opus 5.6 through an Opus 5.5 Extra route
    50536438,  # GPT-6.2 Astra scores 100% on ARC-AGI-3
    50552067,  # Gemini 4 Neon (alt thread)
    50429906,  # Claude Fable 5.2 and Mythos 5.2 (alt thread)
    50429947,  # Claude Fable 5.2 (alt thread)
    50430176,  # Claude Fable 5.2 launch offers
    50684745,  # "Sigh my Google account got banned" [Gemini Neon/Antigravity]
    50717029,  # Claude 5-minute prompt cache vs GPT 30-minute cache
    50699217,  # I built an LLM where Gemini 4 wrote the initial weights as code
    50633601,  # Ask HN: Am I the only one whose AI hype is cooling down a lot?
    50554269,  # Fable: Written, painted and directed by Claude Fable 5.2
    50469007,  # Show HN: Fable52.games
    50681407,  # Show HN: I spent $715 on Fable 5.2 tokens
    50646662,  # Spending 35B Opus 5.5 Tokens to Write a Symphony
]

WAVE2_CARBON_SEARCH_SPECS: list[tuple[str, int, int | None]] = [
    ('"Gemini 4 Carbon"', OCT_28_2026_TS, None),
    ('"4 Carbon"', OCT_28_2026_TS, None),
    ('"Gemini Carbon"', OCT_28_2026_TS, None),
    ('"gemini-4-carbon"', OCT_28_2026_TS, None),
    ('"Carbon" "Neon"', OCT_28_2026_TS, None),
    ('"Carbon" "Opus"', OCT_28_2026_TS, None),
    ('"Carbon" "Fable"', OCT_28_2026_TS, None),
    ('"Carbon" "Astra"', OCT_28_2026_TS, None),
    ('"Carbon" "Sol"', OCT_28_2026_TS, None),
    ('"Carbon" "GPT-6.2"', OCT_28_2026_TS, None),
    ('"Carbon" "GPT 6.2"', OCT_28_2026_TS, None),
    ('"Carbon" "Claude"', OCT_28_2026_TS, None),
    ('"Carbon" "Gemini"', OCT_28_2026_TS, None),
    ('"Carbon" "Codex"', OCT_28_2026_TS, None),
    ('"Fairwind" "Carbon"', OCT_28_2026_TS, None),
]

WAVE2_CARBON_STORY_IDS: list[int] = [
    50276792,  # Gemini 4 Carbon (Oct 28 launch, 803 comments)
    50288019,  # Gemini 4 Carbon is the new #1 on Artificial Analysis v5 (Oct 29, 248 comments)
    50442303,  # Gemini 4 Carbon is now available (Nov 10 GA, 165 comments)
    50541790,  # Why is Gemini 4 Carbon taking so long? (Nov 18, 139 comments)
    50560575,  # Rant: Gemini 4 does not make any sense (Nov 19, 8 comments)
    50277229,  # Gemini 4 Carbon (High) Scores 59 on Artificial Analysis v5
    50351728,  # Google's Gemini 4 Carbon edges Claude Opus 5.5
    50438001,  # Tell HN: Gemini Carbon released
    50444240,  # Gemini 4 Carbon now available
    50442025,  # Gemini Carbon API out today
    50551893,  # Yes, Gemini Carbon is that slow
]

WAVE3_SEARCH_SPECS: list[tuple[str, int, int | None]] = [
    # Gemini 4 Hydrogen (>= Nov 12)
    ('"Gemini 4 Hydrogen"', NOV_12_2026_TS, None),
    ('"4 Hydrogen"', NOV_12_2026_TS, None),
    ('"Gemini Hydrogen"', NOV_12_2026_TS, None),
    ('"Hydrogen" "Neon"', NOV_12_2026_TS, None),
    ('"Hydrogen" "Carbon"', NOV_12_2026_TS, None),
    ('"Hydrogen" "Opus"', NOV_12_2026_TS, None),
    ('"Hydrogen" "Fable"', NOV_12_2026_TS, None),
    ('"Hydrogen" "Sonnet"', NOV_12_2026_TS, None),
    ('"Hydrogen" "Sol"', NOV_12_2026_TS, None),
    ('"Hydrogen" "Astra"', NOV_12_2026_TS, None),
    ('"Hydrogen" "Luna"', NOV_12_2026_TS, None),
    ('"Hydrogen" "DeepSeek"', NOV_12_2026_TS, None),
    # Claude Sonnet 5.5 (>= Sept 28)
    ('"Sonnet 5.5"', SEP_28_2026_TS, None),
    ('"Sonnet 55"', SEP_28_2026_TS, None),
    ('"claude-sonnet-5-5"', SEP_28_2026_TS, None),
    ('"Sonnet" "Opus 5.5"', SEP_28_2026_TS, None),
    ('"Sonnet" "Fable 5.2"', NOV_9_2026_TS, None),
    ('"Sonnet" "Neon"', NOV_18_2026_TS, None),
    ('"Sonnet" "Carbon"', OCT_28_2026_TS, None),
    ('"Sonnet" "Astra"', NOV_17_2026_TS, None),
    ('"Sonnet" "Sol"', NOV_17_2026_TS, None),
    ('"Sonnet" "Luna"', SEP_28_2026_TS, None),
    ('"Sonnet" "DeepSeek"', OCT_17_2026_TS, None),
    # GPT-6 Luna (>= Sept 22)
    ('"GPT-6 Luna"', SEP_22_2026_TS, None),
    ('"GPT 6 Luna"', SEP_22_2026_TS, None),
    ('"gpt-6-luna"', SEP_22_2026_TS, None),
    ('"Luna" "Opus"', SEP_22_2026_TS, None),
    ('"Luna" "Fable"', NOV_9_2026_TS, None),
    ('"Luna" "Neon"', NOV_18_2026_TS, None),
    ('"Luna" "Carbon"', OCT_28_2026_TS, None),
    ('"Luna" "Sol"', NOV_17_2026_TS, None),
    ('"Luna" "Astra"', NOV_17_2026_TS, None),
    ('"Luna" "DeepSeek"', OCT_17_2026_TS, None),
    # DeepSeek-V4.1-Flash (1017) (>= Oct 17)
    ('"DeepSeek" "1017"', OCT_17_2026_TS, None),
    ('"V4.1" "Flash"', OCT_17_2026_TS, None),
    ('"4.1 Flash"', OCT_17_2026_TS, None),
    ('"DS4.1F"', OCT_17_2026_TS, None),
    ('"DeepSeek Flash" "Opus"', OCT_17_2026_TS, None),
    ('"DeepSeek Flash" "Neon"', NOV_18_2026_TS, None),
    ('"DeepSeek Flash" "Fable"', NOV_9_2026_TS, None),
    ('"DeepSeek Flash" "Sol"', NOV_17_2026_TS, None),
    ('"DeepSeek Flash" "Astra"', NOV_17_2026_TS, None),
    ('"DeepSeek Flash" "Carbon"', OCT_28_2026_TS, None),
    ('"DeepSeek" "Opus 5.5"', OCT_17_2026_TS, None),
    ('"DeepSeek" "Fable 5.2"', NOV_9_2026_TS, None),
    ('"DeepSeek" "Neon"', NOV_18_2026_TS, None),
    ('"DeepSeek" "6.2"', NOV_17_2026_TS, None),
]

WAVE3_STORY_SPECS: list[tuple[int, int]] = [
    (49805509, SEP_22_2026_TS),  # GPT-6 Sol and Luna (855 comments)
    (49881850, SEP_28_2026_TS),  # Sonnet 5.5 (613 comments)
    (49885725, SEP_28_2026_TS),  # Sonnet 5.5 scores just behind Opus 5.5
    (50129045, OCT_17_2026_TS),  # DeepSeek-v4.1-Flash-1017 (727 comments)
    (50129121, OCT_17_2026_TS),  # DeepSeek: DeepSeek v4.1 Flash 1017
    (50148452, OCT_17_2026_TS),  # DeepSeek V4.1 Flash 1017 (Max) (96 comments)
    (50471431, NOV_12_2026_TS),  # Gemini 4 Hydrogen (356 comments)
    (50472260, NOV_12_2026_TS),  # Gemini 4 Hydrogen and Orchestrator (164 comments)
    (50751970, OCT_17_2026_TS),  # Unmodified 748B DeepSeek-v4.1-Flash on one RTX 4090 (106 comments)
    (50792703, OCT_17_2026_TS),  # Maxwell made DeepSeek-v4.1-Flash on B200s faster (36 comments)
]

NON_LLM_HYDROGEN_RE = re.compile(
    r"\b(hydrogen\s+(?:fuel|car|cars|vehicle|engine|battery|power|energy|bomb|atom|gas|economy|cell|cells|electrolysis|storage|peroxide|sulfide|bonds?)|"
    r"green\s+hydrogen|liquid\s+hydrogen|shopify\s+hydrogen|hydrogenos|hydrogen\s+drum|h2\s+fuel)\b",
    re.I,
)
NON_LLM_LUNA_RE = re.compile(
    r"\b(terra\s+luna|luna\s+crypto|do\s+kwon|amazon\s+luna|luna\s+moth|lunar\s+eclipse|luna\s+park|luna\s+lovegood)\b",
    re.I,
)

LLM_CONTEXT_RE = re.compile(
    r"\b(openai|gpt|6\.2|claude|anthropic|opus|fable|mythos|gemini|deepmind|"
    r"llm|llms|model|models|coding|benchmark|token|tokens|prompt|prompts|agent|"
    r"agents|sonnet|haiku|deepseek|qwen|codex|cursor|antigravity|ai|fairwind)\b",
    re.I,
)

# Noise exclusion patterns for non-LLM Neon/Astra/Sol/Carbon
NON_LLM_CARBON_RE = re.compile(
    r"\b(carbon\s+(?:footprint|emissions?|capture|tax|offset|credit|credits|neutral|dioxide|"
    r"monoxide|fiber|fibre|steel|dating|black|copy|copies|nanotubes?|cycle|budget|sink|taxation|"
    r"design\s+system|language|lang|compiler|c\+\+)|ibm\s+carbon|vmware\s+carbon|"
    r"macos\s+carbon|carbon\s+api\s+mac|co2|c\+\+\s+successor|decarboniz)\b",
    re.I,
)
NON_LLM_NEON_RE = re.compile(
    r"\b(postgres|postgresql|databricks|lakebase|serverless\s+postgres|neon\.tech|arm\s+neon|simd)\b",
    re.I,
)
NON_LLM_ASTRA_RE = re.compile(
    r"\b(astra\s*linux|astrazeneca|opel\s+astra|vauxhall\s+astra|datastax\s+astra|astra\s+space|rocket|mastra)\b",
    re.I,
)
NON_LLM_SOL_RE = re.compile(
    r"\b(solana|shit\s+out\s+of\s+luck|crypto|blockchain|mars\s+sol|sol\s+\d{3,})\b",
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
    s = s.replace("\r\n", "\n").replace("\r", "\n").strip()
    return s


def ts_to_iso(ts: int) -> str:
    return datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def detect_models_in_text(text: str, full_context: str, created_i: int | None = None) -> list[str]:
    """Conservative candidate detector for triaging (final judgment is manual)."""
    found: set[str] = set()
    has_llm_ctx = bool(LLM_CONTEXT_RE.search(full_context))

    # 1. gemini-4-neon
    if re.search(r"\b(gemini\s*4\s*neon|gemini\s+neon|gemini-4-neon|4\s+neon)\b", text, re.I):
        found.add("gemini-4-neon")
    elif re.search(r"\bneon\b", text, re.I):
        # Require Gemini/LLM context and avoid Postgres Neon unless Gemini also mentioned
        if has_llm_ctx and (
            not NON_LLM_NEON_RE.search(text)
            or re.search(r"\b(gemini|opus|fable|astra|sol|gpt-?6\.2)\b", full_context, re.I)
        ):
            found.add("gemini-4-neon")

    # 2. claude-opus-5.5
    if re.search(
        r"\b(opus\s*5\.5|opus\s*55|claude\s*5\.5\s*opus|claude-opus-5-5|opus-5\.5|5\.5\s*opus)\b",
        text,
        re.I,
    ):
        found.add("claude-opus-5.5")
    elif re.search(r"\bopus\b", text, re.I) and not re.search(
        r"\bopus\s*(3|4|4\.5|4\.6|5\.0|5\.1|5\.2|5\.6)\b", text, re.I
    ):
        if has_llm_ctx:
            found.add("claude-opus-5.5")

    # 3. claude-fable-5.2
    if re.search(
        r"\b(fable\s*5\.2|fable\s*52|claude\s+fable|claude-fable-5-2|fable-5\.2)\b",
        text,
        re.I,
    ):
        found.add("claude-fable-5.2")
    elif re.search(r"\bfable\b", text, re.I) and not re.search(
        r"\bfable\s*(4|5\.0|5\.1)\b", text, re.I
    ):
        if has_llm_ctx:
            found.add("claude-fable-5.2")

    # Astra versions can co-occur. After the 6.3 launch, leave bare "Astra"
    # for manual review instead of silently treating it as a 6.2 endorsement.
    for minor in ("2", "3"):
        if re.search(
            rf"\b(?:(?:gpt[- ]?)?6[.-]{minor}[- ]*astra|astra[- ]*6[.-]?{minor})\b",
            text, re.I,
        ):
            found.add(f"gpt-6.{minor}-astra")
    if (
        created_i is not None and NOV_17_2026_TS <= created_i < ASTRA_63_TS
        and "gpt-6.3-astra" not in found and re.search(r"\bastra\b", text, re.I)
        and has_llm_ctx and not NON_LLM_ASTRA_RE.search(text)
        and not re.search(r"\b(?:6(?:\.\d+)?[- ]*astra|astra[- ]*6)\b", text, re.I)
    ):
        found.add("gpt-6.2-astra")

    # 5. gpt-6.2-sol
    if re.search(
        r"\b(gpt[- ]?6\.2[- ]?sol|6\.2\s*sol|sol\s*6\.2|sol\s*62|gpt-6\.2-sol)\b",
        text,
        re.I,
    ):
        found.add("gpt-6.2-sol")
    elif re.search(r"\bsol\b", text, re.I):
        # Strict: avoid Spanish/crypto/S.O.L.
        if (
            has_llm_ctx
            and not NON_LLM_SOL_RE.search(text)
            and re.search(
                r"\b(gpt|openai|6\.2|astra|opus|fable|neon|claude|gemini|model|coding|llm)\b",
                full_context,
                re.I,
            )
        ):
            found.add("gpt-6.2-sol")

    # 6. gemini-4-carbon
    if re.search(
        r"\b(gemini\s*4\s*carbon|gemini\s+carbon|gemini-4-carbon|4\s+carbon)\b",
        text,
        re.I,
    ):
        found.add("gemini-4-carbon")
    elif re.search(r"\bcarbon\b", text, re.I):
        if (
            has_llm_ctx
            and not NON_LLM_CARBON_RE.search(text)
            and re.search(
                r"\b(gemini|neon|argon|hydrogen|opus|fable|astra|sol|gpt-?6\.2|claude|anthropic|deepmind|antigravity|codex|fairwind)\b",
                full_context,
                re.I,
            )
        ):
            found.add("gemini-4-carbon")

    # 7. gemini-4-hydrogen
    if re.search(
        r"\b(gemini\s*4\s*hydrogen|gemini\s+hydrogen|gemini-4-hydrogen|4\s+hydrogen)\b",
        text,
        re.I,
    ):
        found.add("gemini-4-hydrogen")
    elif re.search(r"\bhydrogen\b", text, re.I):
        if (
            has_llm_ctx
            and not NON_LLM_HYDROGEN_RE.search(text)
            and re.search(
                r"\b(gemini|neon|carbon|argon|opus|fable|sonnet|astra|sol|luna|deepseek|claude|anthropic|deepmind|antigravity|codex)\b",
                full_context,
                re.I,
            )
        ):
            found.add("gemini-4-hydrogen")

    # 8. claude-sonnet-5.5
    if re.search(
        r"\b(sonnet\s*5\.5|sonnet\s*55|claude\s*5\.5\s*sonnet|claude-sonnet-5-5|sonnet-5\.5|5\.5\s*sonnet)\b",
        text,
        re.I,
    ):
        found.add("claude-sonnet-5.5")
    elif re.search(r"\bsonnet\b", text, re.I) and not re.search(
        r"\bsonnet\s*(3|3\.5|3\.6|3\.7|4|4\.5|4\.6|5\.0|5\.1|5\.2)\b", text, re.I
    ):
        if has_llm_ctx and re.search(
            r"\b(opus\s*5\.5|fable\s*5\.2|gemini\s*4|neon|carbon|hydrogen|gpt[- ]?6|astra|sol|luna|deepseek|4\.1\s*flash|haiku|claude)\b",
            full_context,
            re.I,
        ):
            found.add("claude-sonnet-5.5")

    # 9. gpt-6-luna
    if re.search(
        r"\b(gpt[- ]?6(?:\.2)?[- ]?luna|6\s*luna|luna\s*6|gpt\s+luna|gpt-6-luna)\b",
        text,
        re.I,
    ):
        found.add("gpt-6-luna")
    elif re.search(r"\bluna\b", text, re.I) and not re.search(
        r"\b(5\.6\s*luna|luna\s*5\.6|gpt[- ]?5\.6[- ]?luna)\b", text, re.I
    ):
        if (
            has_llm_ctx
            and not NON_LLM_LUNA_RE.search(text)
            and re.search(
                r"\b(gpt|openai|codex|terra|sol|astra|opus|sonnet|fable|haiku|gemini|neon|carbon|hydrogen|deepseek)\b",
                full_context,
                re.I,
            )
        ):
            found.add("gpt-6-luna")

    # 10. deepseek-v4.1-flash-1017
    if re.search(
        r"\b(deepseek[- ]?v?4\.1[- ]?flash(?:[- ]?1017)?|v?4\.1[- ]?flash(?:[- ]?1017)?|ds\s*4\.1\s*f(?:lash)?|deepseek[- ]?flash|deepseek\s+v?4\.1\s+1017|deepseek.*1017|1017.*flash)\b",
        text,
        re.I,
    ):
        found.add("deepseek-v4.1-flash-1017")
    elif re.search(r"\bdeepseek\b", text, re.I) and re.search(r"\b(flash|1017|4\.1)\b", full_context, re.I):
        if not re.search(r"\b(v3|v3\.1|v3\.2|r1|0731)\b", text, re.I):
            found.add("deepseek-v4.1-flash-1017")

    return sorted(found)


def fetch_json_with_retry(
    session: requests.Session, url: str, params: dict[str, Any] | None = None
) -> dict[str, Any]:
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


def run_search_spec(spec: tuple[str, int, int | None]) -> tuple[str, list[dict[str, Any]]]:
    query, min_ts, max_ts = spec
    session = requests.Session()
    session.headers.update({"User-Agent": "llm-anecdata-arena-harvester/1.0"})
    nf = f"created_at_i>={min_ts}"
    if max_ts is not None:
        nf += f",created_at_i<{max_ts}"

    hits: list[dict[str, Any]] = []
    page = 0
    while True:
        params = {
            "query": query,
            "numericFilters": nf,
            "hitsPerPage": 100,
            "page": page,
        }
        data = fetch_json_with_retry(session, ALGOLIA_SEARCH, params=params)
        page_hits = data.get("hits") or []
        hits.extend(page_hits)
        nb_pages = data.get("nbPages") or 0
        page += 1
        if page >= nb_pages or not page_hits or page >= 10:
            break
    label = f"{query}" if max_ts is None else f"{query}[{min_ts}..{max_ts}]"
    return label, hits


def fetch_story_tree(story_id: int) -> tuple[int, dict[str, Any]]:
    session = requests.Session()
    session.headers.update({"User-Agent": "llm-anecdata-arena-harvester/1.0"})
    data = fetch_json_with_retry(session, ALGOLIA_ITEM.format(item_id=story_id))
    return story_id, data


def flatten_tree(
    node: dict[str, Any],
    story_id: int,
    story_title: str,
    parent_text: str | None = None,
    out: list[dict[str, Any]] | None = None,
    min_ts: int = NOV_1_2026_TS,
) -> list[dict[str, Any]]:
    if out is None:
        out = []
    node_id = node.get("id")
    node_type = node.get("type")
    created_i = node.get("created_at_i") or 0
    author = node.get("author")
    raw_html = node.get("text") or ""
    text = clean_hn_html(raw_html)

    if node_type == "comment" and author and text and created_i >= min_ts:
        out.append(
            {
                "objectID": str(node_id),
                "item_type": "comment",
                "story_id": story_id,
                "story_title": story_title,
                "parent_id": node.get("parent_id"),
                "parent_text": (parent_text[:500] if parent_text else None),
                "author": author,
                "created_at": node.get("created_at") or ts_to_iso(created_i),
                "created_at_i": created_i,
                "url": f"https://news.ycombinator.com/item?id={node_id}",
                "text": text,
                "raw_html": raw_html,
                "source": "story_tree",
                "matched_queries": [f"tree:{story_id}"],
            }
        )
    elif node_type == "story" and author and created_i >= min_ts:
        full_story_text = f"{story_title}\n\n{text}".strip() if text else story_title
        out.append(
            {
                "objectID": str(node_id),
                "item_type": "story",
                "story_id": story_id,
                "story_title": story_title,
                "parent_id": None,
                "parent_text": None,
                "author": author,
                "created_at": node.get("created_at") or ts_to_iso(created_i),
                "created_at_i": created_i,
                "url": f"https://news.ycombinator.com/item?id={node_id}",
                "text": full_story_text,
                "raw_html": raw_html,
                "source": "story_tree",
                "matched_queries": [f"tree:{story_id}"],
            }
        )

    next_parent = text if node_type == "comment" and text else story_title
    for child in node.get("children") or []:
        flatten_tree(child, story_id, story_title, next_parent, out, min_ts=min_ts)
    return out


def run_wave2_carbon() -> None:
    """Incrementally fetch Gemini 4 Carbon items (>=2026-10-28) and append new ones to the candidate file."""
    existing_ids: set[str] = set()
    existing_records: list[dict[str, Any]] = []
    if RAW_OUT.exists():
        with RAW_OUT.open("r", encoding="utf-8") as f:
            for line in f:
                rec = json.loads(line)
                existing_ids.add(str(rec["objectID"]))
                existing_records.append(rec)
    print(f"Loaded {len(existing_ids)} existing records from {RAW_OUT} (will preserve untouched).")

    fetched: dict[str, dict[str, Any]] = {}

    print(f"Fetching {len(WAVE2_CARBON_STORY_IDS)} Wave-2 Carbon story trees...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        tree_futs = [ex.submit(fetch_story_tree, sid) for sid in WAVE2_CARBON_STORY_IDS]
        for fut in concurrent.futures.as_completed(tree_futs):
            sid, tree = fut.result()
            if not tree:
                print(f"  [WARN] Empty tree for story {sid}")
                continue
            stitle = clean_hn_html(tree.get("title") or "")
            items = flatten_tree(tree, sid, stitle, min_ts=OCT_28_2026_TS)
            for it in items:
                oid = it["objectID"]
                if oid not in fetched:
                    fetched[oid] = it
                else:
                    fetched[oid]["matched_queries"] = sorted(
                        set(fetched[oid]["matched_queries"]) | set(it["matched_queries"])
                    )
            print(f"  tree {sid}: {len(items):4d} items | {stitle[:60]}")

    print(f"\nRunning {len(WAVE2_CARBON_SEARCH_SPECS)} Wave-2 Carbon Algolia search_by_date queries...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        search_futs = [ex.submit(run_search_spec, spec) for spec in WAVE2_CARBON_SEARCH_SPECS]
        for fut in concurrent.futures.as_completed(search_futs):
            label, hits = fut.result()
            added = 0
            for h in hits:
                oid = str(h.get("objectID") or "")
                if not oid:
                    continue
                created_i = h.get("created_at_i") or 0
                if created_i < OCT_28_2026_TS:
                    continue
                author = h.get("author")
                if not author:
                    continue
                tags = h.get("_tags") or []
                is_comment = "comment" in tags or bool(h.get("comment_text"))
                raw_html = h.get("comment_text") or h.get("story_text") or ""
                text = clean_hn_html(raw_html)
                stitle = clean_hn_html(h.get("story_title") or h.get("title") or "")
                if not is_comment:
                    text = f"{stitle}\n\n{text}".strip() if text else stitle
                if not text:
                    continue
                sid = h.get("story_id") or (int(oid) if not is_comment and oid.isdigit() else None)
                if oid in fetched:
                    rec = fetched[oid]
                    if rec["source"] == "story_tree":
                        rec["source"] = "both"
                    if label not in rec["matched_queries"]:
                        rec["matched_queries"].append(label)
                    if not rec["story_title"] and stitle:
                        rec["story_title"] = stitle
                else:
                    fetched[oid] = {
                        "objectID": oid,
                        "item_type": "comment" if is_comment else "story",
                        "story_id": sid,
                        "story_title": stitle,
                        "parent_id": h.get("parent_id"),
                        "parent_text": None,
                        "author": author,
                        "created_at": h.get("created_at") or ts_to_iso(created_i),
                        "created_at_i": created_i,
                        "url": f"https://news.ycombinator.com/item?id={oid}",
                        "text": text,
                        "raw_html": raw_html,
                        "source": "search",
                        "matched_queries": [label],
                    }
                    added += 1
            print(f"  query {label:28s}: {len(hits):4d} hits ({added:4d} new)")

    new_candidates: list[dict[str, Any]] = []
    for rec in sorted(fetched.values(), key=lambda r: (r["created_at_i"], r["objectID"])):
        if rec["objectID"] in existing_ids:
            continue
        text = rec["text"]
        stitle = rec.get("story_title") or ""
        ptext = rec.get("parent_text") or ""
        full_ctx = f"{stitle}\n{ptext}\n{text}"

        self_models = detect_models_in_text(text, full_ctx, rec["created_at_i"])
        story_models = detect_models_in_text(stitle, full_ctx, rec["created_at_i"])
        parent_models = detect_models_in_text(ptext, full_ctx, rec["created_at_i"])
        all_ctx_models = sorted(set(self_models) | set(story_models) | set(parent_models))

        # Keep if text or story/parent context references gemini-4-carbon AND at least one model is detected in text
        if "gemini-4-carbon" not in all_ctx_models:
            continue
        if not self_models:
            continue

        rec["detected_models_self"] = self_models
        rec["detected_models_story"] = story_models
        rec["detected_models_parent"] = parent_models
        rec["detected_models_all"] = all_ctx_models
        new_candidates.append(rec)

    # Append strictly new records to RAW_OUT
    with RAW_OUT.open("a", encoding="utf-8") as f:
        for rec in new_candidates:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    # Compute combined Carbon multi-model candidate coverage across ALL records (existing + new)
    pair_counts: dict[tuple[str, str], int] = {}
    carbon_multi = 0
    for rec in existing_records + new_candidates:
        text = rec["text"]
        stitle = rec.get("story_title") or ""
        ptext = rec.get("parent_text") or ""
        full_ctx = f"{stitle}\n{ptext}\n{text}"
        all_m = sorted(
            set(detect_models_in_text(text, full_ctx, rec["created_at_i"]))
            | set(detect_models_in_text(stitle, full_ctx, rec["created_at_i"]))
            | set(detect_models_in_text(ptext, full_ctx, rec["created_at_i"]))
        )
        if "gemini-4-carbon" in all_m and len(all_m) >= 2:
            carbon_multi += 1
            for m in all_m:
                if m != "gemini-4-carbon":
                    p = tuple(sorted(["gemini-4-carbon", m]))
                    pair_counts[p] = pair_counts.get(p, 0) + 1

    print(f"\nAppended {len(new_candidates)} new Wave-2 Carbon records to {RAW_OUT} (total now {len(existing_ids) + len(new_candidates)}).")
    print(f"Total Carbon multi-model candidates (existing + new): {carbon_multi}")
    for (a, b), cnt in sorted(pair_counts.items(), key=lambda x: -x[1]):
        print(f"  {a:18s} vs {b:18s}: {cnt}")


def main() -> None:
    RAW_OUT.parent.mkdir(parents=True, exist_ok=True)
    records: dict[str, dict[str, Any]] = {}

    print(f"Fetching {len(STORY_IDS)} story trees concurrently...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        tree_futs = [ex.submit(fetch_story_tree, sid) for sid in STORY_IDS]
        for fut in concurrent.futures.as_completed(tree_futs):
            sid, tree = fut.result()
            if not tree:
                print(f"  [WARN] Empty tree for story {sid}")
                continue
            stitle = clean_hn_html(tree.get("title") or "")
            items = flatten_tree(tree, sid, stitle)
            for it in items:
                oid = it["objectID"]
                if oid not in records:
                    records[oid] = it
                else:
                    records[oid]["matched_queries"] = sorted(
                        set(records[oid]["matched_queries"]) | set(it["matched_queries"])
                    )
            print(f"  tree {sid}: {len(items):4d} items | {stitle[:60]}")

    print(f"\nRunning {len(SEARCH_SPECS)} Algolia search_by_date queries concurrently...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        search_futs = [ex.submit(run_search_spec, spec) for spec in SEARCH_SPECS]
        for fut in concurrent.futures.as_completed(search_futs):
            label, hits = fut.result()
            added = 0
            for h in hits:
                oid = str(h.get("objectID") or "")
                if not oid:
                    continue
                created_i = h.get("created_at_i") or 0
                if created_i < NOV_1_2026_TS:
                    continue
                author = h.get("author")
                if not author:
                    continue
                tags = h.get("_tags") or []
                is_comment = "comment" in tags or bool(h.get("comment_text"))
                raw_html = h.get("comment_text") or h.get("story_text") or ""
                text = clean_hn_html(raw_html)
                stitle = clean_hn_html(h.get("story_title") or h.get("title") or "")
                if not is_comment:
                    text = f"{stitle}\n\n{text}".strip() if text else stitle
                if not text:
                    continue
                sid = h.get("story_id") or (int(oid) if not is_comment and oid.isdigit() else None)
                if oid in records:
                    rec = records[oid]
                    if rec["source"] == "story_tree":
                        rec["source"] = "both"
                    if label not in rec["matched_queries"]:
                        rec["matched_queries"].append(label)
                    if not rec["story_title"] and stitle:
                        rec["story_title"] = stitle
                else:
                    records[oid] = {
                        "objectID": oid,
                        "item_type": "comment" if is_comment else "story",
                        "story_id": sid,
                        "story_title": stitle,
                        "parent_id": h.get("parent_id"),
                        "parent_text": None,
                        "author": author,
                        "created_at": h.get("created_at") or ts_to_iso(created_i),
                        "created_at_i": created_i,
                        "url": f"https://news.ycombinator.com/item?id={oid}",
                        "text": text,
                        "raw_html": raw_html,
                        "source": "search",
                        "matched_queries": [label],
                    }
                    added += 1
            print(f"  query {label:32s}: {len(hits):4d} hits ({added:4d} new)")

    # Filter & annotate candidate items
    candidates: list[dict[str, Any]] = []
    pair_counts: dict[tuple[str, str], int] = {}
    multi_model_count = 0

    for rec in sorted(records.values(), key=lambda r: (r["created_at_i"], r["objectID"])):
        text = rec["text"]
        stitle = rec.get("story_title") or ""
        ptext = rec.get("parent_text") or ""
        full_ctx = f"{stitle}\n{ptext}\n{text}"

        self_models = detect_models_in_text(text, full_ctx, rec["created_at_i"])
        story_models = detect_models_in_text(stitle, full_ctx, rec["created_at_i"])
        parent_models = detect_models_in_text(ptext, full_ctx, rec["created_at_i"])
        all_ctx_models = sorted(set(self_models) | set(story_models) | set(parent_models))

        # Launch replies may compare "this model" to "6.2" without naming Astra.
        if not self_models and "gpt-6.3-astra" not in all_ctx_models:
            continue

        rec["detected_models_self"] = self_models
        rec["detected_models_story"] = story_models
        rec["detected_models_parent"] = parent_models
        rec["detected_models_all"] = all_ctx_models
        candidates.append(rec)

        if len(all_ctx_models) >= 2:
            multi_model_count += 1
            for i in range(len(all_ctx_models)):
                for j in range(i + 1, len(all_ctx_models)):
                    pair = (all_ctx_models[i], all_ctx_models[j])
                    pair_counts[pair] = pair_counts.get(pair, 0) + 1

    with RAW_OUT.open("w", encoding="utf-8") as f:
        for rec in candidates:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"\nTotal unique fetched items: {len(records)}")
    print(f"Saved raw candidates to {RAW_OUT}: {len(candidates)}")
    print(f"Candidates with >=2 models (self+story+parent): {multi_model_count}")
    self_multi = sum(1 for c in candidates if len(c["detected_models_self"]) >= 2)
    print(f"Candidates with >=2 models in comment text itself: {self_multi}")
    print("\nCandidate pair coverage (self+story+parent):")
    for (a, b), cnt in sorted(pair_counts.items(), key=lambda x: -x[1]):
        print(f"  {a:18s} vs {b:18s}: {cnt}")


def run_wave3_10model() -> None:
    """Incrementally fetch Wave-3 models (Hydrogen, Sonnet 5.5, GPT-6 Luna, DeepSeek-V4.1-Flash-1017) and append new records to the candidate file."""
    WAVE3_MODELS = {
        "gemini-4-hydrogen",
        "claude-sonnet-5.5",
        "gpt-6-luna",
        "deepseek-v4.1-flash-1017",
    }
    existing_ids: set[str] = set()
    existing_records: list[dict[str, Any]] = []
    if RAW_OUT.exists():
        with RAW_OUT.open("r", encoding="utf-8") as f:
            for line in f:
                rec = json.loads(line)
                existing_ids.add(str(rec["objectID"]))
                existing_records.append(rec)
    print(f"Loaded {len(existing_ids)} existing records from {RAW_OUT} (will preserve untouched).")

    fetched: dict[str, dict[str, Any]] = {}

    print(f"Fetching {len(WAVE3_STORY_SPECS)} Wave-3 story trees...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        fut_map = {ex.submit(fetch_story_tree, sid): (sid, min_ts) for sid, min_ts in WAVE3_STORY_SPECS}
        for fut in concurrent.futures.as_completed(fut_map):
            sid, min_ts = fut_map[fut]
            _, tree = fut.result()
            if not tree:
                print(f"  [WARN] Empty tree for story {sid}")
                continue
            stitle = clean_hn_html(tree.get("title") or "")
            items = flatten_tree(tree, sid, stitle, min_ts=min_ts)
            for it in items:
                oid = it["objectID"]
                if oid not in fetched:
                    fetched[oid] = it
                else:
                    fetched[oid]["matched_queries"] = sorted(
                        set(fetched[oid]["matched_queries"]) | set(it["matched_queries"])
                    )
            print(f"  tree {sid}: {len(items):4d} items | {stitle[:60]}")

    print(f"\nRunning {len(WAVE3_SEARCH_SPECS)} Wave-3 Algolia search_by_date queries...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        search_futs = [ex.submit(run_search_spec, spec) for spec in WAVE3_SEARCH_SPECS]
        for fut in concurrent.futures.as_completed(search_futs):
            label, hits = fut.result()
            added = 0
            for h in hits:
                oid = str(h.get("objectID") or "")
                if not oid:
                    continue
                created_i = h.get("created_at_i") or 0
                if created_i < SEP_22_2026_TS:
                    continue
                author = h.get("author")
                if not author:
                    continue
                tags = h.get("_tags") or []
                is_comment = "comment" in tags or bool(h.get("comment_text"))
                raw_html = h.get("comment_text") or h.get("story_text") or ""
                text = clean_hn_html(raw_html)
                stitle = clean_hn_html(h.get("story_title") or h.get("title") or "")
                if not is_comment:
                    text = f"{stitle}\n\n{text}".strip() if text else stitle
                if not text:
                    continue
                sid = h.get("story_id") or (int(oid) if not is_comment and oid.isdigit() else None)
                if oid in fetched:
                    rec = fetched[oid]
                    if rec["source"] == "story_tree":
                        rec["source"] = "both"
                    if label not in rec["matched_queries"]:
                        rec["matched_queries"].append(label)
                    if not rec["story_title"] and stitle:
                        rec["story_title"] = stitle
                else:
                    fetched[oid] = {
                        "objectID": oid,
                        "item_type": "comment" if is_comment else "story",
                        "story_id": sid,
                        "story_title": stitle,
                        "parent_id": h.get("parent_id"),
                        "parent_text": None,
                        "author": author,
                        "created_at": h.get("created_at") or ts_to_iso(created_i),
                        "created_at_i": created_i,
                        "url": f"https://news.ycombinator.com/item?id={oid}",
                        "text": text,
                        "raw_html": raw_html,
                        "source": "search",
                        "matched_queries": [label],
                    }
                    added += 1
            print(f"  query {label:28s}: {len(hits):4d} hits ({added:4d} new)")

    new_candidates: list[dict[str, Any]] = []
    for rec in sorted(fetched.values(), key=lambda r: (r["created_at_i"], r["objectID"])):
        if rec["objectID"] in existing_ids:
            continue
        text = rec["text"]
        stitle = rec.get("story_title") or ""
        ptext = rec.get("parent_text") or ""
        full_ctx = f"{stitle}\n{ptext}\n{text}"

        self_models = detect_models_in_text(text, full_ctx, rec["created_at_i"])
        story_models = detect_models_in_text(stitle, full_ctx, rec["created_at_i"])
        parent_models = detect_models_in_text(ptext, full_ctx, rec["created_at_i"])
        all_ctx_models = sorted(set(self_models) | set(story_models) | set(parent_models))

        if not (set(all_ctx_models) & WAVE3_MODELS):
            continue
        if not self_models:
            continue

        rec["detected_models_self"] = self_models
        rec["detected_models_story"] = story_models
        rec["detected_models_parent"] = parent_models
        rec["detected_models_all"] = all_ctx_models
        new_candidates.append(rec)

    with RAW_OUT.open("a", encoding="utf-8") as f:
        for rec in new_candidates:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(
        f"\nAppended {len(new_candidates)} new Wave-3 records to {RAW_OUT} "
        f"(total now {len(existing_ids) + len(new_candidates)})."
    )


if __name__ == "__main__":
    if "--wave3-10model" in sys.argv:
        run_wave3_10model()
    elif "--wave2-carbon" in sys.argv:
        run_wave2_carbon()
    else:
        main()
