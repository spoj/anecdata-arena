"""LLM release metadata, fresh HN evidence rules and release-gap summaries."""
from collections import defaultdict
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from itertools import combinations
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

import numpy as np


HN_START = datetime(2025, 1, 1, tzinfo=timezone.utc)
HN_STOP = datetime(2026, 12, 22, 17, 0, tzinfo=timezone.utc)
PRIMARY_AXES = ("preference", "quality", "speed", "cost")
LEGACY_FLAGS = {"quality_only", "reviewed_backfill", "reviewed_family"}
HN_ITEM_URL = re.compile(r"https://news\.ycombinator\.com/item\?id=([1-9][0-9]*)")
_NOT_VISIBLE = {"[deleted]", "[dead]", "[flagged]", "[delayed]", "[removed]"}


def hn_id(value):
    """Return the canonical spelling of a positive HN item ID, if valid."""
    if type(value) in (int, str) and re.fullmatch(r"[1-9][0-9]*", str(value)):
        return str(value)
    return None


def comment_id(url):
    match = HN_ITEM_URL.fullmatch(url) if isinstance(url, str) else None
    return match[1] if match else None


def _https_host(url):
    if not isinstance(url, str) or re.search(r"[\s\\\x00-\x1f\x7f]", url):
        return None
    try:
        parsed = urlsplit(url)
        if parsed.port not in (None, 443):
            return None
        host = parsed.hostname
    except ValueError:
        return None
    if (parsed.scheme != "https" or parsed.username is not None or not host
            or not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", host)):
        return None
    return host


def unique_json_object(fields):
    result = {}
    for key, value in fields:
        if key in result:
            raise ValueError(f"Duplicate JSON field {key!r}")
        result[key] = value
    return result


def read_models(path: Path) -> dict:
    """Validate release metadata syntax; first-party ownership is reviewed at intake."""
    models = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_json_object)
    if not isinstance(models, dict):
        raise ValueError("Release metadata must be an object indexed by model ID")
    for mid, m in models.items():
        if (not re.fullmatch(r"[a-z0-9]+(?:[.-][a-z0-9]+)*", mid) or mid in ("tie", "mixed")
                or not isinstance(m, dict) or not isinstance(m.get("label"), str) or not m["label"].strip()):
            raise ValueError(f"Invalid model ID or label for {mid!r}")
        if ("launch_thread" not in m or (m["launch_thread"] is not None and not hn_id(m["launch_thread"]))
                or _https_host(m.get("announcement")) in (None, "news.ycombinator.com")):
            raise ValueError(f"Invalid release source for {mid}")
        try:
            launch = m.get("launch")
            if not isinstance(launch, str) or date.fromisoformat(launch).isoformat() != launch:
                raise ValueError
        except ValueError:
            raise ValueError(f"Invalid release date for {mid}: {launch!r}") from None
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


def _source_time(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?"
        r"(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])",
        value,
    ):
        raise ValueError("expected a timezone-aware ISO timestamp")
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def validate_fresh_row(row, item, models, *, axes=PRIMARY_AXES, start=None, stop=None):
    """Validate a scored row against its public HN comment and arena review window."""
    start = HN_START if start is None else start
    stop = HN_STOP if stop is None else stop
    pid = row.get("pair_id")

    def reject(reason):
        raise ValueError(f"{pid!r}: {reason}")

    if not isinstance(pid, str) or not pid or pid != pid.strip():
        reject("invalid pair_id")
    if row.get("fresh_review") is not True or LEGACY_FLAGS.intersection(row):
        reject("row must be freshly reviewed without legacy flags")
    if row.get("platform") != "hn" or row.get("axis") not in axes:
        reject("invalid platform or primary axis")
    a, b = row.get("model_a"), row.get("model_b")
    if not isinstance(a, str) or not isinstance(b, str) or a == b or a not in models or b not in models:
        reject("invalid release pair")
    outcome = row.get("outcome")
    if type(outcome) not in (int, float) or outcome not in (0, .5, 1):
        reject("invalid outcome")

    url = row.get("url")
    oid = comment_id(url)
    if not oid or not item or item.get("url") != url or hn_id(item.get("objectID")) != oid:
        reject("missing exact HN item or noncanonical HN URL")
    author = row.get("author")
    parent, story = hn_id(item.get("parent_id")), hn_id(item.get("story_id"))
    if (item.get("item_type") != "comment" or any(item.get(k) for k in ("dead", "deleted", "flagged"))
            or not isinstance(author, str) or not author or re.search(r"\s", author) or author != item.get("author")
            or not parent or not story or oid in (parent, story)):
        reject("not a public comment with matching full author and archived parent/thread")
    if any(k in row and hn_id(row[k]) != expected for k, expected in (("parent_id", parent), ("story_id", story))):
        reject("row parent/thread differs from archived comment")
    title = row.get("story_title")
    if not isinstance(title, str) or not title.strip() or title != item.get("story_title"):
        reject("story title differs from archived comment")

    try:
        stamp = _source_time(row.get("created_at"))
        source_stamp = _source_time(item.get("created_at"))
    except (ValueError, OverflowError):
        reject("invalid timestamp on row or archived comment")
    if stamp != source_stamp or ("created_at_i" in item and (
            type(item["created_at_i"]) is not int or item["created_at_i"] != stamp.timestamp())):
        reject("timestamp differs from archived comment")
    if not start <= stamp < stop:
        reject("comment outside the HN review window")
    if stamp.date().isoformat() < max(models[a]["launch"], models[b]["launch"]):
        reject("comment before model availability")

    quote, body = row.get("quote"), item.get("text")
    literal = " ".join(quote.split()) if isinstance(quote, str) else ""
    if (not literal or len(quote) > 500 or not isinstance(body, str) or body.strip().casefold() in _NOT_VISIBLE
            or literal not in " ".join(body.split())):
        reject("literal quote not found in archived comment after normalizing whitespace")
    report_url = row.get("report_url")
    if report_url is not None and (not _https_host(report_url) or not report_in_source(report_url, item)):
        reject("report is not linked in the archived comment or story")


def validate_primary(row, judgments, *, axes=PRIMARY_AXES):
    """Require one answer per axis and check the first decisive/tied answer."""
    pid = row["pair_id"]
    if set(judgments) != set(axes):
        raise ValueError(f"{pid!r}: expected one explicit judgment per axis")
    a, b = row["model_a"], row["model_b"]
    if any(answer not in (None, "mixed", "tie", a, b) for answer in judgments.values()):
        raise ValueError(f"{pid!r}: invalid judgment verdict")
    axis = next((axis for axis in axes if judgments[axis] not in (None, "mixed")), None)
    if axis is None:
        raise ValueError(f"{pid!r}: no primary vote; keep mixed/absent-only judgments outside the scored pairs")
    answer = judgments[axis]
    outcome = .5 if answer == "tie" else float(answer == a)
    if row.get("axis") != axis or row.get("outcome") != outcome:
        raise ValueError(f"{pid!r}: primary axis/outcome must be {axis}/{outcome:g}")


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
    intervals = {mid: {} for mid in entities}
    for j, base in enumerate(entities[:-1]):
        diff = scale * (draws[:, j + 1:] - draws[:, [j]])
        lo, hi = np.percentile(diff, [2.5, 97.5], axis=0)
        for i, mid in enumerate(entities[j + 1:]):
            low, high = round(float(lo[i])), round(float(hi[i]))
            intervals[base][mid] = [low, high]
            intervals[mid][base] = [-high, -low]
    return intervals
