#!/usr/bin/env python3
"""Check exact archived item provenance and independent numerical fits.

Verify the generated routes and exercise their actual selection logic in Node.
The browser uses stored rankings. The JS reference solvers run only here.
"""

from __future__ import annotations

import csv
import html
import json
import math
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from scipy.optimize import minimize
from scipy.sparse.csgraph import connected_components

import llm_history

REPO_ROOT = Path(__file__).resolve().parents[1]
ELO_BASE = 1500.0
ELO_SCALE = 400.0 / math.log(10.0)
T_REF_TS = datetime(2026, 12, 8, 23, 59, 59, tzinfo=timezone.utc).timestamp()
PERSONAL_STOP = datetime(2026, 12, 22, 17, tzinfo=timezone.utc)
PERSONAL_T_REF_TS = PERSONAL_STOP.timestamp()
PERSONAL_AXES = ("preference", "capability", "polish", "trust")
FRESH_ARENAS = ("llm", "personal")

RELEASES = llm_history.read_models(REPO_ROOT / "llm" / "history" / "models.json")

AGENTS = llm_history.read_models(REPO_ROOT / "personal" / "data" / "agents.json")

ARENA_SPECS: dict[str, dict[str, Any]] = {
    "llm": {"entities": list(RELEASES)},
    "harness": {
        "entities": [
            "claude-code", "codex", "antigravity", "pi", "opencode",
            "cursor", "windsurf", "aider", "cline", "copilot",
        ],
        "launch_dates": {
            "claude-code": "2025-02-24", "cursor": "2025-02-24", "windsurf": "2025-02-24",
            "aider": "2025-02-24", "cline": "2025-02-24", "copilot": "2025-02-24",
            "codex": "2025-04-16", "opencode": "2025-05-01",
            "pi": "2025-11-01", "antigravity": "2025-11-18",
        },
        "red_flags": {
            "pi": [r"\braspberry\s+pi\b", r"\bpi-?hole\b", r"\bpi\s+network\b", r"\bmath\.pi\b"],
            "antigravity": [r"\bimport\s+antigravity\b", r"\bxkcd\b"],
            "cursor": [r"\bsql\s+cursor\b", r"\bmouse\s+cursor\b"],
            "windsurf": [r"\bwindsurfing\b", r"\bsurfboard\b"],
        },
    },
    "personal": {
        "entities": list(AGENTS),
        "red_flags": {
            "dots": [r"\bdot\s+product\b", r"\bconnect\s+the\s+dots\b", r"\becho\s+dot\b", r"\bdot-?com\b"],
            "duet": [r"\bgoogle\s+duet\b", r"\bduet\s+display\b", r"\bmusical\s+duet\b"],
            "muse": [r"\bmusescore\b", r"\bmuse\s+glimmer\b", r"\bmuse\s+spark\b", r"\bmuse\s+ember\b", r"\bmuse\s+wonder\b", r"\bmuse\s+code\b"],
            "hermes": [r"\breact\s+native\b", r"\bjs\s+engine\b", r"\bbirkin\b", r"\bhermes\s+[234]\b"],
            "grokbot": [r"\bnutrition\s+bot\b"],
        },
    },
    "lang": {
        "entities": ["rust", "go", "python", "typescript", "zig", "c", "cpp", "csharp", "java", "kotlin"],
        "launch_dates": {e: "2024-01-01" for e in ["rust", "go", "python", "typescript", "zig", "c", "cpp", "csharp", "java", "kotlin"]},
        "red_flags": {
            "rust": [r"\brust\s+belt\b", r"\biron\s+oxide\b"],
            "c": [r"\bvitamin\s+c\b", r"\bc-suite\b"],
        },
    },
}

LLM_ECOSYSTEMS = ["anthropic", "openai", "google", "oss_other"]
JUDGMENTS = ("quality", "speed", "cost", "preference")
WEIGHT_TOL = .00005001  # Published weight is rounded to four decimals.


def norm_ws(s: str) -> str:
    s = html.unescape(s or "")
    s = re.sub(r"<[^>]+>", " ", s)
    s = s.replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    s = s.replace("\u2013", "-").replace("\u2014", "-")
    return re.sub(r"\s+", " ", s).strip().lower()


def load_jsonl(path: Path, *, strict: bool = False) -> list[dict[str, Any]]:
    hook = llm_history.unique_json_object if strict else None
    return [json.loads(line, object_pairs_hook=hook)
            for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def parse_ts(s: str) -> float:
    s = s.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).timestamp()


def extract_hn_id(url: str) -> str | None:
    m = re.search(r"news\.ycombinator\.com/item\?id=(\d+)", str(url or ""))
    return m.group(1) if m else None


def check_quote_in_text(quote: str, raw_text: str) -> bool:
    if not quote or not raw_text:
        return False
    nt = norm_ws(raw_text)
    nq = norm_ws(quote)
    if nq in nt:
        return True
    if "..." in quote or "\u2026" in quote:
        segs = [norm_ws(x) for x in re.split(r"\.\.\.|\u2026", quote) if len(norm_ws(x)) >= 12]
        if segs and all(seg in nt for seg in segs):
            return True
    return False


def indep_bt_bfgs(W: np.ndarray, lam: float) -> np.ndarray:
    M = W.shape[0]
    def nll_grad(b: np.ndarray) -> tuple[float, np.ndarray]:
        diff = b[:, None] - b[None, :]
        # -log(sigmoid(x)) = logaddexp(0, -x)
        nll = float(np.sum(W * np.logaddexp(0.0, -diff))) + 0.5 * lam * float(np.dot(b, b))
        p = 1.0 / (1.0 + np.exp(-np.clip(diff, -500.0, 500.0)))
        N = W + W.T
        np.fill_diagonal(N, 0.0)
        grad = -(np.sum(W - N * p, axis=1) - lam * b)
        return nll, grad
    # The quality fit can need more than 20 line search steps near the minimum.
    res = minimize(
        nll_grad, np.zeros(M), jac=True, method="L-BFGS-B",
        options={"ftol": 0.0, "gtol": 1e-12, "maxls": 50},
    )
    assert res.success, f"L-BFGS-B failed: {res.message}"
    return res.x - np.mean(res.x)


