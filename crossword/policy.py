"""Estimate attempted success with Beta counts. Approximate streak risk during selection."""

from collections import defaultdict
from statistics import mean
from typing import Any

from .content import Pair
from .grid import Layout, Puzzle
from .scoring import LIMIT, Play, replay, review

State = dict[str, list[int]]
PRIOR = (2, 1)
WORST_WEIGHT = 0.4
RECENT_WEIGHT = 0.11
NATURAL_FEATURE = False
DIVERSITY = True
PERSONAS = tuple(LIMIT)


def distance(s: int) -> int:
    return max(0, 5 - s, s - 6)


def metrics(plays: list[Play]) -> dict[str, Any]:
    scores = [p["words_solved"] for p in plays]
    errors = list(map(distance, scores))
    attempts = sum(len(p["attempts"]) for p in plays)
    if not plays or len(plays) % 3:
        raise ValueError("Require a whole number of shared puzzles")
    groups = [plays[k : k + 3] for k in range(0, len(plays), 3)]
    spans = []
    together = 0
    by_persona: dict[str, list[int]] = defaultdict(list)
    for trio in groups:
        if {e["persona"] for e in trio} != set(PERSONAS):
            raise ValueError("Need all three readers")
        row = [e["words_solved"] for e in trio]
        spans.append(max(row) - min(row))
        together += int(all(5 <= v <= 6 for v in row))
        for e in trio:
            by_persona[e["persona"]].append(e["words_solved"])
    return {
        "puzzles": len(groups),
        "sessions": len(plays),
        "joint": together,
        "joint_rate": together / len(groups),
        "hits": errors.count(0),
        "abandoned": sum(int(r["gave_up"]) for r in plays),
        "correct": sum(scores),
        "abstentions": sum(not a["guess"] for r in plays for a in r["attempts"]),
        "per_persona": {
            k: {
                "scores": v,
                "distance": mean(map(distance, v)),
                "hits": sum(5 <= s <= 6 for s in v),
                "sessions": len(v),
            }
            for k, v in by_persona.items()
        },
        "per_puzzle_spread": spans,
        "mean_spread": mean(spans),
        "max_spread": max(spans),
        "distance": mean(errors),
        "worst": max(errors),
        "hit_rate": errors.count(0) / len(scores),
        "give_up_rate": mean(int(p["gave_up"]) for p in plays),
        "attempts": attempts,
        "accuracy": sum(scores) / max(1, attempts),
        "spread": mean(spans),
    }


def bucket(persona: str, pair: Pair) -> str:
    full = pair.article.topic == persona.removesuffix("_fan")
    key = persona + "/" + pair.depth + ("/full" if full else "/title")
    # The style experiment is a dev-only challenger. The production default pools.
    return (
        key + ("/direct" if pair.style != "blank" else "/mask")
        if NATURAL_FEATURE
        else key
    )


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
            pair = layout.pairs[e["word"]]
            e.update(
                depth=pair.depth,
                access="full"
                if who.removesuffix("_fan") == pair.article.topic
                else "headline",
                style=pair.style,
                strategy=pair.relation,
            )
            e["feature"] = key
            evidence[key][int(not e["correct"])] += 1
        traces[who] = events
    changes: list[dict] = []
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
    shifts = []
    for who in PERSONAS:
        sample = [c for c in changes if c["feature"].startswith(who + "/")]
        if not sample:
            continue
        main = max(sample, key=lambda c: abs(c["after"] - c["before"]))
        depth, access = main["feature"].split("/")[1:3]
        explanation = {
            "headline": "headline clues",
            "echo": "article clues with a headline answer",
            "detail": "body-only clues",
        }[depth]
        beat = "on their beat" if access == "full" else "outside their beat"
        n = main["hits"] + main["misses"]
        direction = (
            "easier"
            if main["after"] > main["before"]
            else "harder"
            if main["after"] < main["before"]
            else "unchanged"
        )
        shifts.append(
            {
                "persona": who,
                "feature": main["feature"],
                "observation": f"{main['hits']} of {n} {explanation} solved {beat}.",
                "estimate": f"{main['before']:.1%} → {main['after']:.1%}",
                "interpretation": f"Similar entries now look {direction} to this reader. Board selection weighs the risk of both overshooting six and falling below five.",
                "censored": 8 - len(traces[who]),
            }
        )
    return state, {"observations": traces, "changes": changes, "explanation": shifts}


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


def rank(layout: Layout, state: State, recent: frozenset[str] = frozenset()) -> dict:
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
    styles = len({c.style for c in pairs})
    repeats = sum(c.answer in recent for c in pairs)
    blanks = sum(c.style == "blank" for c in pairs)
    preference = 0.3 * concentration - 0.06 * topics if DIVERSITY else 0.0
    checks = [
        sum(
            int(bool(set(a.cells()) & set(b.cells())))
            for b in layout.slots.values()
            if a != b
        )
        for a in layout.slots.values()
    ]
    cost = (
        mean(expected.values())
        + WORST_WEIGHT * max(expected.values())
        - 0.10 * quality
        + preference
        + RECENT_WEIGHT * repeats
        - 0.11 * styles
        + 0.09 * max(0, blanks - 5)
        + 0.018 * checks.count(1)
        - 0.018 * crossings
        - 0.025 * breadth
    )
    return {
        "cost": cost,
        "styles": styles,
        "cloze": blanks,
        "repeated": repeats,
        "single_crossing": checks.count(1),
        "available_beats": sorted({c.article.topic for c in pairs}),
        "expected_distance": expected,
        "quality": quality,
        "crossings": crossings,
        "topics": topics,
    }


def select(
    layouts: list[Layout], state: State, recent: frozenset[str] = frozenset()
) -> tuple[int, dict]:
    return min(
        ((i, rank(b, state, recent)) for i, b in enumerate(layouts)),
        key=lambda x: x[1]["cost"],
    )
