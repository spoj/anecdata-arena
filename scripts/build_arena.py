#!/usr/bin/env python3
"""Unified HN-Only Anecdata Arena statistical pipeline & editorial HTML generator.

Builds four rankings and a direct comparison explorer from Hacker News:
  1. llm/      — LLMs: pooled comparisons plus independent quality, speed, cost and preference fits
  2. harness/  — 10 Coding Agent Harnesses: Exponential Time Decay + Model-Halo Conditional Logit
  3. personal/ — Personal / Always-On Agents: independent judgments, deployment views and recency sensitivity
  4. lang/     — 10 Programming Languages: Bradley-Terry + Criterion Slicing & Recency Decay
  5. decision/ — decision models: direct results by question and separate field notes

Outputs:
  - {llm,harness,personal,lang}/outputs/arena_results.json
  - {llm,harness,personal,lang}/outputs/arena_leaderboard.csv
  - decision/outputs/{arena_results.json,matchups.csv}
  - docs/index.html, docs/{llm,decision,harness,personal,lang}/index.html
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from scipy.linalg import solve
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from scipy.special import expit, log_expit

import decision
import llm_history

REPO_ROOT = Path(__file__).resolve().parents[1]

ELO_BASE = 1500.0
ELO_SCALE = 400.0 / math.log(10.0)
PRIMARY_LAMBDA = 0.02
SUBSET_LAMBDA = 0.08
QUALITY_LAMBDA = 0.05
MODEL_HALO_LAMBDA = 0.25
BOOTSTRAP_B = 2000
LLM_MIN_AUTHORS = 5  # independent authors within the ranked component, per view
PERSONAL_MIN_AUTHORS = 5
BOOTSTRAP_SEED = 20261208

# Reference dates for recency fits. Personal sensitivity uses its review cutoff.
T_REF_ISO = "2026-12-08T23:59:59Z"
T_REF_TS = datetime(2026, 12, 8, 23, 59, 59, tzinfo=timezone.utc).timestamp()
PERSONAL_T_REF_ISO = "2026-12-22T17:00:00Z"
PERSONAL_STOP = datetime.fromisoformat(PERSONAL_T_REF_ISO.replace("Z", "+00:00"))
PERSONAL_T_REF_TS = PERSONAL_STOP.timestamp()

ANON_AUTHORS = {
    "", "[deleted]", "deleted", "[removed]", "removed",
    "anonymous", "anon", "unknown", "none", "null", "n/a",
}

# ---------------------------------------------------------------------------
# Arena Metadata
# ---------------------------------------------------------------------------

LLM_META = llm_history.read_models(REPO_ROOT / "llm" / "history" / "models.json")
LLM_MODELS = list(LLM_META)

for _meta in LLM_META.values():
    if "price_output" not in _meta:
        continue
    _meta["output_usd_per_1k_equivalent"] = round(_meta["price_output"] * _meta["verbosity_mult"] / 1000, 7)
    _meta["seconds_per_1k_equivalent"] = round(1000.0 * _meta["verbosity_mult"] / _meta["speed_tps"], 4)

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

PERSONAL_META: dict[str, dict[str, Any]] = {
    "dots": {"label": "OpenAI Dots", "short": "Dots", "sub": "OpenAI · Managed Cloud · Always-on VM", "deployment": "managed", "launch": "2026-09-29"},
    "duet": {"label": "Claude Duet", "short": "Duet", "sub": "Anthropic · Managed Cloud · Proactive", "deployment": "managed", "launch": "2026-10-21"},
    "grokbot": {"label": "Grok Bot", "short": "Grok Bot", "sub": "xAI · Managed Cloud · Multi-bot VM", "deployment": "managed", "launch": "2026-08-11"},
    "muse": {"label": "Meta Muse", "short": "Muse", "sub": "Meta · Managed Cloud · Consumer VM", "deployment": "managed", "launch": "2026-09-08"},
    "openclaw": {"label": "OpenClaw", "short": "OpenClaw", "sub": "OSS · Self-Hosted · BYOK (ex-Clawdbot)", "deployment": "self_hosted", "launch": "2026-01-25"},
    "hermes": {"label": "Hermes Agent", "short": "Hermes", "sub": "Nous Research · Self-Hosted OSS · BYOK", "deployment": "self_hosted", "launch": "2026-02-25"},
    "claude-code": {"label": "Claude Code (DIY)", "short": "Claude Code", "sub": "Anthropic · DIY CLI · Cron / MCP", "deployment": "self_hosted", "launch": "2026-01-01"},
}

PERSONAL_MODELS = list(PERSONAL_META)
PERSONAL_MANAGED = [aid for aid, m in PERSONAL_META.items() if m["deployment"] == "managed"]
PERSONAL_SELF_HOSTED = [aid for aid, m in PERSONAL_META.items() if m["deployment"] == "self_hosted"]

LLM_CRITERIA = ("quality", "speed", "cost", "preference")
PERSONAL_CRITERIA = ("capability", "preference", "polish", "trust")
PERSONAL_PRIMARY_AXES = ("preference", "capability", "polish", "trust")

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
    sources = {}
    counts = Counter()
    arena = path.parents[1].name
    fresh = arena in ("llm", "personal")
    strict_json = llm_history.unique_json_object if fresh else None
    evidence_path = path.parents[1] / "evidence" / "hn_raw.jsonl"
    with evidence_path.open(encoding="utf-8") as evidence:
        for line in evidence:
            if line.strip():
                item = json.loads(line, object_pairs_hook=strict_json)
                if fresh and item["url"] in sources:
                    raise ValueError(f"{path}: duplicate archived evidence for {item['url']}")
                sources[item["url"]] = item
    ent_set = set(entities)
    rows: list[dict[str, Any]] = []
    seen_url_pair: set[tuple[str, str, str]] = set()
    with path.open("r", encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, start=1):
            s = line.strip()
            if not s:
                continue
            obj = json.loads(s, object_pairs_hook=strict_json)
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
            if fresh and (obj.get("url") != url or llm_history.comment_id(url) is None):
                raise ValueError(f"{path}:{lineno}: noncanonical HN URL {obj.get('url')!r}")
            key = (url, m1, m2)
            if key in seen_url_pair:
                if fresh:
                    raise ValueError(f"{path}:{lineno}: repeated pair on {url}")
                continue
            seen_url_pair.add(key)
            if not fresh:
                counts[url] += 1
                if counts[url] > 2:
                    raise ValueError(f"{path}:{lineno}: more than two comparisons on {url}")
            source = sources.get(url)
            if not source or not str(source.get("story_id")).isdigit():
                raise ValueError(f"{path}:{lineno}: missing archived thread for {url}")
            if arena == "llm":
                llm_history.validate_fresh_row(obj, source, LLM_META)
            elif arena == "personal":
                llm_history.validate_fresh_row(
                    obj, source, PERSONAL_META, axes=PERSONAL_PRIMARY_AXES, stop=PERSONAL_STOP,
                )
            elif obj.get("report_url") and not llm_history.report_in_source(obj["report_url"], source):
                raise ValueError(f"{path}:{lineno}: report not linked in the archived comment or story")

            ts = parse_iso_ts(obj["created_at"])
            age_days = max(0.0, (t_ref_ts - ts) / 86400.0)
            ak = obj["author"] if fresh else normalize_author(str(obj.get("author") or ""), url)
            rec = dict(obj)
            rec["story_id"] = str(source["story_id"])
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


def weighted_pair_groups(
    records: list[dict[str, Any]], half_life_days: float | None = None, *,
    llm_comment_budget: bool = False, personal_comment_budget: bool = False,
) -> Iterator[tuple[list[dict[str, Any]], list[float], float]]:
    """Yield author-pair rows, their relative weights and their total fit weight."""
    if llm_comment_budget and half_life_days is not None:
        raise ValueError("LLM comment budgets do not use time decay")
    if llm_comment_budget and personal_comment_budget:
        raise ValueError("Select just one comment budget")
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        grouped[r["dedup_group_id"]].append(r)
    if llm_comment_budget or personal_comment_budget:
        # Count only pairs eligible in this fit. Decay (personal sensitivity
        # only) applies to shares before any proportional author-pair cap.
        comment_sizes = Counter(r["url"] for r in records)
        for rows in grouped.values():
            if half_life_days is None:
                shares = [1.0 / comment_sizes[r["url"]] for r in rows]
            else:
                shares = [decay_weight(r["age_days"], half_life_days) / comment_sizes[r["url"]] for r in rows]
            yield rows, shares, min(1.0, sum(shares))
    else:
        for rows in grouped.values():
            ws = [decay_weight(r["age_days"], half_life_days) for r in rows]
            yield rows, ws, max(ws)


class _LLMAuthorWins(Mapping[str, np.ndarray]):
    """One contribution per author and observed pair; dense lookup for legacy callers only."""

    def __init__(self, size: int):
        self.size = size
        self.edges: dict[str, list[tuple[int, int, float, float]]] = defaultdict(list)

    def __getitem__(self, author: str) -> np.ndarray:
        if author not in self.edges:
            raise KeyError(author)
        W = np.zeros((self.size, self.size))
        for i, j, wins, losses in self.edges[author]:
            W[i, j] += wins
            W[j, i] += losses
        return W

    def __iter__(self) -> Iterator[str]:
        return iter(self.edges)

    def __len__(self) -> int:
        return len(self.edges)


def build_win_matrix(
    records: list[dict[str, Any]],
    entities: list[str],
    half_life_days: float | None = None,
    *, llm_comment_budget: bool = False, personal_comment_budget: bool = False,
) -> tuple[np.ndarray, Mapping[str, np.ndarray], dict[str, Any]]:
    M = len(entities)
    idx_map = {e: i for i, e in enumerate(entities)}
    W = np.zeros((M, M), dtype=np.float64)
    cluster_W = _LLMAuthorWins(M) if llm_comment_budget else {}
    raw_counts = np.zeros((M, M, 3), dtype=np.int64)
    group_counts = np.zeros((M, M), dtype=np.int64)
    model_raw_n = np.zeros(M, dtype=np.int64)
    model_authors: list[set[str]] = [set() for _ in range(M)]

    for rows, ws, g_w in weighted_pair_groups(
        records, half_life_days, llm_comment_budget=llm_comment_budget,
        personal_comment_budget=personal_comment_budget,
    ):
        m1, m2 = rows[0]["sorted_pair"]
        i, j = idx_map[m1], idx_map[m2]
        cid = rows[0]["author_cluster_id"]

        w_sum = sum(ws)
        mean_y = sum(w * r["canonical_outcome"] for w, r in zip(ws, rows)) / w_sum if w_sum > 0 else 0.5

        w_ij = g_w * mean_y
        w_ji = g_w * (1.0 - mean_y)
        W[i, j] += w_ij
        W[j, i] += w_ji

        if isinstance(cluster_W, _LLMAuthorWins):
            cluster_W.edges[cid].append((i, j, w_ij, w_ji))
        else:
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
    if n == 0:
        return False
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
    Q = np.zeros((n, max(0, n - 1)), dtype=np.float64)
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
        if float(np.max(np.abs(grad), initial=0.0)) < tol:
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

    if n:
        beta -= np.mean(beta)
    ll_pen, grad, H = bt_eval(beta, W, lam)
    ll_data, _, _ = bt_eval(beta, W, 0.0)
    g_norm = float(np.max(np.abs(grad), initial=0.0))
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


def supported_field(
    records: list[dict[str, Any]], entities: list[str], *, min_authors: int = 2,
) -> np.ndarray:
    """Select a comparable field without excluding evidence from the fit.

    Repeatedly remove models below the distinct-author minimum within the group.
    Rank the largest remaining component, resolving equal sizes by roster
    order. Ignore the verdicts when choosing the field and fix it across draws.
    """
    active = set(entities)
    while True:
        authors = defaultdict(set)
        neighbors = defaultdict(set)
        for r in records:
            a, b = r["sorted_pair"]
            if a in active and b in active:
                authors[a].add(r["author_cluster_id"])
                authors[b].add(r["author_cluster_id"])
                neighbors[a].add(b)
                neighbors[b].add(a)
        eligible = {e for e in active if len(authors[e]) >= min_authors}
        if eligible == active:
            break
        active = eligible

    largest = set()
    for e in entities:
        if e not in active:
            continue
        component = {e}
        todo = [e]
        while todo:
            new = neighbors[todo.pop()] - component
            component.update(new)
            todo.extend(new)
        active -= component
        if len(component) > len(largest):
            largest = component
    return np.array([e in largest for e in entities], dtype=bool)


def connected_draws(matrices: np.ndarray, field: np.ndarray) -> np.ndarray:
    """A rank is comparable only when the entire ranked field is connected.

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
    clusters: Mapping[str, np.ndarray], B: int, rng: np.random.Generator,
    field: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Draw whole authors for legacy small fits; return dense win matrices."""
    stack = np.stack([clusters[key] for key in sorted(clusters)])
    n, m, _ = stack.shape
    counts = rng.multinomial(n, np.full(n, 1.0 / n), size=B)
    matrices = (counts @ stack.reshape(n, -1)).reshape(B, m, m)
    if field is None:
        field = (stack.sum(axis=(0, 1)) + stack.sum(axis=(0, 2))) > 0
    keep = connected_draws(matrices, field)
    return counts[keep], matrices[keep]


def _fit_bt_edges(
    i: np.ndarray, j: np.ndarray, wins: np.ndarray, losses: np.ndarray,
    lam: float, initial: np.ndarray,
) -> np.ndarray:
    """Evaluate only observed matchups, with one dense SPD Newton system per step."""
    beta = initial.copy()
    n = len(beta)
    total = wins + losses
    active = total > 0
    i, j, wins, losses, total = i[active], j[active], wins[active], losses[active], total[active]

    def loss(candidate: np.ndarray) -> float:
        diff = candidate[i] - candidate[j]
        return float(wins @ np.logaddexp(0., -diff) + losses @ np.logaddexp(0., diff)
                     + 0.5 * lam * (candidate @ candidate))

    H = np.zeros((n, n))
    for _ in range(35):
        p = expit(beta[i] - beta[j])
        residual = wins - total * p
        grad = np.bincount(i, residual, n) - np.bincount(j, residual, n) - lam * beta
        if np.max(np.abs(grad)) < 1e-11:
            break
        v = total * p * (1.0 - p)
        H[i, j] = H[j, i] = -v
        np.fill_diagonal(H, np.bincount(i, v, n) + np.bincount(j, v, n) + lam)
        step = solve(H, grad, assume_a="pos", check_finite=False)
        ms = float(np.max(np.abs(step)))
        if ms > 4.0:
            step *= 4.0 / ms
            ms = 4.0
        # A warm start can be far from the new optimum after dropping a story.
        # Backtrack on large steps; small ones change each edge logit by at
        # most one, where the logistic curvature bounds ensure descent.
        if ms > 0.5:
            old_loss = loss(beta)
            while ms > 0.5 and loss(beta + step) > old_loss - 1e-4 * (grad @ step):
                step *= 0.5
                ms *= 0.5
        beta += step
    return beta - np.mean(beta)


class _LLMResamples:
    """Bootstrap sparse author-pair contributions; update only changed groups for deletions."""

    def __init__(
        self, clusters: _LLMAuthorWins, W: np.ndarray, field: np.ndarray,
        lam: float, beta: np.ndarray,
    ):
        self.W = W
        self.lam = lam
        self.beta = beta
        m = len(field)
        self.n_authors = len(clusters)
        author, keys, wins, losses = zip(*(
            (a, m * i + j, win, loss)
            for a, cid in enumerate(sorted(clusters))
            for i, j, win, loss in clusters.edges[cid]
        ))
        self.author = np.asarray(author)
        flat, self.edge = np.unique(keys, return_inverse=True)
        self.i, self.j = np.divmod(flat, m)
        self.wins, self.losses = np.asarray(wins), np.asarray(losses)
        self.n_edges = len(flat)
        self.group_counts = np.bincount(self.edge, minlength=self.n_edges)
        # The fitted network retains all evidence. Comparability is tested on
        # the induced ranked field, without needing any excluded model as a bridge.
        remap = np.cumsum(field) - 1
        self.in_field = field[self.i] & field[self.j]
        self.field_i = remap[self.i[self.in_field]]
        self.field_j = remap[self.j[self.in_field]]
        self.field_n = int(field.sum())

    def fit_if_connected(self, wins: np.ndarray, losses: np.ndarray) -> np.ndarray | None:
        keep = (wins[self.in_field] + losses[self.in_field]) > 0
        if np.count_nonzero(keep) < self.field_n - 1:
            return None
        graph = csr_matrix((np.ones(np.count_nonzero(keep), dtype=bool),
                            (self.field_i[keep], self.field_j[keep])),
                           shape=(self.field_n, self.field_n))
        if connected_components(graph, directed=False, return_labels=False) != 1:
            return None
        # Keep the historical dense kernel for small fields. At larger sizes
        # warm-start and evaluate probabilities only on compared pairs.
        if len(self.beta) <= 80:
            W = np.zeros_like(self.W)
            W[self.i, self.j] = wins
            W[self.j, self.i] = losses
            return fit_bt_fast(W, self.lam)
        return _fit_bt_edges(self.i, self.j, wins, losses, self.lam, self.beta)

    def bootstrap(self, B: int, rng: np.random.Generator) -> Iterator[np.ndarray]:
        p = np.full(self.n_authors, 1.0 / self.n_authors)
        for _ in range(B):
            multiplicity = rng.multinomial(self.n_authors, p)[self.author]
            wins = np.bincount(self.edge, multiplicity * self.wins, self.n_edges)
            losses = np.bincount(self.edge, multiplicity * self.losses, self.n_edges)
            beta = self.fit_if_connected(wins, losses)
            if beta is not None:
                yield beta

    def thread_refitter(
        self, records: list[dict[str, Any]], entities: list[str],
    ) -> Callable[[str], np.ndarray | None]:
        idx = {e: i for i, e in enumerate(entities)}
        edge = {ij: k for k, ij in enumerate(zip(self.i, self.j))}
        deltas = defaultdict(list)
        for rows, shares, cap in weighted_pair_groups(records, llm_comment_budget=True):
            a, b = rows[0]["sorted_pair"]
            k = edge[idx[a], idx[b]]
            weight = sum(shares)
            winning_weight = sum(w * r["canonical_outcome"] for w, r in zip(shares, rows))
            mean = winning_weight / weight
            old_w, old_l = cap * mean, cap * (1 - mean)
            by_story = defaultdict(list)
            for r, w in zip(rows, shares):
                by_story[r["story_id"]].append((w, w * r["canonical_outcome"]))
            # All rows of a comment leave together, so the surviving URLs keep
            # their per-view shares. Only groups touched by this story recap.
            for story, removed in by_story.items():
                gone = len(removed) == len(rows)
                if gone:
                    new_w = new_l = 0.0
                else:
                    keep = weight - sum(w for w, _ in removed)
                    y = np.clip((winning_weight - sum(v for _, v in removed)) / keep, 0., 1.)
                    new_w, new_l = min(1., keep) * y, min(1., keep) * (1 - y)
                deltas[story].append((k, new_w - old_w, new_l - old_l, gone))

        base_w, base_l = self.W[self.i, self.j], self.W[self.j, self.i]

        def refit(story: str) -> np.ndarray | None:
            k, dw, dl, gone = zip(*deltas[story])
            k = np.asarray(k)
            wins, losses = base_w.copy(), base_l.copy()
            np.add.at(wins, k, dw)
            np.add.at(losses, k, dl)
            # Disappearing pairs must be exact zeros, not roundoff bridges.
            removed = np.bincount(k, gone, self.n_edges) == self.group_counts
            wins[removed] = losses[removed] = 0.0
            return self.fit_if_connected(np.maximum(wins, 0, out=wins), np.maximum(losses, 0, out=losses))

        return refit


def _thread_rank_summary(
    records: list[dict[str, Any]], entities: list[str], field: np.ndarray | None,
    refit_story: Callable[[str, np.ndarray], np.ndarray | None],
) -> tuple[int, list[dict[str, Any]]]:
    counts: dict[str, Counter[str]] = {e: Counter() for e in entities}
    for r in records:
        for e in r["sorted_pair"]:
            counts[e][r["story_id"]] += 1
    if field is None:
        field = np.array([bool(counts[e]) for e in entities])
    largest = [min(c, key=lambda key: (-c[key], key), default=None) for c in counts.values()]
    at_largest = defaultdict(list)
    indices = np.flatnonzero(field)
    for pos, i in enumerate(indices):
        at_largest[largest[i]].append((pos, i))
    low = np.full(len(indices), len(indices) + 1)
    high = np.zeros(len(indices), dtype=int)
    without = [None] * len(entities)
    n_fits = 0
    for story in sorted({r["story_id"] for r in records}):
        beta = refit_story(story, field)
        if beta is None:
            continue
        n_fits += 1
        scores = beta[indices]
        # Rank 1 plus the number of scores strictly above the tie tolerance.
        ranks = len(indices) + 1 - np.searchsorted(np.sort(scores), scores + 1e-10, side="right")
        low = np.minimum(low, ranks)
        high = np.maximum(high, ranks)
        for pos, i in at_largest.get(story, ()):
            without[i] = int(ranks[pos])
    ranges = {i: (int(lo), int(hi)) for i, lo, hi in zip(indices, low, high)} if n_fits else {}
    summary = [
        {"threads_n": len(c), "largest_thread_id": story, "largest_thread_n": c[story],
         "rank_without_largest_thread": without[i],
         "thread_rank_low": ranges.get(i, (None, None))[0],
         "thread_rank_high": ranges.get(i, (None, None))[1]}
        for i, (c, story) in enumerate(zip(counts.values(), largest))
    ]
    return n_fits, summary


def thread_sensitivity(
    records: list[dict[str, Any]], entities: list[str],
    refit: Callable[[list[dict[str, Any]]], tuple[np.ndarray, np.ndarray]],
    field: np.ndarray | None = None,
) -> tuple[int, list[dict[str, Any]]]:
    """Drop each story once for the legacy arenas."""
    def refit_story(story: str, field: np.ndarray) -> np.ndarray | None:
        retained = [r for r in records if r["story_id"] != story]
        if not retained:
            return None
        W, beta = refit(retained)
        return beta if connected_draws(W[None, :, :], field)[0] else None

    return _thread_rank_summary(records, entities, field, refit_story)


def serialize_bt_fit(
    records: list[dict[str, Any]],
    entities: list[str],
    meta_map: dict[str, dict[str, Any]],
    lam: float = PRIMARY_LAMBDA,
    half_life_days: float | None = None,
    B: int = BOOTSTRAP_B,
    seed: int = BOOTSTRAP_SEED,
    check_unpenalized: bool = False,
    pair_intervals: bool = False,
    field: np.ndarray | None = None,
    *, llm_comment_budget: bool = False, personal_comment_budget: bool = False,
) -> dict[str, Any]:
    def matrix_for(rows):
        return build_win_matrix(rows, entities, half_life_days, llm_comment_budget=llm_comment_budget,
                                personal_comment_budget=personal_comment_budget)

    W, cluster_W, stats = matrix_for(records)
    fit = fit_bt_newton(W, lam=lam)
    unpen = fit_bt_newton(W, lam=0.0) if check_unpenalized else None
    M = len(entities)
    beta, elo = fit["beta"], fit["elo"]

    # Keep every judgment in the fit and direct tallies, even if we cannot
    # reliably place some of these opponents in the published ranking.
    observed = stats["model_raw_n"] > 0
    if field is None:
        field = observed
        if personal_comment_budget:
            field = supported_field(records, entities, min_authors=PERSONAL_MIN_AUTHORS)
        elif llm_comment_budget and not connected_draws(W[None, :, :], observed)[0]:
            # Generic callers can omit a field. Production LLM views always
            # pass an explicit five-author core, independent of outcomes.
            field = supported_field(records, entities)
    connected = bool(connected_draws(W[None, :, :], field)[0])
    order = sorted(range(M), key=lambda i: (not field[i], -float(beta[i]), i))
    rng = np.random.default_rng(seed)
    sampled = []
    if isinstance(cluster_W, _LLMAuthorWins):
        resamples = _LLMResamples(cluster_W, W, field, lam, beta) if connected else None
        if resamples is not None:
            sampled.extend(resamples.bootstrap(B, rng))
        refit_story = resamples.thread_refitter(records, entities) if resamples is not None else None
        # Deleting evidence cannot connect a disconnected fixed field.
        thread_fits, sensitivity = _thread_rank_summary(
            records, entities, field, lambda s, _: refit_story(s) if refit_story else None,
        )
    else:
        # The other arenas retain their batched dense fits and refits.
        if connected:
            for start in range(0, B, BOOTSTRAP_B):
                n = min(BOOTSTRAP_B, B - start)
                draws = author_draws(cluster_W, n, rng, field)[1]
                sampled.extend(fit_bt_fast(m, lam) for m in draws)

        def refit(retained: list[dict[str, Any]]) -> tuple[np.ndarray, np.ndarray]:
            matrix, _, _ = matrix_for(retained)
            return matrix, fit_bt_fast(matrix, lam)

        thread_fits, sensitivity = thread_sensitivity(records, entities, refit, field)
    samples = np.array(sampled)
    positions = position_summary(samples, field, rng)

    leaderboard = []
    for i in order:
        eid = entities[i]
        w_win = float(np.sum(W[i, :]))
        w_loss = float(np.sum(W[:, i]))
        w_tot = w_win + w_loss
        ranked = connected and field[i]
        leaderboard.append({
            "rank": 1 + int(np.sum(beta[field] > beta[i] + 1e-10)) if ranked else None,
            "observed": bool(observed[i]),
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
            h2h[ei][ej] = {
                "w": int(rc[0]), "t": int(rc[1]), "l": int(rc[2]),
                "n": int(rc[0] + rc[1] + rc[2]),
                "emp": round(emp, 4) if emp is not None else None,
                "bt": round(float(expit(beta[i] - beta[j])), 4) if connected and field[i] and field[j] else None,
            }

    intervals = {}
    if pair_intervals and len(samples):
        intervals = llm_history.difference_ranges(
            [e for e, ranked in zip(entities, field) if ranked], samples[:, field], ELO_SCALE,
        )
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
        "bootstrap_kept": len(samples),
        "thread_fits": thread_fits,
        "beta_by_id": {r["id"]: r["beta"] for r in leaderboard},
        "elo_by_id": {r["id"]: r["elo"] for r in leaderboard},
        "leaderboard": leaderboard,
        "h2h": h2h,
        **({"difference_ranges": intervals} if pair_intervals else {}),
    }


# ---------------------------------------------------------------------------
# Arena 1: LLMs
# ---------------------------------------------------------------------------


def attach_judgments(
    records: list[dict[str, Any]], path: Path, *, axes: tuple[str, ...] = llm_history.PRIMARY_AXES,
) -> None:
    """Validate a one-to-one join. Never fall back to the primary verdict."""
    pairs = {r["pair_id"]: r for r in records}
    if len(pairs) != len(records):
        raise ValueError(f"{path}: duplicate pair ID in comparisons")
    expected = {"pair_id", *axes}
    with path.open(encoding="utf-8") as file:
        for line_no, line in enumerate(file, 1):
            if not line.strip():
                continue
            obj = json.loads(line, object_pairs_hook=llm_history.unique_json_object)
            if not isinstance(obj, dict) or set(obj) != expected:
                raise ValueError(f"{path}:{line_no}: expected {sorted(expected)}")
            pid = obj.pop("pair_id")
            if not isinstance(pid, str) or pid not in pairs:
                raise ValueError(f"{path}:{line_no}: duplicate or unknown pair {pid!r}")
            row = pairs.pop(pid)
            if row.get("fresh_review") is not True or llm_history.LEGACY_FLAGS.intersection(row):
                raise ValueError(f"{pid} not a fresh four-axis comparison")
            llm_history.validate_primary(row, obj, axes=axes)
            row["judgments"] = obj
    if pairs:
        raise ValueError(f"Missing judgments for {len(pairs)} pairs including {next(iter(pairs))}")


def criterion_rows(records: list[dict[str, Any]], criterion: str) -> list[dict[str, Any]]:
    """Orient a single question in both original and canonical pair order."""
    rows = []
    for row in records:
        decision = row["judgments"][criterion]
        if decision is None or decision == "mixed":
            continue
        rows.append({
            **row,
            "outcome": 0.5 if decision == "tie" else float(decision == row["model_a"]),
            "canonical_outcome": 0.5 if decision == "tie" else float(decision == row["sorted_pair"][0]),
        })
    return rows


llm_criterion = criterion_rows


def judgment_counts(records: list[dict[str, Any]], criterion: str) -> dict[str, int]:
    counts = Counter(r["judgments"][criterion] for r in records)
    return {"ties": counts["tie"], "mixed": counts["mixed"], "unreported": counts[None]}


def llm_scenarios(quality: dict[str, Any]) -> dict[str, Any]:
    """Illustrate sensitivity to assumed tradeoffs, separate from the votes."""
    # At this arbitrary weight, a doubling offsets a 50-Elo quality lead.
    penalty = 50.0
    scores = {}
    for key, metric in (("price", "output_usd_per_1k_equivalent"), ("wait", "seconds_per_1k_equivalent")):
        values = {
            mid: elo - penalty * math.log2(LLM_META[mid][metric])
            for mid, elo in quality["elo_by_id"].items() if elo is not None and metric in LLM_META[mid]
        }
        offset = ELO_BASE - sum(values.values()) / len(values) if values else 0
        scores[key] = {mid: round(v + offset, 2) for mid, v in values.items()}
    return {
        "description": "Starting from the joint quality fit, illustrate price or wait penalties only for models with assumptions.",
        "assumed_elo_per_doubling": penalty,
        "scores": scores,
    }


def run_llm_arena(B: int = BOOTSTRAP_B) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    folder = REPO_ROOT / "llm" / "data"
    records = load_hn_pairs(folder / "pairs_hn.jsonl", LLM_MODELS)
    attach_judgments(records, folder / "judgments.jsonl")
    last_ts = max(r["created_ts"] for r in records)
    for r in records:
        r["age_days"] = round((last_ts - r["created_ts"]) / 86400.0, 4)

    # All uses one primary verdict per distinct pair, not a pool of answers
    # from different criteria. Each projected view shares its own comment budget.
    observed = serialize_bt_fit(
        records, LLM_MODELS, LLM_META, B=B, check_unpenalized=True, pair_intervals=True,
        field=supported_field(records, LLM_MODELS, min_authors=LLM_MIN_AUTHORS),
        llm_comment_budget=True,
    )
    observed["gaps"] = llm_history.release_gaps(LLM_META, records)
    fits = {}
    for i, key in enumerate(LLM_CRITERIA, 1):
        sub = llm_criterion(records, key)
        quality = key == "quality"
        fits[key] = serialize_bt_fit(
            sub, LLM_MODELS, LLM_META, B=B,
            seed=BOOTSTRAP_SEED if quality else BOOTSTRAP_SEED + i,
            lam=QUALITY_LAMBDA if quality else SUBSET_LAMBDA, pair_intervals=quality,
            field=supported_field(sub, LLM_MODELS, min_authors=LLM_MIN_AUTHORS),
            llm_comment_budget=True,
        )
        if quality:
            fits[key]["gaps"] = llm_history.release_gaps(LLM_META, sub)
        fits[key]["sample_counts"].update(judgment_counts(records, key))

    dates = sorted(str(r["created_at"])[:10] for r in records)
    return {
        "arena": "llm",
        "title": "LLMs",
        "rank_min_authors": LLM_MIN_AUTHORS,
        "window": [dates[0], dates[-1]],
        "entities": LLM_MODELS,
        "meta": LLM_META,
        "observed": observed,
        "fits": fits,
        "scenarios": llm_scenarios(fits["quality"]),
    }, records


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
            lam=QUALITY_LAMBDA, half_life_days=hl_val, B=min(B, 1000),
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

    # Keep the historical combined slice in the exports. In the explorer
    # distinguish a controlled same-model comparison from a report about UX.
    scope_fits = {
        scope: serialize_bt_fit(
            [r for r in records if r.get("comparison_scope") == scope],
            HARNESS_MODELS, HARNESS_META, lam=SUBSET_LAMBDA, half_life_days=180.0,
            B=B, seed=BOOTSTRAP_SEED + 400 + index,
        )
        for index, scope in enumerate(("same_model", "harness_ux"))
    }

    # 4-point trajectory (All -> 1y -> 6m -> 3m)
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
        "scope_fits_180": scope_fits,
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


def load_personal_rows() -> list[dict[str, Any]]:
    folder = REPO_ROOT / "personal" / "data"
    records = load_hn_pairs(folder / "pairs_hn.jsonl", PERSONAL_MODELS, t_ref_ts=PERSONAL_T_REF_TS)
    attach_judgments(records, folder / "judgments.jsonl", axes=PERSONAL_PRIMARY_AXES)
    return records


def run_personal_arena(B: int = BOOTSTRAP_B) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    records = load_personal_rows()
    primary_counts = Counter(r["axis"] for r in records)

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
    fits: dict[str, Any] = {}
    seed_i = 0
    for dep_key, dep_ents, dep_recs in dep_specs:
        for crit in ("all", *PERSONAL_CRITERIA):
            sub = dep_recs if crit == "all" else criterion_rows(dep_recs, crit)
            field = supported_field(sub, dep_ents, min_authors=PERSONAL_MIN_AUTHORS)
            lam = PRIMARY_LAMBDA if crit == "all" else SUBSET_LAMBDA
            for hl_key, hl_val in hl_specs:
                seed_i += 1
                published_view = dep_key == "all" and hl_key == "inf"
                fit = serialize_bt_fit(
                    sub, dep_ents, PERSONAL_META,
                    lam=lam, half_life_days=hl_val, B=B if published_view else min(B, 1000),
                    seed=BOOTSTRAP_SEED + 700 + seed_i * 11,
                    check_unpenalized=(crit == "all" and hl_key == "inf"),
                    field=field, personal_comment_budget=True,
                )
                if crit != "all":
                    fit["sample_counts"].update(judgment_counts(dep_recs, crit))
                fits[f"{dep_key}_{crit}_{hl_key}"] = fit

    dates = sorted(str(r["created_at"])[:10] for r in records)
    res = {
        "arena": "personal",
        "title": "Personal Agents",
        "rank_min_authors": PERSONAL_MIN_AUTHORS,
        "window": [dates[0], dates[-1]] if dates else [None, None],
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
        "primary_counts": {key: primary_counts[key] for key in PERSONAL_PRIMARY_AXES},
        "fits": fits,
    }
    return res, records


# ---------------------------------------------------------------------------
# CSV & JSON Writers
# ---------------------------------------------------------------------------


STABILITY_FIELDS = (
    "rank_low", "rank_high", "prob_rank_1", "threads_n", "largest_thread_id",
    "largest_thread_n", "rank_without_largest_thread", "thread_rank_low", "thread_rank_high",
)


def write_llm_outputs(llm_res: dict[str, Any]) -> None:
    folder = REPO_ROOT / "llm" / "outputs"
    folder.mkdir(parents=True, exist_ok=True)
    # Pair probabilities grow quadratically with the release catalogue.
    with (folder / "arena_results.json").open("w", encoding="utf-8") as f:
        json.dump(llm_res, f, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        f.write("\n")
    with (folder / "arena_leaderboard.csv").open("w", encoding="utf-8", newline="") as fh:
        cols = [
            "rank", "model_id", "label", "vendor", "release_date", "observed_elo", "elo_ci_low", "elo_ci_high",
            *(f"{key}_{suffix}" for key in LLM_CRITERIA for suffix in ("elo", "n")),
            "raw_quotes_n", "unique_authors_n", "win_rate", *STABILITY_FIELDS,
        ]
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        by_view = {
            key: {r["id"]: r for r in fit["leaderboard"]}
            for key, fit in llm_res["fits"].items()
        }
        for r in llm_res["observed"]["leaderboard"]:
            mid = r["id"]
            w.writerow({
                "rank": r["rank"], "model_id": mid, "label": r["label"], "vendor": LLM_META[mid]["sub"],
                "release_date": LLM_META[mid]["launch"],
                "observed_elo": r["elo"], "elo_ci_low": r["elo_ci_low"], "elo_ci_high": r["elo_ci_high"],
                **{f"{key}_elo": rows[mid]["elo"] for key, rows in by_view.items()},
                **{f"{key}_n": rows[mid]["raw_n"] for key, rows in by_view.items()},
                "raw_quotes_n": r["raw_n"], "unique_authors_n": r["authors_n"], "win_rate": r["win_rate"],
                **{field: r[field] for field in STABILITY_FIELDS},
            })
    with (folder / "scenarios.csv").open("w", encoding="utf-8", newline="") as fh:
        inputs = ("price_output", "verbosity_mult", "speed_tps", "output_usd_per_1k_equivalent", "seconds_per_1k_equivalent")
        scenario = llm_res["scenarios"]
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(["model_id", *inputs, "assumed_elo_per_doubling", "quality_elo", "price_scenario", "wait_scenario"])
        for r in llm_res["fits"]["quality"]["leaderboard"]:
            mid = r["id"]
            if mid not in scenario["scores"]["price"]:
                continue
            writer.writerow([mid, *(LLM_META[mid][k] for k in inputs), scenario["assumed_elo_per_doubling"],
                             r["elo"], scenario["scores"]["price"].get(mid), scenario["scores"]["wait"].get(mid)])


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
            "raw_quotes_n", "unique_authors_n", "win_rate", *STABILITY_FIELDS,
        ]
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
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
                **{field: r[field] for field in STABILITY_FIELDS},
                "raw_quotes_n": r["raw_n"], "unique_authors_n": r["authors_n"], "win_rate": r["win_rate"],
            })

    # 3. Personal Agents
    per_out = REPO_ROOT / "personal" / "outputs"
    per_out.mkdir(parents=True, exist_ok=True)
    (per_out / "arena_results.json").write_text(json.dumps(personal_res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with (per_out / "arena_leaderboard.csv").open("w", encoding="utf-8", newline="") as fh:
        cols = [
            "rank", "agent_id", "label", "deployment", "all_elo", "elo_ci_low", "elo_ci_high",
            "recent_90d_elo", "tier_only_elo", *(f"{key}_elo" for key in PERSONAL_CRITERIA),
            "raw_quotes_n", "unique_authors_n", "win_rate", *STABILITY_FIELDS,
        ]
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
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
                **{f"{key}_elo": personal_res["fits"][f"all_{key}_inf"]["elo_by_id"][aid]
                   for key in PERSONAL_CRITERIA},
                **{field: r[field] for field in STABILITY_FIELDS},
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
            "raw_quotes_n", "unique_authors_n", "win_rate", *STABILITY_FIELDS,
        ]
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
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
                **{field: r[field] for field in STABILITY_FIELDS},
                "raw_quotes_n": r["raw_n"], "unique_authors_n": r["authors_n"], "win_rate": r["win_rate"],
            })


# ---------------------------------------------------------------------------
# Self-contained explorer
# ---------------------------------------------------------------------------


def _safe_json(obj: Any) -> str:
    return (
        json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        .replace("<", "\\u003c")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _lean_pair(r: dict[str, Any]) -> dict[str, Any]:
    result = {
        "a": r["model_a"], "b": r["model_b"], "y": r["outcome"],
        "au": r["author"], "d": str(r["created_at"])[:10], "u": r["url"],
        "st": str(r.get("story_title") or "").strip(), "q": r["quote"],
        "gid": r["dedup_group_id"], "age": r["age_days"],
    }
    if "judgments" in r:
        result["judgments"] = r["judgments"]
        if r.get("notes"):
            result["note"] = r["notes"]
        if r.get("report_url"):
            result["report"] = r["report_url"]
    elif "comparison_scope" in r:
        result.update(tag=r["comparison_scope"], la=r["llm_a"], lb=r["llm_b"])
    else:
        result["tag"] = r.get("criterion", "overall")
    return result


def _explorer_group(
    results: dict[str, Any], rows: list[dict[str, Any]], fits: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    # Only include visible views. Complete fits, scenarios and diagnostics
    # remain in the data downloads and do not need a second fit in a browser.
    fields = ("rank", "id", "elo", "raw_n", "authors_n", *STABILITY_FIELDS)
    if results["arena"] in ("llm", "personal"):
        fields += ("elo_se_fisher",)
    views = {}
    for key, fit in fits.items():
        views[key] = {
            "sample_counts": fit["sample_counts"],
            "bootstrap_B": fit["bootstrap_B"],
            "bootstrap_kept": fit["bootstrap_kept"],
            "thread_fits": fit["thread_fits"],
            "leaderboard": [{k: r[k] for k in fields} for r in fit["leaderboard"]],
            **{k: fit[k] for k in ("gaps", "difference_ranges") if k in fit},
        }
    return {
        "title": results["title"], "window": results["window"], "entities": results["entities"],
        "meta": {e: {k: meta[k] for k in ("short", "label")} for e, meta in results["meta"].items()},
        "views": views, "pairs": [_lean_pair(r) for r in rows],
    }


def _explorer_context(arena: str, rows: list[dict[str, Any]]) -> dict[str, str]:
    # Excerpts may describe just one judgment, or differ across pairs from
    # the same comment. Embed the full source once for on-demand/offline use.
    excerpts = defaultdict(set)
    for r in rows:
        excerpts[r["url"]].add(r["quote"].strip())
    with (REPO_ROOT / arena / "evidence" / "hn_raw.jsonl").open(encoding="utf-8") as file:
        return {
            item["url"]: item["text"].strip()
            for item in map(json.loads, file) if item["url"] in excerpts
            and excerpts[item["url"]] != {item["text"].strip()}
        }


def explorer_data(
    llm: dict[str, Any], llm_rows: list[dict[str, Any]],
    harness: dict[str, Any], harness_rows: list[dict[str, Any]],
    personal: dict[str, Any], personal_rows: list[dict[str, Any]],
    lang: dict[str, Any], lang_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    models = _explorer_group(llm, llm_rows, {
        "all": llm["observed"],
        **{key: llm["fits"][key] for key in ("quality", "preference", "speed", "cost")},
    })
    for mid, meta in llm["meta"].items():
        models["meta"][mid].update(
            launch=meta["launch"], story=meta.get("launch_thread"), announcement=meta["announcement"],
        )
        # A variant's publisher prefix need not be its model family.
        for key in ("family", "family_label"):
            if key in meta:
                models["meta"][mid][key] = meta[key]
    models["context"] = _explorer_context("llm", llm_rows)
    agents = _explorer_group(personal, personal_rows, {
        key: personal["fits"][f"all_{key}_inf"] for key in ("all", *PERSONAL_CRITERIA)
    })
    agents["context"] = _explorer_context("personal", personal_rows)
    return {
        "llm": models,
        "decision": decision.build(REPO_ROOT / "decision"),
        "harness": _explorer_group(harness, harness_rows, {
            "adjusted": harness["fits"]["model_adjusted"]["180"],
            "all": harness["fits"]["raw_bundled"]["180"],
            **harness["scope_fits_180"],
        }),
        "personal": agents,
        "lang": _explorer_group(lang, lang_rows, {
            key: lang["fits"][f"{key}_inf"] for key in ("all", "velocity", "performance", "safety")
        }),
    }


def render_editorial_html(data: dict[str, Any], initial_arena: str = "llm") -> str:
    folder = REPO_ROOT / "scripts"
    return (
        (folder / "explorer.html").read_text(encoding="utf-8")
        .replace("@@INITIAL@@", initial_arena)
        .replace("@@HN_STOP@@", llm_history.HN_STOP.strftime("%Y-%m-%d %H:%M UTC"))
        .replace("@@STYLE@@", (folder / "explorer.css").read_text(encoding="utf-8").rstrip())
        .replace("@@HISTORY@@", (folder / "history.js").read_text(encoding="utf-8").rstrip())
        .replace("@@DECISION@@", (folder / "decision.js").read_text(encoding="utf-8").rstrip())
        .replace("@@SCRIPT@@", (folder / "explorer.js").read_text(encoding="utf-8").rstrip())
        .replace("@@DATA@@", _safe_json(data))
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build HN-only 5-category Anecdata Arena.")
    parser.add_argument("--bootstrap-b", type=int, default=BOOTSTRAP_B,
                        help="Author bootstrap resamples per ranking (default 2000).")
    args = parser.parse_args()

    if args.bootstrap_b < 1:
        parser.error("--bootstrap-b must be positive")

    print("[1/5] Fitting pooled and criterion-specific LLM rankings...")
    llm_res, llm_rows = run_llm_arena(B=args.bootstrap_b)
    sizes = {k: f["sample_counts"]["raw_quotes"] for k, f in llm_res["fits"].items()}
    print(f"  LLMs: {len(llm_rows)} comparisons, by question {sizes}")

    print("[2/5] Fitting Agent Harness Arena (HN-only, Time Decay + Model-Halo Conditional Logit)...")
    harness_res, harness_rows = run_harness_arena(B=args.bootstrap_b)
    adj180 = harness_res["fits"]["model_adjusted"]["180"]
    print(f"  Harnesses: {len(harness_rows)} HN quotes, scopes={harness_res['scope_counts']}, "
          f"180d halo={ {k: v['elo'] for k, v in adj180['model_halo'].items()} }")

    print("[3/5] Fitting Personal Agents Arena (HN-only, independent judgments + deployment and recency sensitivity)...")
    personal_res, personal_rows = run_personal_arena(B=args.bootstrap_b)
    print(f"  Personal Agents: {len(personal_rows)} HN quotes, primary={personal_res['primary_counts']}, "
          f"deployments={personal_res['deployment_counts']}")

    print("[4/5] Fitting Programming Languages Arena (HN-only, Criterion Slicing + Recency)...")
    lang_res, lang_rows = run_lang_arena(B=args.bootstrap_b)
    print(f"  Languages: {len(lang_rows)} HN quotes, criteria={lang_res['criterion_counts']}")

    print("[5/5] Writing CSV/JSON outputs and self-contained editorial HTML...")
    write_arena_outputs(llm_res, harness_res, personal_res, lang_res)

    data = explorer_data(
        llm_res, llm_rows, harness_res, harness_rows,
        personal_res, personal_rows, lang_res, lang_rows,
    )
    decision.write_outputs(REPO_ROOT / "decision" / "outputs", data["decision"])
    for route in ("", *data):
        path = REPO_ROOT / "docs" / route / "index.html"
        path.parent.mkdir(parents=True, exist_ok=True)
        html_str = render_editorial_html(data, route or "llm")
        path.write_text(html_str, encoding="utf-8", newline="\n")
        print(f"  wrote {path.relative_to(REPO_ROOT)} ({len(html_str.encode()):,} bytes)")

    print("Done.")


if __name__ == "__main__":
    main()