def independent_win_matrix(arena, pairs, entities, hl):
    """Reconstruct the win matrix from raw rows without the production functions."""
    M = len(entities)
    idx_map = {e: i for i, e in enumerate(entities)}
    grouped = defaultdict(list)
    seen_up = set()
    comments = Counter()
    anonymous = {"", "[deleted]", "deleted", "[removed]", "removed", "anonymous", "anon",
                 "unknown", "none", "null", "n/a"}
    for r in pairs:
        m1, m2 = sorted((r["model_a"], r["model_b"]))
        ukey = (r["url"].strip(), m1, m2)
        if ukey in seen_up:
            continue
        seen_up.add(ukey)
        comments[ukey[0]] += 1
        ak = (r.get("author") or "").strip().lower().lstrip("@")
        if arena in FRESH_ARENAS and r.get("fresh_review") is True:
            # The official HN username was checked against the source. Do
            # not treat a real account named e.g. 'anonymous' as new per URL.
            author = ("hn-account", r["author"])
        else:
            author = ("anonymous", ukey[0]) if arena == "llm" and ak in anonymous else ("named", ak)
        grouped[author, m1, m2].append(r)

    t_ref = PERSONAL_T_REF_TS if arena == "personal" else T_REF_TS
    W = np.zeros((M, M), dtype=np.float64)
    for rows in grouped.values():
        m1, m2 = sorted((rows[0]["model_a"], rows[0]["model_b"]))
        i, j = idx_map[m1], idx_map[m2]
        ys = [float(r["outcome"]) if r["model_a"] == m1 else (1.0 - float(r["outcome"])) for r in rows]
        if arena in FRESH_ARENAS:
            ages = [round(max(0., (t_ref - parse_ts(r["created_at"])) / 86400.), 4) if hl else 0 for r in rows]
            shares = [(2 ** (-age / hl) if hl else 1.) / comments[r["url"].strip()] for r, age in zip(rows, ages)]
            scale = max(1.0, sum(shares))
            W[i, j] += sum(w * y for w, y in zip(shares, ys)) / scale
            W[j, i] += sum(w * (1.0 - y) for w, y in zip(shares, ys)) / scale
        else:
            ws = [1.0 if hl is None else 2.0 ** (-max(0.0, (t_ref - parse_ts(r["created_at"])) / 86400.0) / hl) for r in rows]
            gw = max(ws)
            ybar = sum(w * y for w, y in zip(ws, ys)) / sum(ws)
            W[i, j] += gw * ybar
            W[j, i] += gw * (1.0 - ybar)
    return W


def scipy_difference(
    arena: str, pairs: list[dict[str, Any]], fit_blk: dict[str, Any], lam: float, hl: float | None,
    entities: list[str] | None = None, *, W: np.ndarray | None = None,
) -> float:
    if entities is None:
        entities = ARENA_SPECS[arena]["entities"]
    reported = [(i, fit_blk["elo_by_id"][e]) for i, e in enumerate(entities) if fit_blk["elo_by_id"][e] is not None]
    if not reported:
        return 0.0  # No reported Elo to compare, not a fit-imputed score.
    if W is None:
        W = independent_win_matrix(arena, pairs, entities, hl)
    elo_indep = ELO_BASE + ELO_SCALE * indep_bt_bfgs(W, lam=lam)
    return max(abs(float(elo_indep[i]) - float(elo)) for i, elo in reported)


def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def audit_intervals(label: str, fit: dict[str, Any], active: set[str], errors: list[str]) -> None:
    ranges = fit.get("difference_ranges", {})
    if not isinstance(ranges, dict):
        errors.append(f"{label} invalid pair intervals")
        return
    for base, others in ranges.items():
        if base not in active or not isinstance(others, dict):
            errors.append(f"{label} interval baseline {base!r} is invalid or unranked")
            continue
        for mid, bounds in others.items():
            pair = f"{label} interval for {base} vs {mid}"
            if (not fit["bootstrap_kept"] or mid == base or mid not in active
                    or not isinstance(bounds, list) or len(bounds) != 2
                    or not all(finite_number(v) for v in bounds) or bounds[0] > bounds[1]):
                errors.append(f"{pair} is invalid or unsupported")
                continue
            reverse = ranges.get(mid)
            if not isinstance(reverse, dict) or reverse.get(base) != [-bounds[1], -bounds[0]]:
                errors.append(f"{pair} does not match its reverse")


def five_author_component(pairs, entities, W):
    """Audit the displayed field independently of the builder's peeling code."""
    index = {mid: i for i, mid in enumerate(entities)}
    edges = [(index[r["model_a"]], index[r["model_b"]], r["author"]) for r in pairs]
    active = set(index.values())
    while active:
        authors = defaultdict(set)
        for i, j, author in edges:
            if i in active and j in active:
                authors[i].add(author)
                authors[j].add(author)
        supported = {i for i in active if len(authors[i]) >= 5}
        if supported == active:
            ids = sorted(active)
            _, labels = connected_components(W[np.ix_(ids, ids)], directed=False)
            biggest = np.bincount(labels).argmax()
            return {entities[i] for i, group in zip(ids, labels) if group == biggest}
        active = supported
    return set()


