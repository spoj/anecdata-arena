#!/usr/bin/env python3
"""Compare Bradley–Terry with a simple baseline on withheld HN comparisons.

This tests agreement within a selected corpus. No label, price proxy or later
vote from the discussion under test is used to fit its predictions.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict

import numpy as np

import build_arena as arena


def reachable(W, a, b):
    """A cross-component comparison would rely on the penalty alone."""
    seen = {a}
    stack = [a]
    while stack:
        i = stack.pop()
        for j in np.flatnonzero(W[i] + W[:, i]):
            if j not in seen:
                seen.add(j)
                stack.append(j)
    return b in seen


def by_thread(rows, entities, lam, half_life=None, *, llm_comment_budget=False, personal_comment_budget=False):
    tests = defaultdict(list)
    for row in rows:
        tests[row["story_id"]].append(row)
    budget = dict(llm_comment_budget=llm_comment_budget, personal_comment_budget=personal_comment_budget)
    split_comments = llm_comment_budget or personal_comment_budget
    if split_comments:
        # Score the union of held-out rows with the full view's capped weights.
        # Ties and inaccessible matchups do not donate their shares to others.
        test_weights = {}
        for group, shares, total in arena.weighted_pair_groups(rows, half_life, **budget):
            uncapped = sum(shares)
            scale = total / uncapped if uncapped else 0.0
            test_weights.update((r["pair_id"], w * scale) for r, w in zip(group, shares))
    else:
        repeats = Counter(row["dedup_group_id"] for row in rows)
    index = {e: i for i, e in enumerate(entities)}
    hit = np.zeros(2)
    weight = 0.0
    decisive = skipped = 0
    for story, held in tests.items():
        excluded = {r["author_cluster_id"] for r in held}
        train = [r for r in rows if r["story_id"] != story and r["author_cluster_id"] not in excluded]
        W, _, _ = arena.build_win_matrix(train, entities, half_life, **budget)
        scores = arena.fit_bt_fast(W, lam)
        # One win and one loss of smoothing for the simple baseline.
        baseline = (1 + W.sum(axis=1)) / (2 + W.sum(axis=1) + W.sum(axis=0))
        for r in held:
            if r["outcome"] == .5:
                continue
            i, j = index[r["model_a"]], index[r["model_b"]]
            if not reachable(W, i, j):
                skipped += 1
                continue
            decisive += 1
            w = test_weights[r["pair_id"]] if split_comments else 1 / repeats[r["dedup_group_id"]]
            weight += w
            for k, predictions in enumerate((scores, baseline)):
                diff = predictions[i] - predictions[j]
                # Give tied predictions half credit and compare both methods on identical rows.
                correct = .5 if abs(diff) < 1e-10 else float((r["outcome"] - .5) * diff > 0)
                hit[k] += w * correct
    return {
        "threads": len(tests), "decisive_rows_scored": decisive, "disconnected_rows_skipped": skipped,
        "bradley_terry": round(hit[0] / weight, 5) if weight else None,
        "win_rate": round(hit[1] / weight, 5) if weight else None,
    }


def by_pair(rows, entities):
    """Predict the LLM view's weighted majority from all other matchups."""
    direct, _, _ = arena.build_win_matrix(rows, entities, llm_comment_budget=True)
    groups = dict.fromkeys(tuple(r["sorted_pair"]) for r in rows)
    hits = decisive = disconnected = 0
    for pair in groups:
        i, j = map(entities.index, pair)
        train = [r for r in rows if tuple(r["sorted_pair"]) != pair]
        # Reallocate training shares without the withheld matchup. The target
        # is the direct margin under the original full-view weights.
        W, _, _ = arena.build_win_matrix(train, entities, llm_comment_budget=True)
        if not reachable(W, i, j):
            disconnected += 1
            continue
        margin = direct[i, j] - direct[j, i]
        if abs(margin) <= 1e-10:
            continue
        beta = arena.fit_bt_fast(W, arena.PRIMARY_LAMBDA)
        decisive += 1
        diff = beta[i] - beta[j]
        hits += int(abs(diff) > 1e-10 and margin * diff > 0)
    return {"matchups": len(groups), "decisive": decisive, "correct": hits, "disconnected": disconnected}


def evaluate():
    results = {}
    for name, entities in (
        ("llm", arena.LLM_MODELS), ("harness", arena.HARNESS_MODELS),
        ("personal", arena.PERSONAL_MODELS), ("lang", arena.LANG_MODELS),
    ):
        folder = arena.REPO_ROOT / name / "data"
        rows = arena.load_personal_rows() if name == "personal" else arena.load_hn_pairs(folder / "pairs_hn.jsonl", entities)
        results[name] = by_thread(
            rows, entities, arena.PRIMARY_LAMBDA, 180 if name == "harness" else None,
            llm_comment_budget=name == "llm", personal_comment_budget=name == "personal",
        )
        if name == "llm":
            results["llm_unseen_pair"] = by_pair(rows, entities)
            arena.attach_judgments(rows, folder / "judgments.jsonl")
            for key in arena.LLM_CRITERIA:
                lam = arena.QUALITY_LAMBDA if key == "quality" else arena.SUBSET_LAMBDA
                results[f"llm_{key}"] = by_thread(
                    arena.llm_criterion(rows, key), entities, lam, llm_comment_budget=True,
                )
        elif name == "personal":
            for key in arena.PERSONAL_CRITERIA:
                results[f"personal_{key}"] = by_thread(
                    arena.criterion_rows(rows, key), entities, arena.SUBSET_LAMBDA, personal_comment_budget=True,
                )
    return results


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
