"""Report session, board and attempt denominators independently."""

from collections import Counter
from statistics import mean

from .grid import Puzzle
from .scoring import replay, review


def breakdown(puzzles: list[Puzzle], entries: list[dict]) -> dict:
    if not puzzles or len(entries) != len(puzzles):
        raise ValueError("Mismatched summaries")
    bins: dict[str, dict[str, Counter]] = {
        axis: {}
        for axis in (
            "access",
            "reader",
            "style",
            "beat",
            "depth",
            "support",
            "reader/access",
        )
    }
    styles: Counter = Counter()
    beats: Counter = Counter()
    vocabulary: Counter = Counter()
    per_day = []
    for p, info in zip(puzzles, entries, strict=True):
        review(p)
        words = {w["id"]: w for w in p["words"]}
        evidence = info["evidence"]
        for word in words.values():
            vocabulary[word["answer"]] += 1
            styles[evidence[word["id"]]["style"]] += 1
            beats[word["topic"]] += 1
        for player in p["plays"]:
            who = player["persona"]
            _, trace = replay(p, who, player["attempts"])
            for row in trace:
                source = evidence[row["word"]]
                access = (
                    "full" if who.removesuffix("_fan") == row["topic"] else "headline"
                )
                keys = (
                    access,
                    who,
                    source["style"],
                    row["topic"],
                    source["depth"],
                    "present" if row["support"] else "none",
                    who + "/" + access,
                )
                for tab, key in zip(bins.values(), keys, strict=True):
                    cnt = tab.setdefault(key, Counter())
                    cnt["attempts"] += 1
                    cnt["solved"] += int(row["correct"])
                    cnt["empty"] += int(row["empty"])
        ink = 81 - sum(r.count("#") for r in p["grid"])
        intersections = sum(len(w["answer"]) for w in words.values()) - ink
        per_day.append(
            {
                "date": p["news_date"],
                "letters": ink,
                "crossings": intersections,
                "crossing_fraction": intersections / ink,
                "words_with_one_check": info["ranking"]["single_crossing"],
                "distinct_beats": len({w["topic"] for w in words.values()}),
                "verified_relationships": sum(evidence[w]["verified"] for w in words),
                "filled_rows": sum(row != "#########" for row in p["grid"]),
                "filled_columns": sum(
                    set(x) != {"#"} for x in zip(*p["grid"], strict=True)
                ),
            }
        )
    return {
        "attempts_by": {
            axis: {
                k: dict(v)
                | {
                    "accuracy": v["solved"] / v["attempts"],
                    "abstention": v["empty"] / v["attempts"],
                }
                for k, v in tab.items()
            }
            for axis, tab in bins.items()
        },
        "clues_by_topic": beats,
        "clues_by_style": styles,
        "reused": {w: n for w, n in vocabulary.items() if n > 1},
        "unique_answers": len(vocabulary),
        "per_day": per_day,
        "structural_checks": len(puzzles),
        "grounded": sum(p["verified_relationships"] for p in per_day),
        "mean_crossings": mean(p["crossings"] for p in per_day),
        "mean_cells": mean(p["letters"] for p in per_day),
    }
