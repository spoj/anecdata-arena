"""Direct evidence for decision models. A report can describe use without judging a pair."""
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import re

AXES = ("quality", "speed", "cost", "choice")
SECTIONS = ("all", "direct", "baseline", "notes")


def read_reports(folder: Path) -> tuple[dict, list, dict]:
    def records(path):
        return [json.loads(line) for line in (folder / path).read_text(encoding="utf-8").splitlines() if line]

    models = json.loads((folder / "data/models.json").read_text(encoding="utf-8"))
    for key, m in models.items():
        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", key) or not m["label"].strip() or not m["short"].strip():
            raise ValueError(f"Invalid decision model or baseline {key}")

    sources = {}
    for item in records("evidence/hn_raw.jsonl"):
        oid = item["objectID"]
        if (not oid.isdigit() or oid in sources or item["item_type"] != "comment"
                or item["url"] != f"https://news.ycombinator.com/item?id={oid}"
                or not item["author"].strip() or not item["story_title"].strip()
                or not str(item["story_id"]).isdigit() or not item["text"].strip()
                or datetime.fromtimestamp(item["created_at_i"], timezone.utc).isoformat() !=
                item["created_at"].replace("Z", "+00:00")):
            raise ValueError(f"Invalid decision evidence for HN {oid}")
        sources[oid] = item

    rows, context = [], {}
    seen = defaultdict(set)
    votes = set()
    for r in records("data/reports_hn.jsonl"):
        oid, a, b, answers = str(r["item"]), r["model"], r["opponent"], r["judgments"]
        if oid not in sources:
            raise ValueError(f"Missing decision evidence for HN {oid}")
        item = sources[oid]
        if a not in models or models[a].get("baseline") or (b is not None and (a == b or b not in models)):
            raise ValueError(f"Invalid decision model or opponent on HN {oid}")
        if (not isinstance(answers, dict) or set(answers) - set(AXES)
                or any(v not in (a, b, "tie") for v in answers.values())
                or (answers and b is None)):
            raise ValueError(f"Invalid decision judgment on HN {oid}")
        pair = frozenset((a, b))
        if pair in seen[oid] or len(seen[oid]) >= 2:
            raise ValueError(f"Duplicate or third decision report on HN {oid}")
        seen[oid].add(pair)
        for axis in answers:
            key = item["author"].casefold(), pair, axis
            if key in votes:
                raise ValueError(f"Repeated decision vote by one author for {axis} on HN {oid}")
            votes.add(key)
        q = r["quote"]
        if (not q.strip() or len(q) > 500 or q not in item["text"]
                or not r["task"].strip() or not r["note"].strip()):
            raise ValueError(f"Invalid decision excerpt or reading on HN {oid}")
        if q != item["text"]:
            context[item["url"]] = item["text"]
        section = "notes" if not answers else "baseline" if models[b].get("baseline") else "direct"
        rows.append(dict(a=a, b=b, tag=section, judgments=answers, task=r["task"], note=r["note"],
                         au=item["author"], d=item["created_at"][:10], u=item["url"],
                         st=item["story_title"], story=item["story_id"], q=q))
    used = {m for r in rows for m in (r["a"], r["b"]) if m is not None}
    if not rows or used != models.keys() or seen.keys() != sources.keys():
        raise ValueError("Decision roster, reports and evidence must cover the same models and comments")
    return models, rows, context


def summarize(rows: list, models: dict, section: str) -> dict:
    selected = [r for r in rows if section == "all" or r["tag"] == section]
    by_model, matchups = defaultdict(list), defaultdict(list)
    order = {mid: i for i, mid in enumerate(models)}
    for r in selected:
        for mid in (r["a"], r["b"]):
            if mid and not models[mid].get("baseline"):
                by_model[mid].append(r)
        if r["tag"] != "notes":
            # Keep decision models first against a baseline. Within a category use roster order.
            pair = (r["a"], r["b"])
            if r["tag"] == "direct":
                pair = tuple(sorted(pair, key=order.get))
            matchups[pair].append(r)

    def counts(group):
        return dict(comments=len({r["u"] for r in group}), authors=len({r["au"].lower() for r in group}),
                    threads=len({r["story"] for r in group}))

    result = dict(**counts(selected), comparisons=sum(map(len, matchups.values())),
                  notes=sum(r["tag"] == "notes" for r in selected))
    # Show recent tasks with verdicts before unscored observations.
    def tasks(group):
        recent = sorted(reversed(group), key=lambda r: r["tag"] == "notes")
        return list(dict.fromkeys(r["task"] for r in recent))

    if section in ("all", "notes"):
        result["models"] = [
            dict(id=mid, **counts(group), tasks=tasks(group),
                 direct=sum(r["tag"] == "direct" for r in group),
                 baseline=sum(r["tag"] == "baseline" for r in group))
            for mid, group in by_model.items()
        ]
        result["models"].sort(key=lambda m: (-m["comments"], models[m["id"]]["label"]))
    else:
        result["matchups"] = []
        for (a, b), group in matchups.items():
            tallies = {}
            for axis in AXES:
                votes = Counter(r["judgments"].get(axis) for r in group)
                tallies[axis] = [votes[a], votes[b], votes["tie"]]
            result["matchups"].append(dict(a=a, b=b, **counts(group), tallies=tallies))
        result["matchups"].sort(key=lambda p: (-p["comments"], p["a"], p["b"]))
    return result


def build(folder: Path) -> dict:
    models, rows, context = read_reports(folder)
    rows.sort(key=lambda r: (r["d"], r["u"]))
    views = {section: summarize(rows, models, section) for section in SECTIONS}
    return dict(title="Decision models", window=[rows[0]["d"], rows[-1]["d"]], entities=list(models),
                meta=models, pairs=rows, context=context, views=views)


def csv_rows(views: dict):
    yield ["section", "model", "opponent", "matchup_comments", "matchup_authors", "matchup_threads",
           "criterion", "wins", "losses", "ties"]
    for section in ("direct", "baseline"):
        for p in views[section]["matchups"]:
            for axis, tally in p["tallies"].items():
                if sum(tally):
                    yield [section, p["a"], p["b"], p["comments"], p["authors"], p["threads"], axis, *tally]


def write_outputs(folder: Path, data: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    results = {k: data[k] for k in ("title", "window", "meta", "views")}
    (folder / "arena_results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with (folder / "matchups.csv").open("w", encoding="utf-8", newline="") as file:
        csv.writer(file, lineterminator="\n").writerows(csv_rows(data["views"]))
