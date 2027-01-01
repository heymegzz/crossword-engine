"""Small, rate-limited editions of English Akashvani dispatches. Raw text stays local."""

import hashlib
import html
import json
import logging
import os
import re
import ssl
import time
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

import certifi
from bs4 import BeautifulSoup

from .beats import ART, NEWS, SECTIONS, SPORT, TOPICS, classify

__all__ = [
    "ART",
    "BASE",
    "CACHE",
    "FEED",
    "IST",
    "NEWS",
    "SECTIONS",
    "SPORT",
    "TOPICS",
    "Article",
    "classify",
    "clean",
    "edition",
    "eligible",
    "parse",
]

IST = ZoneInfo("Asia/Kolkata")
BASE = "https://newsonair.gov.in/"
FEED = (
    BASE
    + "wp-json/wp/v2/posts?after={0}T00:00:00&before={0}T23:59:59&per_page=100&categories="
    + ",".join(map(str, SECTIONS))
    + "&_fields=id,title,date,date_gmt,modified,modified_gmt,link,categories,content"
)
CACHE = Path(".cache/v2")


@dataclass(frozen=True)
class Article:
    url: str
    title: str
    posted: str
    topic: str
    body: str
    sections: tuple[int, ...] = ()
    modified: str = ""
    identity: int = 0
    received: str = ""

    @property
    def day(self) -> str:
        return datetime.fromisoformat(self.posted).astimezone(IST).date().isoformat()

    def source(self) -> dict[str, str]:
        return {"title": self.title, "url": self.url, "published_date": self.day}


def clean(s: str) -> str:
    return " ".join(s.replace("\u200b", "").split())


def eligible(day: str, official: bool = False) -> None:
    from .experiment import RESERVED

    today = datetime.now(IST).date()
    if date.fromisoformat(day) >= today or date.fromisoformat(day).isoformat() != day:
        raise ValueError("Choose a complete Indian publication day")
    if day in RESERVED and (not official or today != date(2027, 1, 3)):
        raise ValueError("Reserved edition is locked")


def request(day: str, page: int = 1, *, official: bool = False) -> tuple[bytes, int]:
    eligible(day, official)
    if page not in (1, 2):
        raise ValueError("Page outside daily budget")
    url = FEED.format(day) + f"&page={page}"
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
                if not response.geturl().startswith(BASE):
                    raise ValueError("Unexpected redirect")
                raw = response.read(4_000_001)
                if len(raw) > 4_000_000:
                    raise ValueError("Oversized response")
                return raw, int(response.headers.get("X-WP-TotalPages", "1"))
        except OSError as err:
            logging.getLogger(__name__).warning("%s %s", url, err)
            if getattr(err, "code", 500) < 500 or retry:
                raise
            time.sleep(2)
    raise RuntimeError("Network unavailable")


def stamp(iso: str, zone) -> datetime:
    value = datetime.fromisoformat(iso)
    if value.tzinfo and value.utcoffset() != value.astimezone(zone).utcoffset():
        raise ValueError("Invalid zone")
    return value.replace(tzinfo=zone)


def parse(post: dict, day: str) -> Article:
    url = post["link"]
    if (
        urlsplit(url).netloc != "newsonair.gov.in"
        or not url.startswith(BASE)
        or not url.isascii()
        or "%" in url
    ):
        raise ValueError("Unsupported link")
    local = stamp(post["date"], IST)
    utc = stamp(post["date_gmt"], UTC)
    if local != utc or local.date().isoformat() != day:
        raise ValueError("Inconsistent publication date")
    title = clean(html.unescape(post["title"]["rendered"]))
    if post["content"].get("protected"):
        raise ValueError("Restricted")
    changed = stamp(post.get("modified", post["date"]), IST)
    global_change = stamp(post.get("modified_gmt", post["date_gmt"]), UTC)
    if changed != global_change or changed < local or changed.date() != local.date():
        raise ValueError("Conflicting update times or later-day edit")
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
        url,
        title,
        local.isoformat(),
        classify(title, post["categories"], body),
        body,
        tuple(sorted(post["categories"])),
        changed.isoformat(),
        int(post.get("id", 0)),
    )


def snapshot(day: str, *, official: bool = False, offline: bool = False) -> dict:
    eligible(day, official)
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{day}.json"
    if path.exists():
        stored = json.loads(path.read_bytes())
        raw = stored["posts"]
        if (
            stored["day"] != day
            or stored["query"] != FEED.format(day)
            or stored["digest"] != checksum(raw)
        ):
            raise ValueError(
                "Corrupt or mismatched news snapshot. Preserve it for inspection."
            )
        return stored
    if offline:
        raise ValueError(f"Missing cached edition {day} for offline demonstration")
    articles = []
    pages = 1
    for n in (1, 2):
        if n > pages:
            break
        payload, pages = request(day, n, official=official)
        records = json.loads(payload)
        if not isinstance(records, list) or len(records) > 100:
            raise ValueError("Bad edition page")
        articles.extend(records)
    snapshot_data = {
        "day": day,
        "query": FEED.format(day),
        "pages": min(pages, 2),
        "available": pages,
        "received": datetime.now(IST).isoformat(),
        "posts": articles,
        "digest": checksum(articles),
    }
    stories(snapshot_data, day)
    with NamedTemporaryFile(dir=CACHE, delete=False) as tmp:
        tmp.write(json.dumps(snapshot_data).encode())
        tmp.flush()
        os.fsync(tmp.fileno())
    staged = Path(tmp.name)
    try:
        os.link(staged, path)
    except FileExistsError:
        return snapshot(day, official=official, offline=True)
    finally:
        staged.unlink()
    return snapshot_data


def checksum(posts: list) -> str:
    return hashlib.sha256(json.dumps(posts, sort_keys=True).encode()).hexdigest()


def stories(batch: dict, day: str) -> list[Article]:
    from dataclasses import replace

    results = []
    seen: set[str] = set()
    for post in batch["posts"]:
        try:
            item = replace(parse(post, day), received=batch["received"])
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            logging.getLogger(__name__).debug("Rejected %s", e)
            continue
        keys = {
            item.url,
            re.sub("[^a-z]", "", item.title.lower()),
            re.sub("[^a-z]", "", item.body.lower())[:160],
        }
        if not keys.intersection(seen):
            results.append(item)
            seen.update(keys)
    if len(results) < 9:
        raise ValueError(
            f"{day}: only {len(results)} distinct verified English articles. Inspect coverage or retry later."
        )
    return sorted(results, key=lambda a: a.url)


def edition(
    day: str, *, official: bool = False, offline: bool = False
) -> list[Article]:
    return stories(snapshot(day, official=official, offline=offline), day)
