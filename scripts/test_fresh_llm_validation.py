"""Offline fixtures for the fresh 2025–26 HN corpus and its saved results."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

import build_arena as build
import llm_history as history
import verify_all as verify


def models():
    return {
        mid: dict(label=mid, short=mid, sub="Fixture Labs", launch="2024-12-31",
                  announcement=f"https://fixture.example/releases/{mid}", launch_thread=None)
        for mid in ("alpha-1", "beta-1", "cost-1", "unseen-1")
    }


def fresh(id=100, *, a="alpha-1", b="beta-1", author="alice-long", axis="quality", y=1):
    url = f"https://news.ycombinator.com/item?id={id}"
    row = dict(pair_id=f"fresh-{id}-{a}-{b}", fresh_review=True, platform="hn", url=url,
               author=author, created_at="2025-01-01T00:00:00Z", story_title="Fixture discussion",
               model_a=a, model_b=b, outcome=y, axis=axis,
               quote="A's answer was better — in this test.", notes="A synthetic test fixture.")
    raw = dict(objectID=str(id), url=url, item_type="comment", author=author, created_at=row["created_at"],
               story_title=row["story_title"], story_id=50, parent_id=60,
               text="Intro\n\nA's answer   was better —\n in this test. End.")
    return row, raw


def labels(**values):
    return dict(dict.fromkeys(history.PRIMARY_AXES), **values)


def dump(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


class ReleaseMetadata(unittest.TestCase):
    def test_nullable_launch_thread_and_prior_model_release(self):
        data = models()
        data["beta-1"].update(launch="2025-03-04", launch_thread=1234)
        data["cost-1"]["announcement"] = "https://github.com/fixture-labs/model"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "models.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(list(history.read_models(path)), ["alpha-1", "cost-1", "unseen-1", "beta-1"])
            self.assertIsNone(history.read_models(path)["alpha-1"]["launch_thread"])

    def test_rejects_invalid_release_keys_dates_ids_and_sources(self):
        base = models()["alpha-1"]
        cases = [
            {"Alpha Model": base}, {"alpha-": base}, {"tie": base}, {"mixed": base},
            *[{"alpha-1": dict(base, launch=value)} for value in ("20250201", "2025-W08-1", "2025-02-30", None)],
            *[{"alpha-1": dict(base, launch_thread=value)} for value in (0, -1, True, "0123", "１２３", 1.5)],
            *[{"alpha-1": dict(base, announcement=value)} for value in (
                "http://fixture.example/releases/model", "https://", "https:// bad.example/",
                "https://provider.example@third-party.example/", "https://news.ycombinator.com/item?id=123",
            )],
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "models.json"
            for data in cases:
                with self.subTest(data=data), self.assertRaises(ValueError):
                    path.write_text(json.dumps(data), encoding="utf-8")
                    history.read_models(path)
            path.write_text('{"alpha-1": {}, "alpha-1": {}}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate JSON field"):
                history.read_models(path)


class FreshProvenance(unittest.TestCase):
    def test_accepts_full_author_and_literal_quote_with_normalized_whitespace(self):
        row, item = fresh()
        history.validate_fresh_row(row, item, models())
        history.validate_fresh_row(dict(row, quote="A's\tanswer was better —\n\n in this test."), item, models())
        history.validate_fresh_row(dict(row, created_at="2024-12-31T19:00:00-05:00"), item, models())

    def test_rejects_bad_flags_outcome_and_source(self):
        row, item = fresh()
        for edit, needle in (
            ({"fresh_review": 1}, "freshly reviewed"), ({"quality_only": False}, "legacy"),
            ({"reviewed_family": None}, "legacy"), ({"axis": "speed_and_cost"}, "primary axis"),
            ({"outcome": True}, "invalid outcome"), ({"author": "alice"}, "full author"),
            ({"author": "ALICE-LONG"}, "full author"), ({"story_title": "Changed"}, "story title"),
            ({"story_id": "51"}, "parent/thread"), ({"created_at": "2025-01-01T00:00:01Z"}, "timestamp differs"),
            ({"created_at": "2025-01-01T00:00:00"}, "invalid timestamp"),
            ({"url": row["url"] + "&x=1"}, "noncanonical"),
            ({"url": "https://elsewhere.example/?url=" + row["url"]}, "noncanonical"),
            ({"quote": "a's answer was better — in this test."}, "literal quote"),
            ({"quote": "A's answer was better ... End."}, "literal quote"),
            ({"quote": "A's answer was better - in this test."}, "literal quote"),
            ({"quote": "..."}, "literal quote"),
        ):
            with self.subTest(edit=edit), self.assertRaisesRegex(ValueError, needle):
                history.validate_fresh_row(dict(row, **edit), item, models())
        for edit in ({"parent_id": None}, {"story_id": True}, {"item_type": "story"},
                     {"dead": True}, {"deleted": True}, {"flagged": True}, {"story_id": item["objectID"]}):
            with self.subTest(edit=edit), self.assertRaisesRegex(ValueError, "public comment"):
                history.validate_fresh_row(row, dict(item, **edit), models())
        with self.assertRaisesRegex(ValueError, "literal quote"):
            history.validate_fresh_row(dict(row, quote="[deleted]"), dict(item, text="[deleted]"), models())
        with self.assertRaisesRegex(ValueError, "missing exact"):
            history.validate_fresh_row(row, dict(item, objectID="101"), models())

    def test_explorer_uses_each_reviews_exclusive_cutoff(self):
        def group(name):
            result = dict(arena=name, title=name, window=[], entities=[], meta={})
            return build._explorer_group(result, [], {})

        with patch.object(history, "HN_STOP", history.HN_START):
            self.assertEqual(group("llm")["screenedBefore"], "2025-01-01 00:00 UTC")
            self.assertEqual(group("personal")["screenedBefore"], build.PERSONAL_STOP.strftime("%Y-%m-%d %H:%M UTC"))
            self.assertNotIn("screenedBefore", group("harness"))

    def test_utc_window_and_availability(self):
        row, item = fresh()
        for stamp, valid in (("2024-12-31T23:59:59Z", False), ("2025-01-01T00:00:00Z", True),
                             ("2026-12-20T16:45:00Z", True), ("2026-12-22T05:45:00Z", True),
                             ("2026-12-22T17:00:00Z", True), ("2026-12-24T13:59:59.999999Z", True),
                             ("2026-12-24T14:00:00Z", False), ("2026-12-24T15:00:00+01:00", False)):
            with self.subTest(stamp=stamp):
                args = (dict(row, created_at=stamp), dict(item, created_at=stamp), models())
                if valid:
                    history.validate_fresh_row(*args)
                else:
                    with self.assertRaisesRegex(ValueError, "review window"):
                        history.validate_fresh_row(*args)
        data = models()
        data[row["model_b"]]["launch"] = "2025-01-02"
        with self.assertRaisesRegex(ValueError, "before model availability"):
            history.validate_fresh_row(row, item, data)

    def test_arena_specific_axes_and_window(self):
        row, item = fresh(axis="trust", y=0)
        axes = ("preference", "capability", "polish", "trust")
        judgments = dict.fromkeys(axes)
        judgments["trust"] = row["model_b"]
        history.validate_fresh_row(row, item, models(), axes=axes)
        history.validate_primary(row, judgments, axes=axes)
        with self.assertRaisesRegex(ValueError, "primary axis"):
            history.validate_fresh_row(row, item, models())
        with self.assertRaisesRegex(ValueError, "review window"):
            history.validate_fresh_row(row, item, models(), axes=axes, stop=history.HN_START)
        with self.assertRaisesRegex(ValueError, "one explicit judgment per axis"):
            history.validate_primary(row, judgments)
        judgments["capability"] = row["model_a"]
        with self.assertRaisesRegex(ValueError, "primary axis/outcome"):
            history.validate_primary(row, judgments, axes=axes)

    def test_author_test_report_must_be_linked(self):
        row, item = fresh()
        row["report_url"] = "https://fixture.example/test"
        with self.assertRaisesRegex(ValueError, "report is not linked"):
            history.validate_fresh_row(row, item, models())
        history.validate_fresh_row(row, dict(item, story_url=row["report_url"]), models())
        history.validate_fresh_row(row, dict(item, raw_html=f'<a href="{row["report_url"]}">test</a>'), models())


class PrimaryJudgments(unittest.TestCase):
    def test_priority_mixed_null_and_reversed_outcomes(self):
        row, _ = fresh()
        a, b = row["model_a"], row["model_b"]
        cases = [
            ("preference", 0, labels(preference=b, quality=a, speed="tie", cost=a)),
            ("preference", .5, labels(preference="tie", quality=a)),
            ("quality", 1, labels(preference="mixed", quality=a, speed=b, cost=b)),
            ("speed", 0, labels(quality="mixed", speed=b, cost=a)),
            ("cost", .5, labels(cost="tie")),
        ]
        for axis, outcome, answers in cases:
            with self.subTest(axis=axis, outcome=outcome):
                history.validate_primary(dict(row, axis=axis, outcome=outcome), answers)
                with self.assertRaisesRegex(ValueError, "primary axis/outcome"):
                    history.validate_primary(dict(row, axis=axis, outcome=0 if outcome else 1), answers)
        with self.assertRaisesRegex(ValueError, "primary axis/outcome"):
            history.validate_primary(row, labels(preference=a, quality=a))
        with self.assertRaisesRegex(ValueError, "no primary vote"):
            history.validate_primary(row, labels(quality="mixed"))

    def test_all_four_explicit_answers_and_one_to_one_join(self):
        row, _ = fresh()
        answers = labels(quality=row["model_a"])
        label = dict(answers, pair_id=row["pair_id"])
        self.assertIsNotNone(verify.read_judgments([row], [label], []))
        for sidecar in ([], [label, label], [dict(label, pair_id="unknown")], [dict(label, cost="stranger")],
                        [{k: v for k, v in label.items() if k != "speed"}], [dict(label, price=None)]):
            with self.subTest(sidecar=sidecar):
                errors = []
                self.assertIsNone(verify.read_judgments([row], sidecar, errors))
                self.assertTrue(errors)


class SavedCorpus(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = self.root / "llm" / "data"
        self.evidence = self.root / "llm" / "evidence" / "hn_raw.jsonl"
        self.meta = models()
        self.ids = list(self.meta)
        for obj, changes in (
            (verify, dict(REPO_ROOT=self.root, RELEASES=self.meta,
                          ARENA_SPECS=dict(verify.ARENA_SPECS, llm={"entities": self.ids}))),
            (build, dict(REPO_ROOT=self.root, LLM_META=self.meta)),
        ):
            manager = patch.multiple(obj, **changes)
            manager.start()
            self.addCleanup(manager.stop)
        a, b, c, _ = self.ids
        first, source = fresh(a=a, b=b)
        sibling, _ = fresh(a=a, b=c, axis="cost", y=0)
        last, other = fresh(101, a=b, b=a, y=0)
        self.rows = [first, sibling, last]
        self.raw = [source, other]
        self.answers = [labels(quality=a), labels(cost=c), labels(quality=a)]

    def fixture(self):
        path = self.data / "pairs_hn.jsonl"
        judgment_path = self.data / "judgments.jsonl"
        dump(path, self.rows)
        dump(self.evidence, self.raw)
        dump(judgment_path, [dict(label, pair_id=r["pair_id"]) for r, label in zip(self.rows, self.answers)])
        parsed = build.load_hn_pairs(path, self.ids)
        build.attach_judgments(parsed, judgment_path)
        observed = build.serialize_bt_fit(parsed, self.ids, self.meta, B=0, llm_comment_budget=True)
        fits = {}
        for key in verify.JUDGMENTS:
            projected = build.llm_criterion(parsed, key)
            # The selected Quality core is ranked, empty views and the sparse
            # cost view have no ranked field in this fixture.
            field = np.array([True, True, False, False] if key == "quality" else [False] * 4)
            fit = build.serialize_bt_fit(projected, self.ids, self.meta, B=10, field=field,
                                         lam=.05 if key == "quality" else .08, llm_comment_budget=True)
            fit["sample_counts"].update(ties=0, mixed=0, unreported=len(parsed) - len(projected))
            fits[key] = fit
        result = dict(entities=self.ids, meta=self.meta, window=["2025-01-01"] * 2,
                      observed=observed, fits=fits, scenarios=build.llm_scenarios(fits["quality"]))
        build.write_llm_outputs(result)
        return result

    def audit(self):
        report = {"arenas": {}, "errors": []}
        verify.audit_arena("llm", report)
        return report

    def test_reload_without_old_counts_connectivity_or_complete_intervals(self):
        result = self.fixture()
        self.assertNotIn("quality_only", result["observed"]["sample_counts"])
        report = self.audit()
        self.assertFalse(report["arenas"]["llm"]["strongly_connected"])
        self.assertEqual(report["arenas"]["llm"]["min_contender_n"], 0)
        self.assertEqual(report["llm_judgments"]["preference"]["scipy_max_elo_diff"], 0)
        self.assertEqual(report["errors"], [])

    def test_rejects_hallucinated_score_for_unseen_release(self):
        result = self.fixture()
        fit = result["observed"]
        mid = self.ids[-1]
        next(r for r in fit["leaderboard"] if r["id"] == mid).update(elo=1500, beta=0, rank=2)
        fit["elo_by_id"][mid] = 1500
        fit["beta_by_id"][mid] = 0
        build.write_llm_outputs(result)
        self.assertTrue(any("score with no evidence" in err for err in self.audit()["errors"]))

    def test_verified_account_named_anonymous_still_has_one_author_cap(self):
        a, b = self.ids[:2]
        rows = [fresh(oid, a=a, b=b, author="anonymous")[0] for oid in (100, 101)]
        self.assertEqual(verify.independent_win_matrix("llm", rows, self.ids, None).sum(), 1)

    def test_rejects_wrong_effective_weight_even_when_elo_unchanged(self):
        result = self.fixture()
        observed, quality = result["observed"], result["fits"]["quality"]
        # All retains half of the first comment for cost and caps alpha/beta
        # at one across both of the author's comments. Quality independently
        # caps its two sole-pair comments at one, without the cost sibling.
        self.assertEqual(observed["sample_counts"]["effective_weight"], 1.5)
        self.assertEqual(quality["sample_counts"]["effective_weight"], 1)
        quality["sample_counts"]["effective_weight"] = 2
        build.write_llm_outputs(result)
        self.assertTrue(any("independent effective weight" in err for err in self.audit()["errors"]))

    def test_pair_intervals_may_be_missing_but_not_fabricated(self):
        result = self.fixture()
        fit = result["fits"]["quality"]
        a, b, c, _ = self.ids
        good = history.difference_ranges([a, b], np.array([[2, 1], [4, 2]]), 1)
        for ranges, expected in ((good, None), ({a: {b: [0, 2]}, b: {a: [0, 2]}}, "match its reverse"),
                                 ({a: {c: [0, 2]}, c: {a: [-2, 0]}}, "unsupported")):
            with self.subTest(ranges=ranges):
                fit["difference_ranges"] = ranges
                build.write_llm_outputs(result)
                errors = self.audit()["errors"]
                if expected is None:
                    self.assertEqual(errors, [])
                else:
                    self.assertTrue(any(expected in err for err in errors), errors)

    def test_three_distinct_pairs_on_one_fresh_comment(self):
        _, b, c, _ = self.ids
        sibling, _ = fresh(a=b, b=c, axis="cost", y=0)
        self.rows.append(sibling)
        self.answers.append(labels(cost=c))
        self.fixture()
        report = self.audit()
        self.assertEqual(report["arenas"]["llm"]["max_pairs_per_url"], 3)
        self.assertEqual(report["errors"], [])

    def test_duplicate_hn_items_pair_ids_and_unordered_pairs(self):
        other = copy.deepcopy(self.rows[0])
        other.update(model_a=other["model_b"], model_b=other["model_a"], outcome=0, pair_id="different")
        cases = [
            ([*self.rows, other], self.raw, "repeated unordered pair"),
            ([self.rows[0], dict(self.rows[1], pair_id=self.rows[0]["pair_id"])], self.raw, "duplicate pair_id"),
            (self.rows, [*self.raw, self.raw[0]], "duplicate archived HN IDs"),
        ]
        for pairs, raw, needle in cases:
            with self.subTest(needle=needle):
                dump(self.data / "pairs_hn.jsonl", pairs)
                dump(self.evidence, raw)
                self.assertTrue(any(needle in err for err in self.audit()["errors"]))


if __name__ == "__main__":
    unittest.main()
