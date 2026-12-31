"""Pure retrieval over exactly the text handed to one reader."""

import re
from collections import defaultdict
from dataclasses import dataclass

from .news import Article


@dataclass(frozen=True)
class Clue:
    key: str
    text: str
    cells: tuple[tuple[int, int], ...]


@dataclass(frozen=True)
class View:
    clues: tuple[Clue, ...]
    documents: tuple[str, ...]


def restrict(clues: tuple[Clue, ...], articles: list[Article], beat: str) -> View:
    docs = []
    for a in articles:
        docs.append(a.title)
        if a.topic == beat:
            docs.append(a.body)
    return View(clues, tuple(docs))


def tokens(s: str) -> list[str]:
    return re.findall("[A-Z0-9]+", s.upper())


def recall(view: View) -> dict[str, list[tuple[float, str]]]:
    """Index local context around every visible token. No source IDs or generator features."""
    index: dict[int, list[tuple[str, list[str], list[str]]]] = defaultdict(list)
    lengths = {len(c.cells) for c in view.clues}
    for doc in view.documents:
        seq = tokens(doc)
        for i, t in enumerate(seq):
            if t.isalpha() and len(t) in lengths:
                index[len(t)].append(
                    (t, seq[max(0, i - 12) : i][::-1], seq[i + 1 : i + 13])
                )
    guesses = {}
    for clue in view.clues:
        left, _, right = clue.text.split(" · ")[-1].partition("___")
        a, b = tokens(left)[::-1], tokens(right)
        terms = set(a + b)
        scores: dict[str, float] = {}
        for candidate, l, r in index[len(clue.cells)]:
            if candidate in terms:
                continue
            common = terms.intersection(l + r)
            if not common:
                continue
            adjacent = 0.0
            for target, context in ((a, l), (b, r)):
                for j, (want, got) in enumerate(zip(target, context, strict=False)):
                    if want != got:
                        break
                    adjacent += 1 / (1 + j)
            weight = len(common) / max(1, len(terms)) + adjacent
            scores[candidate] = max(scores.get(candidate, 0), weight)
        guesses[clue.key] = sorted([(s, t) for t, s in scores.items()], reverse=True)
    return guesses


def choose(
    remaining: list[Clue],
    options: dict[str, list[tuple[float, str]]],
    known: dict[tuple[int, int], str],
) -> tuple[Clue, str]:
    best = -1.0
    choice = (remaining[0], "")
    for clue in remaining:
        mask = [(i, known[c]) for i, c in enumerate(clue.cells) if c in known]
        for weight, token in options[clue.key]:
            if any(token[i] != letter for i, letter in mask):
                continue
            confidence = weight + 0.35 * len(mask)
            if confidence > best and (weight >= 0.6 or mask):
                choice = clue, token
                best = confidence
            break
    return choice
