"""Estimate attempted success with Beta counts. Approximate streak risk during selection."""

from collections import defaultdict
from statistics import mean
from typing import Any

from .content import Pair
from .grid import Layout, Puzzle
from .scoring import LIMIT, Play, replay, review

State = dict[str, list[int]]
PRIOR = (2, 1)
PERSONAS = tuple(LIMIT)


def distance(s: int) -> int:
    return max(0, 5 - s, s - 6)


def metrics(plays: list[Play]) -> dict[str, Any]:
    scores = [p["words_solved"] for p in plays]
    errors = list(map(distance, scores))
    attempts = sum(len(p["attempts"]) for p in plays)
    return {
        "distance": mean(errors),
        "worst": max(errors),
        "hit_rate": errors.count(0) / len(scores),
        "give_up_rate": mean(int(p["gave_up"]) for p in plays),
        "attempts": attempts,
        "accuracy": sum(scores) / max(1, attempts),
        "spread": max(scores) - min(scores),
    }


def bucket(persona: str, pair: Pair) -> str:
    full = pair.article.topic == persona.removesuffix("_fan")
    return persona + "/" + pair.depth + ("/full" if full else "/title")


def rate(state: State, key: str) -> float:
    hit, miss = state.get(key, PRIOR)
    return hit / (hit + miss)


def update(before: State, p: Puzzle, layout: Layout) -> tuple[State, dict]:
    review(p)
    state = {k: v.copy() for k, v in before.items()}
    evidence: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    traces = {}
    for record in p["plays"]:
        who = record["persona"]
        _, events = replay(p, who, record["attempts"])
        for e in events:
            key = bucket(who, layout.pairs[e["word"]])
            e["feature"] = key
            evidence[key][int(not e["correct"])] += 1
        traces[who] = events
    changes = []
    for key, (hits, misses) in evidence.items():
        pos, neg = before.get(key, PRIOR)
        state[key] = [pos + hits, neg + misses]
        delta = rate(state, key) - rate(before, key)
        changes.append(
            {
                "feature": key,
                "hits": hits,
                "misses": misses,
                "before": rate(before, key),
                "after": rate(state, key),
                "reason": f"{hits} of {hits + misses} attempts solved. Estimated success {delta:+.1%} vs previous estimate.",
            }
        )
    return state, {"observations": traces, "changes": changes}


def risk(probabilities: list[float], limit: int) -> float:
    # Marginalize over scores and current miss streak. Absorbing abandonment.
    live = {(0, 0): 1.0}
    loss = 0.0
    for chance in probabilities:
        nxt: dict[tuple[int, int], float] = defaultdict(float)
        for (score, streak), mass in live.items():
            nxt[score + 1, 0] += mass * chance
            if streak + 1 >= limit:
                loss += mass * (1 - chance) * distance(score)
            else:
                nxt[score, streak + 1] += mass * (1 - chance)
        live = nxt
    return loss + sum(distance(s) * m for (s, _), m in live.items())


def rank(layout: Layout, state: State) -> dict:
    pairs = list(layout.pairs.values())
    expected = {}
    for who, limit in LIMIT.items():
        # Retrieval tends to attempt high-confidence matches first.
        probs = sorted([rate(state, bucket(who, c)) for c in pairs], reverse=True)
        expected[who] = risk(probs, limit)
    quality = mean(c.quality for c in pairs)
    crossings = sum(len(p.answer) for p in pairs) - sum(
        9 - row.count("#") for row in layout.grid
    )
    topics = len({p.article.topic for p in pairs})
    concentration = sum(
        (sum(p.article.topic == topic for p in pairs) / 8) ** 2
        for topic in {p.article.topic for p in pairs}
    )
    breadth = len({p.depth for p in pairs})
    cost = (
        mean(expected.values())
        + 0.4 * max(expected.values())
        - 0.10 * quality
        + 0.3 * concentration
        - 0.06 * topics
        - 0.018 * crossings
        - 0.025 * breadth
    )
    return {
        "cost": cost,
        "expected_distance": expected,
        "quality": quality,
        "crossings": crossings,
        "topics": topics,
    }


def select(layouts: list[Layout], state: State) -> tuple[int, dict]:
    return min(
        ((i, rank(b, state)) for i, b in enumerate(layouts)), key=lambda x: x[1]["cost"]
    )
