#!/usr/bin/env python3
"""
Bradley-Terry statistical fitting pipeline & interactive HTML Arena generator
for the LLM Anecdata Arena (Dec 2026 10-model unified linear rating).

Usage (from repository root):
  Self-test (unit tests + JS parity check in temp dir, no writes to repo):
    uv run --with numpy --with scipy python llm/scripts/fit_bradley_terry.py --self-test

  Full production run (reads llm/data/pairs_{hn,reddit,web}.jsonl -> llm/data, llm/outputs, docs/):
    uv run --with numpy --with scipy python llm/scripts/fit_bradley_terry.py
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html as html_lib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import numpy as np
from scipy.optimize import minimize, root
from scipy.special import expit, log_expit
from scipy.stats import chi2, pearsonr, spearmanr


# ---------------------------------------------------------------------------
# Canonical Constants & Metadata
# ---------------------------------------------------------------------------

MODELS: list[str] = [
    "gemini-4-neon",
    "gemini-4-carbon",
    "gemini-4-hydrogen",
    "claude-fable-5.2",
    "claude-opus-5.5",
    "claude-sonnet-5.5",
    "gpt-6.2-astra",
    "gpt-6.2-sol",
    "gpt-6-luna",
    "deepseek-v4.1-flash-1017",
]
MODEL_TO_IDX: dict[str, int] = {m: i for i, m in enumerate(MODELS)}
M: int = len(MODELS)

MODEL_META: dict[str, dict[str, Any]] = {
    "gemini-4-neon": {
        "label": "Gemini 4 Neon",
        "short": "Neon",
        "vendor": "Google DeepMind",
        "released": "Nov 2026",
        "color": "#2563eb",
        "price_input": 3.00,
        "price_output": 15.00,
        "price_output_promo": 15.00,
        "promo_before_date": None,
        "price_blended": 6.00,
        "verbosity_mult": 1.05,
        "speed_tps": 108.0,
        "latency_index": round(1000.0 * 1.05 / 108.0, 4),
        "effective_task_cost": round(15.00 * 1.05, 4),
        "effective_task_cost_promo": round(15.00 * 1.05, 4),
        "price_note": None,
    },
    "gemini-4-carbon": {
        "label": "Gemini 4 Carbon",
        "short": "Carbon",
        "vendor": "Google DeepMind",
        "released": "Oct/Nov 2026",
        "color": "#0d9488",
        "price_input": 4.00,
        "price_output": 20.00,
        "price_output_promo": 10.00,
        "promo_before_date": "2026-12-01",
        "price_blended": 8.00,
        "verbosity_mult": 1.70,
        "speed_tps": 38.0,
        "latency_index": round(1000.0 * 1.70 / 38.0, 4),
        "effective_task_cost": round(20.00 * 1.70, 4),
        "effective_task_cost_promo": round(10.00 * 1.70, 4),
        "price_note": "Nov 10-30 intro promo $2.00/$10.00 (date-matched in Step 2)",
    },
    "gemini-4-hydrogen": {
        "label": "Gemini 4 Hydrogen",
        "short": "Hydrogen",
        "vendor": "Google DeepMind",
        "released": "Nov 2026",
        "color": "#0284c7",
        "price_input": 1.50,
        "price_output": 7.50,
        "price_output_promo": 7.50,
        "promo_before_date": None,
        "price_blended": 3.00,
        "verbosity_mult": 0.90,
        "speed_tps": 150.0,
        "latency_index": round(1000.0 * 0.90 / 150.0, 4),
        "effective_task_cost": round(7.50 * 0.90, 4),
        "effective_task_cost_promo": round(7.50 * 0.90, 4),
        "price_note": None,
    },
    "claude-fable-5.2": {
        "label": "Claude Fable 5.2",
        "short": "Fable 5.2",
        "vendor": "Anthropic",
        "released": "Nov 2026",
        "color": "#7c3aed",
        "price_input": 8.00,
        "price_output": 40.00,
        "price_output_promo": 40.00,
        "promo_before_date": None,
        "price_blended": 16.00,
        "verbosity_mult": 1.85,
        "speed_tps": 95.0,
        "latency_index": round(1000.0 * 1.85 / 95.0, 4),
        "effective_task_cost": round(40.00 * 1.85, 4),
        "effective_task_cost_promo": round(40.00 * 1.85, 4),
        "price_note": None,
    },
    "claude-opus-5.5": {
        "label": "Claude Opus 5.5",
        "short": "Opus 5.5",
        "vendor": "Anthropic",
        "released": "Sep 2026",
        "color": "#d97706",
        "price_input": 4.00,
        "price_output": 20.00,
        "price_output_promo": 20.00,
        "promo_before_date": None,
        "price_blended": 8.00,
        "verbosity_mult": 1.20,
        "speed_tps": 83.0,
        "latency_index": round(1000.0 * 1.20 / 83.0, 4),
        "effective_task_cost": round(20.00 * 1.20, 4),
        "effective_task_cost_promo": round(20.00 * 1.20, 4),
        "price_note": None,
    },
    "claude-sonnet-5.5": {
        "label": "Claude Sonnet 5.5",
        "short": "Sonnet 5.5",
        "vendor": "Anthropic",
        "released": "Sep 2026",
        "color": "#ea580c",
        "price_input": 2.00,
        "price_output": 10.00,
        "price_output_promo": 10.00,
        "promo_before_date": None,
        "price_blended": 4.00,
        "verbosity_mult": 1.00,
        "speed_tps": 107.0,
        "latency_index": round(1000.0 * 1.00 / 107.0, 4),
        "effective_task_cost": round(10.00 * 1.00, 4),
        "effective_task_cost_promo": round(10.00 * 1.00, 4),
        "price_note": None,
    },
    "gpt-6.2-astra": {
        "label": "GPT-6.2 Astra",
        "short": "6.2 Astra",
        "vendor": "OpenAI",
        "released": "Nov 2026",
        "color": "#059669",
        "price_input": 8.00,
        "price_output": 40.00,
        "price_output_promo": 40.00,
        "promo_before_date": None,
        "price_blended": 16.00,
        "verbosity_mult": 1.55,
        "speed_tps": 44.0,
        "latency_index": round(1000.0 * 1.55 / 44.0, 4),
        "effective_task_cost": round(40.00 * 1.55, 4),
        "effective_task_cost_promo": round(40.00 * 1.55, 4),
        "price_note": None,
    },
    "gpt-6.2-sol": {
        "label": "GPT-6.2 Sol",
        "short": "6.2 Sol",
        "vendor": "OpenAI",
        "released": "Nov 2026",
        "color": "#e11d48",
        "price_input": 2.00,
        "price_output": 10.00,
        "price_output_promo": 10.00,
        "promo_before_date": None,
        "price_blended": 4.00,
        "verbosity_mult": 1.15,
        "speed_tps": 60.0,
        "latency_index": round(1000.0 * 1.15 / 60.0, 4),
        "effective_task_cost": round(10.00 * 1.15, 4),
        "effective_task_cost_promo": round(10.00 * 1.15, 4),
        "price_note": None,
    },
    "gpt-6-luna": {
        "label": "GPT-6 Luna",
        "short": "6 Luna",
        "vendor": "OpenAI",
        "released": "Sep 2026",
        "color": "#db2777",
        "price_input": 0.10,
        "price_output": 0.50,
        "price_output_promo": 0.50,
        "promo_before_date": None,
        "price_blended": 0.20,
        "verbosity_mult": 0.95,
        "speed_tps": 92.0,
        "latency_index": round(1000.0 * 0.95 / 92.0, 4),
        "effective_task_cost": round(0.50 * 0.95, 4),
        "effective_task_cost_promo": round(0.50 * 0.95, 4),
        "price_note": None,
    },
    "deepseek-v4.1-flash-1017": {
        "label": "DeepSeek-V4.1-Flash (1017)",
        "short": "DS V4.1 Flash",
        "vendor": "DeepSeek",
        "released": "Oct 2026",
        "color": "#4f46e5",
        "price_input": 0.30,
        "price_output": 1.20,
        "price_output_promo": 1.20,
        "promo_before_date": None,
        "price_blended": 0.525,
        "verbosity_mult": 1.00,
        "speed_tps": 137.0,
        "latency_index": round(1000.0 * 1.00 / 137.0, 4),
        "effective_task_cost": round(1.20 * 1.00, 4),
        "effective_task_cost_promo": round(1.20 * 1.00, 4),
        "price_note": "Peak; off-peak $0.15/$0.60",
    },
}

COST_KW: list[str] = [
    "price", "cost", "$", "cheap", "expensive", "quota", "bill", "worth",
    "afford", "budget", "limit", "burn", "pricing", "rate limit", "pricey",
    "free", "usage", "subscription", "max plan", "pro plan", "ultra",
    "credits", "waste", "overkill", "value", "economical", "bang for",
    "pay", "paid", "dollar", "cent",
]
SPEED_KW: list[str] = [
    "fast", "faster", "fastest", "slow", "slower", "slowest", "speed",
    "latency", "quick", "snappy", "wait", "waiting", "minutes", "seconds",
    "sluggish", "tok/s", "tps", "throughput", "forever", "stall", "stalls",
    "stalling", "hangs", "unusable", "horrible to use",
]
DAILY_KW: list[str] = [
    "daily", "driver", "default", "switched to", "moved to", "main model",
    "go-to", "everyday", "workhorse",
]

PURE_QUALITY_LAMBDA: float = 0.05


def classify_decision_driver(rec: dict[str, Any]) -> tuple[float, float, bool, str]:
    """
    Classify quote decision drivers into (cost_driver_w C_k, latency_driver_w L_k,
    is_pure_untimed_quality, driver_category).
    """
    txt = f"{rec.get('quote', '')} {rec.get('notes', '')}".lower()
    has_c = any(k in txt for k in COST_KW)
    has_s = any(k in txt for k in SPEED_KW)
    has_d = (rec.get("task_domain") == "overall") and any(k in txt for k in DAILY_KW)

    if rec.get("task_domain") == "speed_value":
        c_w = 1.0 if (has_c or not has_s) else 0.25
        l_w = 1.0 if (has_s or not has_c) else 0.25
    else:
        c_w = 1.0 if has_c else (0.40 if has_d else 0.0)
        l_w = 1.0 if has_s else (0.40 if has_d else 0.0)

    is_pure = (c_w == 0.0 and l_w == 0.0)
    if is_pure:
        cat = "pure_untimed_quality"
    elif c_w == 0.40 and l_w == 0.40:
        cat = "implicit_daily_workflow"
    elif c_w > 0.0 and l_w > 0.0:
        cat = "cost_and_latency"
    elif c_w > 0.0:
        cat = "cost_quota"
    else:
        cat = "speed_latency"
    return c_w, l_w, is_pure, cat

MIN_DATE: str = "2026-09-22"
MODEL_LAUNCH_DATES: dict[str, str] = {
    "claude-opus-5.5": "2026-09-22",
    "gpt-6-luna": "2026-09-22",
    "claude-sonnet-5.5": "2026-09-28",
    "deepseek-v4.1-flash-1017": "2026-10-17",
    "gemini-4-carbon": "2026-10-28",
    "claude-fable-5.2": "2026-11-09",
    "gemini-4-hydrogen": "2026-11-12",
    "gpt-6.2-astra": "2026-11-17",
    "gpt-6.2-sol": "2026-11-17",
    "gemini-4-neon": "2026-11-18",
}

ELO_BASE: float = 1500.0
ELO_SCALE: float = 400.0 / math.log(10.0)  # ~173.71779276130073

PRIMARY_LAMBDA: float = 0.02
DOMAIN_LAMBDA: float = 0.10
BOOTSTRAP_B: int = 2000
BOOTSTRAP_SEED: int = 20261208

REGIME_WEIGHTS: dict[str, dict[str, float]] = {
    "primary_downweighted": {
        "organic_forum": 1.00,
        "indie_low_follow": 0.85,
        "influencer_or_media": 0.20,
    },
    "organic_only": {
        "organic_forum": 1.00,
        "indie_low_follow": 0.00,
        "influencer_or_media": 0.00,
    },
    "organic_plus_indie": {
        "organic_forum": 1.00,
        "indie_low_follow": 0.85,
        "influencer_or_media": 0.00,
    },
    "unweighted_all": {
        "organic_forum": 1.00,
        "indie_low_follow": 1.00,
        "influencer_or_media": 1.00,
    },
}

REGIME_LABELS: dict[str, str] = {
    "primary_downweighted": "Primary Downweighted (1.0 / 0.85 / 0.20)",
    "organic_only": "Strict Organic Only (HN + Reddit + Dev Forums)",
    "organic_plus_indie": "Organic + Indie (Zero Influencer)",
    "unweighted_all": "Unweighted All-Web (1.0 All Tiers)",
    "hn_only": "Hacker News Only (Organic)",
    "reddit_only": "Reddit Only (Organic)",
}

PRIMARY_DOMAINS: list[str] = [
    "coding",
    "reasoning_architecture",
    "speed_value",
    "overall",
]
ALL_DOMAINS: list[str] = PRIMARY_DOMAINS + ["writing_general"]

SOURCE_PRIORITY: dict[str, int] = {
    "pairs_hn.jsonl": 3,
    "pairs_reddit.jsonl": 3,
    "pairs_web.jsonl": 1,
}

ANON_AUTHORS: set[str] = {
    "",
    "[deleted]",
    "deleted",
    "[removed]",
    "removed",
    "anonymous",
    "anon",
    "unknown",
    "none",
    "null",
    "n/a",
}

PLATFORM_TIER_FALLBACK: dict[str, str] = {
    "hn": "organic_forum",
    "reddit": "organic_forum",
    "cursor_forum": "organic_forum",
    "openai_forum": "organic_forum",
    "google_forum": "organic_forum",
    "github": "organic_forum",
    "indie_blog": "indie_low_follow",
    "x_low_follow": "indie_low_follow",
    "x_influencer": "influencer_or_media",
    "youtube_influencer": "influencer_or_media",
    "media_blog": "influencer_or_media",
}

TRACKING_QUERY_PARAMS: set[str] = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "fbclid",
    "gclid",
    "si",
    "ref",
    "ref_src",
    "ref_url",
}


# ---------------------------------------------------------------------------
# Normalization, Loading & Deduplication
# ---------------------------------------------------------------------------

def normalize_url(url: str) -> str:
    """Normalize URL for duplicate detection while keeping meaningful comment fragments."""
    raw = (url or "").strip()
    if not raw:
        return ""
    try:
        parts = urlsplit(raw)
    except ValueError:
        return raw.lower()
    scheme = (parts.scheme or "https").lower()
    netloc = parts.netloc.lower()
    if netloc in {"reddit.com", "old.reddit.com", "np.reddit.com", "m.reddit.com", "new.reddit.com"}:
        netloc = "www.reddit.com"
    elif netloc in {"twitter.com", "www.twitter.com", "mobile.twitter.com", "mobile.x.com", "www.x.com"}:
        netloc = "x.com"
    elif netloc == "youtu.be":
        netloc = "www.youtube.com"
    path = parts.path or ""
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    q_items = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=False)
        if k.lower() not in TRACKING_QUERY_PARAMS
    ]
    q_items.sort()
    query = urlencode(q_items)
    # Preserve meaningful comment anchors (e.g. GitHub #issuecomment-123, #discussioncomment-456)
    frag = parts.fragment.strip()
    if frag and not re.search(r"(comment|post|item|reply|msg)", frag, re.IGNORECASE):
        frag = ""
    return urlunsplit((scheme, netloc, path, query, frag))


def normalize_author(author: str, norm_url: str) -> str:
    """Normalize author handle; isolate anonymous/deleted accounts per URL."""
    s = (author or "").strip().lower()
    s = re.sub(r"^/?u/", "", s)
    s = s.lstrip("@").strip()
    if s in ANON_AUTHORS:
        h = hashlib.sha1(norm_url.encode("utf-8")).hexdigest()[:10]
        return f"anon_{h}"
    return s


def load_jsonl_pairs(paths: list[Path]) -> tuple[list[dict[str, Any]], list[str]]:
    """Load and validate raw pair records from harvester JSONL files."""
    records: list[dict[str, Any]] = []
    warnings: list[str] = []
    for path in paths:
        if not path.exists():
            raise FileNotFoundError(f"Missing required pair file: {path}")
        source_file = path.name
        with path.open("r", encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, start=1):
                stripped = line.strip()
                if not stripped:
                    continue
                try:
                    obj = json.loads(stripped)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Invalid JSON in {path}:{lineno}: {exc}") from exc

                ma = obj.get("model_a")
                mb = obj.get("model_b")
                if ma not in MODEL_TO_IDX or mb not in MODEL_TO_IDX:
                    raise ValueError(f"Non-canonical model in {path}:{lineno}: ({ma}, {mb})")
                if ma == mb:
                    raise ValueError(f"Self-comparison in {path}:{lineno}: {ma}")

                created_at = str(obj.get("created_at", "")).strip()
                date_str = created_at[:10]
                if not re.match(r"^\d{4}-\d{2}-\d{2}$", date_str):
                    raise ValueError(f"Invalid created_at in {path}:{lineno}: {created_at!r}")
                pair_gate = max(MIN_DATE, MODEL_LAUNCH_DATES[ma], MODEL_LAUNCH_DATES[mb])
                if date_str < pair_gate:
                    raise ValueError(
                        f"Pre-launch date in {path}:{lineno} ({obj.get('pair_id')}): "
                        f"{date_str} < gate {pair_gate} for ({ma}, {mb})"
                    )

                outcome = float(obj["outcome"])
                if not any(abs(outcome - v) < 1e-9 for v in (0.0, 0.5, 1.0)):
                    raise ValueError(f"Invalid outcome in {path}:{lineno}: {outcome}")
                outcome = 0.0 if outcome < 0.25 else (0.5 if outcome < 0.75 else 1.0)

                platform = str(obj.get("platform", "")).strip() or "unknown"
                source_tier = str(obj.get("source_tier", "")).strip()
                if source_tier not in REGIME_WEIGHTS["primary_downweighted"]:
                    inferred = PLATFORM_TIER_FALLBACK.get(
                        platform,
                        "influencer_or_media" if obj.get("is_influencer") else "organic_forum",
                    )
                    warnings.append(
                        f"{source_file}:{lineno} ({obj.get('pair_id')}): inferred source_tier={inferred} from platform={platform}"
                    )
                    source_tier = inferred

                expected_w = REGIME_WEIGHTS["primary_downweighted"][source_tier]
                raw_w = obj.get("weight_default")
                if raw_w is not None and abs(float(raw_w) - expected_w) > 1e-6:
                    warnings.append(
                        f"{source_file}:{lineno} ({obj.get('pair_id')}): weight_default={raw_w} differs from tier default {expected_w}; using tier weight map."
                    )

                rec = dict(obj)
                rec["outcome"] = outcome
                rec["platform"] = platform
                rec["source_tier"] = source_tier
                rec["is_influencer"] = bool(
                    obj.get("is_influencer", source_tier == "influencer_or_media")
                )
                rec["weight_default"] = expected_w
                rec["task_domain"] = str(obj.get("task_domain", "overall")).strip() or "overall"
                rec["strength"] = str(obj.get("strength", "slight_win")).strip() or (
                    "split_tie" if outcome == 0.5 else "slight_win"
                )
                rec["source_file"] = source_file
                rec["_load_order"] = len(records)
                records.append(rec)
    return records, warnings


def deduplicate_and_tag(
    raw_records: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Step 1: Deduplicate identical (normalized_url, sorted_pair) collisions across files,
            and accidental duplicates within the same file.
    Step 2: Tag every remaining record with canonical orientation, author_cluster_id,
            dedup_group_id, author_pair_count, and effective_vote_weight per regime.
    """
    # Precompute keys
    enriched: list[dict[str, Any]] = []
    for r in raw_records:
        m1, m2 = sorted((r["model_a"], r["model_b"]))
        canon_out = r["outcome"] if r["model_a"] == m1 else (1.0 - r["outcome"])
        norm_url = normalize_url(r.get("url", ""))
        author_key = normalize_author(str(r.get("author", "")), norm_url)
        rec = dict(r)
        rec["_norm_url"] = norm_url
        rec["_author_key"] = author_key
        rec["sorted_pair"] = [m1, m2]
        rec["canonical_outcome"] = canon_out
        rec["author_cluster_id"] = f"{rec['platform']}:{author_key}"
        rec["dedup_group_id"] = f"{rec['platform']}:{author_key}:{m1}__vs__{m2}"
        enriched.append(rec)

    def record_priority(rec: dict[str, Any]) -> tuple[int, float, int, int]:
        return (
            SOURCE_PRIORITY.get(rec["source_file"], 0),
            float(rec["weight_default"]),
            len(str(rec.get("quote", ""))),
            -int(rec["_load_order"]),
        )

    # Step 1A: Cross-file (norm_url, sorted_pair) collisions
    by_url_pair: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for rec in enriched:
        key = (rec["_norm_url"], rec["sorted_pair"][0], rec["sorted_pair"][1])
        by_url_pair[key].append(rec)

    kept_after_url_dedup: list[dict[str, Any]] = []
    cross_file_removed: list[dict[str, Any]] = []
    within_file_removed: list[dict[str, Any]] = []
    same_url_multi_author_kept = 0
    same_url_multi_domain_kept = 0

    for key, bucket in by_url_pair.items():
        if len(bucket) == 1:
            kept_after_url_dedup.append(bucket[0])
            continue

        distinct_files = {r["source_file"] for r in bucket}
        if len(distinct_files) > 1:
            # Cross-file collision on identical (url, sorted_pair): keep single highest-priority record
            bucket_sorted = sorted(bucket, key=record_priority, reverse=True)
            winner = bucket_sorted[0]
            kept_after_url_dedup.append(winner)
            for loser in bucket_sorted[1:]:
                cross_file_removed.append(
                    {
                        "dropped_pair_id": loser.get("pair_id"),
                        "kept_pair_id": winner.get("pair_id"),
                        "dropped_file": loser["source_file"],
                        "kept_file": winner["source_file"],
                        "url": key[0],
                        "sorted_pair": [key[1], key[2]],
                    }
                )
        else:
            # Same file: group by (author_key) first so multi-author forum pages without anchors survive
            by_auth: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for r in bucket:
                by_auth[r["_author_key"]].append(r)
            if len(by_auth) > 1:
                same_url_multi_author_kept += len(by_auth) - 1
            for _, auth_bucket in by_auth.items():
                if len(auth_bucket) == 1:
                    kept_after_url_dedup.append(auth_bucket[0])
                    continue
                # Deduplicate identical domain or identical outcome/quote within same URL+author+pair
                # Keep distinct domains ONLY if author gave genuinely different outcomes per domain
                seen_domains: dict[str, dict[str, Any]] = {}
                for r in sorted(auth_bucket, key=record_priority, reverse=True):
                    dom = r["task_domain"]
                    if dom in seen_domains:
                        within_file_removed.append(
                            {
                                "dropped_pair_id": r.get("pair_id"),
                                "kept_pair_id": seen_domains[dom].get("pair_id"),
                                "file": r["source_file"],
                                "reason": "same_url_author_pair_domain",
                            }
                        )
                    else:
                        # Check if another domain already exists with identical outcome
                        same_out = [
                            existing
                            for existing in seen_domains.values()
                            if abs(existing["canonical_outcome"] - r["canonical_outcome"]) < 1e-9
                        ]
                        if same_out:
                            within_file_removed.append(
                                {
                                    "dropped_pair_id": r.get("pair_id"),
                                    "kept_pair_id": same_out[0].get("pair_id"),
                                    "file": r["source_file"],
                                    "reason": "same_url_author_pair_same_outcome",
                                }
                            )
                        else:
                            seen_domains[dom] = r
                if len(seen_domains) > 1:
                    same_url_multi_domain_kept += len(seen_domains) - 1
                kept_after_url_dedup.extend(seen_domains.values())

    # Restore deterministic load order
    kept_after_url_dedup.sort(key=lambda r: r["_load_order"])

    # Step 2: Author-pair cluster tagging & effective weights for every regime
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rec in kept_after_url_dedup:
        groups[rec["dedup_group_id"]].append(rec)

    multi_comment_groups = 0
    rows_collapsed_in_author_dedup = 0
    for gid, rows in groups.items():
        if len(rows) > 1:
            multi_comment_groups += 1
            rows_collapsed_in_author_dedup += len(rows) - 1

        # Compute per-regime effective_vote_weight per row so sum over group == max active weight
        regime_row_weights: dict[str, list[float]] = {}
        for rname, wmap in REGIME_WEIGHTS.items():
            raw_ws = [wmap[r["source_tier"]] for r in rows]
            active_indices = [idx for idx, w in enumerate(raw_ws) if w > 0.0]
            out_ws = [0.0] * len(rows)
            if active_indices:
                g_weight = max(raw_ws[idx] for idx in active_indices)
                per_row = g_weight / len(active_indices)
                for idx in active_indices:
                    out_ws[idx] = per_row
            regime_row_weights[rname] = out_ws

        for idx, rec in enumerate(rows):
            rec["author_pair_count"] = len(rows)
            rec["effective_vote_weights"] = {
                rname: round(regime_row_weights[rname][idx], 10)
                for rname in REGIME_WEIGHTS
            }
            rec["effective_vote_weight"] = rec["effective_vote_weights"]["primary_downweighted"]
            c_w, l_w, is_pure, driver_cat = classify_decision_driver(rec)
            rec["cost_driver_w"] = c_w
            rec["latency_driver_w"] = l_w
            rec["is_pure_untimed_quality"] = is_pure
            rec["driver_category"] = driver_cat
            rec["is_cost_salient"] = bool(c_w > 0.0)

    # Clean internal helper keys before returning
    clean_records: list[dict[str, Any]] = []
    for rec in kept_after_url_dedup:
        out = {k: v for k, v in rec.items() if not k.startswith("_")}
        clean_records.append(out)

    dedup_stats = {
        "raw_input_rows": len(raw_records),
        "cross_file_url_pair_collisions_removed": len(cross_file_removed),
        "within_file_url_pair_collisions_removed": len(within_file_removed),
        "post_url_dedup_rows": len(clean_records),
        "unique_author_pair_groups": len(groups),
        "multi_comment_author_pair_groups": multi_comment_groups,
        "extra_rows_downweighted_by_author_pair_cap": rows_collapsed_in_author_dedup,
        "unique_author_clusters": len({r["author_cluster_id"] for r in clean_records}),
        "same_url_multi_author_kept": same_url_multi_author_kept,
        "same_url_multi_domain_kept": same_url_multi_domain_kept,
        "cross_file_collision_details": cross_file_removed,
        "within_file_collision_details": within_file_removed,
    }
    return clean_records, dedup_stats


# ---------------------------------------------------------------------------
# Bradley-Terry Mathematics (Exact Sufficient-Statistic Newton-Raphson)
# ---------------------------------------------------------------------------

