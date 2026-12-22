"""LLM comment budgets and per-view author-pair caps."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

import build_arena as arena
import check_predictions
from verify_all import independent_win_matrix, scipy_difference


IDS = list("abcd")
META = {e: {"label": e} for e in IDS}


def comment(oid, story, *pairs, author="alice"):
    rows = []
    for a, b, winner, quality in pairs:
        sp = sorted((a, b))
        y = .5 if winner == "tie" else float(winner == a)
        url = f"https://news.ycombinator.com/item?id={oid}"
        rows.append(dict(
            pair_id=f"{oid}-{a}-{b}", model_a=a, model_b=b, outcome=y,
            platform="hn", url=url, author=author, created_at="2026-03-01",
            story_id=story, sorted_pair=sp, canonical_outcome=y if a == sp[0] else 1 - y,
            dedup_group_id=f"hn:{author}:{sp[0]}__vs__{sp[1]}",
            author_cluster_id=f"hn:{author}", age_days=0, judgments={"quality": quality},
        ))
    return rows


class CommentBudget(unittest.TestCase):
    def setUp(self):
        self.rows = (
            comment("101", "1", ("a", "b", "a", "mixed"), ("c", "a", "tie", "tie"),
                    ("d", "a", "d", None))
            + comment("102", "2", ("b", "a", "b", "b"))
            + comment("103", "3", ("a", "c", "a", "mixed"), ("b", "d", "tie", "tie"))
            + comment("104", "4", ("a", "b", "a", "a"), author="bob")
        )

    def test_loader_allows_three_distinct_pairs_for_llm_but_not_lang(self):
        initial = self.rows[:3]
        with tempfile.TemporaryDirectory() as folder:
            def load(name, rows):
                root = Path(folder) / name
                path = root / "data" / "pairs_hn.jsonl"
                evidence = root / "evidence" / "hn_raw.jsonl"
                path.parent.mkdir(exist_ok=True, parents=True)
                evidence.parent.mkdir(exist_ok=True, parents=True)
                stamp = "2026-03-01T00:00:00Z"
                path.write_text("".join(json.dumps(dict(row, created_at=stamp, axis="quality",
                    story_title="Test", quote="example", fresh_review=True)) + "\n" for row in rows))
                evidence.write_text(json.dumps(dict(url=initial[0]["url"], story_id=1, parent_id=1,
                    item_type="comment", objectID="101", text="example", story_title="Test",
                    created_at=stamp, author="alice")) + "\n")
                with patch.object(arena, "LLM_META", {k: {"launch": "2025-01-01"} for k in IDS}):
                    return arena.load_hn_pairs(path, IDS)

            self.assertEqual(len(load("llm", initial)), 3)
            with self.assertRaisesRegex(ValueError, "more than two"):
                load("lang", initial)
            reverse = comment("101", "1", ("b", "a", "b", "b"))
            with self.assertRaisesRegex(ValueError, "repeated pair"):
                load("llm", initial + reverse)
            with self.assertRaisesRegex(ValueError, "noncanonical HN URL"):
                load("llm", [dict(initial[0], url=initial[0]["url"] + "&foo=bar")])

    def test_five_independent_authors_inside_the_ranked_group(self):
        rows = []
        for j in range(5):
            rows += comment(str(100 + j), "1", ("a", "b", "a", "a"), author=f"u{j}")
        for j in range(4):
            rows += comment(str(200 + j), "2", ("a", "c", "c", "c"), author=f"u{j}")
        # A fifth opinion about c vanishes when the sole-author leaf d is peeled.
        rows += comment("300", "3", ("c", "d", "d", "d"), author="u4")
        rows += comment("301", "4", ("a", "c", "a", "a"), author="u0")
        mask = arena.supported_field(rows, IDS, min_authors=arena.LLM_MIN_AUTHORS)
        self.assertEqual(list(mask), [True, True, False, False])
        fit = arena.serialize_bt_fit(rows, IDS, META, B=10, field=mask, llm_comment_budget=True)
        self.assertEqual(fit["h2h"]["a"]["c"]["n"], 5)
        self.assertIsNone(fit["elo_by_id"]["c"])
        self.assertEqual(fit["sample_counts"]["comments"], len(rows))

    def test_split_cap_ties_and_independent_solver(self):
        W, clusters, stats = arena.build_win_matrix(self.rows, IDS, llm_comment_budget=True)
        expected = [[0, 1.25, 2/3, 0], [.75, 0, 0, .25], [1/6, 0, 0, 0], [1/3, .25, 0, 0]]
        np.testing.assert_allclose(W, expected, atol=1e-12)
        np.testing.assert_allclose(independent_win_matrix("llm", self.rows, IDS, None), expected)
        self.assertEqual(stats["active_author_pair_votes"], 5)
        self.assertEqual(stats["total_effective_weight"], 3.6667)
        self.assertEqual(stats["raw_counts"][0, 2].tolist(), [1, 1, 0])
        self.assertAlmostEqual(clusters["hn:alice"][0, 1] + clusters["hn:alice"][1, 0], 1)
        self.assertAlmostEqual(clusters["hn:alice"][0, 2] + clusters["hn:alice"][2, 0], 5/6)
        result = arena.serialize_bt_fit(self.rows, IDS, META, B=12, llm_comment_budget=True)
        self.assertLess(scipy_difference("llm", self.rows, result, .02, None, IDS), .01)
        # Other arenas still give a full vote to each author-pair group.
        legacy, _, _ = arena.build_win_matrix(self.rows, IDS)
        self.assertEqual(legacy.sum(), 5)
        self.assertEqual(legacy[0, 1], 1.5)

    def test_quality_projects_before_splitting(self):
        quality = arena.llm_criterion(self.rows, "quality")
        W, _, stats = arena.build_win_matrix(quality, IDS, llm_comment_budget=True)
        self.assertEqual(len(quality), 4)
        self.assertEqual(stats["total_effective_weight"], 4)
        self.assertEqual(W[0, 1], 1.)
        self.assertEqual(W[1, 0], 1.)
        self.assertEqual(W[0, 2], .5)
        self.assertEqual(W[2, 0], .5)
        self.assertEqual(W[1, 3], .5)
        self.assertEqual(W[3, 1], .5)
        self.assertEqual(W[0, 3] + W[3, 0], 0.)

    def test_resampling_copies_authors_and_thread_refits_reapply_caps(self):
        W, clusters, _ = arena.build_win_matrix(self.rows, IDS, llm_comment_budget=True)
        counts, draws = arena.author_draws(clusters, 50, np.random.default_rng(7))
        self.assertTrue(np.any(counts[:, 0] == 2))
        for (alice, bob), draw in zip(counts, draws):
            np.testing.assert_allclose(draw, alice * clusters["hn:alice"] + bob * clusters["hn:bob"])
        with patch.object(arena, "fit_bt_fast", wraps=arena.fit_bt_fast) as fast:
            arena.serialize_bt_fit(self.rows, IDS, META, B=0, llm_comment_budget=True)
        # Remove story 2, including the full-weight Alice b>a. Her remaining
        # a>b row loses its previous cap reduction; Bob's row is unchanged.
        self.assertEqual(fast.call_count, 4)
        drop_second = fast.call_args_list[1].args[0]
        self.assertAlmostEqual(drop_second[0, 1], 1 + 1/3)
        self.assertEqual(drop_second[1, 0], 0)
        self.assertNotEqual(drop_second[0, 1], W[0, 1])

    def test_prediction_checks_use_weighted_targets(self):
        with patch.object(check_predictions, "reachable", return_value=True), patch.object(
            arena, "fit_bt_fast", return_value=np.array([3., 2., 1., 0.]),
        ):
            result = check_predictions.by_thread(self.rows, IDS, .02, llm_comment_budget=True)
        self.assertEqual(result["decisive_rows_scored"], 5)
        self.assertAlmostEqual(result["bradley_terry"], 21/34, places=5)
        # Without Bob, AB would be an unweighted tie. There is an independent
        # connection A-D-B, so the new, weighted B majority is scored.
        pair = check_predictions.by_pair(self.rows[:-1], IDS)
        self.assertEqual(pair["decisive"], 2)
        self.assertEqual(pair["disconnected"], 1)
