"""Count raw historical guesses independently of scorer, model and website."""

import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from statistics import mean
from typing import Any


def read(path: Path) -> Any:
    return json.loads(path.read_text())


def inspect_run(root: Path, reproduction: Path | None = None) -> dict:
    training = read(root / "training/run.json")
    demo = read(root / "demo/run.json")
    log = read(root / "training/improvement-log.json")
    assert len(log) == 5 and training["frozen"] == demo["frozen"]
    ledger = read(Path("docs/data/paired-sources.json"))
    assert len(ledger) == 88
    groups = {}
    for folder, prefix, summary, events in [
        ("training", "round", training["metrics"], log),
        *[
            ("demo", arm, result, [x[arm] for x in demo["results"]])
            for arm, result in demo["summary"].items()
        ],
    ]:
        scores = []
        counts: dict[str, Counter] = defaultdict(Counter)
        topics: Counter = Counter()
        access: dict[str, Counter] = defaultdict(Counter)
        for n, row in enumerate(events, 1):
            key = f"{prefix}-{n}"
            path = root / folder
            manifest = read(path / f"manifest-{n}.json")
            puzzle = read(path / f"{key}.json")
            words = {w["id"]: w for w in puzzle["words"]}
            assert len(words) == len({w["answer"] for w in words.values()}) == 8
            assert (
                puzzle["puzzle_id"] == key and row["portfolio"] == manifest["portfolio"]
            )
            assert row["reader_hash"] == training["config"]["reader"]
            if folder == "demo":
                assert row["state_used"] == (
                    training["frozen"] if prefix == "adaptive" else log[0]["state_used"]
                )
                assert row["portfolio"] == demo["results"][n - 1]["portfolio"]
            if reproduction:
                repeat = reproduction / folder
                assert read(repeat / f"{key}.json") == puzzle
                other = read(repeat / f"manifest-{n}.json")
                assert all(
                    manifest[x] == other[x]
                    for x in ("portfolio", "corpus", "candidates")
                )
            for word, w in words.items():
                evidence = row["evidence"][word]
                poster = next(
                    a for a in manifest["sources"] if a["url"] == w["source"]["url"]
                )
                (item,) = [
                    a for a in ledger if a["puzzle"] == key and a["word"] == word
                ]
                assert (
                    item["verified"]
                    and item["relationship_verified"]
                    and item["url"] == poster["url"] == evidence["url"]
                )
                assert (
                    item["source_id"] == poster["publisher_id"]
                    and item["content_hash"] == poster["content_hash"]
                )
                assert (
                    item["published"][:10]
                    == item["modified"][:10]
                    == puzzle["news_date"]
                )
                assert (
                    datetime.fromisoformat(item["published"]).utcoffset()
                    == datetime.fromisoformat("2026-01-01T00:00:00+05:30").utcoffset()
                )
                assert (
                    evidence["span_hash"] in item["matched_spans"]
                    and poster["topic"] == w["topic"]
                )
                topics[w["topic"]] += 1
            values = []
            for play in puzzle["plays"]:
                who = play["persona"]
                cap = {
                    "sports_fan": 3,
                    "entertainment_fan": 4,
                    "current_affairs_fan": 6,
                }[who]
                streak = solved = 0
                used: set[str] = set()
                for a in play["attempts"]:
                    assert streak < cap and a["word"] not in used
                    used.add(a["word"])
                    target = words[a["word"]]
                    ok = a["guess"] == target["answer"]
                    streak = 0 if ok else streak + 1
                    solved += int(ok)
                    view = "full" if who == target["topic"] + "_fan" else "headline"
                    for g in [counts[who], access[view], access[who + "/" + view]]:
                        g.update(attempts=1, correct=int(ok), empty=int(not a["guess"]))
                assert solved == play["words_solved"] and play["gave_up"] == (
                    streak == cap
                )
                assert len(used) == 8 or play["gave_up"]
                counts[who].update(stops=int(streak == cap), hits=int(5 <= solved <= 6))
                values.append(solved)
            assert len(values) == 3
            scores.append(values)
        d = [max(5 - s, 0, s - 6) for v in scores for s in v]
        totals = {
            "hits": d.count(0),
            "joint": sum(all(5 <= s <= 6 for s in v) for v in scores),
            "distance": mean(d),
            "worst": max(d),
            "correct": sum(map(sum, scores)),
            "attempts": sum(v["attempts"] for v in counts.values()),
            "abandoned": sum(v["stops"] for v in counts.values()),
            "abstentions": sum(v["empty"] for v in counts.values()),
            "mean_spread": mean(max(a) - min(a) for a in scores),
        }
        for feature, v in totals.items():
            if abs(v - summary[feature]) > 1e-10:
                raise ValueError((feature, summary[feature], v))
        groups[prefix] = dict(
            scores=scores, counts=counts, access=access, topics=topics, **totals
        )
    return groups


if __name__ == "__main__":
    from argparse import ArgumentParser

    cli = ArgumentParser()
    cli.add_argument("--repeat", type=Path)
    print(json.dumps(inspect_run(Path("runs"), cli.parse_args().repeat), indent=2))
