"""Small controlled tests on three predeclared development dates only."""

from itertools import permutations
from pathlib import Path
from statistics import mean
from unittest.mock import patch

from crossword import policy
from crossword.experiment import DEV, dump, prepare, run_board
from crossword.policy import metrics, select, update


def compare() -> dict:
    editions = {day: prepare(day) for day in DEV}
    scenarios: dict[str, dict] = {
        "no_max": {"WORST_WEIGHT": 0.0},
        "moderate": {"WORST_WEIGHT": 0.2},
        "reference": {},
        "higher": {"WORST_WEIGHT": 0.8},
        "style_split": {"NATURAL_FEATURE": True},
        "no_topic_term": {"DIVERSITY": False},
    }
    comparisons = {}
    observed = {}
    for arm, params in scenarios.items():
        trace = []
        with patch.multiple(
            policy, **(params or {"WORST_WEIGHT": policy.WORST_WEIGHT})
        ):
            for train_days in permutations(DEV):
                state: dict = {}
                for i, day in enumerate(train_days, 1):
                    items, boards, manifest = editions[day]
                    board_id, _ = select(boards, state)
                    cached = day, board_id
                    if cached not in observed:
                        observed[cached] = run_board(
                            day, "development", items, boards, state
                        )
                    p, b, _ = observed[cached]
                    if i == 3:
                        trace.append(
                            {
                                "order": train_days,
                                "board": board_id,
                                "portfolio": manifest["portfolio"],
                                "plays": p["plays"],
                                "beats": len(
                                    {q.article.topic for q in b.pairs.values()}
                                ),
                            }
                        )
                    else:
                        state, _ = update(state, p, b)
        comparisons[arm] = {
            "settings": params,
            "metrics": metrics([p for e in trace for p in e["plays"]]),
            "topics": mean(e["beats"] for e in trace),
            "history": [
                {k: v for k, v in j.items() if k != "plays"}
                | {"scores": [r["words_solved"] for r in j["plays"]]}
                for j in trace
            ],
        }
    return comparisons


if __name__ == "__main__":
    data = compare()
    dump(Path("docs/diagnostics/sensitivity.json"), data)
    for key, arm in data.items():
        m = arm["metrics"]
        print(
            key,
            [x["board"] for x in arm["history"]],
            round(m["distance"], 3),
            m["hits"],
            m["joint"],
            m["worst"],
            round(arm["topics"], 2),
        )
