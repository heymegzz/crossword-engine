"""Stateless lexical retrieval. Only the permitted documents enter this module's index."""

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from .news import Article


@dataclass(frozen=True, slots=True)
class Clue:
    key: str
    text: str
    cells: tuple[tuple[int, int], ...]


@dataclass(frozen=True, slots=True)
class View:
    clues: tuple[Clue, ...]
    documents: tuple[str, ...]


def restrict(clues: tuple[Clue, ...], articles: list[Article], beat: str) -> View:
    documents = []
    for story in articles:
        documents.append(story.title)
        if beat == story.topic:
            documents.append(story.body)
    return View(clues, tuple(documents))


GENERIC = frozenset(
    """A AN THE IN OF IS ON TO WITH AS AT AM PM BY HAS AND WITH OR ITS WILL ARE WILL
WAS WERE HAS HAD THAT WHICH WHO WHOSE WHERE WHICH WHO IS BY FROM THEIR INTO DURING FIRST
AFTER COUNTRY CITY STATE MINISTER PRIME SURNAME NAME PERSON SPORT PLACE THE EVENT FOR
AFTER BE AROUND BLANK OVER AT IT SHE HE HIS HER ABOUT NAMED LISTED WHAT WHERE WHEN WHICH
SIDE WORD SET WHOSE THEIR THAT SPORT INDUSTRY SOME REPORT LINE YEAR WHERE WILL WITH
UP CAN SITE HOST WHO WAS ARE THEY CITY WHEN UNDER COUNTRY BEING HAD BEEN AN THIS""".split()
)
SYNONYMS = {
    "HOSTED": "HOST",
    "HELD": "HOLD",
    "TOOK": "TAKE",
    "WON": "WIN",
    "BEATEN": "BEAT",
    "VISITED": "VISIT",
    "MET": "MEET",
    "LED": "LEAD",
    "OPENED": "OPEN",
    "BEGAN": "BEGIN",
    "BAGGED": "WIN",
    "CLINCHED": "WIN",
    "DEFEATED": "BEAT",
    "DEFEATS": "BEAT",
    "CENTRE": "CENTER",
    "STAGED": "HOST",
    "VENUE": "HOST",
    "PRESENTED": "PRESENT",
    "INCOME": "EARNINGS",
    "GOVT": "GOVERNMENT",
    "SENT": "SEND",
    "PM": "PREMIER",
    "MODIFIED": "CHANGE",
    "LAUNCHED": "LAUNCH",
    "LAUNCHES": "LAUNCH",
    "UNVEILS": "LAUNCH",
    "UNVEILED": "LAUNCH",
    "INAUGURATED": "OPEN",
    "INAUGURATES": "OPEN",
    "APPROVES": "APPROVE",
    "WELCOMED": "WELCOME",
    "ARRIVED": "ARRIVE",
    "REACHED": "REACH",
    "ATTAINED": "REACH",
    "VISIT": "VISIT",
    "TRAVEL": "VISIT",
    "ITINERARY": "VISIT",
    "BILATERAL": "BILATERAL",
    "FINISHED": "END",
    "CONCLUDES": "END",
    "CONCLUDED": "END",
    "ENDS": "END",
    "WELCOMES": "WELCOME",
    "TITLES": "TITLE",
    "CHAIRS": "CHAIR",
    "CHAIRED": "CHAIR",
    "APPROVED": "APPROVE",
    "CHAMPIONSHIPS": "CHAMPIONSHIP",
}


def root(s: str) -> str:
    if s in SYNONYMS:
        return SYNONYMS[s]
    if len(s) > 4 and s.endswith("IES"):
        return s[:-3] + "Y"
    if len(s) > 4 and s.endswith("S") and not s.endswith(("SS", "IS", "US")):
        return s[:-1]
    return s


def tokens(s: str) -> list[str]:
    return re.findall("[A-Z0-9]+", s.upper())


def recall(view: View) -> dict[str, list[tuple[float, str]]]:
    """Rank individual terms in the visible corpus, including words absent from clue context."""
    sizes = {len(c.cells) for c in view.clues}
    windows: dict[int, list[tuple[str, list[str], list[str], set[str], float]]] = (
        defaultdict(list)
    )
    freq: Counter[str] = Counter()
    for document in view.documents:
        for sent in re.split(
            r"(?<!\b[A-Z]\.)(?<!\bDr\.)(?<!\bMr\.)(?<=[.?!])\s+(?=[A-Z0-9])", document
        ):
            raw = re.findall("[A-Za-z0-9]+", sent)
            normal = [root(v.upper()) for v in raw]
            freq.update(set(normal))
            for i, v in enumerate(raw):
                if (
                    v.isascii()
                    and v.isalpha()
                    and len(v) in sizes
                    and v.upper() not in GENERIC
                ):
                    before = normal[max(0, i - 15) : i][::-1]
                    after = normal[i + 1 : i + 16]
                    windows[len(v)].append(
                        (
                            v.upper(),
                            before,
                            after,
                            set(before + after),
                            float(v.istitle() or v.isupper()),
                        )
                    )
    guesses = {}
    for clue in view.clues:
        text = clue.text.split(" · ")[-1]
        first, blank, last = text.partition("___")
        l = [root(w) for w in tokens(first)][::-1]
        r = [root(w) for w in tokens(last)]
        target = set(l + r) - GENERIC
        scores: dict[str, float] = {}
        visible = set(tokens(clue.text))
        if target:
            importance = {
                w: 1 + math.log((1 + len(view.documents)) / (1 + freq[w]))
                for w in target
            }
            total = sum(importance.values())
            for word, left, right, context, caps in windows[len(clue.cells)]:
                matched = target.intersection(context)
                if not matched or word in visible:
                    continue
                # Weighted overlap plus evidence from contiguous phrases and local adjacency.
                cover = sum(importance[t] for t in sorted(matched)) / total
                chain = 0.0
                for q, d in ((l, left), (r, right)):
                    for j, (a, b) in enumerate(zip(q, d, strict=False)):
                        if a != b:
                            break
                        if a not in GENERIC:
                            chain += 1 / (j + 1)
                adjacent = sum(
                    1 / (i + 1)
                    for side in (left, right)
                    for i, t in enumerate(side[:5])
                    if t in matched
                )
                weight = (
                    cover
                    + 0.24 * adjacent
                    + 0.07 * caps
                    + (0.23 * chain if blank else 0.0)
                )
                if len(matched) == 1 and not chain and len(target) > 2 and cover < 0.4:
                    continue
                scores[word] = max(scores.get(word, 0), weight)
        guesses[clue.key] = sorted(
            ((score, t) for t, score in scores.items()), reverse=True
        )
    return guesses


def choose(
    remaining: list[Clue],
    options: dict[str, list[tuple[float, str]]],
    known: dict[tuple[int, int], str],
) -> tuple[Clue, str]:
    """Use only verified crossings. Equal evidence with no discriminator leads to a blank."""
    best = -1.0
    choice = (remaining[0], "")
    for clue in remaining:
        mask = [(i, known[c]) for i, c in enumerate(clue.cells) if c in known]
        matches = [
            (score, term)
            for score, term in options[clue.key]
            if len(term) == len(clue.cells)
            and all(term[i] == letter for i, letter in mask)
        ]
        if not matches:
            continue
        top, term = matches[0]
        gap = top - (matches[1][0] if len(matches) > 1 else 0)
        if gap < 0.06 or top < (0.38 if mask else 0.60):
            continue
        confidence = top + 0.35 * min(gap, 1.0) + 0.25 * len(mask)
        if confidence > best:
            choice = clue, term
            best = confidence
    return choice
