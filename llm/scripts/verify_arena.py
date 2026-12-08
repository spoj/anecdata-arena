#!/usr/bin/env python3
"""Independent verifier for the LLM Anecdata Arena.

Audits Stage 1 (harvester schema, launch-date gates, disambiguation, influencer
tiering, and verbatim provenance against raw evidence archives) and Stage 2
(independent Bradley-Terry Newton-Raphson MLE across all 6 regimes at lambda=0.02
and exact lambda=0.0, domain sub-fits, sensitivity slices, HN-only signal
retention & cross-platform out-of-sample generalization, Two-Step 3-Factor
Quality/Cost/Latency RUM, HTML/JS numerical parity via Node, CSV/JSON/README
tie-outs, and repository portability hygiene).

Run from repository root:
    uv run --with numpy --with scipy python llm/scripts/verify_arena.py
    uv run --with numpy --with scipy python llm/scripts/verify_arena.py --stage1
    uv run --with numpy --with scipy python llm/scripts/verify_arena.py --stage2
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import math
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from scipy.optimize import minimize
from scipy.stats import chi2, pearsonr, spearmanr

LLM_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = LLM_ROOT.parent
DATA_DIR = LLM_ROOT / "data"
EVIDENCE_DIR = LLM_ROOT / "evidence"
OUTPUTS_DIR = LLM_ROOT / "outputs"
DOCS_DIR = REPO_ROOT / "docs"
AUDIT_REPORT_PATH = OUTPUTS_DIR / "audit_report.json"


def rel_posix(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
    except ValueError:
        return path.name


CANONICAL_MODELS = [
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
MODEL_SET = set(CANONICAL_MODELS)
MODEL_INDEX = {m: i for i, m in enumerate(CANONICAL_MODELS)}

MODEL_LAUNCH_DATES = {
    "claude-opus-5.5": datetime(2026, 9, 22, 0, 0, 0, tzinfo=timezone.utc),
    "gpt-6-luna": datetime(2026, 9, 22, 0, 0, 0, tzinfo=timezone.utc),
    "claude-sonnet-5.5": datetime(2026, 9, 28, 0, 0, 0, tzinfo=timezone.utc),
    "deepseek-v4.1-flash-1017": datetime(2026, 10, 17, 0, 0, 0, tzinfo=timezone.utc),
    "gemini-4-carbon": datetime(2026, 10, 28, 0, 0, 0, tzinfo=timezone.utc),
    "claude-fable-5.2": datetime(2026, 11, 9, 0, 0, 0, tzinfo=timezone.utc),
    "gemini-4-hydrogen": datetime(2026, 11, 12, 0, 0, 0, tzinfo=timezone.utc),
    "gpt-6.2-astra": datetime(2026, 11, 17, 0, 0, 0, tzinfo=timezone.utc),
    "gpt-6.2-sol": datetime(2026, 11, 17, 0, 0, 0, tzinfo=timezone.utc),
    "gemini-4-neon": datetime(2026, 11, 18, 0, 0, 0, tzinfo=timezone.utc),
}

MODEL_SERVING_SPECS = {
    "gemini-4-neon": {"list_out": 15.00, "promo_out": 15.00, "verbosity": 1.05, "tps": 108.0},
    "gemini-4-carbon": {"list_out": 20.00, "promo_out": 10.00, "verbosity": 1.70, "tps": 38.0},
    "gemini-4-hydrogen": {"list_out": 7.50, "promo_out": 7.50, "verbosity": 0.90, "tps": 150.0},
    "claude-fable-5.2": {"list_out": 40.00, "promo_out": 40.00, "verbosity": 1.85, "tps": 95.0},
    "claude-opus-5.5": {"list_out": 20.00, "promo_out": 20.00, "verbosity": 1.20, "tps": 83.0},
    "claude-sonnet-5.5": {"list_out": 10.00, "promo_out": 10.00, "verbosity": 1.00, "tps": 107.0},
    "gpt-6.2-astra": {"list_out": 40.00, "promo_out": 40.00, "verbosity": 1.55, "tps": 44.0},
    "gpt-6.2-sol": {"list_out": 10.00, "promo_out": 10.00, "verbosity": 1.15, "tps": 60.0},
    "gpt-6-luna": {"list_out": 0.50, "promo_out": 0.50, "verbosity": 0.95, "tps": 92.0},
    "deepseek-v4.1-flash-1017": {"list_out": 1.20, "promo_out": 1.20, "verbosity": 1.00, "tps": 137.0},
}

COST_DRIVER_KW = [
    "price", "cost", "$", "cheap", "expensive", "quota", "bill", "worth", "afford",
    "budget", "limit", "burn", "pricing", "rate limit", "pricey", "free", "usage",
    "subscription", "max plan", "pro plan", "ultra", "credits", "waste", "overkill",
    "value", "economical", "bang for", "pay", "paid", "dollar", "cent",
]
SPEED_DRIVER_KW = [
    "fast", "faster", "fastest", "slow", "slower", "slowest", "speed", "latency",
    "quick", "snappy", "wait", "waiting", "minutes", "seconds", "sluggish", "tok/s",
    "tps", "throughput", "forever", "stall", "stalls", "stalling", "hangs",
    "unusable", "horrible to use",
]
DAILY_DRIVER_KW = [
    "daily", "driver", "default", "switched to", "moved to", "main model",
    "go-to", "everyday", "workhorse",
]

ALLOWED_OUTCOMES = {0.0, 0.5, 1.0}
ALLOWED_STRENGTHS = {"strong_win", "slight_win", "split_tie"}
ALLOWED_DOMAINS = {
    "overall",
    "coding",
    "reasoning_architecture",
    "speed_value",
    "writing_general",
}
ALLOWED_TIERS = {"organic_forum", "indie_low_follow", "influencer_or_media"}
ALLOWED_WEB_PLATFORMS = {
    "cursor_forum",
    "openai_forum",
    "google_forum",
    "github",
    "indie_blog",
    "x_low_follow",
    "x_influencer",
    "youtube_influencer",
    "media_blog",
}
TIER_DEFAULT_WEIGHT = {
    "organic_forum": 1.0,
    "indie_low_follow": 0.85,
    "influencer_or_media": 0.20,
}
PLATFORM_EXPECTED_TIER = {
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

REGIME_SPECS: dict[str, dict[str, Any]] = {
    "primary_downweighted": {
        "weights": {"organic_forum": 1.0, "indie_low_follow": 0.85, "influencer_or_media": 0.20},
        "platform_filter": None,
    },
    "organic_only": {
        "weights": {"organic_forum": 1.0, "indie_low_follow": 0.0, "influencer_or_media": 0.0},
        "platform_filter": None,
    },
    "organic_plus_indie": {
        "weights": {"organic_forum": 1.0, "indie_low_follow": 0.85, "influencer_or_media": 0.0},
        "platform_filter": None,
    },
    "unweighted_all": {
        "weights": {"organic_forum": 1.0, "indie_low_follow": 1.0, "influencer_or_media": 1.0},
        "platform_filter": None,
    },
    "hn_only": {
        "weights": {"organic_forum": 1.0, "indie_low_follow": 0.0, "influencer_or_media": 0.0},
        "platform_filter": "hn",
    },
    "reddit_only": {
        "weights": {"organic_forum": 1.0, "indie_low_follow": 0.0, "influencer_or_media": 0.0},
        "platform_filter": "reddit",
    },
}

REQUIRED_FIELDS = [
    "pair_id",
    "platform",
    "source_tier",
    "is_influencer",
    "influencer_reason",
    "weight_default",
    "url",
    "author",
    "author_meta",
    "created_at",
    "model_a",
    "model_b",
    "outcome",
    "strength",
    "task_domain",
    "quote",
    "notes",
]

DISAMBIGUATION_RED_FLAGS = {
    "gpt-6.2-astra": [
        r"\bastra\s+linux\b",
        r"\bopel\s+astra\b",
        r"\bvauxhall\s+astra\b",
        r"\bastrazeneca\b",
        r"\bdatastax\b",
        r"\bastradb\b",
        r"\bastra\s+db\b",
        r"\bastra\s+theme\b",
        r"\bwordpress\b",
        r"\brocket\b",
    ],
    "gpt-6.2-sol": [
        r"\bsolana\b",
        r"\$sol\b",
        r"\bsol/usd\b",
        r"\bshit\s+out\s+of\s+luck\b",
        r"\bout\s+of\s+luck\b",
        r"\bsolaris\b",
        r"\bsolidity\b",
        r"\bsolstice\b",
        r"\bel\s+sol\b",
        r"\bdel\s+sol\b",
    ],
    "claude-opus-5.5": [
        r"\bopus\s+4(?:\.[0-9]+)?\b",
        r"\bopus\s+5\.0\b",
        r"\bopus\s+3(?:\.[0-9]+)?\b",
    ],
    "claude-fable-5.2": [
        r"\bfable\s+5\.1\b",
        r"\bfable\s+5\.0\b",
        r"\bfable\s+4\b",
    ],
    "gemini-4-neon": [
        r"\bneon\s+db\b",
        r"\bneon\.tech\b",
        r"\bpostgres\b",
        r"\bdodge\s+neon\b",
        r"\bneon\s+sign\b",
    ],
    "gemini-4-carbon": [
        r"\bcarbon[\-\s]+lang(?:uage)?\b",
        r"\bcarbon\s+programming\b",
        r"\bcarbon\s+emissions?\b",
        r"\bcarbon\s+footprint\b",
        r"\bcarbon\s+offset\b",
        r"\bcarbon\s+capture\b",
        r"\bcarbon\s+fiber\b",
        r"\bcarbon\s+black\b",
        r"\bcarbon\s+design\b",
        r"\bcarbon\s+copy\b",
        r"\bthinkpad\s+x1\s+carbon\b",
    ],
    "gemini-4-hydrogen": [
        r"\bhydrogen\s+(?:fuel|energy|car|cars|vehicle|battery|powered|gas|atom|bond|peroxide|sulfide|bomb)\b",
        r"\bfuel\s+cell\b",
        r"\belectrolysis\b",
        r"\bgreen\s+hydrogen\b",
        r"\bshopify\b",
        r"\bhydrogenos\b",
        r"\boneplus\b",
        r"\bdrum\s+machine\b",
    ],
    "claude-sonnet-5.5": [
        r"\bsonnet\s+3(?:\.[0-9]+)?\b",
        r"\bsonnet\s+4(?:\.[0-9]+)?\b",
        r"\bsonnet\s+5\.0\b",
        r"\bshakespeare\b",
        r"\biambic\b",
        r"\bpentameter\b",
        r"\bpoem\b",
    ],
    "gpt-6-luna": [
        r"\b5\.6\s*luna\b",
        r"\bluna\s*5\.6\b",
        r"\bgpt-?5\.6\s+luna\b",
        r"\bterra\s+luna\b",
        r"\bterraluna\b",
        r"\bdo\s+kwon\b",
        r"\$luna\b",
        r"\bluna/usd\b",
        r"\bamazon\s+luna\b",
        r"\blunar\s+eclipse\b",
    ],
    "deepseek-v4.1-flash-1017": [
        r"\bdeepseek[\s\-]*v?3(?:\.[0-9]+)?\b",
        r"\bdeepseek[\s\-]*r1\b",
    ],
}

ELO_SCALE = 400.0 / math.log(10.0)
MIN_DATE = datetime(2026, 9, 22, 0, 0, 0, tzinfo=timezone.utc)
MAX_DATE = datetime(2026, 12, 10, 23, 59, 59, tzinfo=timezone.utc)


def normalize_ws(text: str) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("\u2018", "'").replace("\u2019", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    text = text.replace("\u2013", "-").replace("\u2014", "-")
    return re.sub(r"\s+", " ", text).strip()


def parse_iso_dt(val: Any) -> datetime | None:
    if not isinstance(val, str) or not val.strip():
        return None
    s = val.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        s = s + "T00:00:00+00:00"
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def load_jsonl(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    if not path.exists():
        return records, [f"File not found: {rel_posix(path)}"]
    with path.open("r", encoding="utf-8") as f:
        for lineno, line in enumerate(f, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                obj = json.loads(stripped)
                if not isinstance(obj, dict):
                    errors.append(f"{path.name}:{lineno} is not a JSON object")
                else:
                    obj["_lineno"] = lineno
                    records.append(obj)
            except json.JSONDecodeError as exc:
                errors.append(f"{path.name}:{lineno} invalid JSON: {exc}")
    return records, errors


def collect_strings(obj: Any, out: list[str]) -> None:
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            collect_strings(v, out)
    elif isinstance(obj, list):
        for item in obj:
            collect_strings(item, out)


def build_evidence_corpus(raw_path: Path) -> dict[str, Any]:
    raw_records, parse_errors = load_jsonl(raw_path)
    raw_blobs: list[str] = []
    norm_blobs: list[str] = []
    for rec in raw_records:
        parts: list[str] = []
        collect_strings(rec, parts)
        joined_raw = "\n".join(parts)
        raw_blobs.append(joined_raw)
        norm_blobs.append(normalize_ws(joined_raw).lower())
    return {
        "exists": raw_path.exists(),
        "count": len(raw_records),
        "parse_errors": parse_errors,
        "raw_joined": "\n<<<REC>>>\n".join(raw_blobs),
        "norm_joined": "\n<<<REC>>>\n".join(norm_blobs),
    }


def check_quote_provenance(quote: str, corpus: dict[str, Any]) -> str:
    if not corpus["exists"] or corpus["count"] == 0:
        return "no_evidence_file"
    if not quote:
        return "empty_quote"
    if quote in corpus["raw_joined"]:
        return "exact_raw"
    if quote in html.unescape(corpus["raw_joined"]):
        return "exact_unescaped"
    norm_q = normalize_ws(quote).lower()
    if norm_q and norm_q in corpus["norm_joined"]:
        return "normalized_match"
    if "..." in quote or "\u2026" in quote:
        segs = [normalize_ws(s).lower() for s in re.split(r"\.\.\.|\u2026", quote) if len(normalize_ws(s)) >= 12]
        if segs and all(seg in corpus["norm_joined"] for seg in segs):
            return "ellipsis_segments_match"
    return "NOT_FOUND"


def audit_source(source: str) -> dict[str, Any]:
    pairs_path = DATA_DIR / f"pairs_{source}.jsonl"
    raw_path = EVIDENCE_DIR / f"{source}_raw.jsonl"
    result: dict[str, Any] = {
        "source": source,
        "pairs_path": rel_posix(pairs_path),
        "raw_path": rel_posix(raw_path),
        "exists": pairs_path.exists(),
        "raw_exists": raw_path.exists(),
        "pair_count": 0,
        "raw_count": 0,
        "unique_authors": 0,
        "schema_errors": [],
        "date_errors": [],
        "tier_errors": [],
        "provenance_errors": [],
        "provenance_breakdown": {},
        "disambiguation_flags": [],
        "duplicate_pair_ids": [],
        "model_counts": {},
        "unordered_pair_counts": {},
        "platform_counts": {},
        "tier_counts": {},
        "domain_counts": {},
        "outcome_counts": {},
    }
    if not pairs_path.exists():
        result["schema_errors"].append(f"Missing pairs file: {rel_posix(pairs_path)}")
        return result

    pairs, parse_errors = load_jsonl(pairs_path)
    result["schema_errors"].extend(parse_errors)
    result["pair_count"] = len(pairs)

    corpus = build_evidence_corpus(raw_path)
    result["raw_count"] = corpus["count"]
    if corpus["parse_errors"]:
        result["provenance_errors"].extend(corpus["parse_errors"][:20])

    seen_pair_ids: set[str] = set()
    authors: set[tuple[str, str]] = set()
    model_counts: Counter[str] = Counter()
    unordered_pair_counts: Counter[str] = Counter()
    platform_counts: Counter[str] = Counter()
    tier_counts: Counter[str] = Counter()
    domain_counts: Counter[str] = Counter()
    outcome_counts: Counter[str] = Counter()
    prov_counts: Counter[str] = Counter()

    for rec in pairs:
        pid = rec.get("pair_id", f"<line:{rec.get('_lineno')}>")
        if pid in seen_pair_ids:
            result["duplicate_pair_ids"].append(pid)
        seen_pair_ids.add(pid)

        for field in REQUIRED_FIELDS:
            if field not in rec:
                result["schema_errors"].append(f"{pid}: missing field '{field}'")

        ma, mb = rec.get("model_a"), rec.get("model_b")
        if ma not in MODEL_SET:
            result["schema_errors"].append(f"{pid}: invalid model_a={ma!r}")
        if mb not in MODEL_SET:
            result["schema_errors"].append(f"{pid}: invalid model_b={mb!r}")
        if ma == mb:
            result["schema_errors"].append(f"{pid}: model_a == model_b ({ma!r})")
        if ma in MODEL_SET and mb in MODEL_SET and ma != mb:
            model_counts[ma] += 1
            model_counts[mb] += 1
            unordered_pair_counts[" vs ".join(sorted([ma, mb]))] += 1

        outcome = rec.get("outcome")
        if not isinstance(outcome, (int, float)) or isinstance(outcome, bool) or float(outcome) not in ALLOWED_OUTCOMES:
            result["schema_errors"].append(f"{pid}: invalid outcome={outcome!r}")
        else:
            outcome_counts[str(float(outcome))] += 1

        strength = rec.get("strength")
        if strength not in ALLOWED_STRENGTHS:
            result["schema_errors"].append(f"{pid}: invalid strength={strength!r}")
        elif isinstance(outcome, (int, float)) and not isinstance(outcome, bool):
            if float(outcome) == 0.5 and strength != "split_tie":
                result["schema_errors"].append(f"{pid}: outcome=0.5 but strength={strength!r}")
            if float(outcome) in (0.0, 1.0) and strength == "split_tie":
                result["schema_errors"].append(f"{pid}: outcome={outcome} but strength='split_tie'")

        domain = rec.get("task_domain")
        if domain not in ALLOWED_DOMAINS:
            result["schema_errors"].append(f"{pid}: invalid task_domain={domain!r}")
        else:
            domain_counts[domain] += 1

        url = rec.get("url")
        if not isinstance(url, str) or not (url.startswith("http://") or url.startswith("https://")):
            result["schema_errors"].append(f"{pid}: invalid/empty url={url!r}")

        author = rec.get("author")
        if not isinstance(author, str) or not author.strip():
            result["schema_errors"].append(f"{pid}: empty author")
        else:
            authors.add((str(rec.get("platform", "")), author.strip().lower()))

        quote = rec.get("quote")
        if not isinstance(quote, str) or not quote.strip():
            result["schema_errors"].append(f"{pid}: empty quote")
        elif len(quote) > 500:
            result["schema_errors"].append(f"{pid}: quote length {len(quote)} > 500 chars")

        dt = parse_iso_dt(rec.get("created_at"))
        if dt is None:
            result["date_errors"].append(f"{pid}: unparseable created_at={rec.get('created_at')!r}")
        elif dt < MIN_DATE:
            result["date_errors"].append(f"{pid}: created_at {rec.get('created_at')} < 2026-09-22")
        elif dt > MAX_DATE:
            result["date_errors"].append(f"{pid}: created_at {rec.get('created_at')} > 2026-12-10")
        elif ma in MODEL_LAUNCH_DATES and mb in MODEL_LAUNCH_DATES:
            pair_floor = max(MODEL_LAUNCH_DATES[ma], MODEL_LAUNCH_DATES[mb])
            if dt < pair_floor:
                result["date_errors"].append(
                    f"{pid}: created_at {rec.get('created_at')} < pair launch gate {pair_floor.date()} ({ma} vs {mb})"
                )

        platform = rec.get("platform")
        tier = rec.get("source_tier")
        is_inf = rec.get("is_influencer")
        w_def = rec.get("weight_default")
        inf_reason = rec.get("influencer_reason")
        platform_counts[str(platform)] += 1
        tier_counts[str(tier)] += 1

        if source == "hn" and platform != "hn":
            result["tier_errors"].append(f"{pid}: hn file has platform={platform!r}")
        elif source == "reddit" and platform != "reddit":
            result["tier_errors"].append(f"{pid}: reddit file has platform={platform!r}")
        elif source == "web" and platform not in ALLOWED_WEB_PLATFORMS:
            result["tier_errors"].append(f"{pid}: web file has unexpected platform={platform!r}")

        if tier not in ALLOWED_TIERS:
            result["tier_errors"].append(f"{pid}: invalid source_tier={tier!r}")
        else:
            exp_tier = PLATFORM_EXPECTED_TIER.get(platform)
            if exp_tier and tier != exp_tier:
                result["tier_errors"].append(f"{pid}: platform={platform!r} expects tier={exp_tier!r} got {tier!r}")
            exp_inf = tier == "influencer_or_media"
            if is_inf is not exp_inf:
                result["tier_errors"].append(f"{pid}: tier={tier!r} expects is_influencer={exp_inf} got {is_inf!r}")
            exp_w = TIER_DEFAULT_WEIGHT[tier]
            if not isinstance(w_def, (int, float)) or abs(float(w_def) - exp_w) > 1e-9:
                result["tier_errors"].append(f"{pid}: tier={tier!r} expects weight_default={exp_w} got {w_def!r}")
            if exp_inf and (not isinstance(inf_reason, str) or not inf_reason.strip()):
                result["tier_errors"].append(f"{pid}: influencer missing influencer_reason")

        prov = check_quote_provenance(quote if isinstance(quote, str) else "", corpus)
        prov_counts[prov] += 1
        if prov in ("NOT_FOUND", "no_evidence_file", "empty_quote"):
            result["provenance_errors"].append(f"{pid}: quote provenance={prov} | quote={(quote or '')[:120]!r}")

        combined_text = f"{quote or ''} {rec.get('notes') or ''} {url or ''}".lower()
        for m in (ma, mb):
            if m in DISAMBIGUATION_RED_FLAGS:
                for pat in DISAMBIGUATION_RED_FLAGS[m]:
                    if re.search(pat, combined_text):
                        result["disambiguation_flags"].append(f"{pid}: model={m} matched red-flag /{pat}/")
        if "gemini-4-carbon" in (ma, mb):
            q_low = (quote or "").lower()
            if re.search(r"\bargon\b", q_low) and not re.search(r"\bcarbon\b", q_low):
                result["disambiguation_flags"].append(f"{pid}: gemini-4-carbon quote mentions 'argon' without 'carbon'")
        if "deepseek-v4.1-flash-1017" in (ma, mb):
            qn_low = f"{quote or ''} {rec.get('notes') or ''}".lower()
            if not re.search(r"\bflash\b|1017", qn_low):
                result["disambiguation_flags"].append(f"{pid}: deepseek-v4.1-flash-1017 lacks 'flash'/'1017'")

    result["unique_authors"] = len(authors)
    result["model_counts"] = dict(sorted(model_counts.items()))
    result["unordered_pair_counts"] = dict(sorted(unordered_pair_counts.items()))
    result["platform_counts"] = dict(sorted(platform_counts.items()))
    result["tier_counts"] = dict(sorted(tier_counts.items()))
    result["domain_counts"] = dict(sorted(domain_counts.items()))
    result["outcome_counts"] = dict(sorted(outcome_counts.items()))
    result["provenance_breakdown"] = dict(sorted(prov_counts.items()))
    return result


# ---------------------------------------------------------------------------
# Independent Bradley-Terry & Two-Step 3-Factor RUM Solvers
# ---------------------------------------------------------------------------

def sigmoid(x: np.ndarray | float) -> np.ndarray | float:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -500.0, 500.0)))


def log_sigmoid(x: np.ndarray) -> np.ndarray:
    return -np.logaddexp(0.0, -x)


def bt_neg_loglik_grad_hess(
    beta: np.ndarray,
    idx_a: np.ndarray,
    idx_b: np.ndarray,
    y: np.ndarray,
    w: np.ndarray,
    lam: float,
) -> tuple[float, np.ndarray, np.ndarray]:
    n_models = len(beta)
    diff = beta[idx_a] - beta[idx_b]
    p = 1.0 / (1.0 + np.exp(-np.clip(diff, -500.0, 500.0)))
    nll = -np.sum(w * (y * log_sigmoid(diff) + (1.0 - y) * log_sigmoid(-diff))) + 0.5 * lam * float(np.dot(beta, beta))
    r = w * (p - y)
    grad = np.zeros(n_models, dtype=np.float64)
    np.add.at(grad, idx_a, r)
    np.add.at(grad, idx_b, -r)
    grad += lam * beta
    c = w * p * (1.0 - p)
    hess = np.zeros((n_models, n_models), dtype=np.float64)
    np.add.at(hess, (idx_a, idx_a), c)
    np.add.at(hess, (idx_b, idx_b), c)
    np.add.at(hess, (idx_a, idx_b), -c)
    np.add.at(hess, (idx_b, idx_a), -c)
    hess += lam * np.eye(n_models)
    return float(nll), grad, hess


def check_strong_connectivity(
    idx_a: np.ndarray, idx_b: np.ndarray, y: np.ndarray, w: np.ndarray, n_models: int = len(CANONICAL_MODELS)
) -> dict[str, Any]:
    undir: dict[int, set[int]] = defaultdict(set)
    wins_from: dict[int, set[int]] = defaultdict(set)
    win_totals = np.zeros(n_models)
    loss_totals = np.zeros(n_models)
    vote_totals = np.zeros(n_models)

    for a, b, yi, wi in zip(idx_a, idx_b, y, w):
        if wi <= 0:
            continue
        a, b = int(a), int(b)
        undir[a].add(b)
        undir[b].add(a)
        vote_totals[a] += wi
        vote_totals[b] += wi
        win_totals[a] += wi * yi
        loss_totals[a] += wi * (1.0 - yi)
        win_totals[b] += wi * (1.0 - yi)
        loss_totals[b] += wi * yi
        if yi > 0:
            wins_from[a].add(b)
        if yi < 1:
            wins_from[b].add(a)

    active = [i for i in range(n_models) if vote_totals[i] > 0]

    def reachable(graph: dict[int, set[int]], start: int) -> set[int]:
        seen = {start}
        stack = [start]
        while stack:
            u = stack.pop()
            for v in graph[u]:
                if v not in seen:
                    seen.add(v)
                    stack.append(v)
        return seen

    undirected_connected = False
    strongly_connected = False
    if len(active) == n_models:
        undirected_connected = len(reachable(undir, 0)) == n_models
        strongly_connected = all(len(reachable(wins_from, i)) == n_models for i in range(n_models))

    return {
        "active_models": len(active),
        "missing_models": [CANONICAL_MODELS[i] for i in range(n_models) if vote_totals[i] == 0],
        "undirected_connected": undirected_connected,
        "strongly_connected": strongly_connected,
        "zero_win_models": [CANONICAL_MODELS[i] for i in range(n_models) if vote_totals[i] > 0 and win_totals[i] == 0],
        "zero_loss_models": [CANONICAL_MODELS[i] for i in range(n_models) if vote_totals[i] > 0 and loss_totals[i] == 0],
    }


def solve_bt(pairs: list[dict[str, Any]], weights: np.ndarray, lam: float) -> dict[str, Any]:
    n = len(CANONICAL_MODELS)
    mask = weights > 0
    if not np.any(mask):
        return {"status": "empty", "beta": {m: 0.0 for m in CANONICAL_MODELS}, "elo": {m: 1500.0 for m in CANONICAL_MODELS}}

    idx_a = np.array([MODEL_INDEX[p["model_a"]] for p, m in zip(pairs, mask) if m], dtype=np.int64)
    idx_b = np.array([MODEL_INDEX[p["model_b"]] for p, m in zip(pairs, mask) if m], dtype=np.int64)
    y = np.array([float(p["outcome"]) for p, m in zip(pairs, mask) if m], dtype=np.float64)
    w = weights[mask].astype(np.float64)
    conn = check_strong_connectivity(idx_a, idx_b, y, w, n)

    if lam == 0.0 and not conn["strongly_connected"]:
        return {
            "status": "non_finite_unpenalized_mle_not_strongly_connected",
            "connectivity": conn,
            "effective_votes": float(np.sum(w)),
            "raw_rows_used": int(len(w)),
        }

    beta = np.zeros(n, dtype=np.float64)
    for _ in range(100):
        nll, grad, hess = bt_neg_loglik_grad_hess(beta, idx_a, idx_b, y, w, lam)
        if np.max(np.abs(grad)) < 1e-13:
            break
        kkt = np.zeros((n + 1, n + 1), dtype=np.float64)
        kkt[:n, :n] = hess
        kkt[:n, n] = 1.0
        kkt[n, :n] = 1.0
        rhs = np.zeros(n + 1, dtype=np.float64)
        rhs[:n] = grad
        rhs[n] = float(np.sum(beta))
        try:
            step = -np.linalg.solve(kkt, rhs)[:n]
        except np.linalg.LinAlgError:
            step = -np.linalg.lstsq(kkt, rhs, rcond=None)[0][:n]
        alpha = 1.0
        while alpha > 1e-12:
            cand = beta + alpha * step
            cand -= np.mean(cand)
            cand_nll, _, _ = bt_neg_loglik_grad_hess(cand, idx_a, idx_b, y, w, lam)
            if cand_nll <= nll + 1e-12:
                beta = cand
                break
            alpha *= 0.5
        else:
            break

    beta -= np.mean(beta)
    nll, grad, _ = bt_neg_loglik_grad_hess(beta, idx_a, idx_b, y, w, lam)
    res = minimize(
        lambda b: bt_neg_loglik_grad_hess(b, idx_a, idx_b, y, w, lam)[:2],
        np.zeros(n),
        jac=True,
        method="BFGS",
        options={"gtol": 1e-12, "maxiter": 500},
    )
    beta_bfgs = res.x - np.mean(res.x)
    elo = 1500.0 + ELO_SCALE * beta
    return {
        "status": "converged",
        "lam": lam,
        "connectivity": conn,
        "effective_votes": float(np.sum(w)),
        "raw_rows_used": int(len(w)),
        "nll": float(nll),
        "grad_inf_norm": float(np.max(np.abs(grad))),
        "sum_beta": float(np.sum(beta)),
        "newton_vs_bfgs_max_diff": float(np.max(np.abs(beta - beta_bfgs))),
        "beta": {m: float(beta[i]) for i, m in enumerate(CANONICAL_MODELS)},
        "elo": {m: float(elo[i]) for i, m in enumerate(CANONICAL_MODELS)},
    }


def compute_independent_dedup_weights(
    rows: list[dict[str, Any]],
    tier_weights: dict[str, float],
    platform_filter: str | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    groups: dict[tuple[str, str, str, str], list[int]] = defaultdict(list)
    for idx, r in enumerate(rows):
        plat = str(r.get("platform", "")).strip().lower()
        if platform_filter is not None and plat != platform_filter:
            continue
        auth = str(r.get("author", "")).strip().lower()
        pair = tuple(sorted([r["model_a"], r["model_b"]]))
        groups[(plat, auth, pair[0], pair[1])].append(idx)

    weights = np.zeros(len(rows), dtype=np.float64)
    active_groups = 0
    unique_authors_active: set[tuple[str, str]] = set()
    for (plat, auth, _, _), idxs in groups.items():
        active_idxs = [i for i in idxs if tier_weights.get(rows[i]["source_tier"], 0.0) > 0.0]
        if not active_idxs:
            continue
        active_groups += 1
        unique_authors_active.add((plat, auth))
        group_w = max(tier_weights.get(rows[i]["source_tier"], 0.0) for i in active_idxs)
        per_row = group_w / len(active_idxs)
        for i in active_idxs:
            weights[i] = per_row

    return weights, {
        "total_rows": len(rows),
        "active_rows": int(np.sum(weights > 0)),
        "author_pair_groups_all": len(groups),
        "author_pair_groups_active": active_groups,
        "unique_authors_active": len(unique_authors_active),
        "sum_weights": float(np.sum(weights)),
    }


def eval_oos_grouped(
    beta_map: dict[str, float],
    eval_rows: list[dict[str, Any]],
    tier_weights: dict[str, float],
) -> dict[str, float]:
    groups: dict[str, list[tuple[dict[str, Any], float]]] = defaultdict(list)
    for r in eval_rows:
        w = tier_weights.get(r["source_tier"], 0.0)
        if w <= 0:
            continue
        groups[r["dedup_group_id"]].append((r, w))
    brier_num = brier_den = acc_num = acc_den = 0.0
    for items in groups.values():
        w_g = max(w for _, w in items)
        m0, m1 = sorted([items[0][0]["model_a"], items[0][0]["model_b"]])
        ys = [float(r["outcome"]) if r["model_a"] == m0 else (1.0 - float(r["outcome"])) for r, _ in items]
        y_bar = sum(ys) / len(ys)
        p = float(sigmoid(beta_map[m0] - beta_map[m1]))
        brier_num += w_g * (p - y_bar) ** 2
        brier_den += w_g
        if abs(y_bar - 0.5) > 1e-9:
            hit = 1.0 if ((p > 0.5 and y_bar > 0.5) or (p < 0.5 and y_bar < 0.5)) else (0.5 if p == 0.5 else 0.0)
            acc_num += w_g * hit
            acc_den += w_g
    return {
        "accuracy": float(acc_num / acc_den) if acc_den > 0 else 0.0,
        "brier": float(brier_num / brier_den) if brier_den > 0 else 0.0,
        "non_tie_weight": float(acc_den),
    }


def classify_quote_driver(row: dict[str, Any]) -> dict[str, Any]:
    txt = f"{row.get('quote') or ''} {row.get('notes') or ''}".lower()
    dom = row.get("task_domain") or ""
    has_c = any(k in txt for k in COST_DRIVER_KW)
    has_s = any(k in txt for k in SPEED_DRIVER_KW)
    has_d = (dom == "overall") and any(k in txt for k in DAILY_DRIVER_KW)
    if dom == "speed_value":
        ck = 1.0 if (has_c or not has_s) else 0.25
        lk = 1.0 if (has_s or not has_c) else 0.25
    else:
        ck = 1.0 if has_c else (0.40 if has_d else 0.0)
        lk = 1.0 if has_s else (0.40 if has_d else 0.0)
    is_pure = ck == 0.0 and lk == 0.0
    if is_pure:
        cat = "pure_untimed_quality"
    elif ck == 0.40 and lk == 0.40:
        cat = "implicit_daily_workflow"
    elif ck > 0.0 and lk > 0.0:
        cat = "cost_and_latency"
    elif ck > 0.0:
        cat = "cost_quota"
    else:
        cat = "speed_latency"
    return {
        "cost_driver_w": ck,
        "latency_driver_w": lk,
        "is_pure_untimed_quality": is_pure,
        "driver_category": cat,
    }


def solve_bt_rum_3factor(
    pairs: list[dict[str, Any]],
    weights: np.ndarray,
    lam_step1: float = 0.05,
    lam_pooled: float = 0.02,
    use_carbon_promo: bool = True,
) -> dict[str, Any]:
    n = len(CANONICAL_MODELS)
    drivers = [classify_quote_driver(r) for r in pairs]
    pure_idx = [i for i, d in enumerate(drivers) if d["is_pure_untimed_quality"]]
    fric_idx = [i for i, d in enumerate(drivers) if not d["is_pure_untimed_quality"]]
    cat_counts = Counter(d["driver_category"] for d in drivers)

    pure_rows = [pairs[i] for i in pure_idx]
    w_pure = weights[pure_idx].astype(np.float64)
    step1_fit = solve_bt(pure_rows, w_pure, lam=lam_step1)
    alpha_pure = np.array([step1_fit["beta"][m] for m in CANONICAL_MODELS], dtype=np.float64)
    alpha_pure_elo = {m: float(1500.0 + ELO_SCALE * alpha_pure[i]) for i, m in enumerate(CANONICAL_MODELS)}

    mono = {
        "google_carbon_gt_neon_gt_hydrogen": bool(
            alpha_pure[MODEL_INDEX["gemini-4-carbon"]]
            > alpha_pure[MODEL_INDEX["gemini-4-neon"]]
            > alpha_pure[MODEL_INDEX["gemini-4-hydrogen"]]
        ),
        "anthropic_fable_gt_opus_gt_sonnet": bool(
            alpha_pure[MODEL_INDEX["claude-fable-5.2"]]
            > alpha_pure[MODEL_INDEX["claude-opus-5.5"]]
            > alpha_pure[MODEL_INDEX["claude-sonnet-5.5"]]
        ),
        "openai_astra_gt_sol_gt_luna": bool(
            alpha_pure[MODEL_INDEX["gpt-6.2-astra"]]
            > alpha_pure[MODEL_INDEX["gpt-6.2-sol"]]
            > alpha_pure[MODEL_INDEX["gpt-6-luna"]]
        ),
    }
    mono["all_labs_strictly_monotonic"] = all(mono.values())

    all_ia = np.array([MODEL_INDEX[r["model_a"]] for r in pairs], dtype=np.int64)
    all_ib = np.array([MODEL_INDEX[r["model_b"]] for r in pairs], dtype=np.int64)
    all_y = np.array([float(r["outcome"]) for r in pairs], dtype=np.float64)
    all_c = np.array([d["cost_driver_w"] for d in drivers], dtype=np.float64)
    all_l = np.array([d["latency_driver_w"] for d in drivers], dtype=np.float64)

    d_log_cost = np.zeros(len(pairs), dtype=np.float64)
    d_log_lat = np.zeros(len(pairs), dtype=np.float64)
    carbon_promo_all_rows = 0
    carbon_promo_fric_rows = 0
    for k, r in enumerate(pairs):
        ma, mb = r["model_a"], r["model_b"]
        dt = str(r.get("created_at") or "")[:10]
        sa, sb = MODEL_SERVING_SPECS[ma], MODEL_SERVING_SPECS[mb]
        pa = sa["promo_out"] if (use_carbon_promo and ma == "gemini-4-carbon" and dt < "2026-12-01") else sa["list_out"]
        pb = sb["promo_out"] if (use_carbon_promo and mb == "gemini-4-carbon" and dt < "2026-12-01") else sb["list_out"]
        if use_carbon_promo and dt < "2026-12-01" and ("gemini-4-carbon" in (ma, mb)):
            carbon_promo_all_rows += 1
            if all_c[k] > 0 or all_l[k] > 0:
                carbon_promo_fric_rows += 1
        d_log_cost[k] = math.log((pa * sa["verbosity"]) / (pb * sb["verbosity"]))
        d_log_lat[k] = math.log((1000.0 * sa["verbosity"] / sa["tps"]) / (1000.0 * sb["verbosity"] / sb["tps"]))

    wf = weights[fric_idx].astype(np.float64)
    yf = all_y[fric_idx]
    daf = alpha_pure[all_ia[fric_idx]] - alpha_pure[all_ib[fric_idx]]
    xc = all_c[fric_idx] * d_log_cost[fric_idx]
    xl = all_l[fric_idx] * d_log_lat[fric_idx]

    def eval_step2(g_vec: np.ndarray) -> tuple[float, np.ndarray, np.ndarray]:
        eta = daf - g_vec[0] * xc - g_vec[1] * xl
        p = 1.0 / (1.0 + np.exp(-np.clip(eta, -500.0, 500.0)))
        nll = float(-np.sum(wf * (yf * log_sigmoid(eta) + (1.0 - yf) * log_sigmoid(-eta))))
        rv = wf * (p - yf)
        grad = np.array([-float(np.sum(rv * xc)), -float(np.sum(rv * xl))], dtype=np.float64)
        vv = wf * p * (1.0 - p)
        hess = np.array(
            [
                [float(np.sum(vv * xc * xc)), float(np.sum(vv * xc * xl))],
                [float(np.sum(vv * xc * xl)), float(np.sum(vv * xl * xl))],
            ],
            dtype=np.float64,
        )
        return nll, grad, hess

    g = np.zeros(2, dtype=np.float64)
    for _ in range(100):
        nll2, grad2, hess2 = eval_step2(g)
        if np.max(np.abs(grad2)) < 1e-13:
            break
        step = -np.linalg.solve(hess2, grad2)
        a_step = 1.0
        while a_step > 1e-12:
            cand = g + a_step * step
            cnll, _, _ = eval_step2(cand)
            if cnll <= nll2 + 1e-12:
                g = cand
                break
            a_step *= 0.5
        else:
            break
    nll2, grad2, _ = eval_step2(g)
    nll2_null, _, _ = eval_step2(np.zeros(2, dtype=np.float64))
    lr2 = max(0.0, 2.0 * (nll2_null - nll2))
    pval2 = float(chi2.sf(lr2, df=2))
    res_bfgs2 = minimize(lambda x: eval_step2(x)[:2], np.zeros(2), jac=True, method="BFGS", options={"gtol": 1e-12})

    gamma_cost = float(g[0])
    gamma_lat = float(g[1])
    c_bar = float(np.sum(weights * all_c) / np.sum(weights))
    l_bar = float(np.sum(weights * all_l) / np.sum(weights))

    # 1-Step 12-parameter pooled MLE diagnostic
    xc_all = all_c * d_log_cost
    xl_all = all_l * d_log_lat

    def eval_pooled12(theta: np.ndarray) -> tuple[float, float, np.ndarray, np.ndarray]:
        a = theta[:n]
        gc, gl = float(theta[n]), float(theta[n + 1])
        eta = (a[all_ia] - a[all_ib]) - gc * xc_all - gl * xl_all
        p = 1.0 / (1.0 + np.exp(-np.clip(eta, -500.0, 500.0)))
        dnll = float(-np.sum(weights * (all_y * log_sigmoid(eta) + (1.0 - all_y) * log_sigmoid(-eta))))
        pnll = dnll + 0.5 * lam_pooled * float(np.dot(a, a))
        rv = weights * (p - all_y)
        gr = np.zeros(n + 2, dtype=np.float64)
        np.add.at(gr[:n], all_ia, rv)
        np.add.at(gr[:n], all_ib, -rv)
        gr[:n] += lam_pooled * a
        gr[n] = -float(np.sum(rv * xc_all))
        gr[n + 1] = -float(np.sum(rv * xl_all))
        vv = weights * p * (1.0 - p)
        hs = np.zeros((n + 2, n + 2), dtype=np.float64)
        np.add.at(hs[:n, :n], (all_ia, all_ia), vv)
        np.add.at(hs[:n, :n], (all_ib, all_ib), vv)
        np.add.at(hs[:n, :n], (all_ia, all_ib), -vv)
        np.add.at(hs[:n, :n], (all_ib, all_ia), -vv)
        hs[:n, :n] += lam_pooled * np.eye(n)
        for col, xvec in ((n, xc_all), (n + 1, xl_all)):
            vx = -vv * xvec
            np.add.at(hs[:n, col], all_ia, vx)
            np.add.at(hs[:n, col], all_ib, -vx)
            hs[col, :n] = hs[:n, col]
        hs[n, n] = float(np.sum(vv * xc_all * xc_all))
        hs[n, n + 1] = float(np.sum(vv * xc_all * xl_all))
        hs[n + 1, n] = hs[n, n + 1]
        hs[n + 1, n + 1] = float(np.sum(vv * xl_all * xl_all))
        return dnll, pnll, gr, hs

    th12 = np.zeros(n + 2, dtype=np.float64)
    for _ in range(100):
        _, pnll12, gr12, hs12 = eval_pooled12(th12)
        if np.max(np.abs(gr12)) < 1e-13:
            break
        kkt = np.zeros((n + 3, n + 3), dtype=np.float64)
        kkt[: n + 2, : n + 2] = hs12
        kkt[:n, n + 2] = 1.0
        kkt[n + 2, :n] = 1.0
        rhs = np.zeros(n + 3, dtype=np.float64)
        rhs[: n + 2] = -gr12
        rhs[n + 2] = -float(np.sum(th12[:n]))
        st = np.linalg.solve(kkt, rhs)[: n + 2]
        al = 1.0
        while al > 1e-12:
            cd = th12 + al * st
            cd[:n] -= np.mean(cd[:n])
            _, cpnll, _, _ = eval_pooled12(cd)
            if cpnll <= pnll12 + 1e-12:
                th12 = cd
                break
            al *= 0.5
        else:
            break
    th12[:n] -= np.mean(th12[:n])
    _, _, gr12, _ = eval_pooled12(th12)

    # 10x10 50/50 Indifference List Output Price exact checks (untimed, interactive l_bar, full_lat 1.0)
    indiff_checks: dict[str, Any] = {}
    for label, s_lat_val in (
        ("structural_cost_aware_untimed", 0.0),
        ("structural_cost_aware_interactive", l_bar),
        ("structural_cost_aware_full_lat", 1.0),
    ):
        max_prob_err = 0.0
        table: dict[str, dict[str, float]] = {}
        for anc in CANONICAL_MODELS:
            j = MODEL_INDEX[anc]
            pj = MODEL_SERVING_SPECS[anc]["list_out"]
            vj = MODEL_SERVING_SPECS[anc]["verbosity"]
            latj = 1000.0 * vj / MODEL_SERVING_SPECS[anc]["tps"]
            uj = alpha_pure[j] - gamma_cost * math.log(pj * vj) - s_lat_val * gamma_lat * math.log(latj)
            row_map: dict[str, float] = {}
            for m in CANONICAL_MODELS:
                i = MODEL_INDEX[m]
                vi = MODEL_SERVING_SPECS[m]["verbosity"]
                lati = 1000.0 * vi / MODEL_SERVING_SPECS[m]["tps"]
                p_star = pj * (vj / vi) * math.exp(
                    ((alpha_pure[i] - alpha_pure[j]) - s_lat_val * gamma_lat * math.log(lati / latj)) / gamma_cost
                )
                ui = alpha_pure[i] - gamma_cost * math.log(p_star * vi) - s_lat_val * gamma_lat * math.log(lati)
                max_prob_err = max(max_prob_err, abs(float(sigmoid(ui - uj)) - 0.5))
                row_map[m] = float(p_star)
            table[anc] = row_map
        indiff_checks[label] = {
            "s_lat": float(s_lat_val),
            "max_50_50_prob_err": float(max_prob_err),
            "all_10x10": table,
        }

    # Free API + Interactive Patience (s_cost=0, s_lat=l_bar)
    raw_free_int = np.array(
        [
            alpha_pure[i] - l_bar * gamma_lat * math.log(1000.0 * MODEL_SERVING_SPECS[m]["verbosity"] / MODEL_SERVING_SPECS[m]["tps"])
            for i, m in enumerate(CANONICAL_MODELS)
        ],
        dtype=np.float64,
    )
    raw_free_int -= np.mean(raw_free_int)
    free_interactive_elo = {m: float(1500.0 + ELO_SCALE * raw_free_int[i]) for i, m in enumerate(CANONICAL_MODELS)}

    # Carbon 2.5x faster serving (38 -> 95 tok/s) at community market mix (s_cost=c_bar, s_lat=l_bar)
    raw_carbon_fast = np.array(
        [
            alpha_pure[i]
            - c_bar * gamma_cost * math.log(MODEL_SERVING_SPECS[m]["list_out"] * MODEL_SERVING_SPECS[m]["verbosity"])
            - l_bar
            * gamma_lat
            * math.log(
                1000.0
                * MODEL_SERVING_SPECS[m]["verbosity"]
                / (95.0 if m == "gemini-4-carbon" else MODEL_SERVING_SPECS[m]["tps"])
            )
            for i, m in enumerate(CANONICAL_MODELS)
        ],
        dtype=np.float64,
    )
    raw_carbon_fast -= np.mean(raw_carbon_fast)
    carbon_fast_market_elo = {m: float(1500.0 + ELO_SCALE * raw_carbon_fast[i]) for i, m in enumerate(CANONICAL_MODELS)}

    return {
        "driver_counts": {
            "pure_untimed_quality_rows": len(pure_idx),
            "friction_rows": len(fric_idx),
            "by_category": dict(cat_counts),
            "c_bar_weighted": c_bar,
            "l_bar_weighted": l_bar,
            "carbon_pre_dec1_promo_all_rows": carbon_promo_all_rows,
            "carbon_pre_dec1_promo_friction_rows": carbon_promo_fric_rows,
        },
        "step1_pure_quality": {
            "lam": lam_step1,
            "grad_inf_norm": step1_fit["grad_inf_norm"],
            "sum_alpha": step1_fit["sum_beta"],
            "newton_vs_bfgs_max_diff": step1_fit["newton_vs_bfgs_max_diff"],
            "alpha_pure": {m: float(alpha_pure[i]) for i, m in enumerate(CANONICAL_MODELS)},
            "alpha_pure_elo": alpha_pure_elo,
            "within_lab_monotonicity": mono,
        },
        "step2_friction_elasticities": {
            "gamma_cost": gamma_cost,
            "elo_per_2x_cost": float(ELO_SCALE * gamma_cost * math.log(2.0)),
            "gamma_lat": gamma_lat,
            "elo_per_2x_lat": float(ELO_SCALE * gamma_lat * math.log(2.0)),
            "grad_inf_norm": float(np.max(np.abs(grad2))),
            "newton_vs_bfgs_max_diff": float(np.max(np.abs(g - res_bfgs2.x))),
            "lr_chi2_df2": lr2,
            "lr_p_value_df2": pval2,
            "use_carbon_promo": use_carbon_promo,
        },
        "pooled_1step_12param": {
            "lam": lam_pooled,
            "gamma_cost": float(th12[n]),
            "gamma_lat": float(th12[n + 1]),
            "grad_inf_norm": float(np.max(np.abs(gr12))),
            "sum_alpha": float(np.sum(th12[:n])),
            "alpha_elo": {m: float(1500.0 + ELO_SCALE * th12[i]) for i, m in enumerate(CANONICAL_MODELS)},
        },
        "free_interactive_elo": free_interactive_elo,
        "carbon_fast_market_elo": carbon_fast_market_elo,
        "indifference_checks": indiff_checks,
    }


# ---------------------------------------------------------------------------
# Stage 2 Full Audit
# ---------------------------------------------------------------------------

def extract_model_metrics_from_regime_block(block: Any) -> dict[str, dict[str, float]]:
    found: dict[str, dict[str, float]] = {}
    if isinstance(block, dict):
        models_obj = block.get("models") or block.get("leaderboard") or block.get("scores")
        if isinstance(models_obj, list):
            for item in models_obj:
                if isinstance(item, dict):
                    mid = item.get("model") or item.get("model_id") or item.get("id")
                    if mid in MODEL_SET:
                        found[mid] = {
                            k: float(item[k])
                            for k in ("beta", "elo", "elo_score", "score", "log_worth")
                            if k in item and isinstance(item[k], (int, float))
                        }
    return found


def audit_stage2() -> dict[str, Any]:
    merged_path = DATA_DIR / "pairs_merged_deduped.jsonl"
    results_path = OUTPUTS_DIR / "arena_results.json"
    csv_path = OUTPUTS_DIR / "arena_leaderboard.csv"
    html_root_path = DOCS_DIR / "index.html"
    html_llm_path = DOCS_DIR / "llm" / "index.html"
    root_readme_path = REPO_ROOT / "README.md"
    llm_readme_path = LLM_ROOT / "README.md"

    report: dict[str, Any] = {
        "passed": True,
        "errors": [],
        "warnings": [],
        "dedup_audit": {},
        "bt_regimes": {},
        "bt_domains": {},
        "bt_sensitivity": {},
        "hn_signal_retention_audit": {},
        "pricing_rum_3factor_audit": {},
        "json_comparison": {},
        "csv_comparison": {},
        "html_audit": {},
        "readme_audit": {},
        "repo_hygiene_audit": {},
    }

    required_files = [
        merged_path,
        results_path,
        csv_path,
        html_root_path,
        html_llm_path,
        root_readme_path,
        llm_readme_path,
        REPO_ROOT / "LICENSE",
        REPO_ROOT / ".gitignore",
        DOCS_DIR / ".nojekyll",
    ]
    for p in required_files:
        if not p.exists():
            report["errors"].append(f"Missing required artifact: {rel_posix(p)}")
            report["passed"] = False

    if not merged_path.exists() or not results_path.exists():
        return report

    merged_rows, parse_errs = load_jsonl(merged_path)
    if parse_errs:
        report["errors"].extend(parse_errs)
        report["passed"] = False

    # Re-merge source files to verify dedup against source files
    raw_all: list[dict[str, Any]] = []
    for src in ("hn", "reddit", "web"):
        p = DATA_DIR / f"pairs_{src}.jsonl"
        if p.exists():
            r, _ = load_jsonl(p)
            raw_all.extend(r)

    seen_upd: set[tuple[str, str, str, str]] = set()
    seen_up: set[tuple[str, str, str]] = set()
    url_domain_deduped: list[dict[str, Any]] = []
    same_url_multi_domain = 0
    for r in raw_all:
        pair_sorted = tuple(sorted([r["model_a"], r["model_b"]]))
        u = str(r.get("url", "")).strip()
        dom = str(r.get("task_domain", "")).strip()
        k_up = (u, pair_sorted[0], pair_sorted[1])
        k_upd = (u, pair_sorted[0], pair_sorted[1], dom)
        if k_upd not in seen_upd:
            if k_up in seen_up:
                same_url_multi_domain += 1
            seen_up.add(k_up)
            seen_upd.add(k_upd)
            url_domain_deduped.append(r)

    report["dedup_audit"] = {
        "raw_total_across_3_harvesters": len(raw_all),
        "after_url_pair_domain_dedup": len(url_domain_deduped),
        "merged_file_rows": len(merged_rows),
        "url_pair_domain_collisions_removed": len(raw_all) - len(url_domain_deduped),
        "same_url_multi_domain_kept": same_url_multi_domain,
    }

    if merged_rows and "effective_vote_weight" in merged_rows[0]:
        ind_w_primary, group_stats = compute_independent_dedup_weights(
            merged_rows, REGIME_SPECS["primary_downweighted"]["weights"]
        )
        file_w = np.array([float(r["effective_vote_weight"]) for r in merged_rows], dtype=np.float64)
        max_w_diff = float(np.max(np.abs(ind_w_primary - file_w)))
        report["dedup_audit"]["primary_group_stats"] = group_stats
        report["dedup_audit"]["effective_vote_weight_max_diff"] = max_w_diff
        if max_w_diff > 1e-6:
            report["errors"].append(f"effective_vote_weight max diff={max_w_diff:.6g} > 1e-6")
            report["passed"] = False

    # 1. Fit all 6 regimes at lambda=0.02 and exact lambda=0.0
    for rname, rspec in REGIME_SPECS.items():
        w_vec, gstats = compute_independent_dedup_weights(
            merged_rows, rspec["weights"], platform_filter=rspec["platform_filter"]
        )
        fit_002 = solve_bt(merged_rows, w_vec, lam=0.02)
        fit_000 = solve_bt(merged_rows, w_vec, lam=0.0)
        report["bt_regimes"][rname] = {
            "group_stats": gstats,
            "lambda_0.02": fit_002,
            "lambda_0.0": fit_000,
        }
        for tag, fit in (("lambda=0.02", fit_002), ("lambda=0.0", fit_000)):
            if fit.get("status") != "converged":
                report["errors"].append(f"{rname} ({tag}) failed to converge: {fit.get('status')}")
                report["passed"] = False
                continue
            if not fit["connectivity"]["strongly_connected"]:
                report["errors"].append(f"{rname} ({tag}) not strongly connected")
                report["passed"] = False
            if fit["grad_inf_norm"] >= 1e-7:
                report["errors"].append(f"{rname} ({tag}) grad_inf_norm={fit['grad_inf_norm']} >= 1e-7")
                report["passed"] = False
            if abs(fit["sum_beta"]) >= 1e-9:
                report["errors"].append(f"{rname} ({tag}) |sum(beta)|={abs(fit['sum_beta'])} >= 1e-9")
                report["passed"] = False

    # 2. Domain sub-fits (lambda=0.10)
    for dom in ("coding", "reasoning_architecture", "speed_value", "overall", "writing_general"):
        dom_rows = [r for r in merged_rows if r.get("task_domain") == dom]
        if dom_rows:
            w_dom, gstats_dom = compute_independent_dedup_weights(
                dom_rows, REGIME_SPECS["primary_downweighted"]["weights"]
            )
            report["bt_domains"][dom] = {
                "group_stats": gstats_dom,
                "lambda_0.10": solve_bt(dom_rows, w_dom, lam=0.10),
            }

    # 3. Sensitivity slices
    inf_rows = [r for r in merged_rows if r.get("source_tier") == "influencer_or_media"]
    w_inf, gstats_inf = compute_independent_dedup_weights(inf_rows, {"influencer_or_media": 1.0})
    w_nd = np.array(
        [REGIME_SPECS["primary_downweighted"]["weights"][r["source_tier"]] for r in merged_rows],
        dtype=np.float64,
    )
    report["bt_sensitivity"] = {
        "influencer_only_lam_0.10": {"group_stats": gstats_inf, "fit": solve_bt(inf_rows, w_inf, lam=0.10)},
        "primary_no_author_dedup_lam_0.02": {"fit": solve_bt(merged_rows, w_nd, lam=0.02)},
    }

    with results_path.open("r", encoding="utf-8") as f:
        arena_json = json.load(f)

    # 4. HN-only signal retention & out-of-sample cross-platform verification
    hn_rows = [r for r in merged_rows if r.get("platform") == "hn"]
    rd_rows = [r for r in merged_rows if r.get("platform") == "reddit"]
    non_hn_rows = [r for r in merged_rows if r.get("platform") != "hn"]
    hn_fit = report["bt_regimes"]["hn_only"]["lambda_0.02"]
    rd_fit = report["bt_regimes"]["reddit_only"]["lambda_0.02"]
    prim_fit = report["bt_regimes"]["primary_downweighted"]["lambda_0.02"]
    org_fit = report["bt_regimes"]["organic_only"]["lambda_0.02"]

    ep = np.array([prim_fit["elo"][m] for m in CANONICAL_MODELS])
    eo = np.array([org_fit["elo"][m] for m in CANONICAL_MODELS])
    eh = np.array([hn_fit["elo"][m] for m in CANONICAL_MODELS])
    er = np.array([rd_fit["elo"][m] for m in CANONICAL_MODELS])

    oos_hn_rd = eval_oos_grouped(hn_fit["beta"], rd_rows, {"organic_forum": 1.0})
    is_rd = eval_oos_grouped(rd_fit["beta"], rd_rows, {"organic_forum": 1.0})
    oos_rd_hn = eval_oos_grouped(rd_fit["beta"], hn_rows, {"organic_forum": 1.0})
    is_hn = eval_oos_grouped(hn_fit["beta"], hn_rows, {"organic_forum": 1.0})
    oos_hn_nonhn = eval_oos_grouped(hn_fit["beta"], non_hn_rows, REGIME_SPECS["primary_downweighted"]["weights"])

    hn_ret_indep = {
        "pearson_r_vs_primary": float(pearsonr(eh, ep)[0]),
        "spearman_rho_vs_primary": float(spearmanr(eh, ep)[0]),
        "pearson_r_vs_organic": float(pearsonr(eh, eo)[0]),
        "pearson_r_hn_vs_reddit": float(pearsonr(eh, er)[0]),
        "oos_hn_predicting_reddit": oos_hn_rd,
        "is_reddit": is_rd,
        "oos_reddit_predicting_hn": oos_rd_hn,
        "is_hn": is_hn,
        "oos_hn_predicting_non_hn": oos_hn_nonhn,
    }
    hn_ret_json = arena_json.get("hn_signal_retention") or {}
    hn_ret_diffs: dict[str, float] = {}
    if not hn_ret_json:
        report["errors"].append("arena_results.json missing 'hn_signal_retention'")
        report["passed"] = False
    else:
        for k in ("pearson_r_vs_primary", "spearman_rho_vs_primary", "pearson_r_vs_organic", "pearson_r_hn_vs_reddit"):
            diff = abs(float(hn_ret_json[k]) - hn_ret_indep[k])
            hn_ret_diffs[k] = diff
            if diff > 1e-3:
                report["errors"].append(f"hn_signal_retention[{k}] diff={diff:.6f} > 1e-3")
                report["passed"] = False
        oos_j = hn_ret_json.get("out_of_sample") or {}
        for jkey, imap in (
            ("hn_predicting_reddit", oos_hn_rd),
            ("reddit_predicting_hn", oos_rd_hn),
            ("hn_predicting_non_hn_primary", oos_hn_nonhn),
        ):
            jb = oos_j.get(jkey) or {}
            acc_d = abs(float(jb["oos_accuracy"]) - imap["accuracy"])
            br_d = abs(float(jb["oos_brier"]) - imap["brier"])
            hn_ret_diffs[f"{jkey}_acc_diff"] = acc_d
            hn_ret_diffs[f"{jkey}_brier_diff"] = br_d
            if acc_d > 1e-3 or br_d > 1e-3:
                report["errors"].append(f"hn_signal_retention OOS {jkey} mismatch: acc_d={acc_d:.5f}, brier_d={br_d:.5f}")
                report["passed"] = False
    report["hn_signal_retention_audit"] = {"independent": hn_ret_indep, "json_diffs": hn_ret_diffs}

    # 5. Wave 4 Two-Step 3-Factor RUM Audit
    w_prim_rum, _ = compute_independent_dedup_weights(merged_rows, REGIME_SPECS["primary_downweighted"]["weights"])
    rum3 = solve_bt_rum_3factor(merged_rows, w_prim_rum, lam_step1=0.05, lam_pooled=0.02, use_carbon_promo=True)
    rum3_nopromo = solve_bt_rum_3factor(merged_rows, w_prim_rum, lam_step1=0.05, lam_pooled=0.02, use_carbon_promo=False)

    # Verify exact per-row driver tagging in pairs_merged_deduped.jsonl
    driver_tag_diffs = 0
    for r in merged_rows:
        d = classify_quote_driver(r)
        if (
            abs(float(r.get("cost_driver_w", -1.0)) - d["cost_driver_w"]) > 1e-9
            or abs(float(r.get("latency_driver_w", -1.0)) - d["latency_driver_w"]) > 1e-9
            or bool(r.get("is_pure_untimed_quality")) != d["is_pure_untimed_quality"]
            or str(r.get("driver_category")) != d["driver_category"]
        ):
            driver_tag_diffs += 1
    if driver_tag_diffs > 0:
        report["errors"].append(f"pairs_merged_deduped.jsonl driver classification differs on {driver_tag_diffs} rows")
        report["passed"] = False
    if rum3["driver_counts"]["pure_untimed_quality_rows"] != 668 or rum3["driver_counts"]["friction_rows"] != 650:
        report["errors"].append(f"Expected 668/650 driver split, got {rum3['driver_counts']}")
        report["passed"] = False
    if not rum3["step1_pure_quality"]["within_lab_monotonicity"]["all_labs_strictly_monotonic"]:
        report["errors"].append("Step 1 pure untimed quality violated within-lab monotonicity")
        report["passed"] = False
    if rum3["step1_pure_quality"]["grad_inf_norm"] >= 1e-7 or abs(rum3["step1_pure_quality"]["sum_alpha"]) >= 1e-9:
        report["errors"].append("Step 1 pure quality optimality failed")
        report["passed"] = False
    s2i = rum3["step2_friction_elasticities"]
    if s2i["gamma_cost"] <= 0 or s2i["gamma_lat"] <= 0 or s2i["grad_inf_norm"] >= 1e-7:
        report["errors"].append(f"Step 2 friction elasticities failed: {s2i}")
        report["passed"] = False

    rum3_comp: dict[str, Any] = {
        "driver_tag_diffs_across_1318_rows": driver_tag_diffs,
        "carbon_promo_verified_delta_gamma_cost": float(
            abs(rum3_nopromo["step2_friction_elasticities"]["gamma_cost"] - s2i["gamma_cost"])
        ),
    }
    pr = arena_json.get("pricing_rum") or {}
    if not pr or pr.get("methodology") != "two_step_blp_murphy_topel_3factor":
        report["errors"].append("arena_results.json missing Wave 4 two_step_blp_murphy_topel_3factor pricing_rum")
        report["passed"] = False
    else:
        js1 = pr["step1_pure_quality"]
        js2 = pr["step2_friction_elasticities"]
        jp1 = pr["pooled_1step_diagnostic"]
        jds = pr["driver_stats"]

        rum3_comp["driver_counts_match"] = (
            jds["pure_untimed_count"] == 668
            and jds["friction_count"] == 650
            and jds["carbon_promo_date_matched_rows"] == rum3["driver_counts"]["carbon_pre_dec1_promo_all_rows"]
        )
        if not rum3_comp["driver_counts_match"]:
            report["errors"].append(f"pricing_rum driver_stats mismatch: {jds}")
            report["passed"] = False

        max_s1_alpha_diff = max(
            abs(float(js1["alpha_by_model"][m]) - rum3["step1_pure_quality"]["alpha_pure"][m]) for m in CANONICAL_MODELS
        )
        max_s1_elo_diff = max(
            abs(float(js1["elo_by_model"][m]) - rum3["step1_pure_quality"]["alpha_pure_elo"][m]) for m in CANONICAL_MODELS
        )
        gc_diff = abs(float(js2["gamma_cost"]) - s2i["gamma_cost"])
        gl_diff = abs(float(js2["gamma_lat"]) - s2i["gamma_lat"])
        lr2_diff = abs(float(js2["lr_chi2_2df"]) - s2i["lr_chi2_df2"])
        p2_rel = abs(float(js2["lr_p_value_2df"]) - s2i["lr_p_value_df2"]) / max(s2i["lr_p_value_df2"], 1e-300)
        p1_gc_diff = abs(float(jp1["gamma_cost"]) - rum3["pooled_1step_12param"]["gamma_cost"])
        p1_gl_diff = abs(float(jp1["gamma_lat"]) - rum3["pooled_1step_12param"]["gamma_lat"])
        p1_elo_diff = max(
            abs(float(jp1["alpha_elo_by_model"][m]) - rum3["pooled_1step_12param"]["alpha_elo"][m]) for m in CANONICAL_MODELS
        )

        # Verify carbon promo truly active (much closer to promo fit than non-promo fit)
        dist_nopromo = abs(float(js2["gamma_cost"]) - rum3_nopromo["step2_friction_elasticities"]["gamma_cost"])
        promo_confirmed = gc_diff < 1e-4 and dist_nopromo > 0.01

        rum3_comp.update(
            {
                "step1_alpha_max_abs_diff": max_s1_alpha_diff,
                "step1_elo_max_abs_diff": max_s1_elo_diff,
                "step2_gamma_cost_abs_diff": gc_diff,
                "step2_gamma_lat_abs_diff": gl_diff,
                "step2_lr_chi2_2df_abs_diff": lr2_diff,
                "step2_lr_p_value_rel_diff": p2_rel,
                "date_matched_carbon_promo_confirmed": promo_confirmed,
                "pooled_1step_gamma_cost_diff": p1_gc_diff,
                "pooled_1step_gamma_lat_diff": p1_gl_diff,
                "pooled_1step_alpha_elo_max_diff": p1_elo_diff,
                "local_delta_identity_max_err": float(pr.get("local_delta_identity_max_err", 1.0)),
            }
        )
        if (
            max_s1_alpha_diff > 1e-4
            or max_s1_elo_diff > 0.05
            or gc_diff > 1e-4
            or gl_diff > 1e-4
            or lr2_diff > 0.05
            or p2_rel > 1e-2
            or not promo_confirmed
            or p1_gc_diff > 1e-4
            or p1_gl_diff > 1e-4
            or p1_elo_diff > 0.05
            or float(pr.get("local_delta_identity_max_err", 1.0)) > 1e-9
        ):
            report["errors"].append(f"Wave 4 3-Factor RUM JSON parity failed: {rum3_comp}")
            report["passed"] = False

        # Verify ALL 10x10 indifference cells across untimed, interactive, full_lat, and local_delta_s1
        ind_by_anc = pr.get("indifference_by_anchor") or {}
        ind_summary: dict[str, Any] = {}
        for mode_key in (
            "structural_cost_aware_untimed",
            "structural_cost_aware_interactive",
            "structural_cost_aware_full_lat",
        ):
            max_rel = 0.0
            max_wp = 0.0
            n_cells = 0
            s_lat_val = rum3["indifference_checks"][mode_key]["s_lat"]
            for anc in CANONICAL_MODELS:
                j = MODEL_INDEX[anc]
                pj = MODEL_SERVING_SPECS[anc]["list_out"]
                vj = MODEL_SERVING_SPECS[anc]["verbosity"]
                latj = 1000.0 * vj / MODEL_SERVING_SPECS[anc]["tps"]
                uj = (
                    rum3["step1_pure_quality"]["alpha_pure"][anc]
                    - s2i["gamma_cost"] * math.log(pj * vj)
                    - s_lat_val * s2i["gamma_lat"] * math.log(latj)
                )
                block = (ind_by_anc.get(anc) or {}).get(mode_key) or {}
                for m in CANONICAL_MODELS:
                    cell = block.get(m)
                    if not cell:
                        continue
                    p_json = float(cell["indifference_price_exact"])
                    p_exp = rum3["indifference_checks"][mode_key]["all_10x10"][anc][m]
                    max_rel = max(max_rel, abs(p_json - p_exp) / max(p_exp, 1e-12))
                    vi = MODEL_SERVING_SPECS[m]["verbosity"]
                    lati = 1000.0 * vi / MODEL_SERVING_SPECS[m]["tps"]
                    ui = (
                        rum3["step1_pure_quality"]["alpha_pure"][m]
                        - s2i["gamma_cost"] * math.log(p_json * vi)
                        - s_lat_val * s2i["gamma_lat"] * math.log(lati)
                    )
                    max_wp = max(max_wp, abs(float(sigmoid(ui - uj)) - 0.5), abs(float(cell["win_prob_at_indifference"]) - 0.5))
                    n_cells += 1
            ind_summary[mode_key] = {"cells": n_cells, "max_rel_err": max_rel, "max_50_50_winp_err": max_wp}
            if n_cells != 100 or max_rel > 1e-3 or max_wp > 1e-5:
                report["errors"].append(f"3-Factor RUM 10x10 indifference [{mode_key}] failed: {ind_summary[mode_key]}")
                report["passed"] = False

        # Verify local_delta_s1 10x10 indifference
        ld_cells = 0
        ld_max_rel = 0.0
        ld_max_wp = 0.0
        for anc in CANONICAL_MODELS:
            block = (ind_by_anc.get(anc) or {}).get("local_delta_s1") or {}
            b_anc = prim_fit["beta"][anc]
            for m in CANONICAL_MODELS:
                cell = block.get(m)
                if not cell:
                    continue
                p_json = float(cell["indifference_price_exact"])
                p0_m = MODEL_SERVING_SPECS[m]["list_out"]
                p_exp = p0_m * math.exp((prim_fit["beta"][m] - b_anc) / s2i["gamma_cost"])
                ld_max_rel = max(ld_max_rel, abs(p_json - p_exp) / max(p_exp, 1e-12))
                u_m = prim_fit["beta"][m] - s2i["gamma_cost"] * math.log(p_json / p0_m)
                ld_max_wp = max(ld_max_wp, abs(float(sigmoid(u_m - b_anc)) - 0.5), abs(float(cell["win_prob_at_indifference"]) - 0.5))
                ld_cells += 1
        ind_summary["local_delta_s1"] = {"cells": ld_cells, "max_rel_err": ld_max_rel, "max_50_50_winp_err": ld_max_wp}
        if ld_cells != 100 or ld_max_rel > 1e-3 or ld_max_wp > 1e-5:
            report["errors"].append(f"3-Factor RUM 10x10 local_delta_s1 failed: {ind_summary['local_delta_s1']}")
            report["passed"] = False
        rum3_comp["indifference_10x10_audit"] = ind_summary

    # Strip bulky nested 10x10 maps from saved report summary while keeping all diagnostics
    rum3_compact = {k: v for k, v in rum3.items() if k != "indifference_checks"}
    rum3_compact["indifference_50_50_max_prob_err"] = {
        k: v["max_50_50_prob_err"] for k, v in rum3["indifference_checks"].items()
    }
    report["pricing_rum_3factor_audit"] = {"independent": rum3_compact, "json_comparison": rum3_comp}

    # 6. Compare all 6 regimes + domains + sensitivity + bootstrap in arena_results.json
    report["json_comparison"] = compare_arena_json(
        arena_json, report["bt_regimes"], report["bt_domains"], report["bt_sensitivity"], report
    )

    # 7. Compare arena_leaderboard.csv
    if csv_path.exists():
        report["csv_comparison"] = compare_leaderboard_csv(csv_path, report["bt_regimes"], report)

    # 8. Audit docs/index.html & docs/llm/index.html (incl. live Node BT & 3-Factor RUM JS execution)
    if html_root_path.exists() and html_llm_path.exists():
        report["html_audit"] = audit_html(
            html_root_path, html_llm_path, merged_rows, report["bt_regimes"], rum3, report
        )

    # 9. Audit root README.md & llm/README.md
    if root_readme_path.exists() and llm_readme_path.exists():
        report["readme_audit"] = {
            "root_readme": audit_readme(root_readme_path, arena_json, report, is_root=True),
            "llm_readme": audit_readme(llm_readme_path, arena_json, report, is_root=False),
        }

    # 10. Repository portability & cleanliness check
    report["repo_hygiene_audit"] = audit_repo_hygiene(report)

    return report


def compare_arena_json(
    arena_json: dict[str, Any],
    bt_regimes: dict[str, Any],
    bt_domains: dict[str, Any],
    bt_sensitivity: dict[str, Any],
    report: dict[str, Any],
) -> dict[str, Any]:
    comp: dict[str, Any] = {
        "regimes_checked": {},
        "unpenalized_checked": {},
        "domains_checked": {},
        "sensitivity_checked": {},
        "bootstrap_checks": {},
        "dedup_counts_match": {},
    }
    regimes_node = arena_json.get("regimes") or {}
    for rname, indep in bt_regimes.items():
        if rname not in regimes_node:
            report["errors"].append(f"arena_results.json missing regime '{rname}'")
            report["passed"] = False
            continue
        rblock = regimes_node[rname]
        extracted = extract_model_metrics_from_regime_block(rblock)
        indep_fit = indep["lambda_0.02"]
        max_b = max_e = max_f = 0.0
        for m in CANONICAL_MODELS:
            em = extracted.get(m, {})
            b_val = em.get("beta")
            e_val = em.get("elo")
            if b_val is None or e_val is None:
                report["errors"].append(f"arena_results.json[{rname}] missing {m}")
                report["passed"] = False
                continue
            b_diff = abs(b_val - indep_fit["beta"][m])
            e_diff = abs(e_val - indep_fit["elo"][m])
            f_err = abs(e_val - (1500.0 + ELO_SCALE * b_val))
            max_b, max_e, max_f = max(max_b, b_diff), max(max_e, e_diff), max(max_f, f_err)
            if e_diff > 0.05 or f_err > 0.05:
                report["errors"].append(f"arena_results.json[{rname}][{m}] diff={e_diff:.4f}, formula_err={f_err:.4f}")
                report["passed"] = False
        comp["regimes_checked"][rname] = {
            "max_beta_abs_diff": max_b,
            "max_elo_abs_diff": max_e,
            "max_elo_formula_err": max_f,
        }
        unp_indep = indep["lambda_0.0"]
        unp_json = rblock.get("unpenalized_fit") or {}
        if unp_indep.get("status") == "converged" and "elo_by_model" in unp_json:
            max_ue = max(abs(float(unp_json["elo_by_model"][m]) - unp_indep["elo"][m]) for m in CANONICAL_MODELS)
            comp["unpenalized_checked"][rname] = {
                "max_elo_abs_diff": max_ue,
                "indep_grad_inf_norm": unp_indep["grad_inf_norm"],
            }
            if max_ue > 0.05:
                report["errors"].append(f"Unpenalized {rname} max Elo diff={max_ue:.4f} > 0.05")
                report["passed"] = False

    domains_node = arena_json.get("domains") or {}
    for dom, indep_dom in bt_domains.items():
        if dom not in domains_node:
            continue
        ext_d = extract_model_metrics_from_regime_block(domains_node[dom])
        fit_d = indep_dom["lambda_0.10"]
        missing_in_slice = set(fit_d.get("connectivity", {}).get("missing_models", []))
        obs = [m for m in CANONICAL_MODELS if m not in missing_in_slice and m in ext_d and "elo" in ext_d[m]]
        max_de = 0.0
        if obs:
            jm = sum(ext_d[m]["elo"] for m in obs) / len(obs)
            im = sum(fit_d["elo"][m] for m in obs) / len(obs)
            max_de = max(abs((ext_d[m]["elo"] - jm) - (fit_d["elo"][m] - im)) for m in obs)
            if max_de > 0.05:
                report["errors"].append(f"Domain {dom} max centered Elo diff={max_de:.4f} > 0.05")
                report["passed"] = False
        comp["domains_checked"][dom] = {
            "n_rows": indep_dom["group_stats"]["total_rows"],
            "active_models": len(obs),
            "missing_models": sorted(missing_in_slice),
            "max_elo_abs_diff": max_de,
        }

    sens_node = arena_json.get("sensitivity") or {}
    for skey, indep_key in (
        ("influencer_only", "influencer_only_lam_0.10"),
        ("primary_no_author_dedup", "primary_no_author_dedup_lam_0.02"),
    ):
        if skey in sens_node and indep_key in bt_sensitivity:
            ext_s = extract_model_metrics_from_regime_block(sens_node[skey])
            fit_s = bt_sensitivity[indep_key]["fit"]
            obs_s = [m for m in CANONICAL_MODELS if m in ext_s and "elo" in ext_s[m]]
            jm = sum(ext_s[m]["elo"] for m in obs_s) / len(obs_s)
            im = sum(fit_s["elo"][m] for m in obs_s) / len(obs_s)
            max_se = max(abs((ext_s[m]["elo"] - jm) - (fit_s["elo"][m] - im)) for m in obs_s)
            comp["sensitivity_checked"][skey] = {"active_models": len(obs_s), "max_elo_abs_diff": max_se}
            if max_se > 0.05:
                report["errors"].append(f"Sensitivity {skey} max Elo diff={max_se:.4f} > 0.05")
                report["passed"] = False

    prim_lb = regimes_node.get("primary_downweighted", {}).get("leaderboard", [])
    if prim_lb:
        ci_ok = True
        rp_matrix = []
        for item in prim_lb:
            if not (item["elo_ci_low"] <= item["elo"] <= item["elo_ci_high"]):
                ci_ok = False
                report["errors"].append(f"Bootstrap CI does not bracket Elo for {item['model_id']}")
                report["passed"] = False
            if "rank_probs" in item:
                rp_matrix.append(item["rank_probs"])
        row_sums = [round(sum(r), 6) for r in rp_matrix]
        col_sums = [round(sum(rp_matrix[i][j] for i in range(len(rp_matrix))), 6) for j in range(len(rp_matrix))]
        if len(rp_matrix) != 10 or any(abs(x - 1.0) > 1e-3 for x in row_sums + col_sums):
            report["errors"].append(f"Rank prob matrix invalid: rows={row_sums}, cols={col_sums}")
            report["passed"] = False
        comp["bootstrap_checks"] = {
            "ci_brackets_point_estimate": ci_ok,
            "rank_prob_row_sums": row_sums,
            "rank_prob_col_sums": col_sums,
        }

    ds = arena_json.get("dedup_stats") or {}
    indep_gs = bt_regimes["primary_downweighted"]["group_stats"]
    match_dedup = (
        ds.get("unique_author_pair_groups") == indep_gs["author_pair_groups_all"]
        and ds.get("unique_author_clusters") == indep_gs["unique_authors_active"]
    )
    comp["dedup_counts_match"] = {
        "json_groups": ds.get("unique_author_pair_groups"),
        "indep_groups": indep_gs["author_pair_groups_all"],
        "json_clusters": ds.get("unique_author_clusters"),
        "indep_clusters": indep_gs["unique_authors_active"],
        "match": match_dedup,
    }
    if not match_dedup:
        report["errors"].append(f"Author-dedup counts mismatch: {comp['dedup_counts_match']}")
        report["passed"] = False
    return comp


def compare_leaderboard_csv(
    csv_path: Path,
    bt_regimes: dict[str, Any],
    report: dict[str, Any],
) -> dict[str, Any]:
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        headers = reader.fieldnames or []

    required_new_cols = ["elo_hn_only", "rank_hn_only", "elo_reddit_only", "delta_elo_hn_vs_primary"]
    missing_cols = [c for c in required_new_cols if c not in headers]
    if missing_cols:
        report["errors"].append(f"CSV missing required columns: {missing_cols}")
        report["passed"] = False
    if len(rows) != len(CANONICAL_MODELS):
        report["errors"].append(f"CSV row_count={len(rows)} != {len(CANONICAL_MODELS)}")
        report["passed"] = False

    hn_sorted = sorted(CANONICAL_MODELS, key=lambda m: -bt_regimes["hn_only"]["lambda_0.02"]["elo"][m])
    hn_rank_map = {m: i + 1 for i, m in enumerate(hn_sorted)}

    max_err_all = 0.0
    for row in rows:
        mid = row.get("model_id") or row.get("model")
        if mid not in MODEL_SET:
            continue
        checks = [
            ("elo_primary", bt_regimes["primary_downweighted"]["lambda_0.02"]["elo"][mid]),
            ("elo_primary_unpenalized", bt_regimes["primary_downweighted"]["lambda_0.0"]["elo"][mid]),
            ("elo_organic_only", bt_regimes["organic_only"]["lambda_0.02"]["elo"][mid]),
            ("elo_organic_plus_indie", bt_regimes["organic_plus_indie"]["lambda_0.02"]["elo"][mid]),
            ("elo_unweighted_all", bt_regimes["unweighted_all"]["lambda_0.02"]["elo"][mid]),
            ("elo_hn_only", bt_regimes["hn_only"]["lambda_0.02"]["elo"][mid]),
            ("elo_reddit_only", bt_regimes["reddit_only"]["lambda_0.02"]["elo"][mid]),
            (
                "delta_elo_hn_vs_primary",
                bt_regimes["hn_only"]["lambda_0.02"]["elo"][mid]
                - bt_regimes["primary_downweighted"]["lambda_0.02"]["elo"][mid],
            ),
        ]
        for col, expected in checks:
            if col in row and row[col]:
                diff = abs(float(row[col]) - expected)
                max_err_all = max(max_err_all, diff)
                if diff > 0.05:
                    report["errors"].append(f"CSV {col}/{mid} diff={diff:.4f} > 0.05")
                    report["passed"] = False
        if "rank_hn_only" in row and row["rank_hn_only"]:
            if int(row["rank_hn_only"]) != hn_rank_map[mid]:
                report["errors"].append(f"CSV rank_hn_only/{mid}={row['rank_hn_only']} != {hn_rank_map[mid]}")
                report["passed"] = False

    return {
        "row_count": len(rows),
        "column_count": len(headers),
        "required_wave4b_cols_present": len(missing_cols) == 0,
        "max_elo_abs_diff": max_err_all,
    }


def audit_html(
    html_root_path: Path,
    html_llm_path: Path,
    merged_rows: list[dict[str, Any]],
    bt_regimes: dict[str, Any],
    rum3: dict[str, Any],
    report: dict[str, Any],
) -> dict[str, Any]:
    raw_root = html_root_path.read_bytes()
    raw_llm = html_llm_path.read_bytes()
    byte_identical = hashlib.sha256(raw_root).hexdigest() == hashlib.sha256(raw_llm).hexdigest()
    if not byte_identical:
        report["errors"].append("docs/index.html and docs/llm/index.html are NOT byte-identical")
        report["passed"] = False

    content = raw_root.decode("utf-8")
    scripts = re.findall(r"<script([^>]*)>(.*?)</script>", content, flags=re.DOTALL | re.IGNORECASE)
    json_blocks = [(a, b) for a, b in scripts if "application/json" in a.lower()]
    js_blocks = [(a, b) for a, b in scripts if "application/json" not in a.lower()]

    # Verify lowercase Greek alpha header protection
    th_tags = re.findall(r"<th[^>]*>.*?</th>", content, flags=re.DOTALL | re.IGNORECASE)
    alpha_headers = [t for t in th_tags if "\u03b1" in t]
    alpha_header_protected = bool(alpha_headers) and all("text-transform:none" in t.replace(" ", "") for t in alpha_headers)
    if not alpha_header_protected:
        report["errors"].append("HTML missing text-transform:none protection on lowercase Greek alpha <th> header")
        report["passed"] = False

    required_driver_opts = [
        "pure_untimed_quality",
        "cost_quota",
        "speed_latency",
        "cost_and_latency",
        "implicit_daily_workflow",
    ]
    missing_drivers = [d for d in required_driver_opts if d not in content]
    if missing_drivers:
        report["errors"].append(f"HTML missing Decision Driver filter options: {missing_drivers}")
        report["passed"] = False

    has_github_link = "https://github.com/spoj/anecdata-arena" in content
    has_hn_reddit_presets = ("HN-Only" in content) and ("Reddit-Only" in content)
    if not has_github_link or not has_hn_reddit_presets:
        report["errors"].append(f"HTML missing header GitHub link ({has_github_link}) or HN/Reddit presets ({has_hn_reddit_presets})")
        report["passed"] = False

    audit: dict[str, Any] = {
        "size_bytes": len(raw_root),
        "docs_root_and_llm_byte_identical": byte_identical,
        "has_external_cdn": bool(re.search(r'<script[^>]+src="https?://|<link[^>]+href="https?://', content)),
        "has_unreplaced_placeholders": bool(re.search(r"\{\{[A-Z0-9_]+\}\}", content)),
        "alpha_header_protected": alpha_header_protected,
        "has_github_link": has_github_link,
        "has_hn_reddit_presets": has_hn_reddit_presets,
        "driver_filter_options_present": len(missing_drivers) == 0,
        "embedded_json_valid": False,
        "embedded_pairs_count": 0,
        "merged_vs_html_pair_diffs": None,
        "node_js_syntax_ok": None,
        "js_fitbt_6regimes_max_elo_diff_vs_python": None,
        "js_rum3_parity": {},
        "missing_dom_ids": [],
        "uses_escape_html": False,
        "uses_safe_url": False,
    }
    if audit["has_external_cdn"] or audit["has_unreplaced_placeholders"]:
        report["errors"].append("HTML has external CDN or unreplaced placeholders")
        report["passed"] = False

    embedded_data = None
    if json_blocks:
        try:
            embedded_data = json.loads(json_blocks[0][1])
            audit["embedded_json_valid"] = True
            hpairs = embedded_data.get("pairs", [])
            audit["embedded_pairs_count"] = len(hpairs)
            by_id = {p["id"]: p for p in hpairs}
            diffs = 0
            for r in merged_rows:
                hp = by_id.get(r["pair_id"])
                if (
                    not hp
                    or hp.get("q") != r.get("quote")
                    or hp.get("u") != r.get("url")
                    or float(hp.get("y", -1)) != float(r.get("outcome", -2))
                    or hp.get("ma") != r.get("model_a")
                    or hp.get("mb") != r.get("model_b")
                ):
                    diffs += 1
            audit["merged_vs_html_pair_diffs"] = diffs
            if len(hpairs) != len(merged_rows) or diffs > 0:
                report["errors"].append(f"HTML embedded pairs mismatch: len={len(hpairs)} vs {len(merged_rows)}, diffs={diffs}")
                report["passed"] = False
        except json.JSONDecodeError as exc:
            report["errors"].append(f"HTML embedded JSON failed: {exc}")
            report["passed"] = False
    else:
        report["errors"].append("HTML missing embedded JSON block")
        report["passed"] = False

    all_js = "\n;\n".join(b for _, b in js_blocks)
    audit["uses_escape_html"] = "escapeHtml(" in all_js
    audit["uses_safe_url"] = "safeUrl(" in all_js
    html_ids = set(re.findall(r'\bid="([^"]+)"', content))
    js_ids = sorted(set(re.findall(r"""getElementById\(['"]([^'"]+)['"]\)""", all_js)))
    missing_ids = [i for i in js_ids if i not in html_ids]
    audit["missing_dom_ids"] = missing_ids
    if missing_ids:
        report["errors"].append(f"HTML JS references missing DOM IDs: {missing_ids}")
        report["passed"] = False

    if all_js.strip():
        with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tf:
            tf.write(all_js)
            tmp_js = Path(tf.name)
        try:
            proc = subprocess.run(["node", "--check", str(tmp_js)], capture_output=True, text=True, timeout=15)
            audit["node_js_syntax_ok"] = proc.returncode == 0
            if proc.returncode != 0:
                report["errors"].append(f"HTML JS syntax error: {proc.stderr.strip()[:300]}")
                report["passed"] = False
        except FileNotFoundError:
            audit["node_js_syntax_ok"] = "node_not_installed"
        finally:
            tmp_js.unlink(missing_ok=True)

        if audit["node_js_syntax_ok"] is True and embedded_data is not None:
            js_harness = r"""