def audit_fresh_fit(key, pairs, fit, lam, errors, *, arena="llm", entities=None, hl=None) -> float | None:
    """Check a saved view independently, keeping unranked rows and their evidence."""
    label = f"[{arena}/{key}]"
    if entities is None:
        entities = ARENA_SPECS[arena]["entities"]
    rows = fit["leaderboard"]
    by_id = {row["id"]: row for row in rows}
    elo = fit["elo_by_id"]
    beta = fit["beta_by_id"]
    if len(rows) != len(by_id) or set(by_id) != set(entities) or elo.keys() != by_id.keys() or beta.keys() != by_id.keys():
        errors.append(f"{label} incomplete or duplicate release entries")
        return None
    counts = fit["sample_counts"]
    W = independent_win_matrix(arena, pairs, entities, hl)
    effective = counts.get("effective_weight")
    expected_counts = {
        "raw_quotes": len(pairs), "comments": len({r["url"] for r in pairs}),
        "unique_authors": len({r["author"] for r in pairs}),
        "net_votes": len({(r["author"], *sorted((r["model_a"], r["model_b"]))) for r in pairs}),
    }
    if (fit["lambda"] != lam or fit["half_life_days"] != hl
            or any(counts.get(k) != v for k, v in expected_counts.items()) or not finite_number(effective)
            or abs(float(W.sum()) - effective) > WEIGHT_TOL):
        errors.append(f"{label} fit parameters, sample counts or independent effective weight differ")

    total, kept = fit["bootstrap_B"], fit["bootstrap_kept"]
    if type(total) is not int or type(kept) is not int or not 0 <= kept <= total:
        errors.append(f"{label} invalid retained resample count")
        return None
    active = {r["id"] for r in rows if r["rank"] is not None}
    if arena == "personal" and active != five_author_component(pairs, entities, W):
        errors.append(f"{label} inconsistent five-author field")
    if active:
        _, components = connected_components(W, directed=False)
        if len({c for mid, c in zip(entities, components) if mid in active}) > 1:
            errors.append(f"{label} ranked releases span disconnected evidence components")
    raw_counts = Counter()
    authors = defaultdict(set)
    for r in pairs:
        for mid in (r["model_a"], r["model_b"]):
            raw_counts[mid] += 1
            authors[mid].add(r["author"])
    wins, losses = W.sum(axis=1), W.sum(axis=0)
    bands = {}
    before = 0
    ranked_scores = Counter(by_id[mid]["elo"] for mid in active if finite_number(by_id[mid]["elo"]))
    for score in sorted(ranked_scores, reverse=True):
        bands[score] = (before + 1, before + ranked_scores[score])
        before += ranked_scores[score]
    share = 0.0
    valid_elo = True
    for i, mid in enumerate(entities):
        row = by_id[mid]
        raw_n = raw_counts[mid]
        if row["raw_n"] != raw_n or row["observed"] is not bool(raw_n) or row["authors_n"] != len(authors[mid]):
            errors.append(f"{label}/{mid} direct support disagrees with evidence")
        for field, expected in (("weighted_wins", wins[i]), ("weighted_losses", losses[i]),
                                ("weighted_n", wins[i] + losses[i])):
            if not finite_number(row[field]) or abs(row[field] - expected) > WEIGHT_TOL:
                errors.append(f"{label}/{mid} {field} differs from independent weighting")
        if elo[mid] != row["elo"] or beta[mid] != row["beta"]:
            errors.append(f"{label}/{mid} leaderboard and score maps differ")
        rank, low, high, p = (row[k] for k in ("rank", "rank_low", "rank_high", "prob_rank_1"))
        if rank is None:
            numeric = ("elo", "beta", "elo_ci_low", "elo_ci_high", "elo_se_fisher", "rank_low", "rank_high",
                       "prob_rank_1", "rank_without_largest_thread", "thread_rank_low", "thread_rank_high")
            if elo[mid] is not None or beta[mid] is not None or any(row.get(k) is not None for k in numeric):
                errors.append(f"{label}/{mid} unranked with numerical results")
        else:
            if (type(rank) is not int or not 1 <= rank <= len(active) or not raw_n
                    or not all(finite_number(v) for v in (row["elo"], row["beta"]))):
                errors.append(f"{label}/{mid} invalid rank/score or score with no evidence")
            else:
                # Rounded equal Elo can conceal a very small difference. Do
                # not impose a tie break beyond what stored precision allows.
                rank_lo, rank_hi = bands[row["elo"]]
                if not rank_lo <= rank <= rank_hi:
                    errors.append(f"{label}/{mid} rank is inconsistent with saved Elo")
            if kept:
                if (type(low) is not int or type(high) is not int or not 1 <= low <= high <= len(active)
                        or not finite_number(p) or not 0 <= p <= 1):
                    errors.append(f"{label}/{mid} invalid rank interval or first-place share")
                else:
                    share += p
            elif any(value is not None for value in (low, high, p, row.get("elo_ci_low"), row.get("elo_ci_high"))):
                errors.append(f"{label}/{mid} reported bootstrap uncertainty without retained draws")
        if raw_n and not (1 <= row["threads_n"] <= raw_n and 1 <= row["largest_thread_n"] <= raw_n):
            errors.append(f"{label}/{mid} invalid discussion count")
        if elo[mid] is not None and not finite_number(elo[mid]):
            valid_elo = False
            errors.append(f"{label}/{mid} nonfinite Elo")
    if kept and (not active or abs(share - 1) > max(1e-5, len(active) * .5e-6 + 1e-10)):
        errors.append(f"{label} retained draws have no valid first-place distribution")
    audit_intervals(label, fit, active, errors)

    if not valid_elo:
        return None
    difference = scipy_difference(arena, pairs, fit, lam, hl, entities, W=W)
    if difference > .05:
        errors.append(f"{label} independent SciPy BT Elo diff={difference:.4f} > 0.05")
    return difference


def read_judgments(pairs, raw, errors, *, arena="llm"):
    axes = PERSONAL_AXES if arena == "personal" else llm_history.PRIMARY_AXES
    entries = {}
    by_id = {row["pair_id"]: row for row in pairs}
    n_errors = len(errors)
    for label in raw:
        pid = label.get("pair_id") if isinstance(label, dict) else None
        if not isinstance(pid, str) or pid not in by_id or pid in entries:
            errors.append(f"[{arena}] duplicate, missing or unknown judgment ID {pid!r}")
            continue
        judgments = {k: v for k, v in label.items() if k != "pair_id"}
        entries[pid] = judgments
        try:
            llm_history.validate_primary(by_id[pid], judgments, axes=axes)
        except ValueError as err:
            errors.append(f"[{arena}] {err}")
    if entries.keys() != by_id.keys():
        errors.append(f"[{arena}] judgment IDs must match comparisons one-to-one")
    return entries if len(errors) == n_errors else None


