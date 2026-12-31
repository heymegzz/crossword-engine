"""Extractive clues. Each blank has a reproducible line number and token offset."""

import re
from dataclasses import dataclass

from .news import Article, clean

LEXICON = {
    "Country": "india japan china nepal bhutan germany france brazil spain italy canada england mexico sweden ireland russia ukraine pakistan oman iran israel egypt qatar australia maldives vietnam taiwan thailand malaysia kenya namibia zambia ghana turkey turkiye nigeria argentina indonesia peru belgium morocco poland austria norway syria denmark bangladesh myanmar greece portugal finland kuwait lebanon",
    "City": "delhi mumbai pune patna ranchi bhopal chennai kolkata indore srinagar lucknow jaipur kohima raipur gangtok bengaluru dhaka nagpur london paris tokyo beijing seoul sydney berlin miami madrid moscow rome shanghai dubai rajkot jammu guwahati ahmedabad shillong imphal agartala chandigarh surat varanasi kochi shimla",
    "State": "assam punjab bihar odisha kerala gujarat keralam sikkim goa haryana tripura nagaland mizoram manipur telangana karnataka meghalaya rajasthan",
    "Sport": "squash golf hockey tennis football cricket boxing archery wrestling cycling shooting chess kabaddi athletics rugby skating",
    "Metal": "gold silver bronze copper steel iron",
    "Industry": "coal power energy aviation banking shipping textiles tourism defence telecom railways aviation mining exports trade",
    "On screen": "cinema film films movies drama comedy series thriller",
    "Weather": "fog cold rain heat snow storm cyclone winter showers rainfall",
    "Currency": "rupee rupees dollar dollars euro euros yen pound pounds",
    "Office": "minister president governor mayor chairman captain coach speaker judge chancellor",
    "Company": "amazon apple microsoft google samsung tesla indigo infosys netflix",
    "River": "ganga yamuna kaveri indus godavari teesta",
    "Event": "summit festival olympics games election elections polls talks meeting parade concert",
    "Space": "moon space lunar mars orbit nasa isro rocket satellite solar",
    "Transport": "rail metro train trains bus buses flight flights airport port road ships vessel highway bridge",
    "Environment": "water air forest forests wildlife tigers tiger elephant leopard climate ocean river pollution",
}
HINT = {w.upper(): k for k, words in LEXICON.items() for w in words.split()}
STOP = set(
    """the and but for with from about after before this that these those other has had have was were they their them there been being are can its into will who his her our she which when where while here now said say says told also today yesterday tomorrow last first new next some any all more most over than out per not may only among between during above under through due both day days year years month months week weeks one two three four five six seven eight nine ten time times around against lakh crore thursday monday tuesday wednesday friday saturday sunday december january february march april june july august september october november shri smt india indian union national state chief minister government prime home international world mr mrs whilst held calls across holds chair chairs meets meet meeting inaugurates visit visits paid pays launches launch take takes part end ends concludes opens begins set gives flags up announces address addresses addressed attend make made its had along down get put his high till off come comes hold added would could should been about fully among since another much many still such during people govt several like what how our all soon every according during including news pic read click source air akashvani photo file court case killed injured died dead death toll accident blood attack suicide bomb blast arrest killed injuries rape violence victims""".upper().split()
)
SENSITIVE = re.compile(
    r"\b(killed|death|deaths|dead|dies|blast|injured|assault|rape|suicide|murder|terrorist|victims|tragedy|fatal|condoles|massacre)\b",
    re.IGNORECASE,
)
TOKEN = re.compile(r"(?<![\w-])[A-Za-z]+(?![\w-])")


def lines(a: Article) -> list[str]:
    return [a.title, *re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", a.body)[:6]]


def folded(text: str) -> str:
    return re.sub("[^A-Z]", "", text.upper())


@dataclass(frozen=True)
class Pair:
    answer: str
    clue: str
    article: Article
    depth: str
    line: int
    offset: int
    quality: float

    def evidence(self) -> dict:
        return {
            "url": self.article.url,
            "published": self.article.posted,
            "depth": self.depth,
            "line": self.line,
            "offset": self.offset,
            "quality": self.quality,
        }


def extract(items: list[Article]) -> list[Pair]:
    pool: dict[tuple[str, str, str], Pair] = {}
    for a in items:
        if SENSITIVE.search(a.title):
            continue
        heads = {t.upper() for t in TOKEN.findall(a.title)}
        for i, line in enumerate(lines(a)):
            if SENSITIVE.search(line) or "http" in line or "@" in line:
                continue
            tokens = list(TOKEN.finditer(line))
            for j, m in enumerate(tokens):
                word = m.group().upper()
                hint = HINT.get(word)
                if word == "BRIDGE" and j and tokens[j - 1].group().lower() == "to":
                    continue
                if word == "GAMES" and "game" in line.lower().replace("games", ""):
                    continue
                if not 3 <= len(word) <= 9 or word in STOP or len(set(word)) < 3:
                    continue
                named = (
                    m.group().istitle()
                    and (j > 0 or word in heads)
                    and not word.endswith("ING")
                )
                if not hint and (
                    not named or len(word) < 4 or (i and word not in heads and j == 0)
                ):
                    continue
                # Keep the context contiguous, breaking at natural phrase boundaries.
                width = 10 if i else 13
                start = max(0, min(j - 4, len(tokens) - width))
                end = min(start + width, len(tokens))
                if start and len(tokens[start].group()) < 2:
                    continue
                if len(tokens) < 5 or (i and not hint and word not in heads and j > 18):
                    continue
                left = 0 if start == 0 else tokens[start].start()
                right = len(line) if end == len(tokens) else tokens[end - 1].end()
                phrase = clean(
                    line[left : m.start()] + "___" + line[m.end() : right]
                ).strip(" ,;:.–—")
                if (
                    len(phrase) > 100
                    or len(phrase) < 20
                    or phrase.count("(") != phrase.count(")")
                    or re.search(
                        r"\b(?:a|an|and|for|with|in|on|the|to|of|at|by|from|as|over|after|will|is|has|its|their|that|under|into|or|was|during|his|her|through|between)$",
                        phrase,
                        re.IGNORECASE,
                    )
                ):
                    continue
                if i and not (heads - STOP - {word}).intersection(
                    t.upper() for t in TOKEN.findall(phrase)
                ):
                    continue
                if (
                    i
                    and not hint
                    and word not in heads
                    and not any(
                        t.istitle() and t.upper() not in STOP
                        for t in TOKEN.findall(phrase)
                    )
                ):
                    continue
                if start:
                    phrase = "… " + phrase
                if end < len(tokens):
                    phrase += " …"
                clue = (hint + " · " if hint else "") + phrase
                if (
                    word in folded(clue)
                    or len(set(re.findall("[a-z]{4,}", phrase.lower()))) < 2
                ):
                    continue
                depth = "headline" if not i else "echo" if word in heads else "detail"
                quality = round(
                    1.0 * bool(hint)
                    + 0.6 * (not start)
                    + 0.9 * (end == len(tokens))
                    + 0.3 * (4 <= len(word) <= 7)
                    - 0.2 * bool(re.search(r"Shri|Smt|Minister", clue)),
                    2,
                )
                pair = Pair(word, clue, a, depth, i, m.start(), quality)
                key = (a.url, word, depth)
                if key not in pool or pool[key].quality < quality:
                    pool[key] = pair
    return sorted(pool.values(), key=lambda c: -c.quality)