const fs = require('fs');
const html = fs.readFileSync(process.argv[2], 'utf8');
const mJson = html.match(/<script[^>]*type="application\/json"[^>]*>([\s\S]*?)<\/script>/i);
const data = JSON.parse(mJson[1]);
const M = data.models.length;
const scripts = [...html.matchAll(/<script([^>]*)>([\s\S]*?)<\/script>/gi)];
const jsScript = scripts.find(s => !/application\/json/i.test(s[1]))[2];

const idxStart = jsScript.indexOf('function sigmoid');
const idxCut = jsScript.indexOf('function escapeHtml');
const mathCode = `
const MODELS = ${JSON.stringify(data.models)};
const M = MODELS.length;
const MODEL_TO_IDX = Object.fromEntries(MODELS.map((m,i)=>[m,i]));
const ELO_BASE = 1500.0;
const ELO_SCALE = 400.0 / Math.log(10.0);
` + jsScript.slice(idxStart, idxCut) + '\nreturn { fitBT };';
const { fitBT } = new Function(mathCode)();

const regimeSpecs = {
  primary_downweighted: { w: { organic_forum: 1.0, indie_low_follow: 0.85, influencer_or_media: 0.20 }, pf: null },
  organic_only: { w: { organic_forum: 1.0, indie_low_follow: 0.0, influencer_or_media: 0.0 }, pf: null },
  organic_plus_indie: { w: { organic_forum: 1.0, indie_low_follow: 0.85, influencer_or_media: 0.0 }, pf: null },
  unweighted_all: { w: { organic_forum: 1.0, indie_low_follow: 1.0, influencer_or_media: 1.0 }, pf: null },
  hn_only: { w: { organic_forum: 1.0, indie_low_follow: 0.0, influencer_or_media: 0.0 }, pf: 'hn' },
  reddit_only: { w: { organic_forum: 1.0, indie_low_follow: 0.0, influencer_or_media: 0.0 }, pf: 'reddit' },
};
const out = { bt: {}, rum3_js: {} };
for (const [rname, spec] of Object.entries(regimeSpecs)) {
  const groups = new Map();
  for (const p of data.pairs) {
    if (spec.pf && p.p !== spec.pf) continue;
    const w = spec.w[p.t] || 0;
    if (w <= 0) continue;
    if (!groups.has(p.gid)) groups.set(p.gid, []);
    groups.get(p.gid).push({ p, w });
  }
  const W = Array.from({ length: M }, () => new Array(M).fill(0));
  for (const arr of groups.values()) {
    const maxW = Math.max(...arr.map(x => x.w));
    const eff = maxW / arr.length;
    for (const { p } of arr) {
      const a = data.models.indexOf(p.ma);
      const b = data.models.indexOf(p.mb);
      W[a][b] += eff * p.y;
      W[b][a] += eff * (1 - p.y);
    }
  }
  const res = fitBT(W, 0.02);
  out.bt[rname] = { gradInf: res.gradInf, elo: Object.fromEntries(data.models.map((m, i) => [m, res.elo[i]])) };
}