def audit_llm_judgments(pairs, result, errors, report) -> None:
    labels = read_judgments(pairs, load_jsonl(REPO_ROOT / "llm" / "data" / "judgments.jsonl", strict=True), errors)
    if labels is None:
        return
    audit = {}
    for key in JUDGMENTS:
        projected = []
        counts = Counter()
        for row in pairs:
            answer = labels[row["pair_id"]][key]
            counts[answer] += 1
            if answer not in (None, "mixed"):
                y = 0.5 if answer == "tie" else float(answer == row["model_a"])
                projected.append(dict(row, outcome=y))
        fit = result["fits"][key]
        expected = dict(raw_quotes=len(projected), ties=counts["tie"], mixed=counts["mixed"], unreported=counts[None])
        if (any(fit["sample_counts"].get(k) != v for k, v in expected.items())
                or fit["sample_counts"].get("not_reviewed", 0) != 0):
            errors.append(f"[llm/{key}] answer counts disagree with judgments")
        difference = audit_fresh_fit(key, projected, fit, .05 if key == "quality" else .08, errors)
        audit[key] = {**expected, "scipy_max_elo_diff": round(difference, 6) if difference is not None else None}
    report["llm_judgments"] = audit


def audit_personal(pairs, result, errors, report):
    """Reconstruct each question and deployment from the source, before sharing comment weights."""
    path = REPO_ROOT / "personal" / "data" / "judgments.jsonl"
    labels = read_judgments(pairs, load_jsonl(path, strict=True), errors, arena="personal")
    if labels is None:
        return None
    groups = {key: [k for k, v in AGENTS.items() if v["deployment"] == key]
              for key in ("managed", "self_hosted")}
    dates = sorted(r["created_at"][:10] for r in pairs)
    primary = Counter(r["axis"] for r in pairs)
    if (result["entities"] != list(AGENTS) or result["meta"] != AGENTS or result["deployments"] != groups
            or result["rank_min_authors"] != 5 or parse_ts(result["t_ref"]) != PERSONAL_T_REF_TS
            or result["window"] != ([dates[0], dates[-1]] if dates else [None, None])
            or result["primary_counts"] != {k: primary[k] for k in PERSONAL_AXES}):
        errors.append("[personal] roster, window, primary counts or eligibility rule mismatch")
    audit = {}
    within = {}
    for dep, entities in {"all": list(AGENTS), **groups}.items():
        sample = [r for r in pairs if r["model_a"] in entities and r["model_b"] in entities]
        if dep != "all":
            within[dep + "_within"] = len(sample)
        for key in ("all", *PERSONAL_AXES):
            projected, expected = sample, {}
            if key != "all":
                projected = []
                counts = Counter()
                for row in sample:
                    answer = labels[row["pair_id"]][key]
                    counts[answer] += 1
                    if answer not in (None, "mixed"):
                        y = .5 if answer == "tie" else float(answer == row["model_a"])
                        projected.append(dict(row, outcome=y))
                expected = dict(ties=counts["tie"], mixed=counts["mixed"], unreported=counts[None])
            for period, hl in (("inf", None), ("90", 90.)):
                name = f"{dep}_{key}_{period}"
                fit = result["fits"][name]
                if any(fit["sample_counts"].get(k) != n for k, n in expected.items()):
                    errors.append(f"[personal/{name}] answer counts disagree with judgments")
                diff = audit_fresh_fit(name, projected, fit, .02 if key == "all" else .08,
                                       errors, arena="personal", entities=entities, hl=hl)
                audit[name] = {"raw_quotes": len(projected), **expected,
                               "scipy_max_elo_diff": round(diff, 6) if diff is not None else None}
    within["cross_tier"] = len(pairs) - sum(within.values())
    if within != result["deployment_counts"] or audit.keys() != result["fits"].keys():
        errors.append("[personal] inconsistent deployment counts or fit keys")
    report["personal_judgments"] = audit
    return audit["all_all_inf"]["scipy_max_elo_diff"]


def audit_report_rows(arena: str, fit: dict[str, Any], errors: list[str]) -> None:
    """Keep the published count, score and uncertainty columns in sync."""
    rows = fit["leaderboard"]
    report = (REPO_ROOT / arena / "README.md").read_text(encoding="utf-8")
    summary = (REPO_ROOT / "README.md").read_text(encoding="utf-8")

    def interval(row):
        if row["rank_low"] == row["rank_high"]:
            return str(row["rank_low"])
        return f"{row['rank_low']}–{row['rank_high']}"

    counts = fit["sample_counts"]
    leader = rows[0]
    expected = (
        f"]({arena}/README.md) | {counts['raw_quotes']} | {counts['unique_authors']} | {counts['threads']} "
        f"| {leader['label']} | {interval(leader)} | {leader['prob_rank_1']:.0%} |"
    )
    if expected not in summary:
        errors.append(f"[{arena}] stale summary in README.md")
    for row in rows:
        if row["rank"] is None:
            continue
        expected = (f"| {row['rank']} | {row['label']} | {row['raw_n']} | {row['authors_n']} "
                    f"| {row['threads_n']} | {row['elo']:.0f} | {interval(row)} |")
        if expected not in report:
            errors.append(f"[{arena}] stale leaderboard row for {row['id']} in report")


