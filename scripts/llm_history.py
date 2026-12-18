"""Describe the release dates and score gaps of a single LLM ranking."""
from collections import defaultdict
from datetime import date
from html.parser import HTMLParser
from itertools import combinations
import json
from pathlib import Path
import re

import numpy as np


def read_models(path: Path) -> dict:
    models = json.loads(path.read_text(encoding="utf-8"))
    for mid, m in models.items():
        if (not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", mid) or not m["label"].strip()
                or not str(m["launch_thread"]).isdigit() or not m["announcement"].startswith("https://")):
            raise ValueError(f"Invalid model or release source for {mid}")
        date.fromisoformat(m["launch"])
    return dict(sorted(models.items(), key=lambda item: (item[1]["launch"], item[0])))


class _CommentLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = set()

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.urls.add(dict(attrs).get("href"))


def report_in_source(url, item):
    """A test author can submit their report or link it in their own comment."""
    if not url.startswith("https://"):
        return False
    if url == item.get("story_url"):
        return True
    links = _CommentLinks()
    links.feed(item.get("raw_html") or "")
    links.close()
    return url in links.urls


def expanded(row):
    return any(row.get(key) for key in ("quality_only", "reviewed_backfill", "reviewed_family"))


def validate_backfill(row, item, models):
    """Check dates, sources and literal excerpts for expanded release coverage."""
    a, b = row["model_a"], row["model_b"]
    day = date.fromisoformat(row["created_at"][:10])
    floor = max("2025-01-01", models[a]["launch"], models[b]["launch"])
    if (not row["author"] or not row["story_title"] or day.isoformat() < floor
            or not row["notes"].strip() or row["author"] != item["author"]
            or row["created_at"] != item["created_at"] or row["story_title"] != item["story_title"]):
        raise ValueError(f"Missing or inconsistent historical source on {row['pair_id']}")
    text = " ".join(item["text"].split())
    for bit in row["quote"].split(" ... "):
        if not bit.strip() or bit not in text:
            raise ValueError(f"Unmatched historical excerpt on {row['pair_id']}")
        text = text.split(bit, 1)[1]


def release_gaps(meta, rows):
    """Count raw comparisons, distinct matchups and the possible pairs in each bin."""
    dates = {k: date.fromisoformat(v["launch"]) for k, v in meta.items()}
    groups = defaultdict(list)
    for r in rows:
        groups[tuple(r["sorted_pair"])].append(r)
    bands = [
        (0, 0, "Same day"), (1, 29, "1–29 days"), (30, 89, "30–89 days"),
        (90, 179, "90–179 days"), (180, 364, "180–364 days"), (365, None, "365+ days"),
    ]
    result = [dict(start=lo, end=hi, label=label, possible=0, observed=0, comparisons=0,
                   newer=0, older=0, ties=0) for lo, hi, label in bands]
    for a, b in combinations(sorted(dates), 2):
        gap = abs((dates[a] - dates[b]).days)
        band = next(d for d in result if d["end"] is None or gap <= d["end"])
        band["possible"] += 1
        direct = groups.get((a, b), [])
        band["observed"] += int(bool(direct))
        band["comparisons"] += len(direct)
        for r in direct:
            if r["canonical_outcome"] == .5:
                band["ties"] += 1
            elif gap:
                a_won = r["canonical_outcome"] == 1
                band["newer" if (dates[a] > dates[b]) == a_won else "older"] += 1
    return result


def difference_ranges(entities, draws, scale):
    """Use the two scores from each *same* author draw, preserving their covariance."""
    if not len(draws):
        return {}
    intervals = {}
    for j, base in enumerate(entities):
        diff = scale * (draws - draws[:, [j]])
        lo, hi = np.percentile(diff, [2.5, 97.5], axis=0)
        intervals[base] = {
            mid: [round(float(lo[i])), round(float(hi[i]))]
            for i, mid in enumerate(entities) if i != j
        }
    return intervals
