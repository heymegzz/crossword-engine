"""Assemble submission artifacts locally. Sending mail requires the applicant."""

import json
import shutil
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

from .experiment import (
    CHECKER,
    RUNS,
    TRAIN,
    audit,
    dates,
    dump,
    evaluate,
    official,
    restore,
    signature,
    verify_run,
)
from .publish import REPO, SITE, load, publish
from .report import SITE as URL
from .report import finding, report


def check_release(training: Path, folder: Path, submit: str) -> tuple[dict, list]:
    parent, state = restore(training)
    log = load(training / "improvement-log.json")
    run = verify_run(training, folder, dates(submit), "final")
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
    if len(log) != 5 or len(run["results"]) != 3:
        raise ValueError("Incomplete evaluation")
    prefix = {"final": "final", "rehearsal": "adaptive"}[run["kind"]]
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as temp:
        stage = Path(temp) / "submission"
        stage.mkdir()
        files = []
        for i in range(1, 4):
            src = folder / f"{prefix}-{i}.json"
            actual = load(src)
            if (
                actual["plays"] != run["results"][i - 1]["adaptive"]["plays"]
                or actual["news_date"] != run["dates"][i - 1]
            ):
                raise ValueError("Incorrect puzzle for evaluation")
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
        target_dir = out / "submission"
        if target_dir.exists():
            raise FileExistsError(
                "Existing release. Keep it sealed or choose a fresh staging directory."
            )
        for file in (archive, pdf, pdf.with_suffix(".md")):
            if (out / file.name).exists():
                raise FileExistsError(f"Existing artifact {file.name}")
        stage.rename(target_dir)
        for file in (archive, pdf, pdf.with_suffix(".md")):
            file.rename(out / file.name)
    if official([target_dir / f"{prefix}-{i}.json" for i in (1, 2, 3)]) != transcript:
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
        else "Historical rehearsal only. Regenerate after evaluation."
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


def recover_partial(target: Path, days: list[str]) -> None:
    if not target.exists():
        return
    receipt = target / "run.json"
    if receipt.exists():
        previous = load(receipt)
        if previous["dates"] != days or previous["kind"] != "final":
            raise ValueError("Incompatible calendar or run kind")
        if any(k in previous for k in ["results", "checksum", "summary"]):
            return
    elif any(target.iterdir()):
        raise ValueError("Unrecognised existing folder")
    target.rename(target.with_name("interrupted-" + uuid4().hex))


def inventory(folder: Path) -> dict[str, str]:
    return {
        str(p.relative_to(folder)): sha256(p.read_bytes()).hexdigest()
        for p in folder.rglob("*")
        if p.is_file() and p != folder / "seal.json"
    }


def sealed_bundle(out: Path, log: list, run: dict, folder: Path, user: dict) -> Path:
    out.mkdir(exist_ok=True, parents=True)
    destination = out / (
        "Submission-" + run["dates"][-1]
        if run["kind"] == "final"
        else "Practice-" + run["id"]
    )
    if destination.exists():
        seal = load(destination / "seal.json")
        if seal != {
            "experiment": run["checksum"],
            "files": inventory(destination),
            "profile": signature(user),
        }:
            raise ValueError("Existing package changed or belongs to another run")
        return destination
    with TemporaryDirectory(dir=out) as scratch:
        stage = Path(scratch) / "release"
        pack(stage, log, run, folder, user["name"])
        draft(stage, user, run)
        dump(
            stage / "seal.json",
            {
                "experiment": run["checksum"],
                "files": inventory(stage),
                "profile": signature(user),
            },
        )
        stage.rename(destination)
    return destination


def bind_sources(
    inputs: list[Path], ledger: list[dict], verified: dict, manifests: Path
) -> None:
    days = verified["dates"]
    if len(set(days)) != 3 or {load(p)["news_date"] for p in inputs} != set(days):
        raise ValueError("Source coverage mismatch")
    if (
        len(inputs) != 3
        or len(ledger) != 24
        or not all(
            row["verified"]
            and row["relationship_verified"]
            and not row["later_day_edit"]
            for row in ledger
        )
    ):
        raise ValueError("Missing or invalid publisher evidence")
    for f in inputs:
        p = load(f)
        for w in p["words"]:
            manifest = verified["results"][days.index(p["news_date"])]["adaptive"]
            claim = manifest["evidence"][w["id"]]
            record = load(manifests / f"manifest-{days.index(p['news_date']) + 1}.json")
            facts = next(x for x in record["sources"] if x["url"] == claim["url"])
            if not any(
                r["puzzle"] == p["puzzle_id"]
                and r["word"] == w["id"]
                and r["url"] == w["source"]["url"]
                and r["published"][:10] == p["news_date"]
                and r["published"] == claim["published"]
                and r["modified"] == claim["modified"]
                and r["content_hash"] == facts["content_hash"]
                and r["source_id"] == claim["source_id"]
                and claim["span_hash"] in r["matched_spans"]
                for r in ledger
            ):
                raise ValueError("Source record missing from second audit")


def finalize(
    submit: str,
    training: Path = RUNS / "training",
    target: Path = RUNS / "final",
    site: Path = SITE,
    profile: Path = Path("private/candidate.json"),
) -> None:
    days = dates(submit)
    parent, _ = restore(training)
    if training == RUNS / "training":
        public = load(site / "data" / "training.json")
        if (
            public["checksum"] != parent["checksum"]
            or public["frozen"] != parent["frozen"]
        ):
            raise ValueError("Frozen training differs from the published experiment")
    if not CHECKER.is_file():
        raise ValueError("Missing original checker")
    user = load(profile)
    out = Path(user["outputs"])
    audit(training)
    recover_partial(target, days)
    if not target.exists():
        evaluate(training, target, submit)
    verified = verify_run(training, target, days, "final")
    from scripts.verify_sources import audit_sources

    sources = target / "source-audit.json"
    inputs = sorted(target.glob("final-*.json"))
    if (
        not sources.is_file()
        or len(load(sources)) != 24
        or not all(
            r["verified"] and r["relationship_verified"] and not r["later_day_edit"]
            for r in load(sources)
        )
    ):
        audit_sources(inputs, sources)
    bind_sources(inputs, load(sources), verified, target)
    run, log = check_release(training, target, submit)
    audit(target)
    out = sealed_bundle(out, log, run, target, user)
    archive = out / "submission.zip"
    # The personalized report, improvement log and email stay in the private package.
    with TemporaryDirectory(dir=site.parent) as preview:
        draft_site = Path(preview)
        publish(training, target, draft_site)
        api = draft_site / "data"
        shutil.copyfile(sources, api / "final-sources.json")
        (api / "final-check.txt").write_text((target / "checker.txt").read_text())
        with ZipFile(draft_site / "submission.zip", "w", compression=ZIP_DEFLATED) as z:
            for p in inputs:
                z.write(p, p.name)
        if load(api / "index.json")["puzzles"][0]["date"] != days[-1]:
            raise ValueError("Inconsistent edition")
        for item in draft_site.rglob("*"):
            if item.is_file():
                dest = site / item.relative_to(draft_site)
                dest.parent.mkdir(parents=True, exist_ok=True)
                item.replace(dest)
    for path in [site / "data", site / "data/answers", site / "data/players"]:
        for i in (1, 2, 3):
            (path / f"adaptive-{i}.json").unlink(missing_ok=True)
    print(
        f"Verified {archive}. Inspect the PDF and publish the generated docs directory."
    )
