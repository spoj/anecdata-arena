"""Regression cases for the ranking and evidence rules.

Run with python -m unittest discover -s scripts in the build environment.
"""

import json
import tempfile
import unittest
from datetime import date, timedelta
from unittest.mock import patch
from pathlib import Path

import numpy as np

import build_arena as arena
import check_predictions


def record(pid, a="a", b="b", author="alice", story="1", winner="a"):
    pair = sorted((a, b))
    return dict(
        pair_id=pid, model_a=a, model_b=b, sorted_pair=pair, fresh_review=True, axis="quality",
        outcome=float(winner == a), canonical_outcome=float(winner == pair[0]),
        age_days=0, url=f"https://news.ycombinator.com/item?id={pid}",
        story_id=story, author_cluster_id=author, dedup_group_id=f"{author}:{pair}",
    )


def answers(pid, **changes):
    return dict({"pair_id": pid, "quality": "a", "speed": None, "cost": "b", "preference": "b"}, **changes)


def fit(rows, entities=("a", "b")):
    return arena.serialize_bt_fit(rows, list(entities), {e: {"label": e} for e in entities}, B=150)


class Judgments(unittest.TestCase):
    def attach(self, rows, labels):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "judgments.jsonl"
            path.write_text("".join(json.dumps(row) + "\n" for row in labels))
            arena.attach_judgments(rows, path)

    def test_invalid_sidecars(self):
        partial = answers("1")
        del partial["cost"]
        for labels in (
            [], [answers("1"), answers("1")], [answers("2")], [partial],
            [answers("1", quality="c")], [answers("1", preference=0)],
            [answers("1", overall="a")],
        ):
            with self.subTest(labels=labels), self.assertRaises(ValueError):
                self.attach([record("1")], labels)

    def test_orientation_missing_ties_and_independent_caps(self):
        rows = [dict(record("1", "b", "a", winner="b"), axis="preference"),
                dict(record("2"), outcome=.5, canonical_outcome=.5)]
        self.attach(rows, [
            answers("2", quality="tie", speed="mixed", preference=None),
            answers("1"),
        ])
        quality = arena.llm_criterion(rows, "quality")
        self.assertEqual([r["outcome"] for r in quality], [0., .5])
        self.assertEqual([r["canonical_outcome"] for r in quality], [1., .5])
        self.assertEqual(fit(quality)["h2h"]["a"]["b"]["emp"], .75)
        for key in ("cost", "preference"):
            subset = fit(arena.llm_criterion(rows, key))
            self.assertEqual(subset["sample_counts"]["net_votes"], 1)
            self.assertEqual(subset["h2h"]["a"]["b"]["emp"], 0.)
        self.assertEqual(arena.llm_criterion(rows, "speed"), [])
        self.assertEqual(fit(rows)["h2h"]["a"]["b"]["emp"], .25)

    def test_never_carry_legacy_votes_into_the_rebuild(self):
        label = answers("1", cost=None, preference=None)
        for flag in ("quality_only", "reviewed_family", "reviewed_backfill"):
            with self.subTest(flag=flag), self.assertRaises(ValueError):
                self.attach([dict(record("1"), **{flag: True})], [label])
        with self.assertRaises(ValueError):
            self.attach([dict(record("1"), fresh_review=False)], [label])
        self.attach([record("1")], [label])

    def test_explicit_choice_is_primary_without_overwriting_quality(self):
        row = dict(record("1", winner="b"), axis="preference")
        self.attach([row], [answers("1")])
        self.assertEqual(arena.llm_criterion([row], "quality")[0]["outcome"], 1.)
        self.assertEqual(arena.llm_criterion([row], "preference")[0]["outcome"], 0.)
        with self.assertRaises(ValueError):
            self.attach([record("1")], [answers("1")])

    def test_scenario_depends_only_on_the_assumed_proxy(self):
        models = ["model-a", "model-b"]
        self.enterContext(patch.object(arena, "LLM_META", {
            models[0]: dict(output_usd_per_1k_equivalent=.01, seconds_per_1k_equivalent=10.),
            models[1]: dict(output_usd_per_1k_equivalent=.05, seconds_per_1k_equivalent=3.),
        }))
        fixture = {"elo_by_id": dict.fromkeys(models, 1500)}
        result = arena.llm_scenarios(fixture)
        for key, metric in (("price", "output_usd_per_1k_equivalent"), ("wait", "seconds_per_1k_equivalent")):
            a, b = models
            scores = result["scores"][key]
            ratio = arena.LLM_META[b][metric] / arena.LLM_META[a][metric]
            self.assertAlmostEqual(scores[a] - scores[b], 50 * np.log2(ratio), delta=.011)
            self.assertAlmostEqual(scores[a] + scores[b], 3000, delta=.011)
        self.assertEqual(fixture["elo_by_id"], dict.fromkeys(models, 1500))