// Execute 3-Factor RUM JS (solveIndifferenceListPrice + computeCounterfactualPricing)
const idxRumStart = jsScript.indexOf('function solveIndifferenceListPrice');
const idxRumEnd = jsScript.indexOf('function renderIndiffCell');
if (idxRumStart >= 0 && idxRumEnd > idxRumStart) {
  const rumCode = `
    const DATA = data;
    const MODELS = DATA.models;
    const M = MODELS.length;
    const M_IDX = Object.fromEntries(MODELS.map((m,i)=>[m,i]));
    const META = DATA.model_meta;
    const RUM = DATA.pricing_rum;
    const ELO_BASE = 1500.0;
    const ELO_SCALE = DATA.elo_scale;
    const rumState = state;
    ${jsScript.slice(idxRumStart, idxRumEnd)}
    return computeCounterfactualPricing();
  `;
  const runRum = new Function('data', 'state', rumCode);
  const basePrices = Object.fromEntries(data.models.map(m => [m, data.model_meta[m].price_output]));
  const baseSpeeds = Object.fromEntries(data.models.map(m => [m, data.model_meta[m].speed_tps]));
  const cBar = data.pricing_rum.driver_stats.empirical_cost_weight_mean;
  const lBar = data.pricing_rum.driver_stats.empirical_latency_weight_mean;

  const rLocalIdent = runRum(data, { view: 'local', sCost: cBar, sLat: lBar, anchor: 'claude-opus-5.5', prices: { ...basePrices }, speeds: { ...baseSpeeds } });
  const betaObsMap = data.regimes.primary_downweighted.ridge_fit.beta_by_model;
  out.rum3_js.local_identity_max_beta_err = Math.max(...rLocalIdent.map(r => Math.abs(r.cfBeta - betaObsMap[r.modelId])));

  const rFreeUntimed = runRum(data, { view: 'structural', sCost: 0.0, sLat: 0.0, anchor: 'claude-opus-5.5', prices: { ...basePrices }, speeds: { ...baseSpeeds } });
  out.rum3_js.free_untimed_elo = Object.fromEntries(rFreeUntimed.map(r => [r.modelId, r.cfElo]));
  out.rum3_js.indiff_vs_opus_untimed = Object.fromEntries(rFreeUntimed.map(r => [r.modelId, r.indOpus.pStar]));

  const rFreeInter = runRum(data, { view: 'structural', sCost: 0.0, sLat: lBar, anchor: 'claude-opus-5.5', prices: { ...basePrices }, speeds: { ...baseSpeeds } });
  out.rum3_js.free_interactive_elo = Object.fromEntries(rFreeInter.map(r => [r.modelId, r.cfElo]));
  out.rum3_js.indiff_vs_opus_interactive = Object.fromEntries(rFreeInter.map(r => [r.modelId, r.indOpus.pStar]));

  const fastSpeeds = { ...baseSpeeds, 'gemini-4-carbon': 95.0 };
  const rCarbonFast = runRum(data, { view: 'structural', sCost: cBar, sLat: lBar, anchor: 'claude-opus-5.5', prices: { ...basePrices }, speeds: fastSpeeds });
  out.rum3_js.carbon_fast_market_elo = Object.fromEntries(rCarbonFast.map(r => [r.modelId, r.cfElo]));
}
console.log(JSON.stringify(out));
"""
            with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as hf:
                hf.write(js_harness)
                tmp_h = Path(hf.name)
            try:
                proc = subprocess.run(["node", str(tmp_h), str(html_root_path)], capture_output=True, text=True, timeout=20)
                if proc.returncode == 0:
                    js_out = json.loads(proc.stdout)
                    max_bt_diff = 0.0
                    for rname, js_res in js_out["bt"].items():
                        py_elo = bt_regimes[rname]["lambda_0.02"]["elo"]
                        for m in CANONICAL_MODELS:
                            max_bt_diff = max(max_bt_diff, abs(js_res["elo"][m] - py_elo[m]))
                    audit["js_fitbt_6regimes_max_elo_diff_vs_python"] = max_bt_diff
                    if max_bt_diff > 0.05:
                        report["errors"].append(f"JS fitBT 6-regime max Elo diff={max_bt_diff:.6f} > 0.05")
                        report["passed"] = False

                    rjs = js_out.get("rum3_js") or {}
                    if rjs:
                        unt_diff = max(
                            abs(rjs["free_untimed_elo"][m] - rum3["step1_pure_quality"]["alpha_pure_elo"][m])
                            for m in CANONICAL_MODELS
                        )
                        int_diff = max(
                            abs(rjs["free_interactive_elo"][m] - rum3["free_interactive_elo"][m])
                            for m in CANONICAL_MODELS
                        )
                        cfast_diff = max(
                            abs(rjs["carbon_fast_market_elo"][m] - rum3["carbon_fast_market_elo"][m])
                            for m in CANONICAL_MODELS
                        )
                        ind_unt_rel = max(
                            abs(
                                rjs["indiff_vs_opus_untimed"][m]
                                - rum3["indifference_checks"]["structural_cost_aware_untimed"]["all_10x10"]["claude-opus-5.5"][m]
                            )
                            / max(
                                rum3["indifference_checks"]["structural_cost_aware_untimed"]["all_10x10"]["claude-opus-5.5"][m],
                                1e-12,
                            )
                            for m in CANONICAL_MODELS
                        )
                        ind_int_rel = max(
                            abs(
                                rjs["indiff_vs_opus_interactive"][m]
                                - rum3["indifference_checks"]["structural_cost_aware_interactive"]["all_10x10"]["claude-opus-5.5"][m]
                            )
                            / max(
                                rum3["indifference_checks"]["structural_cost_aware_interactive"]["all_10x10"]["claude-opus-5.5"][m],
                                1e-12,
                            )
                            for m in CANONICAL_MODELS
                        )
                        audit["js_rum3_parity"] = {
                            "local_identity_max_beta_err": rjs["local_identity_max_beta_err"],
                            "free_untimed_elo_max_diff": unt_diff,
                            "free_interactive_elo_max_diff": int_diff,
                            "carbon_fast_market_elo_max_diff": cfast_diff,
                            "indiff_vs_opus_untimed_max_rel_err": ind_unt_rel,
                            "indiff_vs_opus_interactive_max_rel_err": ind_int_rel,
                        }
                        if (
                            rjs["local_identity_max_beta_err"] > 1e-5
                            or unt_diff > 0.05
                            or int_diff > 0.05
                            or cfast_diff > 0.05
                            or ind_unt_rel > 1e-3
                            or ind_int_rel > 1e-3
                        ):
                            report["errors"].append(f"JS 3-Factor RUM parity failed: {audit['js_rum3_parity']}")
                            report["passed"] = False
                else:
                    report["errors"].append(f"Node JS harness failed: {proc.stderr.strip()[:300]}")
                    report["passed"] = False
            finally:
                tmp_h.unlink(missing_ok=True)

    return audit


def audit_readme(readme_path: Path, arena_json: dict[str, Any], report: dict[str, Any], is_root: bool) -> dict[str, Any]:
    text = readme_path.read_text(encoding="utf-8")
    links = re.findall(r"\[[^\]]+\]\(([^)]+)\)", text)
    missing_links = []
    rel_count = 0
    for lk in links:
        if lk.startswith(("http://", "https://", "#", "mailto:")):
            continue
        rel_count += 1
        clean = lk.split("#")[0].split("?")[0]
        target = (readme_path.parent / clean).resolve()
        if not target.exists():
            missing_links.append(lk)
    if missing_links:
        report["errors"].append(f"{rel_posix(readme_path)} broken relative links: {missing_links}")
        report["passed"] = False

    def has_num(val: float, dec: int = 1) -> bool:
        scale = 10**dec
        cands = {
            f"{val:.{dec}f}",
            f"{math.floor(val * scale + 0.5) / scale:.{dec}f}",
            f"{val:.{dec + 1}f}",
        }
        return any(c in text for c in cands)

    missing_numbers = []
    prim_lb = arena_json["regimes"]["primary_downweighted"]["leaderboard"]
    for item in prim_lb:
        for field in ("elo", "elo_ci_low", "elo_ci_high"):
            if not has_num(float(item[field]), 1):
                missing_numbers.append(f"primary:{item['model_id']}:{field}={item[field]}")
    for m, val in arena_json["regimes"]["hn_only"]["ridge_fit"]["elo_by_model"].items():
        if not has_num(float(val), 1):
            missing_numbers.append(f"hn_only:{m}={val}")
    for m, val in arena_json["pricing_rum"]["step1_pure_quality"]["elo_by_model"].items():
        if not has_num(float(val), 1):
            missing_numbers.append(f"pure_cap:{m}={val}")

    s2 = arena_json["pricing_rum"]["step2_friction_elasticities"]
    for label, val, dec in (
        ("gamma_cost", s2["gamma_cost"], 3),
        ("gamma_lat", s2["gamma_lat"], 3),
        ("lr_chi2_2df", s2["lr_chi2_2df"], 2),
        ("hn_pearson_r", arena_json["hn_signal_retention"]["pearson_r_vs_primary"], 3),
    ):
        if not has_num(float(val), dec):
            missing_numbers.append(f"{label}={val}")

    cs = arena_json["corpus_summary"]
    ds = arena_json["dedup_stats"]
    for label, iv in (
        ("total_rows", int(cs["total_rows"])),
        ("unique_author_pair_groups", int(ds["unique_author_pair_groups"])),
        ("unique_author_clusters", int(ds["unique_author_clusters"])),
    ):
        if str(iv) not in text and f"{iv:,}" not in text:
            missing_numbers.append(f"{label}:{iv}")

    meta = arena_json.get("model_meta") or {}
    all_models = all(
        (m in text) or (str((meta.get(m) or {}).get("label", "")) in text) or (str((meta.get(m) or {}).get("short", "")) in text)
        for m in CANONICAL_MODELS
    )
    if missing_numbers:
        report["errors"].append(f"{rel_posix(readme_path)} missing numbers: {missing_numbers}")
        report["passed"] = False
    if not all_models:
        report["errors"].append(f"{rel_posix(readme_path)} missing one or more model names")
        report["passed"] = False

    return {
        "path": rel_posix(readme_path),
        "size_bytes": len(text.encode("utf-8")),
        "relative_links_checked": rel_count,
        "missing_links": missing_links,
        "contains_all_models": all_models,
        "numbers_tied_out": len(missing_numbers) == 0,
        "missing_numbers": missing_numbers,
    }


def audit_repo_hygiene(report: dict[str, Any]) -> dict[str, Any]:
    """Generic portability and secret-hygiene check (safe for public repository)."""
    pycache_files = [
        rel_posix(p)
        for p in REPO_ROOT.rglob("*")
        if ("__pycache__" in p.parts or p.suffix == ".pyc") and ".git" not in p.parts
    ]
    abs_win_re = re.compile(r"[A-Za-z]:\\Users\\")
    secret_tokens = [
        "gh" + "o_",
        "gh" + "p_",
        "sk-" + "ant-",
        "sk-" + "proj-",
        "AI" + "za",
        "AK" + "IA",
    ]
    abs_path_hits: list[str] = []
    secret_hits: list[str] = []
    files_scanned = 0
    for p in sorted(REPO_ROOT.rglob("*")):
        if not p.is_file() or ".git" in p.parts:
            continue
        files_scanned += 1
        rel = rel_posix(p)
        txt = p.read_text(encoding="utf-8", errors="replace")
        if abs_win_re.search(txt):
            abs_path_hits.append(rel)
        for tok in secret_tokens:
            if tok in txt:
                secret_hits.append(f"{rel}:{tok}")

    if pycache_files:
        report["errors"].append(f"Found __pycache__/.pyc artifacts: {pycache_files[:10]}")
        report["passed"] = False
    if abs_path_hits:
        report["errors"].append(f"Found non-portable Windows user paths in: {abs_path_hits}")
        report["passed"] = False
    if secret_hits:
        report["errors"].append(f"Found potential secret token prefixes in: {secret_hits}")
        report["passed"] = False

    return {
        "files_scanned": files_scanned,
        "pycache_or_pyc_count": len(pycache_files),
        "abs_win_path_hits": abs_path_hits,
        "secret_prefix_hits": secret_hits,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Independent verifier for the LLM Anecdata Arena.")
    parser.add_argument("--stage1", action="store_true", help="Run Stage 1 harvester provenance & schema audit only.")
    parser.add_argument("--stage2", action="store_true", help="Run Stage 2 BT, 3-Factor RUM, HN-Only, HTML & README audit only.")
    parser.add_argument("--all", action="store_true", help="Run both Stage 1 and Stage 2 audits (default when no flags given).")
    parser.add_argument("--source", choices=["hn", "reddit", "web"], help="Audit a single Stage 1 source.")
    args = parser.parse_args()

    run_s1 = args.stage1 or args.all or (not args.stage1 and not args.stage2 and not args.source)
    run_s2 = args.stage2 or args.all or (not args.stage1 and not args.stage2 and not args.source)

    out: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
    }

    s1_passed = True
    if args.source or run_s1:
        sources = [args.source] if args.source else ["hn", "reddit", "web"]
        out["stage1"] = {}
        combined_models: Counter[str] = Counter()
        combined_pairs: Counter[str] = Counter()
        all_ids: Counter[str] = Counter()
        total_pairs = 0
        for src in sources:
            res = audit_source(src)
            out["stage1"][src] = res
            total_pairs += res["pair_count"]
            for m, c in res["model_counts"].items():
                combined_models[m] += c
            for k, c in res["unordered_pair_counts"].items():
                combined_pairs[k] += c
            if (
                res["schema_errors"]
                or res["date_errors"]
                or res["tier_errors"]
                or res["provenance_errors"]
                or res["duplicate_pair_ids"]
            ):
                s1_passed = False
            p_path = DATA_DIR / f"pairs_{src}.jsonl"
            if p_path.exists():
                recs, _ = load_jsonl(p_path)
                for r in recs:
                    if "pair_id" in r:
                        all_ids[r["pair_id"]] += 1

        if not args.source:
            cross_dups = [pid for pid, cnt in all_ids.items() if cnt > 1]
            under_25 = [m for m in CANONICAL_MODELS if combined_models[m] < 25]
            if cross_dups or under_25:
                s1_passed = False
            out["stage1_combined"] = {
                "passed": s1_passed,
                "total_pairs": total_pairs,
                "model_counts": {m: combined_models[m] for m in CANONICAL_MODELS},
                "models_under_25_votes": under_25,
                "unordered_pairs_present": len(combined_pairs),
                "unordered_pairs_expected": len(CANONICAL_MODELS) * (len(CANONICAL_MODELS) - 1) // 2,
                "cross_file_duplicate_pair_ids": cross_dups,
            }

    s2_passed = True
    if run_s2:
        out["stage2"] = audit_stage2()
        s2_passed = bool(out["stage2"]["passed"])

    out["overall_passed"] = bool(s1_passed and s2_passed)
    if run_s2:
        OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
        AUDIT_REPORT_PATH.write_text(json.dumps(out, indent=2), encoding="utf-8")

    print(
        json.dumps(
            {
                "overall_passed": out["overall_passed"],
                "stage1_passed": s1_passed,
                "stage2_passed": s2_passed,
                "stage1_total_pairs": out.get("stage1_combined", {}).get("total_pairs"),
                "stage2_errors": out.get("stage2", {}).get("errors", []),
                "stage2_warnings": out.get("stage2", {}).get("warnings", []),
                "audit_report_written": rel_posix(AUDIT_REPORT_PATH) if run_s2 else None,
            },
            indent=2,
        )
    )
    return 0 if out["overall_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
