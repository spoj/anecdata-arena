#!/usr/bin/env python3
"""Unified HN-Only Anecdata Arena statistical pipeline & editorial HTML generator.

Builds 4 independent HN-only arenas with domain-tailored statistical models:
  1. llm/      — 11 Dec-2026 LLMs: Bradley-Terry + Two-Step 3-Factor (Quality, Speed, Cost) RUM
  2. harness/  — 10 Coding Agent Harnesses: Exponential Time Decay + Model-Halo Conditional Logit
  3. personal/ — 7 Personal / Always-On Agents: Criterion Slicing + Recency Decay + Deployment Views
  4. lang/     — 10 Programming Languages: Bradley-Terry + Criterion Slicing & Recency Decay

Outputs:
  - {llm,harness,personal,lang}/outputs/arena_results.json
  - {llm,harness,personal,lang}/outputs/arena_leaderboard.csv
  - docs/index.html, docs/{llm,harness,personal,lang}/index.html
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html as html_lib
import json
import math
import re
from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from scipy.special import expit, log_expit
from scipy.stats import chi2

REPO_ROOT = Path(__file__).resolve().parents[1]

ELO_BASE = 1500.0
ELO_SCALE = 400.0 / math.log(10.0)
PRIMARY_LAMBDA = 0.02
SUBSET_LAMBDA = 0.08
PURE_QUALITY_LAMBDA = 0.05
MODEL_HALO_LAMBDA = 0.25
BOOTSTRAP_B = 2000
BOOTSTRAP_SEED = 20261208

# Reference date for exponential time decay (2026-12-08 end of UTC day for original 3 arenas; 2026-12-11 for Personal Agents)
T_REF_ISO = "2026-12-08T23:59:59Z"
T_REF_TS = datetime(2026, 12, 8, 23, 59, 59, tzinfo=timezone.utc).timestamp()
PERSONAL_T_REF_ISO = "2026-12-11T23:59:59Z"
PERSONAL_T_REF_TS = datetime(2026, 12, 11, 23, 59, 59, tzinfo=timezone.utc).timestamp()

ANON_AUTHORS = {
    "", "[deleted]", "deleted", "[removed]", "removed",
    "anonymous", "anon", "unknown", "none", "null", "n/a",
}

# ---------------------------------------------------------------------------
# Arena Metadata
# ---------------------------------------------------------------------------

LLM_MODELS = [
    "gemini-4-neon",
    "gemini-4-carbon",
    "gemini-4-hydrogen",
    "claude-fable-5.2",
    "claude-opus-5.5",
    "claude-sonnet-5.5",
    "gpt-6.3-astra",
    "gpt-6.2-astra",
    "gpt-6.2-sol",
    "gpt-6-luna",
    "deepseek-v4.1-flash-1017",
]

LLM_META: dict[str, dict[str, Any]] = {
    "gemini-4-neon": {
        "label": "Gemini 4 Neon", "short": "Neon", "sub": "Google DeepMind",
        "price_output": 15.00, "price_output_promo": 15.00, "promo_before_date": None,
        "verbosity_mult": 1.05, "speed_tps": 108.0, "launch": "2026-11-18",
    },
    "gemini-4-carbon": {
        "label": "Gemini 4 Carbon", "short": "Carbon", "sub": "Google DeepMind",
        "price_output": 20.00, "price_output_promo": 10.00, "promo_before_date": "2026-12-01",
        "verbosity_mult": 1.70, "speed_tps": 38.0, "launch": "2026-10-28",
    },
    "gemini-4-hydrogen": {
        "label": "Gemini 4 Hydrogen", "short": "Hydrogen", "sub": "Google DeepMind",
        "price_output": 7.50, "price_output_promo": 7.50, "promo_before_date": None,
        "verbosity_mult": 0.90, "speed_tps": 150.0, "launch": "2026-11-12",
    },
    "claude-fable-5.2": {
        "label": "Claude Fable 5.2", "short": "Fable 5.2", "sub": "Anthropic",
        "price_output": 40.00, "price_output_promo": 40.00, "promo_before_date": None,
        "verbosity_mult": 1.85, "speed_tps": 95.0, "launch": "2026-11-09",
    },
    "claude-opus-5.5": {
        "label": "Claude Opus 5.5", "short": "Opus 5.5", "sub": "Anthropic",
        "price_output": 20.00, "price_output_promo": 20.00, "promo_before_date": None,
        "verbosity_mult": 1.20, "speed_tps": 83.0, "launch": "2026-09-22",
    },
    "claude-sonnet-5.5": {
        "label": "Claude Sonnet 5.5", "short": "Sonnet 5.5", "sub": "Anthropic",
        "price_output": 10.00, "price_output_promo": 10.00, "promo_before_date": None,
        "verbosity_mult": 1.00, "speed_tps": 107.0, "launch": "2026-09-28",
    },
    "gpt-6.3-astra": {
        "label": "GPT-6.3 Astra", "short": "6.3 Astra", "sub": "OpenAI",
        "price_output": 40.00, "price_output_promo": 40.00, "promo_before_date": None,
        # Launch-day proxies using 6.2 verbosity and announced 25% faster serving.
        "verbosity_mult": 1.55, "speed_tps": 55.0, "launch": "2026-12-11",
        "estimated_speed": True,
    },
    "gpt-6.2-astra": {
        "label": "GPT-6.2 Astra", "short": "6.2 Astra", "sub": "OpenAI",
        "price_output": 40.00, "price_output_promo": 40.00, "promo_before_date": None,
        "verbosity_mult": 1.55, "speed_tps": 44.0, "launch": "2026-11-17",
    },
    "gpt-6.2-sol": {
        "label": "GPT-6.2 Sol", "short": "6.2 Sol", "sub": "OpenAI",
        "price_output": 10.00, "price_output_promo": 10.00, "promo_before_date": None,
        "verbosity_mult": 1.15, "speed_tps": 60.0, "launch": "2026-11-17",
    },
    "gpt-6-luna": {
        "label": "GPT-6 Luna", "short": "6 Luna", "sub": "OpenAI",
        "price_output": 0.50, "price_output_promo": 0.50, "promo_before_date": None,
        "verbosity_mult": 0.95, "speed_tps": 92.0, "launch": "2026-09-22",
    },
    "deepseek-v4.1-flash-1017": {
        "label": "DeepSeek-V4.1-Flash", "short": "DS V4.1F", "sub": "DeepSeek",
        "price_output": 1.20, "price_output_promo": 1.20, "promo_before_date": None,
        "verbosity_mult": 1.00, "speed_tps": 137.0, "launch": "2026-10-17",
    },
}

for _m, _meta in LLM_META.items():
    _meta["effective_task_cost"] = round(_meta["price_output"] * _meta["verbosity_mult"], 4)
    _meta["latency_index"] = round(1000.0 * _meta["verbosity_mult"] / _meta["speed_tps"], 4)

HARNESS_MODELS = [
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

HARNESS_META: dict[str, dict[str, Any]] = {
    "claude-code": {"label": "Claude Code", "short": "Claude Code", "sub": "Anthropic · CLI · 1P Claude", "ecosystem": "anthropic", "launch": "2025-02-24"},
    "codex": {"label": "Codex", "short": "Codex", "sub": "OpenAI · CLI/Cloud · 1P GPT", "ecosystem": "openai", "launch": "2025-04-16"},
    "antigravity": {"label": "Antigravity", "short": "Antigravity", "sub": "Google · IDE/CLI · 1P Gemini", "ecosystem": "google", "launch": "2025-11-18"},
    "pi": {"label": "Pi", "short": "Pi", "sub": "Mario Zechner · OSS CLI · BYOK", "ecosystem": "agnostic", "launch": "2025-11-01"},
    "opencode": {"label": "OpenCode", "short": "OpenCode", "sub": "SST · OSS TUI/CLI · BYOK", "ecosystem": "agnostic", "launch": "2025-05-01"},
    "cursor": {"label": "Cursor", "short": "Cursor", "sub": "Anysphere · AI IDE · Multi-model", "ecosystem": "agnostic", "launch": "2025-02-24"},
    "windsurf": {"label": "Windsurf", "short": "Windsurf", "sub": "Cognition · AI IDE · Multi-model", "ecosystem": "agnostic", "launch": "2025-02-24"},
    "aider": {"label": "Aider", "short": "Aider", "sub": "OSS · Git-native CLI · BYOK", "ecosystem": "agnostic", "launch": "2025-02-24"},
    "cline": {"label": "Cline", "short": "Cline", "sub": "OSS · VS Code Ext · BYOK", "ecosystem": "agnostic", "launch": "2025-02-24"},
    "copilot": {"label": "GitHub Copilot", "short": "Copilot", "sub": "GitHub · IDE Agent · Multi-model", "ecosystem": "agnostic", "launch": "2025-02-24"},
}

LLM_ECOSYSTEMS = ["anthropic", "openai", "google", "oss_other"]
LLM_ECO_TO_IDX = {e: i for i, e in enumerate(LLM_ECOSYSTEMS)}
E_ECO = len(LLM_ECOSYSTEMS)

LANG_MODELS = [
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

LANG_META: dict[str, dict[str, Any]] = {
    "rust": {"label": "Rust", "short": "Rust", "sub": "Systems · Static · Ownership"},
    "go": {"label": "Go", "short": "Go", "sub": "Backend/Infra · Static · GC"},
    "python": {"label": "Python", "short": "Python", "sub": "General/ML · Dynamic · GC"},
    "typescript": {"label": "TypeScript", "short": "TypeScript", "sub": "Full-stack · Structural types · GC"},
    "zig": {"label": "Zig", "short": "Zig", "sub": "Systems · Static · Manual"},
    "c": {"label": "C", "short": "C", "sub": "Systems · Static · Manual"},
    "cpp": {"label": "C++", "short": "C++", "sub": "Systems · Static · RAII"},
    "csharp": {"label": "C#", "short": "C#", "sub": ".NET · Static · GC"},
    "java": {"label": "Java", "short": "Java", "sub": "JVM · Static · GC"},
    "kotlin": {"label": "Kotlin", "short": "Kotlin", "sub": "JVM/Multiplatform · Static · GC"},
}

PERSONAL_MODELS = [
    "dots",
    "duet",
    "grokbot",
    "muse",
    "openclaw",
    "hermes",
    "claude-code",
]

PERSONAL_MANAGED = ["dots", "duet", "grokbot", "muse"]
PERSONAL_SELF_HOSTED = ["openclaw", "hermes", "claude-code"]

PERSONAL_META: dict[str, dict[str, Any]] = {
    "dots": {"label": "OpenAI Dots", "short": "Dots", "sub": "OpenAI · Managed Cloud · Always-on VM", "deployment": "managed", "launch": "2026-09-29"},
    "duet": {"label": "Claude Duet", "short": "Duet", "sub": "Anthropic · Managed Cloud · Proactive", "deployment": "managed", "launch": "2026-10-21"},
    "grokbot": {"label": "Grok Bot", "short": "Grok Bot", "sub": "xAI · Managed Cloud · Multi-bot VM", "deployment": "managed", "launch": "2026-08-11"},
    "muse": {"label": "Meta Muse", "short": "Muse", "sub": "Meta · Managed Cloud · Consumer VM", "deployment": "managed", "launch": "2026-09-08"},
    "openclaw": {"label": "OpenClaw", "short": "OpenClaw", "sub": "OSS · Self-Hosted · BYOK (ex-Clawdbot)", "deployment": "self_hosted", "launch": "2026-01-25"},
    "hermes": {"label": "Hermes Agent", "short": "Hermes", "sub": "Nous Research · Self-Hosted OSS · BYOK", "deployment": "self_hosted", "launch": "2026-02-25"},
    "claude-code": {"label": "Claude Code (DIY)", "short": "Claude Code", "sub": "Anthropic · DIY CLI · Cron / MCP", "deployment": "self_hosted", "launch": "2026-01-01"},
}

# Curated LLM axis -> (cost_w, lat_w, is_pure_quality)
LLM_AXIS_WEIGHTS: dict[str, tuple[float, float, bool]] = {
    "quality": (0.0, 0.0, True),
    "cost": (1.0, 0.0, False),
    "speed": (0.0, 1.0, False),
    "speed_and_cost": (1.0, 1.0, False),
}

# ---------------------------------------------------------------------------
# Helpers & General Bradley-Terry Math
# ---------------------------------------------------------------------------


def parse_iso_ts(val: str) -> float:
    s = str(val or "").strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        s += "T00:00:00+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).timestamp()


def normalize_author(author: str, url: str) -> str:
    s = (author or "").strip().lower().lstrip("@")
    if s in ANON_AUTHORS:
        return "anon_" + hashlib.sha1((url or "").encode("utf-8")).hexdigest()[:10]
    return s


def load_hn_pairs(path: Path, entities: list[str], t_ref_ts: float = T_REF_TS) -> list[dict[str, Any]]:
    # Titles can change. Use the story ID on the exact archived comment.
    stories = {}
    evidence_path = path.parents[1] / "evidence" / "hn_raw.jsonl"
    with evidence_path.open(encoding="utf-8") as evidence:
        for line in evidence:
            if line.strip():
                item = json.loads(line)
                stories[item["url"]] = item["story_id"]
    ent_set = set(entities)
    rows: list[dict[str, Any]] = []
    seen_url_pair: set[tuple[str, str, str]] = set()
    with path.open("r", encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, start=1):
            s = line.strip()
            if not s:
                continue
            obj = json.loads(s)
            if obj.get("platform") != "hn":
                raise ValueError(f"{path}:{lineno}: non-HN platform {obj.get('platform')!r}")
            ma, mb = obj["model_a"], obj["model_b"]
            if ma not in ent_set or mb not in ent_set or ma == mb:
                raise ValueError(f"{path}:{lineno}: invalid pair ({ma}, {mb})")
            outcome = float(obj["outcome"])
            outcome = 0.0 if outcome < 0.25 else (0.5 if outcome < 0.75 else 1.0)
            m1, m2 = sorted((ma, mb))
            canon_y = outcome if ma == m1 else (1.0 - outcome)
            url = str(obj.get("url") or "").strip()
            key = (url, m1, m2)
            if key in seen_url_pair:
                continue
            seen_url_pair.add(key)

            ts = parse_iso_ts(obj["created_at"])
            age_days = max(0.0, (t_ref_ts - ts) / 86400.0)
            ak = normalize_author(str(obj.get("author") or ""), url)
            rec = dict(obj)
            if not str(stories.get(url)).isdigit():
                raise ValueError(f"{path}:{lineno}: missing archived thread for {url}")
            rec["story_id"] = str(stories[url])
            rec["outcome"] = outcome
            rec["sorted_pair"] = [m1, m2]
            rec["canonical_outcome"] = canon_y
            rec["created_ts"] = ts
            rec["age_days"] = round(age_days, 4)
            rec["author_cluster_id"] = f"hn:{ak}"
            rec["dedup_group_id"] = f"hn:{ak}:{m1}__vs__{m2}"
            rows.append(rec)
    return rows


def decay_weight(age_days: float, half_life_days: float | None) -> float:
    if half_life_days is None or half_life_days <= 0:
        return 1.0
    return float(2.0 ** (-age_days / half_life_days))


def build_win_matrix(
    records: list[dict[str, Any]],
    entities: list[str],
    half_life_days: float | None = None,
) -> tuple[np.ndarray, dict[str, np.ndarray], dict[str, Any]]:
    M = len(entities)
    idx_map = {e: i for i, e in enumerate(entities)}
    W = np.zeros((M, M), dtype=np.float64)
    cluster_W: dict[str, np.ndarray] = {}
    raw_counts = np.zeros((M, M, 3), dtype=np.int64)
    group_counts = np.zeros((M, M), dtype=np.int64)
    model_raw_n = np.zeros(M, dtype=np.int64)
    model_authors: list[set[str]] = [set() for _ in range(M)]

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        grouped[r["dedup_group_id"]].append(r)

    for rows in grouped.values():
        m1, m2 = rows[0]["sorted_pair"]
        i, j = idx_map[m1], idx_map[m2]
        cid = rows[0]["author_cluster_id"]

        ws = [decay_weight(r["age_days"], half_life_days) for r in rows]
        g_w = max(ws)
        w_sum = sum(ws)
        mean_y = sum(w * r["canonical_outcome"] for w, r in zip(ws, rows)) / w_sum if w_sum > 0 else 0.5

        w_ij = g_w * mean_y
        w_ji = g_w * (1.0 - mean_y)
        W[i, j] += w_ij
        W[j, i] += w_ji

        if cid not in cluster_W:
            cluster_W[cid] = np.zeros((M, M), dtype=np.float64)
        cluster_W[cid][i, j] += w_ij
        cluster_W[cid][j, i] += w_ji

        group_counts[i, j] += 1
        group_counts[j, i] += 1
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

    stats = {
        "active_raw_rows": len(records),
        "active_author_pair_votes": int(group_counts.sum() // 2),
        "active_unique_authors": len(cluster_W),
        "total_effective_weight": round(float(W.sum()), 4),
        "raw_counts": raw_counts,
        "group_counts": group_counts,
        "model_raw_n": model_raw_n,
        "model_unique_authors": np.array([len(s) for s in model_authors], dtype=np.int64),
    }
    return W, cluster_W, stats


def is_strongly_connected(W: np.ndarray, eps: float = 1e-12) -> bool:
    n = W.shape[0]
    for rev in (False, True):
        vis = [False] * n
        q = [0]
        vis[0] = True
        while q:
            u = q.pop()
            for v in range(n):
                if u == v or vis[v]:
                    continue
                val = W[v, u] if rev else W[u, v]
                if val > eps:
                    vis[v] = True
                    q.append(v)
        if not all(vis):
            return False
    return True


def helmert_basis(n: int) -> np.ndarray:
    Q = np.zeros((n, n - 1), dtype=np.float64)
    for k in range(n - 1):
        norm = math.sqrt((k + 1) * (k + 2))
        Q[: k + 1, k] = 1.0 / norm
        Q[k + 1, k] = -(k + 1) / norm
    return Q


def bt_eval(beta: np.ndarray, W: np.ndarray, lam: float) -> tuple[float, np.ndarray, np.ndarray]:
    diff = beta[:, None] - beta[None, :]
    ll = float(np.sum(W * log_expit(diff))) - 0.5 * lam * float(np.dot(beta, beta))
    p = expit(diff)
    N = W + W.T
    np.fill_diagonal(N, 0.0)
    grad = np.sum(W - N * p, axis=1) - lam * beta
    V = N * p * (1.0 - p)
    np.fill_diagonal(V, 0.0)
    H = -V
    np.fill_diagonal(H, np.sum(V, axis=1) + lam)
    return ll, grad, H


def fit_bt_newton(W: np.ndarray, lam: float = PRIMARY_LAMBDA, tol: float = 1e-12, max_iter: int = 100) -> dict[str, Any]:
    n = W.shape[0]
    sc = is_strongly_connected(W)
    if lam == 0.0 and not sc:
        return {"lambda": lam, "converged": False, "mle_finite": False, "strongly_connected": False}

    beta = np.zeros(n, dtype=np.float64)
    ones_mat = np.ones((n, n), dtype=np.float64)
    converged = False
    iters = 0
    for it in range(1, max_iter + 1):
        iters = it
        ll, grad, H = bt_eval(beta, W, lam)
        if float(np.max(np.abs(grad))) < tol:
            converged = True
            break
        H_sys = H if lam > 0.0 else (H + ones_mat)
        try:
            step = np.linalg.solve(H_sys, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H_sys + 1e-9 * np.eye(n), grad, rcond=None)[0]
        if lam == 0.0:
            step -= np.mean(step)
        slope = float(np.dot(grad, step))
        if slope <= 0.0:
            step = grad
            slope = float(np.dot(grad, step))
        alpha = 1.0
        while alpha > 1e-12:
            cand = beta + alpha * step
            if lam == 0.0:
                cand -= np.mean(cand)
            ll_new, _, _ = bt_eval(cand, W, lam)
            if ll_new >= ll + 1e-4 * alpha * slope - 1e-12 * (1.0 + abs(ll)):
                beta = cand
                break
            alpha *= 0.5
        else:
            beta = beta + alpha * step

    beta -= np.mean(beta)
    ll_pen, grad, H = bt_eval(beta, W, lam)
    ll_data, _, _ = bt_eval(beta, W, 0.0)
    g_norm = float(np.max(np.abs(grad)))
    if g_norm < max(tol, 1e-10):
        converged = True

    total_w = float(np.sum(W))
    null_ll = -total_w * math.log(2.0)
    r2 = (1.0 - ll_data / null_ll) if abs(null_ll) > 1e-12 else 0.0

    se_beta = np.full(n, np.nan, dtype=np.float64)
    try:
        Q = helmert_basis(n)
        cov_full = Q @ np.linalg.inv(Q.T @ H @ Q) @ Q.T
        se_beta = np.sqrt(np.maximum(np.diag(cov_full), 0.0))
    except np.linalg.LinAlgError:
        pass

    return {
        "lambda": lam,
        "converged": converged,
        "mle_finite": True,
        "strongly_connected": sc,
        "iterations": iters,
        "grad_inf_norm": g_norm,
        "beta_sum": float(np.sum(beta)),
        "log_likelihood": ll_data,
        "penalized_log_likelihood": ll_pen,
        "mcfadden_r2": r2,
        "beta": beta,
        "elo": ELO_BASE + ELO_SCALE * beta,
        "beta_se_fisher": se_beta,
        "elo_se_fisher": ELO_SCALE * se_beta,
    }


def fit_bt_fast(W: np.ndarray, lam: float) -> np.ndarray:
    n = W.shape[0]
    beta = np.zeros(n, dtype=np.float64)
    N = W + W.T
    np.fill_diagonal(N, 0.0)
    eye_lam = lam * np.eye(n, dtype=np.float64)
    for _ in range(35):
        p = expit(beta[:, None] - beta[None, :])
        grad = np.sum(W - N * p, axis=1) - lam * beta
        if float(np.max(np.abs(grad))) < 1e-11:
            break
        V = N * p * (1.0 - p)
        np.fill_diagonal(V, 0.0)
        H = -V + eye_lam
        np.fill_diagonal(H, np.sum(V, axis=1) + lam)
        step = np.linalg.solve(H, grad)
        ms = float(np.max(np.abs(step)))
        if ms > 4.0:
            step *= 4.0 / ms
        beta += step
    beta -= np.mean(beta)
    return beta


def connected_draws(matrices: np.ndarray, field: np.ndarray) -> np.ndarray:
    """A rank is comparable only when the entire observed field is connected.

    A path of comparisons suffices, even if the wins all go one way. The
    stronger directed condition for an unpenalized fit is checked separately.
    """
    if field.sum() < 2:
        return np.zeros(len(matrices), dtype=bool)
    edges = matrices[:, field][:, :, field] > 0
    edges |= edges.transpose(0, 2, 1)
    seen = np.zeros(edges.shape[:2], dtype=bool)
    seen[:, 0] = True
    for _ in range(edges.shape[1] - 1):
        step = (edges & seen[:, :, None]).any(axis=1)
        if not (step & ~seen).any():
            break
        seen |= step
    return seen.all(axis=1)


def position_summary(
    betas: np.ndarray, field: np.ndarray, rng: np.random.Generator,
) -> list[dict[str, Any]]:
    """Summarize comparable author draws. Break exact ties reproducibly."""
    summary = [dict(elo_ci_low=None, elo_ci_high=None, rank_low=None,
                    rank_high=None, prob_rank_1=None) for _ in field]
    if not len(betas):
        return summary
    scores = betas[:, field]
    jitter = rng.normal(0.0, 1e-13, size=scores.shape)
    ranks = np.argsort(np.argsort(-scores - jitter, axis=1), axis=1) + 1
    low, high = np.percentile(ranks, [2.5, 97.5], axis=0, method="inverted_cdf")
    elo_low, elo_high = np.percentile(ELO_BASE + ELO_SCALE * scores, [2.5, 97.5], axis=0)
    for k, i in enumerate(np.flatnonzero(field)):
        summary[i] = {
            "elo_ci_low": round(float(elo_low[k]), 2),
            "elo_ci_high": round(float(elo_high[k]), 2),
            "rank_low": int(low[k]),
            "rank_high": int(high[k]),
            "prob_rank_1": round(float((ranks[:, k] == 1).mean()), 6),
        }
    return summary


def author_draws(
    clusters: dict[str, np.ndarray], B: int, rng: np.random.Generator,
) -> tuple[np.ndarray, np.ndarray]:
    """Draw whole authors and return their multiplicities and win matrices."""
    stack = np.stack([clusters[key] for key in sorted(clusters)])
    n, m, _ = stack.shape
    counts = rng.multinomial(n, np.full(n, 1.0 / n), size=B)
    matrices = (counts @ stack.reshape(n, -1)).reshape(B, m, m)
    field = (stack.sum(axis=(0, 1)) + stack.sum(axis=(0, 2))) > 0
    keep = connected_draws(matrices, field)
    return counts[keep], matrices[keep]


def thread_sensitivity(
    records: list[dict[str, Any]], entities: list[str],
    refit: Callable[[list[dict[str, Any]]], tuple[np.ndarray, np.ndarray]],
) -> tuple[int, list[dict[str, Any]]]:
    """Drop each story once, reapplying the author cap to surviving rows."""
    counts: dict[str, Counter[str]] = {e: Counter() for e in entities}
    for r in records:
        for e in r["sorted_pair"]:
            counts[e][r["story_id"]] += 1
    field = np.array([bool(counts[e]) for e in entities])
    results = {}
    for story in sorted({r["story_id"] for r in records}):
        retained = [r for r in records if r["story_id"] != story]
        if not retained:
            continue
        W, beta = refit(retained)
        if connected_draws(W[None, :, :], field)[0]:
            # Tied scores share a place.
            results[story] = {
                e: 1 + int(np.sum(beta[field] > beta[i] + 1e-10))
                for i, e in enumerate(entities) if field[i]
            }
    summary = []
    for e, by_story in counts.items():
        largest = min(by_story, key=lambda key: (-by_story[key], key), default=None)
        ranks = [trial[e] for trial in results.values()] if by_story else []
        summary.append({
            "threads_n": len(by_story),
            "largest_thread_id": largest,
            "largest_thread_n": by_story[largest] if largest else 0,
            "rank_without_largest_thread": results.get(largest, {}).get(e),
            "thread_rank_low": min(ranks, default=None),
            "thread_rank_high": max(ranks, default=None),
        })
    return len(results), summary


def serialize_bt_fit(
    records: list[dict[str, Any]],
    entities: list[str],
    meta_map: dict[str, dict[str, Any]],
    lam: float = PRIMARY_LAMBDA,
    half_life_days: float | None = None,
    B: int = BOOTSTRAP_B,
    seed: int = BOOTSTRAP_SEED,
    check_unpenalized: bool = False,
) -> dict[str, Any]:
    W, cluster_W, stats = build_win_matrix(records, entities, half_life_days=half_life_days)
    fit = fit_bt_newton(W, lam=lam)
    unpen = fit_bt_newton(W, lam=0.0) if check_unpenalized else None
    M = len(entities)
    beta, elo = fit["beta"], fit["elo"]

    field = stats["model_raw_n"] > 0
    connected = bool(connected_draws(W[None, :, :], field)[0])
    order = sorted(range(M), key=lambda i: (not field[i], -float(beta[i]), i))
    rng = np.random.default_rng(seed)
    draws = author_draws(cluster_W, B, rng)[1] if connected else []
    positions = position_summary(np.array([fit_bt_fast(m, lam) for m in draws]), field, rng)

    def refit(retained: list[dict[str, Any]]) -> tuple[np.ndarray, np.ndarray]:
        matrix, _, _ = build_win_matrix(retained, entities, half_life_days)
        return matrix, fit_bt_fast(matrix, lam)

    thread_fits, sensitivity = thread_sensitivity(records, entities, refit)

    leaderboard = []
    for i in order:
        eid = entities[i]
        w_win = float(np.sum(W[i, :]))
        w_loss = float(np.sum(W[:, i]))
        w_tot = w_win + w_loss
        ranked = connected and field[i]
        leaderboard.append({
            "rank": 1 + int(np.sum(beta[field] > beta[i] + 1e-10)) if ranked else None,
            "observed": bool(field[i]),
            "id": eid,
            "label": meta_map[eid]["label"],
            "beta": round(float(beta[i]), 6) if ranked else None,
            "elo": round(float(elo[i]), 2) if ranked else None,
            "elo_se_fisher": round(float(fit["elo_se_fisher"][i]), 2) if ranked and np.isfinite(fit["elo_se_fisher"][i]) else None,
            **positions[i],
            **sensitivity[i],
            "raw_n": int(stats["model_raw_n"][i]),
            "authors_n": int(stats["model_unique_authors"][i]),
            "weighted_wins": round(w_win, 4),
            "weighted_losses": round(w_loss, 4),
            "weighted_n": round(w_tot, 4),
            "win_rate": round(w_win / w_tot, 4) if w_tot > 1e-12 else None,
        })

    h2h: dict[str, dict[str, Any]] = {}
    for i, ei in enumerate(entities):
        h2h[ei] = {}
        for j, ej in enumerate(entities):
            if i == j:
                h2h[ei][ej] = None
                continue
            wij, wji = float(W[i, j]), float(W[j, i])
            wt = wij + wji
            rc = stats["raw_counts"][i, j]
            emp = (wij / wt) if wt > 1e-12 else None
            bt_p = float(expit(beta[i] - beta[j]))
            h2h[ei][ej] = {
                "w": int(rc[0]), "t": int(rc[1]), "l": int(rc[2]),
                "n": int(rc[0] + rc[1] + rc[2]),
                "emp": round(emp, 4) if emp is not None else None,
                "bt": round(bt_p, 4) if connected and field[i] and field[j] else None,
            }

    return {
        "lambda": lam,
        "half_life_days": half_life_days,
        "sample_counts": {
            "raw_quotes": stats["active_raw_rows"],
            "comments": len({r["url"] for r in records}),
            "threads": len({r["story_id"] for r in records}),
            "net_votes": stats["active_author_pair_votes"],
            "unique_authors": stats["active_unique_authors"],
            "effective_weight": stats["total_effective_weight"],
        },
        "diagnostics": {
            "converged": fit["converged"],
            "connected": connected,
            "strongly_connected": fit["strongly_connected"],
            "grad_inf_norm": fit["grad_inf_norm"],
            "beta_sum": fit["beta_sum"],
            "mcfadden_r2": round(float(fit["mcfadden_r2"]), 5),
            "unpenalized_finite": bool(unpen and unpen.get("mle_finite")) if unpen else None,
            "unpenalized_grad_inf": unpen.get("grad_inf_norm") if (unpen and unpen.get("mle_finite")) else None,
        },
        "bootstrap_B": B,
        "bootstrap_kept": len(draws),
        "thread_fits": thread_fits,
        "beta_by_id": {r["id"]: r["beta"] for r in leaderboard},
        "elo_by_id": {r["id"]: r["elo"] for r in leaderboard},
        "leaderboard": leaderboard,
        "h2h": h2h,
    }


# ---------------------------------------------------------------------------
# Arena 1: LLMs (HN-Only, 3 Axes: Quality · Speed · Cost)
# ---------------------------------------------------------------------------


def resolve_llm_axis(rec: dict[str, Any]) -> tuple[float, float, bool, str]:
    axis = rec.get("axis")
    if not isinstance(axis, str) or axis not in LLM_AXIS_WEIGHTS:
        pid = rec.get("pair_id", "<unknown>")
        raise ValueError(
            f"LLM pair {pid!r} has missing or invalid curated axis {axis!r}; "
            f"expected one of {sorted(LLM_AXIS_WEIGHTS)}"
        )
    c_w, l_w, is_pure = LLM_AXIS_WEIGHTS[axis]
    return c_w, l_w, is_pure, axis


def _llm_date_price(model_id: str, created_at: str) -> float:
    meta = LLM_META[model_id]
    cutoff = meta.get("promo_before_date")
    if cutoff and str(created_at)[:10] < cutoff:
        return float(meta["price_output_promo"])
    return float(meta["price_output"])


def step2_eval(gammas: np.ndarray, alpha: np.ndarray, ia: np.ndarray, ib: np.ndarray, y: np.ndarray, w: np.ndarray, Xc: np.ndarray, Xl: np.ndarray):
    gc, gl = float(gammas[0]), float(gammas[1])
    eta = (alpha[ia] - alpha[ib]) - gc * Xc - gl * Xl
    ll = float(np.sum(w * (y * log_expit(eta) + (1.0 - y) * log_expit(-eta))))
    p = expit(eta)
    resid = w * (y - p)
    grad = np.array([-float(np.dot(resid, Xc)), -float(np.dot(resid, Xl))], dtype=np.float64)
    v = w * p * (1.0 - p)
    H = np.array([
        [float(np.dot(v, Xc * Xc)), float(np.dot(v, Xc * Xl))],
        [float(np.dot(v, Xc * Xl)), float(np.dot(v, Xl * Xl))],
    ], dtype=np.float64)
    return ll, grad, H


def fit_step2_newton(alpha: np.ndarray, ia: np.ndarray, ib: np.ndarray, y: np.ndarray, w: np.ndarray, Xc: np.ndarray, Xl: np.ndarray, fix_idx: int | None = None) -> dict[str, Any]:
    g = np.zeros(2, dtype=np.float64)
    for _ in range(80):
        ll, grad, H = step2_eval(g, alpha, ia, ib, y, w, Xc, Xl)
        if fix_idx is not None:
            free = 1 - fix_idx
            if abs(float(grad[free])) < 1e-12:
                break
            step = np.zeros(2)
            step[free] = float(grad[free]) / max(float(H[free, free]), 1e-12)
        else:
            if float(np.max(np.abs(grad))) < 1e-12:
                break
            step = np.linalg.solve(H + 1e-12 * np.eye(2), grad)
        slope = float(np.dot(grad, step))
        a = 1.0
        while a > 1e-12:
            cand = g + a * step
            ll_new, _, _ = step2_eval(cand, alpha, ia, ib, y, w, Xc, Xl)
            if ll_new >= ll + 1e-4 * a * slope - 1e-12 * (1.0 + abs(ll)):
                g = cand
                break
            a *= 0.5
        else:
            g = g + a * step
    ll, grad, H = step2_eval(g, alpha, ia, ib, y, w, Xc, Xl)
    return {"gamma_cost": float(g[0]), "gamma_lat": float(g[1]), "ll": ll, "grad_inf": float(np.max(np.abs(grad)))}


def fit_step2_fast(alpha: np.ndarray, ia: np.ndarray, ib: np.ndarray, y: np.ndarray, w: np.ndarray, Xc: np.ndarray, Xl: np.ndarray) -> tuple[float, float]:
    da = alpha[ia] - alpha[ib]
    gc = gl = 0.0
    for _ in range(25):
        eta = da - gc * Xc - gl * Xl
        p = expit(eta)
        resid = w * (y - p)
        g0, g1 = -float(np.dot(resid, Xc)), -float(np.dot(resid, Xl))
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
            s0 *= 3.0 / ms
            s1 *= 3.0 / ms
        gc += s0
        gl += s1
    return gc, gl


def run_llm_arena(B: int = BOOTSTRAP_B) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    records = load_hn_pairs(REPO_ROOT / "llm" / "data" / "pairs_hn.jsonl", LLM_MODELS)
    # LLMs have no time decay. Report ages relative to the last LLM observation.
    last_ts = max(r["created_ts"] for r in records)
    for r in records:
        r["age_days"] = round((last_ts - r["created_ts"]) / 86400.0, 4)
    # Tag author-pair effective weight & 3-axis classification
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        groups[r["dedup_group_id"]].append(r)
    for rows in groups.values():
        per_row_w = 1.0 / len(rows)
        for r in rows:
            r["effective_vote_weight"] = per_row_w
            c_w, l_w, is_pure, axis = resolve_llm_axis(r)
            r["cost_w"] = c_w
            r["lat_w"] = l_w
            r["is_pure_quality"] = is_pure
            r["axis"] = axis

    obs_fit = serialize_bt_fit(records, LLM_MODELS, LLM_META, lam=PRIMARY_LAMBDA, B=B, seed=BOOTSTRAP_SEED, check_unpenalized=True)

    # Two-Step 3-Factor RUM (Quality, Speed, Cost)
    M = len(LLM_MODELS)
    idx_map = {m: i for i, m in enumerate(LLM_MODELS)}
    verbs = np.array([LLM_META[m]["verbosity_mult"] for m in LLM_MODELS], dtype=np.float64)
    tps = np.array([LLM_META[m]["speed_tps"] for m in LLM_MODELS], dtype=np.float64)
    lats = 1000.0 * verbs / tps
    prices = np.array([LLM_META[m]["price_output"] for m in LLM_MODELS], dtype=np.float64)

    cids = sorted({r["author_cluster_id"] for r in records})
    cid_idx = {c: i for i, c in enumerate(cids)}
    C_n = len(cids)
    W_pure = np.zeros((M, M), dtype=np.float64)
    W_pure_cl = np.zeros((C_n, M, M), dtype=np.float64)

    fr_ia, fr_ib, fr_y, fr_w, fr_xc, fr_xl, fr_cidx = [], [], [], [], [], [], []
    axis_counts = Counter()
    sum_w = sum_wc = sum_wl = 0.0
    promo_rows = 0

    for r in records:
        w = float(r["effective_vote_weight"])
        ma, mb = r["model_a"], r["model_b"]
        ia, ib = idx_map[ma], idx_map[mb]
        y = float(r["outcome"])
        c_w, l_w = float(r["cost_w"]), float(r["lat_w"])
        dt = str(r["created_at"])[:10]
        pa, pb = _llm_date_price(ma, dt), _llm_date_price(mb, dt)
        if dt < "2026-12-01" and ("gemini-4-carbon" in (ma, mb)):
            promo_rows += 1
        dlc = math.log((pa * verbs[ia]) / (pb * verbs[ib]))
        dll = math.log(lats[ia] / lats[ib])

        axis_counts[r["axis"]] += 1
        sum_w += w
        sum_wc += w * c_w
        sum_wl += w * l_w

        ci = cid_idx[r["author_cluster_id"]]
        if r["is_pure_quality"]:
            W_pure[ia, ib] += w * y
            W_pure[ib, ia] += w * (1.0 - y)
            W_pure_cl[ci, ia, ib] += w * y
            W_pure_cl[ci, ib, ia] += w * (1.0 - y)
        else:
            fr_ia.append(ia); fr_ib.append(ib); fr_y.append(y); fr_w.append(w)
            fr_xc.append(c_w * dlc); fr_xl.append(l_w * dll); fr_cidx.append(ci)

    step1 = fit_bt_newton(W_pure, lam=PURE_QUALITY_LAMBDA)
    alpha_pure = step1["beta"]
    alpha_pure_elo = step1["elo"]

    ia_a = np.array(fr_ia, dtype=np.int64)
    ib_a = np.array(fr_ib, dtype=np.int64)
    y_a = np.array(fr_y, dtype=np.float64)
    w_a = np.array(fr_w, dtype=np.float64)
    xc_a = np.array(fr_xc, dtype=np.float64)
    xl_a = np.array(fr_xl, dtype=np.float64)
    cidx_a = np.array(fr_cidx, dtype=np.int64)

    ll0, _, _ = step2_eval(np.zeros(2), alpha_pure, ia_a, ib_a, y_a, w_a, xc_a, xl_a)
    s2 = fit_step2_newton(alpha_pure, ia_a, ib_a, y_a, w_a, xc_a, xl_a)
    s2_nc = fit_step2_newton(alpha_pure, ia_a, ib_a, y_a, w_a, xc_a, xl_a, fix_idx=0)
    s2_nl = fit_step2_newton(alpha_pure, ia_a, ib_a, y_a, w_a, xc_a, xl_a, fix_idx=1)

    gc, gl = s2["gamma_cost"], s2["gamma_lat"]
    lr2 = max(0.0, 2.0 * (s2["ll"] - ll0))
    lrc = max(0.0, 2.0 * (s2["ll"] - s2_nc["ll"]))
    lrl = max(0.0, 2.0 * (s2["ll"] - s2_nl["ll"]))

    # Joint 2-step author-clustered bootstrap
    rng = np.random.default_rng(BOOTSTRAP_SEED + 888)
    counts = rng.multinomial(C_n, np.full(C_n, 1.0 / C_n), size=B).astype(np.float64)
    W_p_boot = counts @ W_pure_cl.reshape(C_n, M * M)
    alpha_b = np.empty((B, M), dtype=np.float64)
    gc_b = np.empty(B, dtype=np.float64)
    gl_b = np.empty(B, dtype=np.float64)
    for b in range(B):
        ab = fit_bt_fast(W_p_boot[b].reshape(M, M), PURE_QUALITY_LAMBDA)
        alpha_b[b] = ab
        gc_b[b], gl_b[b] = fit_step2_fast(ab, ia_a, ib_a, y_a, w_a * counts[b, cidx_a], xc_a, xl_a)

    ae_lo, ae_hi = np.percentile(ELO_BASE + ELO_SCALE * alpha_b, [2.5, 97.5], axis=0)
    gc_lo, gc_hi = np.percentile(gc_b, [2.5, 97.5])
    gl_lo, gl_hi = np.percentile(gl_b, [2.5, 97.5])
    c_bar = sum_wc / sum_w
    l_bar = sum_wl / sum_w

    def scenario_elo(w_cost: float, w_speed: float) -> dict[str, float]:
        u = alpha_pure - w_cost * gc * np.log(prices * verbs) - w_speed * gl * np.log(lats)
        u -= np.mean(u)
        e = ELO_BASE + ELO_SCALE * u
        return {LLM_MODELS[i]: round(float(e[i]), 2) for i in range(M)}

    dates = sorted(str(r["created_at"])[:10] for r in records)
    res = {
        "arena": "llm",
        "title": "LLMs",
        "window": [dates[0], dates[-1]],
        "entities": LLM_MODELS,
        "meta": LLM_META,
        "observed": obs_fit,
        "rum_3factor": {
            "pure_quality_n": int(axis_counts["quality"]),
            "friction_n": int(len(records) - axis_counts["quality"]),
            "axis_counts": dict(sorted(axis_counts.items())),
            "carbon_promo_rows": promo_rows,
            "c_bar": round(c_bar, 6),
            "l_bar": round(l_bar, 6),
            "step1_lambda": PURE_QUALITY_LAMBDA,
            "step1_grad_inf": step1["grad_inf_norm"],
            "alpha_by_id": {LLM_MODELS[i]: round(float(alpha_pure[i]), 6) for i in range(M)},
            "alpha_elo_by_id": {LLM_MODELS[i]: round(float(alpha_pure_elo[i]), 2) for i in range(M)},
            "alpha_elo_ci_low": {LLM_MODELS[i]: round(float(ae_lo[i]), 2) for i in range(M)},
            "alpha_elo_ci_high": {LLM_MODELS[i]: round(float(ae_hi[i]), 2) for i in range(M)},
            "gamma_cost": round(gc, 6),
            "gamma_cost_ci": [round(float(gc_lo), 4), round(float(gc_hi), 4)],
            "elo_per_2x_cost": round(ELO_SCALE * gc * math.log(2.0), 2),
            "lr_cost_p": float(chi2.sf(lrc, df=1)),
            "gamma_lat": round(gl, 6),
            "gamma_lat_ci": [round(float(gl_lo), 4), round(float(gl_hi), 4)],
            "elo_per_2x_lat": round(ELO_SCALE * gl * math.log(2.0), 2),
            "lr_lat_p": float(chi2.sf(lrl, df=1)),
            "lr_joint_chi2": round(lr2, 3),
            "lr_joint_p": float(chi2.sf(lr2, df=2)),
            "scenarios": {
                "pure_quality": scenario_elo(0.0, 0.0),
                "interactive_free": scenario_elo(0.0, l_bar),
                "balanced_api": scenario_elo(c_bar, l_bar),
                "cost_sensitive": scenario_elo(1.0, 1.0),
            },
        },
    }
    return res, records


# ---------------------------------------------------------------------------
# Arena 2: Agent Harnesses (HN-Only, Exponential Decay + Model-Halo Adjustment)
# ---------------------------------------------------------------------------


def _harness_group_arrays(
    records: list[dict[str, Any]],
    half_life_days: float | None,
) -> dict[str, Any]:
    idx_map = {h: i for i, h in enumerate(HARNESS_MODELS)}
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        grouped[r["dedup_group_id"]].append(r)

    cids = sorted({r["author_cluster_id"] for r in records})
    cid_to_i = {c: i for i, c in enumerate(cids)}

    ia_l, ib_l, y_l, w_l, x_l, cidx_l = [], [], [], [], [], []
    for rows in grouped.values():
        m1, m2 = rows[0]["sorted_pair"]
        i, j = idx_map[m1], idx_map[m2]
        ci = cid_to_i[rows[0]["author_cluster_id"]]
        ws = [decay_weight(r["age_days"], half_life_days) for r in rows]
        g_w = max(ws)
        w_sum = sum(ws)
        y_bar = sum(w * r["canonical_outcome"] for w, r in zip(ws, rows)) / w_sum

        x_vec = np.zeros(E_ECO, dtype=np.float64)
        for w, r in zip(ws, rows):
            if r.get("comparison_scope") == "bundled":
                la, lb = r.get("llm_a", "agnostic"), r.get("llm_b", "agnostic")
                # Orient to canonical (m1, m2)
                if r["model_a"] != m1:
                    la, lb = lb, la
                if la != lb:
                    if la in LLM_ECO_TO_IDX:
                        x_vec[LLM_ECO_TO_IDX[la]] += w / w_sum
                    if lb in LLM_ECO_TO_IDX:
                        x_vec[LLM_ECO_TO_IDX[lb]] -= w / w_sum

        ia_l.append(i); ib_l.append(j); y_l.append(y_bar); w_l.append(g_w)
        x_l.append(x_vec); cidx_l.append(ci)

    return {
        "ia": np.array(ia_l, dtype=np.int64),
        "ib": np.array(ib_l, dtype=np.int64),
        "y": np.array(y_l, dtype=np.float64),
        "w": np.array(w_l, dtype=np.float64),
        "X": np.stack(x_l, axis=0) if x_l else np.zeros((0, E_ECO), dtype=np.float64),
        "cidx": np.array(cidx_l, dtype=np.int64),
        "n_clusters": len(cids),
    }


def joint_harness_eval(
    phi: np.ndarray,
    ia: np.ndarray,
    ib: np.ndarray,
    y: np.ndarray,
    w: np.ndarray,
    X: np.ndarray,
    lam_b: float = PRIMARY_LAMBDA,
    lam_t: float = MODEL_HALO_LAMBDA,
) -> tuple[float, np.ndarray, np.ndarray]:
    M = len(HARNESS_MODELS)
    beta = phi[:M]
    theta = phi[M:]
    eta = (beta[ia] - beta[ib]) + (X @ theta)
    ll_data = float(np.sum(w * (y * log_expit(eta) + (1.0 - y) * log_expit(-eta))))
    ll_pen = ll_data - 0.5 * lam_b * float(np.dot(beta, beta)) - 0.5 * lam_t * float(np.dot(theta, theta))

    p = expit(eta)
    resid = w * (y - p)
    grad = np.zeros(M + E_ECO, dtype=np.float64)
    np.add.at(grad[:M], ia, resid)
    np.add.at(grad[:M], ib, -resid)
    grad[:M] -= lam_b * beta
    grad[M:] = X.T @ resid - lam_t * theta

    v = w * p * (1.0 - p)
    H = np.zeros((M + E_ECO, M + E_ECO), dtype=np.float64)
    np.add.at(H[:M, :M], (ia, ia), v)
    np.add.at(H[:M, :M], (ib, ib), v)
    np.add.at(H[:M, :M], (ia, ib), -v)
    np.add.at(H[:M, :M], (ib, ia), -v)
    H[:M, :M] += lam_b * np.eye(M)

    vX = v[:, None] * X
    for e in range(E_ECO):
        np.add.at(H[:M, M + e], ia, vX[:, e])
        np.add.at(H[:M, M + e], ib, -vX[:, e])
        H[M + e, :M] = H[:M, M + e]
    H[M:, M:] = X.T @ vX + lam_t * np.eye(E_ECO)
    return ll_pen, grad, H


def fit_joint_harness_newton(
    arr: dict[str, Any],
    lam_b: float = PRIMARY_LAMBDA,
    lam_t: float = MODEL_HALO_LAMBDA,
    tol: float = 1e-12,
    max_iter: int = 80,
) -> dict[str, Any]:
    M = len(HARNESS_MODELS)
    ia, ib, y, w, X = arr["ia"], arr["ib"], arr["y"], arr["w"], arr["X"]
    phi = np.zeros(M + E_ECO, dtype=np.float64)
    converged = False
    iters = 0
    for it in range(1, max_iter + 1):
        iters = it
        ll, grad, H = joint_harness_eval(phi, ia, ib, y, w, X, lam_b, lam_t)
        if float(np.max(np.abs(grad))) < tol:
            converged = True
            break
        step = np.linalg.solve(H + 1e-12 * np.eye(M + E_ECO), grad)
        slope = float(np.dot(grad, step))
        if slope <= 0.0:
            step = grad
            slope = float(np.dot(grad, step))
        a = 1.0
        while a > 1e-12:
            cand = phi + a * step
            ll_new, _, _ = joint_harness_eval(cand, ia, ib, y, w, X, lam_b, lam_t)
            if ll_new >= ll + 1e-4 * a * slope - 1e-12 * (1.0 + abs(ll)):
                phi = cand
                break
            a *= 0.5
        else:
            phi = phi + a * step

    phi[:M] -= np.mean(phi[:M])
    ll_pen, grad, H = joint_harness_eval(phi, ia, ib, y, w, X, lam_b, lam_t)
    g_inf = float(np.max(np.abs(grad)))
    if g_inf < max(tol, 1e-10):
        converged = True

    # Constrained Fisher SEs: zero-sum Helmert basis on beta (M x M-1), free on theta (E x E)
    Q_b = helmert_basis(M)
    Q = np.zeros((M + E_ECO, (M - 1) + E_ECO), dtype=np.float64)
    Q[:M, : M - 1] = Q_b
    Q[M:, M - 1 :] = np.eye(E_ECO)
    cov = Q @ np.linalg.inv(Q.T @ H @ Q) @ Q.T
    se = np.sqrt(np.maximum(np.diag(cov), 0.0))

    beta = phi[:M]
    theta = phi[M:]
    return {
        "converged": converged,
        "iterations": iters,
        "grad_inf_norm": g_inf,
        "beta_sum": float(np.sum(beta)),
        "ll_pen": ll_pen,
        "beta": beta,
        "elo": ELO_BASE + ELO_SCALE * beta,
        "beta_se_fisher": se[:M],
        "elo_se_fisher": ELO_SCALE * se[:M],
        "theta": theta,
        "theta_elo": ELO_SCALE * theta,
        "theta_se_fisher": se[M:],
    }


def fit_joint_harness_fast(ia: np.ndarray, ib: np.ndarray, y: np.ndarray, w: np.ndarray, X: np.ndarray, lam_b: float, lam_t: float) -> tuple[np.ndarray, np.ndarray]:
    M = len(HARNESS_MODELS)
    phi = np.zeros(M + E_ECO, dtype=np.float64)
    eye_reg = np.diag([lam_b] * M + [lam_t] * E_ECO)
    for _ in range(30):
        eta = (phi[ia] - phi[ib]) + (X @ phi[M:])
        p = expit(eta)
        resid = w * (y - p)
        grad = np.zeros(M + E_ECO, dtype=np.float64)
        np.add.at(grad[:M], ia, resid)
        np.add.at(grad[:M], ib, -resid)
        grad[:M] -= lam_b * phi[:M]
        grad[M:] = X.T @ resid - lam_t * phi[M:]
        if float(np.max(np.abs(grad))) < 1e-10:
            break
        v = w * p * (1.0 - p)
        H = eye_reg.copy()
        np.add.at(H[:M, :M], (ia, ia), v)
        np.add.at(H[:M, :M], (ib, ib), v)
        np.add.at(H[:M, :M], (ia, ib), -v)
        np.add.at(H[:M, :M], (ib, ia), -v)
        vX = v[:, None] * X
        for e in range(E_ECO):
            np.add.at(H[:M, M + e], ia, vX[:, e])
            np.add.at(H[:M, M + e], ib, -vX[:, e])
            H[M + e, :M] = H[:M, M + e]
        H[M:, M:] += X.T @ vX
        step = np.linalg.solve(H + 1e-12 * np.eye(M + E_ECO), grad)
        ms = float(np.max(np.abs(step)))
        if ms > 4.0:
            step *= 4.0 / ms
        phi += step
    phi[:M] -= np.mean(phi[:M])
    return phi[:M], phi[M:]


def run_harness_arena(B: int = BOOTSTRAP_B) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    records = load_hn_pairs(REPO_ROOT / "harness" / "data" / "pairs_hn.jsonl", HARNESS_MODELS)
    ux_records = [r for r in records if r.get("comparison_scope") in ("same_model", "harness_ux")]
    scope_counts = Counter(r.get("comparison_scope", "bundled") for r in records)

    half_lives: list[tuple[str, float | None]] = [("90", 90.0), ("180", 180.0), ("365", 365.0), ("inf", None)]
    fits_raw: dict[str, Any] = {}
    fits_ux: dict[str, Any] = {}
    fits_adj: dict[str, Any] = {}

    for idx_hl, (hl_key, hl_val) in enumerate(half_lives):
        b_runs = B if hl_key == "180" else min(B, 1000)
        fits_raw[hl_key] = serialize_bt_fit(
            records, HARNESS_MODELS, HARNESS_META,
            lam=PRIMARY_LAMBDA, half_life_days=hl_val, B=b_runs,
            seed=BOOTSTRAP_SEED + 100 + idx_hl * 13, check_unpenalized=(hl_key == "inf"),
        )
        fits_ux[hl_key] = serialize_bt_fit(
            ux_records, HARNESS_MODELS, HARNESS_META,
            lam=PURE_QUALITY_LAMBDA, half_life_days=hl_val, B=min(B, 1000),
            seed=BOOTSTRAP_SEED + 200 + idx_hl * 13,
        )

        # Joint 14-param model-adjusted fit + author-clustered bootstrap
        arr = _harness_group_arrays(records, half_life_days=hl_val)
        jfit = fit_joint_harness_newton(arr, lam_b=PRIMARY_LAMBDA, lam_t=MODEL_HALO_LAMBDA)
        W_raw, clusters, stats = build_win_matrix(records, HARNESS_MODELS, half_life_days=hl_val)

        rng = np.random.default_rng(BOOTSTRAP_SEED + 300 + idx_hl * 13)
        # _harness_group_arrays and author_draws use the same sorted author IDs.
        counts, _ = author_draws(clusters, b_runs, rng)
        M = len(HARNESS_MODELS)
        b_boot = np.empty((len(counts), M))
        t_boot = np.empty((len(counts), E_ECO))
        for b, draw in enumerate(counts):
            wb = arr["w"] * draw[arr["cidx"]]
            b_boot[b], t_boot[b] = fit_joint_harness_fast(
                arr["ia"], arr["ib"], arr["y"], wb, arr["X"], PRIMARY_LAMBDA, MODEL_HALO_LAMBDA
            )
        positions = position_summary(b_boot, stats["model_raw_n"] > 0, rng)
        te_lo, te_hi = np.percentile(ELO_SCALE * t_boot, [2.5, 97.5], axis=0)

        def refit(retained: list[dict[str, Any]]) -> tuple[np.ndarray, np.ndarray]:
            sub = _harness_group_arrays(retained, hl_val)
            scores, _ = fit_joint_harness_fast(
                sub["ia"], sub["ib"], sub["y"], sub["w"], sub["X"], PRIMARY_LAMBDA, MODEL_HALO_LAMBDA
            )
            W = np.zeros((M, M))
            W[sub["ia"], sub["ib"]] = 1
            return W, scores

        thread_fits, sensitivity = thread_sensitivity(records, HARNESS_MODELS, refit)
        beta, elo = jfit["beta"], jfit["elo"]
        raw_elo_map = fits_raw[hl_key]["elo_by_id"]
        order = sorted(range(M), key=lambda i: (-float(beta[i]), i))
        lb = []
        for rank, i in enumerate(order, start=1):
            hid = HARNESS_MODELS[i]
            w_win = float(np.sum(W_raw[i, :]))
            w_loss = float(np.sum(W_raw[:, i]))
            w_tot = w_win + w_loss
            lb.append({
                "rank": rank,
                "observed": int(stats["model_raw_n"][i]) > 0,
                "id": hid,
                "label": HARNESS_META[hid]["label"],
                "beta": round(float(beta[i]), 6),
                "elo": round(float(elo[i]), 2),
                **positions[i],
                **sensitivity[i],
                "elo_se_fisher": round(float(jfit["elo_se_fisher"][i]), 2),
                "delta_vs_raw": round(float(elo[i] - raw_elo_map[hid]), 2),
                "raw_n": int(stats["model_raw_n"][i]),
                "authors_n": int(stats["model_unique_authors"][i]),
                "weighted_n": round(w_tot, 4),
                "win_rate": round(w_win / w_tot, 4) if w_tot > 1e-12 else None,
            })

        halo_report = {}
        for e_i, eco in enumerate(LLM_ECOSYSTEMS):
            halo_report[eco] = {
                "theta": round(float(jfit["theta"][e_i]), 4),
                "elo": round(float(jfit["theta_elo"][e_i]), 1),
                "elo_ci": [round(float(te_lo[e_i]), 1), round(float(te_hi[e_i]), 1)],
                "se_fisher_logodds": round(float(jfit["theta_se_fisher"][e_i]), 4),
            }

        fits_adj[hl_key] = {
            "lambda_beta": PRIMARY_LAMBDA,
            "lambda_theta": MODEL_HALO_LAMBDA,
            "half_life_days": hl_val,
            "sample_counts": fits_raw[hl_key]["sample_counts"],
            "diagnostics": {
                "converged": jfit["converged"],
                "grad_inf_norm": jfit["grad_inf_norm"],
                "beta_sum": jfit["beta_sum"],
            },
            "bootstrap_B": b_runs,
            "bootstrap_kept": len(counts),
            "thread_fits": thread_fits,
            "model_halo": halo_report,
            "beta_by_id": {HARNESS_MODELS[i]: round(float(beta[i]), 6) for i in range(M)},
            "elo_by_id": {HARNESS_MODELS[i]: round(float(elo[i]), 2) for i in range(M)},
            "leaderboard": lb,
            "h2h": fits_raw[hl_key]["h2h"],
        }

    # 4-point trajectory (All -> 1y -> 6m -> 3m) for sparkline
    trajectory_adj = {
        h: [fits_adj[k]["elo_by_id"][h] for k in ("inf", "365", "180", "90")]
        for h in HARNESS_MODELS
    }
    trajectory_raw = {
        h: [fits_raw[k]["elo_by_id"][h] for k in ("inf", "365", "180", "90")]
        for h in HARNESS_MODELS
    }

    dates = sorted(str(r["created_at"])[:10] for r in records)
    res = {
        "arena": "harness",
        "title": "Agent Harnesses",
        "window": [dates[0], dates[-1]],
        "t_ref": T_REF_ISO,
        "entities": HARNESS_MODELS,
        "meta": HARNESS_META,
        "ecosystems": LLM_ECOSYSTEMS,
        "scope_counts": dict(sorted(scope_counts.items())),
        "default_mode": "model_adjusted",
        "default_half_life": "180",
        "fits": {
            "model_adjusted": fits_adj,
            "raw_bundled": fits_raw,
            "same_model_ux": fits_ux,
        },
        "trajectory_adj": trajectory_adj,
        "trajectory_raw": trajectory_raw,
    }
    return res, records


# ---------------------------------------------------------------------------
# Arena 3: Programming Languages (HN-Only, Criterion Slicing + Recency)
# ---------------------------------------------------------------------------


def run_lang_arena(B: int = BOOTSTRAP_B) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    records = load_hn_pairs(REPO_ROOT / "lang" / "data" / "pairs_hn.jsonl", LANG_MODELS)
    crit_counts = Counter(r.get("criterion", "overall") for r in records)

    fits: dict[str, Any] = {
        "all_inf": serialize_bt_fit(records, LANG_MODELS, LANG_META, lam=PRIMARY_LAMBDA, half_life_days=None, B=B, seed=BOOTSTRAP_SEED + 500, check_unpenalized=True),
        "all_365": serialize_bt_fit(records, LANG_MODELS, LANG_META, lam=PRIMARY_LAMBDA, half_life_days=365.0, B=min(B, 1000), seed=BOOTSTRAP_SEED + 511),
    }
    for idx_c, crit in enumerate(("velocity", "performance", "safety")):
        sub = [r for r in records if r.get("criterion") == crit]
        fits[f"{crit}_inf"] = serialize_bt_fit(sub, LANG_MODELS, LANG_META, lam=SUBSET_LAMBDA, half_life_days=None, B=min(B, 1000), seed=BOOTSTRAP_SEED + 520 + idx_c * 13)
        fits[f"{crit}_365"] = serialize_bt_fit(sub, LANG_MODELS, LANG_META, lam=SUBSET_LAMBDA, half_life_days=365.0, B=min(B, 1000), seed=BOOTSTRAP_SEED + 560 + idx_c * 13)

    dates = sorted(str(r["created_at"])[:10] for r in records)
    res = {
        "arena": "lang",
        "title": "Programming Languages",
        "window": [dates[0], dates[-1]],
        "t_ref": T_REF_ISO,
        "entities": LANG_MODELS,
        "meta": LANG_META,
        "criterion_counts": dict(sorted(crit_counts.items())),
        "fits": fits,
    }
    return res, records


# ---------------------------------------------------------------------------
# Arena 4: Personal Agents (HN-Only, Criterion Slicing + Recency + Deployment)
# ---------------------------------------------------------------------------


def run_personal_arena(B: int = BOOTSTRAP_B) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    records = load_hn_pairs(REPO_ROOT / "personal" / "data" / "pairs_hn.jsonl", PERSONAL_MODELS, t_ref_ts=PERSONAL_T_REF_TS)
    crit_counts = Counter(r.get("criterion", "overall") for r in records)

    managed_set = set(PERSONAL_MANAGED)
    self_set = set(PERSONAL_SELF_HOSTED)
    managed_recs = [r for r in records if r["model_a"] in managed_set and r["model_b"] in managed_set]
    self_recs = [r for r in records if r["model_a"] in self_set and r["model_b"] in self_set]
    cross_n = len(records) - len(managed_recs) - len(self_recs)

    dep_specs: list[tuple[str, list[str], list[dict[str, Any]]]] = [
        ("all", PERSONAL_MODELS, records),
        ("managed", PERSONAL_MANAGED, managed_recs),
        ("self_hosted", PERSONAL_SELF_HOSTED, self_recs),
    ]
    hl_specs: list[tuple[str, float | None]] = [("inf", None), ("90", 90.0)]
    crit_specs = ("all", "capability", "polish", "trust")

    fits: dict[str, Any] = {}
    seed_i = 0
    for dep_key, dep_ents, dep_recs in dep_specs:
        for crit in crit_specs:
            sub = dep_recs if crit == "all" else [r for r in dep_recs if r.get("criterion") == crit]
            lam = PRIMARY_LAMBDA if crit == "all" else SUBSET_LAMBDA
            for hl_key, hl_val in hl_specs:
                seed_i += 1
                is_primary = (dep_key == "all" and crit == "all" and hl_key == "inf")
                b_runs = B if is_primary else min(B, 1000)
                fits[f"{dep_key}_{crit}_{hl_key}"] = serialize_bt_fit(
                    sub, dep_ents, PERSONAL_META,
                    lam=lam, half_life_days=hl_val, B=b_runs,
                    seed=BOOTSTRAP_SEED + 700 + seed_i * 11,
                    check_unpenalized=(crit == "all" and hl_key == "inf"),
                )

    dates = sorted(str(r["created_at"])[:10] for r in records)
    res = {
        "arena": "personal",
        "title": "Personal Agents",
        "window": [dates[0], dates[-1]],
        "t_ref": PERSONAL_T_REF_ISO,
        "entities": PERSONAL_MODELS,
        "deployments": {
            "managed": PERSONAL_MANAGED,
            "self_hosted": PERSONAL_SELF_HOSTED,
        },
        "deployment_counts": {
            "managed_within": len(managed_recs),
            "self_hosted_within": len(self_recs),
            "cross_tier": cross_n,
        },
        "meta": PERSONAL_META,
        "criterion_counts": dict(sorted(crit_counts.items())),
        "fits": fits,
    }
    return res, records


# ---------------------------------------------------------------------------
# CSV & JSON Writers
# ---------------------------------------------------------------------------


def write_llm_outputs(llm_res: dict[str, Any]) -> None:
    llm_out = REPO_ROOT / "llm" / "outputs"
    llm_out.mkdir(parents=True, exist_ok=True)
    (llm_out / "arena_results.json").write_text(json.dumps(llm_res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with (llm_out / "arena_leaderboard.csv").open("w", encoding="utf-8", newline="") as fh:
        cols = [
            "rank", "model_id", "label", "vendor", "observed_elo", "elo_ci_low", "elo_ci_high",
            "pure_quality_elo", "interactive_free_elo", "balanced_api_elo", "cost_sensitive_elo",
            "price_output", "verbosity_mult", "effective_task_cost", "speed_tps", "latency_index_s",
            "raw_quotes_n", "unique_authors_n", "win_rate",
        ]
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        rum = llm_res["rum_3factor"]
        for r in llm_res["observed"]["leaderboard"]:
            mid = r["id"]
            m = LLM_META[mid]
            w.writerow({
                "rank": r["rank"], "model_id": mid, "label": r["label"], "vendor": m["sub"],
                "observed_elo": r["elo"], "elo_ci_low": r["elo_ci_low"], "elo_ci_high": r["elo_ci_high"],
                "pure_quality_elo": rum["alpha_elo_by_id"][mid],
                "interactive_free_elo": rum["scenarios"]["interactive_free"][mid],
                "balanced_api_elo": rum["scenarios"]["balanced_api"][mid],
                "cost_sensitive_elo": rum["scenarios"]["cost_sensitive"][mid],
                "price_output": m["price_output"], "verbosity_mult": m["verbosity_mult"],
                "effective_task_cost": m["effective_task_cost"], "speed_tps": m["speed_tps"],
                "latency_index_s": m["latency_index"],
                "raw_quotes_n": r["raw_n"], "unique_authors_n": r["authors_n"], "win_rate": r["win_rate"],
            })


def write_arena_outputs(
    llm_res: dict[str, Any],
    harness_res: dict[str, Any],
    personal_res: dict[str, Any],
    lang_res: dict[str, Any],
) -> None:
    write_llm_outputs(llm_res)

    # 2. Harness
    har_out = REPO_ROOT / "harness" / "outputs"
    har_out.mkdir(parents=True, exist_ok=True)
    (har_out / "arena_results.json").write_text(json.dumps(harness_res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with (har_out / "arena_leaderboard.csv").open("w", encoding="utf-8", newline="") as fh:
        cols = [
            "rank", "harness_id", "label", "model_adj_180d_elo", "elo_ci_low", "elo_ci_high",
            "raw_180d_elo", "delta_vs_raw", "same_model_ux_180d_elo",
            "adj_90d_elo", "adj_365d_elo", "adj_all_elo",
            "raw_quotes_n", "unique_authors_n", "win_rate",
        ]
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        adj180 = harness_res["fits"]["model_adjusted"]["180"]
        raw180 = harness_res["fits"]["raw_bundled"]["180"]["elo_by_id"]
        ux180 = harness_res["fits"]["same_model_ux"]["180"]["elo_by_id"]
        for r in adj180["leaderboard"]:
            hid = r["id"]
            w.writerow({
                "rank": r["rank"], "harness_id": hid, "label": r["label"],
                "model_adj_180d_elo": r["elo"], "elo_ci_low": r["elo_ci_low"], "elo_ci_high": r["elo_ci_high"],
                "raw_180d_elo": raw180[hid], "delta_vs_raw": r["delta_vs_raw"],
                "same_model_ux_180d_elo": ux180[hid],
                "adj_90d_elo": harness_res["fits"]["model_adjusted"]["90"]["elo_by_id"][hid],
                "adj_365d_elo": harness_res["fits"]["model_adjusted"]["365"]["elo_by_id"][hid],
                "adj_all_elo": harness_res["fits"]["model_adjusted"]["inf"]["elo_by_id"][hid],
                "raw_quotes_n": r["raw_n"], "unique_authors_n": r["authors_n"], "win_rate": r["win_rate"],
            })

    # 3. Personal Agents
    per_out = REPO_ROOT / "personal" / "outputs"
    per_out.mkdir(parents=True, exist_ok=True)
    (per_out / "arena_results.json").write_text(json.dumps(personal_res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with (per_out / "arena_leaderboard.csv").open("w", encoding="utf-8", newline="") as fh:
        cols = [
            "rank", "agent_id", "label", "deployment", "all_elo", "elo_ci_low", "elo_ci_high",
            "recent_90d_elo", "tier_only_elo", "capability_elo", "polish_elo", "trust_elo",
            "raw_quotes_n", "unique_authors_n", "win_rate",
        ]
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        f_all = personal_res["fits"]["all_all_inf"]
        for r in f_all["leaderboard"]:
            aid = r["id"]
            dep = PERSONAL_META[aid]["deployment"]
            w.writerow({
                "rank": r["rank"], "agent_id": aid, "label": r["label"], "deployment": dep,
                "all_elo": r["elo"], "elo_ci_low": r["elo_ci_low"], "elo_ci_high": r["elo_ci_high"],
                "recent_90d_elo": personal_res["fits"]["all_all_90"]["elo_by_id"][aid],
                "tier_only_elo": personal_res["fits"][f"{dep}_all_inf"]["elo_by_id"][aid],
                "capability_elo": personal_res["fits"]["all_capability_inf"]["elo_by_id"][aid],
                "polish_elo": personal_res["fits"]["all_polish_inf"]["elo_by_id"][aid],
                "trust_elo": personal_res["fits"]["all_trust_inf"]["elo_by_id"][aid],
                "raw_quotes_n": r["raw_n"], "unique_authors_n": r["authors_n"], "win_rate": r["win_rate"],
            })

    # 4. Languages
    lang_out = REPO_ROOT / "lang" / "outputs"
    lang_out.mkdir(parents=True, exist_ok=True)
    (lang_out / "arena_results.json").write_text(json.dumps(lang_res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with (lang_out / "arena_leaderboard.csv").open("w", encoding="utf-8", newline="") as fh:
        cols = [
            "rank", "lang_id", "label", "all_elo", "elo_ci_low", "elo_ci_high",
            "recent_1y_elo", "velocity_elo", "performance_elo", "safety_elo",
            "raw_quotes_n", "unique_authors_n", "win_rate",
        ]
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        f_all = lang_res["fits"]["all_inf"]
        for r in f_all["leaderboard"]:
            lid = r["id"]
            w.writerow({
                "rank": r["rank"], "lang_id": lid, "label": r["label"],
                "all_elo": r["elo"], "elo_ci_low": r["elo_ci_low"], "elo_ci_high": r["elo_ci_high"],
                "recent_1y_elo": lang_res["fits"]["all_365"]["elo_by_id"][lid],
                "velocity_elo": lang_res["fits"]["velocity_inf"]["elo_by_id"][lid],
                "performance_elo": lang_res["fits"]["performance_inf"]["elo_by_id"][lid],
                "safety_elo": lang_res["fits"]["safety_inf"]["elo_by_id"][lid],
                "raw_quotes_n": r["raw_n"], "unique_authors_n": r["authors_n"], "win_rate": r["win_rate"],
            })


# ---------------------------------------------------------------------------
# Editorial Interactive HTML Renderer (Zero-CDN, Tufte/FT/Observable Style)
# ---------------------------------------------------------------------------


def _safe_json(obj: Any) -> str:
    return (
        json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
        .replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _lean_pair_llm(r: dict[str, Any]) -> dict[str, Any]:
    return {
        "a": r["model_a"], "b": r["model_b"], "y": r["outcome"],
        "sp": r["sorted_pair"], "cy": r["canonical_outcome"],
        "au": r["author"], "d": str(r["created_at"])[:10], "u": r["url"],
        "st": str(r.get("story_title") or "").strip(),
        "tag": r["axis"], "q": r["quote"], "gid": r["dedup_group_id"], "age": r["age_days"],
    }


def _lean_pair_harness(r: dict[str, Any]) -> dict[str, Any]:
    return {
        "a": r["model_a"], "b": r["model_b"], "y": r["outcome"],
        "sp": r["sorted_pair"], "cy": r["canonical_outcome"],
        "au": r["author"], "d": str(r["created_at"])[:10], "u": r["url"],
        "st": str(r.get("story_title") or "").strip(),
        "tag": r.get("comparison_scope", "bundled"),
        "la": r.get("llm_a", "agnostic"), "lb": r.get("llm_b", "agnostic"),
        "q": r["quote"], "gid": r["dedup_group_id"], "age": r["age_days"],
    }


def _lean_pair_lang(r: dict[str, Any]) -> dict[str, Any]:
    return {
        "a": r["model_a"], "b": r["model_b"], "y": r["outcome"],
        "sp": r["sorted_pair"], "cy": r["canonical_outcome"],
        "au": r["author"], "d": str(r["created_at"])[:10], "u": r["url"],
        "st": str(r.get("story_title") or "").strip(),
        "tag": r.get("criterion", "overall"),
        "q": r["quote"], "gid": r["dedup_group_id"], "age": r["age_days"],
    }


def render_editorial_html(
    llm_res: dict[str, Any], llm_rows: list[dict[str, Any]],
    harness_res: dict[str, Any], harness_rows: list[dict[str, Any]],
    personal_res: dict[str, Any], personal_rows: list[dict[str, Any]],
    lang_res: dict[str, Any], lang_rows: list[dict[str, Any]],
    initial_arena: str = "llm",
) -> str:
    payload = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "elo_base": ELO_BASE,
        "elo_scale": ELO_SCALE,
        "primary_lambda": PRIMARY_LAMBDA,
        "subset_lambda": SUBSET_LAMBDA,
        "pure_lambda": PURE_QUALITY_LAMBDA,
        "halo_lambda": MODEL_HALO_LAMBDA,
        "llm": {**llm_res, "pairs": [_lean_pair_llm(r) for r in llm_rows]},
        "harness": {**harness_res, "pairs": [_lean_pair_harness(r) for r in harness_rows]},
        "personal": {**personal_res, "pairs": [_lean_pair_lang(r) for r in personal_rows]},
        "lang": {**lang_res, "pairs": [_lean_pair_lang(r) for r in lang_rows]},
    }
    embedded = _safe_json(payload)
    gen_date = payload["generated_at"]

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%2318181b'/%3E%3Ctext x='16' y='22' text-anchor='middle' font-family='Georgia,serif' font-size='18' fill='%23fbfbfa'%3EA%3C/text%3E%3C/svg%3E" />
<title>Anecdata Arena — Hacker News Preference Rankings</title>
<style>
  :root {{
    --paper: #fbfbfa;
    --surface: #ffffff;
    --strip: #f4f4f1;
    --ink: #18181b;
    --ink-2: #3f3f46;
    --muted: #71717a;
    --subtle: #a1a1aa;
    --rule: #e4e4e7;
    --rule-strong: #d4d4d8;
    --accent: #1d4ed8;
    --pos: #15803d;
    --neg: #b91c1c;
    --serif: Charter, "Bitstream Charter", "Sitka Text", Cambria, Georgia, "Times New Roman", serif;
    --sans: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    --mono: ui-monospace, "SFMono-Regular", Menlo, Monaco, Consolas, "Liberation Mono", monospace;
  }}
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; padding: 0; background: var(--paper); color: var(--ink); }}
  body {{
    font-family: var(--sans);
    font-size: 14px;
    line-height: 1.5;
    -webkit-font-smoothing: antialiased;
  }}
  a {{ color: var(--accent); text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}

  .wrap {{
    max-width: 1060px;
    margin: 0 auto;
    padding: 36px 24px 80px;
  }}

  /* Editorial Masthead */
  header.masthead {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: baseline;
    gap: 12px 24px;
    padding-bottom: 18px;
  }}
  .masthead h1 {{
    margin: 0;
    font-family: var(--serif);
    font-size: 28px;
    font-weight: 600;
    letter-spacing: -0.02em;
    line-height: 1.15;
    color: var(--ink);
  }}
  .masthead-deck {{
    margin: 5px 0 0;
    font-size: 14px;
    color: var(--ink-2);
  }}
  .masthead-meta {{
    font-size: 12.5px;
    color: var(--muted);
    display: flex;
    align-items: center;
    gap: 14px;
    white-space: nowrap;
  }}
  .masthead-meta a {{ color: var(--ink-2); border-bottom: 1px solid var(--rule-strong); padding-bottom: 1px; }}
  .masthead-meta a:hover {{ color: var(--ink); border-color: var(--ink); text-decoration: none; }}

  /* Top Category Tabs */
  nav.arena-tabs {{
    display: flex;
    gap: 28px;
    border-bottom: 1px solid var(--rule);
    margin-bottom: 12px;
    overflow-x: auto;
  }}
  .arena-tab {{
    background: none;
    border: none;
    border-bottom: 2px solid transparent;
    padding: 10px 0 11px;
    margin-bottom: -1px;
    font-family: var(--sans);
    font-size: 14.5px;
    font-weight: 500;
    color: var(--muted);
    cursor: pointer;
    white-space: nowrap;
    transition: color 0.12s ease, border-color 0.12s ease;
  }}
  .arena-tab:hover {{ color: var(--ink); }}
  .arena-tab.active {{
    color: var(--ink);
    font-weight: 600;
    border-bottom-color: var(--ink);
  }}
  .arena-tab .tab-count {{
    font-family: var(--mono);
    font-size: 11.5px;
    color: var(--subtle);
    margin-left: 6px;
    font-weight: 400;
  }}
  .arena-tab.active .tab-count {{ color: var(--muted); }}

  .corpus-line {{
    font-size: 12.5px;
    color: var(--muted);
    margin: 0 0 18px;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 8px;
  }}
  .corpus-line .mono {{ font-family: var(--mono); font-size: 12px; }}

  /* Single-Strip Domain Knob Bar */
  .knob-strip {{
    background: var(--strip);
    border-top: 1px solid var(--rule);
    border-bottom: 1px solid var(--rule);
    padding: 12px 14px;
    margin-bottom: 22px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px 20px;
  }}
  .knob-group {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 10px;
  }}
  .knob-label {{
    font-size: 11.5px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--muted);
    margin-right: 2px;
  }}
  .seg {{
    display: inline-flex;
    flex-wrap: wrap;
    max-width: 100%;
    background: rgba(24, 24, 27, 0.05);
    border-radius: 5px;
    padding: 2px;
    gap: 2px;
  }}
  .seg button {{
    background: transparent;
    border: none;
    border-radius: 4px;
    padding: 4px 10px;
    font-family: var(--sans);
    font-size: 12.5px;
    font-weight: 500;
    color: var(--ink-2);
    cursor: pointer;
    white-space: nowrap;
    transition: background 0.1s ease, color 0.1s ease;
  }}
  .seg button:hover {{ color: var(--ink); }}
  .seg button.active {{
    background: var(--surface);
    color: var(--ink);
    font-weight: 600;
    box-shadow: 0 1px 2px rgba(0,0,0,0.07);
  }}
  .slider-inline {{
    display: inline-flex;
    align-items: center;
    gap: 7px;
    font-size: 12.5px;
    color: var(--ink-2);
  }}
  .slider-inline input[type="range"] {{
    width: 88px;
    accent-color: var(--ink);
    cursor: pointer;
    margin: 0;
  }}
  .slider-val {{
    font-family: var(--mono);
    font-size: 11.5px;
    color: var(--ink);
    min-width: 32px;
    text-align: right;
  }}

  details.llm-custom {{
    margin: -14px 0 20px;
    font-size: 12.5px;
    color: var(--muted);
  }}
  details.llm-custom summary {{
    cursor: pointer;
    user-select: none;
    padding: 4px 0;
    color: var(--ink-2);
  }}
  details.llm-custom summary:hover {{ color: var(--ink); }}
  .custom-spec-table {{
    width: 100%;
    border-collapse: collapse;
    margin-top: 8px;
    font-size: 12.5px;
  }}
  .custom-spec-table th, .custom-spec-table td {{
    padding: 5px 8px;
    border-bottom: 1px solid var(--rule);
    text-align: left;
  }}
  .custom-spec-table th.num, .custom-spec-table td.num {{ text-align: right; }}
  .spec-num-input {{
    width: 68px;
    padding: 2px 5px;
    font-family: var(--mono);
    font-size: 12px;
    text-align: right;
    border: 1px solid var(--rule-strong);
    border-radius: 3px;
    background: var(--surface);
    color: var(--ink);
  }}
  .link-btn {{
    background: none;
    border: none;
    padding: 0;
    color: var(--accent);
    font-size: 12px;
    cursor: pointer;
    text-decoration: underline;
  }}

  /* Integrated Editorial Leaderboard Table */
  .table-wrap {{ width: 100%; overflow-x: auto; }}
  table.lb {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13.5px;
  }}
  table.lb thead th {{
    text-align: left;
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--muted);
    padding: 8px 10px 9px;
    border-bottom: 1.5px solid var(--ink);
    white-space: nowrap;
  }}
  table.lb thead th.num {{ text-align: right; }}
  table.lb tbody td {{
    padding: 10px 10px;
    border-bottom: 1px solid var(--rule);
    vertical-align: middle;
  }}
  table.lb tbody tr {{
    cursor: pointer;
    transition: background 0.1s ease;
  }}
  table.lb tbody tr:hover td {{ background: #f3f3ef; }}
  table.lb tbody tr.row-active td {{ background: #eeede8; }}
  table.lb td.num {{
    text-align: right;
    font-family: var(--mono);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }}
  .rank-cell {{
    font-family: var(--mono);
    font-size: 12.5px;
    color: var(--muted);
    white-space: nowrap;
    width: 56px;
  }}
  .rank-shift {{
    font-size: 11px;
    margin-left: 4px;
    font-weight: 600;
  }}
  .shift-pos {{ color: var(--pos); }}
  .shift-neg {{ color: var(--neg); }}
  .shift-zero {{ color: var(--subtle); }}
  .name-main {{ font-weight: 600; color: var(--ink); line-height: 1.25; }}
  .name-sub {{ font-size: 11.5px; color: var(--muted); margin-top: 1px; }}
  .elo-main {{ font-weight: 600; font-size: 14px; color: var(--ink); }}
  .elo-ci {{ font-size: 11.5px; color: var(--muted); margin-left: 5px; font-weight: 400; }}
  .scale-col {{ width: 235px; padding-left: 6px !important; padding-right: 6px !important; }}
  .scale-head-axis {{
    font-family: var(--mono);
    font-size: 10px;
    font-weight: 400;
    color: var(--subtle);
    letter-spacing: 0;
    text-transform: none;
    margin-top: 2px;
  }}
  .split-triple {{
    font-family: var(--mono);
    font-size: 12px;
    color: var(--ink-2);
    white-space: nowrap;
  }}
  .split-triple .sep {{ color: var(--subtle); margin: 0 3px; }}
  .halo-strip {{
    margin-top: 10px;
    font-size: 12.5px;
    color: var(--muted);
    line-height: 1.5;
  }}
  .halo-strip strong {{ color: var(--ink-2); font-weight: 600; }}
  .halo-strip code {{ font-family: var(--mono); font-size: 11.5px; color: var(--ink-2); }}

  /* Section Headings */
  section.block {{
    margin-top: 40px;
    padding-top: 22px;
    border-top: 1px solid var(--rule);
  }}
  .sec-head {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: baseline;
    gap: 8px 16px;
    margin-bottom: 14px;
  }}
  .sec-head h2 {{
    margin: 0;
    font-family: var(--serif);
    font-size: 19px;
    font-weight: 600;
    letter-spacing: -0.01em;
    color: var(--ink);
  }}
  .sec-sub {{
    font-size: 12.5px;
    color: var(--muted);
  }}

  /* Pairwise Win Matrix */
  table.h2h {{
    width: 100%;
    border-collapse: collapse;
    font-family: var(--mono);
    font-variant-numeric: tabular-nums;
    font-size: 11.5px;
  }}
  table.h2h th {{
    font-family: var(--sans);
    font-size: 11px;
    font-weight: 500;
    color: var(--muted);
    padding: 6px 4px;
    border-bottom: 1px solid var(--rule-strong);
    text-align: center;
    white-space: nowrap;
  }}
  table.h2h th.rh {{
    text-align: left;
    padding-left: 4px;
    padding-right: 10px;
    color: var(--ink);
    font-weight: 500;
    border-bottom: 1px solid var(--rule);
    white-space: nowrap;
  }}
  table.h2h thead th.rh {{
    border-bottom: 1px solid var(--rule-strong);
    color: var(--muted);
    font-size: 10.5px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }}
  table.h2h td {{
    text-align: center;
    padding: 5px 3px;
    border-bottom: 1px solid var(--rule);
    cursor: pointer;
    line-height: 1.2;
    transition: outline 0.08s ease;
  }}
  table.h2h td.diag {{
    color: var(--subtle);
    cursor: default;
    background: transparent !important;
  }}
  table.h2h td:not(.diag):hover {{
    outline: 1.5px solid var(--ink);
    outline-offset: -1.5px;
  }}
  table.h2h td.sel {{
    outline: 2px solid var(--ink);
    outline-offset: -2px;
  }}
  .h2h-p {{ font-weight: 600; color: var(--ink); font-size: 11.5px; }}
  .h2h-n {{ font-size: 9.5px; color: var(--muted); }}
  .h2h-empty {{ color: var(--subtle); }}

  /* Verbatim Quotes Feed */
  .ev-bar {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px;
    margin-bottom: 14px;
  }}
  .ev-bar input[type="text"], .ev-bar select {{
    font-family: var(--sans);
    font-size: 13px;
    color: var(--ink);
    background: var(--surface);
    border: 1px solid var(--rule-strong);
    border-radius: 4px;
    padding: 6px 10px;
  }}
  .ev-bar input[type="text"] {{ flex: 1 1 220px; max-width: 340px; }}
  .ev-chip {{
    font-size: 12px;
    color: var(--ink-2);
    background: var(--strip);
    border: 1px solid var(--rule-strong);
    border-radius: 4px;
    padding: 4px 8px;
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }}
  .ev-list {{ border-top: 1px solid var(--rule); }}
  .ev-item {{
    display: grid;
    grid-template-columns: 175px 1fr;
    gap: 8px 20px;
    padding: 13px 4px;
    border-bottom: 1px solid var(--rule);
  }}
  @media (max-width: 680px) {{
    .wrap {{ padding: 20px 14px 56px; }}
    nav.arena-tabs {{ gap: 16px; }}
    .arena-tab {{ font-size: 13.5px; }}
    .ev-item {{ grid-template-columns: 1fr; gap: 4px; }}
    .scale-col {{ display: none; }}
    .llm-board td:nth-child(2) {{ min-width: 142px; }}
    .llm-board .elo-ci {{ display: block; margin-left: 0; }}
    .llm-board th.num, .llm-board td.num {{ padding-inline: 6px; }}
    table.lb th.scale-col {{ display: none; }}
  }}
  .ev-verdict {{
    font-size: 13px;
    font-weight: 600;
    color: var(--ink);
    line-height: 1.3;
  }}
  .ev-verdict + .ev-verdict {{ margin-top: 3px; }}
  .ev-verdict-pair + .ev-verdict-pair {{ margin-top: 7px; }}
  .ev-verdict .loser {{ font-weight: 400; color: var(--muted); }}
  .ev-tag {{
    font-size: 11.5px;
    color: var(--muted);
    margin-top: 2px;
  }}
  .ev-quote {{
    font-family: var(--serif);
    font-size: 14.5px;
    line-height: 1.52;
    color: var(--ink);
    max-width: 68ch;
    margin: 0;
  }}
  .ev-quote + .ev-quote {{
    margin-top: 8px;
    padding-top: 8px;
    border-top: 1px dashed var(--rule);
  }}
  .ev-byline {{
    font-size: 12px;
    color: var(--muted);
    margin-top: 5px;
    font-family: var(--sans);
  }}
  .ev-byline a {{ color: var(--muted); border-bottom: 1px solid var(--rule-strong); }}
  .ev-byline a:hover {{ color: var(--ink); border-color: var(--ink); text-decoration: none; }}

  .pager {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-top: 14px;
    font-size: 12.5px;
    color: var(--muted);
  }}
  .pager button {{
    background: var(--surface);
    border: 1px solid var(--rule-strong);
    border-radius: 4px;
    padding: 4px 10px;
    font-size: 12.5px;
    color: var(--ink);
    cursor: pointer;
  }}
  .pager button:disabled {{ opacity: 0.4; cursor: default; }}

  /* Methodology Footer */
  .method-body {{
    font-size: 13px;
    color: var(--ink-2);
    line-height: 1.6;
    max-width: 78ch;
  }}
  .method-body p {{ margin: 0 0 10px; }}
  .method-body code {{
    font-family: var(--mono);
    font-size: 12px;
    background: var(--strip);
    padding: 1px 4px;
    border-radius: 3px;
  }}
  footer.colophon {{
    margin-top: 44px;
    padding-top: 16px;
    border-top: 1px solid var(--rule);
    font-size: 12px;
    color: var(--muted);
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 8px;
  }}
</style>
</head>
<body>
<div class="wrap">
  <header class="masthead">
    <div>
      <h1>Anecdata Arena</h1>
      <p class="masthead-deck">Bradley-Terry preference rankings from verbatim Hacker News practitioner comparisons.</p>
    </div>
    <div class="masthead-meta">
      <span>HN Organic Only</span>
      <a href="https://github.com/spoj/anecdata-arena" target="_blank" rel="noopener noreferrer">GitHub ↗</a>
    </div>
  </header>

  <nav class="arena-tabs" role="tablist" aria-label="Product categories">
    <button class="arena-tab" data-arena="llm" role="tab">LLMs<span class="tab-count" id="tc-llm"></span></button>
    <button class="arena-tab" data-arena="harness" role="tab">Agent Harnesses<span class="tab-count" id="tc-harness"></span></button>
    <button class="arena-tab" data-arena="personal" role="tab">Personal Agents<span class="tab-count" id="tc-personal"></span></button>
    <button class="arena-tab" data-arena="lang" role="tab">Programming Languages<span class="tab-count" id="tc-lang"></span></button>
  </nav>

  <div class="corpus-line" id="corpus-line"></div>
  <div class="knob-strip" id="knob-strip"></div>
  <div id="llm-custom-wrap"></div>

  <div class="table-wrap">
    <table class="lb" id="lb-table">
      <thead id="lb-thead"></thead>
      <tbody id="lb-tbody"></tbody>
    </table>
  </div>
  <div class="halo-strip" id="model-note"></div>

  <section class="block">
    <div class="sec-head">
      <h2>Pairwise Win Rates</h2>
      <span class="sec-sub">Row beats column · empirical HN % and quote count · click a cell to inspect quotes</span>
    </div>
    <div class="table-wrap" id="h2h-wrap"></div>
  </section>

  <section class="block">
    <div class="sec-head">
      <h2>Verbatim Hacker News Quotes</h2>
      <span class="sec-sub" id="ev-count"></span>
    </div>
    <div class="ev-bar" id="ev-bar"></div>
    <div class="ev-list" id="ev-list"></div>
    <div class="pager">
      <span id="ev-page-info"></span>
      <div style="display:flex;gap:6px;">
        <button id="ev-prev">← Prev</button>
        <button id="ev-next">Next →</button>
      </div>
    </div>
  </section>

  <section class="block">
    <div class="sec-head">
      <h2>Methodology</h2>
      <span class="sec-sub">Author-pair deduplicated Bradley-Terry MLE · all solvers run live in-browser</span>
    </div>
    <div class="method-body" id="method-body"></div>
  </section>

  <footer class="colophon">
    <span>Updated {html_lib.escape(gen_date)} · Self-contained zero-CDN HTML · MIT License</span>
    <span><a href="https://github.com/spoj/anecdata-arena" target="_blank" rel="noopener noreferrer">spoj/anecdata-arena</a></span>
  </footer>
</div>

<script id="arena-data" type="application/json">{embedded}</script>
<script>
(function() {{
  "use strict";
  const INITIAL_ARENA = "{initial_arena}";
  const DATA = JSON.parse(document.getElementById("arena-data").textContent);
  const ELO_BASE = DATA.elo_base;
  const ELO_SCALE = DATA.elo_scale;

  // -------------------- Math Core (Exact Parity with Python) --------------------
  function sigmoid(x) {{
    if (x >= 0) {{ const z = Math.exp(-x); return 1.0 / (1.0 + z); }}
    const z = Math.exp(x); return z / (1.0 + z);
  }}
  function logSigmoid(x) {{
    return x >= 0 ? -Math.log1p(Math.exp(-x)) : x - Math.log1p(Math.exp(x));
  }}
  function solveLinear(A_in, b_in) {{
    const n = b_in.length;
    const A = A_in.map((row, i) => row.slice().concat([b_in[i]]));
    for (let col = 0; col < n; col++) {{
      let piv = col, maxA = Math.abs(A[col][col]);
      for (let r = col + 1; r < n; r++) {{
        if (Math.abs(A[r][col]) > maxA) {{ maxA = Math.abs(A[r][col]); piv = r; }}
      }}
      if (maxA < 1e-14) return null;
      if (piv !== col) {{ const t = A[col]; A[col] = A[piv]; A[piv] = t; }}
      const d = A[col][col];
      for (let r = col + 1; r < n; r++) {{
        const f = A[r][col] / d;
        for (let c = col; c <= n; c++) A[r][c] -= f * A[col][c];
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
      const e = new Array(n).fill(0); e[j] = 1;
      const col = solveLinear(M_in, e);
      if (!col) return null;
      for (let i = 0; i < n; i++) inv[i][j] = col[i];
    }}
    return inv;
  }}
  function helmertSE(H, M, extraFree) {{
    const d = (M - 1) + extraFree;
    const N = M + extraFree;
    const Q = Array.from({{length: N}}, () => new Array(d).fill(0));
    for (let k = 0; k < M - 1; k++) {{
      const norm = Math.sqrt((k + 1) * (k + 2));
      for (let i = 0; i <= k; i++) Q[i][k] = 1.0 / norm;
      Q[k + 1][k] = -(k + 1) / norm;
    }}
    for (let e = 0; e < extraFree; e++) Q[M + e][(M - 1) + e] = 1.0;
    const Hsub = Array.from({{length: d}}, () => new Array(d).fill(0));
    for (let a = 0; a < d; a++) {{
      for (let b = 0; b < d; b++) {{
        let s = 0;
        for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) s += Q[i][a] * H[i][j] * Q[j][b];
        Hsub[a][b] = s;
      }}
    }}
    const covSub = invertMatrix(Hsub);
    if (!covSub) return new Array(N).fill(NaN);
    const se = new Array(N).fill(0);
    for (let i = 0; i < N; i++) {{
      let v = 0;
      for (let a = 0; a < d; a++) for (let b = 0; b < d; b++) v += Q[i][a] * covSub[a][b] * Q[i][b];
      se[i] = Math.sqrt(Math.max(v, 0));
    }}
    return se;
  }}

  function decayW(age, hl) {{
    if (hl === null || hl === undefined || hl === "inf") return 1.0;
    return Math.pow(2.0, -age / Number(hl));
  }}

  function buildWinMatrixJS(pairs, entities, hl) {{
    const M = entities.length;
    const idx = Object.fromEntries(entities.map((e, i) => [e, i]));
    const W = Array.from({{length: M}}, () => new Array(M).fill(0));
    const rc = Array.from({{length: M}}, () => Array.from({{length: M}}, () => [0, 0, 0]));
    const rawN = new Array(M).fill(0);
    const authors = Array.from({{length: M}}, () => new Set());
    const allAuthors = new Set();
    const groups = new Map();
    for (const r of pairs) {{
      if (!groups.has(r.gid)) groups.set(r.gid, []);
      groups.get(r.gid).push(r);
    }}
    for (const rows of groups.values()) {{
      const i = idx[rows[0].sp[0]], j = idx[rows[0].sp[1]];
      const ws = rows.map(r => decayW(r.age, hl));
      const gW = Math.max(...ws);
      const wSum = ws.reduce((a, b) => a + b, 0);
      const meanY = rows.reduce((s, r, k) => s + ws[k] * r.cy, 0) / wSum;
      W[i][j] += gW * meanY; W[j][i] += gW * (1 - meanY);
      const au = rows[0].au.toLowerCase();
      authors[i].add(au); authors[j].add(au); allAuthors.add(au);
      for (const r of rows) {{
        rawN[i]++; rawN[j]++;
        if (r.cy > 0.75) {{ rc[i][j][0]++; rc[j][i][2]++; }}
        else if (r.cy < 0.25) {{ rc[i][j][2]++; rc[j][i][0]++; }}
        else {{ rc[i][j][1]++; rc[j][i][1]++; }}
      }}
    }}
    return {{W, rc, rawN, authorsN: authors.map(s => s.size), netVotes: groups.size, nAuthors: allAuthors.size}};
  }}

  function fitBTJS(W, lam) {{
    const M = W.length;
    function ev(beta) {{
      let ll = 0;
      const g = new Array(M).fill(0);
      const H = Array.from({{length: M}}, () => new Array(M).fill(0));
      for (let i = 0; i < M; i++) {{
        ll -= 0.5 * lam * beta[i] * beta[i];
        g[i] -= lam * beta[i];
        H[i][i] += lam;
        for (let j = 0; j < M; j++) {{
          if (i === j) continue;
          const wij = W[i][j], nij = wij + W[j][i], diff = beta[i] - beta[j];
          if (wij > 0) ll += wij * logSigmoid(diff);
          if (nij > 0) {{
            const p = sigmoid(diff);
            g[i] += wij - nij * p;
            const v = nij * p * (1 - p);
            H[i][i] += v; H[i][j] -= v;
          }}
        }}
      }}
      return {{ll, g, H}};
    }}
    let beta = new Array(M).fill(0);
    for (let it = 0; it < 80; it++) {{
      const {{ll, g, H}} = ev(beta);
      if (Math.max(...g.map(Math.abs)) < 1e-12) break;
      let step = solveLinear(H, g) || g.slice();
      let slope = g.reduce((s, v, i) => s + v * step[i], 0);
      if (slope <= 0) {{ step = g.slice(); slope = g.reduce((s, v) => s + v * v, 0); }}
      let a = 1.0;
      while (a > 1e-12) {{
        const cand = beta.map((b, i) => b + a * step[i]);
        if (ev(cand).ll >= ll + 1e-4 * a * slope - 1e-12 * (1.0 + Math.abs(ll))) {{ beta = cand; break; }}
        a *= 0.5;
      }}
    }}
    const mb = beta.reduce((a, b) => a + b, 0) / M;
    beta = beta.map(x => x - mb);
    const fin = ev(beta);
    const seB = helmertSE(fin.H, M, 0);
    return {{beta, elo: beta.map(b => ELO_BASE + ELO_SCALE * b), seElo: seB.map(s => ELO_SCALE * s)}};
  }}

  function fitHarnessJointJS(pairs, entities, ecosystems, hl, lamB, lamT) {{
    const M = entities.length, E = ecosystems.length, N = M + E;
    const idx = Object.fromEntries(entities.map((e, i) => [e, i]));
    const ecoIdx = Object.fromEntries(ecosystems.map((e, i) => [e, i]));
    const groups = new Map();
    for (const r of pairs) {{
      if (!groups.has(r.gid)) groups.set(r.gid, []);
      groups.get(r.gid).push(r);
    }}
    const obs = [];
    for (const rows of groups.values()) {{
      const m1 = rows[0].sp[0], m2 = rows[0].sp[1];
      const i = idx[m1], j = idx[m2];
      const ws = rows.map(r => decayW(r.age, hl));
      const gW = Math.max(...ws);
      const wSum = ws.reduce((a, b) => a + b, 0);
      const yBar = rows.reduce((s, r, k) => s + ws[k] * r.cy, 0) / wSum;
      const x = new Array(E).fill(0);
      for (let k = 0; k < rows.length; k++) {{
        const r = rows[k];
        if (r.tag === "bundled") {{
          let la = r.la, lb = r.lb;
          if (r.a !== m1) {{ const t = la; la = lb; lb = t; }}
          if (la !== lb) {{
            if (la in ecoIdx) x[ecoIdx[la]] += ws[k] / wSum;
            if (lb in ecoIdx) x[ecoIdx[lb]] -= ws[k] / wSum;
          }}
        }}
      }}
      obs.push({{i, j, y: yBar, w: gW, x}});
    }}
    function ev(phi) {{
      let ll = 0;
      const g = new Array(N).fill(0);
      const H = Array.from({{length: N}}, () => new Array(N).fill(0));
      for (let i = 0; i < M; i++) {{ ll -= 0.5 * lamB * phi[i] * phi[i]; g[i] -= lamB * phi[i]; H[i][i] += lamB; }}
      for (let e = 0; e < E; e++) {{ ll -= 0.5 * lamT * phi[M + e] * phi[M + e]; g[M + e] -= lamT * phi[M + e]; H[M + e][M + e] += lamT; }}
      for (const o of obs) {{
        let eta = phi[o.i] - phi[o.j];
        for (let e = 0; e < E; e++) eta += o.x[e] * phi[M + e];
        ll += o.w * (o.y * logSigmoid(eta) + (1 - o.y) * logSigmoid(-eta));
        const p = sigmoid(eta);
        const r = o.w * (o.y - p);
        g[o.i] += r; g[o.j] -= r;
        const v = o.w * p * (1 - p);
        H[o.i][o.i] += v; H[o.j][o.j] += v; H[o.i][o.j] -= v; H[o.j][o.i] -= v;
        for (let e = 0; e < E; e++) {{
          const xe = o.x[e];
          if (xe === 0) continue;
          g[M + e] += r * xe;
          const vxe = v * xe;
          H[o.i][M + e] += vxe; H[M + e][o.i] += vxe;
          H[o.j][M + e] -= vxe; H[M + e][o.j] -= vxe;
          for (let e2 = 0; e2 < E; e2++) H[M + e][M + e2] += vxe * o.x[e2];
        }}
      }}
      return {{ll, g, H}};
    }}
    let phi = new Array(N).fill(0);
    for (let it = 0; it < 80; it++) {{
      const {{ll, g, H}} = ev(phi);
      if (Math.max(...g.map(Math.abs)) < 1e-12) break;
      const Hreg = H.map((row, i) => row.map((v, j) => v + (i === j ? 1e-12 : 0)));
      let step = solveLinear(Hreg, g) || g.slice();
      let slope = g.reduce((s, v, i) => s + v * step[i], 0);
      if (slope <= 0) {{ step = g.slice(); slope = g.reduce((s, v) => s + v * v, 0); }}
      let a = 1.0;
      while (a > 1e-12) {{
        const cand = phi.map((v, i) => v + a * step[i]);
        if (ev(cand).ll >= ll + 1e-4 * a * slope - 1e-12 * (1.0 + Math.abs(ll))) {{ phi = cand; break; }}
        a *= 0.5;
      }}
    }}
    const mb = phi.slice(0, M).reduce((a, b) => a + b, 0) / M;
    for (let i = 0; i < M; i++) phi[i] -= mb;
    const fin = ev(phi);
    const se = helmertSE(fin.H, M, E);
    const beta = phi.slice(0, M), theta = phi.slice(M);
    return {{
      beta, theta,
      elo: beta.map(b => ELO_BASE + ELO_SCALE * b),
      thetaElo: theta.map(t => ELO_SCALE * t),
      seElo: se.slice(0, M).map(s => ELO_SCALE * s),
    }};
  }}

  // -------------------- UI State --------------------
  const state = {{
    arena: INITIAL_ARENA,
    llmPreset: "observed",
    llmSpeedW: DATA.llm.rum_3factor.l_bar,
    llmCostW: DATA.llm.rum_3factor.c_bar,
    llmPrices: Object.fromEntries(DATA.llm.entities.map(m => [m, DATA.llm.meta[m].price_output])),
    llmSpeeds: Object.fromEntries(DATA.llm.entities.map(m => [m, DATA.llm.meta[m].speed_tps])),
    harnessMode: "model_adjusted",
    harnessHL: "180",
    personalDep: "all",
    personalCrit: "all",
    personalHL: "inf",
    langCrit: "all",
    langHL: "inf",
    filterEntity: "all",
    filterPair: null,
    filterTag: "all",
    filterSearch: "",
    evPage: 1,
    evPageSize: 20,
  }};

  function esc(s) {{
    return String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }}
  function safeUrl(u) {{
    const s = String(u || "").trim();
    return (s.startsWith("https://") || s.startsWith("http://")) ? s : "#";
  }}
  function truncText(s, maxLen) {{
    const t = String(s || "").trim();
    if (t.length <= maxLen) return t;
    return t.slice(0, maxLen - 1).trimEnd() + "…";
  }}

  const TAG_LABELS = {{
    llm: {{ quality: "Pure Quality", speed: "Speed", cost: "Cost", speed_and_cost: "Speed + Cost" }},
    harness: {{ same_model: "Same-model", harness_ux: "Harness UX", bundled: "Bundled" }},
    personal: {{ overall: "Overall", capability: "Capability", polish: "Setup & Polish", trust: "Privacy & Trust" }},
    lang: {{ overall: "Overall", velocity: "Velocity", performance: "Performance", safety: "Safety" }},
  }};

  // -------------------- Inline SVG Generators (Tufte Scale & Sparkline) --------------------
  const scaleWidth = 220, scalePad = 10;
  function scaleX(v, minE, maxE) {{
    return scalePad + ((Math.max(minE, Math.min(maxE, v)) - minE) / (maxE - minE)) * (scaleWidth - 2 * scalePad);
  }}
  function makeScaleSVG(elo, lo, hi, baseElo, minE, maxE, showGhost) {{
    const w = scaleWidth, h = 24;
    const x = v => scaleX(v, minE, maxE);
    const x0 = x(1500), xc = x(elo);
    let svg = `<svg viewBox="0 0 ${{w}} ${{h}}" width="220" height="24" style="display:block;overflow:visible;">`;
    // 1500 baseline hairline
    svg += `<line x1="${{x0.toFixed(1)}}" y1="2" x2="${{x0.toFixed(1)}}" y2="22" stroke="#d4d4d8" stroke-width="1" stroke-dasharray="2 2" />`;
    if (showGhost && Number.isFinite(baseElo)) {{
      const xb = x(baseElo);
      svg += `<line x1="${{xb.toFixed(1)}}" y1="12" x2="${{xc.toFixed(1)}}" y2="12" stroke="#a1a1aa" stroke-width="1.5" />`;
      svg += `<circle cx="${{xb.toFixed(1)}}" cy="12" r="3" fill="#fbfbfa" stroke="#a1a1aa" stroke-width="1.3" />`;
    }} else if (Number.isFinite(lo) && Number.isFinite(hi)) {{
      const x1 = x(lo), x2 = x(hi);
      svg += `<line x1="${{x1.toFixed(1)}}" y1="12" x2="${{x2.toFixed(1)}}" y2="12" stroke="#71717a" stroke-width="1.6" />`;
      svg += `<line x1="${{x1.toFixed(1)}}" y1="8.5" x2="${{x1.toFixed(1)}}" y2="15.5" stroke="#71717a" stroke-width="1.2" />`;
      svg += `<line x1="${{x2.toFixed(1)}}" y1="8.5" x2="${{x2.toFixed(1)}}" y2="15.5" stroke="#71717a" stroke-width="1.2" />`;
    }}
    svg += `<circle cx="${{xc.toFixed(1)}}" cy="12" r="3.8" fill="#18181b" />`;
    svg += `</svg>`;
    return svg;
  }}

  function makeSparklineSVG(vals) {{
    if (!vals || vals.length < 2) return "";
    const w = 64, h = 20, pad = 4;
    const minV = Math.min(...vals, 1320), maxV = Math.max(...vals, 1680);
    const span = Math.max(80, maxV - minV);
    const pts = vals.map((v, i) => {{
      const px = pad + (i / (vals.length - 1)) * (w - 2 * pad);
      const py = h - pad - ((v - minV) / span) * (h - 2 * pad);
      return [px, py];
    }});
    const d = pts.map((p, i) => (i === 0 ? "M" : "L") + p[0].toFixed(1) + "," + p[1].toFixed(1)).join(" ");
    const delta = vals[vals.length - 1] - vals[0];
    const col = delta >= 15 ? "#15803d" : (delta <= -15 ? "#b91c1c" : "#52525b");
    const last = pts[pts.length - 1];
    return `<svg viewBox="0 0 ${{w}} ${{h}}" width="64" height="20" style="display:inline-block;vertical-align:middle;" title="All-time → 1y → 6m → 3m: ${{vals.map(v => v.toFixed(0)).join(' → ')}}"><path d="${{d}}" fill="none" stroke="${{col}}" stroke-width="1.5" stroke-linejoin="round" /><circle cx="${{last[0].toFixed(1)}}" cy="${{last[1].toFixed(1)}}" r="2.2" fill="${{col}}" /></svg>`;
  }}

  function fmtShift(deltaRank) {{
    if (!deltaRank) return `<span class="rank-shift shift-zero">·</span>`;
    return deltaRank > 0
      ? `<span class="rank-shift shift-pos">↑${{deltaRank}}</span>`
      : `<span class="rank-shift shift-neg">↓${{Math.abs(deltaRank)}}</span>`;
  }}

  // -------------------- Compute Active Arena View --------------------
  function computeView() {{
    const A = state.arena;
    if (A === "llm") {{
      const d = DATA.llm;
      const obs = d.observed;
      const rum = d.rum_3factor;
      const obsRank = Object.fromEntries(obs.leaderboard.map(r => [r.id, r.rank]));
      const obsElo = obs.elo_by_id;
      const isObs = (state.llmPreset === "observed");
      const astra = obs.leaderboard.find(r => r.id === "gpt-6.3-astra");
      const earlyNote = Date.parse(d.window[1]) - Date.parse(d.meta[astra.id].launch) < 2 * 86400000
        ? `<strong>Early estimate.</strong> GPT-6.3 Astra has ${{astra.raw_n}} comparisons from ${{astra.authors_n}} authors (${{astra.weighted_n}} net votes). Its rank may shift as more reports come in. `
        : "";
      function modelSpecs(m, price, speed) {{
        const meta = d.meta[m];
        const approx = meta.estimated_speed && speed === meta.speed_tps ? "≈" : "";
        return `${{meta.sub}} · $${{price}}/M · ${{approx}}${{speed}} t/s`;
      }}

      let rows;
      if (isObs) {{
        rows = obs.leaderboard.map(r => ({{
          id: r.id, label: r.label, sub: modelSpecs(r.id, d.meta[r.id].price_output, d.meta[r.id].speed_tps),
          elo: r.elo, lo: r.elo_ci_low, hi: r.elo_ci_high, baseElo: r.elo, baseRank: r.rank,
          pureElo: rum.alpha_elo_by_id[r.id],
          effCost: d.meta[r.id].effective_task_cost, latS: d.meta[r.id].latency_index,
          rawN: r.raw_n, authN: r.authors_n, winRate: r.win_rate, showGhost: false,
        }}));
      }} else {{
        const gc = rum.gamma_cost, gl = rum.gamma_lat;
        const sc = state.llmCostW, sl = state.llmSpeedW;
        const rawU = d.entities.map(m => {{
          const p = Math.max(0.05, state.llmPrices[m]);
          const sp = Math.max(5, state.llmSpeeds[m]);
          const v = d.meta[m].verbosity_mult;
          return rum.alpha_by_id[m] - sc * gc * Math.log(p * v) - sl * gl * Math.log(1000 * v / sp);
        }});
        const meanU = rawU.reduce((a, b) => a + b, 0) / rawU.length;
        const cfElo = rawU.map(u => ELO_BASE + ELO_SCALE * (u - meanU));
        rows = d.entities.map((m, i) => {{
          const ob = obs.leaderboard.find(x => x.id === m);
          const p = Math.max(0.05, state.llmPrices[m]);
          const sp = Math.max(5, state.llmSpeeds[m]);
          const v = d.meta[m].verbosity_mult;
          const isPure = (state.llmPreset === "pure_quality" && Math.abs(p - d.meta[m].price_output) < 1e-6 && Math.abs(sp - d.meta[m].speed_tps) < 1e-6);
          return {{
            id: m, label: d.meta[m].label, sub: modelSpecs(m, p, sp),
            elo: cfElo[i],
            lo: isPure ? rum.alpha_elo_ci_low[m] : NaN,
            hi: isPure ? rum.alpha_elo_ci_high[m] : NaN,
            baseElo: obsElo[m], baseRank: obsRank[m],
            pureElo: rum.alpha_elo_by_id[m],
            effCost: p * v, latS: 1000 * v / sp,
            rawN: ob.raw_n, authN: ob.authors_n, winRate: ob.win_rate, showGhost: true,
          }};
        }}).sort((a, b) => b.elo - a.elo);
      }}
      return {{
        rows, h2h: obs.h2h,
        corpusLine: `${{obs.sample_counts.raw_quotes}} HN comparisons · ${{obs.sample_counts.unique_authors}} unique authors · ${{d.window[0]}} → ${{d.window[1]}} · max 1 net vote / author-pair`,
        note: earlyNote + (isObs
          ? `Observed HN Bradley-Terry fit (R²=${{obs.diagnostics.mcfadden_r2.toFixed(3)}}, λ=${{obs.lambda}}). Switch to Pure Quality or drag Speed / Cost weights to decompose observed preference along the 3 LLM axes.`
          : `3-Factor RUM: α_quality − ${{(100*state.llmCostW).toFixed(0)}}%·γ_cost·ln(p·v) − ${{(100*state.llmSpeedW).toFixed(0)}}%·γ_lat·ln(wait). Open circle shows Observed HN Elo; filled dot shows adjusted Elo.`),
      }};
    }}

    if (A === "harness") {{
      const d = DATA.harness;
      const mode = state.harnessMode;
      const hl = state.harnessHL;
      const fit = d.fits[mode][hl];
      const rawFit = d.fits.raw_bundled[hl];
      const rawRank = Object.fromEntries(rawFit.leaderboard.map(r => [r.id, r.rank]));
      const rawElo = rawFit.elo_by_id;
      const traj = mode === "raw_bundled" ? d.trajectory_raw : d.trajectory_adj;
      const showGhost = (mode !== "raw_bundled");
      const rows = fit.leaderboard.map(r => ({{
        id: r.id, label: r.label, sub: d.meta[r.id].sub,
        elo: r.elo, lo: r.elo_ci_low, hi: r.elo_ci_high,
        baseElo: rawElo[r.id], baseRank: rawRank[r.id],
        deltaRaw: r.elo - rawElo[r.id],
        traj: traj[r.id],
        rawN: r.raw_n, authN: r.authors_n, winRate: r.win_rate, showGhost,
      }}));
      let note = "";
      if (mode === "model_adjusted") {{
        const mh = fit.model_halo;
        const parts = d.ecosystems.map(e => `${{e}} ${{mh[e].elo >= 0 ? "+" : ""}}${{mh[e].elo.toFixed(0)}} Elo`);
        note = `<strong>Estimated bundled-model halo absorbed (θ):</strong> ${{parts.join(" · ")}} (relative to model-agnostic baseline; open circles show Raw As-Bundled Elo).`;
      }} else if (mode === "same_model_ux") {{
        note = `Restricted strictly to <strong>${{fit.sample_counts.raw_quotes}}</strong> same-model &amp; pure harness-UX HN quotes (dropping ${{d.scope_counts.bundled || 0}} bundled model/plan comparisons). Open circles show Raw As-Bundled Elo.`;
      }} else {{
        note = `Raw time-decayed Bradley-Terry (half-life = ${{hl === "inf" ? "∞" : hl + "d"}}) — first-party harnesses keep full credit/drag of their bundled model and subscription resets.`;
      }}
      const hlTxt = hl === "inf" ? "all-time unweighted" : `${{hl}}-day exponential half-life`;
      return {{
        rows, h2h: fit.h2h,
        corpusLine: `${{d.fits.raw_bundled.inf.sample_counts.raw_quotes}} HN comparisons (${{d.scope_counts.same_model || 0}} same-model · ${{d.scope_counts.harness_ux || 0}} harness-UX · ${{d.scope_counts.bundled || 0}} bundled) · ${{d.fits.raw_bundled.inf.sample_counts.unique_authors}} authors · ${{d.window[0]}} → ${{d.window[1]}} · ${{hlTxt}}`,
        note,
      }};
    }}

    if (A === "personal") {{
      const d = DATA.personal;
      const dep = state.personalDep;
      const crit = state.personalCrit;
      const hl = state.personalHL;
      const key = `${{dep}}_${{crit}}_${{hl}}`;
      const fit = d.fits[key];
      const baseFit = d.fits[`all_all_${{hl}}`];
      const baseRank = Object.fromEntries(baseFit.leaderboard.map(r => [r.id, r.rank]));
      const baseElo = baseFit.elo_by_id;
      const showGhost = (crit !== "all" || dep !== "all");
      const capFit = d.fits[`${{dep}}_capability_${{hl}}`];
      const polFit = d.fits[`${{dep}}_polish_${{hl}}`];
      const truFit = d.fits[`${{dep}}_trust_${{hl}}`];
      const capObs = Object.fromEntries(capFit.leaderboard.map(x => [x.id, x.raw_n > 0 ? capFit.elo_by_id[x.id] : null]));
      const polObs = Object.fromEntries(polFit.leaderboard.map(x => [x.id, x.raw_n > 0 ? polFit.elo_by_id[x.id] : null]));
      const truObs = Object.fromEntries(truFit.leaderboard.map(x => [x.id, x.raw_n > 0 ? truFit.elo_by_id[x.id] : null]));

      const rows = fit.leaderboard.map(r => ({{
        id: r.id, label: r.label, sub: d.meta[r.id].sub,
        deployment: d.meta[r.id].deployment,
        observed: r.raw_n > 0,
        elo: r.elo, lo: r.elo_ci_low, hi: r.elo_ci_high,
        baseElo: baseElo[r.id], baseRank: baseRank[r.id],
        cap: capObs[r.id], pol: polObs[r.id], tru: truObs[r.id],
        rawN: r.raw_n, authN: r.authors_n, winRate: r.win_rate, showGhost: showGhost && r.raw_n > 0,
      }}));
      const critMap = {{ all: "all criteria", capability: "Capability & Autonomy", polish: "Setup & Polish", trust: "Privacy & Trust" }};
      const depMap = {{ all: "all 7 contenders", managed: "Managed Cloud only (Dots, Duet, Grok Bot, Muse)", self_hosted: "Self-Hosted / DIY only (OpenClaw, Hermes, Claude Code)" }};
      const hlTxt = hl === "inf" ? "all 2026" : "90-day half-life";
      let note;
      if (dep === "all" && crit === "all") {{
        note = `Unified Bradley-Terry across all 7 personal / always-on agents (R²=${{fit.diagnostics.mcfadden_r2.toFixed(3)}}, λ=${{fit.lambda}}, ${{hlTxt}}). Slice by <strong>Deployment</strong> to isolate within-tier Managed Cloud vs Self-Hosted battles, or by <strong>Criterion</strong> to compare Capability, Setup &amp; Polish, and Privacy &amp; Trust.`;
      }} else {{
        note = `Filtered strictly to <strong>${{depMap[dep]}}</strong> · <strong>${{critMap[crit]}}</strong> (n=${{fit.sample_counts.raw_quotes}}, λ=${{fit.lambda}}, ${{hlTxt}}). Open circles show Unified All-7 All-Criteria Elo.`;
      }}
      return {{
        rows, h2h: fit.h2h,
        corpusLine: `${{d.fits.all_all_inf.sample_counts.raw_quotes}} HN comparisons (${{d.deployment_counts.managed_within}} managed · ${{d.deployment_counts.self_hosted_within}} self-hosted · ${{d.deployment_counts.cross_tier}} cross-tier) · ${{d.fits.all_all_inf.sample_counts.unique_authors}} authors · ${{d.window[0]}} → ${{d.window[1]}} · showing ${{fit.sample_counts.raw_quotes}} quotes`,
        note,
      }};
    }}

    // Programming Languages
    const d = DATA.lang;
    const key = `${{state.langCrit}}_${{state.langHL}}`;
    const fit = d.fits[key];
    const baseFit = d.fits[`all_${{state.langHL}}`];
    const baseRank = Object.fromEntries(baseFit.leaderboard.map(r => [r.id, r.rank]));
    const baseElo = baseFit.elo_by_id;
    const showGhost = (state.langCrit !== "all");
    const velFit = d.fits[`velocity_${{state.langHL}}`];
    const perfFit = d.fits[`performance_${{state.langHL}}`];
    const safeFit = d.fits[`safety_${{state.langHL}}`];
    const velObs = Object.fromEntries(velFit.leaderboard.map(x => [x.id, x.raw_n > 0 ? velFit.elo_by_id[x.id] : null]));
    const perfObs = Object.fromEntries(perfFit.leaderboard.map(x => [x.id, x.raw_n > 0 ? perfFit.elo_by_id[x.id] : null]));
    const safeObs = Object.fromEntries(safeFit.leaderboard.map(x => [x.id, x.raw_n > 0 ? safeFit.elo_by_id[x.id] : null]));

    const rows = fit.leaderboard.map(r => ({{
      id: r.id, label: r.label, sub: d.meta[r.id].sub,
      observed: r.raw_n > 0,
      elo: r.elo, lo: r.elo_ci_low, hi: r.elo_ci_high,
      baseElo: baseElo[r.id], baseRank: baseRank[r.id],
      vel: velObs[r.id], perf: perfObs[r.id], safe: safeObs[r.id],
      rawN: r.raw_n, authN: r.authors_n, winRate: r.win_rate, showGhost: showGhost && r.raw_n > 0,
    }}));
    const critName = state.langCrit === "all" ? "all criteria" : state.langCrit;
    return {{
      rows, h2h: fit.h2h,
      corpusLine: `${{d.fits.all_inf.sample_counts.raw_quotes}} HN comparisons · ${{d.fits.all_inf.sample_counts.unique_authors}} unique authors · ${{d.window[0]}} → ${{d.window[1]}} · showing ${{critName}} (${{fit.sample_counts.raw_quotes}} quotes)`,
      note: showGhost
        ? `Filtered strictly to <strong>${{critName}}</strong> HN comparisons (n=${{fit.sample_counts.raw_quotes}}, λ=${{fit.lambda}}). Open circles show All-Criteria Elo.`
        : `Unified Bradley-Terry across all hands-on HN language comparisons (R²=${{fit.diagnostics.mcfadden_r2.toFixed(3)}}, λ=${{fit.lambda}}). Switch criterion above to see how rankings flip between Velocity, Performance, and Safety.`,
    }};
  }}

  // -------------------- Render Knobs --------------------
  function renderKnobs() {{
    const strip = document.getElementById("knob-strip");
    const customWrap = document.getElementById("llm-custom-wrap");
    customWrap.innerHTML = "";

    if (state.arena === "llm") {{
      const presets = [
        ["observed", "Observed HN"],
        ["pure_quality", "Pure Quality"],
        ["interactive_free", "Interactive (Free)"],
        ["balanced_api", "Balanced API"],
        ["cost_sensitive", "Cost-Sensitive"],
      ];
      strip.innerHTML = `
        <div class="knob-group">
          <span class="knob-label">View</span>
          <div class="seg">${{presets.map(([k, l]) => `<button data-llm-preset="${{k}}" class="${{state.llmPreset === k ? "active" : ""}}">${{l}}</button>`).join("")}}</div>
        </div>
        <div class="knob-group">
          <label class="slider-inline">Speed <input type="range" id="sl-speed" min="0" max="1" step="0.02" value="${{state.llmSpeedW.toFixed(2)}}" /><span class="slider-val" id="sv-speed">${{(100*state.llmSpeedW).toFixed(0)}}%</span></label>
          <label class="slider-inline">Cost <input type="range" id="sl-cost" min="0" max="1" step="0.02" value="${{state.llmCostW.toFixed(2)}}" /><span class="slider-val" id="sv-cost">${{(100*state.llmCostW).toFixed(0)}}%</span></label>
        </div>
      `;
      strip.querySelectorAll("[data-llm-preset]").forEach(btn => {{
        btn.addEventListener("click", () => {{
          const k = btn.dataset.llmPreset;
          state.llmPreset = k;
          const rum = DATA.llm.rum_3factor;
          if (k === "pure_quality") {{ state.llmCostW = 0; state.llmSpeedW = 0; }}
          else if (k === "interactive_free") {{ state.llmCostW = 0; state.llmSpeedW = rum.l_bar; }}
          else if (k === "balanced_api") {{ state.llmCostW = rum.c_bar; state.llmSpeedW = rum.l_bar; }}
          else if (k === "cost_sensitive") {{ state.llmCostW = 1; state.llmSpeedW = 1; }}
          renderAll();
        }});
      }});
      document.getElementById("sl-speed").addEventListener("input", e => {{
        state.llmSpeedW = parseFloat(e.target.value);
        if (state.llmPreset === "observed") state.llmPreset = "custom";
        else state.llmPreset = "custom";
        document.getElementById("sv-speed").textContent = `${{(100*state.llmSpeedW).toFixed(0)}}%`;
        strip.querySelectorAll("[data-llm-preset]").forEach(b => b.classList.remove("active"));
        renderTableAndMatrix();
      }});
      document.getElementById("sl-cost").addEventListener("input", e => {{
        state.llmCostW = parseFloat(e.target.value);
        state.llmPreset = "custom";
        document.getElementById("sv-cost").textContent = `${{(100*state.llmCostW).toFixed(0)}}%`;
        strip.querySelectorAll("[data-llm-preset]").forEach(b => b.classList.remove("active"));
        renderTableAndMatrix();
      }});

      // Optional collapsed per-model $/M & tok/s overrides
      const specRows = DATA.llm.observed.leaderboard.map(r => {{
        const m = r.id, meta = DATA.llm.meta[m];
        return `<tr>
          <td>${{esc(meta.label)}}</td>
          <td class="num"><input class="spec-num-input" data-spec-p="${{m}}" type="number" step="0.5" min="0.1" max="500" value="${{state.llmPrices[m]}}" /></td>
          <td class="num">${{meta.verbosity_mult.toFixed(2)}}×</td>
          <td class="num"><input class="spec-num-input" data-spec-s="${{m}}" type="number" step="5" min="5" max="1000" value="${{state.llmSpeeds[m]}}" /></td>
        </tr>`;
      }}).join("");
      customWrap.innerHTML = `<details class="llm-custom"><summary>Adjust per-model $/1M output price or serving tok/s (optional)</summary>
        <p>GPT-6.3 Astra uses the 6.2 verbosity assumption and an estimated 55 tokens/s, based on <a href="https://github.com/spoj/anecdata-arena/tree/main/llm#astra-63">OpenAI’s announced 25% speed increase</a>. These settings affect the scenarios only.</p>
        <div style="margin-top:6px;"><button class="link-btn" id="reset-llm-specs">Reset to Dec 2026 specs</button></div>
        <table class="custom-spec-table"><thead><tr><th>Model</th><th class="num">Output $/1M</th><th class="num">Verbosity</th><th class="num">Speed (tok/s)</th></tr></thead><tbody>${{specRows}}</tbody></table>
      </details>`;
      customWrap.querySelectorAll("[data-spec-p]").forEach(inp => {{
        inp.addEventListener("input", () => {{
          const v = parseFloat(inp.value);
          if (Number.isFinite(v) && v > 0) {{
            state.llmPrices[inp.dataset.specP] = v;
            if (state.llmPreset === "observed") {{ state.llmPreset = "custom"; }}
            renderTableAndMatrix();
          }}
        }});
      }});
      customWrap.querySelectorAll("[data-spec-s]").forEach(inp => {{
        inp.addEventListener("input", () => {{
          const v = parseFloat(inp.value);
          if (Number.isFinite(v) && v > 0) {{
            state.llmSpeeds[inp.dataset.specS] = v;
            if (state.llmPreset === "observed") {{ state.llmPreset = "custom"; }}
            renderTableAndMatrix();
          }}
        }});
      }});
      document.getElementById("reset-llm-specs").addEventListener("click", () => {{
        DATA.llm.entities.forEach(m => {{
          state.llmPrices[m] = DATA.llm.meta[m].price_output;
          state.llmSpeeds[m] = DATA.llm.meta[m].speed_tps;
        }});
        renderAll();
      }});
      return;
    }}

    if (state.arena === "harness") {{
      const modes = [
        ["model_adjusted", "Model-Adjusted"],
        ["same_model_ux", "Same-Model / UX Only"],
        ["raw_bundled", "Raw (As-Bundled)"],
      ];
      const hls = [["90", "3m (90d)"], ["180", "6m (180d)"], ["365", "1y (365d)"], ["inf", "All-time"]];
      strip.innerHTML = `
        <div class="knob-group">
          <span class="knob-label">Model Confounding</span>
          <div class="seg">${{modes.map(([k, l]) => `<button data-h-mode="${{k}}" class="${{state.harnessMode === k ? "active" : ""}}">${{l}}</button>`).join("")}}</div>
        </div>
        <div class="knob-group">
          <span class="knob-label">Recency Half-Life</span>
          <div class="seg">${{hls.map(([k, l]) => `<button data-h-hl="${{k}}" class="${{state.harnessHL === k ? "active" : ""}}">${{l}}</button>`).join("")}}</div>
        </div>
      `;
      strip.querySelectorAll("[data-h-mode]").forEach(b => b.addEventListener("click", () => {{ state.harnessMode = b.dataset.hMode; renderAll(); }}));
      strip.querySelectorAll("[data-h-hl]").forEach(b => b.addEventListener("click", () => {{ state.harnessHL = b.dataset.hHl; renderAll(); }}));
      return;
    }}

    if (state.arena === "personal") {{
      const deps = [
        ["all", "All (7)"],
        ["managed", "Managed Cloud (4)"],
        ["self_hosted", "Self-Hosted / DIY (3)"],
      ];
      const crits = [
        ["all", "All Criteria"],
        ["capability", "Capability"],
        ["polish", "Setup & Polish"],
        ["trust", "Privacy & Trust"],
      ];
      const wins = [["inf", "All 2026"], ["90", "3m Decay (90d)"]];
      strip.innerHTML = `
        <div class="knob-group">
          <span class="knob-label">Deployment</span>
          <div class="seg">${{deps.map(([k, l]) => `<button data-p-dep="${{k}}" class="${{state.personalDep === k ? "active" : ""}}">${{l}}</button>`).join("")}}</div>
        </div>
        <div class="knob-group">
          <span class="knob-label">Criterion</span>
          <div class="seg">${{crits.map(([k, l]) => `<button data-p-crit="${{k}}" class="${{state.personalCrit === k ? "active" : ""}}">${{l}}</button>`).join("")}}</div>
        </div>
        <div class="knob-group">
          <span class="knob-label">Window</span>
          <div class="seg">${{wins.map(([k, l]) => `<button data-p-hl="${{k}}" class="${{state.personalHL === k ? "active" : ""}}">${{l}}</button>`).join("")}}</div>
        </div>
      `;
      strip.querySelectorAll("[data-p-dep]").forEach(b => b.addEventListener("click", () => {{
        state.personalDep = b.dataset.pDep;
        state.filterEntity = "all";
        state.filterPair = null;
        state.evPage = 1;
        renderAll();
      }}));
      strip.querySelectorAll("[data-p-crit]").forEach(b => b.addEventListener("click", () => {{ state.personalCrit = b.dataset.pCrit; renderAll(); }}));
      strip.querySelectorAll("[data-p-hl]").forEach(b => b.addEventListener("click", () => {{ state.personalHL = b.dataset.pHl; renderAll(); }}));
      return;
    }}

    const crits = [
      ["all", "All Criteria"],
      ["velocity", "Velocity & Ergonomics"],
      ["performance", "Performance & Control"],
      ["safety", "Safety & Maintainability"],
    ];
    const wins = [["inf", "2024–2026"], ["365", "1y Decay"]];
    strip.innerHTML = `
      <div class="knob-group">
        <span class="knob-label">Criterion</span>
        <div class="seg">${{crits.map(([k, l]) => `<button data-l-crit="${{k}}" class="${{state.langCrit === k ? "active" : ""}}">${{l}}</button>`).join("")}}</div>
      </div>
      <div class="knob-group">
        <span class="knob-label">Window</span>
        <div class="seg">${{wins.map(([k, l]) => `<button data-l-hl="${{k}}" class="${{state.langHL === k ? "active" : ""}}">${{l}}</button>`).join("")}}</div>
      </div>
    `;
    strip.querySelectorAll("[data-l-crit]").forEach(b => b.addEventListener("click", () => {{ state.langCrit = b.dataset.lCrit; renderAll(); }}));
    strip.querySelectorAll("[data-l-hl]").forEach(b => b.addEventListener("click", () => {{ state.langHL = b.dataset.lHl; renderAll(); }}));
  }}

  // -------------------- Render Table + H2H Matrix --------------------
  function renderTableAndMatrix() {{
    const view = computeView();
    document.getElementById("corpus-line").innerHTML = `<span>${{view.corpusLine}}</span><span class="mono">Mean Elo = 1500</span>`;
    document.getElementById("model-note").innerHTML = view.note;

    const rows = view.rows;
    const allVals = [];
    rows.forEach(r => {{
      if (r.observed === false) return;
      allVals.push(r.elo);
      if (Number.isFinite(r.lo)) allVals.push(r.lo);
      if (Number.isFinite(r.hi)) allVals.push(r.hi);
      if (r.showGhost && Number.isFinite(r.baseElo)) allVals.push(r.baseElo);
    }});
    let minE = Math.floor((Math.min(1360, ...allVals) - 20) / 50) * 50;
    let maxE = Math.ceil((Math.max(1640, ...allVals) + 20) / 50) * 50;

    document.getElementById("lb-table").classList.toggle("llm-board", state.arena === "llm");
    const thead = document.getElementById("lb-thead");
    const tbody = document.getElementById("lb-tbody");
    const ticks = [minE, 1500, maxE].map(v =>
      `<span style="position:absolute;left:${{scaleX(v, minE, maxE)}}px;transform:translateX(-50%)">${{v}}</span>`
    ).join("");
    const scaleHead = `<th class="scale-col">Scale (95% CI)<div class="scale-head-axis" style="position:relative;height:1.4em">${{ticks}}</div></th>`;

    if (state.arena === "llm") {{
      thead.innerHTML = `<tr><th>#</th><th>Model</th>${{scaleHead}}<th class="num">Elo</th><th class="num">Pure Qual</th><th class="num">Task Cost · Wait</th><th class="num">Quotes / Authors</th></tr>`;
      tbody.innerHTML = rows.map((r, i) => {{
        const rk = i + 1;
        const shift = r.showGhost ? fmtShift(r.baseRank - rk) : "";
        const ciTxt = (Number.isFinite(r.lo) && Number.isFinite(r.hi)) ? `<span class="elo-ci">[${{r.lo.toFixed(0)}}, ${{r.hi.toFixed(0)}}]</span>` : "";
        const act = state.filterEntity === r.id ? "row-active" : "";
        return `<tr class="${{act}}" data-row-id="${{r.id}}">
          <td class="rank-cell">${{String(rk).padStart(2, "0")}}${{shift}}</td>
          <td><div class="name-main">${{esc(r.label)}}</div><div class="name-sub">${{esc(r.sub)}}</div></td>
          <td class="scale-col">${{makeScaleSVG(r.elo, r.lo, r.hi, r.baseElo, minE, maxE, r.showGhost)}}</td>
          <td class="num"><span class="elo-main">${{r.elo.toFixed(0)}}</span>${{ciTxt}}</td>
          <td class="num">${{r.pureElo.toFixed(0)}}</td>
          <td class="num">$${{r.effCost.toFixed(1)}} · ${{r.latS.toFixed(1)}}s</td>
          <td class="num">${{r.rawN}} <span class="name-sub">/ ${{r.authN}}</span></td>
        </tr>`;
      }}).join("");
    }} else if (state.arena === "harness") {{
      thead.innerHTML = `<tr><th>#</th><th>Harness</th>${{scaleHead}}<th class="num">Elo</th><th class="num">Model Δ</th><th class="num">All → 3m</th><th class="num">Quotes</th></tr>`;
      tbody.innerHTML = rows.map((r, i) => {{
        const rk = i + 1;
        const shift = r.showGhost ? fmtShift(r.baseRank - rk) : "";
        const ciTxt = (Number.isFinite(r.lo) && Number.isFinite(r.hi)) ? `<span class="elo-ci">[${{r.lo.toFixed(0)}}, ${{r.hi.toFixed(0)}}]</span>` : "";
        const dStr = Math.abs(r.deltaRaw) < 0.5 ? "0" : `${{r.deltaRaw > 0 ? "+" : ""}}${{r.deltaRaw.toFixed(0)}}`;
        const dCls = r.deltaRaw >= 8 ? "shift-pos" : (r.deltaRaw <= -8 ? "shift-neg" : "shift-zero");
        const act = state.filterEntity === r.id ? "row-active" : "";
        return `<tr class="${{act}}" data-row-id="${{r.id}}">
          <td class="rank-cell">${{String(rk).padStart(2, "0")}}${{shift}}</td>
          <td><div class="name-main">${{esc(r.label)}}</div><div class="name-sub">${{esc(r.sub)}}</div></td>
          <td class="scale-col">${{makeScaleSVG(r.elo, r.lo, r.hi, r.baseElo, minE, maxE, r.showGhost)}}</td>
          <td class="num"><span class="elo-main">${{r.elo.toFixed(0)}}</span>${{ciTxt}}</td>
          <td class="num"><span class="${{dCls}}">${{dStr}}</span></td>
          <td class="num">${{makeSparklineSVG(r.traj)}}</td>
          <td class="num">${{r.rawN}} <span class="name-sub">/ ${{r.authN}}</span></td>
        </tr>`;
      }}).join("");
    }} else if (state.arena === "personal") {{
      thead.innerHTML = `<tr><th>#</th><th>Agent</th>${{scaleHead}}<th class="num">Elo</th><th class="num">Cap / Pol / Trust</th><th class="num">Win %</th><th class="num">Quotes</th></tr>`;
      const fmtOpt = v => (v !== null && Number.isFinite(v)) ? v.toFixed(0) : "—";
      let obsRk = 0;
      tbody.innerHTML = rows.map(r => {{
        const act = state.filterEntity === r.id ? "row-active" : "";
        if (r.observed === false) {{
          return `<tr class="${{act}}" style="opacity:0.48;" data-row-id="${{r.id}}">
            <td class="rank-cell">—</td>
            <td><div class="name-main">${{esc(r.label)}}</div><div class="name-sub">${{esc(r.sub)}}</div></td>
            <td class="scale-col" style="font-size:11.5px;color:var(--subtle);text-align:center;">no quotes in slice</td>
            <td class="num"><span class="name-sub">—</span></td>
            <td class="num"><span class="split-triple">${{fmtOpt(r.cap)}}<span class="sep">/</span>${{fmtOpt(r.pol)}}<span class="sep">/</span>${{fmtOpt(r.tru)}}</span></td>
            <td class="num">—</td>
            <td class="num">0 <span class="name-sub">/ 0</span></td>
          </tr>`;
        }}
        obsRk += 1;
        const shift = (r.showGhost && state.personalDep === "all") ? fmtShift(r.baseRank - obsRk) : "";
        const ciTxt = (Number.isFinite(r.lo) && Number.isFinite(r.hi)) ? `<span class="elo-ci">[${{r.lo.toFixed(0)}}, ${{r.hi.toFixed(0)}}]</span>` : "";
        const wr = r.winRate !== null ? `${{(100 * r.winRate).toFixed(0)}}%` : "—";
        return `<tr class="${{act}}" data-row-id="${{r.id}}">
          <td class="rank-cell">${{String(obsRk).padStart(2, "0")}}${{shift}}</td>
          <td><div class="name-main">${{esc(r.label)}}</div><div class="name-sub">${{esc(r.sub)}}</div></td>
          <td class="scale-col">${{makeScaleSVG(r.elo, r.lo, r.hi, r.baseElo, minE, maxE, r.showGhost)}}</td>
          <td class="num"><span class="elo-main">${{r.elo.toFixed(0)}}</span>${{ciTxt}}</td>
          <td class="num"><span class="split-triple">${{fmtOpt(r.cap)}}<span class="sep">/</span>${{fmtOpt(r.pol)}}<span class="sep">/</span>${{fmtOpt(r.tru)}}</span></td>
          <td class="num">${{wr}}</td>
          <td class="num">${{r.rawN}} <span class="name-sub">/ ${{r.authN}}</span></td>
        </tr>`;
      }}).join("");
    }} else {{
      thead.innerHTML = `<tr><th>#</th><th>Language</th>${{scaleHead}}<th class="num">Elo</th><th class="num">Vel / Perf / Safe</th><th class="num">Win %</th><th class="num">Quotes</th></tr>`;
      const fmtOpt = v => (v !== null && Number.isFinite(v)) ? v.toFixed(0) : "—";
      let obsRk = 0;
      tbody.innerHTML = rows.map(r => {{
        const act = state.filterEntity === r.id ? "row-active" : "";
        if (r.observed === false) {{
          return `<tr class="${{act}}" style="opacity:0.48;" data-row-id="${{r.id}}">
            <td class="rank-cell">—</td>
            <td><div class="name-main">${{esc(r.label)}}</div><div class="name-sub">${{esc(r.sub)}}</div></td>
            <td class="scale-col" style="font-size:11.5px;color:var(--subtle);text-align:center;">no quotes in slice</td>
            <td class="num"><span class="name-sub">—</span></td>
            <td class="num"><span class="split-triple">${{fmtOpt(r.vel)}}<span class="sep">/</span>${{fmtOpt(r.perf)}}<span class="sep">/</span>${{fmtOpt(r.safe)}}</span></td>
            <td class="num">—</td>
            <td class="num">0 <span class="name-sub">/ 0</span></td>
          </tr>`;
        }}
        obsRk += 1;
        const shift = r.showGhost ? fmtShift(r.baseRank - obsRk) : "";
        const ciTxt = (Number.isFinite(r.lo) && Number.isFinite(r.hi)) ? `<span class="elo-ci">[${{r.lo.toFixed(0)}}, ${{r.hi.toFixed(0)}}]</span>` : "";
        const wr = r.winRate !== null ? `${{(100 * r.winRate).toFixed(0)}}%` : "—";
        return `<tr class="${{act}}" data-row-id="${{r.id}}">
          <td class="rank-cell">${{String(obsRk).padStart(2, "0")}}${{shift}}</td>
          <td><div class="name-main">${{esc(r.label)}}</div><div class="name-sub">${{esc(r.sub)}}</div></td>
          <td class="scale-col">${{makeScaleSVG(r.elo, r.lo, r.hi, r.baseElo, minE, maxE, r.showGhost)}}</td>
          <td class="num"><span class="elo-main">${{r.elo.toFixed(0)}}</span>${{ciTxt}}</td>
          <td class="num"><span class="split-triple">${{fmtOpt(r.vel)}}<span class="sep">/</span>${{fmtOpt(r.perf)}}<span class="sep">/</span>${{fmtOpt(r.safe)}}</span></td>
          <td class="num">${{wr}}</td>
          <td class="num">${{r.rawN}} <span class="name-sub">/ ${{r.authN}}</span></td>
        </tr>`;
      }}).join("");
    }}

    tbody.querySelectorAll("tr[data-row-id]").forEach(tr => {{
      tr.addEventListener("click", () => {{
        const id = tr.dataset.rowId;
        state.filterPair = null;
        state.filterEntity = (state.filterEntity === id) ? "all" : id;
        state.evPage = 1;
        renderTableAndMatrix();
        renderEvidence();
      }});
    }});

    renderH2H(rows, view.h2h);
  }}

  function renderH2H(sortedRows, h2h) {{
    const meta = DATA[state.arena].meta;
    const ids = sortedRows.map(r => r.id);
    let html = `<table class="h2h"><thead><tr><th class="rh">Row ≻ Col</th>`;
    ids.forEach(id => {{ html += `<th>${{esc(meta[id].short)}}</th>`; }});
    html += `</tr></thead><tbody>`;
    ids.forEach(ri => {{
      html += `<tr><th class="rh">${{esc(meta[ri].short)}}</th>`;
      ids.forEach(ci => {{
        if (ri === ci) {{ html += `<td class="diag">·</td>`; return; }}
        const c = h2h[ri]?.[ci];
        const isSel = state.filterPair && ((state.filterPair[0] === ri && state.filterPair[1] === ci) || (state.filterPair[0] === ci && state.filterPair[1] === ri));
        if (!c || c.n === 0 || c.emp === null) {{
          html += `<td class="${{isSel ? "sel" : ""}}" data-pa="${{ri}}" data-pb="${{ci}}" title="${{esc(meta[ri].label)}} vs ${{esc(meta[ci].label)}}: no direct quotes (BT ${{(100*(c?.bt ?? 0.5)).toFixed(0)}}%)"><span class="h2h-empty">·</span></td>`;
          return;
        }}
        let bg = "transparent";
        if (c.emp >= 0.5) {{
          const a = Math.min(0.15, (c.emp - 0.5) * 0.30);
          bg = `rgba(21, 128, 61, ${{a.toFixed(3)}})`;
        }} else {{
          const a = Math.min(0.15, (0.5 - c.emp) * 0.30);
          bg = `rgba(185, 28, 28, ${{a.toFixed(3)}})`;
        }}
        const basis = state.arena === "llm" ? " after author cap (raw quotes " : " (";
        const tip = `${{meta[ri].label}} vs ${{meta[ci].label}}: ${{(100*c.emp).toFixed(1)}}%${{basis}}${{c.w}}W-${{c.t}}T-${{c.l}}L, n=${{c.n}}) · BT fitted ${{(100*c.bt).toFixed(0)}}%`;
        html += `<td class="${{isSel ? "sel" : ""}}" style="background:${{bg}};" data-pa="${{ri}}" data-pb="${{ci}}" title="${{esc(tip)}}">
          <div class="h2h-p">${{(100 * c.emp).toFixed(0)}}%</div>
          <div class="h2h-n">${{c.n}}</div>
        </td>`;
      }});
      html += `</tr>`;
    }});
    html += `</tbody></table>`;
    const wrap = document.getElementById("h2h-wrap");
    wrap.innerHTML = html;
    wrap.querySelectorAll("td[data-pa]").forEach(td => {{
      td.addEventListener("click", () => {{
        const a = td.dataset.pa, b = td.dataset.pb;
        if (state.filterPair && ((state.filterPair[0] === a && state.filterPair[1] === b) || (state.filterPair[0] === b && state.filterPair[1] === a))) {{
          state.filterPair = null;
        }} else {{
          state.filterPair = [a, b];
          state.filterEntity = "all";
        }}
        state.evPage = 1;
        renderTableAndMatrix();
        renderEvidence();
      }});
    }});
  }}

  // -------------------- Render Verbatim Quotes --------------------
  function renderEvidence() {{
    const d = DATA[state.arena];
    const meta = d.meta;
    const tagMap = TAG_LABELS[state.arena];

    const bar = document.getElementById("ev-bar");
    const activeEnts = (state.arena === "personal" && state.personalDep !== "all") ? d.deployments[state.personalDep] : d.entities;
    const entOpts = `<option value="all">All contenders</option>` + activeEnts.map(e => `<option value="${{e}}" ${{state.filterEntity === e ? "selected" : ""}}>${{esc(meta[e].label)}}</option>`).join("");
    const tagOpts = `<option value="all">All tags</option>` + Object.entries(tagMap).map(([k, l]) => `<option value="${{k}}" ${{state.filterTag === k ? "selected" : ""}}>${{esc(l)}}</option>`).join("");
    const pairChip = state.filterPair
      ? `<span class="ev-chip">${{esc(meta[state.filterPair[0]].short)}} vs ${{esc(meta[state.filterPair[1]].short)}} <button class="link-btn" id="clear-pair" style="text-decoration:none;color:var(--ink);">×</button></span>`
      : "";

    bar.innerHTML = `
      <input type="text" id="ev-q" placeholder="Search quotes, threads, or HN authors…" value="${{esc(state.filterSearch)}}" />
      <select id="ev-ent">${{entOpts}}</select>
      <select id="ev-tag">${{tagOpts}}</select>
      ${{pairChip}}
    `;
    const qInp = document.getElementById("ev-q");
    qInp.addEventListener("input", () => {{ state.filterSearch = qInp.value; state.evPage = 1; renderEvidenceList(); }});
    document.getElementById("ev-ent").addEventListener("change", e => {{ state.filterEntity = e.target.value; state.filterPair = null; state.evPage = 1; renderTableAndMatrix(); renderEvidence(); }});
    document.getElementById("ev-tag").addEventListener("change", e => {{ state.filterTag = e.target.value; state.evPage = 1; renderEvidenceList(); }});
    const cp = document.getElementById("clear-pair");
    if (cp) cp.addEventListener("click", () => {{ state.filterPair = null; state.evPage = 1; renderTableAndMatrix(); renderEvidence(); }});

    renderEvidenceList();
  }}

  function renderEvidenceList() {{
    const d = DATA[state.arena];
    const meta = d.meta;
    const tagMap = TAG_LABELS[state.arena];
    const q = state.filterSearch.trim().toLowerCase();

    const filtered = d.pairs.filter(r => {{
      if (state.arena === "personal" && state.personalDep !== "all") {{
        const depSet = new Set(d.deployments[state.personalDep]);
        if (!depSet.has(r.a) || !depSet.has(r.b)) return false;
      }}
      if (state.filterPair) {{
        const [a, b] = state.filterPair;
        if (!((r.a === a && r.b === b) || (r.a === b && r.b === a))) return false;
      }}
      if (state.filterEntity !== "all" && r.a !== state.filterEntity && r.b !== state.filterEntity) return false;
      if (state.filterTag !== "all" && r.tag !== state.filterTag) return false;
      if (q) {{
        const hay = `${{r.q}} ${{r.au}} ${{r.st || ""}} ${{meta[r.a].label}} ${{meta[r.b].label}}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }}
      return true;
    }}).sort((a, b) => b.d.localeCompare(a.d));

    // Group matching rows by HN comment URL (r.u) so every HN comment collapses to 1 card
    const groups = [];
    const urlMap = new Map();
    for (const r of filtered) {{
      const uKey = String(r.u || "").trim() || Symbol();
      let grp = urlMap.get(uKey);
      if (!grp) {{
        grp = {{ first: r, rows: [] }};
        urlMap.set(uKey, grp);
        groups.push(grp);
      }}
      grp.rows.push(r);
    }}

    const totalComments = groups.length;
    const totalVotes = filtered.length;
    const pages = Math.max(1, Math.ceil(totalComments / state.evPageSize));
    if (state.evPage > pages) state.evPage = pages;
    const start = (state.evPage - 1) * state.evPageSize;
    const slice = groups.slice(start, start + state.evPageSize);

    const cWord = totalComments === 1 ? "comment" : "comments";
    const vWord = state.arena === "llm"
      ? (totalVotes === 1 ? "comparison" : "comparisons")
      : (totalVotes === 1 ? "pairwise vote" : "pairwise votes");
    document.getElementById("ev-count").textContent = `Showing ${{totalComments}} ${{cWord}} (${{totalVotes}} ${{vWord}}) of ${{d.pairs.length}}`;
    document.getElementById("ev-page-info").textContent = totalComments
      ? `${{start + 1}}–${{Math.min(start + state.evPageSize, totalComments)}} of ${{totalComments}} ${{cWord}}`
      : "No matching quotes";
    document.getElementById("ev-prev").disabled = state.evPage <= 1;
    document.getElementById("ev-next").disabled = state.evPage >= pages;

    const list = document.getElementById("ev-list");
    if (!slice.length) {{
      list.innerHTML = `<div style="padding:20px 4px;color:var(--muted);">No quotes match the current filters.</div>`;
      return;
    }}
    const fmtVerdict = r => {{
      if (Math.abs(r.y - 0.5) < 1e-6) {{
        return `${{esc(meta[r.a].short)}} = ${{esc(meta[r.b].short)}}`;
      }}
      const w = r.y > 0.5 ? r.a : r.b;
      const l = r.y > 0.5 ? r.b : r.a;
      return `${{esc(meta[w].short)}} <span class="loser">› ${{esc(meta[l].short)}}</span>`;
    }};
    const fmtTag = r => {{
      const extra = (state.arena === "harness" && r.tag === "bundled" && (r.la !== "agnostic" || r.lb !== "agnostic"))
        ? ` · ${{r.la}} vs ${{r.lb}}` : "";
      return `${{tagMap[r.tag] || r.tag}}${{extra}}`;
    }};
    list.innerHTML = slice.map(grp => {{
      const first = grp.first;
      const tags = grp.rows.map(fmtTag);
      const sameTag = tags.every(t => t === tags[0]);
      let leftHtml;
      if (sameTag) {{
        const verdictsHtml = grp.rows.map(r => `<div class="ev-verdict">${{fmtVerdict(r)}}</div>`).join("");
        leftHtml = `${{verdictsHtml}}<div class="ev-tag">${{esc(tags[0])}}</div>`;
      }} else {{
        leftHtml = grp.rows.map((r, idx) => `<div class="ev-verdict-pair"><div class="ev-verdict">${{fmtVerdict(r)}}</div><div class="ev-tag">${{esc(tags[idx])}}</div></div>`).join("");
      }}
      const rawQuotes = [];
      for (const r of grp.rows) {{
        const qt = String(r.q || "").trim();
        if (qt && !rawQuotes.includes(qt)) rawQuotes.push(qt);
      }}
      const quotes = rawQuotes.filter((qt, idx) =>
        !rawQuotes.some((other, j) => j !== idx && other.length > qt.length && other.includes(qt))
      );
      const quotesHtml = (quotes.length ? quotes : [first.q])
        .map(qt => `<blockquote class="ev-quote">“${{esc(qt)}}”</blockquote>`)
        .join("");
      const stRaw = String(grp.rows.find(x => (x.st || "").trim())?.st || "").trim();
      const stPart = stRaw
        ? ` · <span class="ev-thread" title="${{esc(stRaw)}}">on “${{esc(truncText(stRaw, 68))}}”</span>`
        : "";
      return `<div class="ev-item">
        <div>${{leftHtml}}</div>
        <div>
          ${{quotesHtml}}
          <div class="ev-byline">— ${{esc(first.au)}} · ${{esc(first.d)}}${{stPart}} · <a href="${{esc(safeUrl(first.u))}}" target="_blank" rel="noopener noreferrer">HN ↗</a></div>
        </div>
      </div>`;
    }}).join("");
  }}

  // -------------------- Render Methodology --------------------
  function renderMethodology() {{
    const el = document.getElementById("method-body");
    if (state.arena === "llm") {{
      const rum = DATA.llm.rum_3factor;
      const obs = DATA.llm.observed;
      const gcSign = rum.gamma_cost >= 0 ? "+" : "−";
      const glSign = rum.gamma_lat >= 0 ? "+" : "−";
      const ecSign = rum.elo_per_2x_cost >= 0 ? "−" : "+";
      const elSign = rum.elo_per_2x_lat >= 0 ? "−" : "+";
      el.innerHTML = `
        <p><strong>Corpus &amp; Deduplication:</strong> Strictly organic Hacker News practitioner comparisons (<code>n=${{obs.sample_counts.raw_quotes}}</code> quotes across <code>${{obs.sample_counts.unique_authors}}</code> authors, <code>${{DATA.llm.window[0]}} → ${{DATA.llm.window[1]}}</code>). Each author is capped at 1 net vote per unordered model pair (<code>${{obs.sample_counts.net_votes}}</code> net votes) and 95% confidence intervals come from <code>B=2,000</code> author-clustered bootstrap resamples.</p>
        <p><strong>3-Axis Decomposition (Quality · Speed · Cost):</strong> Step 1 fits pure untimed quality <code>α_i</code> strictly on the <code>${{rum.pure_quality_n}}</code> curated pure-quality quotes (<code>axis="quality"</code>, <code>λ=${{rum.step1_lambda}}</code>). Step 2 holds <code>α_i</code> fixed on the remaining <code>${{rum.friction_n}}</code> speed/cost-driven quotes (with Gemini 4 Carbon's pre-Dec-1 <code>$10/M</code> promo date-matched) to estimate effective task-cost elasticity <code>γ_cost = ${{gcSign}}${{Math.abs(rum.gamma_cost).toFixed(3)}}</code> (<code>${{ecSign}}${{Math.abs(rum.elo_per_2x_cost).toFixed(1)}} Elo</code> per 2× task cost, <code>p=${{rum.lr_cost_p.toExponential(1)}}</code>) and wall-clock latency elasticity <code>γ_lat = ${{glSign}}${{Math.abs(rum.gamma_lat).toFixed(3)}}</code> (<code>${{elSign}}${{Math.abs(rum.elo_per_2x_lat).toFixed(1)}} Elo</code> per 2× wait time, <code>p=${{rum.lr_lat_p.toExponential(1)}}</code>; joint LR <code>χ²(2)=${{rum.lr_joint_chi2.toFixed(1)}}</code>).</p>
      `;
    }} else if (state.arena === "harness") {{
      const d = DATA.harness;
      const adj = d.fits.model_adjusted[state.harnessHL];
      const mh = adj.model_halo;
      el.innerHTML = `
        <p><strong>Time-Decayed Bradley-Terry:</strong> Agent harnesses evolve rapidly, so each HN quote at age <code>Δt</code> days (relative to <code>2026-12-08</code>) receives exponential weight <code>w(Δt) = 2^(−Δt / τ)</code> across half-lives <code>τ ∈ {{90d, 180d, 365d, ∞}}</code>. Multi-comment author-pair groups collapse to a single net vote weighted by their most recent comparison.</p>
        <p><strong>De-confounding Model Preference:</strong> First-party harnesses (Claude Code, Codex, Antigravity) are tightly coupled to Anthropic, OpenAI, and Google models, while BYOK/multi-model harnesses (Pi, OpenCode, Cursor, Windsurf, Aider, Cline, Copilot) act as experimental bridges. Each quote is tagged as <code>same_model</code> (<code>n=${{d.scope_counts.same_model || 0}}</code>), <code>harness_ux</code> (<code>n=${{d.scope_counts.harness_ux || 0}}</code>), or <code>bundled</code> (<code>n=${{d.scope_counts.bundled || 0}}</code>). The <strong>Model-Adjusted</strong> view fits a joint 14-parameter Conditional Logit <code>P(a ≻ b) = σ((β_a − β_b) + I_bundled·(θ_llm(a) − θ_llm(b)))</code> with ridge <code>λ_β=0.02, λ_θ=0.25</code> against a model-agnostic zero reference, separating pure harness preference <code>β</code> from bundled-model halo <code>θ</code> (at current half-life: ${{d.ecosystems.map(e => `<code>${{e}}=${{mh[e].elo >= 0 ? "+" : ""}}${{mh[e].elo.toFixed(0)}} Elo</code>`).join(", ")}}). The <strong>Same-Model / UX Only</strong> toggle provides a fully non-parametric check dropping all bundled quotes.</p>
      `;
    }} else if (state.arena === "personal") {{
      const d = DATA.personal;
      const f = d.fits.all_all_inf;
      el.innerHTML = `
        <p><strong>Corpus &amp; Scope:</strong> <code>n=${{f.sample_counts.raw_quotes}}</code> hands-on Hacker News comparisons of 7 personal / always-on AI agents (<code>${{f.sample_counts.unique_authors}}</code> authors, <code>${{d.window[0]}} → ${{d.window[1]}}</code>), author-pair deduplicated to <code>${{f.sample_counts.net_votes}}</code> net votes across all <code>21/21</code> unordered pairs. Covers the 4 managed cloud agents (OpenAI Dots, Claude Duet, Grok Bot, Meta Muse) alongside the 3 most prominent HN self-hosted / DIY alternatives (OpenClaw, Hermes Agent, Claude Code DIY). Note that Claude Duet exited waitlist preview on <code>2026-12-10</code>, so its early-adopter sample (<code>n=${{f.leaderboard.find(x => x.id === "duet").raw_n}}</code>) carries wider confidence intervals.</p>
        <p><strong>Slicing &amp; Deployment Views:</strong> Each quote is tagged by its primary driver: Capability &amp; Autonomy (<code>n=${{d.criterion_counts.capability || 0}}</code>), Setup &amp; Polish (<code>n=${{d.criterion_counts.polish || 0}}</code>), Privacy &amp; Trust (<code>n=${{d.criterion_counts.trust || 0}}</code>), or Overall (<code>n=${{d.criterion_counts.overall || 0}}</code>). Penalized Bradley-Terry MLE (<code>λ=0.02</code> all-criteria, <code>λ=0.08</code> per criterion slice) with <code>B=2,000</code> author-clustered bootstrap CIs, optional 90-day exponential recency decay (relative to <code>2026-12-11</code>), and strict within-tier Managed Cloud (<code>n=${{d.deployment_counts.managed_within}}</code>) vs Self-Hosted / DIY (<code>n=${{d.deployment_counts.self_hosted_within}}</code>) subgraphs.</p>
      `;
    }} else {{
      const d = DATA.lang;
      const f = d.fits.all_inf;
      el.innerHTML = `
        <p><strong>Corpus &amp; Criterion Slicing:</strong> <code>n=${{f.sample_counts.raw_quotes}}</code> hands-on Hacker News practitioner language comparisons (<code>${{f.sample_counts.unique_authors}}</code> authors, <code>${{d.window[0]}} → ${{d.window[1]}}</code>), author-pair deduplicated to <code>${{f.sample_counts.net_votes}}</code> net votes. Each quote is classified by its primary decision criterion: Velocity &amp; Ergonomics (<code>n=${{d.criterion_counts.velocity || 0}}</code>), Performance &amp; Control (<code>n=${{d.criterion_counts.performance || 0}}</code>), Safety &amp; Maintainability (<code>n=${{d.criterion_counts.safety || 0}}</code>), or Overall (<code>n=${{d.criterion_counts.overall || 0}}</code>).</p>
        <p><strong>Model:</strong> Penalized Bradley-Terry MLE (<code>λ=0.02</code> overall, <code>λ=0.08</code> per criterion slice) with author-clustered bootstrap 95% CIs and optional 1-year exponential recency decay.</p>
      `;
    }}
  }}

  function renderAll() {{
    document.getElementById("tc-llm").textContent = DATA.llm.observed.sample_counts.raw_quotes;
    document.getElementById("tc-harness").textContent = DATA.harness.fits.raw_bundled.inf.sample_counts.raw_quotes;
    document.getElementById("tc-personal").textContent = DATA.personal.fits.all_all_inf.sample_counts.raw_quotes;
    document.getElementById("tc-lang").textContent = DATA.lang.fits.all_inf.sample_counts.raw_quotes;
    document.querySelectorAll(".arena-tab").forEach(t => {{
      const act = t.dataset.arena === state.arena;
      t.classList.toggle("active", act);
      t.setAttribute("aria-selected", act ? "true" : "false");
    }});
    renderKnobs();
    renderTableAndMatrix();
    renderEvidence();
    renderMethodology();
  }}

  // Wire top tabs & pager
  document.querySelectorAll(".arena-tab").forEach(tab => {{
    tab.addEventListener("click", () => {{
      state.arena = tab.dataset.arena;
      state.filterEntity = "all";
      state.filterPair = null;
      state.filterTag = "all";
      state.filterSearch = "";
      state.evPage = 1;
      try {{ history.replaceState(null, "", "#" + state.arena); }} catch (e) {{}}
      renderAll();
    }});
  }});
  document.getElementById("ev-prev").addEventListener("click", () => {{ if (state.evPage > 1) {{ state.evPage--; renderEvidenceList(); }} }});
  document.getElementById("ev-next").addEventListener("click", () => {{ state.evPage++; renderEvidenceList(); }});

  // Respect URL hash on initial load & hashchange
  const VALID_ARENAS = new Set(["llm", "harness", "personal", "lang"]);
  function syncFromHash() {{
    const h = (window.location.hash || "").replace("#", "");
    if (VALID_ARENAS.has(h) && h !== state.arena) {{
      state.arena = h;
      state.filterEntity = "all";
      state.filterPair = null;
      state.filterTag = "all";
      state.filterSearch = "";
      state.evPage = 1;
      renderAll();
    }}
  }}
  const h0 = (window.location.hash || "").replace("#", "");
  if (VALID_ARENAS.has(h0)) state.arena = h0;
  if (typeof window.addEventListener === "function") window.addEventListener("hashchange", syncFromHash);

  // Export solvers for Node parity audit
  window.__ARENA_SOLVERS__ = {{ buildWinMatrixJS, fitBTJS, fitHarnessJointJS, DATA }};

  renderAll();
}})();
</script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build HN-only 4-category Anecdata Arena.")
    parser.add_argument("--bootstrap-b", type=int, default=BOOTSTRAP_B, help="Bootstrap resamples (default 2000).")
    args = parser.parse_args()

    print("[1/5] Fitting LLM Arena (HN-only, 3 axes: Quality · Speed · Cost)...")
    llm_res, llm_rows = run_llm_arena(B=args.bootstrap_b)
    print(f"  LLMs: {len(llm_rows)} HN quotes, pure={llm_res['rum_3factor']['pure_quality_n']}, "
          f"gamma_cost={llm_res['rum_3factor']['gamma_cost']:+.3f} (p={llm_res['rum_3factor']['lr_cost_p']:.1e}), "
          f"gamma_lat={llm_res['rum_3factor']['gamma_lat']:+.3f} (p={llm_res['rum_3factor']['lr_lat_p']:.1e})")

    print("[2/5] Fitting Agent Harness Arena (HN-only, Time Decay + Model-Halo Conditional Logit)...")
    harness_res, harness_rows = run_harness_arena(B=args.bootstrap_b)
    adj180 = harness_res["fits"]["model_adjusted"]["180"]
    print(f"  Harnesses: {len(harness_rows)} HN quotes, scopes={harness_res['scope_counts']}, "
          f"180d halo={ {k: v['elo'] for k, v in adj180['model_halo'].items()} }")

    print("[3/5] Fitting Personal Agents Arena (HN-only, Criterion Slicing + Recency + Deployment)...")
    personal_res, personal_rows = run_personal_arena(B=args.bootstrap_b)
    print(f"  Personal Agents: {len(personal_rows)} HN quotes, criteria={personal_res['criterion_counts']}, "
          f"deployments={personal_res['deployment_counts']}")

    print("[4/5] Fitting Programming Languages Arena (HN-only, Criterion Slicing + Recency)...")
    lang_res, lang_rows = run_lang_arena(B=args.bootstrap_b)
    print(f"  Languages: {len(lang_rows)} HN quotes, criteria={lang_res['criterion_counts']}")

    print("[5/5] Writing CSV/JSON outputs and self-contained editorial HTML...")
    write_arena_outputs(llm_res, harness_res, personal_res, lang_res)

    targets = [
        (REPO_ROOT / "docs" / "index.html", "llm"),
        (REPO_ROOT / "docs" / "llm" / "index.html", "llm"),
        (REPO_ROOT / "docs" / "harness" / "index.html", "harness"),
        (REPO_ROOT / "docs" / "personal" / "index.html", "personal"),
        (REPO_ROOT / "docs" / "lang" / "index.html", "lang"),
    ]
    for path, init_arena in targets:
        path.parent.mkdir(parents=True, exist_ok=True)
        html_str = render_editorial_html(
            llm_res, llm_rows, harness_res, harness_rows,
            personal_res, personal_rows, lang_res, lang_rows,
            initial_arena=init_arena,
        )
        path.write_text(html_str, encoding="utf-8", newline="\n")
        print(f"  wrote {path.relative_to(REPO_ROOT)} ({len(html_str):,} bytes)")

    print("Done.")


if __name__ == "__main__":
    main()