class RankStability(unittest.TestCase):
    def test_sparse_questions_keep_direct_evidence_outside_the_ranked_group(self):
        rows = [
            record("1"), record("2", author="bob", story="2"),
            record("3", "b", "c", author="bob", winner="c"),
            record("4", "c", "d", author="dan", winner="d"),
            record("5", "c", "d", author="dan", winner="d"),
            record("6", "e", "f", winner="f"), record("7", "e", "f", author="bob", winner="e"),
        ]
        ids = list("abcdefg")
        field = arena.supported_field(rows, ids)
        # d has one author despite two comments. Removing d leaves c with
        # one author too. The two equally sized components cannot share ranks.
        self.assertEqual(field.tolist(), [True, True, False, False, False, False, False])
        self.assertTrue(np.array_equal(field, arena.supported_field(rows[::-1], ids)))
        result = arena.serialize_bt_fit(rows, ids, {e: {"label": e} for e in ids}, field=field, B=100)
        by_id = {r["id"]: r for r in result["leaderboard"]}
        self.assertEqual(result["h2h"]["c"]["d"]["n"], 2)
        self.assertIsNone(result["h2h"]["c"]["d"]["bt"])
        self.assertEqual(result["sample_counts"]["raw_quotes"], 7)
        self.assertEqual(result["thread_fits"], 2)
        self.assertTrue(by_id["d"]["observed"])
        self.assertFalse(by_id["g"]["observed"])
        for e in "cdefg":
            for key in ("rank", "elo", "rank_high", "prob_rank_1", "thread_rank_low"):
                self.assertIsNone(by_id[e][key])
        self.assertTrue(0 < result["bootstrap_kept"] < result["bootstrap_B"])
        self.assertEqual(sum(by_id[e]["prob_rank_1"] for e in "ab"), 1)

    def test_absences_and_disconnected_components_are_unranked(self):
        for rows, universe, n in [
            ([], "abc", 0),
            ([record("1")], "abc", 2),
            ([record("1"), record("2", "c", "d", winner="c")], "abcd", 0),
        ]:
            result = fit(rows, universe)
            ranked = [r for r in result["leaderboard"] if r["rank"]]
            self.assertEqual(len(ranked), n)
            for row in result["leaderboard"]:
                if not row["rank"]:
                    for key in ("elo", "prob_rank_1", "rank_low", "rank_high"):
                        self.assertIsNone(row[key])
                    self.assertIsNone(result["elo_by_id"][row["id"]])
            if n:
                self.assertEqual(sum(r["prob_rank_1"] for r in ranked), 1)
            else:
                self.assertEqual(result["bootstrap_kept"], 0)

    def test_draws_keep_a_comparable_field(self):
        rows = [record("1"), record("2", "b", "c", author="bob", winner="b")]
        result = fit(rows, "abc")
        self.assertGreater(result["bootstrap_kept"], 0)
        self.assertLess(result["bootstrap_kept"], result["bootstrap_B"])
        self.assertEqual(result["leaderboard"][0]["prob_rank_1"], 1)
        self.assertEqual(result["thread_fits"], 0)
        self.assertIsNone(result["leaderboard"][0]["rank_without_largest_thread"])
        self.assertEqual(result, fit(rows, "abc"))

    def test_removing_a_thread_reweights_the_surviving_author(self):
        rows = [
            record("1"), record("2", story="2", winner="b"),
            record("3", author="bob"), record("4", author="carol", story="2"),
            record("5", author="dan"),
        ]
        result = fit(rows)
        a = result["leaderboard"][0]
        self.assertEqual(result["sample_counts"]["net_votes"], 4)
        self.assertEqual(a["largest_thread_n"], 3)
        # After removing story 1 Alice's remaining vote has full weight.
        # Carol and Alice now split the pair, so both share first.
        self.assertEqual([r["rank_without_largest_thread"] for r in result["leaderboard"]], [1, 1])
        self.assertEqual(result["thread_fits"], 2)


