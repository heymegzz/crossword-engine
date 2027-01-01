"""Trusted scoring boundary. Readers only get confirmed letters."""

from typing import Any

from .grid import Puzzle, Slot
from .news import ART, NEWS, SPORT, Article
from .reader import Clue, choose, recall, restrict

LIMIT = {SPORT + "_fan": 3, ART + "_fan": 4, NEWS + "_fan": 6}
Play = dict[str, Any]


def public_clues(p: Puzzle) -> tuple[Clue, ...]:
    return tuple(
        Clue(
            w["id"],
            w["clue"],
            tuple(
                Slot(
                    w["row"] - 1, w["col"] - 1, w["direction"], "?" * len(w["answer"])
                ).cells()
            ),
        )
        for w in p["words"]
    )


def replay(
    p: Puzzle, persona: str, attempts: list[dict[str, str]]
) -> tuple[Play, list[dict]]:
    words = {w["id"]: w for w in p["words"]}
    done: set[str] = set()
    streak = solved = 0
    events = []
    known: set[tuple[int, int]] = set()
    cells = {c.key: c.cells for c in public_clues(p)}
    if not isinstance(attempts, list):
        raise TypeError("Attempts must be ordered")
    for index, a in enumerate(attempts):
        if not isinstance(a.get("guess"), str) or set(a) != {"word", "guess"}:
            raise ValueError("Missing attempt fields")
        key = a["word"]
        if streak >= LIMIT[persona] or key in done or key not in words:
            raise ValueError("Illegal attempt")
        done.add(key)
        ok = a["guess"] == words[key]["answer"]
        streak = 0 if ok else streak + 1
        solved += int(ok)
        events.append(
            {
                "order": index + 1,
                "word": key,
                "topic": words[key]["topic"],
                "correct": ok,
                "empty": not a["guess"],
                "streak": streak,
                "support": len(known.intersection(cells[key])),
            }
        )
        if ok:
            known.update(cells[key])
    return {
        "persona": persona,
        "attempts": attempts,
        "gave_up": streak >= LIMIT[persona],
        "words_solved": solved,
    }, events


def play(p: Puzzle, items: list[Article]) -> list[Play]:
    clues = public_clues(p)
    key = {w["id"]: w["answer"] for w in p["words"]}
    plays = []
    for persona, limit in LIMIT.items():
        view = restrict(clues, items, persona.removesuffix("_fan"))
        options = recall(view)
        remaining = list(view.clues)
        known: dict[tuple[int, int], str] = {}
        attempts = []
        streak = 0
        while remaining and streak < limit:
            clue, guess = choose(remaining, options, known)
            attempts.append({"word": clue.key, "guess": guess})
            remaining.remove(clue)
            if guess == key[clue.key]:
                known.update(zip(clue.cells, guess, strict=True))
                streak = 0
            else:
                streak += 1
        plays.append(replay(p, persona, attempts)[0])
    return plays


def review(p: Puzzle) -> None:
    if sorted(a["persona"] for a in p["plays"]) != sorted(LIMIT):
        raise ValueError("Persona mismatch")
    for record in p["plays"]:
        checked, _ = replay(p, record["persona"], record["attempts"])
        if checked != record or (
            not checked["gave_up"] and len(checked["attempts"]) != 8
        ):
            raise ValueError("Bad play record")
