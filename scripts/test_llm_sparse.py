"""Regression tests for streamed LLM resampling and comparable release fields."""

import unittest
from unittest.mock import patch

import numpy as np

import build_arena as arena
from test_llm_weighting import comment


def fit(rows, ids, **kwargs):
    return arena.serialize_bt_fit(
        rows, ids, {e: {"label": e} for e in ids},
        llm_comment_budget=True, pair_intervals=True, **kwargs,
    )


class ComparableField(unittest.TestCase):
    def test_all_and_quality_fall_back_to_supported_field_without_losing_evidence(self):
        ids = list("abcdefgh")
        meta = {e: {"label": e, "launch": "2026-01-01", "output_usd_per_1k_equivalent": 1}
                for e in ids}
        rows = []
        for left, right, authors, quality in [
            ("a", "b", "vwxyz", "a"), ("b", "c", "vwxyz", "b"), ("c", "d", "x", "c"),
            ("e", "f", "vwxyz", "e"), ("a", "g", "vwxyz", None),  # g has only cost judgments
        ]:
            for author in authors:
                k = str(len(rows) + 1)
                row, = comment(k, k, (left, right, left, quality), author=author)
                row["created_ts"] = 0
                row["judgments"].update(cost=left if quality is None else None, speed=None, preference=None)
                rows.append(row)
        with patch.multiple(arena, LLM_META=meta, LLM_MODELS=ids), patch.object(
            arena, "load_hn_pairs", return_value=rows,
        ), patch.object(arena, "attach_judgments"):
            result, _ = arena.run_llm_arena(B=8)
        for view, ranked in ((result["observed"], set("abcg")), (result["fits"]["quality"], set("abc"))):
            self.assertTrue(view["diagnostics"]["connected"])
            self.assertFalse(view["diagnostics"]["strongly_connected"])
            self.assertEqual({k for k, v in view["elo_by_id"].items() if v is not None}, ranked)
            self.assertEqual(view["h2h"]["e"]["f"]["n"], 5)
            self.assertEqual(view["h2h"]["c"]["d"]["emp"], 1)
            self.assertIsNone(view["h2h"]["c"]["d"]["bt"])
            for row in view["leaderboard"]:
                if row["id"] not in ranked:
                    for key in ("rank", "beta", "elo", "elo_se_fisher", "elo_ci_low", "elo_ci_high",
                                "rank_low", "rank_high", "prob_rank_1", "thread_rank_low", "thread_rank_high",
                                "rank_without_largest_thread"):
                        self.assertIsNone(row[key], (row["id"], key))
            ranges = view["difference_ranges"]
            self.assertEqual(set(ranges), ranked)
            for base, opponents in ranges.items():
                self.assertEqual(set(opponents), ranked - {base})
                for other, (lo, hi) in opponents.items():
                    self.assertEqual(ranges[other][base], [-hi, -lo])
        quality = result["fits"]["quality"]
        self.assertEqual(quality["sample_counts"]["effective_weight"], 16)
        self.assertEqual(result["observed"]["sample_counts"]["effective_weight"], 21)
        self.assertEqual(result["observed"]["h2h"]["a"]["g"]["n"], 5)
        self.assertEqual(quality["h2h"]["a"]["g"]["n"], 0)
        self.assertIsNotNone(result["fits"]["cost"]["elo_by_id"]["g"])
        self.assertEqual(set(result["scenarios"]["scores"]["price"]), set("abc"))
        arena._safe_json(result)  # including wholly empty criteria

    def test_one_way_connected_field_with_zero_kept_draws(self):
        rows = (comment("1", "1", ("a", "b", "a", "a"), author="x")
                + comment("2", "2", ("b", "c", "b", "b"), author="y"))
        # A connected one-way chain needs both authors. Seed 3 samples two copies
        # of the same author for its first draw of this two-author population.
        for B in (0, 1):
            with self.subTest(B=B), patch.object(arena, "supported_field", side_effect=AssertionError):
                res = fit(rows, list("abcd"), B=B, seed=3, check_unpenalized=True)
                self.assertTrue(res["diagnostics"]["connected"])
                self.assertFalse(res["diagnostics"]["unpenalized_finite"])
                self.assertEqual(res["bootstrap_kept"], 0)
                self.assertEqual(res["thread_fits"], 0)
                self.assertEqual(res["difference_ranges"], {})
                for row in res["leaderboard"]:
                    self.assertEqual(row["elo"] is None, row["id"] == "d")
                    self.assertIsNone(row["rank_low"])
                    self.assertIsNone(row["prob_rank_1"])
        many = fit(rows, list("abcd"), B=50)
        self.assertEqual(set(many["difference_ranges"]), set("abc"))

    def test_no_supported_component_keeps_direct_evidence(self):
        rows = comment("1", "1", ("a", "b", "a", "a"), ("c", "d", "tie", "tie"))
        for observations in ([], rows):
            res = fit(observations, list("abcd"), B=5)
            self.assertFalse(res["diagnostics"]["connected"])
            self.assertEqual(res["bootstrap_kept"], 0)
            self.assertEqual(res["difference_ranges"], {})
            self.assertTrue(all(r["rank"] is None for r in res["leaderboard"]))
            self.assertEqual(res["h2h"]["c"]["d"]["t"], int(bool(observations)))


