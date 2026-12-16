"""Regression tests for direct reports, including the absence of a verdict."""
import json
from pathlib import Path
import tempfile
import unittest

import decision


class DecisionReports(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        (self.path / "data").mkdir()
        (self.path / "evidence").mkdir()
        self.models = {k: {"label": k.upper(), "short": k} for k in "abc"}
        self.models["c"]["baseline"] = True
        (self.path / "data/models.json").write_text(json.dumps(self.models))
        self.source = dict(objectID="1", url="https://news.ycombinator.com/item?id=1",
                           item_type="comment", author="alice", story_id=10, story_title="A test",
                           text="A is faster, B is cheaper.", created_at_i=0, created_at="1970-01-01T00:00:00Z")
        self.row = dict(item=1, model="b", opponent="a", judgments={"speed": "a", "cost": "b"},
                        quote=self.source["text"], task="Routing", note="Same input.")

    def build(self, rows, sources=None):
        for path, records in [("data/reports_hn.jsonl", rows), ("evidence/hn_raw.jsonl", sources or [self.source])]:
            (self.path / path).write_text("".join(json.dumps(r) + "\n" for r in records))
        return decision.build(self.path)["views"]

    def test_all_counts_a_pair_once_and_does_not_merge_baselines(self):
        views = self.build([self.row, dict(self.row, opponent="c", judgments={"quality": "tie"})])
        self.assertEqual(views["all"]["comments"], 1)
        self.assertEqual(views["all"]["comparisons"], 2)
        self.assertEqual(len(views["all"]["models"]), 2)
        pair, = views["direct"]["matchups"]
        self.assertEqual((pair["a"], pair["b"]), ("a", "b"))
        self.assertEqual(pair["tallies"], {"speed": [1,0,0], "cost": [0,1,0], "quality": [0,0,0], "choice": [0,0,0]})
        self.assertEqual(views["baseline"]["matchups"][0]["tallies"]["quality"], [0,0,1])

    def test_unscored_pair_is_never_a_tie(self):
        views = self.build([dict(self.row, judgments={}), dict(self.row, opponent="c", judgments={"cost": "b"})])
        self.assertEqual(views["notes"]["comments"], 1)
        self.assertEqual(views["all"]["comparisons"], 1)
        self.assertFalse(views["direct"]["matchups"])

    def test_invalid_judgment_source_and_duplicate(self):
        baseline = dict(self.row, opponent="c", judgments={"quality": "b"})
        for changes in [dict(model="c"), dict(opponent="b"), dict(opponent=None),
                        dict(judgments={"quality": "c"}), dict(judgments={"accuracy": "b"}),
                        dict(quote="never written"), dict(item=2)]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.build([dict(self.row, **changes), baseline])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.build([self.row, dict(self.row, model="a", opponent="b")])
        again = dict(self.source, objectID="2", url="https://news.ycombinator.com/item?id=2", author="ALICE")
        with self.assertRaisesRegex(ValueError, "Repeated decision vote"):
            self.build([self.row, dict(self.row, item=2), baseline], [self.source, again])