class PredictionChecks(unittest.TestCase):
    def test_holdout_removes_the_entire_author_and_discards_disconnected_pairs(self):
        rows = [
            record("1", story="1"),
            record("2", story="2"),
            record("3", "b", "c", author="bob", story="3", winner="b"),
        ]
        report = check_predictions.by_thread(rows, list("abc"), .02)
        self.assertEqual(report["decisive_rows_scored"], 0)
        self.assertEqual(report["disconnected_rows_skipped"], 3)
        self.assertIsNone(report["bradley_terry"])

    def test_indirect_predictions_use_shared_opponents(self):
        rows = [
            record("1"),
            record("2", "b", "c", author="bob", story="2", winner="b"),
            record("3", "a", "c", author="carol", story="3", winner="a"),
        ]
        report = check_predictions.by_pair(rows, list("abc"))
        self.assertEqual(report["decisive"], 3)
        self.assertEqual(report["disconnected"], 0)
        self.assertEqual(report["correct"], 1)


class HistoryTests(unittest.TestCase):
    def test_report_must_match_a_source_link(self):
        item = {
            "story_url": "https://example.org/story",
            "raw_html": 'See <a href="https:&#x2F;&#x2F;example.org/test?a=1&amp;b=2">https://other.org/</a>',
        }
        linked = arena.llm_history.report_in_source
        self.assertTrue(linked(item["story_url"], item))
        self.assertTrue(linked("https://example.org/test?a=1&b=2", item))
        for url in ("https://other.org/", "https://example.org/test", "https://example.org/story/extra"):
            self.assertFalse(linked(url, item))
        self.assertFalse(linked("javascript:alert(1)", {"raw_html": '<a href="javascript:alert(1)">test</a>'}))
        self.assertFalse(linked("https://example.org/", {}))

    def test_release_boundaries_and_winner_direction(self):
        start = date(2025, 1, 1)
        for i, days in enumerate(((0,), (1, 29), (30, 89), (90, 179), (180, 364), (365, 900))):
            for gap in days:
                for older, newer in (("a", "b"), ("b", "a")):
                    with self.subTest(gap=gap, older=older):
                        meta = {older: {"launch": str(start)}, newer: {"launch": str(start + timedelta(days=gap))}}
                        rows = [record("1", winner=newer), record("2", winner=newer), record("3", winner=older),
                                dict(record("4"), canonical_outcome=.5)]
                        bands = arena.llm_history.release_gaps(meta, rows)
                        self.assertEqual(sum(b["possible"] for b in bands), 1)
                        band = bands[i]
                        self.assertEqual((band["possible"], band["observed"], band["comparisons"]), (1, 1, 4))
                        self.assertEqual((band["newer"], band["older"], band["ties"]),
                                         (2, 1, 1) if gap else (0, 0, 1))
                        self.assertEqual(arena.llm_history.release_gaps(meta, [])[i]["observed"], 0)

    def test_gap_intervals_use_paired_draws(self):
        draws = np.array([[1, 4, -5], [-9, -6, 15], [8, 11, -19]])
        result = arena.llm_history.difference_ranges(["a", "b", "c"], draws, 10)
        self.assertEqual(result["a"]["b"], [30, 30])
        self.assertEqual(result["b"]["a"], [-30, -30])
        self.assertNotIn("a", result["a"])
        self.assertEqual(arena.llm_history.difference_ranges(["a", "b"], [], 1), {})


if __name__ == "__main__":
    unittest.main()
