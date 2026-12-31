"""Independent check against current publisher records. Operates only on selected source URLs."""

import json
import re
import ssl
import time
from argparse import ArgumentParser
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen

import certifi

from crossword.experiment import dump
from crossword.news import BASE, IST, parse
from crossword.publish import load


def metadata(url: str) -> dict:
    slug = urlsplit(url).path.strip("/")
    if url != BASE + slug + "/" or not re.fullmatch("[A-Za-z0-9-]{1,400}", slug):
        raise ValueError("Unrecognised source URL")
    path = (
        BASE
        + "wp-json/wp/v2/posts?slug="
        + slug
        + "&_fields=date,date_gmt,modified,modified_gmt,title,link,categories,content"
    )
    time.sleep(0.85)
    with urlopen(
        path, context=ssl.create_default_context(cafile=certifi.where()), timeout=18
    ) as reply:
        posts = json.loads(reply.read(2_000_000))
        posts = [post for post in posts if post.get("link") == url]
        if len(posts) != 1:
            raise ValueError("Article no longer resolves uniquely")
        return posts[0]


def audit_sources(files: list[Path], dest: Path) -> None:
    records = []
    seen = {}
    for file in files:
        p = load(file)
        for w in p["words"]:
            url = w["source"]["url"]
            try:
                if url not in seen:
                    seen[url] = metadata(url)
                post = seen[url]
                item = parse(post, p["news_date"])
                change = (
                    datetime.fromisoformat(post["modified_gmt"])
                    .replace(tzinfo=UTC)
                    .astimezone(IST)
                )
                if item.source() != w["source"]:
                    raise ValueError("Source changed")
                if w["answer"] not in re.findall(
                    "[A-Z]+", (item.title + " " + item.body).upper()
                ):
                    raise ValueError("Evidence changed")
                record = {
                    "url": url,
                    "published": item.posted,
                    "modified": change.isoformat(),
                    "later_day_edit": change.date().isoformat() != item.day,
                    "verified": True,
                }
            except (OSError, ValueError, KeyError) as err:
                record = {"url": url, "error": str(err), "verified": False}
            records.append({"puzzle": p["puzzle_id"], "word": w["id"], **record})
        dump(dest, records)
        print(file.name, len(records), sum(r["verified"] for r in records), flush=True)
    if not records or not all(r["verified"] for r in records):
        raise ValueError(f"Review discrepancies in {dest}")


if __name__ == "__main__":
    cli = ArgumentParser()
    cli.add_argument("puzzles", type=Path, nargs="+")
    cli.add_argument("--out", type=Path, required=True)
    opts = cli.parse_args()
    audit_sources(opts.puzzles, opts.out)
