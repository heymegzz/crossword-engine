"""Construct by crossing. Audit independently from maximal runs."""

import random
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Any

from .content import Pair, folded
from .news import TOPICS

Cell = tuple[int, int]
Board = dict[Cell, str]
Puzzle = dict[str, Any]
STEPS = {"across": (0, 1), "down": (1, 0)}


@dataclass(frozen=True)
class Slot:
    row: int
    col: int
    direction: str
    answer: str

    def cells(self) -> list[Cell]:
        dr, dc = STEPS[self.direction]
        return [(self.row + i * dr, self.col + i * dc) for i in range(len(self.answer))]


def place(board: Board, slot: Slot) -> Board | None:
    dr, dc = STEPS[slot.direction]
    cells = slot.cells()
    if (slot.row - dr, slot.col - dc) in board or (
        slot.row + dr * len(cells),
        slot.col + dc * len(cells),
    ) in board:
        return None
    crosses = 0
    for (r, c), letter in zip(cells, slot.answer, strict=True):
        if not (0 <= r < 9 and 0 <= c < 9):
            return None
        if (r, c) in board:
            if (
                board[r, c] != letter
                or (r - dr, c - dc) in board
                or (r + dr, c + dc) in board
            ):
                return None
            crosses += 1
        elif (r - dc, c - dr) in board or (r + dc, c + dr) in board:
            return None
    if board and not crosses:
        return None
    return board | dict(zip(cells, slot.answer, strict=True))


def scan(grid: list[str]) -> dict[str, Slot]:
    if len(grid) != 9 or any(not re.fullmatch("[A-Z#]{9}", line) for line in grid):
        raise ValueError("Invalid grid")
    cells = {
        (r, c) for r, row in enumerate(grid) for c, v in enumerate(row) if v != "#"
    }
    result: dict[str, Slot] = {}
    covered: set[Cell] = set()
    number = 0
    for r, c in sorted(cells):
        fresh = True
        for direction, (dr, dc) in STEPS.items():
            if (r - dr, c - dc) in cells:
                continue
            y, x = r, c
            letters = ""
            while (y, x) in cells:
                letters += grid[y][x]
                y += dr
                x += dc
            if len(letters) < 2:
                continue
            if len(letters) == 2:
                raise ValueError("Two-letter run")
            if fresh:
                number += 1
                fresh = False
            slot = Slot(r, c, direction, letters)
            covered.update(slot.cells())
            result[str(number) + direction[0].upper()] = slot
    if (
        len(result) != 8
        or len({s.answer for s in result.values()}) != 8
        or covered != cells
    ):
        raise ValueError("Need eight distinct runs covering every cell")
    reached = set(next(iter(result.values())).cells())
    for _ in result:
        for s in result.values():
            if reached.intersection(s.cells()):
                reached.update(s.cells())
    if reached != cells:
        raise ValueError("Disconnected board")
    return result


def validate(p: Puzzle) -> None:
    day = date.fromisoformat(p["news_date"]).isoformat()
    runs = scan(p["grid"])
    if len(p["words"]) != 8 or set(runs) != {w["id"] for w in p["words"]}:
        raise ValueError("Invalid IDs")
    for w in p["words"]:
        src = w["source"]
        if runs[w["id"]] != Slot(
            w["row"] - 1, w["col"] - 1, w["direction"], w["answer"]
        ):
            raise ValueError("Word disagrees with grid")
        if (
            not w["clue"]
            or w["answer"] in folded(w["clue"])
            or w["topic"] not in TOPICS
        ):
            raise ValueError("Leaking clue or invalid topic")
        if (
            not src["title"]
            or src["published_date"] != day
            or not src["url"].startswith("https://")
        ):
            raise ValueError("Bad source")


@dataclass
class Layout:
    grid: list[str]
    pairs: dict[str, Pair]
    slots: dict[str, Slot]

    def export(self, identity: str, day: str) -> Puzzle:
        words = []
        for key, s in self.slots.items():
            item = self.pairs[key]
            words.append(
                {
                    "id": key,
                    "direction": s.direction,
                    "row": s.row + 1,
                    "col": s.col + 1,
                    "answer": s.answer,
                    "clue": item.clue,
                    "topic": item.article.topic,
                    "source": item.article.source(),
                }
            )
        p = {
            "puzzle_id": identity,
            "news_date": day,
            "grid": self.grid,
            "words": words,
            "plays": [],
        }
        validate(p)
        return p


def portfolio(pool: list[Pair], seed: int = 73, limit: int = 100) -> list[Layout]:
    by_letter: dict[str, list[tuple[Pair, int]]] = defaultdict(list)
    for pair in pool:
        for i, l in enumerate(pair.answer):
            by_letter[l].append((pair, i))
    if len({pair.article.url for pair in pool}) < 8:
        raise ValueError("Need eight distinct stories with usable entries")
    rng = random.Random(seed)
    layouts: list[Layout] = []
    seen: set[tuple[str, ...]] = set()

    def extend(board: Board, chosen: list[Pair], budget: list[int]) -> bool:
        if len(chosen) == 8:
            grid = ["".join(board.get((r, c), "#") for c in range(9)) for r in range(9)]
            if tuple(grid) in seen:
                return False
            slots = scan(grid)
            lookup = {p.answer: p for p in chosen}
            layouts.append(
                Layout(grid, {k: lookup[s.answer] for k, s in slots.items()}, slots)
            )
            seen.add(tuple(grid))
            return True
        answers = {p.answer for p in chosen}
        sources = {p.article.url for p in chosen}
        topics = {p.article.topic for p in chosen}
        pivots = list(board)
        rng.shuffle(pivots)
        options: list[tuple[float, Pair, Board]] = []
        for r, c in pivots:
            direction = (
                "down" if (r, c - 1) in board or (r, c + 1) in board else "across"
            )
            dr, dc = STEPS[direction]
            if (r - dr, c - dc) in board or (r + dr, c + dc) in board:
                continue
            candidates = by_letter[board[r, c]]
            for pair, i in rng.sample(candidates, min(70, len(candidates))):
                if pair.answer in answers or pair.article.url in sources:
                    continue
                trial = place(
                    board, Slot(r - i * dr, c - i * dc, direction, pair.answer)
                )
                if trial is not None:
                    extra = len(pair.answer) + len(board) - len(trial) - 1
                    score = (
                        pair.quality
                        + 0.95 * (pair.article.topic not in topics)
                        + extra
                        + 2.3 * rng.random()
                    )
                    options.append((score, pair, trial))
                    if len(options) >= 36:
                        break
            if len(options) >= 36:
                break
        for _, pair, trial in sorted(options, key=lambda x: -x[0])[:10]:
            if budget[0] <= 0:
                break
            budget[0] -= 1
            if extend(trial, [*chosen, pair], budget):
                return True
        return False

    for _ in range(limit * 3):
        root = rng.choice(pool[: min(240, len(pool))])
        start = place(
            {},
            Slot(
                rng.randrange(2, 7), (9 - len(root.answer)) // 2, "across", root.answer
            ),
        )
        if start:
            extend(start, [root], [48])
        if len(layouts) >= limit:
            break
    if not layouts:
        raise ValueError(
            "Search exhausted. Check dated corpus size and intersecting vocabulary."
        )
    return layouts
