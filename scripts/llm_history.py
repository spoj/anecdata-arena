"""Read the extra quality judgments and describe direct coverage by release gap."""
from collections import Counter, defaultdict
from datetime import date, datetime
from itertools import combinations
import json
from pathlib import Path
import re

import numpy as np


def load_history(folder: Path, current, recent_meta, normalize_author):
    """Validate each source once. Recent quality labels are joined by the caller."""
    meta = json.loads((folder / "models.json").read_text(encoding="utf-8"))
    for mid, model in recent_meta.items():
        if mid not in meta or any(meta[mid][key] != model[key] for key in ("launch", "label")):
            raise ValueError(f"Inconsistent history metadata for {mid}")
    for mid, m in meta.items():
        if (not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", mid) or not m["label"].strip()
                or not str(m["launch_thread"]).isdigit() or not m["announcement"].startswith("https://")):
            raise ValueError(f"Invalid history model or release source for {mid}")
        date.fromisoformat(m["launch"])

    def read(name):
        with (folder / name).open(encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    evidence = read("evidence.jsonl")
    src = {s["id"]: s for s in evidence}
    if len(src) != len(evidence):
        raise ValueError("Duplicate history comment ID")
    counts = Counter(r["url"] for r in current)
    seen = {(r["url"], *r["sorted_pair"]) for r in current}
    used = set()
    rows = []
    for p in read("comparisons.jsonl"):
        item = src[p["comment_id"]]
        oid = item["id"]
        url = f"https://news.ycombinator.com/item?id={oid}"
        a, b, winner = p["model_a"], p["model_b"], p["winner"]
        counts[url] += 1
        if (a >= b or a not in meta or b not in meta or winner not in (a, b, "tie")
                or (a in recent_meta and b in recent_meta)):
            raise ValueError(f"Invalid historical pair on HN {oid}")
        if counts[url] > 2 or (url, a, b) in seen:
            raise ValueError(f"Repeated pair or more than two comparisons on HN {oid}")
        seen.add((url, a, b))
        used.add(oid)
        floor = max("2025-01-01", meta[a]["launch"], meta[b]["launch"])
        day = datetime.fromisoformat(item["created_at"].replace("Z", "+00:00")).date()
        if (not item["author"] or not item["story_title"] or not item["story_id"]
                or day.isoformat() < floor or not p["note"].strip()):
            raise ValueError(f"Missing source or invalid date on HN {oid}")
        text = " ".join(item["text"].split())
        for bit in p["quote"].split(" ... "):
            if not bit.strip() or bit not in text:
                raise ValueError(f"Unmatched excerpt on HN {oid}")
            text = text.split(bit, 1)[1]
        outcome = .5 if winner == "tie" else float(winner == a)
        author = "hn:" + normalize_author(item["author"], url)
        rows.append(dict(
            model_a=a, model_b=b, sorted_pair=[a, b], outcome=outcome, canonical_outcome=outcome,
            author_cluster_id=author, dedup_group_id=f"{author}:{a}__vs__{b}",
            author=item["author"], created_at=item["created_at"], age_days=0, url=url,
            story_title=item["story_title"], story_id=str(item["story_id"]),
            quote=p["quote"], note=p["note"],
        ))
    if used != src.keys():
        raise ValueError("Unused historical comment")
    return meta, rows, src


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