def audit_arena(arena: str, report: dict[str, Any]) -> None:
    spec = ARENA_SPECS[arena]
    entities = spec["entities"]
    ent_set = set(entities)
    pairs_path = REPO_ROOT / arena / "data" / "pairs_hn.jsonl"
    raw_path = REPO_ROOT / arena / "evidence" / "hn_raw.jsonl"
    res_path = REPO_ROOT / arena / "outputs" / "arena_results.json"

    fresh = arena in FRESH_ARENAS
    pairs = load_jsonl(pairs_path, strict=fresh)
    raw_recs = load_jsonl(raw_path, strict=fresh)
    raw_by_id = {str(r.get("objectID")): r for r in raw_recs if r.get("objectID") is not None}
    errors: list[str] = []
    if fresh and (len(raw_by_id) != len(raw_recs) or any(not llm_history.hn_id(r.get("objectID")) for r in raw_recs)):
        errors.append(f"[{arena}] missing, invalid or duplicate archived HN IDs")
    ent_counts = Counter()
    url_counts: Counter[str] = Counter()
    seen_pids = set()
    seen_pairs = set()
    prov_misses = 0

    for idx, r in enumerate(pairs):
        pid = r.get("pair_id", f"row_{idx}")
        if fresh:
            oid = llm_history.comment_id(r.get("url"))
            try:
                if arena == "personal":
                    llm_history.validate_fresh_row(
                        r, raw_by_id.get(oid), AGENTS, axes=PERSONAL_AXES,
                        start=datetime(2026, 1, 1, tzinfo=timezone.utc), stop=PERSONAL_STOP,
                    )
                else:
                    llm_history.validate_fresh_row(r, raw_by_id.get(oid), RELEASES)
            except ValueError as err:
                prov_misses += 1
                errors.append(f"[{arena}] {err}")
                continue
            if pid in seen_pids:
                errors.append(f"[{arena}] duplicate pair_id {pid}")
            seen_pids.add(pid)
            pair = tuple(sorted((r["model_a"], r["model_b"])))
            for e in pair:
                for pat in spec.get("red_flags", {}).get(e, []):
                    if re.search(pat, r["quote"], re.I):
                        errors.append(f"[{arena}] {pid} disambiguation flag {e} /{pat}/")
            pair_key = (oid, *pair)
            if pair_key in seen_pairs:
                errors.append(f"[{arena}] {pid} repeated unordered pair on {r['url']}")
            seen_pairs.add(pair_key)
            ent_counts.update(pair)
            url_counts[r["url"]] += 1
            continue
        if pid in seen_pids:
            errors.append(f"[{arena}] duplicate pair_id {pid}")
        seen_pids.add(pid)
        if r.get("platform") != "hn":
            errors.append(f"[{arena}] {pid} non-HN platform {r.get('platform')}")
        ma, mb = r.get("model_a"), r.get("model_b")
        if ma not in ent_set or mb not in ent_set or ma == mb:
            errors.append(f"[{arena}] {pid} invalid pair ({ma}, {mb})")
        else:
            ent_counts[ma] += 1
            ent_counts[mb] += 1
        out = r.get("outcome")
        if out not in (0.0, 0.5, 1.0, 0, 1):
            errors.append(f"[{arena}] {pid} invalid outcome {out}")
        oid = extract_hn_id(r.get("url", ""))
        if not oid:
            errors.append(f"[{arena}] {pid} invalid HN URL {r.get('url')}")
        url_key = f"https://news.ycombinator.com/item?id={oid}" if oid else str(r.get("url") or "").strip()
        if url_key:
            url_counts[url_key] += 1
        if "story_title" not in r or not isinstance(r.get("story_title"), str):
            errors.append(f"[{arena}] {pid} missing or non-string story_title: {r.get('story_title')!r}")
        dt = str(r.get("created_at", ""))[:10]
        if ma in spec["launch_dates"] and mb in spec["launch_dates"]:
            floor = max(spec["launch_dates"][ma], spec["launch_dates"][mb])
            if dt < floor:
                errors.append(f"[{arena}] {pid} date {dt} < floor {floor} for ({ma}, {mb})")
        q = r.get("quote", "")
        if len(q) > 500 or not q.strip():
            errors.append(f"[{arena}] {pid} bad quote length {len(q)}")
        raw_item = raw_by_id.get(oid or "")
        ok_prov = False
        if raw_item is None or raw_item["url"] != r["url"]:
            errors.append(f"[{arena}] {pid} missing exact HN item")
        else:
            if parse_ts(raw_item["created_at"]) != parse_ts(r["created_at"]):
                errors.append(f"[{arena}] {pid} timestamp differs from evidence")
            if str(raw_item.get("author")).lower() != str(r.get("author")).lower():
                errors.append(f"[{arena}] {pid} author differs from evidence")
            if not str(raw_item.get("story_id")).isdigit():
                errors.append(f"[{arena}] {pid} missing archived discussion")
            ok_prov = check_quote_in_text(q, raw_item.get("text", ""))
        if not ok_prov:
            prov_misses += 1
            if prov_misses <= 10:
                errors.append(f"[{arena}] {pid} quote provenance NOT_FOUND: {q[:90]!r}")

        # Disambiguation checks
        q_low = q.lower()
        for e in (ma, mb):
            for pat in spec["red_flags"].get(e, []):
                if re.search(pat, q_low):
                    errors.append(f"[{arena}] {pid} disambiguation flag {e} /{pat}/")

        if arena == "harness":
            if r.get("comparison_scope") not in ("same_model", "harness_ux", "bundled"):
                errors.append(f"[harness] {pid} bad comparison_scope {r.get('comparison_scope')}")
            valid_llm = set(LLM_ECOSYSTEMS) | {"agnostic"}
            if r.get("llm_a") not in valid_llm or r.get("llm_b") not in valid_llm:
                errors.append(f"[harness] {pid} bad llm_a/llm_b ({r.get('llm_a')}, {r.get('llm_b')})")
        elif arena == "lang":
            if r.get("criterion") not in ("overall", "velocity", "performance", "safety"):
                errors.append(f"[lang] {pid} bad criterion {r.get('criterion')}")

    over_2_urls = {u: c for u, c in url_counts.items() if c > 2}
    if not fresh and over_2_urls:
        top_over = dict(sorted(over_2_urls.items(), key=lambda kv: (-kv[1], kv[0]))[:10])
        errors.append(f"[{arena}] {len(over_2_urls)} HN comment URLs exceed max 2 pairs/URL: {top_over}")

    if arena == "personal" and {r["url"] for r in raw_recs} != set(url_counts):
        errors.append("[personal] evidence must exactly match the scored comments")
    if fresh and errors:
        report["arenas"][arena] = {"pair_count": len(pairs), "provenance_misses": prov_misses, "errors": errors}
        report["errors"].extend(errors)
        return  # Never fit or load an invalid corpus into the explorer.
    if not fresh:
        under_15 = [e for e in entities if ent_counts[e] < 15]
        if under_15:
            errors.append(f"[{arena}] contenders with <15 comparisons: { {e: ent_counts[e] for e in under_15} }")

    # Independent SciPy BT check against saved JSON
    res_json = json.loads(res_path.read_text(encoding="utf-8"))
    if arena == "llm":
        fit_blk = res_json["observed"]
        dates = [datetime.fromtimestamp(parse_ts(r["created_at"]), timezone.utc).date().isoformat() for r in pairs]
        if (res_json.get("entities") != entities or res_json.get("meta") != RELEASES
                or res_json.get("window") != ([min(dates), max(dates)] if dates else [])):
            errors.append("[llm] saved release metadata or observed window differs from the rebuild")
        if fit_blk["sample_counts"].get("quality_only", 0) != 0:
            errors.append("[llm] saved results include legacy quality-only rows")
        max_diff = audit_fresh_fit("all", pairs, fit_blk, .02, errors)
        audit_llm_judgments(pairs, res_json, errors, report)
    elif arena == "harness":
        fit_blk = res_json["fits"]["raw_bundled"]["180"]
        hl = 180.0
        # Check Fisher SEs on model halo theta
        adj180 = res_json["fits"]["model_adjusted"]["180"]
        max_theta_se = max(v["se_fisher_logodds"] for v in adj180["model_halo"].values())
        report[f"{arena}_max_theta_se_180d"] = max_theta_se
        if max_theta_se > 1.0:
            errors.append(f"[harness] model halo max Fisher SE = {max_theta_se:.3f} > 1.0")
    elif arena == "personal":
        fit_blk = res_json["fits"]["all_all_inf"]
        max_diff = audit_personal(pairs, res_json, errors, report)
    else:
        fit_blk = res_json["fits"]["all_inf"]
        hl = None

    # Strong connectivity concerns the finite *unpenalized* estimate. For
    # In fresh ridge fits it is diagnostic only, not an eligibility gate.
    if not fresh and not fit_blk["diagnostics"]["strongly_connected"]:
        errors.append(f"[{arena}] directed win graph is NOT strongly connected!")

    with res_path.with_name("arena_leaderboard.csv").open(encoding="utf-8") as fh:
        exported = list(csv.DictReader(fh))
    # The harness export is ordered by the adjusted model. Its independent
    # Bradley–Terry check below uses the unadjusted data.
    exported_fit = adj180 if arena == "harness" else fit_blk
    if arena != "llm" and exported_fit["bootstrap_B"] == 2000:
        audit_report_rows(arena, exported_fit, errors)
    if len(exported) != len(exported_fit["leaderboard"]):
        errors.append(f"[{arena}] CSV row count differs from JSON")
    if arena == "llm":
        by_view = {key: {r["id"]: r for r in res_json["fits"][key]["leaderboard"]} for key in JUDGMENTS}
    for row, entry in zip(exported, exported_fit["leaderboard"]):
        fields = {key: entry[key] for key in ("label", "rank", "rank_low", "rank_high", "prob_rank_1", "threads_n",
                                             "largest_thread_id", "largest_thread_n", "rank_without_largest_thread")}
        if arena == "llm":
            mid = entry["id"]
            fields.update(model_id=mid, observed_elo=entry["elo"], raw_quotes_n=entry["raw_n"])
            for key in JUDGMENTS:
                if mid in by_view[key]:
                    fields[f"{key}_elo"] = by_view[key][mid]["elo"]
                    fields[f"{key}_n"] = by_view[key][mid]["raw_n"]
        elif arena == "personal":
            mid = entry["id"]
            dep = AGENTS[mid]["deployment"]
            fields.update(agent_id=mid, deployment=dep, all_elo=entry["elo"], raw_quotes_n=entry["raw_n"],
                          unique_authors_n=entry["authors_n"],
                          recent_90d_elo=res_json["fits"]["all_all_90"]["elo_by_id"][mid],
                          tier_only_elo=res_json["fits"][f"{dep}_all_inf"]["elo_by_id"][mid])
            for key in PERSONAL_AXES:
                fields[f"{key}_elo"] = res_json["fits"][f"all_{key}_inf"]["elo_by_id"][mid]
        for key, value in fields.items():
            if row.get(key) != str(value if value is not None else ""):
                errors.append(f"[{arena}] CSV differs from JSON for {entry['id']} {key}")

    if not fresh:
        max_diff = scipy_difference(arena, pairs, fit_blk, .02, hl)
        if max_diff > 0.05:
            errors.append(f"[{arena}] independent SciPy BT Elo diff={max_diff:.4f} > 0.05")

    report["arenas"][arena] = {
        "pair_count": len(pairs),
        "unique_urls": len(url_counts),
        "max_pairs_per_url": max(url_counts.values(), default=0),
        "unique_authors": fit_blk["sample_counts"]["unique_authors"],
        "min_contender_n": min((ent_counts[e] for e in entities), default=0),
        "contender_counts": {e: ent_counts[e] for e in entities},
        "provenance_misses": prov_misses,
        "strongly_connected": fit_blk["diagnostics"]["strongly_connected"],
        "scipy_max_elo_diff": round(max_diff, 6) if max_diff is not None else None,
        "errors": errors,
    }
    if errors:
        report["errors"].extend(errors)