def build_win_matrix_from_records(
    records: list[dict[str, Any]],
    regime_weights: dict[str, float],
    author_dedup: bool = True,
) -> tuple[np.ndarray, dict[str, np.ndarray], dict[str, Any]]:
    """
    Build the MxM (10x10) weighted fractional win matrix W (W[i,j] = weighted wins of i over j),
    plus per-author-cluster matrices {author_cluster_id: W_c} for cluster bootstrap,
    and count statistics.
    """
    W_total = np.zeros((M, M), dtype=np.float64)
    cluster_W: dict[str, np.ndarray] = {}

    raw_counts = np.zeros((M, M, 3), dtype=np.int64)  # [wins_i, ties, losses_i]
    group_counts = np.zeros((M, M), dtype=np.int64)
    model_raw_n = np.zeros(M, dtype=np.int64)
    model_group_n = np.zeros(M, dtype=np.int64)
    model_authors: list[set[str]] = [set() for _ in range(M)]

    active_rows = [r for r in records if regime_weights.get(r["source_tier"], 0.0) > 0.0]

    if author_dedup:
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in active_rows:
            grouped[r["dedup_group_id"]].append(r)

        for gid, rows in grouped.items():
            m1, m2 = rows[0]["sorted_pair"]
            i, j = MODEL_TO_IDX[m1], MODEL_TO_IDX[m2]
            cid = rows[0]["author_cluster_id"]

            g_weight = max(regime_weights[r["source_tier"]] for r in rows)
            mean_y = sum(r["canonical_outcome"] for r in rows) / len(rows)

            w_ij = g_weight * mean_y
            w_ji = g_weight * (1.0 - mean_y)

            W_total[i, j] += w_ij
            W_total[j, i] += w_ji

            if cid not in cluster_W:
                cluster_W[cid] = np.zeros((M, M), dtype=np.float64)
            cluster_W[cid][i, j] += w_ij
            cluster_W[cid][j, i] += w_ji

            group_counts[i, j] += 1
            group_counts[j, i] += 1
            model_group_n[i] += 1
            model_group_n[j] += 1
            model_authors[i].add(cid)
            model_authors[j].add(cid)

            for r in rows:
                y = r["canonical_outcome"]
                model_raw_n[i] += 1
                model_raw_n[j] += 1
                if y > 0.75:
                    raw_counts[i, j, 0] += 1
                    raw_counts[j, i, 2] += 1
                elif y < 0.25:
                    raw_counts[i, j, 2] += 1
                    raw_counts[j, i, 0] += 1
                else:
                    raw_counts[i, j, 1] += 1
                    raw_counts[j, i, 1] += 1
    else:
        for r in active_rows:
            m1, m2 = r["sorted_pair"]
            i, j = MODEL_TO_IDX[m1], MODEL_TO_IDX[m2]
            cid = r["author_cluster_id"]
            w = regime_weights[r["source_tier"]]
            y = r["canonical_outcome"]

            W_total[i, j] += w * y
            W_total[j, i] += w * (1.0 - y)

            if cid not in cluster_W:
                cluster_W[cid] = np.zeros((M, M), dtype=np.float64)
            cluster_W[cid][i, j] += w * y
            cluster_W[cid][j, i] += w * (1.0 - y)

            group_counts[i, j] += 1
            group_counts[j, i] += 1
            model_group_n[i] += 1
            model_group_n[j] += 1
            model_raw_n[i] += 1
            model_raw_n[j] += 1
            model_authors[i].add(cid)
            model_authors[j].add(cid)

            if y > 0.75:
                raw_counts[i, j, 0] += 1
                raw_counts[j, i, 2] += 1
            elif y < 0.25:
                raw_counts[i, j, 2] += 1
                raw_counts[j, i, 0] += 1
            else:
                raw_counts[i, j, 1] += 1
                raw_counts[j, i, 1] += 1

    stats = {
        "active_raw_rows": len(active_rows),
        "active_author_pair_votes": int(group_counts.sum() // 2),
        "active_unique_authors": len(cluster_W),
        "total_weight": float(W_total.sum()),
        "raw_counts": raw_counts,
        "group_counts": group_counts,
        "model_raw_n": model_raw_n,
        "model_group_n": model_group_n,
        "model_unique_authors": np.array([len(s) for s in model_authors], dtype=np.int64),
    }
    return W_total, cluster_W, stats


def bt_loglik_grad_hess(
    beta: np.ndarray, W: np.ndarray, lam: float
) -> tuple[float, np.ndarray, np.ndarray]:
    """
    Compute penalized Bradley-Terry log-likelihood L_lam(beta),
    analytic gradient g = dL/dbeta, and negative Hessian H = -d^2L/dbeta^2.

    L_lam(beta) = sum_{i != j} W[i,j] * log(sigma(beta_i - beta_j)) - (lam/2) * sum_i beta_i^2
    """
    diff = beta[:, None] - beta[None, :]  # diff[i, j] = beta_i - beta_j
    log_p = log_expit(diff)
    p = expit(diff)

    ll_data = float(np.sum(W * log_p))
    ll = ll_data - 0.5 * lam * float(np.dot(beta, beta))

    N = W + W.T  # symmetric total pair weights (diag is 0)
    # Gradient: for each i, sum_{j != i} (W[i, j] - N[i, j] * p[i, j]) - lam * beta_i
    # Check: for pair (i,j), W[i,j]*(1 - p_ij) - W[j,i]*p_ij = W[i,j] - (W[i,j]+W[j,i])*p_ij
    np.fill_diagonal(N, 0.0)
    grad = np.sum(W - N * p, axis=1) - lam * beta

    # Negative Hessian: off-diag H[i,j] = -N[i,j] * p[i,j] * (1 - p[i,j])
    V = N * p * (1.0 - p)
    np.fill_diagonal(V, 0.0)
    H = -V
    np.fill_diagonal(H, np.sum(V, axis=1) + lam)

    return ll, grad, H


def strongly_connected_components(W: np.ndarray, eps: float = 1e-12) -> list[list[int]]:
    """Tarjan's SCC algorithm on directed win graph (edge i -> j iff W[i, j] > eps)."""
    n = W.shape[0]
    index_counter = [0]
    stack: list[int] = []
    on_stack = [False] * n
    index = [-1] * n
    lowlink = [0] * n
    sccs: list[list[int]] = []

    def strongconnect(v: int) -> None:
        index[v] = index_counter[0]
        lowlink[v] = index_counter[0]
        index_counter[0] += 1
        stack.append(v)
        on_stack[v] = True

        for w in range(n):
            if v == w or W[v, w] <= eps:
                continue
            if index[w] == -1:
                strongconnect(w)
                lowlink[v] = min(lowlink[v], lowlink[w])
            elif on_stack[w]:
                lowlink[v] = min(lowlink[v], index[w])

        if lowlink[v] == index[v]:
            comp: list[int] = []
            while True:
                w = stack.pop()
                on_stack[w] = False
                comp.append(w)
                if w == v:
                    break
            sccs.append(sorted(comp))

    for v in range(n):
        if index[v] == -1:
            strongconnect(v)
    return sccs


def undirected_connected_components(W: np.ndarray, eps: float = 1e-12) -> list[list[int]]:
    """Find connected components of the undirected comparison graph (W + W.T > eps)."""
    n = W.shape[0]
    N = W + W.T
    visited = [False] * n
    comps: list[list[int]] = []
    for start in range(n):
        if visited[start]:
            continue
        comp: list[int] = []
        queue = [start]
        visited[start] = True
        while queue:
            u = queue.pop()
            comp.append(u)
            for v in range(n):
                if not visited[v] and N[u, v] > eps:
                    visited[v] = True
                    queue.append(v)
        comps.append(sorted(comp))
    return comps


def diagnose_connectivity(W: np.ndarray) -> dict[str, Any]:
    """Check undirected connectivity and directed strong connectivity (Ford condition)."""
    u_comps = undirected_connected_components(W)
    sccs = strongly_connected_components(W)
    n_models = W.shape[0]

    notes: list[str] = []
    for i in range(n_models):
        wins_i = float(np.sum(W[i, :]))
        losses_i = float(np.sum(W[:, i]))
        tot_i = wins_i + losses_i
        if tot_i <= 1e-12:
            notes.append(f"{MODELS[i]}: 0 comparisons (isolated node)")
        elif wins_i <= 1e-12:
            notes.append(f"{MODELS[i]}: 0% win rate ({wins_i:.2f}/{tot_i:.2f}) -> unpenalized beta -> -inf")
        elif losses_i <= 1e-12:
            notes.append(f"{MODELS[i]}: 100% win rate ({wins_i:.2f}/{tot_i:.2f}) -> unpenalized beta -> +inf")

    is_strongly_connected = len(sccs) == 1 and len(sccs[0]) == n_models
    if not is_strongly_connected and not notes:
        notes.append(
            "Directed win graph is reducible (quasi-complete separation between subsets): "
            + ", ".join("[" + ", ".join(MODELS[i] for i in c) + "]" for c in sccs)
        )

    return {
        "undirected_connected": len(u_comps) == 1 and len(u_comps[0]) == n_models,
        "strongly_connected": is_strongly_connected,
        "undirected_components": [[MODELS[i] for i in c] for c in u_comps],
        "strongly_connected_components": [[MODELS[i] for i in c] for c in sccs],
        "separation_notes": notes,
    }


def fit_bt_newton(
    W: np.ndarray,
    lam: float = PRIMARY_LAMBDA,
    tol: float = 1e-12,
    max_iter: int = 100,
) -> dict[str, Any]:
    """
    Solve weighted Bradley-Terry MLE via damped Newton-Raphson with backtracking line search.
    For lam == 0.0, verifies directed strong connectivity (Ford condition) first.
    Returns beta (zero-sum), elo, exp_beta, diagnostics, and constrained Fisher SEs.
    """
    n = W.shape[0]
    conn = diagnose_connectivity(W)

    if lam == 0.0 and not conn["strongly_connected"]:
        return {
            "lambda": lam,
            "converged": False,
            "mle_finite": False,
            "connectivity": conn,
            "iterations": 0,
            "grad_inf_norm": None,
            "beta_sum": None,
            "log_likelihood": None,
            "penalized_log_likelihood": None,
            "null_log_likelihood": float(-0.5 * np.sum(W + W.T) * math.log(2.0)),
            "mcfadden_r2": None,
            "beta": None,
            "exp_beta": None,
            "elo": None,
            "beta_se_fisher": None,
            "elo_se_fisher": None,
        }

    beta = np.zeros(n, dtype=np.float64)
    ones_mat = np.ones((n, n), dtype=np.float64)
    converged = False
    iters = 0

    for it in range(1, max_iter + 1):
        iters = it
        ll, grad, H = bt_loglik_grad_hess(beta, W, lam)
        g_norm = float(np.max(np.abs(grad)))
        if g_norm < tol:
            converged = True
            break

        # For lam == 0, add rank-1 gauge projection 1*1^T so H_reg is SPD on R^n
        # and preserves exact zero-sum Newton step (since 1^T g = 0 => 1^T step = 0).
        H_sys = H if lam > 0.0 else (H + ones_mat)
        try:
            step = np.linalg.solve(H_sys, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H_sys + 1e-9 * np.eye(n), grad, rcond=None)[0]

        if lam == 0.0:
            step = step - np.mean(step)

        # Backtracking Armijo line search
        slope = float(np.dot(grad, step))
        if slope <= 0.0:
            step = grad
            slope = float(np.dot(grad, step))

        alpha = 1.0
        while alpha > 1e-12:
            beta_new = beta + alpha * step
            if lam == 0.0:
                beta_new = beta_new - np.mean(beta_new)
            ll_new, _, _ = bt_loglik_grad_hess(beta_new, W, lam)
            if ll_new >= ll + 1e-4 * alpha * slope - 1e-15:
                beta = beta_new
                break
            alpha *= 0.5
        else:
            beta = beta + alpha * step
            if lam == 0.0:
                beta = beta - np.mean(beta)

    # Final exact re-centering & diagnostics
    beta = beta - np.mean(beta)
    ll_pen, grad, H = bt_loglik_grad_hess(beta, W, lam)
    ll_data, _, _ = bt_loglik_grad_hess(beta, W, 0.0)
    g_norm = float(np.max(np.abs(grad)))
    if g_norm < max(tol, 1e-10):
        converged = True

    total_w = float(np.sum(W))
    null_ll = -total_w * math.log(2.0)
    mcfadden_r2 = (1.0 - ll_data / null_ll) if abs(null_ll) > 1e-12 else 0.0

    # Analytic constrained Fisher covariance on zero-sum subspace (Q: n x (n-1) orthonormal basis of 1^perp)
    beta_se_fisher = np.full(n, np.nan, dtype=np.float64)
    try:
        # Construct orthonormal basis for {x : sum(x) = 0} via SVD of (I - 11^T/n)
        P = np.eye(n) - np.ones((n, n)) / n
        u_svd, s_svd, _ = np.linalg.svd(P)
        Q = u_svd[:, s_svd > 0.5]  # shape (n, n-1)
        H_sub = Q.T @ H @ Q
        cov_sub = np.linalg.inv(H_sub)
        cov_full = Q @ cov_sub @ Q.T
        beta_se_fisher = np.sqrt(np.maximum(np.diag(cov_full), 0.0))
    except np.linalg.LinAlgError:
        pass

    elo = ELO_BASE + ELO_SCALE * beta
    elo_se_fisher = ELO_SCALE * beta_se_fisher

    return {
        "lambda": lam,
        "converged": converged,
        "mle_finite": True,
        "connectivity": conn,
        "iterations": iters,
        "grad_inf_norm": g_norm,
        "beta_sum": float(np.sum(beta)),
        "log_likelihood": ll_data,
        "penalized_log_likelihood": ll_pen,
        "null_log_likelihood": null_ll,
        "mcfadden_r2": mcfadden_r2,
        "beta": beta,
        "exp_beta": np.exp(beta),
        "elo": elo,
        "beta_se_fisher": beta_se_fisher,
        "elo_se_fisher": elo_se_fisher,
    }


def fit_bt_newton_fast(W: np.ndarray, lam: float) -> np.ndarray:
    """Fast Newton-Raphson returning only zero-sum beta vector (for bootstrap loop)."""
    n = W.shape[0]
    beta = np.zeros(n, dtype=np.float64)
    N = W + W.T
    np.fill_diagonal(N, 0.0)
    eye_lam = lam * np.eye(n, dtype=np.float64)

    for _ in range(40):
        diff = beta[:, None] - beta[None, :]
        p = expit(diff)
        grad = np.sum(W - N * p, axis=1) - lam * beta
        if float(np.max(np.abs(grad))) < 1e-11:
            break
        V = N * p * (1.0 - p)
        np.fill_diagonal(V, 0.0)
        H = -V + eye_lam
        np.fill_diagonal(H, np.sum(V, axis=1) + lam)
        step = np.linalg.solve(H, grad)
        # Damping only if step is huge
        max_step = float(np.max(np.abs(step)))
        if max_step > 4.0:
            step *= 4.0 / max_step
        beta = beta + step

    beta = beta - np.mean(beta)
    return beta


def author_clustered_bootstrap(
    cluster_W: dict[str, np.ndarray],
    lam: float = PRIMARY_LAMBDA,
    B: int = BOOTSTRAP_B,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """
    Run B author-clustered bootstrap resamples (resampling unique (platform, author)
    clusters with replacement). Returns 95% CIs on beta & Elo, rank probability matrix,
    expected rank, and pairwise win-probability CIs.
    """
    cids = sorted(cluster_W.keys())
    C = len(cids)
    if C == 0:
        return {
            "B": 0,
            "n_clusters": 0,
            "seed": seed,
            "beta_ci_low": np.zeros(M),
            "beta_ci_high": np.zeros(M),
            "beta_se": np.zeros(M),
            "elo_ci_low": np.full(M, ELO_BASE),
            "elo_ci_high": np.full(M, ELO_BASE),
            "elo_se": np.zeros(M),
            "rank_probs": np.full((M, M), 1.0 / M),
            "expected_rank": np.full(M, (M + 1) / 2.0),
            "pairwise_prob_ci_low": np.full((M, M), 0.5),
            "pairwise_prob_ci_high": np.full((M, M), 0.5),
            "pairwise_prob_beats": np.full((M, M), 0.5),
        }

    # Stack cluster win matrices as (C, M*M) for single BLAS draw generation
    W_stack = np.stack([cluster_W[cid].reshape(-1) for cid in cids], axis=0)  # (C, M*M)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(np.float64)  # (B, C)
    W_boot_flat = counts @ W_stack  # (B, M*M)

    beta_boot = np.empty((B, M), dtype=np.float64)
    for b in range(B):
        beta_boot[b] = fit_bt_newton_fast(W_boot_flat[b].reshape(M, M), lam)

    elo_boot = ELO_BASE + ELO_SCALE * beta_boot

    beta_ci_low, beta_ci_high = np.percentile(beta_boot, [2.5, 97.5], axis=0)
    elo_ci_low, elo_ci_high = np.percentile(elo_boot, [2.5, 97.5], axis=0)
    beta_se = np.std(beta_boot, axis=0, ddof=1)
    elo_se = np.std(elo_boot, axis=0, ddof=1)

    # Rank probabilities: P(rank(model i) == r) for r in 1..M
    # Break exact numerical ties symmetrically using tiny deterministic jitter
    jitter = rng.normal(0.0, 1e-13, size=beta_boot.shape)
    order = np.argsort(-(beta_boot + jitter), axis=1)  # (B, M), index of rank r at col r
    rank_probs = np.zeros((M, M), dtype=np.float64)
    for r in range(M):
        np.add.at(rank_probs[:, r], order[:, r], 1.0)
    rank_probs /= float(B)
    expected_rank = rank_probs @ np.arange(1, M + 1, dtype=np.float64)

    # Pairwise fitted win probability CIs and P(beta_i > beta_j)
    diffs = beta_boot[:, :, None] - beta_boot[:, None, :]  # (B, M, M)
    probs = expit(diffs)
    pw_low = np.percentile(probs, 2.5, axis=0)
    pw_high = np.percentile(probs, 97.5, axis=0)
    pw_beats = np.mean(diffs > 1e-12, axis=0) + 0.5 * np.mean(np.abs(diffs) <= 1e-12, axis=0)
    np.fill_diagonal(pw_low, np.nan)
    np.fill_diagonal(pw_high, np.nan)
    np.fill_diagonal(pw_beats, np.nan)

    return {
        "B": B,
        "n_clusters": C,
        "seed": seed,
        "beta_ci_low": beta_ci_low,
        "beta_ci_high": beta_ci_high,
        "beta_se": beta_se,
        "elo_ci_low": elo_ci_low,
        "elo_ci_high": elo_ci_high,
        "elo_se": elo_se,
        "rank_probs": rank_probs,
        "expected_rank": expected_rank,
        "pairwise_prob_ci_low": pw_low,
        "pairwise_prob_ci_high": pw_high,
        "pairwise_prob_beats": pw_beats,
    }


def compute_brier_and_accuracy(
    records: list[dict[str, Any]],
    beta: np.ndarray,
    regime_weights: dict[str, float],
    author_dedup: bool = True,
) -> dict[str, Any]:
    """Compute weighted Brier score and directional accuracy against fitted BT probs."""
    active_rows = [r for r in records if regime_weights.get(r["source_tier"], 0.0) > 0.0]
    if not active_rows:
        return {"brier_score": None, "weighted_accuracy": None, "non_tie_weight": 0.0}

    brier_num = 0.0
    brier_den = 0.0
    acc_num = 0.0
    acc_den = 0.0

    if author_dedup:
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in active_rows:
            grouped[r["dedup_group_id"]].append(r)
        items = []
        for rows in grouped.values():
            m1, m2 = rows[0]["sorted_pair"]
            w = max(regime_weights[r["source_tier"]] for r in rows)
            y = sum(r["canonical_outcome"] for r in rows) / len(rows)
            items.append((MODEL_TO_IDX[m1], MODEL_TO_IDX[m2], y, w))
    else:
        items = [
            (
                MODEL_TO_IDX[r["sorted_pair"][0]],
                MODEL_TO_IDX[r["sorted_pair"][1]],
                r["canonical_outcome"],
                regime_weights[r["source_tier"]],
            )
            for r in active_rows
        ]

    for i, j, y, w in items:
        p = float(expit(beta[i] - beta[j]))
        brier_num += w * (y - p) ** 2
        brier_den += w
        if abs(y - 0.5) > 1e-9:
            pred_win = 1.0 if p > 0.5 else (0.0 if p < 0.5 else 0.5)
            acc_num += w * (1.0 if abs(pred_win - (1.0 if y > 0.5 else 0.0)) < 1e-9 else (0.5 if pred_win == 0.5 else 0.0))
            acc_den += w

    return {
        "brier_score": (brier_num / brier_den) if brier_den > 0 else None,
        "weighted_accuracy": (acc_num / acc_den) if acc_den > 0 else None,
        "non_tie_weight": acc_den,
    }


def serialize_regime_fit(
    records: list[dict[str, Any]],
    regime_name: str,
    regime_weights: dict[str, float],
    lam: float = PRIMARY_LAMBDA,
    author_dedup: bool = True,
    run_bootstrap: bool = True,
    run_unpenalized: bool = True,
    B: int = BOOTSTRAP_B,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """Run full Bradley-Terry fit (ridge + optional bootstrap + optional exact MLE) for a regime."""
    W, cluster_W, stats = build_win_matrix_from_records(records, regime_weights, author_dedup=author_dedup)
    ridge = fit_bt_newton(W, lam=lam)
    boot = (
        author_clustered_bootstrap(cluster_W, lam=lam, B=B, seed=seed)
        if run_bootstrap
        else None
    )
    unpen = fit_bt_newton(W, lam=0.0) if run_unpenalized else None
    cal = compute_brier_and_accuracy(records, ridge["beta"], regime_weights, author_dedup=author_dedup)

    beta = ridge["beta"]
    elo = ridge["elo"]
    exp_beta = ridge["exp_beta"]

    # Order observed models by ridge beta descending, placing any n=0 models last
    obs_flags = [int(stats["model_raw_n"][idx]) > 0 for idx in range(M)]
    ranked_indices = sorted(
        range(M),
        key=lambda idx: (0 if obs_flags[idx] else 1, -float(beta[idx]), idx),
    )
    rank_of: dict[int, int | None] = {}
    r_counter = 0
    for idx in ranked_indices:
        if obs_flags[idx]:
            r_counter += 1
            rank_of[idx] = r_counter
        else:
            rank_of[idx] = None

    leaderboard: list[dict[str, Any]] = []
    for idx in ranked_indices:
        m_id = MODELS[idx]
        w_wins = float(np.sum(W[idx, :]))
        w_losses = float(np.sum(W[:, idx]))
        w_n = w_wins + w_losses
        opponents = int(np.sum((W[idx, :] + W[:, idx]) > 1e-12))

        row: dict[str, Any] = {
            "rank": rank_of[idx],
            "observed": obs_flags[idx],
            "model_id": m_id,
            "model_label": MODEL_META[m_id]["label"],
            "vendor": MODEL_META[m_id]["vendor"],
            "released": MODEL_META[m_id]["released"],
            "color": MODEL_META[m_id]["color"],
            "beta": round(float(beta[idx]), 6),
            "exp_beta": round(float(exp_beta[idx]), 6),
            "elo": round(float(elo[idx]), 2),
            "beta_se_fisher": (
                round(float(ridge["beta_se_fisher"][idx]), 6)
                if not math.isnan(float(ridge["beta_se_fisher"][idx]))
                else None
            ),
            "elo_se_fisher": (
                round(float(ridge["elo_se_fisher"][idx]), 2)
                if not math.isnan(float(ridge["elo_se_fisher"][idx]))
                else None
            ),
            "raw_quotes_n": int(stats["model_raw_n"][idx]),
            "author_votes_n": int(stats["model_group_n"][idx]),
            "unique_authors_n": int(stats["model_unique_authors"][idx]),
            "weighted_n": round(w_n, 4),
            "weighted_wins": round(w_wins, 4),
            "weighted_losses": round(w_losses, 4),
            "weighted_win_rate": round(w_wins / w_n, 4) if w_n > 1e-12 else None,
            "opponents_faced": opponents,
        }
        if boot is not None:
            row.update(
                {
                    "beta_ci_low": round(float(boot["beta_ci_low"][idx]), 6),
                    "beta_ci_high": round(float(boot["beta_ci_high"][idx]), 6),
                    "beta_se_boot": round(float(boot["beta_se"][idx]), 6),
                    "elo_ci_low": round(float(boot["elo_ci_low"][idx]), 2),
                    "elo_ci_high": round(float(boot["elo_ci_high"][idx]), 2),
                    "elo_se_boot": round(float(boot["elo_se"][idx]), 2),
                    "rank_probs": [round(float(x), 4) for x in boot["rank_probs"][idx]],
                    "prob_rank_1": round(float(boot["rank_probs"][idx, 0]), 4),
                    "expected_rank": round(float(boot["expected_rank"][idx]), 3),
                }
            )
        if unpen is not None:
            row["beta_unpenalized"] = (
                round(float(unpen["beta"][idx]), 6) if unpen["mle_finite"] else None
            )
            row["elo_unpenalized"] = (
                round(float(unpen["elo"][idx]), 2) if unpen["mle_finite"] else None
            )
        leaderboard.append(row)

    # MxM (10x10) Head-to-Head Matrix (keyed by model_a -> model_b)
    h2h: dict[str, dict[str, Any]] = {}
    for i, mi in enumerate(MODELS):
        h2h[mi] = {}
        for j, mj in enumerate(MODELS):
            if i == j:
                h2h[mi][mj] = None
                continue
            w_ij = float(W[i, j])
            w_ji = float(W[j, i])
            w_tot = w_ij + w_ji
            emp = (w_ij / w_tot) if w_tot > 1e-12 else None
            bt_p = float(expit(beta[i] - beta[j]))
            res = (emp - bt_p) if emp is not None else None
            cell: dict[str, Any] = {
                "raw_wins": int(stats["raw_counts"][i, j, 0]),
                "raw_ties": int(stats["raw_counts"][i, j, 1]),
                "raw_losses": int(stats["raw_counts"][i, j, 2]),
                "raw_n": int(np.sum(stats["raw_counts"][i, j, :])),
                "author_groups_n": int(stats["group_counts"][i, j]),
                "weighted_wins": round(w_ij, 4),
                "weighted_losses": round(w_ji, 4),
                "weighted_n": round(w_tot, 4),
                "empirical_win_rate": round(emp, 4) if emp is not None else None,
                "bt_win_prob": round(bt_p, 4),
                "calibration_residual": round(res, 4) if res is not None else None,
            }
            if boot is not None:
                cell["bt_win_prob_ci_low"] = round(float(boot["pairwise_prob_ci_low"][i, j]), 4)
                cell["bt_win_prob_ci_high"] = round(float(boot["pairwise_prob_ci_high"][i, j]), 4)
                cell["prob_i_beats_j"] = round(float(boot["pairwise_prob_beats"][i, j]), 4)
            h2h[mi][mj] = cell

    def clean_fit_diag(f: dict[str, Any] | None) -> dict[str, Any] | None:
        if f is None:
            return None
        return {
            "lambda": f["lambda"],
            "converged": f["converged"],
            "mle_finite": f["mle_finite"],
            "iterations": f["iterations"],
            "grad_inf_norm": float(f["grad_inf_norm"]) if f["grad_inf_norm"] is not None else None,
            "beta_sum": float(f["beta_sum"]) if f["beta_sum"] is not None else None,
            "log_likelihood": round(float(f["log_likelihood"]), 6) if f["log_likelihood"] is not None else None,
            "penalized_log_likelihood": (
                round(float(f["penalized_log_likelihood"]), 6)
                if f["penalized_log_likelihood"] is not None
                else None
            ),
            "null_log_likelihood": round(float(f["null_log_likelihood"]), 6),
            "mcfadden_r2": round(float(f["mcfadden_r2"]), 6) if f["mcfadden_r2"] is not None else None,
            "connectivity": f["connectivity"],
            "beta_by_model": (
                {MODELS[i]: round(float(f["beta"][i]), 6) for i in range(M)}
                if f["beta"] is not None
                else None
            ),
            "elo_by_model": (
                {MODELS[i]: round(float(f["elo"][i]), 2) for i in range(M)}
                if f["elo"] is not None
                else None
            ),
        }

    return {
        "regime_name": regime_name,
        "label": REGIME_LABELS.get(regime_name, regime_name),
        "weights": dict(regime_weights),
        "author_dedup": author_dedup,
        "sample_counts": {
            "active_raw_rows": stats["active_raw_rows"],
            "active_author_pair_votes": stats["active_author_pair_votes"],
            "active_unique_authors": stats["active_unique_authors"],
            "total_effective_weight": round(stats["total_weight"], 4),
        },
        "calibration": {
            "brier_score": round(cal["brier_score"], 5) if cal["brier_score"] is not None else None,
            "weighted_accuracy": (
                round(cal["weighted_accuracy"], 4) if cal["weighted_accuracy"] is not None else None
            ),
            "non_tie_weight": round(cal["non_tie_weight"], 4),
        },
        "ridge_fit": clean_fit_diag(ridge),
        "unpenalized_fit": clean_fit_diag(unpen),
        "bootstrap": (
            {"B": boot["B"], "n_clusters": boot["n_clusters"], "seed": boot["seed"]}
            if boot is not None
            else None
        ),
        "leaderboard": leaderboard,
        "h2h_matrix": h2h,
    }


# ---------------------------------------------------------------------------
# Two-Step Uncontaminated 3-Factor Random-Utility Decomposition (BLP / Murphy-Topel)
#   Step 1: Pure untimed output quality alpha_pure (lambda=0.05 on pure rows only)
#   Step 2: Cost (gamma_cost) & Latency (gamma_lat) elasticities on friction rows
#           with date-matched Carbon promo ($10/M before 2026-12-01), verbosity v_i,
#           and wall-clock latency index lat_i = 1000 * v_i / tps_i
#   Plus:   Joint Two-Step Author-Clustered Bootstrap (B=2,000) & 1-step 12-param diagnostic
# ---------------------------------------------------------------------------

def _date_matched_output_price(model_id: str, created_at: str) -> float:
    meta = MODEL_META[model_id]
    cutoff = meta.get("promo_before_date")
    if cutoff and str(created_at)[:10] < cutoff:
        return float(meta["price_output_promo"])
    return float(meta["price_output"])


def _check_within_lab_monotonicity(alpha_vec: np.ndarray) -> dict[str, bool]:
    g_ok = bool(
        alpha_vec[MODEL_TO_IDX["gemini-4-carbon"]]
        > alpha_vec[MODEL_TO_IDX["gemini-4-neon"]]
        > alpha_vec[MODEL_TO_IDX["gemini-4-hydrogen"]]
    )
    a_ok = bool(
        alpha_vec[MODEL_TO_IDX["claude-fable-5.2"]]
        > alpha_vec[MODEL_TO_IDX["claude-opus-5.5"]]
        > alpha_vec[MODEL_TO_IDX["claude-sonnet-5.5"]]
    )
    o_ok = bool(
        alpha_vec[MODEL_TO_IDX["gpt-6.2-astra"]]
        > alpha_vec[MODEL_TO_IDX["gpt-6.2-sol"]]
        > alpha_vec[MODEL_TO_IDX["gpt-6-luna"]]
    )
    return {
        "google": g_ok,
        "anthropic": a_ok,
        "openai": o_ok,
        "all_three_labs": bool(g_ok and a_ok and o_ok),
    }


def build_three_factor_arrays(
    records: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Partition primary_downweighted records into:
      - Pure untimed quality win matrix W_pure (is_pure_untimed_quality == True)
      - Vectorized friction-row arrays (ia, ib, y, w, C_k, L_k, d_log_cost, d_log_lat, cid_idx)
      - All-row arrays for 1-step 12-param pooled diagnostic
      - Per-author-cluster W_pure_c stack aligned to sorted active cluster IDs
    """
    verbs = np.array([float(MODEL_META[m]["verbosity_mult"]) for m in MODELS], dtype=np.float64)
    tps = np.array([float(MODEL_META[m]["speed_tps"]) for m in MODELS], dtype=np.float64)
    lats = 1000.0 * verbs / tps

    active_cids = sorted({r["author_cluster_id"] for r in records if float(r["effective_vote_weight"]) > 0.0})
    cid_to_idx = {c: idx for idx, c in enumerate(active_cids)}
    C_n = len(active_cids)

    W_pure = np.zeros((M, M), dtype=np.float64)
    W_pure_clusters = np.zeros((C_n, M, M), dtype=np.float64)

    driver_counts = Counter()
    model_pure_n = np.zeros(M, dtype=np.int64)
    model_fric_n = np.zeros(M, dtype=np.int64)

    all_ia: list[int] = []
    all_ib: list[int] = []
    all_y: list[float] = []
    all_w: list[float] = []
    all_C: list[float] = []
    all_L: list[float] = []
    all_dlc: list[float] = []
    all_dll: list[float] = []
    all_cidx: list[int] = []
    all_is_pure: list[bool] = []

    promo_matched_rows = 0
    sum_w = 0.0
    sum_w_c = 0.0
    sum_w_l = 0.0
    sum_w_pure = 0.0
    sum_w_fric = 0.0

    for r in records:
        w = float(r["effective_vote_weight"])
        if w <= 0.0:
            continue
        ma, mb = r["model_a"], r["model_b"]
        ia, ib = MODEL_TO_IDX[ma], MODEL_TO_IDX[mb]
        y = float(r["outcome"])
        c_w = float(r["cost_driver_w"])
        l_w = float(r["latency_driver_w"])
        is_pure = bool(r["is_pure_untimed_quality"])
        dcat = str(r["driver_category"])
        cidx = cid_to_idx[r["author_cluster_id"]]
        dt = str(r.get("created_at", ""))[:10]

        pa = _date_matched_output_price(ma, dt)
        pb = _date_matched_output_price(mb, dt)
        if (ma == "gemini-4-carbon" and dt < "2026-12-01") or (mb == "gemini-4-carbon" and dt < "2026-12-01"):
            promo_matched_rows += 1

        dlc = math.log((pa * verbs[ia]) / (pb * verbs[ib]))
        dll = math.log(lats[ia] / lats[ib])

        driver_counts[dcat] += 1
        sum_w += w
        sum_w_c += w * c_w
        sum_w_l += w * l_w

        all_ia.append(ia)
        all_ib.append(ib)
        all_y.append(y)
        all_w.append(w)
        all_C.append(c_w)
        all_L.append(l_w)
        all_dlc.append(dlc)
        all_dll.append(dll)
        all_cidx.append(cidx)
        all_is_pure.append(is_pure)

        if is_pure:
            W_pure[ia, ib] += w * y
            W_pure[ib, ia] += w * (1.0 - y)
            W_pure_clusters[cidx, ia, ib] += w * y
            W_pure_clusters[cidx, ib, ia] += w * (1.0 - y)
            model_pure_n[ia] += 1
            model_pure_n[ib] += 1
            sum_w_pure += w
        else:
            model_fric_n[ia] += 1
            model_fric_n[ib] += 1
            sum_w_fric += w

    all_ia_a = np.array(all_ia, dtype=np.int64)
    all_ib_a = np.array(all_ib, dtype=np.int64)
    all_y_a = np.array(all_y, dtype=np.float64)
    all_w_a = np.array(all_w, dtype=np.float64)
    all_C_a = np.array(all_C, dtype=np.float64)
    all_L_a = np.array(all_L, dtype=np.float64)
    all_dlc_a = np.array(all_dlc, dtype=np.float64)
    all_dll_a = np.array(all_dll, dtype=np.float64)
    all_cidx_a = np.array(all_cidx, dtype=np.int64)
    pure_mask = np.array(all_is_pure, dtype=bool)
    fric_mask = ~pure_mask

    return {
        "W_pure": W_pure,
        "W_pure_clusters_flat": W_pure_clusters.reshape(C_n, M * M),
        "n_clusters": C_n,
        "all": {
            "ia": all_ia_a,
            "ib": all_ib_a,
            "y": all_y_a,
            "w": all_w_a,
            "Xc": all_C_a * all_dlc_a,
            "Xl": all_L_a * all_dll_a,
            "cidx": all_cidx_a,
        },
        "fric": {
            "ia": all_ia_a[fric_mask],
            "ib": all_ib_a[fric_mask],
            "y": all_y_a[fric_mask],
            "w": all_w_a[fric_mask],
            "Xc": (all_C_a * all_dlc_a)[fric_mask],
            "Xl": (all_L_a * all_dll_a)[fric_mask],
            "cidx": all_cidx_a[fric_mask],
        },
        "stats": {
            "pure_untimed_count": int(np.sum(pure_mask)),
            "friction_count": int(np.sum(fric_mask)),
            "weighted_pure_sum": round(sum_w_pure, 4),
            "weighted_friction_sum": round(sum_w_fric, 4),
            "total_weight": round(sum_w, 4),
            "empirical_cost_weight_mean": (sum_w_c / sum_w) if sum_w > 1e-12 else 0.0,
            "empirical_latency_weight_mean": (sum_w_l / sum_w) if sum_w > 1e-12 else 0.0,
            "driver_category_counts": dict(sorted(driver_counts.items())),
            "carbon_promo_date_matched_rows": promo_matched_rows,
            "model_pure_n": {MODELS[k]: int(model_pure_n[k]) for k in range(M)},
            "model_friction_n": {MODELS[k]: int(model_fric_n[k]) for k in range(M)},
        },
    }


def step2_eval(
    gammas: np.ndarray,
    alpha_fixed: np.ndarray,
    ia: np.ndarray,
    ib: np.ndarray,
    y: np.ndarray,
    w: np.ndarray,
    Xc: np.ndarray,
    Xl: np.ndarray,
) -> tuple[float, np.ndarray, np.ndarray]:
    """
    Evaluate Step-2 Conditional Logit log-likelihood, 2-vector gradient, and 2x2 negative Hessian
    over gammas = (gamma_cost, gamma_lat) holding alpha_fixed fixed.
    """
    gc, gl = float(gammas[0]), float(gammas[1])
    eta = (alpha_fixed[ia] - alpha_fixed[ib]) - gc * Xc - gl * Xl
    ll = float(np.sum(w * (y * log_expit(eta) + (1.0 - y) * log_expit(-eta))))
    p = expit(eta)
    resid = w * (y - p)
    grad = np.array([-float(np.dot(resid, Xc)), -float(np.dot(resid, Xl))], dtype=np.float64)
    v = w * p * (1.0 - p)
    H = np.array(
        [
            [float(np.dot(v, Xc * Xc)), float(np.dot(v, Xc * Xl))],
            [float(np.dot(v, Xc * Xl)), float(np.dot(v, Xl * Xl))],
        ],
        dtype=np.float64,
    )
    return ll, grad, H


def fit_step2_newton(
    alpha_fixed: np.ndarray,
    ia: np.ndarray,
    ib: np.ndarray,
    y: np.ndarray,
    w: np.ndarray,
    Xc: np.ndarray,
    Xl: np.ndarray,
    fix_idx: int | None = None,
    tol: float = 1e-12,
    max_iter: int = 80,
) -> dict[str, Any]:
    """Exact 2x2 damped Newton-Raphson for Step 2 (gamma_cost, gamma_lat)."""
    if len(w) == 0 or float(np.sum(w)) <= 1e-12:
        return {
            "converged": True,
            "iterations": 0,
            "grad_inf_norm": 0.0,
            "gamma_cost": 0.0,
            "gamma_lat": 0.0,
            "ll": 0.0,
            "se_fisher": np.array([float("nan"), float("nan")]),
        }

    gammas = np.zeros(2, dtype=np.float64)
    converged = False
    iters = 0
    for it in range(1, max_iter + 1):
        iters = it
        ll, grad, H = step2_eval(gammas, alpha_fixed, ia, ib, y, w, Xc, Xl)
        if fix_idx is not None:
            free = 1 - fix_idx
            g_free = abs(float(grad[free]))
            if g_free < tol:
                converged = True
                break
            h_ff = float(H[free, free])
            step_val = float(grad[free]) / max(h_ff, 1e-12)
            step = np.zeros(2, dtype=np.float64)
            step[free] = step_val
        else:
            if float(np.max(np.abs(grad))) < tol:
                converged = True
                break
            try:
                step = np.linalg.solve(H, grad)
            except np.linalg.LinAlgError:
                step = np.linalg.lstsq(H + 1e-8 * np.eye(2), grad, rcond=None)[0]

        slope = float(np.dot(grad, step))
        if slope <= 0.0:
            step = grad.copy()
            if fix_idx is not None:
                step[fix_idx] = 0.0
            slope = float(np.dot(grad, step))

        alpha_ls = 1.0
        while alpha_ls > 1e-12:
            cand = gammas + alpha_ls * step
            ll_new, _, _ = step2_eval(cand, alpha_fixed, ia, ib, y, w, Xc, Xl)
            if ll_new >= ll + 1e-4 * alpha_ls * slope - 1e-15:
                gammas = cand
                break
            alpha_ls *= 0.5
        else:
            gammas = gammas + alpha_ls * step

    ll, grad, H = step2_eval(gammas, alpha_fixed, ia, ib, y, w, Xc, Xl)
    g_inf = float(abs(grad[1 - fix_idx])) if fix_idx is not None else float(np.max(np.abs(grad)))
    if g_inf < max(tol, 1e-10):
        converged = True

    se_f = np.array([float("nan"), float("nan")], dtype=np.float64)
    if fix_idx is None:
        try:
            cov = np.linalg.inv(H)
            se_f = np.sqrt(np.maximum(np.diag(cov), 0.0))
        except np.linalg.LinAlgError:
            pass

    return {
        "converged": converged,
        "iterations": iters,
        "grad_inf_norm": g_inf,
        "gamma_cost": float(gammas[0]),
        "gamma_lat": float(gammas[1]),
        "ll": ll,
        "se_fisher": se_f,
    }


def fit_step2_fast(
    alpha_fixed: np.ndarray,
    ia: np.ndarray,
    ib: np.ndarray,
    y: np.ndarray,
    w: np.ndarray,
    Xc: np.ndarray,
    Xl: np.ndarray,
) -> tuple[float, float]:
    """Fast 2x2 Newton-Raphson for Step 2 inside the B=2,000 bootstrap loop."""
    if float(np.sum(w)) <= 1e-12:
        return 0.0, 0.0
    d_alpha = alpha_fixed[ia] - alpha_fixed[ib]
    gc = 0.0
    gl = 0.0
    for _ in range(25):
        eta = d_alpha - gc * Xc - gl * Xl
        p = expit(eta)
        resid = w * (y - p)
        g0 = -float(np.dot(resid, Xc))
        g1 = -float(np.dot(resid, Xl))
        if max(abs(g0), abs(g1)) < 1e-10:
            break
        v = w * p * (1.0 - p)
        h00 = float(np.dot(v, Xc * Xc)) + 1e-12
        h01 = float(np.dot(v, Xc * Xl))
        h11 = float(np.dot(v, Xl * Xl)) + 1e-12
        det = h00 * h11 - h01 * h01
        if abs(det) < 1e-14:
            break
        s0 = (h11 * g0 - h01 * g1) / det
        s1 = (-h01 * g0 + h00 * g1) / det
        ms = max(abs(s0), abs(s1))
        if ms > 3.0:
            scale = 3.0 / ms
            s0 *= scale
            s1 *= scale
        gc += s0
        gl += s1
    return gc, gl


def pooled_1step_eval(
    theta: np.ndarray,
    ia: np.ndarray,
    ib: np.ndarray,
    y: np.ndarray,
    w: np.ndarray,
    Xc: np.ndarray,
    Xl: np.ndarray,
    lam: float = PRIMARY_LAMBDA,
) -> tuple[float, np.ndarray, np.ndarray]:
    """
    1-Step 12-parameter pooled Conditional Logit diagnostic over
    theta = (alpha_0..alpha_{M-1}, gamma_cost, gamma_lat) on ALL rows.
    """
    alpha = theta[:M]
    gc = float(theta[M])
    gl = float(theta[M + 1])
    eta = (alpha[ia] - alpha[ib]) - gc * Xc - gl * Xl
    ll_data = float(np.sum(w * (y * log_expit(eta) + (1.0 - y) * log_expit(-eta))))
    ll_pen = ll_data - 0.5 * lam * float(np.dot(alpha, alpha))

    p = expit(eta)
    resid = w * (y - p)
    grad = np.zeros(M + 2, dtype=np.float64)
    np.add.at(grad[:M], ia, resid)
    np.add.at(grad[:M], ib, -resid)
    grad[:M] -= lam * alpha
    grad[M] = -float(np.dot(resid, Xc))
    grad[M + 1] = -float(np.dot(resid, Xl))

    v = w * p * (1.0 - p)
    H = np.zeros((M + 2, M + 2), dtype=np.float64)
    np.add.at(H[:M, :M], (ia, ia), v)
    np.add.at(H[:M, :M], (ib, ib), v)
    np.add.at(H[:M, :M], (ia, ib), -v)
    np.add.at(H[:M, :M], (ib, ia), -v)
    H[:M, :M] += lam * np.eye(M, dtype=np.float64)

    vc = v * Xc
    vl = v * Xl
    np.add.at(H[:M, M], ia, -vc)
    np.add.at(H[:M, M], ib, vc)
    H[M, :M] = H[:M, M]

    np.add.at(H[:M, M + 1], ia, -vl)
    np.add.at(H[:M, M + 1], ib, vl)
    H[M + 1, :M] = H[:M, M + 1]

    H[M, M] = float(np.dot(v, Xc * Xc))
    H[M, M + 1] = float(np.dot(v, Xc * Xl))
    H[M + 1, M] = H[M, M + 1]
    H[M + 1, M + 1] = float(np.dot(v, Xl * Xl))
    return ll_pen, grad, H


def fit_pooled_1step_newton(
    all_arr: dict[str, np.ndarray],
    lam: float = PRIMARY_LAMBDA,
    tol: float = 1e-12,
    max_iter: int = 100,
) -> dict[str, Any]:
    """Fit 1-step 12-param pooled 3-factor Conditional Logit for transparency vs Two-Step."""
    ia, ib, y, w, Xc, Xl = (
        all_arr["ia"], all_arr["ib"], all_arr["y"], all_arr["w"], all_arr["Xc"], all_arr["Xl"]
    )
    theta = np.zeros(M + 2, dtype=np.float64)
    converged = False
    iters = 0
    for it in range(1, max_iter + 1):
        iters = it
        ll, grad, H = pooled_1step_eval(theta, ia, ib, y, w, Xc, Xl, lam)
        if float(np.max(np.abs(grad))) < tol:
            converged = True
            break
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H + 1e-8 * np.eye(M + 2), grad, rcond=None)[0]
        slope = float(np.dot(grad, step))
        if slope <= 0.0:
            step = grad
            slope = float(np.dot(grad, step))
        alpha_ls = 1.0
        while alpha_ls > 1e-12:
            cand = theta + alpha_ls * step
            ll_new, _, _ = pooled_1step_eval(cand, ia, ib, y, w, Xc, Xl, lam)
            if ll_new >= ll + 1e-4 * alpha_ls * slope - 1e-15:
                theta = cand
                break
            alpha_ls *= 0.5
        else:
            theta = theta + alpha_ls * step

    theta[:M] -= np.mean(theta[:M])
    ll_pen, grad, _ = pooled_1step_eval(theta, ia, ib, y, w, Xc, Xl, lam)
    ll_data, _, _ = pooled_1step_eval(theta, ia, ib, y, w, Xc, Xl, 0.0)
    g_inf = float(np.max(np.abs(grad)))
    if g_inf < max(tol, 1e-10):
        converged = True
    alpha = theta[:M]
    gc, gl = float(theta[M]), float(theta[M + 1])
    return {
        "lambda": lam,
        "converged": converged,
        "iterations": iters,
        "grad_inf_norm": g_inf,
        "alpha_sum": float(np.sum(alpha)),
        "log_likelihood_pen": round(ll_pen, 6),
        "log_likelihood_data": round(ll_data, 6),
        "gamma_cost": round(gc, 6),
        "elo_per_2x_cost": round(ELO_SCALE * gc * math.log(2.0), 2),
        "gamma_lat": round(gl, 6),
        "elo_per_2x_latency": round(ELO_SCALE * gl * math.log(2.0), 2),
        "alpha_by_model": {MODELS[k]: round(float(alpha[k]), 6) for k in range(M)},
        "alpha_elo_by_model": {MODELS[k]: round(float(ELO_BASE + ELO_SCALE * alpha[k]), 2) for k in range(M)},
        "within_lab_monotonicity": _check_within_lab_monotonicity(alpha),
    }


def bootstrap_two_step_three_factor(
    tf_data: dict[str, Any],
    lam_pure: float = PURE_QUALITY_LAMBDA,
    B: int = BOOTSTRAP_B,
    seed: int = BOOTSTRAP_SEED + 888,
) -> dict[str, Any]:
    """
    Joint Two-Step Author-Clustered Bootstrap (Murphy-Topel + author clustering):
    resamples unique (platform, author) clusters with replacement through BOTH
    Step 1 (alpha_pure) and Step 2 (gamma_cost, gamma_lat).
    """
    C_n = tf_data["n_clusters"]
    if C_n == 0:
        return {
            "B": 0,
            "n_clusters": 0,
            "seed": seed,
            "alpha_ci_low": np.zeros(M),
            "alpha_ci_high": np.zeros(M),
            "alpha_elo_ci_low": np.full(M, ELO_BASE),
            "alpha_elo_ci_high": np.full(M, ELO_BASE),
            "alpha_elo_se": np.zeros(M),
            "gamma_cost_ci_low": 0.0,
            "gamma_cost_ci_high": 0.0,
            "gamma_cost_se": 0.0,
            "elo_2x_cost_ci_low": 0.0,
            "elo_2x_cost_ci_high": 0.0,
            "prob_gamma_cost_positive": 0.5,
            "gamma_lat_ci_low": 0.0,
            "gamma_lat_ci_high": 0.0,
            "gamma_lat_se": 0.0,
            "elo_2x_lat_ci_low": 0.0,
            "elo_2x_lat_ci_high": 0.0,
            "prob_gamma_lat_positive": 0.5,
            "prob_all_three_labs_monotonic": 0.0,
        }

    W_pure_stack = tf_data["W_pure_clusters_flat"]  # (C_n, M*M)
    fr = tf_data["fric"]
    ia, ib, y, w_base, Xc, Xl, cidx = (
        fr["ia"], fr["ib"], fr["y"], fr["w"], fr["Xc"], fr["Xl"], fr["cidx"]
    )

    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C_n, np.full(C_n, 1.0 / C_n), size=B).astype(np.float64)  # (B, C_n)
    W_pure_boot = counts @ W_pure_stack  # (B, M*M)

    alpha_boot = np.empty((B, M), dtype=np.float64)
    gc_boot = np.empty(B, dtype=np.float64)
    gl_boot = np.empty(B, dtype=np.float64)
    mono_hits = 0

    for b in range(B):
        a_b = fit_bt_newton_fast(W_pure_boot[b].reshape(M, M), lam_pure)
        alpha_boot[b] = a_b
        if _check_within_lab_monotonicity(a_b)["all_three_labs"]:
            mono_hits += 1
        w_b = w_base * counts[b, cidx]
        gc_b, gl_b = fit_step2_fast(a_b, ia, ib, y, w_b, Xc, Xl)
        gc_boot[b] = gc_b
        gl_boot[b] = gl_b

    alpha_elo_boot = ELO_BASE + ELO_SCALE * alpha_boot
    e2_cost_boot = ELO_SCALE * gc_boot * math.log(2.0)
    e2_lat_boot = ELO_SCALE * gl_boot * math.log(2.0)

    a_lo, a_hi = np.percentile(alpha_boot, [2.5, 97.5], axis=0)
    ae_lo, ae_hi = np.percentile(alpha_elo_boot, [2.5, 97.5], axis=0)
    gc_lo, gc_hi = np.percentile(gc_boot, [2.5, 97.5])
    gl_lo, gl_hi = np.percentile(gl_boot, [2.5, 97.5])
    e2c_lo, e2c_hi = np.percentile(e2_cost_boot, [2.5, 97.5])
    e2l_lo, e2l_hi = np.percentile(e2_lat_boot, [2.5, 97.5])

    return {
        "B": B,
        "n_clusters": C_n,
        "seed": seed,
        "alpha_ci_low": a_lo,
        "alpha_ci_high": a_hi,
        "alpha_elo_ci_low": ae_lo,
        "alpha_elo_ci_high": ae_hi,
        "alpha_elo_se": np.std(alpha_elo_boot, axis=0, ddof=1),
        "gamma_cost_ci_low": float(gc_lo),
        "gamma_cost_ci_high": float(gc_hi),
        "gamma_cost_se": float(np.std(gc_boot, ddof=1)),
        "elo_2x_cost_ci_low": float(e2c_lo),
        "elo_2x_cost_ci_high": float(e2c_hi),
        "prob_gamma_cost_positive": float(np.mean(gc_boot > 0.0)),
        "gamma_lat_ci_low": float(gl_lo),
        "gamma_lat_ci_high": float(gl_hi),
        "gamma_lat_se": float(np.std(gl_boot, ddof=1)),
        "elo_2x_lat_ci_low": float(e2l_lo),
        "elo_2x_lat_ci_high": float(e2l_hi),
        "prob_gamma_lat_positive": float(np.mean(gl_boot > 0.0)),
        "prob_all_three_labs_monotonic": float(mono_hits / B),
    }


def _indifference_entry(
    p_star_raw: float,
    p_curr: float,
    is_anchor: bool,
    win_prob_check: float | None,
) -> dict[str, Any]:
    """Format a 50/50 indifference list output price entry with honest extreme-ratio flags."""
    if is_anchor:
        return {
            "indifference_price_exact": round(p_curr, 6),
            "indifference_price_clamped": round(p_curr, 4),
            "ratio_vs_current": 1.0,
            "is_extreme_ratio": False,
            "verdict": "Anchor",
            "win_prob_at_indifference": 0.5,
        }
    ratio = p_star_raw / p_curr if p_curr > 0 else float("nan")
    extreme = (
        (not math.isfinite(p_star_raw))
        or p_star_raw > 1000.0
        or p_star_raw < 0.01
        or ratio > 100.0
        or ratio < 0.01
    )
    clamped = min(max(p_star_raw, 0.01), 1000.0) if math.isfinite(p_star_raw) else 1000.0
    if ratio > 1.25:
        verdict = "Underpriced"
    elif ratio < 0.80:
        verdict = "Overpriced"
    else:
        verdict = "Fair"
    return {
        "indifference_price_exact": round(p_star_raw, 6) if math.isfinite(p_star_raw) else None,
        "indifference_price_clamped": round(clamped, 4),
        "ratio_vs_current": round(ratio, 4) if math.isfinite(ratio) else None,
        "is_extreme_ratio": extreme,
        "verdict": verdict,
        "win_prob_at_indifference": round(win_prob_check, 8) if win_prob_check is not None else None,
    }


def run_pricing_rum_analysis(
    records: list[dict[str, Any]],
    primary_regime: dict[str, Any],
    B: int = BOOTSTRAP_B,
) -> dict[str, Any]:
    """
    Run Two-Step Uncontaminated 3-Factor BLP/Murphy-Topel Decomposition:
      Step 1: Pure untimed output quality alpha_pure (lambda=0.05 on pure rows)
      Step 2: Cost (gamma_cost) & Latency (gamma_lat) elasticities on friction rows
      Plus:   Two-Step author-clustered bootstrap, 1-step 12-param pooled diagnostic,
              5 counterfactual scenarios, and 10x10 3-factor 50/50 indifference prices.
    """
    tf = build_three_factor_arrays(records)
    prices_out = np.array([float(MODEL_META[m]["price_output"]) for m in MODELS], dtype=np.float64)
    verbs = np.array([float(MODEL_META[m]["verbosity_mult"]) for m in MODELS], dtype=np.float64)
    tps_curr = np.array([float(MODEL_META[m]["speed_tps"]) for m in MODELS], dtype=np.float64)
    lats_curr = 1000.0 * verbs / tps_curr
    eff_cost_curr = prices_out * verbs

    # Step 1: Uncontaminated Pure Untimed Quality (lambda = 0.05 strictly on pure rows)
    step1 = fit_bt_newton(tf["W_pure"], lam=PURE_QUALITY_LAMBDA)
    alpha_pure = step1["beta"]
    alpha_pure_elo = step1["elo"]
    mono = _check_within_lab_monotonicity(alpha_pure)

    # Step 2: Cost & Latency Elasticities on friction rows holding alpha_pure fixed
    fr = tf["fric"]
    ll_step2_null, _, _ = step2_eval(
        np.zeros(2, dtype=np.float64), alpha_pure, fr["ia"], fr["ib"], fr["y"], fr["w"], fr["Xc"], fr["Xl"]
    )
    step2 = fit_step2_newton(alpha_pure, fr["ia"], fr["ib"], fr["y"], fr["w"], fr["Xc"], fr["Xl"])
    step2_no_cost = fit_step2_newton(alpha_pure, fr["ia"], fr["ib"], fr["y"], fr["w"], fr["Xc"], fr["Xl"], fix_idx=0)
    step2_no_lat = fit_step2_newton(alpha_pure, fr["ia"], fr["ib"], fr["y"], fr["w"], fr["Xc"], fr["Xl"], fix_idx=1)

    gc_hat = step2["gamma_cost"]
    gl_hat = step2["gamma_lat"]
    lr_2df = max(0.0, 2.0 * (step2["ll"] - ll_step2_null))
    lr_2df_p = float(chi2.sf(lr_2df, df=2))
    lr_cost_1df = max(0.0, 2.0 * (step2["ll"] - step2_no_cost["ll"]))
    lr_cost_p = float(chi2.sf(lr_cost_1df, df=1))
    lr_lat_1df = max(0.0, 2.0 * (step2["ll"] - step2_no_lat["ll"]))
    lr_lat_p = float(chi2.sf(lr_lat_1df, df=1))

    # Joint Two-Step Author-Clustered Bootstrap (Murphy-Topel + cluster resampling)
    boot = bootstrap_two_step_three_factor(tf, lam_pure=PURE_QUALITY_LAMBDA, B=B)

    # 1-Step 12-Param Pooled Diagnostic (for transparency vs Two-Step)
    pooled_diag = fit_pooled_1step_newton(tf["all"], lam=PRIMARY_LAMBDA)
    ll_null_all = float(primary_regime["ridge_fit"]["penalized_log_likelihood"])
    pooled_lr = max(0.0, 2.0 * (pooled_diag["log_likelihood_pen"] - ll_null_all))
    pooled_diag["lr_chi2_2df"] = round(pooled_lr, 4)
    pooled_diag["lr_p_value_2df"] = float(chi2.sf(pooled_lr, df=2))

    # Empirical mean driver weights across full corpus
    c_bar = tf["stats"]["empirical_cost_weight_mean"]
    l_bar = tf["stats"]["empirical_latency_weight_mean"]

    # Exact unrounded observed primary BT parameters (zero-sum to <1e-16 -> local-delta identity err = 0.0)
    W_obs, _, _ = build_win_matrix_from_records(records, REGIME_WEIGHTS["primary_downweighted"], author_dedup=True)
    obs_fit = fit_bt_newton(W_obs, lam=PRIMARY_LAMBDA)
    beta_obs = obs_fit["beta"]
    elo_obs = obs_fit["elo"]

    def eval_3factor(
        p_new: np.ndarray,
        tps_new: np.ndarray,
        s_cost: float,
        s_lat: float,
    ) -> dict[str, Any]:
        lat_new = 1000.0 * verbs / tps_new
        u_struct = (
            alpha_pure
            - s_cost * gc_hat * np.log(p_new * verbs)
            - s_lat * gl_hat * np.log(lat_new)
        )
        u_struct = u_struct - np.mean(u_struct)
        e_struct = ELO_BASE + ELO_SCALE * u_struct

        u_local = (
            beta_obs
            - s_cost * gc_hat * np.log(p_new / prices_out)
            - s_lat * gl_hat * np.log(tps_curr / tps_new)
        )
        u_local = u_local - np.mean(u_local)
        e_local = ELO_BASE + ELO_SCALE * u_local

        ord_s = sorted(range(M), key=lambda k: (-float(u_struct[k]), k))
        ord_l = sorted(range(M), key=lambda k: (-float(u_local[k]), k))
        return {
            "s_cost": round(s_cost, 6),
            "s_lat": round(s_lat, 6),
            "prices_output": {MODELS[k]: round(float(p_new[k]), 4) for k in range(M)},
            "speeds_tps": {MODELS[k]: round(float(tps_new[k]), 2) for k in range(M)},
            "structural_3factor": {
                "beta_by_model": {MODELS[k]: round(float(u_struct[k]), 6) for k in range(M)},
                "elo_by_model": {MODELS[k]: round(float(e_struct[k]), 2) for k in range(M)},
                "delta_elo_vs_obs": {MODELS[k]: round(float(e_struct[k] - elo_obs[k]), 2) for k in range(M)},
                "ranking": [MODELS[k] for k in ord_s],
            },
            "local_delta": {
                "beta_by_model": {MODELS[k]: round(float(u_local[k]), 6) for k in range(M)},
                "elo_by_model": {MODELS[k]: round(float(e_local[k]), 2) for k in range(M)},
                "delta_elo_vs_obs": {MODELS[k]: round(float(e_local[k] - elo_obs[k]), 2) for k in range(M)},
                "ranking": [MODELS[k] for k in ord_l],
            },
        }

    p_half_fa = prices_out.copy()
    p_half_fa[MODEL_TO_IDX["claude-fable-5.2"]] = 20.0
    p_half_fa[MODEL_TO_IDX["gpt-6.2-astra"]] = 20.0

    tps_carbon_fast = tps_curr.copy()
    tps_carbon_fast[MODEL_TO_IDX["gemini-4-carbon"]] = 95.0

    scenarios = {
        "current_market_mix": eval_3factor(prices_out, tps_curr, c_bar, l_bar),
        "free_untimed_pure_capability": eval_3factor(prices_out, tps_curr, 0.0, 0.0),
        "free_api_interactive_patience": eval_3factor(prices_out, tps_curr, 0.0, l_bar),
        "fable_astra_half_price_market": eval_3factor(p_half_fa, tps_curr, c_bar, l_bar),
        "fable_astra_half_price_cost_aware": eval_3factor(p_half_fa, tps_curr, 1.0, l_bar),
        "carbon_faster_serving_market": eval_3factor(prices_out, tps_carbon_fast, c_bar, l_bar),
        "carbon_faster_serving_impatient": eval_3factor(prices_out, tps_carbon_fast, c_bar, 1.0),
    }

    # Exact identity check at current prices & current speeds: max |u_local - beta_obs| == 0.0
    u_ident = (
        beta_obs
        - c_bar * gc_hat * np.log(prices_out / prices_out)
        - l_bar * gl_hat * np.log(tps_curr / tps_curr)
    )
    u_ident = u_ident - np.mean(u_ident)
    local_identity_max_err = float(np.max(np.abs(u_ident - beta_obs)))

    # Full 10x10 3-Factor 50/50 Indifference List Output $/1M Price Tables (accounting for v_i & lat_i!)
    def build_indifference_for_anchor(anchor_idx: int) -> dict[str, Any]:
        p_j = float(prices_out[anchor_idx])
        v_j = float(verbs[anchor_idx])
        lat_j = float(lats_curr[anchor_idx])
        specs = {
            "structural_cost_aware_untimed": ("structural", 1.0, 0.0),
            "structural_cost_aware_interactive": ("structural", 1.0, l_bar),
            "structural_cost_aware_full_lat": ("structural", 1.0, 1.0),
            "structural_market_mix": ("structural", c_bar, l_bar),
            "local_delta_s1": ("local", 1.0, l_bar),
            "local_delta_market_mix": ("local", c_bar, l_bar),
        }
        out: dict[str, dict[str, Any]] = {k: {} for k in specs}
        for i, mi in enumerate(MODELS):
            p_i = float(prices_out[i])
            v_i = float(verbs[i])
            lat_i = float(lats_curr[i])
            is_anc = (i == anchor_idx)
            for key, (mode, s_c, s_l) in specs.items():
                if gc_hat <= 1e-6 or s_c <= 1e-6:
                    out[key][mi] = _indifference_entry(float("nan"), p_i, is_anc, None)
                    continue
                if is_anc:
                    out[key][mi] = _indifference_entry(p_i, p_i, True, 0.5)
                    continue
                if mode == "structural":
                    num = (float(alpha_pure[i]) - float(alpha_pure[anchor_idx])) - s_l * gl_hat * math.log(lat_i / lat_j)
                    z = num / (s_c * gc_hat)
                    p_star = p_j * (v_j / v_i) * math.exp(min(max(z, -50.0), 50.0))
                    if abs(z) < 50.0:
                        ui = alpha_pure[i] - s_c * gc_hat * math.log(p_star * v_i) - s_l * gl_hat * math.log(lat_i)
                        uj = alpha_pure[anchor_idx] - s_c * gc_hat * math.log(p_j * v_j) - s_l * gl_hat * math.log(lat_j)
                        wp = float(expit(ui - uj))
                    else:
                        wp = None
                    out[key][mi] = _indifference_entry(p_star, p_i, False, wp)
                else:
                    # Local-delta at current speeds (ln(tps_curr/tps_curr)=0)
                    z = (float(beta_obs[i]) - float(beta_obs[anchor_idx])) / (s_c * gc_hat)
                    p_star = p_i * math.exp(min(max(z, -50.0), 50.0))
                    if abs(z) < 50.0:
                        ui = beta_obs[i] - s_c * gc_hat * math.log(p_star / p_i)
                        uj = beta_obs[anchor_idx]
                        wp = float(expit(ui - uj))
                    else:
                        wp = None
                    out[key][mi] = _indifference_entry(p_star, p_i, False, wp)
        return out

    indifference_by_anchor = {
        m_id: build_indifference_for_anchor(MODEL_TO_IDX[m_id])
        for m_id in MODELS
    }
    default_anchor = "claude-opus-5.5"

    # Per-model 3-factor decomposition table (ordered by pure untimed quality rank)
    free_inter_elo = scenarios["free_api_interactive_patience"]["structural_3factor"]["elo_by_model"]
    mkt_struct_elo = scenarios["current_market_mix"]["structural_3factor"]["elo_by_model"]
    obs_rank_map = {row["model_id"]: row["rank"] for row in primary_regime["leaderboard"]}
    pure_order = sorted(range(M), key=lambda k: (-float(alpha_pure[k]), k))

    model_decomposition: list[dict[str, Any]] = []
    for pure_rank, idx in enumerate(pure_order, start=1):
        m_id = MODELS[idx]
        model_decomposition.append(
            {
                "pure_quality_rank": pure_rank,
                "observed_rank": obs_rank_map[m_id],
                "model_id": m_id,
                "model_label": MODEL_META[m_id]["label"],
                "vendor": MODEL_META[m_id]["vendor"],
                "price_output": MODEL_META[m_id]["price_output"],
                "price_output_promo": MODEL_META[m_id]["price_output_promo"],
                "verbosity_mult": MODEL_META[m_id]["verbosity_mult"],
                "speed_tps": MODEL_META[m_id]["speed_tps"],
                "latency_index_s": round(float(lats_curr[idx]), 2),
                "effective_task_cost": round(float(eff_cost_curr[idx]), 3),
                "alpha_pure": round(float(alpha_pure[idx]), 6),
                "pure_untimed_elo": round(float(alpha_pure_elo[idx]), 2),
                "pure_untimed_elo_ci_low": round(float(boot["alpha_elo_ci_low"][idx]), 2),
                "pure_untimed_elo_ci_high": round(float(boot["alpha_elo_ci_high"][idx]), 2),
                "free_interactive_elo": free_inter_elo[m_id],
                "market_structural_elo": mkt_struct_elo[m_id],
                "observed_elo": round(float(elo_obs[idx]), 2),
                "friction_drag_elo": round(float(elo_obs[idx] - alpha_pure_elo[idx]), 2),
                "pure_raw_n": tf["stats"]["model_pure_n"][m_id],
                "friction_raw_n": tf["stats"]["model_friction_n"][m_id],
            }
        )

    return {
        "methodology": "two_step_blp_murphy_topel_3factor",
        "pricing_basis": "effective_task_cost_p_times_v_with_carbon_pre_dec1_promo",
        "keywords": {
            "cost_kw": COST_KW,
            "speed_kw": SPEED_KW,
            "daily_kw": DAILY_KW,
        },
        "driver_stats": {
            **tf["stats"],
            "empirical_cost_weight_mean": round(c_bar, 6),
            "empirical_latency_weight_mean": round(l_bar, 6),
        },
        "step1_pure_quality": {
            "lambda": PURE_QUALITY_LAMBDA,
            "converged": step1["converged"],
            "iterations": step1["iterations"],
            "grad_inf_norm": step1["grad_inf_norm"],
            "alpha_sum": step1["beta_sum"],
            "n_pure_rows": tf["stats"]["pure_untimed_count"],
            "within_lab_monotonicity": mono,
            "prob_all_three_labs_monotonic_boot": round(boot["prob_all_three_labs_monotonic"], 4),
            "alpha_by_model": {MODELS[k]: round(float(alpha_pure[k]), 6) for k in range(M)},
            "elo_by_model": {MODELS[k]: round(float(alpha_pure_elo[k]), 2) for k in range(M)},
            "elo_ci_low_by_model": {MODELS[k]: round(float(boot["alpha_elo_ci_low"][k]), 2) for k in range(M)},
            "elo_ci_high_by_model": {MODELS[k]: round(float(boot["alpha_elo_ci_high"][k]), 2) for k in range(M)},
        },
        "step2_friction_elasticities": {
            "n_friction_rows": tf["stats"]["friction_count"],
            "converged": step2["converged"],
            "iterations": step2["iterations"],
            "grad_inf_norm": step2["grad_inf_norm"],
            "log_likelihood_full": round(step2["ll"], 6),
            "log_likelihood_null": round(ll_step2_null, 6),
            "lr_chi2_2df": round(lr_2df, 4),
            "lr_p_value_2df": lr_2df_p,
            "gamma_cost": round(gc_hat, 6),
            "gamma_cost_se_fisher_cond": round(float(step2["se_fisher"][0]), 6),
            "gamma_cost_se_boot": round(boot["gamma_cost_se"], 6),
            "gamma_cost_ci_low": round(boot["gamma_cost_ci_low"], 6),
            "gamma_cost_ci_high": round(boot["gamma_cost_ci_high"], 6),
            "elo_per_2x_cost": round(ELO_SCALE * gc_hat * math.log(2.0), 2),
            "elo_per_2x_cost_ci_low": round(boot["elo_2x_cost_ci_low"], 2),
            "elo_per_2x_cost_ci_high": round(boot["elo_2x_cost_ci_high"], 2),
            "prob_gamma_cost_positive": round(boot["prob_gamma_cost_positive"], 4),
            "lr_chi2_cost_1df": round(lr_cost_1df, 4),
            "lr_p_value_cost_1df": lr_cost_p,
            "gamma_lat": round(gl_hat, 6),
            "gamma_lat_se_fisher_cond": round(float(step2["se_fisher"][1]), 6),
            "gamma_lat_se_boot": round(boot["gamma_lat_se"], 6),
            "gamma_lat_ci_low": round(boot["gamma_lat_ci_low"], 6),
            "gamma_lat_ci_high": round(boot["gamma_lat_ci_high"], 6),
            "elo_per_2x_latency": round(ELO_SCALE * gl_hat * math.log(2.0), 2),
            "elo_per_2x_latency_ci_low": round(boot["elo_2x_lat_ci_low"], 2),
            "elo_per_2x_latency_ci_high": round(boot["elo_2x_lat_ci_high"], 2),
            "prob_gamma_lat_positive": round(boot["prob_gamma_lat_positive"], 4),
            "lr_chi2_lat_1df": round(lr_lat_1df, 4),
            "lr_p_value_lat_1df": lr_lat_p,
            "bootstrap": {"B": boot["B"], "n_clusters": boot["n_clusters"], "seed": boot["seed"]},
        },
        "pooled_1step_diagnostic": pooled_diag,
        "local_delta_identity_max_err": local_identity_max_err,
        "default_anchor_model": default_anchor,
        "model_decomposition": model_decomposition,
        "scenarios": scenarios,
        "indifference_by_anchor": indifference_by_anchor,
    }


# ---------------------------------------------------------------------------
# Full Pipeline Orchestrator
# ---------------------------------------------------------------------------

def _safe_corr(x: np.ndarray, y: np.ndarray) -> tuple[float | None, float | None, float | None, float | None]:
    """Return (pearson_r, pearson_p, spearman_rho, spearman_p), guarding zero-variance vectors."""
    if len(x) < 2 or float(np.std(x)) < 1e-12 or float(np.std(y)) < 1e-12:
        return None, None, None, None
    pr, pp = pearsonr(x, y)
    sr, sp = spearmanr(x, y)
    return (
        float(pr) if np.isfinite(pr) else None,
        float(pp) if np.isfinite(pp) else None,
        float(sr) if np.isfinite(sr) else None,
        float(sp) if np.isfinite(sp) else None,
    )


def compute_hn_signal_retention(
    records: list[dict[str, Any]],
    hn_records: list[dict[str, Any]],
    reddit_records: list[dict[str, Any]],
    regimes: dict[str, Any],
) -> dict[str, Any]:
    """
    Quantify how much ranking signal and cross-platform predictive power Hacker News alone
    retains relative to the full multi-platform primary corpus, strict organic corpus, and Reddit.
    """
    reg_prim = regimes["primary_downweighted"]
    reg_org = regimes["organic_only"]
    reg_hn = regimes["hn_only"]
    reg_red = regimes["reddit_only"]

    elo_prim = reg_prim["ridge_fit"]["elo_by_model"]
    elo_org = reg_org["ridge_fit"]["elo_by_model"]
    elo_hn = reg_hn["ridge_fit"]["elo_by_model"]
    elo_red = reg_red["ridge_fit"]["elo_by_model"]

    v_prim = np.array([elo_prim[m] for m in MODELS], dtype=np.float64)
    v_org = np.array([elo_org[m] for m in MODELS], dtype=np.float64)
    v_hn = np.array([elo_hn[m] for m in MODELS], dtype=np.float64)
    v_red = np.array([elo_red[m] for m in MODELS], dtype=np.float64)

    r_prim, p_r_prim, rho_prim, p_rho_prim = _safe_corr(v_hn, v_prim)
    r_org, p_r_org, rho_org, p_rho_org = _safe_corr(v_hn, v_org)
    r_red, p_r_red, rho_red, p_rho_red = _safe_corr(v_hn, v_red)

    def _ci_widths(reg_obj: dict[str, Any]) -> dict[str, float]:
        out: dict[str, float] = {}
        for row in reg_obj["leaderboard"]:
            lo, hi = row.get("elo_ci_low"), row.get("elo_ci_high")
            if lo is not None and hi is not None:
                out[row["model_id"]] = round(float(hi - lo), 2)
        return out

    ci_w_hn = _ci_widths(reg_hn)
    ci_w_prim = _ci_widths(reg_prim)
    ci_w_red = _ci_widths(reg_red)
    med_ci_hn = float(np.median(list(ci_w_hn.values()))) if ci_w_hn else None
    med_ci_prim = float(np.median(list(ci_w_prim.values()))) if ci_w_prim else None
    med_ci_red = float(np.median(list(ci_w_red.values()))) if ci_w_red else None
    ratio_ci = (med_ci_hn / med_ci_prim) if (med_ci_hn is not None and med_ci_prim and med_ci_prim > 1e-12) else None

    delta_hn_prim = {m: round(elo_hn[m] - elo_prim[m], 2) for m in MODELS}
    delta_hn_red = {m: round(elo_hn[m] - elo_red[m], 2) for m in MODELS}
    abs_deltas = [abs(v) for v in delta_hn_prim.values()]

    # Exact unrounded ridge betas for out-of-sample cross-platform evaluation
    org_w = REGIME_WEIGHTS["organic_only"]
    W_hn, _, _ = build_win_matrix_from_records(hn_records, org_w, author_dedup=True)
    W_red, _, _ = build_win_matrix_from_records(reddit_records, org_w, author_dedup=True)
    beta_hn = fit_bt_newton(W_hn, lam=PRIMARY_LAMBDA)["beta"]
    beta_red = fit_bt_newton(W_red, lam=PRIMARY_LAMBDA)["beta"]

    oos_hn_on_red = compute_brier_and_accuracy(reddit_records, beta_hn, org_w, author_dedup=True)
    ins_red = compute_brier_and_accuracy(reddit_records, beta_red, org_w, author_dedup=True)
    oos_red_on_hn = compute_brier_and_accuracy(hn_records, beta_red, org_w, author_dedup=True)
    ins_hn = compute_brier_and_accuracy(hn_records, beta_hn, org_w, author_dedup=True)

    non_hn_records = [r for r in records if r["platform"] != "hn"]
    oos_hn_on_non_hn = compute_brier_and_accuracy(
        non_hn_records,
        beta_hn,
        REGIME_WEIGHTS["primary_downweighted"],
        author_dedup=True,
    )

    def _round_opt(val: float | None, ndigits: int = 6) -> float | None:
        return round(float(val), ndigits) if val is not None else None

    def _pack_oos(
        oos: dict[str, Any],
        ins: dict[str, Any],
        ins_prefix: str,
    ) -> dict[str, Any]:
        oa, ia = oos["weighted_accuracy"], ins["weighted_accuracy"]
        ob, ib = oos["brier_score"], ins["brier_score"]
        return {
            "oos_accuracy": _round_opt(oa, 6),
            "oos_brier": _round_opt(ob, 6),
            "non_tie_weight": round(float(oos["non_tie_weight"]), 4),
            f"{ins_prefix}_in_sample_accuracy": _round_opt(ia, 6),
            f"{ins_prefix}_in_sample_brier": _round_opt(ib, 6),
            "accuracy_gap_pp": round(100.0 * (oa - ia), 2) if (oa is not None and ia is not None) else None,
            "brier_gap": round(ob - ib, 6) if (ob is not None and ib is not None) else None,
        }

    return {
        "pearson_r_vs_primary": _round_opt(r_prim, 6),
        "pearson_p_vs_primary": float(f"{p_r_prim:.6e}") if p_r_prim is not None else None,
        "spearman_rho_vs_primary": _round_opt(rho_prim, 6),
        "spearman_p_vs_primary": float(f"{p_rho_prim:.6e}") if p_rho_prim is not None else None,
        "pearson_r_vs_organic": _round_opt(r_org, 6),
        "pearson_p_vs_organic": float(f"{p_r_org:.6e}") if p_r_org is not None else None,
        "spearman_rho_vs_organic": _round_opt(rho_org, 6),
        "spearman_p_vs_organic": float(f"{p_rho_org:.6e}") if p_rho_org is not None else None,
        "pearson_r_hn_vs_reddit": _round_opt(r_red, 6),
        "pearson_p_hn_vs_reddit": float(f"{p_r_red:.6e}") if p_r_red is not None else None,
        "spearman_rho_hn_vs_reddit": _round_opt(rho_red, 6),
        "spearman_p_hn_vs_reddit": float(f"{p_rho_red:.6e}") if p_rho_red is not None else None,
        "median_ci_width_hn_only": _round_opt(med_ci_hn, 2),
        "median_ci_width_primary": _round_opt(med_ci_prim, 2),
        "median_ci_width_reddit_only": _round_opt(med_ci_red, 2),
        "median_ci_width_ratio_hn_over_primary": _round_opt(ratio_ci, 4),
        "ci_width_by_model_hn_only": ci_w_hn,
        "ci_width_by_model_primary": ci_w_prim,
        "mean_abs_delta_elo_hn_vs_primary": round(float(np.mean(abs_deltas)), 2),
        "max_abs_delta_elo_hn_vs_primary": round(float(np.max(abs_deltas)), 2),
        "delta_elo_hn_vs_primary": delta_hn_prim,
        "delta_elo_hn_vs_reddit": delta_hn_red,
        "hn_only_sample_counts": reg_hn["sample_counts"],
        "reddit_only_sample_counts": reg_red["sample_counts"],
        "out_of_sample": {
            "hn_predicting_reddit": _pack_oos(oos_hn_on_red, ins_red, "reddit"),
            "reddit_predicting_hn": _pack_oos(oos_red_on_hn, ins_hn, "hn"),
            "hn_predicting_non_hn_primary": {
                "oos_accuracy": _round_opt(oos_hn_on_non_hn["weighted_accuracy"], 6),
                "oos_brier": _round_opt(oos_hn_on_non_hn["brier_score"], 6),
                "non_tie_weight": round(float(oos_hn_on_non_hn["non_tie_weight"]), 4),
            },
        },
    }


def run_full_analysis(
    records: list[dict[str, Any]],
    dedup_stats: dict[str, Any],
    warnings: list[str],
    B: int = BOOTSTRAP_B,
) -> dict[str, Any]:
    """Run all canonical regimes (including hn_only & reddit_only), sensitivity checks, domain sub-fits, and RUM."""
    regimes: dict[str, Any] = {}
    for idx, (rname, wmap) in enumerate(REGIME_WEIGHTS.items()):
        regimes[rname] = serialize_regime_fit(
            records,
            regime_name=rname,
            regime_weights=wmap,
            lam=PRIMARY_LAMBDA,
            author_dedup=True,
            run_bootstrap=True,
            run_unpenalized=True,
            B=B,
            seed=BOOTSTRAP_SEED + idx * 17,
        )

    # First-class single-platform organic regimes: HN-Only & Reddit-Only
    hn_records = [r for r in records if r["platform"] == "hn"]
    reddit_records = [r for r in records if r["platform"] == "reddit"]
    regimes["hn_only"] = serialize_regime_fit(
        hn_records,
        regime_name="hn_only",
        regime_weights=REGIME_WEIGHTS["organic_only"],
        lam=PRIMARY_LAMBDA,
        author_dedup=True,
        run_bootstrap=True,
        run_unpenalized=True,
        B=B,
        seed=BOOTSTRAP_SEED + 73,
    )
    regimes["reddit_only"] = serialize_regime_fit(
        reddit_records,
        regime_name="reddit_only",
        regime_weights=REGIME_WEIGHTS["organic_only"],
        lam=PRIMARY_LAMBDA,
        author_dedup=True,
        run_bootstrap=True,
        run_unpenalized=True,
        B=B,
        seed=BOOTSTRAP_SEED + 89,
    )

    hn_signal_retention = compute_hn_signal_retention(
        records,
        hn_records=hn_records,
        reddit_records=reddit_records,
        regimes=regimes,
    )

    # Sensitivity: primary weights WITHOUT author-pair deduplication
    sens_no_dedup = serialize_regime_fit(
        records,
        regime_name="primary_no_author_dedup",
        regime_weights=REGIME_WEIGHTS["primary_downweighted"],
        lam=PRIMARY_LAMBDA,
        author_dedup=False,
        run_bootstrap=True,
        run_unpenalized=True,
        B=B,
        seed=BOOTSTRAP_SEED + 101,
    )

    # Descriptive: influencer-only slice (using lambda=0.10 shrinkage since smaller n)
    influencer_only = serialize_regime_fit(
        records,
        regime_name="influencer_only",
        regime_weights={
            "organic_forum": 0.0,
            "indie_low_follow": 0.0,
            "influencer_or_media": 1.0,
        },
        lam=DOMAIN_LAMBDA,
        author_dedup=True,
        run_bootstrap=True,
        run_unpenalized=True,
        B=min(B, 1000),
        seed=BOOTSTRAP_SEED + 202,
    )

    # Domain sub-fits (primary weights, lambda = 0.10, author-pair dedup within domain)
    present_domains = {r["task_domain"] for r in records}
    domains_to_fit = list(PRIMARY_DOMAINS) + [
        d for d in sorted(present_domains) if d not in PRIMARY_DOMAINS
    ]
    domain_fits: dict[str, Any] = {}
    for idx, dom in enumerate(domains_to_fit):
        dom_records = [r for r in records if r["task_domain"] == dom]
        domain_fits[dom] = serialize_regime_fit(
            dom_records,
            regime_name=f"domain_{dom}",
            regime_weights=REGIME_WEIGHTS["primary_downweighted"],
            lam=DOMAIN_LAMBDA,
            author_dedup=True,
            run_bootstrap=True,
            run_unpenalized=False,
            B=min(B, 1000),
            seed=BOOTSTRAP_SEED + 300 + idx * 13,
        )

    # Cross-regime deltas (influencer distortion vs strict organic + HN/Reddit platform tilts)
    elo_primary = regimes["primary_downweighted"]["ridge_fit"]["elo_by_model"]
    elo_organic = regimes["organic_only"]["ridge_fit"]["elo_by_model"]
    elo_org_indie = regimes["organic_plus_indie"]["ridge_fit"]["elo_by_model"]
    elo_unweighted = regimes["unweighted_all"]["ridge_fit"]["elo_by_model"]
    elo_hn = regimes["hn_only"]["ridge_fit"]["elo_by_model"]
    elo_reddit = regimes["reddit_only"]["ridge_fit"]["elo_by_model"]
    elo_no_dedup = sens_no_dedup["ridge_fit"]["elo_by_model"]

    regime_deltas: dict[str, dict[str, float]] = {}
    for m_id in MODELS:
        regime_deltas[m_id] = {
            "delta_unweighted_vs_organic": round(elo_unweighted[m_id] - elo_organic[m_id], 2),
            "delta_primary_vs_organic": round(elo_primary[m_id] - elo_organic[m_id], 2),
            "delta_unweighted_vs_primary": round(elo_unweighted[m_id] - elo_primary[m_id], 2),
            "delta_org_indie_vs_organic": round(elo_org_indie[m_id] - elo_organic[m_id], 2),
            "delta_no_dedup_vs_primary": round(elo_no_dedup[m_id] - elo_primary[m_id], 2),
            "delta_hn_vs_primary": round(elo_hn[m_id] - elo_primary[m_id], 2),
            "delta_reddit_vs_primary": round(elo_reddit[m_id] - elo_primary[m_id], 2),
            "delta_hn_vs_reddit": round(elo_hn[m_id] - elo_reddit[m_id], 2),
        }

    # Corpus breakdown by platform, tier, domain, date range
    by_platform = Counter(r["platform"] for r in records)
    by_tier = Counter(r["source_tier"] for r in records)
    by_domain = Counter(r["task_domain"] for r in records)
    by_source_file = Counter(r["source_file"] for r in records)
    dates = sorted(str(r.get("created_at", "")) for r in records if r.get("created_at"))
    unique_authors_by_tier: dict[str, int] = {}
    author_groups_by_tier: dict[str, int] = {}
    for tier in ("organic_forum", "indie_low_follow", "influencer_or_media"):
        tier_rows = [r for r in records if r["source_tier"] == tier]
        unique_authors_by_tier[tier] = len({r["author_cluster_id"] for r in tier_rows})
        author_groups_by_tier[tier] = len({r["dedup_group_id"] for r in tier_rows})

    # Random-Utility Price-Decomposed Bradley-Terry (Counterfactual Pricing RUM)
    pricing_rum = run_pricing_rum_analysis(
        records,
        primary_regime=regimes["primary_downweighted"],
        B=B,
    )

    return {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "models": MODELS,
        "model_meta": MODEL_META,
        "parameters": {
            "primary_lambda": PRIMARY_LAMBDA,
            "domain_lambda": DOMAIN_LAMBDA,
            "elo_base": ELO_BASE,
            "elo_scale": ELO_SCALE,
            "bootstrap_B": B,
            "bootstrap_seed": BOOTSTRAP_SEED,
            "min_date": MIN_DATE,
            "model_launch_dates": MODEL_LAUNCH_DATES,
        },
        "dedup_stats": dedup_stats,
        "ingestion_warnings": warnings,
        "corpus_summary": {
            "total_rows": len(records),
            "by_source_file": dict(sorted(by_source_file.items())),
            "by_platform": dict(sorted(by_platform.items())),
            "by_source_tier": dict(sorted(by_tier.items())),
            "unique_authors_by_tier": unique_authors_by_tier,
            "author_groups_by_tier": author_groups_by_tier,
            "by_domain": dict(sorted(by_domain.items())),
            "date_min": dates[0] if dates else None,
            "date_max": dates[-1] if dates else None,
            "ties_count": sum(1 for r in records if abs(r["outcome"] - 0.5) < 1e-9),
            "decisive_count": sum(1 for r in records if abs(r["outcome"] - 0.5) >= 1e-9),
            "cost_salient_count": sum(1 for r in records if r.get("is_cost_salient")),
            "pure_untimed_quality_count": sum(1 for r in records if r.get("is_pure_untimed_quality")),
            "friction_count": sum(1 for r in records if not r.get("is_pure_untimed_quality")),
            "by_driver_category": dict(sorted(Counter(r.get("driver_category", "unknown") for r in records).items())),
        },
        "regimes": regimes,
        "hn_signal_retention": hn_signal_retention,
        "sensitivity": {
            "primary_no_author_dedup": sens_no_dedup,
            "influencer_only": influencer_only,
            "regime_deltas": regime_deltas,
        },
        "domains": domain_fits,
        "pricing_rum": pricing_rum,
    }


# ---------------------------------------------------------------------------
# Output Writers: JSONL, JSON, CSV, and Self-Contained Interactive HTML
# ---------------------------------------------------------------------------

def write_outputs(
    out_dir: Path,
    records: list[dict[str, Any]],
    results: dict[str, Any],
    *,
    data_dir: Path | None = None,
    html_paths: list[Path] | None = None,
) -> dict[str, Any]:
    """Write merged JSONL, arena_results.json, arena_leaderboard.csv, and self-contained HTML output(s)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    merged_dir = data_dir if data_dir is not None else out_dir
    merged_dir.mkdir(parents=True, exist_ok=True)

    # 1. Merged & deduped JSONL
    jsonl_path = merged_dir / "pairs_merged_deduped.jsonl"
    with jsonl_path.open("w", encoding="utf-8", newline="\n") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    # 2. Complete structured results JSON
    json_path = out_dir / "arena_results.json"
    with json_path.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(results, fh, indent=2, ensure_ascii=False)
        fh.write("\n")

    # 3. Wide leaderboard CSV (10 models ranked by primary_downweighted)
    csv_path = out_dir / "arena_leaderboard.csv"
    primary = results["regimes"]["primary_downweighted"]
    elo_org = results["regimes"]["organic_only"]["ridge_fit"]["elo_by_model"]
    elo_org_ind = results["regimes"]["organic_plus_indie"]["ridge_fit"]["elo_by_model"]
    elo_unw = results["regimes"]["unweighted_all"]["ridge_fit"]["elo_by_model"]
    hn_reg = results["regimes"]["hn_only"]
    elo_hn = hn_reg["ridge_fit"]["elo_by_model"]
    rank_hn = {row["model_id"]: row["rank"] for row in hn_reg["leaderboard"]}
    elo_red = results["regimes"]["reddit_only"]["ridge_fit"]["elo_by_model"]
    elo_no_dedup = results["sensitivity"]["primary_no_author_dedup"]["ridge_fit"]["elo_by_model"]
    deltas = results["sensitivity"]["regime_deltas"]

    fieldnames = [
        "rank",
        "model_id",
        "model_label",
        "vendor",
        "released",
        "beta_primary",
        "beta_ci_low",
        "beta_ci_high",
        "beta_se_boot",
        "exp_beta_primary",
        "elo_primary",
        "elo_ci_low",
        "elo_ci_high",
        "elo_se_boot",
        "prob_rank_1",
        "expected_rank",
        "raw_quotes_n",
        "author_votes_n",
        "unique_authors_n",
        "weighted_n_primary",
        "weighted_wins_primary",
        "weighted_win_rate_primary",
        "elo_primary_unpenalized",
        "elo_organic_only",
        "elo_organic_plus_indie",
        "elo_unweighted_all",
        "elo_hn_only",
        "rank_hn_only",
        "elo_reddit_only",
        "delta_elo_hn_vs_primary",
        "delta_elo_unweighted_vs_organic",
        "delta_elo_primary_vs_organic",
        "elo_no_author_dedup",
        "elo_coding",
        "elo_reasoning_architecture",
        "elo_speed_value",
        "elo_overall",
        "price_output",
        "verbosity_mult",
        "speed_tps",
        "latency_index_s",
        "effective_task_cost",
        "elo_pure_untimed_quality",
        "elo_free_interactive",
        "indiff_price_vs_opus_s1_interactive",
    ]
    prum = results["pricing_rum"]
    pure_elo_map = prum["step1_pure_quality"]["elo_by_model"]
    free_int_map = prum["scenarios"]["free_api_interactive_patience"]["structural_3factor"]["elo_by_model"]
    opus_indiff_map = prum["indifference_by_anchor"]["claude-opus-5.5"]["structural_cost_aware_interactive"]
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in primary["leaderboard"]:
            m_id = row["model_id"]
            dom_elos = {}
            for dom in PRIMARY_DOMAINS:
                dfit = results["domains"].get(dom)
                if dfit and dfit["sample_counts"]["active_raw_rows"] > 0:
                    lb_match = next((x for x in dfit["leaderboard"] if x["model_id"] == m_id), None)
                    if lb_match and lb_match.get("raw_quotes_n", 0) > 0:
                        dom_elos[dom] = dfit["ridge_fit"]["elo_by_model"][m_id]
                    else:
                        dom_elos[dom] = ""
                else:
                    dom_elos[dom] = ""
            writer.writerow(
                {
                    "rank": row["rank"],
                    "model_id": m_id,
                    "model_label": row["model_label"],
                    "vendor": row["vendor"],
                    "released": row["released"],
                    "beta_primary": row["beta"],
                    "beta_ci_low": row.get("beta_ci_low", ""),
                    "beta_ci_high": row.get("beta_ci_high", ""),
                    "beta_se_boot": row.get("beta_se_boot", ""),
                    "exp_beta_primary": row["exp_beta"],
                    "elo_primary": row["elo"],
                    "elo_ci_low": row.get("elo_ci_low", ""),
                    "elo_ci_high": row.get("elo_ci_high", ""),
                    "elo_se_boot": row.get("elo_se_boot", ""),
                    "prob_rank_1": row.get("prob_rank_1", ""),
                    "expected_rank": row.get("expected_rank", ""),
                    "raw_quotes_n": row["raw_quotes_n"],
                    "author_votes_n": row["author_votes_n"],
                    "unique_authors_n": row["unique_authors_n"],
                    "weighted_n_primary": row["weighted_n"],
                    "weighted_wins_primary": row["weighted_wins"],
                    "weighted_win_rate_primary": (
                        row["weighted_win_rate"] if row["weighted_win_rate"] is not None else ""
                    ),
                    "elo_primary_unpenalized": (
                        row["elo_unpenalized"] if row.get("elo_unpenalized") is not None else ""
                    ),
                    "elo_organic_only": elo_org[m_id],
                    "elo_organic_plus_indie": elo_org_ind[m_id],
                    "elo_unweighted_all": elo_unw[m_id],
                    "elo_hn_only": elo_hn[m_id],
                    "rank_hn_only": rank_hn[m_id] if rank_hn[m_id] is not None else "",
                    "elo_reddit_only": elo_red[m_id],
                    "delta_elo_hn_vs_primary": deltas[m_id]["delta_hn_vs_primary"],
                    "delta_elo_unweighted_vs_organic": deltas[m_id]["delta_unweighted_vs_organic"],
                    "delta_elo_primary_vs_organic": deltas[m_id]["delta_primary_vs_organic"],
                    "elo_no_author_dedup": elo_no_dedup[m_id],
                    "elo_coding": dom_elos["coding"],
                    "elo_reasoning_architecture": dom_elos["reasoning_architecture"],
                    "elo_speed_value": dom_elos["speed_value"],
                    "elo_overall": dom_elos["overall"],
                    "price_output": MODEL_META[m_id]["price_output"],
                    "verbosity_mult": MODEL_META[m_id]["verbosity_mult"],
                    "speed_tps": MODEL_META[m_id]["speed_tps"],
                    "latency_index_s": round(1000.0 * MODEL_META[m_id]["verbosity_mult"] / MODEL_META[m_id]["speed_tps"], 2),
                    "effective_task_cost": round(MODEL_META[m_id]["price_output"] * MODEL_META[m_id]["verbosity_mult"], 3),
                    "elo_pure_untimed_quality": pure_elo_map[m_id],
                    "elo_free_interactive": free_int_map[m_id],
                    "indiff_price_vs_opus_s1_interactive": (
                        opus_indiff_map[m_id]["indifference_price_exact"]
                        if opus_indiff_map[m_id]["indifference_price_exact"] is not None
                        else ""
                    ),
                }
            )

    # 4. Self-contained interactive HTML explorer (byte-identical across all html_paths)
    html_targets = list(html_paths) if html_paths else [out_dir / "anecdata-arena.html"]
    html_str = render_interactive_html(records, results)
    for hp in html_targets:
        hp.parent.mkdir(parents=True, exist_ok=True)
        hp.write_text(html_str, encoding="utf-8", newline="\n")

    return {
        "jsonl": jsonl_path,
        "json": json_path,
        "csv": csv_path,
        "html": html_targets[0],
        "html_paths": html_targets,
    }


def _safe_json_for_script(obj: Any) -> str:
    """Serialize JSON safely for embedding inside HTML <script> tags."""
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return (
        s.replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def render_interactive_html(records: list[dict[str, Any]], results: dict[str, Any]) -> str:
    """Generate a sleek, 100% self-contained single-file HTML Anecdata Arena explorer."""
    lean_pairs = []
    for r in records:
        lean_pairs.append(
            {
                "id": r.get("pair_id", ""),
                "p": r["platform"],
                "t": r["source_tier"],
                "inf": bool(r["is_influencer"]),
                "ir": r.get("influencer_reason"),
                "u": r.get("url", ""),
                "a": r.get("author", ""),
                "am": r.get("author_meta", ""),
                "d": str(r.get("created_at", ""))[:10],
                "ts": str(r.get("created_at", "")),
                "ma": r["model_a"],
                "mb": r["model_b"],
                "y": r["outcome"],
                "sp": r["sorted_pair"],
                "cy": r["canonical_outcome"],
                "st": r.get("strength", ""),
                "dom": r.get("task_domain", "overall"),
                "q": r.get("quote", ""),
                "n": r.get("notes", ""),
                "cid": r["author_cluster_id"],
                "gid": r["dedup_group_id"],
                "gc": r["author_pair_count"],
                "ew": r["effective_vote_weight"],
                "cs": bool(r.get("is_cost_salient", False)),
                "dc": r.get("driver_category", "pure_untimed_quality"),
            }
        )

    payload = {
        "models": MODELS,
        "model_meta": MODEL_META,
        "elo_base": ELO_BASE,
        "elo_scale": ELO_SCALE,
        "primary_lambda": PRIMARY_LAMBDA,
        "domain_lambda": DOMAIN_LAMBDA,
        "generated_at_utc": results["generated_at_utc"],
        "dedup_stats": results["dedup_stats"],
        "corpus_summary": results["corpus_summary"],
        "regimes": results["regimes"],
        "hn_signal_retention": results["hn_signal_retention"],
        "sensitivity": results["sensitivity"],
        "domains": results["domains"],
        "pricing_rum": results["pricing_rum"],
        "pairs": lean_pairs,
    }
    embedded_json = _safe_json_for_script(payload)

    cs = results["corpus_summary"]
    ds = results["dedup_stats"]
    prim = results["regimes"]["primary_downweighted"]
    org_n = cs["by_source_tier"].get("organic_forum", 0)
    ind_n = cs["by_source_tier"].get("indie_low_follow", 0)
    inf_n = cs["by_source_tier"].get("influencer_or_media", 0)
    org_pct = (100.0 * org_n / cs["total_rows"]) if cs["total_rows"] > 0 else 0.0
    date_min = (cs["date_min"] or "")[:10]
    date_max = (cs["date_max"] or "")[:10]

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>LLM Anecdata Arena — 10-Model Bradley-Terry Explorer (Dec 2026)</title>
<style>
  :root {{
    --bg: #f8fafc;
    --surface: #ffffff;
    --surface-2: #f1f5f9;
    --border: #e2e8f0;
    --border-strong: #cbd5e1;
    --text: #0f172a;
    --text-muted: #475569;
    --text-subtle: #64748b;
    --accent: #2563eb;
    --accent-soft: #eff6ff;
    --emerald: #059669;
    --emerald-bg: #ecfdf5;
    --amber: #b45309;
    --amber-bg: #fffbeb;
    --rose: #be123c;
    --rose-bg: #fff1f2;
    --purple: #6d28d9;
    --purple-bg: #f5f3ff;
    --radius: 12px;
    --shadow: 0 1px 3px rgba(15, 23, 42, 0.06), 0 1px 2px rgba(15, 23, 42, 0.04);
    --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace;
    --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, "Helvetica Neue", Arial, sans-serif;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: var(--bg);
    color: var(--text);
    font-family: var(--sans);
    font-size: 14px;
    line-height: 1.5;
  }}
  .page {{
    max-width: 1360px;
    margin: 0 auto;
    padding: 24px 20px 56px;
  }}
  header.hero {{
    background: linear-gradient(135deg, #0f172a 0%, #1e293b 65%, #1e3a5f 100%);
    color: #f8fafc;
    border-radius: 16px;
    padding: 26px 28px 22px;
    margin-bottom: 20px;
    box-shadow: 0 8px 24px rgba(15, 23, 42, 0.14);
  }}
  .hero-top {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-start;
    gap: 16px;
  }}
  .hero h1 {{
    margin: 0 0 6px;
    font-size: 24px;
    font-weight: 700;
    letter-spacing: -0.02em;
  }}
  .hero-sub {{
    margin: 0;
    color: #cbd5e1;
    font-size: 13.5px;
    max-width: 820px;
  }}
  .hero-actions {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }}
  .hero-badge {{
    background: rgba(255,255,255,0.1);
    border: 1px solid rgba(255,255,255,0.18);
    border-radius: 999px;
    padding: 5px 12px;
    font-size: 12px;
    font-family: var(--mono);
    color: #e2e8f0;
    white-space: nowrap;
  }}
  .hero-link {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    background: rgba(255,255,255,0.12);
    border: 1px solid rgba(255,255,255,0.22);
    border-radius: 999px;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 600;
    color: #f8fafc;
    text-decoration: none;
    white-space: nowrap;
    transition: background 0.12s ease, border-color 0.12s ease;
  }}
  .hero-link:hover {{
    background: rgba(255,255,255,0.22);
    border-color: rgba(255,255,255,0.38);
  }}
  .retention-card {{
    margin-top: 14px;
    padding: 14px 16px;
    background: linear-gradient(135deg, #f8fafc 0%, #eff6ff 100%);
    border: 1px solid #bfdbfe;
    border-radius: 10px;
  }}
  .retention-head {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: baseline;
    gap: 8px;
    margin-bottom: 10px;
  }}
  .retention-head h3 {{
    margin: 0;
    font-size: 13.5px;
    font-weight: 700;
    color: #1e3a8a;
  }}
  .retention-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    gap: 10px;
  }}
  .retention-kpi {{
    background: rgba(255,255,255,0.88);
    border: 1px solid #dbeafe;
    border-radius: 8px;
    padding: 9px 11px;
  }}
  .retention-kpi-label {{
    font-size: 10.5px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--text-subtle);
    font-weight: 600;
  }}
  .retention-kpi-val {{
    font-size: 15px;
    font-weight: 700;
    font-family: var(--mono);
    color: var(--text);
    margin-top: 2px;
  }}
  .retention-kpi-sub {{
    font-size: 11px;
    color: var(--text-muted);
    margin-top: 2px;
  }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
    gap: 12px;
    margin-top: 18px;
  }}
  .kpi {{
    background: rgba(255,255,255,0.08);
    border: 1px solid rgba(255,255,255,0.12);
    border-radius: 10px;
    padding: 11px 14px;
  }}
  .kpi-label {{
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #94a3b8;
  }}
  .kpi-val {{
    font-size: 20px;
    font-weight: 700;
    font-family: var(--mono);
    margin-top: 2px;
    color: #ffffff;
  }}
  .kpi-note {{
    font-size: 11.5px;
    color: #cbd5e1;
    margin-top: 2px;
  }}
  .card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 20px 22px;
    margin-bottom: 18px;
    box-shadow: var(--shadow);
  }}
  .card-header {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: baseline;
    gap: 10px;
    margin-bottom: 14px;
  }}
  .card h2 {{
    margin: 0;
    font-size: 17px;
    font-weight: 700;
    letter-spacing: -0.01em;
  }}
  .card-sub {{
    font-size: 12.5px;
    color: var(--text-subtle);
  }}
  .controls-bar {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 16px;
    background: var(--surface-2);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 15px 16px;
    margin-bottom: 14px;
  }}
  .ctrl-group label.ctrl-title {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 12px;
    font-weight: 600;
    color: var(--text);
    margin-bottom: 6px;
  }}
  .ctrl-val {{
    font-family: var(--mono);
    color: var(--accent);
    background: var(--accent-soft);
    padding: 1px 6px;
    border-radius: 5px;
    font-size: 12px;
  }}
  input[type="range"] {{
    width: 100%;
    accent-color: var(--accent);
    cursor: pointer;
  }}
  .preset-row {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    margin-bottom: 14px;
  }}
  .btn {{
    border: 1px solid var(--border-strong);
    background: var(--surface);
    color: var(--text);
    padding: 6px 11px;
    border-radius: 8px;
    font-size: 12.5px;
    font-weight: 500;
    cursor: pointer;
    transition: all 0.12s ease;
  }}
  .btn:hover {{ background: var(--surface-2); border-color: #94a3b8; }}
  .btn.active {{
    background: var(--accent);
    color: #fff;
    border-color: var(--accent);
  }}
  .btn-sm {{
    padding: 4px 9px;
    font-size: 12px;
  }}
  .check-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px 14px;
    align-items: center;
  }}
  .check-pill {{
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 12.5px;
    cursor: pointer;
    user-select: none;
  }}
  select, input[type="text"] {{
    border: 1px solid var(--border-strong);
    background: var(--surface);
    color: var(--text);
    border-radius: 7px;
    padding: 6px 9px;
    font-size: 13px;
    font-family: var(--sans);
  }}
  .live-status {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    padding: 8px 12px;
    border-radius: 8px;
    background: #f0f9ff;
    border: 1px solid #bae6fd;
    font-size: 12.5px;
    color: #0c4a6e;
    margin-bottom: 14px;
  }}
  .live-status.custom {{
    background: #fefce8;
    border-color: #fde047;
    color: #713f12;
  }}
  .live-status code {{
    font-family: var(--mono);
    font-size: 12px;
  }}
  .forest-wrap {{
    width: 100%;
    overflow-x: auto;
    margin-bottom: 14px;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }}
  th {{
    text-align: left;
    font-size: 11.5px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--text-subtle);
    padding: 9px 10px;
    border-bottom: 2px solid var(--border);
    white-space: nowrap;
  }}
  td {{
    padding: 9px 10px;
    border-bottom: 1px solid var(--border);
    vertical-align: middle;
  }}
  tr:hover td {{ background: #f8fafc; }}
  .num {{
    text-align: right;
    font-family: var(--mono);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }}
  .model-cell {{
    display: flex;
    align-items: center;
    gap: 8px;
    font-weight: 600;
    white-space: nowrap;
  }}
  .dot {{
    width: 10px;
    height: 10px;
    border-radius: 999px;
    flex-shrink: 0;
  }}
  .vendor-sub {{
    font-size: 11.5px;
    font-weight: 400;
    color: var(--text-subtle);
  }}
  .delta-pos {{
    color: var(--emerald);
    background: var(--emerald-bg);
    padding: 2px 6px;
    border-radius: 5px;
    font-weight: 600;
  }}
  .delta-neg {{
    color: var(--rose);
    background: var(--rose-bg);
    padding: 2px 6px;
    border-radius: 5px;
    font-weight: 600;
  }}
  .delta-flat {{
    color: var(--text-subtle);
    background: var(--surface-2);
    padding: 2px 6px;
    border-radius: 5px;
  }}
  .two-col {{
    display: grid;
    grid-template-columns: 1.35fr 1fr;
    gap: 18px;
  }}
  @media (max-width: 1020px) {{
    .two-col {{ grid-template-columns: 1fr; }}
  }}
  /* H2H Matrix (compact scrollable 10x10 with sticky row header) */
  .h2h-table {{
    border-collapse: separate;
    border-spacing: 0;
  }}
  .h2h-table th, .h2h-table td {{
    text-align: center;
    padding: 6px 4px;
    border-right: 1px solid var(--border);
    border-bottom: 1px solid var(--border);
  }}
  .h2h-table thead th {{
    border-top: 1px solid var(--border);
    background: var(--surface-2);
    font-size: 10.5px;
  }}
  .h2h-table th.row-head {{
    text-align: left;
    min-width: 126px;
    padding: 6px 8px;
    background: var(--surface-2);
    border-left: 1px solid var(--border);
    position: sticky;
    left: 0;
    z-index: 2;
  }}
  .h2h-table thead th.row-head {{
    z-index: 3;
  }}
  .h2h-cell {{
    cursor: pointer;
    transition: transform 0.08s ease, box-shadow 0.08s ease;
    min-width: 94px;
  }}
  .h2h-cell:hover {{
    box-shadow: inset 0 0 0 2px var(--accent);
  }}
  .h2h-cell.selected {{
    box-shadow: inset 0 0 0 2.5px #0f172a;
  }}
  .h2h-diag {{
    background: #f1f5f9;
    color: #94a3b8;
    font-family: var(--mono);
  }}
  .h2h-emp {{
    font-family: var(--mono);
    font-weight: 700;
    font-size: 12px;
  }}
  .h2h-sub {{
    font-size: 10px;
    font-family: var(--mono);
    color: var(--text-muted);
    margin-top: 1px;
  }}
  .h2h-res {{
    font-size: 9.8px;
    font-family: var(--mono);
    margin-top: 1px;
  }}
  .row-unobs td {{
    opacity: 0.55;
    background: #f8fafc;
  }}
  /* Badges / Pills */
  .pill {{
    display: inline-block;
    padding: 2px 7px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 600;
    white-space: nowrap;
  }}
  .pill-organic {{ background: var(--emerald-bg); color: var(--emerald); border: 1px solid #a7f3d0; }}
  .pill-indie {{ background: var(--accent-soft); color: var(--accent); border: 1px solid #bfdbfe; }}
  .pill-influencer {{ background: var(--amber-bg); color: var(--amber); border: 1px solid #fde68a; }}
  .pill-plat {{ background: var(--surface-2); color: var(--text-muted); border: 1px solid var(--border-strong); }}
  .pill-dom {{ background: var(--purple-bg); color: var(--purple); }}
  /* Evidence Table */
  .ev-filters {{
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
    margin-bottom: 12px;
  }}
  .ev-filters input[type="text"] {{
    flex: 1 1 240px;
  }}
  .quote-text {{
    font-size: 12.8px;
    color: var(--text);
    line-height: 1.45;
    max-width: 520px;
  }}
  .notes-text {{
    font-size: 11.5px;
    color: var(--text-subtle);
    margin-top: 4px;
  }}
  .verdict-chip {{
    font-size: 12px;
    font-weight: 600;
    white-space: nowrap;
  }}
  .source-link {{
    color: var(--accent);
    text-decoration: none;
    font-size: 12px;
    font-weight: 500;
  }}
  .source-link:hover {{ text-decoration: underline; }}
  .rank-bar {{
    display: inline-flex;
    height: 10px;
    width: 90px;
    border-radius: 4px;
    overflow: hidden;
    background: #e2e8f0;
    vertical-align: middle;
  }}
  .pager {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-top: 12px;
    font-size: 12.5px;
    color: var(--text-muted);
  }}
  .tabs {{
    display: flex;
    gap: 6px;
    margin-bottom: 12px;
    border-bottom: 1px solid var(--border);
    padding-bottom: 8px;
  }}
  .tab-panel {{ display: none; }}
  .tab-panel.active {{ display: block; }}
  /* Counterfactual Pricing Calculator */
  .rum-banner {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(185px, 1fr));
    gap: 10px;
    margin-bottom: 14px;
  }}
  .rum-stat {{
    background: var(--surface-2);
    border: 1px solid var(--border);
    border-radius: 9px;
    padding: 10px 12px;
  }}
  .rum-stat-lbl {{
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--text-subtle);
  }}
  .rum-stat-val {{
    font-size: 16px;
    font-weight: 700;
    font-family: var(--mono);
    color: var(--text);
    margin-top: 2px;
  }}
  .rum-stat-sub {{
    font-size: 11px;
    color: var(--text-muted);
    margin-top: 2px;
  }}
  .price-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(242px, 1fr));
    gap: 10px;
    margin-bottom: 14px;
  }}
  .price-card {{
    background: var(--surface-2);
    border: 1px solid var(--border);
    border-radius: 9px;
    padding: 8px 10px;
    transition: border-color 0.12s ease, background 0.12s ease;
  }}
  .price-card.edited {{
    background: #eff6ff;
    border-color: #93c5fd;
  }}
  .price-card-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 6px;
    margin-bottom: 5px;
    font-size: 12px;
    font-weight: 600;
  }}
  .price-input-wrap {{
    display: flex;
    align-items: center;
    gap: 5px;
    flex-wrap: nowrap;
  }}
  .price-input {{
    width: 68px;
    padding: 3px 5px;
    font-family: var(--mono);
    font-size: 12px;
    font-weight: 600;
    border: 1px solid var(--border-strong);
    border-radius: 6px;
    background: var(--surface);
    color: var(--text);
    text-align: right;
  }}
  .price-card-meta {{
    font-size: 10.8px;
    font-family: var(--mono);
    color: var(--text-subtle);
    margin-top: 5px;
  }}
  .pill-driver {{ background: #f1f5f9; color: #334155; border: 1px solid #cbd5e1; }}
  .pill-driver-pure {{ background: #eef2ff; color: #3730a3; border: 1px solid #c7d2fe; }}
  .pill-driver-cost {{ background: #fff7ed; color: #9a3412; border: 1px solid #fed7aa; }}
  .pill-driver-lat {{ background: #f0fdfa; color: #115e59; border: 1px solid #99f6e4; }}
  .pill-underpriced {{ background: var(--emerald-bg); color: var(--emerald); border: 1px solid #a7f3d0; }}
  .pill-overpriced {{ background: var(--rose-bg); color: var(--rose); border: 1px solid #fecdd3; }}
  .pill-fair {{ background: var(--surface-2); color: var(--text-muted); border: 1px solid var(--border-strong); }}
  .pill-anchor {{ background: var(--accent-soft); color: var(--accent); border: 1px solid #bfdbfe; }}
  footer.foot {{
    margin-top: 24px;
    text-align: center;
    font-size: 12px;
    color: var(--text-subtle);
  }}
</style>
</head>
<body>
<div class="page">
  <header class="hero">
    <div class="hero-top">
      <div>
        <h1>LLM Anecdata Arena — 10-Model Unified Linear Rating</h1>
        <p class="hero-sub">
          Weighted Bradley-Terry MLE fitted to organic hands-on developer comparisons across 10 Dec 2026 frontier &amp; fast-tier LLMs (HN, Reddit, dev forums, indie logs, and downweighted 0.20× YouTube/X/media). All math runs live in-browser.
        </p>
      </div>
      <div class="hero-actions">
        <div class="hero-badge">Window: {html_lib.escape(date_min)} → {html_lib.escape(date_max)} · λ={PRIMARY_LAMBDA}</div>
        <a class="hero-link" href="https://github.com/spoj/anecdata-arena" target="_blank" rel="noopener noreferrer" title="View source, data, and methodology on GitHub">
          <svg width="14" height="14" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0 0 16 8c0-4.42-3.58-8-8-8z"/></svg>
          GitHub
        </a>
      </div>
    </div>
    <div class="kpi-grid">
      <div class="kpi">
        <div class="kpi-label">Verified Pairwise Quotes</div>
        <div class="kpi-val">{cs["total_rows"]}</div>
        <div class="kpi-note">{cs["decisive_count"]} decisive · {cs["ties_count"]} ties</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Net Author-Pair Votes</div>
        <div class="kpi-val">{ds["unique_author_pair_groups"]}</div>
        <div class="kpi-note">Max 1 vote / author-pair ({ds["extra_rows_downweighted_by_author_pair_cap"]} capped)</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Unique Human Authors</div>
        <div class="kpi-val">{ds["unique_author_clusters"]}</div>
        <div class="kpi-note">Clustered bootstrap (B={results["parameters"]["bootstrap_B"]:,})</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Organic Forum Share</div>
        <div class="kpi-val">{org_pct:.1f}%</div>
        <div class="kpi-note">Org {org_n} · Indie {ind_n} · Inf {inf_n}</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Primary Fit Quality</div>
        <div class="kpi-val">R²={prim["ridge_fit"]["mcfadden_r2"]:.3f}</div>
        <div class="kpi-note">Brier={prim["calibration"]["brier_score"]:.3f} · Acc={100.0*(prim["calibration"]["weighted_accuracy"] or 0):.1f}%</div>
      </div>
    </div>
  </header>

  <!-- Live Interactive Re-Fitter + 1D Forest Plot -->
  <section class="card">
    <div class="card-header">
      <h2>1. Linear Bradley-Terry Scale &amp; Live In-Browser Re-Fitter</h2>
      <span class="card-sub">Elo Rᵢ = 1500 + (400 / ln 10)·βᵢ · Mean β = 0.00 · Mean Elo = 1500</span>
    </div>

    <div class="preset-row">
      <span style="font-size:12px;font-weight:600;color:var(--text-subtle);">Presets:</span>
      <button class="btn active" data-preset="primary_downweighted">All Default (Inf 0.20×)</button>
      <button class="btn" data-preset="hn_only">HN-Only</button>
      <button class="btn" data-preset="reddit_only">Reddit-Only</button>
      <button class="btn" data-preset="organic_only">Pure Organic</button>
      <button class="btn" data-preset="organic_plus_indie">Organic + Indie (0× Inf)</button>
      <button class="btn" data-preset="unweighted_all">Unweighted All-Web (1.0×)</button>
      <button class="btn" id="btn-live-boot" style="margin-left:auto;" title="Run 500 author-clustered bootstrap resamples right now in JS for the current custom filter">↻ Run Live 500× Bootstrap</button>
    </div>

    <div class="controls-bar">
      <div class="ctrl-group">
        <label class="ctrl-title" for="slider-inf">
          Influencer / Media Weight
          <span class="ctrl-val" id="val-inf">0.20×</span>
        </label>
        <input type="range" id="slider-inf" min="0" max="1" step="0.05" value="0.20" />
      </div>
      <div class="ctrl-group">
        <label class="ctrl-title" for="slider-indie">
          Indie / Low-Follow Weight
          <span class="ctrl-val" id="val-indie">0.85×</span>
        </label>
        <input type="range" id="slider-indie" min="0" max="1" step="0.05" value="0.85" />
      </div>
      <div class="ctrl-group">
        <label class="ctrl-title" for="sel-domain">
          Task Domain Filter
          <span class="ctrl-val" id="val-lambda-badge">λ = 0.02</span>
        </label>
        <div style="display:flex;gap:8px;">
          <select id="sel-domain" style="flex:1;">
            <option value="all">All Domains</option>
            <option value="coding">Coding</option>
            <option value="reasoning_architecture">Reasoning &amp; Architecture</option>
            <option value="speed_value">Speed &amp; Value</option>
            <option value="overall">Overall</option>
            <option value="writing_general">Writing / General</option>
          </select>
          <select id="sel-lambda" title="L2 Ridge Penalty λ">
            <option value="0.02" selected>λ=0.02</option>
            <option value="0.00">λ=0.00 (MLE)</option>
            <option value="0.10">λ=0.10</option>
          </select>
        </div>
      </div>
      <div class="ctrl-group">
        <label class="ctrl-title">Platforms &amp; Anti-Brigading</label>
        <div class="check-row" style="margin-bottom:6px;">
          <label class="check-pill"><input type="checkbox" class="plat-cb" value="hn" checked /> HN</label>
          <label class="check-pill"><input type="checkbox" class="plat-cb" value="reddit" checked /> Reddit</label>
          <label class="check-pill"><input type="checkbox" class="plat-cb" value="dev_forums" checked /> Dev Forums</label>
          <label class="check-pill"><input type="checkbox" class="plat-cb" value="indie" checked /> Indie</label>
          <label class="check-pill"><input type="checkbox" class="plat-cb" value="influencer" checked /> Influencer/Media</label>
        </div>
        <label class="check-pill" style="font-weight:600;color:var(--text);">
          <input type="checkbox" id="cb-dedup" checked /> Max 1 net vote per (platform, author, pair)
        </label>
      </div>
    </div>

    <div class="live-status" id="live-status"></div>

    <div class="forest-wrap" id="forest-container"></div>

    <div style="overflow-x:auto;">
      <table id="leaderboard-table">
        <thead>
          <tr>
            <th>#</th>
            <th>Model</th>
            <th class="num">Arena Elo (95% CI)</th>
            <th class="num">Log-Odds <span style="text-transform:none">β</span> (95% CI)</th>
            <th class="num">Rel. Strength <span style="text-transform:none">e<sup>β</sup></span></th>
            <th class="num">Weighted W–L (n)</th>
            <th class="num">Win Rate</th>
            <th class="num">Authors / Quotes</th>
            <th class="num">P(#1)</th>
          </tr>
        </thead>
        <tbody id="leaderboard-tbody"></tbody>
      </table>
    </div>
  </section>

  <!-- Regime Comparison + Rank Probability & Domain Sub-fits -->
  <section class="card">
    <div class="card-header">
      <h2>2. Sensitivity Across Weight Regimes, Domains &amp; Rank Probabilities</h2>
      <span class="card-sub">Quantifies exact Δ Elo distortion when influencer content is weighted 1.0× vs strict organic forums</span>
    </div>
    <div class="tabs">
      <button class="btn btn-sm active" data-tab="tab-regimes">Weight Regimes (Influencer Distortion)</button>
      <button class="btn btn-sm" data-tab="tab-domains">Task Domain Sub-Fits (λ=0.10)</button>
      <button class="btn btn-sm" data-tab="tab-ranks">Bootstrap Rank Probabilities</button>
    </div>

    <div class="tab-panel active" id="tab-regimes" style="overflow-x:auto;">
      <table>
        <thead>
          <tr>
            <th>Model</th>
            <th class="num">Primary (0.20× Inf)</th>
            <th class="num">Strict Organic Only</th>
            <th class="num">Organic + Indie</th>
            <th class="num">Unweighted All-Web</th>
            <th class="num" id="reg-head-hn">HN-Only</th>
            <th class="num" id="reg-head-reddit">Reddit-Only</th>
            <th class="num">Δ(HN − Primary)</th>
            <th class="num">Δ(Unw − Org)</th>
            <th class="num">Δ(Prim − Org)</th>
            <th class="num">Exact MLE (<span style="text-transform:none">λ</span>=0)</th>
            <th class="num">No Author-Dedup</th>
          </tr>
        </thead>
        <tbody id="regime-tbody"></tbody>
      </table>
      <p id="regime-footnote" class="card-sub" style="margin:10px 0 0;"></p>
      <div id="hn-retention-card" class="retention-card"></div>
    </div>

    <div class="tab-panel" id="tab-domains" style="overflow-x:auto;">
      <table>
        <thead>
          <tr>
            <th>Model</th>
            <th class="num" id="dom-head-coding">Coding</th>
            <th class="num" id="dom-head-reasoning_architecture">Reasoning &amp; Arch</th>
            <th class="num" id="dom-head-speed_value">Speed &amp; Value</th>
            <th class="num" id="dom-head-overall">Overall</th>
            <th class="num" id="dom-head-writing_general">Writing / Gen</th>
          </tr>
        </thead>
        <tbody id="domain-tbody"></tbody>
      </table>
      <p class="card-sub" style="margin:10px 0 0;">
        Domain sub-fits use primary tier weights (1.0 / 0.85 / 0.20) with stronger ridge shrinkage (λ = 0.10) to stabilize smaller per-domain samples; author-pair deduplication is applied within each domain.
      </p>
    </div>

    <div class="tab-panel" id="tab-ranks" style="overflow-x:auto;">
      <table>
        <thead>
          <tr>
            <th>Model (Primary Order)</th>
            <th class="num">P(Rank #1)</th>
            <th class="num">P(Rank #2)</th>
            <th class="num">P(Rank #3)</th>
            <th class="num">P(Rank #4)</th>
            <th class="num">P(Rank #5)</th>
            <th class="num">P(Rank #6)</th>
            <th class="num">P(Rank #7)</th>
            <th class="num">P(Rank #8)</th>
            <th class="num">P(Rank #9)</th>
            <th class="num">P(Rank #10)</th>
            <th class="num">Expected Rank</th>
          </tr>
        </thead>
        <tbody id="rank-tbody"></tbody>
      </table>
      <p class="card-sub" style="margin:10px 0 0;">
        Estimated from B = {results["parameters"]["bootstrap_B"]:,} author-clustered bootstrap resamples (resampling unique (platform, author) clusters with replacement) under the primary regime.
      </p>
    </div>
  </section>

  <!-- 10x10 Head-to-Head Matrix -->
  <section class="card">
    <div class="card-header">
      <h2>3. 10×10 Head-to-Head Calibration Matrix (Row beats Column)</h2>
      <span class="card-sub">Empirical weighted win rate · raw (W-T-L, n) · BT fitted P(row ≻ col) · residual (emp − BT). Horizontally scrollable with pinned row names; click any cell to filter quotes below.</span>
    </div>
    <div style="overflow-x:auto;" id="h2h-container"></div>
  </section>

  <!-- Two-Step 3-Factor Counterfactual Pricing, Latency & Indifference-Price Calculator -->
  <section class="card">
    <div class="card-header">
      <h2>4. 3-Factor Counterfactual Pricing, Latency &amp; 50/50 Indifference Calculator</h2>
      <span class="card-sub">Two-Step BLP/Murphy-Topel Decomposition: uᵢ = αᵢᵖᵘʳᵉ − s_cost·γ_cost·ln(pᵢ·vᵢ) − s_lat·γ_lat·ln(1000·vᵢ / tpsᵢ)</span>
    </div>
    <div class="rum-banner" id="rum-banner"></div>

    <div class="preset-row">
      <span style="font-size:12px;font-weight:600;color:var(--text-subtle);">Scenarios:</span>
      <button class="btn active" data-price-preset="market_mix">1. Current Market Mix</button>
      <button class="btn" data-price-preset="free_untimed">2. Free &amp; Untimed Pure Capability</button>
      <button class="btn" data-price-preset="free_interactive">3. Free API + Interactive Patience</button>
      <button class="btn" data-price-preset="half_fa">4. Fable &amp; Astra Half-Price ($20/M)</button>
      <button class="btn" data-price-preset="carbon_fast">5. Carbon 2.5× Faster Serving (38→95 tok/s)</button>
    </div>

    <div class="controls-bar">
      <div class="ctrl-group">
        <label class="ctrl-title" for="slider-scost">
          Price / Quota Sensitivity (<span style="text-transform:none">s_cost</span>)
          <span class="ctrl-val" id="val-scost">0%</span>
        </label>
        <input type="range" id="slider-scost" min="0" max="1" step="0.01" value="0.40" />
        <div style="display:flex;gap:6px;margin-top:6px;flex-wrap:wrap;">
          <button class="btn btn-sm" data-scost-snap="0">0% Free</button>
          <button class="btn btn-sm" data-scost-snap="cbar" id="btn-snap-cbar">C̄ Market</button>
          <button class="btn btn-sm" data-scost-snap="1">100% Cost-Aware</button>
        </div>
      </div>
      <div class="ctrl-group">
        <label class="ctrl-title" for="slider-slat">
          Latency / Wait-Time Sensitivity (<span style="text-transform:none">s_lat</span>)
          <span class="ctrl-val" id="val-slat">0%</span>
        </label>
        <input type="range" id="slider-slat" min="0" max="1" step="0.01" value="0.25" />
        <div style="display:flex;gap:6px;margin-top:6px;flex-wrap:wrap;">
          <button class="btn btn-sm" data-slat-snap="0">0% Untimed</button>
          <button class="btn btn-sm" data-slat-snap="lbar" id="btn-snap-lbar">L̄ Interactive</button>
          <button class="btn btn-sm" data-slat-snap="1">100% Impatient</button>
        </div>
      </div>
      <div class="ctrl-group">
        <label class="ctrl-title" for="sel-rum-view">Counterfactual Reranking View</label>
        <select id="sel-rum-view" style="width:100%;">
          <option value="structural" selected>Structural 3-Factor (α_pure − s_cost·γ_cost·ln(p·v) − s_lat·γ_lat·ln(lat))</option>
          <option value="local">Observed-Anchored Local-Delta (β_obs − Δcost − Δlat)</option>
        </select>
        <div class="vendor-sub" style="margin-top:5px;" id="rum-view-note">Structural utility separating pure quality, task cost, and wait time.</div>
      </div>
      <div class="ctrl-group">
        <label class="ctrl-title" for="sel-anchor">50/50 Indifference Anchor Model</label>
        <select id="sel-anchor" style="width:100%;"></select>
        <div class="vendor-sub" style="margin-top:5px;">Solves list output price pᵢ* where P(model i ≻ anchor) = 50.0% (accounting for verbosity vᵢ &amp; latency).</div>
      </div>
    </div>

    <div style="font-size:12px;font-weight:600;color:var(--text-subtle);margin-bottom:6px;">
      Editable Per-Model List Output Prices ($/1M Out) &amp; Serving Speeds (tok/s) — live verbosity-adjusted task cost &amp; latency:
    </div>
    <div class="price-grid" id="price-grid"></div>

    <div style="overflow-x:auto;">
      <table>
        <thead>
          <tr>
            <th>Rank (<span style="text-transform:none">Δ</span>)</th>
            <th>Model &amp; Serving Spec</th>
            <th class="num">Observed Elo</th>
            <th class="num">Untimed Pure-Cap <span style="text-transform:none">α</span> Elo</th>
            <th class="num">Free + Interactive Elo</th>
            <th class="num">Counterfactual Elo (<span style="text-transform:none">Δ</span>)</th>
            <th class="num" id="th-indiff-opus">50/50 Indiff. List $/1M vs Opus ($20)</th>
            <th class="num" id="th-indiff-anchor">50/50 Indiff. List $/1M vs Anchor</th>
          </tr>
        </thead>
        <tbody id="rum-tbody"></tbody>
      </table>
    </div>
    <p id="rum-footnote" class="card-sub" style="margin:10px 0 0;"></p>
  </section>

  <!-- Searchable & Filterable Verbatim Evidence Table -->
  <section class="card">
    <div class="card-header">
      <h2>5. Searchable Verbatim Anecdata Evidence</h2>
      <span class="card-sub" id="ev-count-label"></span>
    </div>
    <div class="ev-filters">
      <input type="text" id="ev-search" placeholder="Search verbatim quote, author, notes, or URL..." />
      <select id="ev-model">
        <option value="all">Any Model</option>
      </select>
      <select id="ev-tier">
        <option value="all">All Tiers</option>
        <option value="organic_forum">Organic Forum (1.0×)</option>
        <option value="indie_low_follow">Indie / Low-Follow (0.85×)</option>
        <option value="influencer_or_media">Influencer / Media (0.20×)</option>
      </select>
      <select id="ev-platform">
        <option value="all">All Platforms</option>
      </select>
      <select id="ev-domain">
        <option value="all">All Domains</option>
        <option value="coding">Coding</option>
        <option value="reasoning_architecture">Reasoning &amp; Arch</option>
        <option value="speed_value">Speed &amp; Value</option>
        <option value="overall">Overall</option>
        <option value="writing_general">Writing / General</option>
      </select>
      <select id="ev-driver">
        <option value="all">All Decision Drivers</option>
        <option value="pure_untimed_quality">Pure Untimed Quality</option>
        <option value="cost_quota">Cost / Quota</option>
        <option value="speed_latency">Speed / Latency</option>
        <option value="cost_and_latency">Cost + Latency</option>
        <option value="implicit_daily_workflow">Implicit Daily Workflow</option>
      </select>
      <select id="ev-verdict">
        <option value="all">Wins &amp; Ties</option>
        <option value="win">Decisive Wins Only</option>
        <option value="tie">Explicit Ties Only</option>
      </select>
      <button class="btn btn-sm" id="ev-clear">Reset Filters</button>
    </div>
    <div id="ev-pair-chip" style="display:none;margin-bottom:10px;"></div>
    <div style="overflow-x:auto;">
      <table>
        <thead>
          <tr>
            <th>Source &amp; Tier</th>
            <th>Author &amp; Date</th>
            <th>Head-to-Head Verdict</th>
            <th>Domain</th>
            <th>Verbatim Quote &amp; Notes</th>
            <th>Link</th>
          </tr>
        </thead>
        <tbody id="ev-tbody"></tbody>
      </table>
    </div>
    <div class="pager">
      <span id="ev-page-info"></span>
      <div style="display:flex;gap:8px;">
        <button class="btn btn-sm" id="ev-prev">← Prev</button>
        <button class="btn btn-sm" id="ev-next">Next →</button>
      </div>
    </div>
  </section>

  <footer class="foot">
    Generated {html_lib.escape(results["generated_at_utc"])} · Self-contained zero-CDN HTML · Weighted Bradley-Terry Newton-Raphson Solver (Python + Vanilla JS parity verified) · <a href="https://github.com/spoj/anecdata-arena" target="_blank" rel="noopener noreferrer" style="color:var(--accent);text-decoration:none;font-weight:600;">spoj/anecdata-arena</a> (MIT License)
  </footer>
</div>

<script id="arena-data" type="application/json">{embedded_json}</script>
<script>
(function() {{
  "use strict";

  const DATA = JSON.parse(document.getElementById("arena-data").textContent);
  const MODELS = DATA.models;
  const META = DATA.model_meta;
  const M = MODELS.length;
  const M_IDX = Object.fromEntries(MODELS.map((m, i) => [m, i]));
  const ELO_BASE = DATA.elo_base;
  const ELO_SCALE = DATA.elo_scale;

  const PLAT_LABELS = {{
    hn: "HN",
    reddit: "Reddit",
    cursor_forum: "Cursor Forum",
    openai_forum: "OpenAI Forum",
    google_forum: "Google AI Forum",
    github: "GitHub",
    indie_blog: "Indie Blog",
    x_low_follow: "X (Low-Follow)",
    x_influencer: "X (Influencer)",
    youtube_influencer: "YouTube",
    media_blog: "Media Blog"
  }};

  const DOM_LABELS = {{
    coding: "Coding",
    reasoning_architecture: "Reasoning / Arch",
    speed_value: "Speed / Value",
    overall: "Overall",
    writing_general: "Writing / Gen"
  }};

  // -------------------- Math Helpers (Exact Parity with Python) --------------------
  function sigmoid(x) {{
    if (x >= 0) {{
      const z = Math.exp(-x);
      return 1.0 / (1.0 + z);
    }} else {{
      const z = Math.exp(x);
      return z / (1.0 + z);
    }}
  }}

  function logSigmoid(x) {{
    if (x >= 0) return -Math.log1p(Math.exp(-x));
    return x - Math.log1p(Math.exp(x));
  }}

  function solveLinearSystem(A_in, b_in) {{
    const n = b_in.length;
    const A = A_in.map((row, i) => row.slice().concat([b_in[i]]));
    for (let col = 0; col < n; col++) {{
      let pivot = col;
      let maxAbs = Math.abs(A[col][col]);
      for (let r = col + 1; r < n; r++) {{
        if (Math.abs(A[r][col]) > maxAbs) {{
          maxAbs = Math.abs(A[r][col]);
          pivot = r;
        }}
      }}
      if (maxAbs < 1e-14) return null;
      if (pivot !== col) {{
        const tmp = A[col]; A[col] = A[pivot]; A[pivot] = tmp;
      }}
      const diag = A[col][col];
      for (let r = col + 1; r < n; r++) {{
        const factor = A[r][col] / diag;
        for (let c = col; c <= n; c++) A[r][c] -= factor * A[col][c];
      }}
    }}
    const x = new Array(n).fill(0);
    for (let r = n - 1; r >= 0; r--) {{
      let s = A[r][n];
      for (let c = r + 1; c < n; c++) s -= A[r][c] * x[c];
      x[r] = s / A[r][r];
    }}
    return x;
  }}

  function invertMatrix(M_in) {{
    const n = M_in.length;
    const inv = Array.from({{length: n}}, () => new Array(n).fill(0));
    for (let j = 0; j < n; j++) {{
      const e = new Array(n).fill(0);
      e[j] = 1.0;
      const col = solveLinearSystem(M_in, e);
      if (!col) return null;
      for (let i = 0; i < n; i++) inv[i][j] = col[i];
    }}
    return inv;
  }}

  function isStronglyConnected(W) {{
    // BFS forward & backward from node 0 on directed win edges W[i][j] > 1e-12
    function bfs(rev) {{
      const vis = new Array(M).fill(false);
      const q = [0];
      vis[0] = true;
      while (q.length) {{
        const u = q.shift();
        for (let v = 0; v < M; v++) {{
          if (u === v || vis[v]) continue;
          const val = rev ? W[v][u] : W[u][v];
          if (val > 1e-12) {{ vis[v] = true; q.push(v); }}
        }}
      }}
      return vis.every(Boolean);
    }}
    return bfs(false) && bfs(true);
  }}

  function btEval(beta, W, lam) {{
    let ll = 0;
    const grad = new Array(M).fill(0);
    const H = Array.from({{length: M}}, () => new Array(M).fill(0));
    for (let i = 0; i < M; i++) {{
      ll -= 0.5 * lam * beta[i] * beta[i];
      grad[i] -= lam * beta[i];
      H[i][i] += lam;
      for (let j = 0; j < M; j++) {{
        if (i === j) continue;
        const wij = W[i][j];
        const nij = wij + W[j][i];
        const diff = beta[i] - beta[j];
        if (wij > 0) ll += wij * logSigmoid(diff);
        if (nij > 0) {{
          const p = sigmoid(diff);
          grad[i] += wij - nij * p;
          const v = nij * p * (1.0 - p);
          H[i][i] += v;
          H[i][j] -= v;
        }}
      }}
    }}
    return {{ll, grad, H}};
  }}

  function computeFisherSE(H) {{
    // Helmert orthonormal basis Q (M x (M-1)) for zero-sum subspace sum(x)=0
    const Q = Array.from({{length: M}}, () => new Array(M - 1).fill(0));
    for (let k = 0; k < M - 1; k++) {{
      const norm = Math.sqrt((k + 1) * (k + 2));
      for (let i = 0; i <= k; i++) Q[i][k] = 1.0 / norm;
      Q[k + 1][k] = -(k + 1) / norm;
    }}
    const d = M - 1;
    const Hsub = Array.from({{length: d}}, () => new Array(d).fill(0));
    for (let a = 0; a < d; a++) {{
      for (let b = 0; b < d; b++) {{
        let s = 0;
        for (let i = 0; i < M; i++) {{
          for (let j = 0; j < M; j++) s += Q[i][a] * H[i][j] * Q[j][b];
        }}
        Hsub[a][b] = s;
      }}
    }}
    const covSub = invertMatrix(Hsub);
    if (!covSub) return new Array(M).fill(NaN);
    const se = new Array(M).fill(0);
    for (let i = 0; i < M; i++) {{
      let v = 0;
      for (let a = 0; a < d; a++) {{
        for (let b = 0; b < d; b++) v += Q[i][a] * covSub[a][b] * Q[i][b];
      }}
      se[i] = Math.sqrt(Math.max(v, 0));
    }}
    return se;
  }}

  function fitBT(W, lam) {{
    let effLam = lam;
    let fallbackReason = null;
    if (lam === 0 && !isStronglyConnected(W)) {{
      effLam = 0.02;
      fallbackReason = "Directed win graph not strongly connected (0%/100% separation) -> stabilized with λ=0.02";
    }}
    let beta = new Array(M).fill(0);
    let iters = 0;
    let gradInf = 0;
    for (let it = 1; it <= 80; it++) {{
      iters = it;
      const {{ll, grad, H}} = btEval(beta, W, effLam);
      gradInf = Math.max(...grad.map(Math.abs));
      if (gradInf < 1e-12) break;
      const Hsys = effLam > 0 ? H : H.map(r => r.map(x => x + 1.0));
      let step = solveLinearSystem(Hsys, grad);
      if (!step) {{
        const Hreg = Hsys.map((r, i) => r.map((x, j) => x + (i === j ? 1e-6 : 0)));
        step = solveLinearSystem(Hreg, grad) || grad.slice();
      }}
      if (effLam === 0) {{
        const meanS = step.reduce((a, b) => a + b, 0) / M;
        step = step.map(x => x - meanS);
      }}
      let slope = grad.reduce((s, g, i) => s + g * step[i], 0);
      if (slope <= 0) {{ step = grad.slice(); slope = grad.reduce((s, g) => s + g * g, 0); }}
      let alpha = 1.0;
      while (alpha > 1e-12) {{
        const cand = beta.map((b, i) => b + alpha * step[i]);
        if (effLam === 0) {{
          const m = cand.reduce((a, b) => a + b, 0) / M;
          for (let i = 0; i < M; i++) cand[i] -= m;
        }}
        const {{ll: llNew}} = btEval(cand, W, effLam);
        if (llNew >= ll + 1e-4 * alpha * slope - 1e-15) {{
          beta = cand;
          break;
        }}
        alpha *= 0.5;
      }}
    }}
    const meanB = beta.reduce((a, b) => a + b, 0) / M;
    beta = beta.map(x => x - meanB);
    const fin = btEval(beta, W, effLam);
    const finData = btEval(beta, W, 0);
    gradInf = Math.max(...fin.grad.map(Math.abs));
    const totalW = W.reduce((s, r) => s + r.reduce((a, b) => a + b, 0), 0);
    const nullLL = -totalW * Math.log(2.0);
    const r2 = Math.abs(nullLL) > 1e-12 ? (1.0 - finData.ll / nullLL) : 0;
    const seBeta = computeFisherSE(fin.H);
    return {{
      beta,
      elo: beta.map(b => ELO_BASE + ELO_SCALE * b),
      expBeta: beta.map(b => Math.exp(b)),
      seBeta,
      seElo: seBeta.map(s => ELO_SCALE * s),
      gradInf,
      iters,
      effLam,
      fallbackReason,
      totalW,
      r2
    }};
  }}

  function runFastBootstrapJS(clusterList, lam, B) {{
    const C = clusterList.length;
    if (C === 0) return null;
    const betaDraws = Array.from({{length: M}}, () => new Array(B));
    const rankCounts = Array.from({{length: M}}, () => new Array(M).fill(0));
    // Deterministic xorshift32 for reproducible interactive bootstrap
    let seed = 20261208 >>> 0;
    function rand() {{
      seed ^= seed << 13; seed >>>= 0;
      seed ^= seed >>> 17; seed >>>= 0;
      seed ^= seed << 5; seed >>>= 0;
      return (seed >>> 0) / 4294967296;
    }}
    for (let b = 0; b < B; b++) {{
      const Wb = Array.from({{length: M}}, () => new Array(M).fill(0));
      for (let k = 0; k < C; k++) {{
        const pick = Math.floor(rand() * C);
        const Wc = clusterList[pick];
        for (let i = 0; i < M; i++) {{
          for (let j = 0; j < M; j++) Wb[i][j] += Wc[i][j];
        }}
      }}
      const res = fitBT(Wb, Math.max(lam, 0.02));
      for (let i = 0; i < M; i++) betaDraws[i][b] = res.beta[i];
      const ord = Array.from({{length: M}}, (_, i) => i).sort((a, c) => res.beta[c] - res.beta[a]);
      ord.forEach((mIdx, r) => {{ rankCounts[mIdx][r] += 1; }});
    }}
    const ciLo = [], ciHi = [], eloLo = [], eloHi = [], prob1 = [];
    for (let i = 0; i < M; i++) {{
      const arr = betaDraws[i].slice().sort((a, b) => a - b);
      const lo = arr[Math.floor(0.025 * (B - 1))];
      const hi = arr[Math.ceil(0.975 * (B - 1))];
      ciLo.push(lo); ciHi.push(hi);
      eloLo.push(ELO_BASE + ELO_SCALE * lo);
      eloHi.push(ELO_BASE + ELO_SCALE * hi);
      prob1.push(rankCounts[i][0] / B);
    }}
    return {{betaLo: ciLo, betaHi: ciHi, eloLo, eloHi, prob1, B}};
  }}

  // -------------------- State & Helpers --------------------
  const state = {{
    wInf: 0.20,
    wIndie: 0.85,
    lam: 0.02,
    domain: "all",
    dedup: true,
    plats: new Set(["hn", "reddit", "dev_forums", "indie", "influencer"]),
    liveBoot: null,
    selectedPair: null,
    evPage: 1,
    evPageSize: 25
  }};

  function escapeHtml(str) {{
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }}

  function safeUrl(u) {{
    const s = String(u || "").trim();
    return (s.startsWith("https://") || s.startsWith("http://")) ? s : "#";
  }}

  function platBucket(pair) {{
    if (pair.p === "hn") return "hn";
    if (pair.p === "reddit") return "reddit";
    if (pair.t === "organic_forum") return "dev_forums";
    if (pair.t === "indie_low_follow") return "indie";
    return "influencer";
  }}

  function matchingPrecomputedRegime() {{
    const allPlats = state.plats.size === 5;
    if (!state.dedup || Math.abs(state.lam - 0.02) > 1e-6 || state.domain !== "all") return null;
    if (state.plats.size === 1 && state.plats.has("hn")) return "hn_only";
    if (state.plats.size === 1 && state.plats.has("reddit")) return "reddit_only";
    if (allPlats && Math.abs(state.wInf - 0.20) < 1e-6 && Math.abs(state.wIndie - 0.85) < 1e-6) return "primary_downweighted";
    if (allPlats && Math.abs(state.wInf - 1.00) < 1e-6 && Math.abs(state.wIndie - 1.00) < 1e-6) return "unweighted_all";
    if (allPlats && Math.abs(state.wInf - 0.00) < 1e-6 && Math.abs(state.wIndie - 0.85) < 1e-6) return "organic_plus_indie";
    if (Math.abs(state.wInf - 0.00) < 1e-6 && Math.abs(state.wIndie - 0.00) < 1e-6 &&
        state.plats.has("hn") && state.plats.has("reddit") && state.plats.has("dev_forums")) return "organic_only";
    return null;
  }}

  function getFilteredAndAggregated() {{
    const wTier = {{
      organic_forum: 1.0,
      indie_low_follow: state.wIndie,
      influencer_or_media: state.wInf
    }};
    const active = DATA.pairs.filter(r => {{
      if (!state.plats.has(platBucket(r))) return false;
      if (state.domain !== "all" && r.dom !== state.domain) return false;
      return (wTier[r.t] ?? 0) > 0;
    }});

    const W = Array.from({{length: M}}, () => new Array(M).fill(0));
    const rawCounts = Array.from({{length: M}}, () => Array.from({{length: M}}, () => [0, 0, 0]));
    const grpCounts = Array.from({{length: M}}, () => new Array(M).fill(0));
    const modelRawN = new Array(M).fill(0);
    const modelAuthors = Array.from({{length: M}}, () => new Set());
    const clusterMap = new Map();

    function addClusterW(cid, i, j, wij, wji) {{
      let Wc = clusterMap.get(cid);
      if (!Wc) {{
        Wc = Array.from({{length: M}}, () => new Array(M).fill(0));
        clusterMap.set(cid, Wc);
      }}
      Wc[i][j] += wij;
      Wc[j][i] += wji;
    }}

    if (state.dedup) {{
      const groups = new Map();
      for (const r of active) {{
        if (!groups.has(r.gid)) groups.set(r.gid, []);
        groups.get(r.gid).push(r);
      }}
      for (const rows of groups.values()) {{
        const i = M_IDX[rows[0].sp[0]];
        const j = M_IDX[rows[0].sp[1]];
        const cid = rows[0].cid;
        const gW = Math.max(...rows.map(r => wTier[r.t]));
        const meanY = rows.reduce((s, r) => s + r.cy, 0) / rows.length;
        const wij = gW * meanY;
        const wji = gW * (1 - meanY);
        W[i][j] += wij; W[j][i] += wji;
        addClusterW(cid, i, j, wij, wji);
        grpCounts[i][j] += 1; grpCounts[j][i] += 1;
        modelAuthors[i].add(cid); modelAuthors[j].add(cid);
        for (const r of rows) {{
          modelRawN[i] += 1; modelRawN[j] += 1;
          if (r.cy > 0.75) {{ rawCounts[i][j][0]++; rawCounts[j][i][2]++; }}
          else if (r.cy < 0.25) {{ rawCounts[i][j][2]++; rawCounts[j][i][0]++; }}
          else {{ rawCounts[i][j][1]++; rawCounts[j][i][1]++; }}
        }}
      }}
    }} else {{
      for (const r of active) {{
        const i = M_IDX[r.sp[0]];
        const j = M_IDX[r.sp[1]];
        const w = wTier[r.t];
        const wij = w * r.cy;
        const wji = w * (1 - r.cy);
        W[i][j] += wij; W[j][i] += wji;
        addClusterW(r.cid, i, j, wij, wji);
        grpCounts[i][j] += 1; grpCounts[j][i] += 1;
        modelRawN[i] += 1; modelRawN[j] += 1;
        modelAuthors[i].add(r.cid); modelAuthors[j].add(r.cid);
        if (r.cy > 0.75) {{ rawCounts[i][j][0]++; rawCounts[j][i][2]++; }}
        else if (r.cy < 0.25) {{ rawCounts[i][j][2]++; rawCounts[j][i][0]++; }}
        else {{ rawCounts[i][j][1]++; rawCounts[j][i][1]++; }}
      }}
    }}

    const netVotes = grpCounts.reduce((s, r) => s + r.reduce((a, b) => a + b, 0), 0) / 2;
    return {{
      active,
      W,
      rawCounts,
      grpCounts,
      modelRawN,
      modelUniqueAuthors: modelAuthors.map(s => s.size),
      clusterList: Array.from(clusterMap.values()),
      nAuthors: clusterMap.size,
      netVotes
    }};
  }}

  // -------------------- Rendering --------------------
  function renderForestSVG(rows, ciLabel) {{
    const obsRows = rows.filter(r => r.rawN > 0);
    const unobsRows = rows.filter(r => r.rawN === 0);
    const container = document.getElementById("forest-container");
    if (obsRows.length === 0) {{
      container.innerHTML = `<div style="padding:20px;text-align:center;color:var(--text-subtle);background:var(--surface-2);border-radius:8px;border:1px solid var(--border);">No active comparisons match the current platform/domain/weight filters.</div>`;
      return;
    }}

    const width = 1000;
    const rowH = 38;
    const padL = 225, padR = 140, padT = 34, padB = 38;
    const height = padT + obsRows.length * rowH + padB;
    const plotW = width - padL - padR;

    const allElos = [];
    obsRows.forEach(r => {{
      allElos.push(r.elo);
      if (Number.isFinite(r.eloLo)) allElos.push(r.eloLo);
      if (Number.isFinite(r.eloHi)) allElos.push(r.eloHi);
    }});
    let minE = Math.min(1380, ...allElos);
    let maxE = Math.max(1620, ...allElos);
    const span = Math.max(120, maxE - minE);
    minE = Math.floor((minE - span * 0.08) / 50) * 50;
    maxE = Math.ceil((maxE + span * 0.08) / 50) * 50;

    function xOf(elo) {{
      return padL + ((elo - minE) / (maxE - minE)) * plotW;
    }}

    const step = (maxE - minE) > 550 ? 100 : 50;
    let ticks = [];
    for (let t = minE; t <= maxE; t += step) ticks.push(t);

    let svg = `<svg viewBox="0 0 ${{width}} ${{height}}" width="100%" style="max-width:100%;height:auto;display:block;" role="img" aria-label="1D Linear Bradley-Terry Forest Plot">`;
    // Background band
    svg += `<rect x="${{padL}}" y="${{padT - 8}}" width="${{plotW}}" height="${{obsRows.length * rowH + 10}}" rx="8" fill="#f8fafc" stroke="#e2e8f0" />`;

    // Vertical grid lines & top/bottom axes
    ticks.forEach(t => {{
      const x = xOf(t);
      const isCenter = (t === 1500);
      const betaVal = (t - ELO_BASE) / ELO_SCALE;
      const betaTick = betaVal.toFixed(2);
      svg += `<line x1="${{x}}" y1="${{padT - 8}}" x2="${{x}}" y2="${{padT + obsRows.length * rowH + 2}}" stroke="${{isCenter ? '#64748b' : '#e2e8f0'}}" stroke-width="${{isCenter ? 1.5 : 1}}" ${{isCenter ? 'stroke-dasharray="4 3"' : ''}} />`;
      svg += `<text x="${{x}}" y="${{padT - 14}}" text-anchor="middle" font-size="11" font-family="ui-monospace,monospace" font-weight="${{isCenter ? '700' : '500'}}" fill="${{isCenter ? '#0f172a' : '#64748b'}}">${{t}}</text>`;
      svg += `<text x="${{x}}" y="${{height - 10}}" text-anchor="middle" font-size="10.5" font-family="ui-monospace,monospace" fill="#64748b">${{betaVal > 0.004 ? '+' + betaTick : betaTick}}</text>`;
    }});

    svg += `<text x="${{padL - 10}}" y="${{padT - 14}}" text-anchor="end" font-size="11" font-weight="700" fill="#475569">Arena Elo →</text>`;
    svg += `<text x="${{padL - 10}}" y="${{height - 10}}" text-anchor="end" font-size="10.5" font-weight="600" fill="#64748b">Log-Odds β (nats) →</text>`;
    svg += `<text x="${{width - 8}}" y="${{padT - 14}}" text-anchor="end" font-size="10.5" fill="#64748b">${{escapeHtml(ciLabel)}}</text>`;

    obsRows.forEach((r, idx) => {{
      const cy = padT + idx * rowH + rowH / 2;
      const cx = xOf(r.elo);
      const meta = META[r.modelId];

      // Subtle alternating row tint
      if (idx % 2 === 1) {{
        svg += `<rect x="${{padL + 1}}" y="${{cy - rowH / 2 + 2}}" width="${{plotW - 2}}" height="${{rowH - 4}}" fill="rgba(226,232,240,0.28)" />`;
      }}

      // Model name on left
      svg += `<text x="${{padL - 12}}" y="${{cy - 2}}" text-anchor="end" font-size="12.5" font-weight="700" fill="#0f172a">#${{idx + 1}} ${{escapeHtml(meta.label)}}</text>`;
      svg += `<text x="${{padL - 12}}" y="${{cy + 11}}" text-anchor="end" font-size="10" fill="#64748b">${{escapeHtml(meta.vendor)}} · n=${{r.rawN}}</text>`;

      // CI whisker
      if (Number.isFinite(r.eloLo) && Number.isFinite(r.eloHi)) {{
        const x1 = xOf(r.eloLo);
        const x2 = xOf(r.eloHi);
        svg += `<line x1="${{x1}}" y1="${{cy}}" x2="${{x2}}" y2="${{cy}}" stroke="${{meta.color}}" stroke-width="3" stroke-opacity="0.45" stroke-linecap="round" />`;
        svg += `<line x1="${{x1}}" y1="${{cy - 5.5}}" x2="${{x1}}" y2="${{cy + 5.5}}" stroke="${{meta.color}}" stroke-width="2" stroke-opacity="0.7" />`;
        svg += `<line x1="${{x2}}" y1="${{cy - 5.5}}" x2="${{x2}}" y2="${{cy + 5.5}}" stroke="${{meta.color}}" stroke-width="2" stroke-opacity="0.7" />`;
      }}

      // Point estimate dot
      svg += `<circle cx="${{cx}}" cy="${{cy}}" r="6.5" fill="${{meta.color}}" stroke="#ffffff" stroke-width="2" />`;

      // Right-hand exact readout
      const betaStr = (r.beta >= 0 ? "+" : "") + r.beta.toFixed(2);
      svg += `<text x="${{padL + plotW + 10}}" y="${{cy - 1}}" text-anchor="start" font-size="12" font-family="ui-monospace,monospace" font-weight="700" fill="#0f172a">${{r.elo.toFixed(1)}} Elo</text>`;
      svg += `<text x="${{padL + plotW + 10}}" y="${{cy + 12}}" text-anchor="start" font-size="10" font-family="ui-monospace,monospace" fill="#64748b">β=${{betaStr}} (${{r.expBeta.toFixed(2)}}×)</text>`;
    }});

    svg += `</svg>`;
    const unobsHtml = unobsRows.length > 0
      ? `<div class="card-sub" style="margin-top:6px;">Unobserved in current filter (n=0, omitted from scale): ${{unobsRows.map(r => escapeHtml(META[r.modelId].label)).join(", ")}}</div>`
      : "";
    container.innerHTML = svg + unobsHtml;
  }}

  function renderMainFit() {{
    const agg = getFilteredAndAggregated();
    const fit = fitBT(agg.W, state.lam);
    const presetKey = matchingPrecomputedRegime();
    const pre = presetKey ? DATA.regimes[presetKey] : null;
    const preMap = pre ? Object.fromEntries(pre.leaderboard.map(r => [r.model_id, r])) : null;

    let ciMode = "Analytic Fisher 95% CI (live)";
    if (pre && !state.liveBoot) {{
      ciMode = `Bootstrap 95% CI (B=${{pre.bootstrap.B.toLocaleString()}}, author-clustered)`;
    }} else if (state.liveBoot) {{
      ciMode = `Live JS Bootstrap 95% CI (B=${{state.liveBoot.B}}, author-clustered)`;
    }}

    // Status bar
    const statusEl = document.getElementById("live-status");
    const isCanon = Boolean(pre && !state.liveBoot);
    statusEl.className = "live-status" + (isCanon ? "" : " custom");
    const labelStr = isCanon
      ? `Canonical Preset: <strong>${{escapeHtml(pre.label)}}</strong>`
      : `Custom Interactive Refit (Inf=${{state.wInf.toFixed(2)}}×, Indie=${{state.wIndie.toFixed(2)}}×, Domain=${{escapeHtml(state.domain)}}, Dedup=${{state.dedup ? "ON" : "OFF"}})`;
    const fbHtml = fit.fallbackReason ? ` · <strong style="color:#b91c1c;">${{escapeHtml(fit.fallbackReason)}}</strong>` : "";
    statusEl.innerHTML = `
      <div>${{labelStr}}${{fbHtml}}</div>
      <div><code>active=${{agg.active.length}} quotes · ${{agg.netVotes}} net votes · ${{agg.nAuthors}} authors · W=${{fit.totalW.toFixed(1)}} · λ=${{fit.effLam.toFixed(2)}} · ‖∇L‖∞=${{fit.gradInf.toExponential(1)}} · R²=${{fit.r2.toFixed(3)}}</code></div>
    `;

    // Build sorted leaderboard rows
    const rows = MODELS.map((mId, i) => {{
      const wWins = agg.W[i].reduce((a, b) => a + b, 0);
      let wLosses = 0;
      for (let k = 0; k < M; k++) wLosses += agg.W[k][i];
      const wTot = wWins + wLosses;

      let betaLo, betaHi, eloLo, eloHi, prob1 = null;
      if (preMap && !state.liveBoot) {{
        const pRow = preMap[mId];
        betaLo = pRow.beta_ci_low; betaHi = pRow.beta_ci_high;
        eloLo = pRow.elo_ci_low; eloHi = pRow.elo_ci_high;
        prob1 = pRow.prob_rank_1;
      }} else if (state.liveBoot) {{
        betaLo = state.liveBoot.betaLo[i]; betaHi = state.liveBoot.betaHi[i];
        eloLo = state.liveBoot.eloLo[i]; eloHi = state.liveBoot.eloHi[i];
        prob1 = state.liveBoot.prob1[i];
      }} else {{
        const z = 1.959964;
        betaLo = fit.beta[i] - z * fit.seBeta[i];
        betaHi = fit.beta[i] + z * fit.seBeta[i];
        eloLo = fit.elo[i] - z * fit.seElo[i];
        eloHi = fit.elo[i] + z * fit.seElo[i];
      }}

      return {{
        idx: i,
        modelId: mId,
        beta: fit.beta[i],
        elo: fit.elo[i],
        expBeta: fit.expBeta[i],
        betaLo, betaHi, eloLo, eloHi,
        prob1,
        wWins, wLosses, wTot,
        winRate: wTot > 1e-12 ? (wWins / wTot) : null,
        rawN: agg.modelRawN[i],
        authorsN: agg.modelUniqueAuthors[i]
      }};
    }}).sort((a, b) => ((b.rawN > 0 ? 1 : 0) - (a.rawN > 0 ? 1 : 0)) || (b.beta - a.beta) || (a.idx - b.idx));

    renderForestSVG(rows, ciMode);

    const tbody = document.getElementById("leaderboard-tbody");
    let obsRank = 0;
    tbody.innerHTML = rows.map(r => {{
      const meta = META[r.modelId];
      if (r.rawN === 0) {{
        return `<tr class="row-unobs">
          <td class="num"><span class="vendor-sub">—</span></td>
          <td>
            <div class="model-cell">
              <span class="dot" style="background:${{meta.color}}"></span>
              <div>
                <div>${{escapeHtml(meta.label)}}</div>
                <div class="vendor-sub">${{escapeHtml(meta.vendor)}} · ${{escapeHtml(meta.released)}}</div>
              </div>
            </div>
          </td>
          <td class="num"><span class="vendor-sub">N/A (n=0)</span></td>
          <td class="num"><span class="vendor-sub">—</span></td>
          <td class="num"><span class="vendor-sub">—</span></td>
          <td class="num"><span class="vendor-sub">0.0–0.0 (0.0)</span></td>
          <td class="num"><span class="vendor-sub">—</span></td>
          <td class="num"><span class="vendor-sub">0 / 0</span></td>
          <td class="num"><span class="vendor-sub">—</span></td>
        </tr>`;
      }}
      obsRank += 1;
      const eloCI = (Number.isFinite(r.eloLo) && Number.isFinite(r.eloHi))
        ? `<span class="vendor-sub">[${{r.eloLo.toFixed(0)}}, ${{r.eloHi.toFixed(0)}}]</span>` : "";
      const bStr = (r.beta >= 0 ? "+" : "") + r.beta.toFixed(3);
      const bCI = (Number.isFinite(r.betaLo) && Number.isFinite(r.betaHi))
        ? `<span class="vendor-sub">[${{r.betaLo.toFixed(2)}}, ${{r.betaHi.toFixed(2)}}]</span>` : "";
      const wr = r.winRate !== null ? `${{(100 * r.winRate).toFixed(1)}}%` : "—";
      const p1 = r.prob1 !== null ? `${{(100 * r.prob1).toFixed(1)}}%` : `<span class="vendor-sub">click boot</span>`;
      return `<tr>
        <td class="num"><strong>#${{obsRank}}</strong></td>
        <td>
          <div class="model-cell">
            <span class="dot" style="background:${{meta.color}}"></span>
            <div>
              <div>${{escapeHtml(meta.label)}}</div>
              <div class="vendor-sub">${{escapeHtml(meta.vendor)}} · ${{escapeHtml(meta.released)}}</div>
            </div>
          </div>
        </td>
        <td class="num"><strong>${{r.elo.toFixed(1)}}</strong> ${{eloCI}}</td>
        <td class="num">${{bStr}} ${{bCI}}</td>
        <td class="num">${{r.expBeta.toFixed(2)}}×</td>
        <td class="num">${{r.wWins.toFixed(1)}}–${{r.wLosses.toFixed(1)}} <span class="vendor-sub">(${{r.wTot.toFixed(1)}})</span></td>
        <td class="num">${{wr}}</td>
        <td class="num">${{r.authorsN}} <span class="vendor-sub">/ ${{r.rawN}}</span></td>
        <td class="num">${{p1}}</td>
      </tr>`;
    }}).join("");

    // Render MxM (10x10) H2H matrix in current leaderboard rank order
    renderH2H(rows, agg, fit);
  }}

  function renderH2H(sortedRows, agg, fit) {{
    const ord = sortedRows.map(r => r.idx);
    let html = `<table class="h2h-table"><thead><tr><th class="row-head">Row ≻ Column</th>`;
    ord.forEach(idx => {{
      const m = META[MODELS[idx]];
      html += `<th><span class="dot" style="background:${{m.color}};display:inline-block;margin-right:4px;"></span>${{escapeHtml(m.short)}}</th>`;
    }});
    html += `</tr></thead><tbody>`;

    ord.forEach(i => {{
      const mi = MODELS[i];
      const metaI = META[mi];
      html += `<tr><th class="row-head"><div class="model-cell"><span class="dot" style="background:${{metaI.color}}"></span>${{escapeHtml(metaI.short)}}</div></th>`;
      ord.forEach(j => {{
        const mj = MODELS[j];
        if (i === j) {{
          html += `<td class="h2h-diag">—</td>`;
          return;
        }}
        const bothObs = agg.modelRawN[i] > 0 && agg.modelRawN[j] > 0;
        const wij = agg.W[i][j];
        const wji = agg.W[j][i];
        const wTot = wij + wji;
        const rc = agg.rawCounts[i][j];
        const rawN = rc[0] + rc[1] + rc[2];
        const btP = sigmoid(fit.beta[i] - fit.beta[j]);
        const emp = wTot > 1e-12 ? (wij / wTot) : null;
        const res = emp !== null ? (emp - btP) : null;

        let bg = bothObs ? "#ffffff" : "#f8fafc";
        if (emp !== null) {{
          if (emp >= 0.5) {{
            const a = Math.min(0.32, (emp - 0.5) * 0.65);
            bg = `rgba(5, 150, 105, ${{a.toFixed(3)}})`;
          }} else {{
            const a = Math.min(0.32, (0.5 - emp) * 0.65);
            bg = `rgba(225, 29, 72, ${{a.toFixed(3)}})`;
          }}
        }}
        const isSel = state.selectedPair &&
          ((state.selectedPair[0] === mi && state.selectedPair[1] === mj) ||
           (state.selectedPair[0] === mj && state.selectedPair[1] === mi));
        const resStr = res !== null ? `${{res >= 0 ? "+" : ""}}${{(100 * res).toFixed(1)}}pp` : "—";
        const resColor = res === null ? "#94a3b8" : (Math.abs(res) > 0.15 ? "#b45309" : "#64748b");
        const btLabel = bothObs ? `BT ${{(100 * btP).toFixed(0)}}% · Δ ${{resStr}}` : "N/A (n=0)";

        html += `<td class="h2h-cell${{isSel ? " selected" : ""}}" style="background:${{bg}};" data-pair-a="${{mi}}" data-pair-b="${{mj}}">
          <div class="h2h-emp">${{emp !== null ? (100 * emp).toFixed(1) + "%" : "No direct"}}</div>
          <div class="h2h-sub">(${{rc[0]}}-${{rc[1]}}-${{rc[2]}}, n=${{rawN}})</div>
          <div class="h2h-res" style="color:${{resColor}};">${{btLabel}}</div>
        </td>`;
      }});
      html += `</tr>`;
    }});
    html += `</tbody></table>`;
    const container = document.getElementById("h2h-container");
    container.innerHTML = html;

    container.querySelectorAll(".h2h-cell").forEach(cell => {{
      cell.addEventListener("click", () => {{
        const a = cell.dataset.pairA, b = cell.dataset.pairB;
        if (state.selectedPair &&
            ((state.selectedPair[0] === a && state.selectedPair[1] === b) ||
             (state.selectedPair[0] === b && state.selectedPair[1] === a))) {{
          state.selectedPair = null;
        }} else {{
          state.selectedPair = [a, b];
        }}
        state.evPage = 1;
        renderMainFit();
        renderEvidenceTable();
      }});
    }});
  }}

  function fmtDelta(d) {{
    const s = (d >= 0 ? "+" : "") + d.toFixed(1);
    if (d >= 5.0) return `<span class="delta-pos">${{s}}</span>`;
    if (d <= -5.0) return `<span class="delta-neg">${{s}}</span>`;
    return `<span class="delta-flat">${{s}}</span>`;
  }}

  function renderStaticComparisonTables() {{
    const prim = DATA.regimes.primary_downweighted;
    const org = DATA.regimes.organic_only;
    const orgInd = DATA.regimes.organic_plus_indie;
    const unw = DATA.regimes.unweighted_all;
    const hnReg = DATA.regimes.hn_only;
    const redReg = DATA.regimes.reddit_only;
    const noDedup = DATA.sensitivity.primary_no_author_dedup;
    const deltas = DATA.sensitivity.regime_deltas;

    const hnHead = document.getElementById("reg-head-hn");
    if (hnHead && hnReg) hnHead.textContent = `HN-Only (n=${{hnReg.sample_counts.active_raw_rows}})`;
    const redHead = document.getElementById("reg-head-reddit");
    if (redHead && redReg) redHead.textContent = `Reddit-Only (n=${{redReg.sample_counts.active_raw_rows}})`;

    const rBody = document.getElementById("regime-tbody");
    rBody.innerHTML = prim.leaderboard.map(row => {{
      const m = row.model_id;
      const meta = META[m];
      const eP = prim.ridge_fit.elo_by_model[m];
      const eO = org.ridge_fit.elo_by_model[m];
      const eOI = orgInd.ridge_fit.elo_by_model[m];
      const eU = unw.ridge_fit.elo_by_model[m];
      const eHN = hnReg.ridge_fit.elo_by_model[m];
      const eRed = redReg.ridge_fit.elo_by_model[m];
      const eND = noDedup.ridge_fit.elo_by_model[m];
      const eMLE = row.elo_unpenalized;
      return `<tr>
        <td><div class="model-cell"><span class="dot" style="background:${{meta.color}}"></span>${{escapeHtml(meta.label)}}</div></td>
        <td class="num"><strong>${{eP.toFixed(1)}}</strong></td>
        <td class="num">${{eO.toFixed(1)}}</td>
        <td class="num">${{eOI.toFixed(1)}}</td>
        <td class="num">${{eU.toFixed(1)}}</td>
        <td class="num">${{eHN.toFixed(1)}}</td>
        <td class="num">${{eRed.toFixed(1)}}</td>
        <td class="num">${{fmtDelta(deltas[m].delta_hn_vs_primary)}}</td>
        <td class="num">${{fmtDelta(deltas[m].delta_unweighted_vs_organic)}}</td>
        <td class="num">${{fmtDelta(deltas[m].delta_primary_vs_organic)}}</td>
        <td class="num">${{eMLE !== null ? eMLE.toFixed(1) : '<span class="vendor-sub">separated</span>'}}</td>
        <td class="num">${{eND.toFixed(1)}}</td>
      </tr>`;
    }}).join("");

    const unp = prim.unpenalized_fit;
    const mleNote = unp && unp.mle_finite
      ? `Exact unpenalized MLE (λ=0) converged cleanly on the strongly connected directed win graph (‖∇L₀‖∞ = ${{unp.grad_inf_norm.toExponential(1)}}).`
      : `Exact unpenalized MLE (λ=0) is non-finite due to win-graph separation: ${{(unp && unp.connectivity.separation_notes || []).join("; ")}}.`;
    document.getElementById("regime-footnote").textContent =
      `Sample sizes (net author-pair votes): Primary=${{prim.sample_counts.active_author_pair_votes}}, Strict Organic=${{org.sample_counts.active_author_pair_votes}}, Organic+Indie=${{orgInd.sample_counts.active_author_pair_votes}}, Unweighted=${{unw.sample_counts.active_author_pair_votes}}, HN-Only=${{hnReg.sample_counts.active_author_pair_votes}} (${{hnReg.sample_counts.active_unique_authors}} authors), Reddit-Only=${{redReg.sample_counts.active_author_pair_votes}} (${{redReg.sample_counts.active_unique_authors}} authors). ${{mleNote}}`;

    // HN-Only Signal Retention & Cross-Platform Generalization card
    const ret = DATA.hn_signal_retention;
    const retEl = document.getElementById("hn-retention-card");
    if (ret && retEl) {{
      const oosHR = ret.out_of_sample.hn_predicting_reddit;
      const oosRH = ret.out_of_sample.reddit_predicting_hn;
      const fmtNum = (v, d) => (v !== null && Number.isFinite(v)) ? v.toFixed(d) : "—";
      const fmtPct = (v) => (v !== null && Number.isFinite(v)) ? `${{(100 * v).toFixed(1)}}%` : "—";
      const sortedTilts = MODELS.map(m => [m, ret.delta_elo_hn_vs_primary[m]]).sort((a, b) => b[1] - a[1]);
      const topPos = sortedTilts[0];
      const topNeg = sortedTilts[sortedTilts.length - 1];
      retEl.innerHTML = `
        <div class="retention-head">
          <h3>HN-Only Signal Retention &amp; Cross-Platform Generalization</h3>
          <span class="card-sub">How much of the 10-model Arena signal survives using Hacker News alone (n=${{hnReg.sample_counts.active_raw_rows}}, ${{hnReg.sample_counts.active_unique_authors}} authors)?</span>
        </div>
        <div class="retention-grid">
          <div class="retention-kpi">
            <div class="retention-kpi-label">HN-Only vs Full Primary</div>
            <div class="retention-kpi-val">r = ${{fmtNum(ret.pearson_r_vs_primary, 3)}} · ρ = ${{fmtNum(ret.spearman_rho_vs_primary, 3)}}</div>
            <div class="retention-kpi-sub">vs Strict Organic: r = ${{fmtNum(ret.pearson_r_vs_organic, 3)}} · vs Reddit: r = ${{fmtNum(ret.pearson_r_hn_vs_reddit, 3)}}</div>
          </div>
          <div class="retention-kpi">
            <div class="retention-kpi-label">95% CI Precision Tradeoff</div>
            <div class="retention-kpi-val">${{fmtNum(ret.median_ci_width_ratio_hn_over_primary, 2)}}× wider CIs</div>
            <div class="retention-kpi-sub">Median 95% CI width: ${{fmtNum(ret.median_ci_width_hn_only, 1)}} Elo (HN) vs ${{fmtNum(ret.median_ci_width_primary, 1)}} Elo (Primary)</div>
          </div>
          <div class="retention-kpi">
            <div class="retention-kpi-label">OOS: HN → Reddit Pairs</div>
            <div class="retention-kpi-val">${{fmtPct(oosHR.oos_accuracy)}} acc · Brier ${{fmtNum(oosHR.oos_brier, 3)}}</div>
            <div class="retention-kpi-sub">Reddit in-sample: ${{fmtPct(oosHR.reddit_in_sample_accuracy)}} acc · Brier ${{fmtNum(oosHR.reddit_in_sample_brier, 3)}}</div>
          </div>
          <div class="retention-kpi">
            <div class="retention-kpi-label">OOS: Reddit → HN Pairs</div>
            <div class="retention-kpi-val">${{fmtPct(oosRH.oos_accuracy)}} acc · Brier ${{fmtNum(oosRH.oos_brier, 3)}}</div>
            <div class="retention-kpi-sub">HN in-sample: ${{fmtPct(oosRH.hn_in_sample_accuracy)}} acc · Brier ${{fmtNum(oosRH.hn_in_sample_brier, 3)}} · Max tilt: ${{escapeHtml(META[topPos[0]].short)}} (${{topPos[1] >= 0 ? "+" : ""}}${{topPos[1].toFixed(1)}}), ${{escapeHtml(META[topNeg[0]].short)}} (${{topNeg[1].toFixed(1)}})</div>
          </div>
        </div>
      `;
    }}

    // Domain table
    const domKeys = ["coding", "reasoning_architecture", "speed_value", "overall", "writing_general"];
    domKeys.forEach(dk => {{
      const el = document.getElementById("dom-head-" + dk);
      const df = DATA.domains[dk];
      const n = df ? df.sample_counts.active_raw_rows : 0;
      if (el) el.textContent = `${{DOM_LABELS[dk] || dk}} (n=${{n}})`;
    }});
    document.getElementById("domain-tbody").innerHTML = prim.leaderboard.map(row => {{
      const m = row.model_id;
      const meta = META[m];
      const cells = domKeys.map(dk => {{
        const df = DATA.domains[dk];
        if (!df || df.sample_counts.active_raw_rows === 0) return `<td class="num"><span class="vendor-sub">—</span></td>`;
        const lbRow = df.leaderboard.find(x => x.model_id === m);
        if (!lbRow || lbRow.raw_quotes_n === 0) return `<td class="num"><span class="vendor-sub">n=0</span></td>`;
        return `<td class="num"><strong>${{lbRow.elo.toFixed(0)}}</strong> <span class="vendor-sub">(n=${{lbRow.raw_quotes_n}})</span></td>`;
      }}).join("");
      return `<tr><td><div class="model-cell"><span class="dot" style="background:${{meta.color}}"></span>${{escapeHtml(meta.label)}}</div></td>${{cells}}</tr>`;
    }}).join("");

    // Rank probabilities table
    document.getElementById("rank-tbody").innerHTML = prim.leaderboard.map(row => {{
      const meta = META[row.model_id];
      const probs = row.rank_probs || new Array(M).fill(0);
      const cells = probs.map(p => {{
        const bg = p > 0.01 ? `rgba(37, 99, 235, ${{(0.06 + 0.45 * p).toFixed(3)}})` : "transparent";
        return `<td class="num" style="background:${{bg}};font-weight:${{p >= 0.3 ? '700' : '400'}};">${{(100 * p).toFixed(1)}}%</td>`;
      }}).join("");
      return `<tr>
        <td><div class="model-cell"><span class="dot" style="background:${{meta.color}}"></span>${{escapeHtml(meta.label)}}</div></td>
        ${{cells}}
        <td class="num"><strong>${{row.expected_rank.toFixed(2)}}</strong></td>
      </tr>`;
    }}).join("");
  }}

  function populateEvidenceDropdowns() {{
    const mSel = document.getElementById("ev-model");
    MODELS.forEach(m => {{
      const opt = document.createElement("option");
      opt.value = m;
      opt.textContent = META[m].label;
      mSel.appendChild(opt);
    }});
    const pSel = document.getElementById("ev-platform");
    const plats = Array.from(new Set(DATA.pairs.map(r => r.p))).sort();
    plats.forEach(p => {{
      const opt = document.createElement("option");
      opt.value = p;
      opt.textContent = PLAT_LABELS[p] || p;
      pSel.appendChild(opt);
    }});
  }}

  const DRIVER_LABELS = {{
    pure_untimed_quality: "Pure Quality",
    cost_quota: "Cost / Quota",
    speed_latency: "Speed / Latency",
    cost_and_latency: "Cost + Latency",
    implicit_daily_workflow: "Daily Workflow"
  }};

  function renderEvidenceTable() {{
    const qText = document.getElementById("ev-search").value.trim().toLowerCase();
    const fModel = document.getElementById("ev-model").value;
    const fTier = document.getElementById("ev-tier").value;
    const fPlat = document.getElementById("ev-platform").value;
    const fDom = document.getElementById("ev-domain").value;
    const fDriver = document.getElementById("ev-driver").value;
    const fVerd = document.getElementById("ev-verdict").value;

    const chipEl = document.getElementById("ev-pair-chip");
    if (state.selectedPair) {{
      chipEl.style.display = "block";
      chipEl.innerHTML = `<span class="pill pill-indie">Matrix Filter: ${{escapeHtml(META[state.selectedPair[0]].short)}} vs ${{escapeHtml(META[state.selectedPair[1]].short)}}</span> <button class="btn btn-sm" id="clear-pair-chip" style="margin-left:6px;">✕ Clear pair</button>`;
      document.getElementById("clear-pair-chip").addEventListener("click", () => {{
        state.selectedPair = null;
        renderMainFit();
        renderEvidenceTable();
      }});
    }} else {{
      chipEl.style.display = "none";
      chipEl.innerHTML = "";
    }}

    const filtered = DATA.pairs.filter(r => {{
      if (state.selectedPair) {{
        const [a, b] = state.selectedPair;
        const match = (r.ma === a && r.mb === b) || (r.ma === b && r.mb === a);
        if (!match) return false;
      }}
      if (fModel !== "all" && r.ma !== fModel && r.mb !== fModel) return false;
      if (fTier !== "all" && r.t !== fTier) return false;
      if (fPlat !== "all" && r.p !== fPlat) return false;
      if (fDom !== "all" && r.dom !== fDom) return false;
      if (fDriver !== "all" && r.dc !== fDriver) return false;
      if (fVerd === "win" && Math.abs(r.y - 0.5) < 1e-6) return false;
      if (fVerd === "tie" && Math.abs(r.y - 0.5) >= 1e-6) return false;
      if (qText) {{
        const hay = `${{r.q}} ${{r.n}} ${{r.a}} ${{r.am}} ${{r.p}} ${{r.dc}} ${{META[r.ma].label}} ${{META[r.mb].label}}`.toLowerCase();
        if (!hay.includes(qText)) return false;
      }}
      return true;
    }});

    const total = filtered.length;
    const totalPages = Math.max(1, Math.ceil(total / state.evPageSize));
    if (state.evPage > totalPages) state.evPage = totalPages;
    const start = (state.evPage - 1) * state.evPageSize;
    const pageRows = filtered.slice(start, start + state.evPageSize);

    document.getElementById("ev-count-label").textContent =
      `Showing ${{total}} of ${{DATA.pairs.length}} verified comparisons`;
    document.getElementById("ev-page-info").textContent =
      total > 0 ? `Rows ${{start + 1}}–${{Math.min(start + state.evPageSize, total)}} of ${{total}} (Page ${{state.evPage}}/${{totalPages}})` : "No matching comparisons";
    document.getElementById("ev-prev").disabled = state.evPage <= 1;
    document.getElementById("ev-next").disabled = state.evPage >= totalPages;

    const tbody = document.getElementById("ev-tbody");
    tbody.innerHTML = pageRows.map(r => {{
      const tierPill = r.t === "organic_forum"
        ? `<span class="pill pill-organic">ORGANIC</span>`
        : r.t === "indie_low_follow"
        ? `<span class="pill pill-indie">INDIE 0.85×</span>`
        : `<span class="pill pill-influencer" title="${{escapeHtml(r.ir || 'Influencer / commercial media')}}">INFLUENCER 0.2×</span>`;
      const platPill = `<span class="pill pill-plat">${{escapeHtml(PLAT_LABELS[r.p] || r.p)}}</span>`;

      let verdictHtml;
      if (Math.abs(r.y - 0.5) < 1e-6) {{
        verdictHtml = `<div class="verdict-chip" style="color:var(--text-muted);">Tie: ${{escapeHtml(META[r.ma].short)}} = ${{escapeHtml(META[r.mb].short)}}</div>`;
      }} else {{
        const winner = r.y > 0.5 ? r.ma : r.mb;
        const loser = r.y > 0.5 ? r.mb : r.ma;
        verdictHtml = `<div class="verdict-chip"><span style="color:${{META[winner].color}};">${{escapeHtml(META[winner].short)}}</span> ▸ <span style="color:var(--text-subtle);">${{escapeHtml(META[loser].short)}}</span></div>`;
      }}
      const weightNote = r.gc > 1
        ? `<div class="vendor-sub">${{escapeHtml(r.st)}} · eff wt ${{r.ew.toFixed(2)}} (1/${{r.gc}} of author-pair)</div>`
        : `<div class="vendor-sub">${{escapeHtml(r.st)}} · wt ${{r.ew.toFixed(2)}}</div>`;
      const infNote = r.ir ? `<div class="vendor-sub">Tag: ${{escapeHtml(r.ir)}}</div>` : "";

      const drvCls = r.dc === "pure_untimed_quality" ? "pill-driver-pure"
        : r.dc === "cost_quota" ? "pill-driver-cost"
        : r.dc === "speed_latency" ? "pill-driver-lat" : "pill-driver";
      const drvPill = `<span class="pill ${{drvCls}}" style="margin-top:4px;">${{escapeHtml(DRIVER_LABELS[r.dc] || r.dc)}}</span>`;

      return `<tr>
        <td><div style="display:flex;flex-direction:column;gap:4px;align-items:flex-start;">${{platPill}}${{tierPill}}</div></td>
        <td style="white-space:nowrap;">
          <div style="font-weight:600;">${{escapeHtml(r.a)}}</div>
          <div class="vendor-sub">${{escapeHtml(r.d)}}</div>
          <div class="vendor-sub" style="max-width:160px;overflow:hidden;text-overflow:ellipsis;" title="${{escapeHtml(r.am)}}">${{escapeHtml(r.am)}}</div>
        </td>
        <td>${{verdictHtml}}${{weightNote}}</td>
        <td><div style="display:flex;flex-direction:column;align-items:flex-start;"><span class="pill pill-dom">${{escapeHtml(DOM_LABELS[r.dom] || r.dom)}}</span>${{drvPill}}</div></td>
        <td>
          <div class="quote-text">“${{escapeHtml(r.q)}}”</div>
          ${{r.n ? `<div class="notes-text">${{escapeHtml(r.n)}}</div>` : ""}}
          ${{infNote}}
        </td>
        <td style="white-space:nowrap;"><a class="source-link" href="${{escapeHtml(safeUrl(r.u))}}" target="_blank" rel="noopener noreferrer">Source ↗</a></td>
      </tr>`;
    }}).join("");
  }}

  // -------------------- Event Wiring --------------------
  function syncControlsFromState() {{
    document.getElementById("slider-inf").value = state.wInf.toFixed(2);
    document.getElementById("val-inf").textContent = state.wInf.toFixed(2) + "×";
    document.getElementById("slider-indie").value = state.wIndie.toFixed(2);
    document.getElementById("val-indie").textContent = state.wIndie.toFixed(2) + "×";
    document.getElementById("sel-domain").value = state.domain;
    document.getElementById("sel-lambda").value = state.lam.toFixed(2);
    document.getElementById("val-lambda-badge").textContent = "λ = " + state.lam.toFixed(2);
    document.getElementById("cb-dedup").checked = state.dedup;
    document.querySelectorAll(".plat-cb").forEach(cb => {{
      cb.checked = state.plats.has(cb.value);
    }});
    const match = matchingPrecomputedRegime();
    document.querySelectorAll("[data-preset]").forEach(btn => {{
      btn.classList.toggle("active", btn.dataset.preset === match);
    }});
  }}

  function onControlChange() {{
    state.liveBoot = null;
    syncControlsFromState();
    renderMainFit();
  }}

  document.getElementById("slider-inf").addEventListener("input", e => {{
    state.wInf = parseFloat(e.target.value);
    onControlChange();
  }});
  document.getElementById("slider-indie").addEventListener("input", e => {{
    state.wIndie = parseFloat(e.target.value);
    onControlChange();
  }});
  document.getElementById("sel-domain").addEventListener("change", e => {{
    state.domain = e.target.value;
    onControlChange();
  }});
  document.getElementById("sel-lambda").addEventListener("change", e => {{
    state.lam = parseFloat(e.target.value);
    onControlChange();
  }});
  document.getElementById("cb-dedup").addEventListener("change", e => {{
    state.dedup = e.target.checked;
    onControlChange();
  }});
  document.querySelectorAll(".plat-cb").forEach(cb => {{
    cb.addEventListener("change", () => {{
      if (cb.checked) state.plats.add(cb.value);
      else state.plats.delete(cb.value);
      onControlChange();
    }});
  }});

  document.querySelectorAll("[data-preset]").forEach(btn => {{
    btn.addEventListener("click", () => {{
      const p = btn.dataset.preset;
      state.domain = "all";
      state.lam = 0.02;
      state.dedup = true;
      if (p === "hn_only") {{
        state.plats = new Set(["hn"]);
        state.wInf = 0.00;
        state.wIndie = 0.00;
      }} else if (p === "reddit_only") {{
        state.plats = new Set(["reddit"]);
        state.wInf = 0.00;
        state.wIndie = 0.00;
      }} else if (p === "organic_only") {{
        state.plats = new Set(["hn", "reddit", "dev_forums"]);
        state.wInf = 0.00;
        state.wIndie = 0.00;
      }} else {{
        state.plats = new Set(["hn", "reddit", "dev_forums", "indie", "influencer"]);
        if (p === "primary_downweighted") {{ state.wInf = 0.20; state.wIndie = 0.85; }}
        else if (p === "organic_plus_indie") {{ state.wInf = 0.00; state.wIndie = 0.85; }}
        else if (p === "unweighted_all") {{ state.wInf = 1.00; state.wIndie = 1.00; }}
      }}
      onControlChange();
    }});
  }});

  document.getElementById("btn-live-boot").addEventListener("click", () => {{
    const agg = getFilteredAndAggregated();
    state.liveBoot = runFastBootstrapJS(agg.clusterList, state.lam, 500);
    renderMainFit();
  }});

  document.querySelectorAll("[data-tab]").forEach(btn => {{
    btn.addEventListener("click", () => {{
      document.querySelectorAll("[data-tab]").forEach(b => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach(p => p.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(btn.dataset.tab).classList.add("active");
    }});
  }});

  ["ev-search", "ev-model", "ev-tier", "ev-platform", "ev-domain", "ev-driver", "ev-verdict"].forEach(id => {{
    document.getElementById(id).addEventListener(id === "ev-search" ? "input" : "change", () => {{
      state.evPage = 1;
      renderEvidenceTable();
    }});
  }});
  document.getElementById("ev-clear").addEventListener("click", () => {{
    document.getElementById("ev-search").value = "";
    document.getElementById("ev-model").value = "all";
    document.getElementById("ev-tier").value = "all";
    document.getElementById("ev-platform").value = "all";
    document.getElementById("ev-domain").value = "all";
    document.getElementById("ev-driver").value = "all";
    document.getElementById("ev-verdict").value = "all";
    state.selectedPair = null;
    state.evPage = 1;
    renderMainFit();
    renderEvidenceTable();
  }});
  document.getElementById("ev-prev").addEventListener("click", () => {{
    if (state.evPage > 1) {{ state.evPage--; renderEvidenceTable(); }}
  }});
  document.getElementById("ev-next").addEventListener("click", () => {{
    state.evPage++; renderEvidenceTable();
  }});

  // -------------------- 3-Factor Counterfactual Pricing, Latency & Indifference Calculator --------------------
  const RUM = DATA.pricing_rum;
  const rumState = {{
    prices: Object.fromEntries(MODELS.map(m => [m, META[m].price_output])),
    speeds: Object.fromEntries(MODELS.map(m => [m, META[m].speed_tps])),
    sCost: RUM ? RUM.driver_stats.empirical_cost_weight_mean : 0.40,
    sLat: RUM ? RUM.driver_stats.empirical_latency_weight_mean : 0.25,
    view: "structural",
    anchor: RUM ? RUM.default_anchor_model : "claude-opus-5.5",
    preset: "market_mix"
  }};

  function formatPrice(val) {{
    if (!Number.isFinite(val)) return "—";
    if (val >= 100) return "$" + val.toFixed(0);
    if (val >= 10) return "$" + val.toFixed(2);
    if (val >= 1) return "$" + val.toFixed(2);
    return "$" + val.toFixed(3);
  }}

  function fmtPVal(p) {{
    if (!Number.isFinite(p)) return "—";
    if (p < 1e-4) return p.toExponential(1);
    return p.toFixed(4);
  }}

  function initPricingCalculator() {{
    if (!RUM) return;
    const s1 = RUM.step1_pure_quality;
    const s2 = RUM.step2_friction_elasticities;
    const ds = RUM.driver_stats;
    const mono = s1.within_lab_monotonicity;
    const monoCnt = (mono.google ? 1 : 0) + (mono.anthropic ? 1 : 0) + (mono.openai ? 1 : 0);

    document.getElementById("rum-banner").innerHTML = `
      <div class="rum-stat">
        <div class="rum-stat-lbl">Step-1 Pure Monotonicity</div>
        <div class="rum-stat-val">${{monoCnt}}/3 Labs <span style="font-size:11px;font-weight:400;">(${{s1.n_pure_rows}} pure)</span></div>
        <div class="rum-stat-sub">Google ${{mono.google ? "✓" : "✗"}} · Anthropic ${{mono.anthropic ? "✓" : "✗"}} · OpenAI ${{mono.openai ? "✓" : "✗"}} (λ=${{s1.lambda}})</div>
      </div>
      <div class="rum-stat">
        <div class="rum-stat-lbl">Task Cost Elasticity γ_cost</div>
        <div class="rum-stat-val">+${{s2.gamma_cost.toFixed(3)}} <span style="font-size:11px;font-weight:400;">(−${{Math.abs(s2.elo_per_2x_cost).toFixed(1)}} Elo/2×)</span></div>
        <div class="rum-stat-sub">2-Step Boot 95% CI [${{s2.gamma_cost_ci_low.toFixed(3)}}, ${{s2.gamma_cost_ci_high.toFixed(3)}}] · LR p=${{fmtPVal(s2.lr_p_value_cost_1df)}}</div>
      </div>
      <div class="rum-stat">
        <div class="rum-stat-lbl">Latency Elasticity γ_lat</div>
        <div class="rum-stat-val">+${{s2.gamma_lat.toFixed(3)}} <span style="font-size:11px;font-weight:400;">(−${{Math.abs(s2.elo_per_2x_latency).toFixed(1)}} Elo/2×)</span></div>
        <div class="rum-stat-sub">2-Step Boot 95% CI [${{s2.gamma_lat_ci_low.toFixed(3)}}, ${{s2.gamma_lat_ci_high.toFixed(3)}}] · LR p=${{fmtPVal(s2.lr_p_value_lat_1df)}}</div>
      </div>
      <div class="rum-stat">
        <div class="rum-stat-lbl">Joint Step-2 LR χ²(2)</div>
        <div class="rum-stat-val">χ² = ${{s2.lr_chi2_2df.toFixed(2)}}</div>
        <div class="rum-stat-sub">p = ${{fmtPVal(s2.lr_p_value_2df)}} on ${{s2.n_friction_rows}} friction quotes (Carbon promo matched)</div>
      </div>
      <div class="rum-stat">
        <div class="rum-stat-lbl">Empirical Friction Mix</div>
        <div class="rum-stat-val">C̄=${{(100*ds.empirical_cost_weight_mean).toFixed(0)}}% · L̄=${{(100*ds.empirical_latency_weight_mean).toFixed(0)}}%</div>
        <div class="rum-stat-sub">Pure ${{ds.pure_untimed_count}} · Friction ${{ds.friction_count}} · B=${{s2.bootstrap.B.toLocaleString()}} boot</div>
      </div>
    `;

    // Populate anchor selector
    const ancSel = document.getElementById("sel-anchor");
    ancSel.innerHTML = "";
    DATA.regimes.primary_downweighted.leaderboard.forEach(row => {{
      const opt = document.createElement("option");
      opt.value = row.model_id;
      opt.textContent = `#${{row.rank}} ${{META[row.model_id].label}} ($${{META[row.model_id].price_output.toFixed(2)}}/M · ${{META[row.model_id].speed_tps}} tok/s)`;
      ancSel.appendChild(opt);
    }});
    ancSel.value = rumState.anchor;

    document.getElementById("btn-snap-cbar").textContent = `C̄ Market (${{(100 * ds.empirical_cost_weight_mean).toFixed(0)}}%)`;
    document.getElementById("btn-snap-lbar").textContent = `L̄ Interactive (${{(100 * ds.empirical_latency_weight_mean).toFixed(0)}}%)`;

    // Build fixed-order editable price + speed cards (typing never loses focus!)
    const grid = document.getElementById("price-grid");
    grid.innerHTML = DATA.regimes.primary_downweighted.leaderboard.map(row => {{
      const m = row.model_id;
      const meta = META[m];
      const stepP = meta.price_output < 2 ? "0.10" : "0.50";
      const effC = meta.price_output * meta.verbosity_mult;
      const latS = 1000.0 * meta.verbosity_mult / meta.speed_tps;
      return `<div class="price-card" id="pcard-${{m}}">
        <div class="price-card-top">
          <span style="display:inline-flex;align-items:center;gap:5px;"><span class="dot" style="background:${{meta.color}}"></span>${{escapeHtml(meta.short)}}</span>
          <span class="vendor-sub">v=${{meta.verbosity_mult.toFixed(2)}}×</span>
        </div>
        <div class="price-input-wrap">
          <span style="font-family:var(--mono);font-size:11.5px;color:var(--text-muted);">$</span>
          <input type="number" class="price-input" id="pinput-${{m}}" data-model="${{m}}" min="0.05" max="500" step="${{stepP}}" value="${{meta.price_output.toFixed(2)}}" title="List Output $/1M" />
          <span class="vendor-sub">/M</span>
          <input type="number" class="price-input" id="sinput-${{m}}" data-model="${{m}}" min="5" max="1000" step="5" value="${{meta.speed_tps.toFixed(0)}}" style="width:58px;margin-left:4px;" title="Median serving speed (tok/s)" />
          <span class="vendor-sub">t/s</span>
        </div>
        <div class="price-card-meta" id="pmeta-${{m}}">Eff $${{effC.toFixed(2)}}/M · Lat ${{latS.toFixed(1)}}s</div>
      </div>`;
    }}).join("");

    grid.querySelectorAll(".price-input").forEach(inp => {{
      inp.addEventListener("input", () => {{
        const val = parseFloat(inp.value);
        if (Number.isFinite(val) && val > 0) {{
          if (inp.id.startsWith("pinput-")) rumState.prices[inp.dataset.model] = val;
          else rumState.speeds[inp.dataset.model] = val;
          rumState.preset = null;
          syncPricingControls(false);
          renderPricingTable();
        }}
      }});
    }});

    document.getElementById("slider-scost").addEventListener("input", e => {{
      rumState.sCost = parseFloat(e.target.value);
      rumState.preset = null;
      syncPricingControls(false);
      renderPricingTable();
    }});
    document.getElementById("slider-slat").addEventListener("input", e => {{
      rumState.sLat = parseFloat(e.target.value);
      rumState.preset = null;
      syncPricingControls(false);
      renderPricingTable();
    }});
    document.getElementById("sel-rum-view").addEventListener("change", e => {{
      rumState.view = e.target.value;
      syncPricingControls(false);
      renderPricingTable();
    }});
    ancSel.addEventListener("change", e => {{
      rumState.anchor = e.target.value;
      renderPricingTable();
    }});
    document.querySelectorAll("[data-scost-snap]").forEach(btn => {{
      btn.addEventListener("click", () => {{
        const snap = btn.dataset.scostSnap;
        rumState.sCost = snap === "cbar" ? RUM.driver_stats.empirical_cost_weight_mean : parseFloat(snap);
        rumState.preset = null;
        syncPricingControls(false);
        renderPricingTable();
      }});
    }});
    document.querySelectorAll("[data-slat-snap]").forEach(btn => {{
      btn.addEventListener("click", () => {{
        const snap = btn.dataset.slatSnap;
        rumState.sLat = snap === "lbar" ? RUM.driver_stats.empirical_latency_weight_mean : parseFloat(snap);
        rumState.preset = null;
        syncPricingControls(false);
        renderPricingTable();
      }});
    }});
    document.querySelectorAll("[data-price-preset]").forEach(btn => {{
      btn.addEventListener("click", () => {{
        const pr = btn.dataset.pricePreset;
        rumState.preset = pr;
        MODELS.forEach(m => {{
          rumState.prices[m] = META[m].price_output;
          rumState.speeds[m] = META[m].speed_tps;
        }});
        const cB = RUM.driver_stats.empirical_cost_weight_mean;
        const lB = RUM.driver_stats.empirical_latency_weight_mean;
        if (pr === "free_untimed") {{
          rumState.sCost = 0.0; rumState.sLat = 0.0; rumState.view = "structural";
        }} else if (pr === "free_interactive") {{
          rumState.sCost = 0.0; rumState.sLat = lB; rumState.view = "structural";
        }} else if (pr === "half_fa") {{
          rumState.prices["claude-fable-5.2"] = 20.0;
          rumState.prices["gpt-6.2-astra"] = 20.0;
          rumState.sCost = 1.0; rumState.sLat = lB;
        }} else if (pr === "carbon_fast") {{
          rumState.speeds["gemini-4-carbon"] = 95.0;
          rumState.sCost = cB; rumState.sLat = 1.0;
        }} else {{
          rumState.sCost = cB; rumState.sLat = lB; rumState.view = "structural";
        }}
        syncPricingControls(true);
        renderPricingTable();
      }});
    }});

    syncPricingControls(true);
    renderPricingTable();
  }}

  function syncPricingControls(updateInputs) {{
    document.getElementById("slider-scost").value = rumState.sCost.toFixed(2);
    document.getElementById("val-scost").textContent = `${{(100 * rumState.sCost).toFixed(0)}}%`;
    document.getElementById("slider-slat").value = rumState.sLat.toFixed(2);
    document.getElementById("val-slat").textContent = `${{(100 * rumState.sLat).toFixed(0)}}%`;
    document.getElementById("sel-rum-view").value = rumState.view;
    document.getElementById("rum-view-note").textContent = rumState.view === "local"
      ? "Anchored to Observed Primary Elo at current Dec-2026 prices & speeds (Δ = 0 when unchanged)."
      : "Structural 3-factor utility: α_pure − s_cost·γ_cost·ln(p·v) − s_lat·γ_lat·ln(1000·v/tps).";
    document.querySelectorAll("[data-price-preset]").forEach(b => {{
      b.classList.toggle("active", b.dataset.pricePreset === rumState.preset);
    }});
    MODELS.forEach(m => {{
      const meta = META[m];
      const p = rumState.prices[m];
      const sp = rumState.speeds[m];
      const card = document.getElementById("pcard-" + m);
      if (card) card.classList.toggle("edited", Math.abs(p - meta.price_output) > 1e-4 || Math.abs(sp - meta.speed_tps) > 1e-3);
      const pmeta = document.getElementById("pmeta-" + m);
      if (pmeta) pmeta.textContent = `Eff $${{(p * meta.verbosity_mult).toFixed(2)}}/M · Lat ${{(1000.0 * meta.verbosity_mult / sp).toFixed(1)}}s`;
      if (updateInputs) {{
        const pinp = document.getElementById("pinput-" + m);
        const sinp = document.getElementById("sinput-" + m);
        if (pinp) pinp.value = p.toFixed(2);
        if (sinp) sinp.value = sp.toFixed(0);
      }}
    }});
  }}

  function solveIndifferenceListPrice(m, ancId, sCostIndiff, sLat, viewMode) {{
    const s1 = RUM.step1_pure_quality;
    const s2 = RUM.step2_friction_elasticities;
    const gc = s2.gamma_cost;
    const gl = s2.gamma_lat;
    const prim = DATA.regimes.primary_downweighted;
    const betaObs = prim.ridge_fit.beta_by_model;
    const alpha = s1.alpha_by_model;

    const pCurM = Math.max(rumState.prices[m], 0.01);
    const pCurAnc = Math.max(rumState.prices[ancId], 0.01);
    const tpsM = Math.max(rumState.speeds[m], 1.0);
    const tpsAnc = Math.max(rumState.speeds[ancId], 1.0);
    if (m === ancId) return {{pStar: pCurAnc, ratio: 1.0, extreme: false, verdict: "Anchor"}};
    if (gc <= 1e-6 || sCostIndiff <= 1e-6) return {{pStar: NaN, ratio: NaN, extreme: true, verdict: "Fair"}};

    let pStar;
    if (viewMode === "local") {{
      const uAnc = betaObs[ancId]
        - sCostIndiff * gc * Math.log(pCurAnc / META[ancId].price_output)
        - sLat * gl * Math.log(META[ancId].speed_tps / tpsAnc);
      const uMBase = betaObs[m] - sLat * gl * Math.log(META[m].speed_tps / tpsM);
      const z = (uMBase - uAnc) / (sCostIndiff * gc);
      pStar = META[m].price_output * Math.exp(Math.min(Math.max(z, -40), 40));
    }} else {{
      const vM = META[m].verbosity_mult;
      const vAnc = META[ancId].verbosity_mult;
      const latM = 1000.0 * vM / tpsM;
      const latAnc = 1000.0 * vAnc / tpsAnc;
      const num = (alpha[m] - alpha[ancId]) - sLat * gl * Math.log(latM / latAnc);
      const z = num / (sCostIndiff * gc);
      pStar = pCurAnc * (vAnc / vM) * Math.exp(Math.min(Math.max(z, -40), 40));
    }}
    const ratio = pStar / pCurM;
    const extreme = !Number.isFinite(pStar) || pStar > 1000 || pStar < 0.01 || ratio > 100 || ratio < 0.01;
    let verdict = "Fair";
    if (ratio > 1.25) verdict = "Underpriced";
    else if (ratio < 0.80) verdict = "Overpriced";
    return {{pStar, ratio, extreme, verdict}};
  }}

  function computeCounterfactualPricing() {{
    const s1 = RUM.step1_pure_quality;
    const s2 = RUM.step2_friction_elasticities;
    const prim = DATA.regimes.primary_downweighted;
    const betaObs = prim.ridge_fit.beta_by_model;
    const eloObs = prim.ridge_fit.elo_by_model;
    const obsRank = Object.fromEntries(prim.leaderboard.map(r => [r.model_id, r.rank]));
    const freeIntElo = RUM.scenarios.free_api_interactive_patience.structural_3factor.elo_by_model;
    const alpha = s1.alpha_by_model;
    const gc = s2.gamma_cost;
    const gl = s2.gamma_lat;
    const sc = rumState.sCost;
    const sl = rumState.sLat;

    const rawScores = MODELS.map(m => {{
      const pNew = Math.max(rumState.prices[m], 0.01);
      const tpsNew = Math.max(rumState.speeds[m], 1.0);
      const vM = META[m].verbosity_mult;
      if (rumState.view === "local") {{
        return betaObs[m]
          - sc * gc * Math.log(pNew / META[m].price_output)
          - sl * gl * Math.log(META[m].speed_tps / tpsNew);
      }} else {{
        const latNew = 1000.0 * vM / tpsNew;
        return alpha[m]
          - sc * gc * Math.log(pNew * vM)
          - sl * gl * Math.log(latNew);
      }}
    }});
    const meanScore = rawScores.reduce((a, b) => a + b, 0) / M;
    const centeredBeta = rawScores.map(v => v - meanScore);
    const cfElo = centeredBeta.map(b => ELO_BASE + ELO_SCALE * b);

    const effSCost = sc > 0.005 ? sc : 1.0;

    return MODELS.map((m, idx) => {{
      const indOpus = solveIndifferenceListPrice(m, "claude-opus-5.5", effSCost, sl, rumState.view);
      const indAnc = solveIndifferenceListPrice(m, rumState.anchor, effSCost, sl, rumState.view);
      const indAncS1 = solveIndifferenceListPrice(m, rumState.anchor, 1.0, sl, rumState.view);
      return {{
        idx,
        modelId: m,
        obsRank: obsRank[m],
        obsElo: eloObs[m],
        pureElo: s1.elo_by_model[m],
        freeIntElo: freeIntElo[m],
        cfBeta: centeredBeta[idx],
        cfElo: cfElo[idx],
        deltaElo: cfElo[idx] - eloObs[m],
        pActive: Math.max(rumState.prices[m], 0.01),
        tpsActive: Math.max(rumState.speeds[m], 1.0),
        indOpus,
        indAnc,
        indAncS1
      }};
    }}).sort((a, b) => (b.cfBeta - a.cfBeta) || (a.idx - b.idx));
  }}

  function renderIndiffCell(ind, showS1Sub, indS1) {{
    if (ind.verdict === "Anchor") {{
      return `<strong>${{formatPrice(ind.pStar)}}</strong> <span class="pill pill-anchor">Anchor</span>`;
    }}
    if (!Number.isFinite(ind.pStar)) return `<span class="vendor-sub">N/A</span>`;
    const priceTxt = ind.extreme
      ? (ind.pStar > 1000 ? "&gt;$1,000" : (ind.pStar < 0.01 ? "&lt;$0.01" : formatPrice(ind.pStar)))
      : formatPrice(ind.pStar);
    const ratioTxt = ind.ratio > 100 ? "&gt;100×" : (ind.ratio < 0.01 ? "&lt;0.01×" : `${{ind.ratio.toFixed(2)}}×`);
    const pillCls = ind.verdict === "Underpriced" ? "pill-underpriced"
      : ind.verdict === "Overpriced" ? "pill-overpriced" : "pill-fair";
    const sub = (showS1Sub && indS1 && Number.isFinite(indS1.pStar))
      ? `<div class="vendor-sub">s_cost=100%: ${{indS1.pStar > 1000 ? "&gt;$1k" : (indS1.pStar < 0.01 ? "&lt;$0.01" : formatPrice(indS1.pStar))}}</div>`
      : "";
    return `<div><strong title="Exact list $/1M: ${{formatPrice(ind.pStar)}}">${{priceTxt}}</strong> <span class="vendor-sub">(${{ratioTxt}})</span></div><div><span class="pill ${{pillCls}}">${{ind.verdict}}</span></div>${{sub}}`;
  }}

  function renderPricingTable() {{
    if (!RUM) return;
    const rows = computeCounterfactualPricing();
    const ancLabel = META[rumState.anchor].short;
    const sc = rumState.sCost;
    const sl = rumState.sLat;
    const effTag = sc <= 0.005 ? "s_cost=100% ref" : `s_cost=${{(100*sc).toFixed(0)}}%`;
    document.getElementById("th-indiff-opus").innerHTML = `50/50 Indiff. $/1M vs Opus (${{effTag}}, <span style="text-transform:none">s_lat</span>=${{(100*sl).toFixed(0)}}%)`;
    document.getElementById("th-indiff-anchor").innerHTML = `50/50 Indiff. $/1M vs ${{escapeHtml(ancLabel)}} (${{effTag}})`;

    const showS1 = sc > 0.005 && sc < 0.99;
    document.getElementById("rum-tbody").innerHTML = rows.map((r, rIdx) => {{
      const newRank = rIdx + 1;
      const dRank = r.obsRank - newRank;
      const rankPill = dRank > 0
        ? `<span class="delta-pos" style="font-size:11px;">▲${{dRank}}</span>`
        : dRank < 0
        ? `<span class="delta-neg" style="font-size:11px;">▼${{Math.abs(dRank)}}</span>`
        : `<span class="vendor-sub">—</span>`;
      const meta = META[r.modelId];
      const effC = r.pActive * meta.verbosity_mult;
      const latS = 1000.0 * meta.verbosity_mult / r.tpsActive;

      return `<tr>
        <td class="num"><strong>#${{newRank}}</strong> ${{rankPill}}</td>
        <td>
          <div class="model-cell">
            <span class="dot" style="background:${{meta.color}}"></span>
            <div>
              <div>${{escapeHtml(meta.label)}}</div>
              <div class="vendor-sub">${{formatPrice(r.pActive)}}/M · v=${{meta.verbosity_mult.toFixed(2)}}× (eff $${{effC.toFixed(2)}}) · ${{r.tpsActive.toFixed(0)}} t/s (${{latS.toFixed(1)}}s)</div>
            </div>
          </div>
        </td>
        <td class="num">${{r.obsElo.toFixed(1)}}</td>
        <td class="num"><strong>${{r.pureElo.toFixed(1)}}</strong></td>
        <td class="num">${{r.freeIntElo.toFixed(1)}}</td>
        <td class="num"><strong>${{r.cfElo.toFixed(1)}}</strong> ${{fmtDelta(r.deltaElo)}}</td>
        <td class="num">${{renderIndiffCell(r.indOpus, false, null)}}</td>
        <td class="num">${{renderIndiffCell(r.indAnc, showS1, r.indAncS1)}}</td>
      </tr>`;
    }}).join("");

    const s1 = RUM.step1_pure_quality;
    const p1 = RUM.pooled_1step_diagnostic;
    document.getElementById("rum-footnote").textContent =
      `Two-Step BLP/Murphy-Topel fits Step-1 untimed α_pure strictly on ${{s1.n_pure_rows}} pure-quality rows (λ=${{s1.lambda}}) so quota walls on Fable and 38 tok/s stall complaints on Carbon cannot contaminate pure capability (3/3 labs strictly monotonic). Local-Delta view satisfies exact identity at current prices & speeds (max err = ${{RUM.local_delta_identity_max_err.toExponential(1)}}). 1-step 12-param pooled diagnostic: γ_cost=${{p1.gamma_cost.toFixed(3)}}, γ_lat=${{p1.gamma_lat.toFixed(3)}}, LR χ²(2)=${{p1.lr_chi2_2df.toFixed(1)}}.`;
  }}

  // Initial render
  populateEvidenceDropdowns();
  renderStaticComparisonTables();
  syncControlsFromState();
  renderMainFit();
  initPricingCalculator();
  renderEvidenceTable();
}})();
</script>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Comprehensive Self-Test Suite (Runs in Temp Dir, Zero Writes to outputs/)
# ---------------------------------------------------------------------------

def _scipy_reference_bt(W: np.ndarray, lam: float) -> tuple[np.ndarray, np.ndarray]:
    """Independent SciPy L-BFGS-B + root reference solvers for unit-test cross-checking."""
    if lam > 0.0:
        def neg_ll_and_grad(beta: np.ndarray) -> tuple[float, np.ndarray]:
            ll, g, _ = bt_loglik_grad_hess(beta, W, lam)
            return -ll, -g

        res_min = minimize(
            neg_ll_and_grad,
            np.zeros(M, dtype=np.float64),
            method="L-BFGS-B",
            jac=True,
            options={"ftol": 0.0, "gtol": 1e-12, "maxiter": 500},
        )
        assert res_min.success, f"SciPy L-BFGS-B failed: {res_min.message}"
        res_root = root(
            lambda b: bt_loglik_grad_hess(b, W, lam)[1],
            np.zeros(M, dtype=np.float64),
            jac=lambda b: -bt_loglik_grad_hess(b, W, lam)[2],
            method="hybr",
            tol=1e-13,
        )
        assert res_root.success, f"SciPy root failed: {res_root.message}"
        return res_min.x - np.mean(res_min.x), res_root.x - np.mean(res_root.x)

    # For lam=0, pin beta[-1]=0 to remove shift invariance, then re-center
    def red_obj(x: np.ndarray) -> tuple[float, np.ndarray]:
        b = np.append(x, 0.0)
        ll, g, _ = bt_loglik_grad_hess(b, W, 0.0)
        return -ll, -g[:-1]

    res_min = minimize(
        red_obj,
        np.zeros(M - 1, dtype=np.float64),
        method="L-BFGS-B",
        jac=True,
        options={"ftol": 0.0, "gtol": 1e-9, "maxiter": 500},
    )
    assert res_min.success, f"SciPy lam=0 BFGS failed: {res_min.message}"
    b_min = np.append(res_min.x, 0.0)

    res_root = root(
        lambda x: bt_loglik_grad_hess(np.append(x, 0.0), W, 0.0)[1][:-1],
        np.zeros(M - 1, dtype=np.float64),
        method="hybr",
        tol=1e-13,
    )
    assert res_root.success, f"SciPy lam=0 root failed: {res_root.message}"
    b_root = np.append(res_root.x, 0.0)
    return b_min - np.mean(b_min), b_root - np.mean(b_root)


def run_self_test() -> None:
    """Verify exact math, deduplication, bootstrap, connectivity, HTML rendering, and JS parity."""
    print("[self-test] Running Bradley-Terry unit tests & JS parity checks...")

    # 1. Exact known-ground-truth synthetic dataset + cross-file & prolific-author dedup tests
    synthetic_hn = [
        # Prolific author 'spammer' votes 4 times on same pair -> must collapse to weight 1.0 total!
        {"pair_id": "hn_1_0", "platform": "hn", "source_tier": "organic_forum", "is_influencer": False, "influencer_reason": None, "weight_default": 1.0, "url": "https://news.ycombinator.com/item?id=1001", "author": "Spammer", "author_meta": "HN", "created_at": "2026-11-20T10:00:00Z", "model_a": "claude-opus-5.5", "model_b": "gemini-4-neon", "outcome": 1.0, "strength": "strong_win", "task_domain": "coding", "quote": "Opus 5.5 beats Neon easily #1", "notes": "Opus > Neon"},
        {"pair_id": "hn_2_0", "platform": "hn", "source_tier": "organic_forum", "is_influencer": False, "influencer_reason": None, "weight_default": 1.0, "url": "https://news.ycombinator.com/item?id=1002", "author": "spammer", "author_meta": "HN", "created_at": "2026-11-21T10:00:00Z", "model_a": "gemini-4-neon", "model_b": "claude-opus-5.5", "outcome": 0.0, "strength": "strong_win", "task_domain": "coding", "quote": "Opus 5.5 still crushes Neon #2", "notes": "Reversed orientation, still Opus > Neon"},
        {"pair_id": "hn_3_0", "platform": "hn", "source_tier": "organic_forum", "is_influencer": False, "influencer_reason": None, "weight_default": 1.0, "url": "https://news.ycombinator.com/item?id=1003", "author": "SPAMMER", "author_meta": "HN", "created_at": "2026-11-22T10:00:00Z", "model_a": "claude-opus-5.5", "model_b": "gemini-4-neon", "outcome": 1.0, "strength": "slight_win", "task_domain": "overall", "quote": "Opus > Neon again #3", "notes": "Opus > Neon"},
        {"pair_id": "hn_4_0", "platform": "hn", "source_tier": "organic_forum", "is_influencer": False, "influencer_reason": None, "weight_default": 1.0, "url": "https://news.ycombinator.com/item?id=1004", "author": "spammer", "author_meta": "HN", "created_at": "2026-11-23T10:00:00Z", "model_a": "claude-opus-5.5", "model_b": "gemini-4-neon", "outcome": 0.0, "strength": "slight_win", "task_domain": "speed_value", "quote": "Actually Neon faster #4", "notes": "Neon > Opus -> avg outcome = 0.75 for Opus"},
        # Organic cycle so directed graph is strongly connected
        {"pair_id": "hn_5_0", "platform": "hn", "source_tier": "organic_forum", "is_influencer": False, "influencer_reason": None, "weight_default": 1.0, "url": "https://news.ycombinator.com/item?id=1005", "author": "alice", "author_meta": "HN", "created_at": "2026-11-24T10:00:00Z", "model_a": "gemini-4-neon", "model_b": "gpt-6.2-astra", "outcome": 1.0, "strength": "strong_win", "task_domain": "coding", "quote": "Neon beats Astra </script> edge test", "notes": "Includes script-tag escape test"},
        {"pair_id": "hn_6_0", "platform": "hn", "source_tier": "organic_forum", "is_influencer": False, "influencer_reason": None, "weight_default": 1.0, "url": "https://news.ycombinator.com/item?id=1006", "author": "bob", "author_meta": "HN", "created_at": "2026-11-25T10:00:00Z", "model_a": "gpt-6.2-astra", "model_b": "claude-fable-5.2", "outcome": 1.0, "strength": "slight_win", "task_domain": "reasoning_architecture", "quote": "Astra edges Fable 5.2", "notes": "Astra > Fable"},
        {"pair_id": "hn_7_0", "platform": "hn", "source_tier": "organic_forum", "is_influencer": False, "influencer_reason": None, "weight_default": 1.0, "url": "https://news.ycombinator.com/item?id=1007", "author": "carol", "author_meta": "HN", "created_at": "2026-11-26T10:00:00Z", "model_a": "claude-fable-5.2", "model_b": "gpt-6.2-sol", "outcome": 1.0, "strength": "strong_win", "task_domain": "overall", "quote": "Fable 5.2 beats Sol", "notes": "Fable > Sol"},
        {"pair_id": "hn_8_0", "platform": "hn", "source_tier": "organic_forum", "is_influencer": False, "influencer_reason": None, "weight_default": 1.0, "url": "https://news.ycombinator.com/item?id=1008", "author": "dave", "author_meta": "HN", "created_at": "2026-11-27T10:00:00Z", "model_a": "gpt-6.2-sol", "model_b": "gemini-4-carbon", "outcome": 0.5, "strength": "split_tie", "task_domain": "speed_value", "quote": "Sol ties Gemini 4 Carbon on throughput", "notes": "Explicit tie links Carbon into cycle"},
        # Post-Oct-28 Fairwind preview hands-on Carbon vs Opus 5.5 pair (verifies 2026-10-28 launch gate!)
        {"pair_id": "hn_9_0", "platform": "hn", "source_tier": "organic_forum", "is_influencer": False, "influencer_reason": None, "weight_default": 1.0, "url": "https://news.ycombinator.com/item?id=1009", "author": "erin", "author_meta": "HN", "created_at": "2026-10-29T12:00:00Z", "model_a": "gemini-4-carbon", "model_b": "claude-sonnet-5.5", "outcome": 1.0, "strength": "slight_win", "task_domain": "reasoning_architecture", "quote": "Gemini 4 Carbon edges Sonnet 5.5 on long context", "notes": "Carbon > Sonnet 5.5"},
        # Fast-tier & cross-tier cycle linking all 10 models strongly: Sonnet 5.5 -> Hydrogen -> DeepSeek -> Luna -> Opus 5.5
        {"pair_id": "hn_10_0", "platform": "hn", "source_tier": "organic_forum", "is_influencer": False, "influencer_reason": None, "weight_default": 1.0, "url": "https://news.ycombinator.com/item?id=1010", "author": "frank", "author_meta": "HN", "created_at": "2026-11-15T10:00:00Z", "model_a": "claude-sonnet-5.5", "model_b": "gemini-4-hydrogen", "outcome": 1.0, "strength": "slight_win", "task_domain": "coding", "quote": "Sonnet 5.5 beats Gemini 4 Hydrogen on refactors", "notes": "Sonnet 5.5 > Hydrogen"},
        {"pair_id": "hn_11_0", "platform": "hn", "source_tier": "organic_forum", "is_influencer": False, "influencer_reason": None, "weight_default": 1.0, "url": "https://news.ycombinator.com/item?id=1011", "author": "grace", "author_meta": "HN", "created_at": "2026-11-16T10:00:00Z", "model_a": "gemini-4-hydrogen", "model_b": "deepseek-v4.1-flash-1017", "outcome": 1.0, "strength": "slight_win", "task_domain": "speed_value", "quote": "Gemini 4 Hydrogen edges DeepSeek V4.1 Flash 1017", "notes": "Hydrogen > DeepSeek"},
        {"pair_id": "hn_12_0", "platform": "hn", "source_tier": "organic_forum", "is_influencer": False, "influencer_reason": None, "weight_default": 1.0, "url": "https://news.ycombinator.com/item?id=1012", "author": "heidi", "author_meta": "HN", "created_at": "2026-10-18T10:00:00Z", "model_a": "deepseek-v4.1-flash-1017", "model_b": "gpt-6-luna", "outcome": 1.0, "strength": "strong_win", "task_domain": "speed_value", "quote": "DeepSeek-V4.1-Flash 1017 crushes GPT-6 Luna on price", "notes": "DeepSeek > Luna"},
        {"pair_id": "hn_13_0", "platform": "hn", "source_tier": "organic_forum", "is_influencer": False, "influencer_reason": None, "weight_default": 1.0, "url": "https://news.ycombinator.com/item?id=1013", "author": "ivan", "author_meta": "HN", "created_at": "2026-09-25T10:00:00Z", "model_a": "gpt-6-luna", "model_b": "claude-opus-5.5", "outcome": 0.5, "strength": "split_tie", "task_domain": "speed_value", "quote": "GPT-6 Luna ties Opus 5.5 for quick scripts", "notes": "Closes 10-model strongly connected cycle (verifies 2026-09-22 MIN_DATE!)"},
    ]
    synthetic_reddit = [
        {"pair_id": "reddit_r1_0", "platform": "reddit", "source_tier": "organic_forum", "is_influencer": False, "influencer_reason": None, "weight_default": 1.0, "url": "https://www.reddit.com/r/ClaudeAI/comments/abc/test/r1/", "author": "u/dev1", "author_meta": "r/ClaudeAI", "created_at": "2026-11-28T10:00:00Z", "model_a": "claude-opus-5.5", "model_b": "gpt-6.2-astra", "outcome": 1.0, "strength": "strong_win", "task_domain": "coding", "quote": "Opus 5.5 beats Astra", "notes": "Opus > Astra"},
        {"pair_id": "reddit_r2_0", "platform": "reddit", "source_tier": "organic_forum", "is_influencer": False, "influencer_reason": None, "weight_default": 1.0, "url": "https://www.reddit.com/r/LocalLLaMA/comments/abc/test/r2/", "author": "dev2", "author_meta": "r/LocalLLaMA", "created_at": "2026-11-29T10:00:00Z", "model_a": "gemini-4-neon", "model_b": "gpt-6.2-sol", "outcome": 1.0, "strength": "strong_win", "task_domain": "coding", "quote": "Neon beats Sol", "notes": "Neon > Sol"},
        {"pair_id": "reddit_r3_0", "platform": "reddit", "source_tier": "organic_forum", "is_influencer": False, "influencer_reason": None, "weight_default": 1.0, "url": "https://www.reddit.com/r/OpenAI/comments/abc/test/r3/", "author": "dev3", "author_meta": "r/OpenAI", "created_at": "2026-11-30T10:00:00Z", "model_a": "claude-opus-5.5", "model_b": "claude-fable-5.2", "outcome": 1.0, "strength": "slight_win", "task_domain": "reasoning_architecture", "quote": "Opus 5.5 > Fable 5.2", "notes": "Opus > Fable"},
        {"pair_id": "reddit_r4_0", "platform": "reddit", "source_tier": "organic_forum", "is_influencer": False, "influencer_reason": None, "weight_default": 1.0, "url": "https://www.reddit.com/r/GeminiAI/comments/abc/test/r4/", "author": "dev4", "author_meta": "r/GeminiAI", "created_at": "2026-11-20T10:00:00Z", "model_a": "gemini-4-neon", "model_b": "gemini-4-carbon", "outcome": 1.0, "strength": "slight_win", "task_domain": "coding", "quote": "Gemini 4 Neon beats Carbon for agentic coding", "notes": "Neon > Carbon"},
        {"pair_id": "reddit_r5_0", "platform": "reddit", "source_tier": "organic_forum", "is_influencer": False, "influencer_reason": None, "weight_default": 1.0, "url": "https://www.reddit.com/r/ClaudeAI/comments/abc/test/r5/", "author": "dev5", "author_meta": "r/ClaudeAI", "created_at": "2026-10-15T10:00:00Z", "model_a": "claude-opus-5.5", "model_b": "claude-sonnet-5.5", "outcome": 1.0, "strength": "strong_win", "task_domain": "coding", "quote": "Opus 5.5 beats Sonnet 5.5 on hard bugs", "notes": "Opus > Sonnet 5.5"},
        {"pair_id": "reddit_r6_0", "platform": "reddit", "source_tier": "organic_forum", "is_influencer": False, "influencer_reason": None, "weight_default": 1.0, "url": "https://www.reddit.com/r/LocalLLaMA/comments/abc/test/r6/", "author": "dev6", "author_meta": "r/LocalLLaMA", "created_at": "2026-11-22T10:00:00Z", "model_a": "gemini-4-neon", "model_b": "deepseek-v4.1-flash-1017", "outcome": 1.0, "strength": "strong_win", "task_domain": "overall", "quote": "Neon beats DeepSeek V4.1 Flash 1017 overall", "notes": "Neon > DeepSeek"},
        {"pair_id": "reddit_r7_0", "platform": "reddit", "source_tier": "organic_forum", "is_influencer": False, "influencer_reason": None, "weight_default": 1.0, "url": "https://www.reddit.com/r/GeminiAI/comments/abc/test/r7/", "author": "dev7", "author_meta": "r/GeminiAI", "created_at": "2026-11-23T10:00:00Z", "model_a": "gemini-4-hydrogen", "model_b": "gpt-6-luna", "outcome": 1.0, "strength": "strong_win", "task_domain": "speed_value", "quote": "Gemini 4 Hydrogen is faster and beats GPT-6 Luna", "notes": "Hydrogen > Luna"},
        {"pair_id": "reddit_r8_0", "platform": "reddit", "source_tier": "organic_forum", "is_influencer": False, "influencer_reason": None, "weight_default": 1.0, "url": "https://www.reddit.com/r/LocalLLaMA/comments/abc/test/r8/", "author": "dev8", "author_meta": "r/LocalLLaMA", "created_at": "2026-11-24T10:00:00Z", "model_a": "deepseek-v4.1-flash-1017", "model_b": "gemini-4-hydrogen", "outcome": 0.5, "strength": "split_tie", "task_domain": "speed_value", "quote": "DeepSeek ties Hydrogen on cheap scripts", "notes": "Connects Hydrogen and Luna to Reddit graph"},
    ]
    synthetic_web = [
        # Deliberate cross-file URL collision with hn_5_0 (with trailing slash + utm param!)
        {"pair_id": "web_dup_0", "platform": "indie_blog", "source_tier": "indie_low_follow", "is_influencer": False, "influencer_reason": None, "weight_default": 0.85, "url": "https://news.ycombinator.com/item?id=1005&utm_source=test", "author": "alice", "author_meta": "dup", "created_at": "2026-11-24T10:00:00Z", "model_a": "gpt-6.2-astra", "model_b": "gemini-4-neon", "outcome": 0.0, "strength": "strong_win", "task_domain": "coding", "quote": "dup", "notes": "Should be deduplicated against hn_5_0"},
        # Genuine indie blog
        {"pair_id": "web_indie_1_0", "platform": "indie_blog", "source_tier": "indie_low_follow", "is_influencer": False, "influencer_reason": None, "weight_default": 0.85, "url": "https://indie.example.com/post-1", "author": "indie_dev", "author_meta": "Personal blog", "created_at": "2026-12-01T10:00:00Z", "model_a": "gemini-4-neon", "model_b": "claude-fable-5.2", "outcome": 1.0, "strength": "slight_win", "task_domain": "speed_value", "quote": "Neon is better value than Fable", "notes": "Neon > Fable"},
        # Influencers hyping gpt-6.2-sol heavily so we verify influencer distortion delta!
        {"pair_id": "web_yt_1_0", "platform": "youtube_influencer", "source_tier": "influencer_or_media", "is_influencer": True, "influencer_reason": "YouTube AI channel (200k subs)", "weight_default": 0.20, "url": "https://www.youtube.com/watch?v=test1", "author": "AIHypeYT1", "author_meta": "200k subs", "created_at": "2026-12-02T10:00:00Z", "model_a": "gpt-6.2-sol", "model_b": "claude-opus-5.5", "outcome": 1.0, "strength": "strong_win", "task_domain": "overall", "quote": "Sol DESTROYS Opus 5.5!!", "notes": "Influencer hype"},
        {"pair_id": "web_yt_2_0", "platform": "x_influencer", "source_tier": "influencer_or_media", "is_influencer": True, "influencer_reason": "X influencer (120k followers)", "weight_default": 0.20, "url": "https://x.com/hype2/status/1", "author": "@HypeAccount2", "author_meta": "120k followers", "created_at": "2026-12-03T10:00:00Z", "model_a": "gpt-6.2-sol", "model_b": "gemini-4-neon", "outcome": 1.0, "strength": "strong_win", "task_domain": "overall", "quote": "Sol is #1 over Neon!", "notes": "Influencer hype"},
        {"pair_id": "web_yt_3_0", "platform": "media_blog", "source_tier": "influencer_or_media", "is_influencer": True, "influencer_reason": "Commercial AI roundup", "weight_default": 0.20, "url": "https://aimedia.example.com/roundup", "author": "MediaStaff", "author_meta": "Commercial media", "created_at": "2026-12-04T10:00:00Z", "model_a": "gpt-6.2-sol", "model_b": "gpt-6.2-astra", "outcome": 1.0, "strength": "strong_win", "task_domain": "overall", "quote": "Sol beats Astra easily", "notes": "Commercial blog"},
    ]

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        p_hn = tmp_path / "pairs_hn.jsonl"
        p_rd = tmp_path / "pairs_reddit.jsonl"
        p_wb = tmp_path / "pairs_web.jsonl"
        for p, rows in ((p_hn, synthetic_hn), (p_rd, synthetic_reddit), (p_wb, synthetic_web)):
            p.write_text("\n".join(json.dumps(x) for x in rows) + "\n", encoding="utf-8")

        loaded, warns = load_jsonl_pairs([p_hn, p_rd, p_wb])
        assert len(loaded) == len(synthetic_hn) + len(synthetic_reddit) + len(synthetic_web)

        # Verify per-model launch-date gates reject pre-launch dates across new models
        for bad_idx, bad_dt in ((8, "2026-10-27T23:59:59Z"), (10, "2026-11-11T12:00:00Z"), (11, "2026-10-16T23:59:59Z")):
            p_bad = tmp_path / f"pairs_bad_{bad_idx}.jsonl"
            bad_row = dict(synthetic_hn[bad_idx], pair_id=f"bad_date_{bad_idx}", created_at=bad_dt)
            p_bad.write_text(json.dumps(bad_row) + "\n", encoding="utf-8")
            try:
                load_jsonl_pairs([p_bad])
                raise AssertionError(f"Expected pre-launch date ValueError for {bad_dt}!")
            except ValueError as exc:
                assert "Pre-launch date" in str(exc)

        deduped, dstats = deduplicate_and_tag(loaded)
        assert dstats["cross_file_url_pair_collisions_removed"] == 1, f"Expected 1 cross-file collision, got {dstats}"
        assert len(deduped) == len(loaded) - 1

        # Verify prolific author 'spammer' effective_vote_weight sums to EXACTLY 1.0
        spam_rows = [r for r in deduped if r["dedup_group_id"] == "hn:spammer:claude-opus-5.5__vs__gemini-4-neon"]
        assert len(spam_rows) == 4
        assert abs(sum(r["effective_vote_weight"] for r in spam_rows) - 1.0) < 1e-9
        # Verify row-level weighted likelihood == group-collapsed sufficient-statistic likelihood!
        W_prim, _, _ = build_win_matrix_from_records(deduped, REGIME_WEIGHTS["primary_downweighted"], author_dedup=True)
        W_from_rows = np.zeros((M, M), dtype=np.float64)
        for r in deduped:
            i, j = MODEL_TO_IDX[r["model_a"]], MODEL_TO_IDX[r["model_b"]]
            w = r["effective_vote_weight"]
            W_from_rows[i, j] += w * r["outcome"]
            W_from_rows[j, i] += w * (1.0 - r["outcome"])
        assert np.allclose(W_prim, W_from_rows, atol=1e-10), "Row effective_vote_weight mismatch vs group W!"

        # Verify analytic gradient & Hessian against central finite differences (10 models)
        probe = np.array([0.3, -0.4, 0.15, -0.2, 0.5, -0.1, -0.7, 0.25, -0.35, 0.1], dtype=np.float64)
        _, g_an, H_an = bt_loglik_grad_hess(probe, W_prim, PRIMARY_LAMBDA)
        eps_fd = 1e-6
        g_fd = np.array([
            (bt_loglik_grad_hess(probe + eps_fd * np.eye(M)[k], W_prim, PRIMARY_LAMBDA)[0]
             - bt_loglik_grad_hess(probe - eps_fd * np.eye(M)[k], W_prim, PRIMARY_LAMBDA)[0]) / (2 * eps_fd)
            for k in range(M)
        ])
        H_fd = np.array([
            -(bt_loglik_grad_hess(probe + eps_fd * np.eye(M)[k], W_prim, PRIMARY_LAMBDA)[1]
              - bt_loglik_grad_hess(probe - eps_fd * np.eye(M)[k], W_prim, PRIMARY_LAMBDA)[1]) / (2 * eps_fd)
            for k in range(M)
        ])
        assert float(np.max(np.abs(g_an - g_fd))) < 1e-8
        assert float(np.max(np.abs(H_an - H_fd))) < 1e-8

        # Verify Newton-Raphson matches SciPy L-BFGS-B/BFGS (<1e-7) and SciPy root (<1e-11)
        for lam in (PRIMARY_LAMBDA, 0.0):
            fit = fit_bt_newton(W_prim, lam=lam)
            assert fit["converged"] and fit["mle_finite"]
            assert fit["grad_inf_norm"] < 1e-11, f"grad_inf_norm too big: {fit['grad_inf_norm']}"
            assert abs(fit["beta_sum"]) < 1e-12, f"beta_sum not zero: {fit['beta_sum']}"
            ref_min, ref_root = _scipy_reference_bt(W_prim, lam=lam)
            diff_min = float(np.max(np.abs(fit["beta"] - ref_min)))
            diff_root = float(np.max(np.abs(fit["beta"] - ref_root)))
            assert diff_min < 1e-7, f"Newton vs SciPy minimize mismatch (lam={lam}): {diff_min}"
            assert diff_root < 1e-11, f"Newton vs SciPy root mismatch (lam={lam}): {diff_root}"
            # Verify exact Elo mapping
            expected_elo = ELO_BASE + ELO_SCALE * fit["beta"]
            assert np.allclose(fit["elo"], expected_elo, atol=1e-12)
            assert abs(float(np.mean(fit["elo"])) - ELO_BASE) < 1e-11

        # Verify disconnected / separated graph detection for lambda=0.0
        W_sep = W_prim.copy()
        W_sep[:, 0] = 0.0  # model 0 never loses -> 100% win rate
        fit_sep = fit_bt_newton(W_sep, lam=0.0)
        assert not fit_sep["mle_finite"] and not fit_sep["connectivity"]["strongly_connected"]
        fit_sep_ridge = fit_bt_newton(W_sep, lam=PRIMARY_LAMBDA)
        assert fit_sep_ridge["converged"] and fit_sep_ridge["grad_inf_norm"] < 1e-11

        # Verify small-slice guard: partial n=0 models AND completely empty slice (zero division-by-zero!)
        W_sparse = np.zeros((M, M), dtype=np.float64)
        W_sparse[0, 1] = 2.0
        W_sparse[1, 0] = 1.0
        fit_sparse = fit_bt_newton(W_sparse, lam=DOMAIN_LAMBDA)
        assert fit_sparse["converged"] and fit_sparse["grad_inf_norm"] < 1e-11
        assert abs(fit_sparse["beta_sum"]) < 1e-12
        assert np.all(np.isfinite(fit_sparse["beta"])) and np.all(np.isfinite(fit_sparse["elo"]))
        assert np.allclose(fit_sparse["beta"][2:], 0.0, atol=1e-12)
        fit_empty = fit_bt_newton(np.zeros((M, M), dtype=np.float64), lam=DOMAIN_LAMBDA)
        assert fit_empty["converged"] and np.allclose(fit_empty["beta"], 0.0, atol=1e-12)

        # Run full pipeline & write to temp out_dir (fast B=300 for self-test)
        res = run_full_analysis(deduped, dstats, warns, B=300)
        # Verify sparse domain slice marks n=0 models as observed=False & rank=None
        dom_overall = res["domains"]["overall"]
        unobs_overall = [row for row in dom_overall["leaderboard"] if row["raw_quotes_n"] == 0]
        assert len(unobs_overall) > 0 and all((not r["observed"]) and (r["rank"] is None) for r in unobs_overall)
        # Verify influencer distortion delta on gpt-6.2-sol is positive (unweighted > organic)
        sol_delta = res["sensitivity"]["regime_deltas"]["gpt-6.2-sol"]["delta_unweighted_vs_organic"]
        assert sol_delta > 20.0, f"Expected positive influencer boost for Sol, got {sol_delta}"

        # Verify bootstrap rank probabilities sum to 1 per model and per rank
        prim_lb = res["regimes"]["primary_downweighted"]["leaderboard"]
        rp_mat = np.array([row["rank_probs"] for row in prim_lb])
        assert np.allclose(rp_mat.sum(axis=1), 1.0, atol=1e-2)
        assert np.allclose(rp_mat.sum(axis=0), 1.0, atol=1e-2)

        # Verify Two-Step 3-Factor RUM: Step-2 & 1-step pooled finite-diff gradient/Hessian, SciPy root parity,
        # exact local-delta identity, and exact 0.500000 3-factor indifference prices accounting for v_i & lat_i!
        tf_t = build_three_factor_arrays(deduped)
        assert tf_t["stats"]["pure_untimed_count"] + tf_t["stats"]["friction_count"] == len(deduped)
        step1_t = fit_bt_newton(tf_t["W_pure"], lam=PURE_QUALITY_LAMBDA)
        assert step1_t["converged"] and step1_t["grad_inf_norm"] < 1e-11
        assert abs(step1_t["beta_sum"]) < 1e-12

        fr_t = tf_t["fric"]
        probe_g = np.array([0.35, 0.50], dtype=np.float64)
        _, g2_an, H2_an = step2_eval(probe_g, step1_t["beta"], fr_t["ia"], fr_t["ib"], fr_t["y"], fr_t["w"], fr_t["Xc"], fr_t["Xl"])
        g2_fd = np.array([
            (step2_eval(probe_g + eps_fd * np.eye(2)[k], step1_t["beta"], fr_t["ia"], fr_t["ib"], fr_t["y"], fr_t["w"], fr_t["Xc"], fr_t["Xl"])[0]
             - step2_eval(probe_g - eps_fd * np.eye(2)[k], step1_t["beta"], fr_t["ia"], fr_t["ib"], fr_t["y"], fr_t["w"], fr_t["Xc"], fr_t["Xl"])[0]) / (2 * eps_fd)
            for k in range(2)
        ])
        H2_fd = np.array([
            -(step2_eval(probe_g + eps_fd * np.eye(2)[k], step1_t["beta"], fr_t["ia"], fr_t["ib"], fr_t["y"], fr_t["w"], fr_t["Xc"], fr_t["Xl"])[1]
              - step2_eval(probe_g - eps_fd * np.eye(2)[k], step1_t["beta"], fr_t["ia"], fr_t["ib"], fr_t["y"], fr_t["w"], fr_t["Xc"], fr_t["Xl"])[1]) / (2 * eps_fd)
            for k in range(2)
        ])
        assert float(np.max(np.abs(g2_an - g2_fd))) < 1e-8, "Step-2 grad finite-diff mismatch!"
        assert float(np.max(np.abs(H2_an - H2_fd))) < 1e-8, "Step-2 Hess finite-diff mismatch!"

        step2_t = fit_step2_newton(step1_t["beta"], fr_t["ia"], fr_t["ib"], fr_t["y"], fr_t["w"], fr_t["Xc"], fr_t["Xl"])
        assert step2_t["converged"] and step2_t["grad_inf_norm"] < 1e-11

        # Verify 1-step 12-param pooled finite-diff gradient & Hessian too!
        al_t = tf_t["all"]
        probe_p12 = np.concatenate([probe, probe_g])
        _, gp_an, Hp_an = pooled_1step_eval(probe_p12, al_t["ia"], al_t["ib"], al_t["y"], al_t["w"], al_t["Xc"], al_t["Xl"], PRIMARY_LAMBDA)
        gp_fd = np.array([
            (pooled_1step_eval(probe_p12 + eps_fd * np.eye(M + 2)[k], al_t["ia"], al_t["ib"], al_t["y"], al_t["w"], al_t["Xc"], al_t["Xl"], PRIMARY_LAMBDA)[0]
             - pooled_1step_eval(probe_p12 - eps_fd * np.eye(M + 2)[k], al_t["ia"], al_t["ib"], al_t["y"], al_t["w"], al_t["Xc"], al_t["Xl"], PRIMARY_LAMBDA)[0]) / (2 * eps_fd)
            for k in range(M + 2)
        ])
        Hp_fd = np.array([
            -(pooled_1step_eval(probe_p12 + eps_fd * np.eye(M + 2)[k], al_t["ia"], al_t["ib"], al_t["y"], al_t["w"], al_t["Xc"], al_t["Xl"], PRIMARY_LAMBDA)[1]
              - pooled_1step_eval(probe_p12 - eps_fd * np.eye(M + 2)[k], al_t["ia"], al_t["ib"], al_t["y"], al_t["w"], al_t["Xc"], al_t["Xl"], PRIMARY_LAMBDA)[1]) / (2 * eps_fd)
            for k in range(M + 2)
        ])
        assert float(np.max(np.abs(gp_an - gp_fd))) < 1e-8, "Pooled 12-param grad finite-diff mismatch!"
        assert float(np.max(np.abs(Hp_an - Hp_fd))) < 1e-8, "Pooled 12-param Hess finite-diff mismatch!"

        prum = res["pricing_rum"]
        assert prum["local_delta_identity_max_err"] < 1e-14
        assert prum["step2_friction_elasticities"]["lr_chi2_2df"] >= 0.0
        assert 0.0 <= prum["step2_friction_elasticities"]["lr_p_value_2df"] <= 1.0
        assert prum["pooled_1step_diagnostic"]["converged"]
        if prum["step2_friction_elasticities"]["gamma_cost"] > 1e-6:
            anc = prum["default_anchor_model"]
            for method_key in ("structural_cost_aware_untimed", "structural_cost_aware_interactive", "local_delta_s1"):
                for m_id, entry in prum["indifference_by_anchor"][anc][method_key].items():
                    if entry["win_prob_at_indifference"] is not None:
                        assert abs(entry["win_prob_at_indifference"] - 0.5) < 1e-7, f"50/50 check failed for {m_id}: {entry}"

        # Verify hn_only & reddit_only first-class regimes and hn_signal_retention metrics
        for p_reg in ("hn_only", "reddit_only"):
            assert p_reg in res["regimes"], f"Missing regime {p_reg}"
            rf = res["regimes"][p_reg]["ridge_fit"]
            assert rf["converged"] and rf["grad_inf_norm"] < 1e-11
            assert abs(rf["beta_sum"]) < 1e-12
        hret = res["hn_signal_retention"]
        assert hret["pearson_r_vs_primary"] is not None and -1.0 <= hret["pearson_r_vs_primary"] <= 1.0
        assert hret["spearman_rho_vs_primary"] is not None and -1.0 <= hret["spearman_rho_vs_primary"] <= 1.0
        assert hret["median_ci_width_ratio_hn_over_primary"] is not None and hret["median_ci_width_ratio_hn_over_primary"] > 0.0
        for oos_key in ("hn_predicting_reddit", "reddit_predicting_hn"):
            oos_d = hret["out_of_sample"][oos_key]
            assert 0.0 <= oos_d["oos_accuracy"] <= 1.0
            assert 0.0 <= oos_d["oos_brier"] <= 1.0

        data_dir = tmp_path / "llm" / "data"
        out_dir = tmp_path / "llm" / "outputs"
        html_p1 = tmp_path / "docs" / "index.html"
        html_p2 = tmp_path / "docs" / "llm" / "index.html"
        written = write_outputs(out_dir, deduped, res, data_dir=data_dir, html_paths=[html_p1, html_p2])
        assert written["jsonl"] == data_dir / "pairs_merged_deduped.jsonl" and written["jsonl"].exists()
        assert html_p1.read_bytes() == html_p2.read_bytes(), "docs/index.html and docs/llm/index.html must be byte-identical!"
        with written["csv"].open("r", encoding="utf-8", newline="") as cfh:
            csv_header = next(csv.reader(cfh))
        for req_col in ("elo_hn_only", "rank_hn_only", "elo_reddit_only", "delta_elo_hn_vs_primary"):
            assert req_col in csv_header, f"Missing CSV column {req_col}"
        html_text = html_p1.read_text(encoding="utf-8")
        assert "</script> edge test" not in html_text, "Unescaped </script> found in HTML!"
        assert "<\\/script> edge test" in html_text
        assert "https://github.com/spoj/anecdata-arena" in html_text
        assert 'data-preset="hn_only"' in html_text and 'data-preset="reddit_only"' in html_text
        assert 'id="hn-retention-card"' in html_text

        # Verify JS syntax & exact Python-vs-JS numerical parity via Node.js (if available)
        script_blocks = re.findall(r"<script>(.*?)</script>", html_text, flags=re.DOTALL)
        assert len(script_blocks) == 1, "Expected exactly one inline JS <script> block"
        js_code = script_blocks[0]
        js_check_path = tmp_path / "syntax_check.js"
        js_check_path.write_text(js_code, encoding="utf-8")

        try:
            proc = subprocess.run(
                ["node", "--check", str(js_check_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            assert proc.returncode == 0, f"Node JS syntax check failed:\n{proc.stderr}"

            # Extract pure math + 3-factor pricing functions and run exact parity check against Python!
            parity_harness = tmp_path / "parity_check.mjs"
            data_json_raw = re.search(
                r'<script id="arena-data" type="application/json">(.*?)</script>',
                html_text,
                flags=re.DOTALL,
            ).group(1)
            pricing_fn_slice = (
                "  function solveIndifferenceListPrice"
                + js_code.split("  function solveIndifferenceListPrice")[1].split("  function renderIndiffCell")[0]
            )
            harness_code = f"""
const DATA = {data_json_raw};
const MODELS = DATA.models;
const META = DATA.model_meta;
const M = MODELS.length;
const M_IDX = Object.fromEntries(MODELS.map((m, i) => [m, i]));
const ELO_BASE = DATA.elo_base;
const ELO_SCALE = DATA.elo_scale;
const RUM = DATA.pricing_rum;
const rumState = {{
  prices: Object.fromEntries(MODELS.map(m => [m, META[m].price_output])),
  speeds: Object.fromEntries(MODELS.map(m => [m, META[m].speed_tps])),
  sCost: RUM.driver_stats.empirical_cost_weight_mean,
  sLat: RUM.driver_stats.empirical_latency_weight_mean,
  view: "structural",
  anchor: RUM.default_anchor_model,
  preset: "market_mix"
}};
{js_code.split('// -------------------- Math Helpers (Exact Parity with Python) --------------------')[1].split('// -------------------- State & Helpers --------------------')[0]}
{pricing_fn_slice}
const W = {json.dumps(W_prim.tolist())};
const outRidge = fitBT(W, {PRIMARY_LAMBDA});
const outMLE = fitBT(W, 0.0);
const Wempty = Array.from({{length: M}}, () => new Array(M).fill(0));
const outEmpty = fitBT(Wempty, 0.10);
const Wsparse = Array.from({{length: M}}, () => new Array(M).fill(0));
Wsparse[0][1] = 2.0; Wsparse[1][0] = 1.0;
const outSparse = fitBT(Wsparse, 0.10);
// 3-factor counterfactual scenario parity check (Free API + Interactive Patience)
rumState.sCost = 0.0;
rumState.sLat = RUM.driver_stats.empirical_latency_weight_mean;
rumState.view = "structural";
const cfFreeInt = computeCounterfactualPricing();
const freeIntMap = Object.fromEntries(cfFreeInt.map(r => [r.modelId, r.cfElo]));
const indOpusMap = Object.fromEntries(MODELS.map(m => [m, solveIndifferenceListPrice(m, "claude-opus-5.5", 1.0, rumState.sLat, "structural").pStar]));
console.log(JSON.stringify({{
  ridge: outRidge.beta,
  mle: outMLE.beta,
  elo: outRidge.elo,
  se: outRidge.seBeta,
  emptyFinite: outEmpty.elo.every(Number.isFinite),
  sparseUnobsZero: outSparse.beta.slice(2).every(x => Math.abs(x) < 1e-12),
  freeIntMap,
  indOpusMap
}}));
"""
            parity_harness.write_text(harness_code, encoding="utf-8")
            proc2 = subprocess.run(
                ["node", str(parity_harness)],
                capture_output=True,
                text=True,
                check=False,
            )
            assert proc2.returncode == 0, f"Node parity harness failed:\n{proc2.stderr}"
            js_out = json.loads(proc2.stdout)
            assert js_out["emptyFinite"] and js_out["sparseUnobsZero"], "JS small-slice guard failed!"

            py_ridge = fit_bt_newton(W_prim, lam=PRIMARY_LAMBDA)
            py_mle = fit_bt_newton(W_prim, lam=0.0)
            diff_ridge = float(np.max(np.abs(np.array(js_out["ridge"]) - py_ridge["beta"])))
            diff_mle = float(np.max(np.abs(np.array(js_out["mle"]) - py_mle["beta"])))
            diff_se = float(np.max(np.abs(np.array(js_out["se"]) - py_ridge["beta_se_fisher"])))
            py_free_int = prum["scenarios"]["free_api_interactive_patience"]["structural_3factor"]["elo_by_model"]
            diff_3f = max(abs(js_out["freeIntMap"][m] - py_free_int[m]) for m in MODELS)
            assert diff_ridge < 1e-10, f"JS vs Python ridge mismatch: {diff_ridge}"
            assert diff_mle < 1e-10, f"JS vs Python MLE mismatch: {diff_mle}"
            assert diff_se < 1e-10, f"JS vs Python Fisher SE mismatch: {diff_se}"
            assert diff_3f < 0.06, f"JS vs Python 3-factor scenario mismatch (allowing 0.1 Elo JSON rounding): {diff_3f}"
            print(
                f"[self-test] Node JS syntax OK; Python-vs-JS parity: "
                f"ridge_diff={diff_ridge:.2e}, mle_diff={diff_mle:.2e}, fisher_se_diff={diff_se:.2e}, "
                f"3f_elo_diff={diff_3f:.2e}"
            )
        except FileNotFoundError:
            print("[self-test] Node.js not found; skipped JS syntax/parity check.")

    print("[self-test] ALL CHECKS PASSED (MLE gradient < 1e-11, zero-sum, Elo, dedup, bootstrap, HN-only, 3-factor RUM, HTML & JS parity).")


# ---------------------------------------------------------------------------
# CLI Entry Point
# ---------------------------------------------------------------------------

def main() -> None:
    llm_root = Path(__file__).resolve().parents[1]
    repo_root = llm_root.parent
    parser = argparse.ArgumentParser(description="Fit Bradley-Terry model & generate LLM Anecdata Arena outputs.")
    parser.add_argument("--self-test", action="store_true", help="Run unit & JS parity tests in temp dir without writing repo files.")
    parser.add_argument(
        "--inputs",
        nargs="+",
        type=Path,
        default=[
            llm_root / "data" / "pairs_hn.jsonl",
            llm_root / "data" / "pairs_reddit.jsonl",
            llm_root / "data" / "pairs_web.jsonl",
        ],
        help="Input harvester JSONL pair files.",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=llm_root / "data",
        help="Directory for merged/deduped pairs_merged_deduped.jsonl.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=llm_root / "outputs",
        help="Output directory for arena_results.json and arena_leaderboard.csv.",
    )
    parser.add_argument(
        "--html-paths",
        nargs="+",
        type=Path,
        default=[
            repo_root / "docs" / "index.html",
            repo_root / "docs" / "llm" / "index.html",
        ],
        help="Output path(s) for self-contained interactive Arena HTML (written identically to each).",
    )
    parser.add_argument(
        "--bootstrap-b",
        type=int,
        default=BOOTSTRAP_B,
        help="Number of author-clustered bootstrap resamples (default: 2000).",
    )
    args = parser.parse_args()

    if args.self_test:
        run_self_test()
        return

    raw_records, warnings = load_jsonl_pairs(args.inputs)
    deduped_records, dedup_stats = deduplicate_and_tag(raw_records)
    results = run_full_analysis(deduped_records, dedup_stats, warnings, B=args.bootstrap_b)
    written = write_outputs(
        args.out_dir,
        deduped_records,
        results,
        data_dir=args.data_dir,
        html_paths=args.html_paths,
    )

    # Concise stdout summary
    prim = results["regimes"]["primary_downweighted"]
    print(f"Loaded {dedup_stats['raw_input_rows']} raw rows -> {dedup_stats['post_url_dedup_rows']} post-URL-dedup rows")
    print(
        f"Author-pair groups: {dedup_stats['unique_author_pair_groups']} "
        f"({dedup_stats['unique_author_clusters']} unique authors; "
        f"{dedup_stats['extra_rows_downweighted_by_author_pair_cap']} extra quotes capped)"
    )
    print(
        f"Primary fit (lambda={PRIMARY_LAMBDA}): grad_inf={prim['ridge_fit']['grad_inf_norm']:.2e}, "
        f"beta_sum={prim['ridge_fit']['beta_sum']:.2e}, R2={prim['ridge_fit']['mcfadden_r2']:.4f}, "
        f"Brier={prim['calibration']['brier_score']:.4f}"
    )
    unp = prim["unpenalized_fit"]
    print(
        f"Unpenalized MLE (lambda=0): finite={unp['mle_finite']}, "
        f"strongly_connected={unp['connectivity']['strongly_connected']}"
        + (f", grad_inf={unp['grad_inf_norm']:.2e}" if unp["mle_finite"] else "")
    )
    print("\nPrimary Leaderboard (Author-Clustered Bootstrap 95% CI):")
    for row in prim["leaderboard"]:
        delta_uo = results["sensitivity"]["regime_deltas"][row["model_id"]]["delta_unweighted_vs_organic"]
        delta_hn = results["sensitivity"]["regime_deltas"][row["model_id"]]["delta_hn_vs_primary"]
        print(
            f"  #{row['rank'] or '-':>2} {row['model_label']:<28} "
            f"Elo={row['elo']:6.1f} [{row['elo_ci_low']:6.1f}, {row['elo_ci_high']:6.1f}]  "
            f"beta={row['beta']:+.3f}  P(#1)={100*row['prob_rank_1']:5.1f}%  "
            f"n={row['raw_quotes_n']:3d} ({row['unique_authors_n']:3d} auth)  "
            f"Δ(HN-Prim)={delta_hn:+5.1f}  Δ(Unw-Org)={delta_uo:+5.1f}"
        )
    hret = results["hn_signal_retention"]
    oos_hr = hret["out_of_sample"]["hn_predicting_reddit"]
    oos_rh = hret["out_of_sample"]["reddit_predicting_hn"]
    print(
        f"\nHN-Only Signal Retention (HN n={hret['hn_only_sample_counts']['active_raw_rows']}, "
        f"{hret['hn_only_sample_counts']['active_unique_authors']} auth; "
        f"Reddit n={hret['reddit_only_sample_counts']['active_raw_rows']}, "
        f"{hret['reddit_only_sample_counts']['active_unique_authors']} auth):"
    )
    print(
        f"  r(HN, Primary)={hret['pearson_r_vs_primary']:.3f} (rho={hret['spearman_rho_vs_primary']:.3f}), "
        f"r(HN, Organic)={hret['pearson_r_vs_organic']:.3f}, r(HN, Reddit)={hret['pearson_r_hn_vs_reddit']:.3f}"
    )
    print(
        f"  Median 95% CI width: HN={hret['median_ci_width_hn_only']:.1f} Elo vs Primary={hret['median_ci_width_primary']:.1f} Elo "
        f"({hret['median_ci_width_ratio_hn_over_primary']:.2f}x)"
    )
    print(
        f"  OOS HN->Reddit: acc={100*oos_hr['oos_accuracy']:.1f}% (Brier={oos_hr['oos_brier']:.4f}) "
        f"vs Reddit in-sample acc={100*oos_hr['reddit_in_sample_accuracy']:.1f}% (Brier={oos_hr['reddit_in_sample_brier']:.4f})"
    )
    print(
        f"  OOS Reddit->HN: acc={100*oos_rh['oos_accuracy']:.1f}% (Brier={oos_rh['oos_brier']:.4f}) "
        f"vs HN in-sample acc={100*oos_rh['hn_in_sample_accuracy']:.1f}% (Brier={oos_rh['hn_in_sample_brier']:.4f})"
    )
    prum = results["pricing_rum"]
    s1 = prum["step1_pure_quality"]
    s2 = prum["step2_friction_elasticities"]
    ds_rum = prum["driver_stats"]
    print(
        f"\nTwo-Step 3-Factor RUM (pure={ds_rum['pure_untimed_count']}, friction={ds_rum['friction_count']}, "
        f"C_bar={100*ds_rum['empirical_cost_weight_mean']:.1f}%, L_bar={100*ds_rum['empirical_latency_weight_mean']:.1f}%):"
    )
    print(
        f"  Step 1 (λ={s1['lambda']}): grad_inf={s1['grad_inf_norm']:.2e}, monotonic 3/3 labs={s1['within_lab_monotonicity']['all_three_labs']} "
        f"({s1['within_lab_monotonicity']})"
    )
    print(
        f"  Step 2: gamma_cost={s2['gamma_cost']:+.4f} [{s2['gamma_cost_ci_low']:+.4f}, {s2['gamma_cost_ci_high']:+.4f}] "
        f"(-{abs(s2['elo_per_2x_cost']):.1f} Elo/2x cost), "
        f"gamma_lat={s2['gamma_lat']:+.4f} [{s2['gamma_lat_ci_low']:+.4f}, {s2['gamma_lat_ci_high']:+.4f}] "
        f"(-{abs(s2['elo_per_2x_latency']):.1f} Elo/2x wait), "
        f"LR chi2(2)={s2['lr_chi2_2df']:.2f} (p={s2['lr_p_value_2df']:.2e})"
    )
    print("\nWritten outputs:")
    for k, p in written.items():
        if k == "html_paths":
            for hp in p:
                print(f"  html: {hp}")
        elif k != "html":
            print(f"  {k}: {p}")


if __name__ == "__main__":
    main()
