"""Independent check against current publisher records. Operates only on selected source URLs."""

import json
import re
import ssl
import time
from argparse import ArgumentParser
from collections import Counter
from datetime import UTC, datetime
from datetime import datetime as Clock
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen

import certifi

from crossword.content import candidates, prove
from crossword.experiment import dump, signature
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
        + "&_fields=id,date,date_gmt,modified,modified_gmt,title,link,categories,content"
    )
    for n in range(3):
        time.sleep(0.85 + 2 * n)
        try:
            with urlopen(
                path,
                context=ssl.create_default_context(cafile=certifi.where()),
                timeout=16,
            ) as response:
                if not response.geturl().startswith(BASE):
                    raise ValueError("Non-publisher redirect")
                data = response.read(2_000_001)
                if len(data) > 2_000_000:
                    raise ValueError("Metadata exceeds size limit")
                posts = [a for a in json.loads(data) if a.get("link") == url]
                if len(posts) != 1:
                    raise ValueError("Missing or ambiguous dispatch")
                return posts[0]
        except OSError as err:
            if n == 2 or getattr(err, "code", 500) < 500:
                raise
    raise RuntimeError("Publisher unavailable")


def audit_sources(files: list[Path], dest: Path) -> None:
    records = []
    seen = {}
    if dest.exists():
        prev = load(dest)
        if prev and all(row["verified"] for row in prev):
            raise FileExistsError(
                "Preserve the verified audit. Pick a new destination."
            )
        from uuid import uuid4

        dest.rename(dest.with_name(f"partial-{uuid4()}.json"))
    if not files:
        raise ValueError("Expected puzzles")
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
                if item.source() != w["source"] or item.topic != w["topic"]:
                    raise ValueError("Source or access changed")
                matches = [
                    c
                    for c in candidates(item, Counter())
                    if c.answer == w["answer"] and c.clue == w["clue"]
                ]
                if not matches or not all(prove(c) for c in matches):
                    raise ValueError("Evidence relation no longer reproducible")
                index = int(p["puzzle_id"].rsplit("-", 1)[1])
                manifest = file.parent / f"manifest-{index}.json"
                if not manifest.exists():
                    prefix = (
                        "training"
                        if p["puzzle_id"].startswith("round")
                        else "final"
                        if p["puzzle_id"].startswith("final")
                        else "demo"
                    )
                    manifest = Path("docs/data/provenance") / prefix / manifest.name
                record_in_corpus = next(
                    (r for r in load(manifest)["sources"] if r["url"] == url), None
                )
                expected = signature([item.title, item.body])
                if (
                    not record_in_corpus
                    or record_in_corpus.get("content_hash") != expected
                    or record_in_corpus["published"] != item.posted
                    or record_in_corpus["modified"] != item.modified
                    or item.identity != record_in_corpus["publisher_id"]
                ):
                    raise ValueError("Archived evidence changed since receipt")
                record = {
                    "url": url,
                    "published": item.posted,
                    "modified": change.isoformat(),
                    "later_day_edit": change.date().isoformat() != item.day,
                    "checked": Clock.now(IST).isoformat(),
                    "verified": True,
                    "source_id": item.identity,
                    "content_hash": expected,
                    "matched_spans": [c.evidence()["span_hash"] for c in matches],
                    "relationship_verified": True,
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