def audit_html_and_js_parity(report: dict[str, Any]) -> None:
    html_path = REPO_ROOT / "docs" / "index.html"
    txt = html_path.read_text(encoding="utf-8")

    # Check zero external CDN links
    cdn_hits = re.findall(r"""(?:src|href)\s*=\s*["']https?://(?!github\.com/spoj/anecdata-arena|news\.ycombinator\.com)[^"']+["']""", txt)
    if cdn_hits:
        report["errors"].append(f"External CDN/URL found in docs/index.html: {cdn_hits[:5]}")

    # Extract embedded JSON & script and execute JS solvers in Node.js for exact parity!
    m_json = re.search(r'<script id="arena-data" type="application/json">(.*?)</script>', txt, re.S)
    m_js = re.findall(r"<script>(.*?)</script>", txt, re.S)
    if not m_json or not m_js:
        report["errors"].append("Failed to locate embedded JSON or JS script in docs/index.html")
        return

    parsed_data = json.loads(m_json.group(1))
    # The category routes differ only in which tab is initially selected.
    for arena in (*ARENA_SPECS, "decision"):
        route = REPO_ROOT / "docs" / arena / "index.html"
        if not route.is_file() or route.read_text(encoding="utf-8") != txt.replace(
            'data-start="llm"', f'data-start="{arena}"', 1
        ):
            report["errors"].append(f"Missing or stale category page for {arena}")
    if any(token in m_js[-1] for token in ("daily_driver", "rum_3factor", "gamma_cost")):
        report["errors"].append("Outdated scenario controls in the explorer")

    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import build_arena as ba

    records, saved = {}, {}
    for name, spec in ARENA_SPECS.items():
        folder = REPO_ROOT / name
        records[name] = ba.load_personal_rows() if name == "personal" else ba.load_hn_pairs(
            folder / "data" / "pairs_hn.jsonl", spec["entities"],
        )
        saved[name] = json.loads((folder / "outputs" / "arena_results.json").read_text(encoding="utf-8"))
    llm = records["llm"]
    ba.attach_judgments(llm, REPO_ROOT / "llm" / "data" / "judgments.jsonl")
    last_ts = max((r["created_ts"] for r in llm), default=0.0)
    for r in llm:
        r["age_days"] = round((last_ts - r["created_ts"]) / 86400, 4)
    data = ba.explorer_data(*(part for name in ARENA_SPECS for part in (saved[name], records[name])))
    if parsed_data != data or ba.render_editorial_html(data) != txt:
        report["errors"].append("Generated HTML differs from current source, labels or results")
    for mid, meta in RELEASES.items():
        for field in ("family", "family_label"):
            if parsed_data["llm"]["meta"][mid].get(field) != meta.get(field):
                report["errors"].append(f"Explorer {field} differs from release catalogue for {mid}")
    # This category has direct tallies, no fitted scores. Node independently
    # counts judgments from displayed reports for every pair in both orders.
    decisions = data["decision"]
    outputs = REPO_ROOT / "decision" / "outputs"
    summary = json.loads((outputs / "arena_results.json").read_text(encoding="utf-8"))
    if summary != {k: decisions[k] for k in ("title", "meta", "window", "views")}:
        report["errors"].append("Stale decision model results")
    with (outputs / "matchups.csv").open(encoding="utf-8") as f:
        if list(csv.reader(f)) != [list(map(str, row)) for row in ba.decision.csv_rows(decisions["views"])]:
            report["errors"].append("Stale decision model matchup CSV")
    report["arenas"]["decision"] = {
        k: {field: view[field] for field in ("comparisons", "notes", "authors", "comments", "threads")}
        for k, view in decisions["views"].items()
    }
    for key, rows in (("all", llm), ("quality", ba.llm_criterion(llm, "quality"))):
        view = data["llm"]["views"][key]
        if view["gaps"] != ba.llm_history.release_gaps(RELEASES, rows):
            report["errors"].append(f"Stale release gap counts in {key}")
        if (sum(b["possible"] for b in view["gaps"]) != math.comb(len(RELEASES), 2)
                or sum(b["comparisons"] for b in view["gaps"]) != len(rows)):
            report["errors"].append(f"Release gaps do not partition the model pairs and comparisons in {key}")
    # The fresh views, including empty fields, were audited independently above.
    for name in (name for name in ARENA_SPECS if name not in FRESH_ARENAS):
        arena = data[name]
        for key, view in arena["views"].items():
            rows = view["leaderboard"]
            active = [r for r in rows if r["rank"] is not None]
            if not (0 < view["bootstrap_kept"] <= view["bootstrap_B"]):
                report["errors"].append(f"{name}/{key} has no comparable resamples")
            if abs(sum(r["prob_rank_1"] or 0 for r in active) - 1) > 1e-5:
                report["errors"].append(f"{name}/{key} first-place shares do not sum to one")
            for r in rows:
                if r["rank"] is None:
                    if any(r[k] is not None for k in ("rank_low", "rank_high", "prob_rank_1", "elo")):
                        report["errors"].append(f"{name}/{key}/{r['id']} unranked with numerical results")
                    continue
                if not (1 <= r["rank_low"] <= r["rank_high"] <= len(active)):
                    report["errors"].append(f"{name}/{key}/{r['id']} invalid rank interval")
                if not (1 <= r["threads_n"] <= r["raw_n"] and 1 <= r["largest_thread_n"] <= r["raw_n"]):
                    report["errors"].append(f"{name}/{key}/{r['id']} invalid discussion count")

    proc = subprocess.run(["node", str(REPO_ROOT / "scripts" / "test_explorer.js")],
                          capture_output=True, text=True, check=False)
    if proc.returncode:
        report["errors"].append(f"Node explorer test failed: {proc.stderr[:600]}")
        return
    checked = json.loads(proc.stdout)
    report["explorer_rows"] = checked["checked"]
    report["explorer_matchups"] = checked["matchups"]
    ref = {}
    for name in ARENA_SPECS:
        arena = data[name]
        for key in arena["views"]:
            rows = records[name]
            if key == "adjusted":
                joint = ba.fit_joint_harness_newton(ba._harness_group_arrays(rows, 180.0))
                ref["harness/adjusted"] = joint["beta"]
                ref["harness/theta"] = joint["theta"]
                continue
            if key != "all":
                if name in FRESH_ARENAS:
                    rows = ba.criterion_rows(rows, key)
                else:
                    field = "comparison_scope" if name == "harness" else "criterion"
                    rows = [r for r in rows if r[field] == key]
            lam = ba.PRIMARY_LAMBDA if key == "all" else ba.QUALITY_LAMBDA if key == "quality" else ba.SUBSET_LAMBDA
            W, _, _ = ba.build_win_matrix(
                rows, arena["entities"], 180.0 if name == "harness" else None,
                llm_comment_budget=name == "llm", personal_comment_budget=name == "personal",
            )
            if name in FRESH_ARENAS:
                view = arena["views"][key]
                weight = view["sample_counts"]["effective_weight"]
                published = {r["id"] for r in view["leaderboard"] if r["rank"] is not None}
                if (saved[name].get("rank_min_authors") != 5 or
                        published != five_author_component(rows, arena["entities"], W)):
                    report["errors"].append(f"{name}/{key} differs from independently selected five-author field")
                if (abs(float(W.sum()) - weight) > WEIGHT_TOL
                        or abs(checked[f"{name}_weights"][key] - weight) > WEIGHT_TOL):
                    report["errors"].append(f"{name}/{key} effective weight differs from the saved result")
            ref[f"{name}/{key}"] = ba.fit_bt_newton(W, lam=lam)["beta"]
    W, _, _ = ba.build_win_matrix(records["personal"], ba.PERSONAL_MODELS, 90., personal_comment_budget=True)
    if abs(checked["personal_weights"]["all_90"] - float(W.sum())) > WEIGHT_TOL:
        report["errors"].append("personal/all_90 effective weight differs from the reference")
    ref["personal/all_90"] = ba.fit_bt_newton(W)["beta"]

    parity = {}
    for key, beta in ref.items():
        diff = float(np.max(np.abs(beta - np.array(checked["betas"][key]))))
        parity[key] = diff
        if not math.isfinite(diff) or diff > 1e-8:
            report["errors"].append(f"JS vs Python beta parity failed for {key}: {diff:.3g}")
        name, view_name = key.split("/")
        if view_name in data[name]["views"]:
            by_id = dict(zip(data[name]["entities"], beta))
            for row in data[name]["views"][view_name]["leaderboard"]:
                expected = ELO_BASE + ELO_SCALE * by_id[row["id"]]
                if row["rank"] is not None and abs(row["elo"] - expected) > .00501:
                    report["errors"].append(f"{key}/{row['id']} displayed Elo differs from recomputed fit")
    report["js_parity"] = {
        "max_beta_diff_by_view": parity,
        "llm_max_beta_diff": parity["llm/all"],
        "cdn_hits": len(cdn_hits),
        "html_bytes": len(txt.encode("utf-8")),
    }


