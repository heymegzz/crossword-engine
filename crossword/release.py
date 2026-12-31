"""Assemble submission artifacts locally. Sending mail requires the applicant."""

import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from .experiment import (
    CHECKER,
    RUNS,
    TRAIN,
    audit,
    dates,
    evaluate,
    official,
    restore,
    signature,
)
from .publish import REPO, SITE, load, publish
from .report import SITE as URL
from .report import finding, report


def check_release(training: Path, folder: Path, submit: str) -> tuple[dict, list]:
    parent, state = restore(training)
    log = load(training / "improvement-log.json")
    run = load(folder / "run.json")
    if (
        run.get("kind") != "final"
        or run.get("dates") != dates(submit)
        or run.get("parent") != parent["id"]
        or run.get("frozen") != signature(state)
    ):
        raise ValueError("Wrong experiment, checkpoint or submission date")
    if len(run["results"]) != 3 or [r["news_date"] for r in log] != TRAIN:
        raise ValueError("Incomplete records")
    for i, row in enumerate(run["results"], 1):
        manifest = load(folder / f"manifest-{i}.json")
        if (
            row["news_date"] != run["dates"][i - 1]
            or manifest["corpus"] != row["corpus"]
            or signature(manifest["sources"]) != row["corpus"]
        ):
            raise ValueError("Date or source mismatch")
        sources = {a["url"]: a for a in manifest["sources"]}
        for arm, prefix in [("adaptive", "final"), ("baseline", "baseline")]:
            identity = f"{prefix}-{i}"
            puzzle = load(folder / f"{identity}.json")
            if (
                puzzle["puzzle_id"] != identity
                or puzzle["news_date"] != row["news_date"]
                or puzzle["plays"] != row[arm]["plays"]
            ):
                raise ValueError("Inconsistent puzzle or plays")
            for word in puzzle["words"]:
                item = word["source"]
                if (
                    not item.items() <= sources[item["url"]].items()
                    or row[arm]["evidence"][word["id"]]["url"] != item["url"]
                ):
                    raise ValueError("Source mismatch")
    return run, log


def pack(out: Path, log: list, run: dict, folder: Path, name: str) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as temp:
        stage = Path(temp) / "submission"
        stage.mkdir()
        files = []
        for i in range(1, 4):
            src = folder / f"final-{i}.json"
            target = stage / src.name
            shutil.copyfile(src, target)
            if target.read_bytes() != src.read_bytes():
                raise ValueError("Transfer failed")
            files.append(target)
        log_file = stage / "improvement-log.json"
        log_file.write_text(
            json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
        if len(load(log_file)) != 5:
            raise ValueError("Incomplete learning log")
        pdf = report(Path(temp), name, log, run)
        shutil.copyfile(pdf, stage / pdf.name)
        transcript = official(files)
        (stage / "validation-results.txt").write_text(transcript)
        archive = Path(temp) / "submission.zip"
        with ZipFile(archive, "w", compression=ZIP_DEFLATED) as z:
            for f in sorted(stage.iterdir()):
                z.write(f, f.name)
        with ZipFile(archive) as z:
            if (
                z.testzip()
                or len(z.namelist()) != 6
                or any(z.read(f.name) != f.read_bytes() for f in stage.iterdir())
            ):
                raise ValueError("Submission archive mismatch")
        for file in (archive, pdf, pdf.with_suffix(".md")):
            file.replace(out / file.name)
        target_dir = out / "submission"
        if target_dir.exists():
            if {f.name for f in target_dir.iterdir()} != {
                f.name for f in stage.iterdir()
            }:
                raise ValueError("Existing submission directory has extra files")
            for f in stage.iterdir():
                f.replace(target_dir / f.name)
        else:
            stage.replace(target_dir)
    if official([target_dir / f"final-{i}.json" for i in (1, 2, 3)]) != transcript:
        raise ValueError("Validation mismatch after copying")
    print(transcript)
    return out / "submission.zip"


def draft(out: Path, user: dict, run: dict) -> None:
    formal = run["kind"] == "final"
    status = (
        ""
        if formal
        else "PRIVATE DRAFT • Wait for the three unseen dates and regenerate before sending.\n\n"
    )
    result = (
        finding(run)
        if formal
        else "The creator changed its grid choice in four of the five training rounds as it learned from guesses."
    )
    first = user["recipient"].split("@")[0].capitalize()
    body = f"""{status}To: {user["recipient"]}
Subject: {user["subject"]}

Hi {first},

I built Crosspress, a news crossword creator that learns how to keep three different readers in the five-to-six range. {result}

Play and inspect the rounds: {URL}
Code and setup: {REPO}

I've attached the three puzzles with gameplay, the five-round improvement log, the one-page report and the checker output.

Best,
{user["name"]}
"""
    (out / ("Email.txt" if formal else "Draft-email.txt")).write_text(
        body, encoding="utf8"
    )


def finalize(
    submit: str,
    training: Path = RUNS / "training",
    target: Path = RUNS / "final",
    site: Path = SITE,
    profile: Path = Path("private/candidate.json"),
) -> None:
    days = dates(submit)
    restore(training)
    if not CHECKER.is_file():
        raise ValueError("Missing original checker")
    user = load(profile)
    out = Path(user["outputs"])
    audit(training)
    if (
        target.exists()
        and (target / "run.json").is_file()
        and "results" not in load(target / "run.json")
    ):
        interrupted = load(target / "run.json")
        if interrupted["dates"] != days or interrupted["kind"] != "final":
            raise ValueError("Unexpected partial experiment")
        target.rename(target.with_name("interrupted-" + interrupted["id"]))
    if not target.exists():
        evaluate(training, target, submit)
    elif "results" not in load(target / "run.json"):
        raise ValueError(
            "Interrupted run. Preserve diagnostics before retrying with the same dates and cached inputs."
        )
    from scripts.verify_sources import audit_sources

    sources = target / "source-audit.json"
    inputs = sorted(target.glob("final-*.json"))
    if (
        not sources.is_file()
        or len(load(sources)) != 24
        or not all(r["verified"] for r in load(sources))
    ):
        audit_sources(inputs, sources)
    ledger = load(sources)
    for f in inputs:
        p = load(f)
        for w in p["words"]:
            if not any(
                r["puzzle"] == p["puzzle_id"]
                and r["word"] == w["id"]
                and r["url"] == w["source"]["url"]
                and r["published"][:10] == p["news_date"]
                for r in ledger
            ):
                raise ValueError("Source record missing from second audit")
    run, log = check_release(training, target, submit)
    audit(target)
    archive = pack(out, log, run, target, user["name"])
    draft(out, user, run)
    publish(training, target, site)
    shutil.copyfile(sources, site / "data" / "final-sources.json")
    shutil.copyfile(archive, site / "submission.zip")
    (site / "data" / "final-check.txt").write_text((target / "checker.txt").read_text())
    if load(site / "data/index.json")["puzzles"][0]["date"] != days[-1]:
        raise ValueError("Site is out of sync")
    print(f"Verified {archive}. Review the PDF and deploy the updated docs directory.")