class SparseResampling(unittest.TestCase):
    def test_stream_matches_dense_author_and_thread_refits(self):
        ids = list("cadb")  # roster and canonical pair order differ
        rows = (
            comment("1", "1", ("a", "b", "a", "a"), ("a", "c", "tie", "tie"), ("a", "d", "a", "a"))
            + comment("2", "2", ("a", "b", "b", "b"), ("b", "d", "d", "d"))
            + comment("3", "3", ("a", "b", "b", "b"))
            + comment("4", "1", ("a", "b", "a", "a"), author="bob")
            + comment("5", "4", ("c", "d", "d", "d"), author="bob")
        )
        W, clusters, _ = arena.build_win_matrix(rows, ids, llm_comment_budget=True)
        lam = arena.PRIMARY_LAMBDA
        field = np.ones(len(ids), dtype=bool)
        resamples = arena._LLMResamples(clusters, W, field, lam, arena.fit_bt_fast(W, lam))
        _, dense_draws = arena.author_draws(clusters, 80, np.random.default_rng(17), field)
        streamed = list(resamples.bootstrap(80, np.random.default_rng(17)))
        self.assertGreater(len(streamed), 0)
        np.testing.assert_allclose(streamed, [arena.fit_bt_fast(m, lam) for m in dense_draws], atol=1e-12)

        refit = resamples.thread_refitter(rows, ids)
        for story in ("1", "2", "3", "4"):
            remaining = [r for r in rows if r["story_id"] != story]
            expected, _, _ = arena.build_win_matrix(remaining, ids, llm_comment_budget=True)
            if not arena.connected_draws(expected[None], field)[0]:
                self.assertIsNone(refit(story))
                continue
            with patch.object(arena, "fit_bt_fast", wraps=arena.fit_bt_fast) as fast:
                actual = refit(story)
                np.testing.assert_allclose(fast.call_args.args[0], expected, atol=1e-14)
            np.testing.assert_allclose(actual, arena.fit_bt_fast(expected, lam), atol=1e-12)

    def test_edge_newton_matches_dense_on_wider_roster(self):
        rng = np.random.default_rng(8)
        n = 121
        i, j = np.triu_indices(n, k=1)
        keep = rng.random(len(i)) < 0.12
        i, j = i[keep], j[keep]
        W = np.zeros((n, n))
        wins, losses = rng.random((2, len(i)))
        wins[::4] = 0
        losses[::5] = 0
        W[i, j], W[j, i] = wins, losses
        lam = arena.PRIMARY_LAMBDA
        initial = arena.fit_bt_fast(W, lam)
        # Perturb matchup weights substantially before refitting.
        wins[::6] *= 10
        losses[::8] *= 5
        W[i, j], W[j, i] = wins, losses
        sparse = arena._fit_bt_edges(i, j, wins, losses, lam, initial)
        np.testing.assert_allclose(sparse, arena.fit_bt_newton(W, lam)["beta"], atol=1e-8)

    def test_edge_newton_backtracks_from_a_distant_warm_start(self):
        initial = np.zeros(100)
        initial[:2] = [2., -2.]
        result = arena._fit_bt_edges(
            np.array([0]), np.array([1]), np.array([50.]), np.array([50.]),
            arena.PRIMARY_LAMBDA, initial,
        )
        # Clipping an undamped Newton step at 4 can cycle between ±2 here.
        np.testing.assert_allclose(result, 0, atol=1e-10)

    def test_400_releases_10000_authors_never_densify_by_author_or_draw(self):
        ids = [f"model-{i:03d}" for i in range(400)]
        rows = []
        rng = np.random.default_rng(5)
        for k in range(10000):
            a, b = rng.choice(ids, size=2, replace=False)
            rows.extend(comment(str(k + 1), str(k % 12 + 1), (a, b, a, a), author=f"author-{k}"))
        with patch.object(arena, "author_draws", side_effect=AssertionError("dense draw batch")), patch.object(
            arena._LLMAuthorWins, "__getitem__", side_effect=AssertionError("dense author matrix"),
        ), patch.object(arena, "build_win_matrix", wraps=arena.build_win_matrix) as matrices:
            result = fit(rows, ids, B=3)
        self.assertEqual(matrices.call_count, 1)
        self.assertEqual(result["sample_counts"]["unique_authors"], 10000)
        self.assertEqual(result["bootstrap_kept"], 3)
        self.assertEqual(result["thread_fits"], 12)
        self.assertTrue(all(r["elo"] is not None for r in result["leaderboard"]))