def audit_hygiene(report: dict[str, Any]) -> None:
    bad_paths = []
    secrets = []
    abs_re = re.compile(r"(?:C:\\Users\\|/home/spoj/)")
    sec_toks = ["ghp_", "github_pat_", "sk-ant-", "sk-proj-", "AIzaSy"]
    for p in REPO_ROOT.rglob("*"):
        if ".git" in p.parts or not p.is_file():
            continue
        if p.suffix not in {".py", ".md", ".html", ".json", ".csv", ".jsonl", ".js", ".css"}:
            continue
        if p.name == "verify_all.py":
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if abs_re.search(txt):
            bad_paths.append(str(p.relative_to(REPO_ROOT)))
        for tok in sec_toks:
            if tok in txt:
                secrets.append(f"{p.relative_to(REPO_ROOT)}:{tok}")
    if bad_paths:
        report["errors"].append(f"Absolute user paths leaked into repo: {bad_paths}")
    if secrets:
        report["errors"].append(f"Potential secrets leaked into repo: {secrets}")
    # Check non-HN files truly removed
    for forbidden in ["llm/data/pairs_reddit.jsonl", "llm/data/pairs_web.jsonl", "llm/evidence/reddit_raw.jsonl", "llm/evidence/web_raw.jsonl"]:
        if (REPO_ROOT / forbidden).exists():
            report["errors"].append(f"Non-HN file still present: {forbidden}")
    # Check relative links in READMEs
    missing_links = []
    for subdir in ("", "llm", "llm/data", "llm/history", "decision", "harness", "personal", "personal/data", "lang"):
        rmd = REPO_ROOT / subdir / "README.md"
        if not rmd.exists():
            report["errors"].append(f"Missing README: {rmd.relative_to(REPO_ROOT)}")
            continue
        txt = rmd.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)]+)\)", txt):
            if target.startswith(("http://", "https://", "#", "mailto:")):
                continue
            tpath = (rmd.parent / target.split("#")[0]).resolve()
            if not tpath.exists():
                missing_links.append(f"{rmd.relative_to(REPO_ROOT)} -> {target}")
    if missing_links:
        report["errors"].append(f"Broken README relative links: {missing_links}")
    report["hygiene"] = {"abs_path_leaks": bad_paths, "secret_leaks": secrets, "missing_links": missing_links}


def main() -> int:
    report: dict[str, Any] = {"arenas": {}, "errors": []}
    for arena in ("llm", "harness", "personal", "lang"):
        audit_arena(arena, report)
    if not any(report["arenas"][name]["errors"] for name in FRESH_ARENAS):
        audit_html_and_js_parity(report)
    audit_hygiene(report)
    report["overall_passed"] = (len(report["errors"]) == 0)
    print(json.dumps(report, indent=2))
    return 0 if report["overall_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
