"""Fresh personal-agent source/judgment joins and per-view fits."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

import build_arena as arena
import check_predictions
import verify_all


def dump(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


class PersonalArena(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = self.root / "personal" / "data"
        self.archive = self.root / "personal" / "evidence" / "hn_raw.jsonl"
        metadata = {
            k: dict(label=k, short=k, deployment="managed" if k in "abc" else "self_hosted", launch="2026-01-01")
            for k in "abcdefgh"
        }
        patches = patch.multiple(arena, REPO_ROOT=self.root, PERSONAL_META=metadata, PERSONAL_MODELS=list(metadata),
                                 PERSONAL_MANAGED=list("abc"), PERSONAL_SELF_HOSTED=list("defgh"))
        patches.start()
        self.addCleanup(patches.stop)
        self.pairs, self.items, self.answers = [], {}, []

    def add(self, oid, a, b, axis, y, *, author="Alice", stamp="2026-12-22T16:59:59Z", **answers):
        url = f"https://news.ycombinator.com/item?id={oid}"
        pid = f"hn_{oid}_{a}_{b}"
        row = dict(pair_id=pid, fresh_review=True, context="b", platform="hn", url=url,
                   author=author, created_at=stamp, story_title="Fixture thread",
                   model_a=a, model_b=b, outcome=y, axis=axis, quote="These are my tests.")
        source = dict(url=url, objectID=str(oid), parent_id=oid + 100, story_id=oid + 100, item_type="comment",
                      author=author, created_at=stamp, story_title=row["story_title"],
                      text="I used both. These are my tests. My choice is a separate question.")
        self.pairs.append(row)
        self.items[url] = source
        self.answers.append(dict(dict.fromkeys(arena.PERSONAL_PRIMARY_AXES), pair_id=pid, **answers))

    def flush(self):
        dump(self.data / "pairs_hn.jsonl", self.pairs)
        dump(self.data / "judgments.jsonl", self.answers)
        dump(self.archive, self.items.values())

    def test_exact_join_fresh_source_and_precedence(self):
        self.add(1, "b", "a", "preference", 0, preference="a", capability="b", polish="tie", trust="mixed")
        self.flush()
        row, = arena.load_personal_rows()
        self.assertEqual(row["canonical_outcome"], 1.)
        self.assertEqual(row["judgments"], dict(preference="a", capability="b", polish="tie", trust="mixed"))
        capability, = arena.criterion_rows([row], "capability")
        self.assertEqual((capability["outcome"], capability["canonical_outcome"]), (1., 0.))
        self.assertFalse(arena.criterion_rows([row], "trust"))
        self.assertEqual(arena.criterion_rows([row], "polish")[0]["outcome"], .5)

        originals = self.answers.copy()
        label, = originals
        for answers, error in (([], "Missing judgments"), ([label, label], "duplicate or unknown"),
                               ([dict(label, pair_id="other")], "duplicate or unknown"),
                               ([dict(label, preference="mixed")], "primary axis/outcome"),
                               ([dict(label, trust="unknown-agent")], "invalid judgment"),
                               ([dict(label, speed=None)], "expected"),
                               ([{k: v for k, v in label.items() if k != "trust"}], "expected")):
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                self.answers = answers
                self.flush()
                arena.load_personal_rows()
        self.answers = originals
        pair, = self.pairs
        for changed, error in ((dict(pair, quote="A fabricated quote"), "literal quote"),
                               (dict(pair, fresh_review=False), "freshly reviewed"),
                               (dict(pair, author="alice"), "full author"),
                               (dict(pair, axis="quality"), "primary axis")):
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                self.pairs = [changed]
                self.flush()
                arena.load_personal_rows()
        self.pairs = [pair, dict(pair, model_a="a", model_b="b", pair_id="other", outcome=1)]
        self.flush()
        with self.assertRaisesRegex(ValueError, "repeated pair"):
            arena.load_personal_rows()
        self.pairs = [pair, dict(pair, model_a="c")]
        self.flush()
        with self.assertRaisesRegex(ValueError, "duplicate pair ID"):
            arena.load_personal_rows()

    def test_review_cutoff_exclusive(self):
        self.add(1, "a", "b", "trust", 0, trust="b", stamp=arena.PERSONAL_T_REF_ISO)
        self.flush()
        with self.assertRaisesRegex(ValueError, "review window"):
            arena.load_personal_rows()

    def budget_fixture(self):
        self.add(1, "b", "a", "preference", 0, preference="a", capability="b", trust="mixed")
        self.add(1, "a", "d", "capability", .5, capability="tie")
        self.add(1, "b", "d", "trust", 0, trust="d")
        self.add(2, "a", "b", "preference", 0, preference="b", stamp="2026-09-23T17:00:00Z")
        self.add(3, "a", "b", "capability", 0, capability="b")
        self.add(4, "a", "b", "capability", 1, capability="a", author="alice")
        self.flush()
        return arena.load_personal_rows()

    def test_projection_then_shares_then_decay_then_cap(self):
        rows = self.budget_fixture()
        ids = list("abd")
        full, _, stats = arena.build_win_matrix(rows, ids, personal_comment_budget=True)
        np.testing.assert_allclose(full, [[0, 8/7, 1/6], [6/7, 0, 0], [1/6, 1/3, 0]])
        self.assertEqual(stats["active_unique_authors"], 2)  # exact verified casing
        self.assertEqual(stats["raw_counts"][0, 1].tolist(), [2, 0, 2])
        recent, _, _ = arena.build_win_matrix(rows, ids, 90, personal_comment_budget=True)
        np.testing.assert_allclose(recent, [[0, 13/11, 1/6], [9/11, 0, 0], [1/6, 1/3, 0]])
        self.assertEqual(rows[3]["age_days"], 90.)
        capability = arena.criterion_rows(rows, "capability")
        projected, _, _ = arena.build_win_matrix(capability, ids, personal_comment_budget=True)
        np.testing.assert_allclose(projected, [[0, 1, .25], [1, 0, 0], [.25, 0, 0]])
        result, _ = arena.run_personal_arena(B=0)
        managed = result["fits"]["managed_all_inf"]
        # The managed-only comment has one eligible pair, not three.
        self.assertEqual(managed["h2h"]["a"]["b"]["emp"], .6667)
        self.assertEqual(result["fits"]["all_trust_inf"]["sample_counts"]["mixed"], 1)
        with self.assertRaisesRegex(ValueError, "do not use time decay"):
            arena.build_win_matrix(rows, ids, 90, llm_comment_budget=True)

    def test_audit_recomputes_sparse_views_and_sensitivity(self):
        self.budget_fixture()
        result, _ = arena.run_personal_arena(B=0)
        with patch.multiple(verify_all, REPO_ROOT=self.root, AGENTS=arena.PERSONAL_META):
            errors, report = [], {}
            verify_all.audit_personal(self.pairs, result, errors, report)
            self.assertEqual(errors, [])
            self.assertEqual(len(report["personal_judgments"]), 30)
            result["fits"]["managed_capability_90"]["sample_counts"]["effective_weight"] = 10
            result["fits"]["all_trust_inf"]["sample_counts"]["mixed"] = 0
            verify_all.audit_personal(self.pairs, result, errors, report)
            self.assertTrue(any("managed_capability_90" in e and "weight" in e for e in errors))
            self.assertTrue(any("all_trust_inf" in e and "counts" in e for e in errors))

    def test_prediction_uses_capped_test_targets_and_excludes_exact_authors(self):
        rows = self.budget_fixture()
        for half_life, expected in ((None, 24/49), (90, 39/77)):
            with self.subTest(half_life=half_life), patch.object(check_predictions, "reachable", return_value=True), \
                    patch.object(arena, "fit_bt_fast", return_value=np.array([3., 2., 1.])) as fast:
                result = check_predictions.by_thread(rows, list("abd"), .02, half_life, personal_comment_budget=True)
            self.assertEqual(result["decisive_rows_scored"], 5)
            self.assertAlmostEqual(result["bradley_terry"], expected, places=5)
            # Withhold story 1 and every other comment by Alice (not alice).
            train, _ = fast.call_args_list[0].args
            np.testing.assert_array_equal(train, [[0, 1, 0], [0, 0, 0], [0, 0, 0]])

    def test_per_view_core_keeps_thin_evidence_and_handles_empty_views(self):
        for i in range(5):
            self.add(10 + i, "a", "b", "preference", 1, author=f"u{i}", preference="a", capability="b")
            self.add(20 + i, "e", "f", "trust", 1, author=f"u{i}", trust="e")
        for i in range(4):
            self.add(30 + i, "a", "c", "preference", 0, author=f"u{i}", preference="c")
        self.add(40, "c", "d", "preference", 0, author="u4", preference="d")
        self.flush()
        result, rows = arena.run_personal_arena(B=7)
        fits = result["fits"]
        observed = fits["all_all_inf"]
        self.assertEqual({k for k, v in observed["elo_by_id"].items() if v is not None}, {"a", "b"})
        self.assertEqual(observed["h2h"]["a"]["c"]["l"], 4)
        self.assertIsNone(observed["h2h"]["a"]["c"]["bt"])
        self.assertGreater(observed["elo_by_id"]["a"], observed["elo_by_id"]["b"])
        ranges = observed["difference_ranges"]
        self.assertEqual(set(ranges), {"a", "b"})
        self.assertEqual(ranges["a"]["b"], [-x for x in reversed(ranges["b"]["a"])])
        self.assertEqual(fits["all_polish_inf"]["difference_ranges"], {})
        # Unranked c's wins still enter the fit.
        ab_rows = [r for r in rows if r["sorted_pair"] == ["a", "b"]]
        standalone = arena.serialize_bt_fit(ab_rows, ["a", "b"], arena.PERSONAL_META,
                                            B=0, personal_comment_budget=True)
        self.assertLess(observed["elo_by_id"]["a"], standalone["elo_by_id"]["a"])
        projected = fits["all_capability_inf"]
        self.assertGreater(projected["elo_by_id"]["b"], projected["elo_by_id"]["a"])
        self.assertIsNotNone(fits["self_hosted_trust_90"]["elo_by_id"]["e"])
        self.assertIsNone(fits["managed_trust_inf"]["elo_by_id"]["a"])
        self.assertFalse(fits["all_polish_inf"]["diagnostics"]["connected"])
        self.assertEqual(fits["all_polish_inf"]["bootstrap_kept"], 0)
        self.assertEqual(fits["all_polish_inf"]["thread_fits"], 0)
        self.assertEqual(len(fits), 30)
        with patch.object(arena, "PERSONAL_MANAGED", []):
            result, _ = arena.run_personal_arena(B=1)
        self.assertEqual(result["fits"]["managed_all_inf"]["leaderboard"], [])
        self.assertIsNone(result["fits"]["managed_all_inf"]["diagnostics"]["unpenalized_grad_inf"])
        arena._safe_json(result)

    def test_unranked_judgments_and_full_source_in_explorer(self):
        rows = self.budget_fixture()
        # The last pair's excerpt can be the whole comment without hiding
        # context for the other, shorter excerpts from that same comment.
        self.pairs[2]["quote"] = self.items[rows[0]["url"]]["text"]
        self.flush()
        result, rows = arena.run_personal_arena(B=0)
        group = arena._explorer_group(result, rows, {
            key: result["fits"][f"all_{key}_inf"] for key in ("all", *arena.PERSONAL_CRITERIA)
        })
        self.assertEqual(set(group["views"]), {"all", "capability", "preference", "polish", "trust"})
        self.assertTrue(all(r["elo_se_fisher"] is None for r in group["views"]["all"]["leaderboard"]))
        self.assertEqual(group["pairs"][0]["judgments"]["trust"], "mixed")
        self.assertIsNone(group["pairs"][0]["judgments"]["polish"])
        self.assertEqual(group["pairs"][1]["judgments"]["capability"], "tie")
        context = arena._explorer_context("personal", rows)
        self.assertEqual(context[rows[0]["url"]], self.items[rows[0]["url"]]["text"])
