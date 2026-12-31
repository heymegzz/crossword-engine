"""Small, rate-limited editions of English Akashvani dispatches. Raw text stays local."""

import html
import json
import logging
import re
import ssl
import time
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

import certifi
from bs4 import BeautifulSoup

IST = ZoneInfo("Asia/Kolkata")
BASE = "https://newsonair.gov.in/"
FEED = (
    BASE
    + "wp-json/wp/v2/posts?after={0}T00:00:00&before={0}T23:59:59&per_page=100&categories=11,384,382,9,10,33,39,41706,43,12,388,37&_fields=title,date,date_gmt,link,categories,content"
)
CACHE = Path(".cache")
SPORT = "sports"
ART = "entertainment"
NEWS = "current_affairs"
TOPICS = (SPORT, ART, NEWS, "other")


@dataclass(frozen=True)
class Article:
    url: str
    title: str
    posted: str
    topic: str
    body: str

    @property
    def day(self) -> str:
        return datetime.fromisoformat(self.posted).astimezone(IST).date().isoformat()

    def source(self) -> dict[str, str]:
        return {"title": self.title, "url": self.url, "published_date": self.day}


def clean(s: str) -> str:
    return " ".join(s.replace("\u200b", "").split())


def classify(title: str, sections: list[int]) -> str:
    subject = title.lower()
    if 11 in sections or re.search(
        r"\b(sports?|championships?|athletes?|cricket|football|hockey|chess|olympic\w*|medals?|tournament|badminton|kabaddi|tennis|paralympic\w*|squash|khelo|boxing|ipl|bcci|weightlifting)\b",
        subject,
    ):
        return SPORT
    if (
        re.search(
            r"\b(music\w*|films?|filmmakers?|cinema\w*|concert|singers?|actors?|actress|danc\w+|theatre|iffi|movies?|bollywood|artistes?|musicians?|documentary|ott|orchestra|drama|hollywood|songs?|comedy|celebrities)\b",
            subject,
        )
        or 384 in sections
    ):
        return ART
    if (
        re.search(
            r"\b(culture|tourism|heritage|wildlife|festival|yoga|wild|health|medical|hospital|weather|tiger|forest|food|pilgrimage|temple|crafts|exhibition|literature|museum|poet|poetry|cold|fog|rain|snow|disease|earthquake)\b",
            subject,
        )
        or 43 in sections
    ):
        return "other"
    return NEWS


def request(day: str) -> bytes:
    url = FEED.format(day)
    for retry in range(2):
        time.sleep(0.55)
        try:
            req = Request(
                url,
                headers={"User-Agent": "CrosswordEngine/1.0 (student research)"},
            )
            with urlopen(
                req,
                timeout=16,
                context=ssl.create_default_context(cafile=certifi.where()),
            ) as response:
                raw = response.read(4_000_001)
                if len(raw) > 4_000_000:
                    raise ValueError("Oversized response")
                return raw
        except OSError as err:
            logging.getLogger(__name__).warning("%s %s", url, err)
            if getattr(err, "code", 500) < 500 or retry:
                raise
            time.sleep(2)
    raise RuntimeError("Network unavailable")


def parse(post: dict, day: str) -> Article:
    url = post["link"]
    if (
        urlsplit(url).netloc != "newsonair.gov.in"
        or not url.startswith(BASE)
        or not url.isascii()
        or "%" in url
    ):
        raise ValueError("Unsupported link")
    local = datetime.fromisoformat(post["date"]).replace(tzinfo=IST)
    utc = datetime.fromisoformat(post["date_gmt"]).replace(tzinfo=UTC)
    if local != utc or local.date().isoformat() != day:
        raise ValueError("Inconsistent publication date")
    title = clean(html.unescape(post["title"]["rendered"]))
    body = clean(
        BeautifulSoup(post["content"]["rendered"], "html.parser").get_text(" ")
    )
    if (
        len(body) < 160
        or len(re.findall("[A-Za-z]", body)) < len(body) * 0.55
        or len(title) < 20
    ):
        raise ValueError("Incomplete or non-English")
    return Article(
        url, title, local.isoformat(), classify(title, post["categories"]), body
    )


def edition(day: str) -> list[Article]:
    if (
        date.fromisoformat(day) >= datetime.now(IST).date()
        or date.fromisoformat(day).isoformat() != day
    ):
        raise ValueError("Choose a completed day in IST (YYYY-MM-DD)")
    CACHE.mkdir(exist_ok=True)
    path = CACHE / f"{day}.air"
    raw = path.read_bytes() if path.exists() else request(day)
    stories: list[Article] = []
    seen: set[str] = set()
    for post in json.loads(raw):
        try:
            a = parse(post, day)
        except (ValueError, KeyError, TypeError) as err:
            logging.getLogger(__name__).debug("Skipped %s", err)
            continue
        key = re.sub("[^a-z]", "", a.title.lower())
        prefix = re.sub("[^a-z]", "", a.body.lower())[:160]
        if not seen.intersection((a.url, key, prefix)):
            stories.append(a)
            seen.update((a.url, key, prefix))
    if len(stories) < 9:
        raise ValueError(
            f"{day}: only {len(stories)} verified articles. Check Akashvani coverage and try again."
        )
    if not path.exists():
        from tempfile import NamedTemporaryFile

        with NamedTemporaryFile(dir=CACHE, delete=False) as tmp:
            tmp.write(raw)
        Path(tmp.name).replace(path)
    return stories
