"""Deterministic portfolio comparison. Evaluation cannot call the state updater."""

import hashlib
import json
import subprocess
import sys
import time
from dataclasses import asdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

from .content import extract, prove
from .grid import Layout, Puzzle, portfolio, validate
from .news import IST, Article, edition
from .policy import PRIOR, State, metrics, rank, select, update
from .scoring import play, review

TRAIN = [f"2026-12-{i}" for i in (16, 18, 22, 23, 24)]
RESERVED = ["2026-12-31", "2027-01-01", "2027-01-02"]
DEMO = ["2026-12-07", "2026-12-09", "2026-12-26"]
DEV = ["2026-12-12", "2026-12-14", "2026-12-15"]
RUNS = Path("runs")
SEED = 73
COUNT = 100
CHECKER = Path("private/starter/check_puzzle.py")


def dump(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    temp.replace(path)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def signature(data: Any) -> str:
    return digest(json.dumps(data, sort_keys=True).encode())


def freeze() -> dict:
    here = Path(__file__).parent
    files = {
        f.name: digest(f.read_bytes())
        for f in sorted(here.glob("*.py"))
        if f.name not in {"publish.py", "report.py", "__main__.py", "release.py"}
    }
    return {
        "implementation": files,
        "reader": files["reader.py"],
        "prior": PRIOR,
        "seed": SEED,
        "limit": COUNT,
        "model": "beta-attempt-v1",
        "reader_model": "lexical-window-v1",
        "timezone": "Asia/Kolkata",
    }


def revision() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"], check=False, capture_output=True, text=True
    )
    return result.stdout.strip() if not result.returncode else "unversioned"


def official(files: list[Path], checker: Path = CHECKER) -> str:
    if not checker.is_file():
        raise FileNotFoundError(f"Place the original check_puzzle.py at {checker}")
    if (
        digest(checker.read_bytes())
        != "f58904bcb1d9f8ab0527a071b03c24d5f310ffdf72af5cc2318b51d5abd18d1b"
    ):
        raise ValueError("Checker differs from the supplied original")
    result = subprocess.run(
        [sys.executable, str(checker.resolve()), *[p.name for p in files]],
        cwd=files[0].parent,
        check=False,
        capture_output=True,
        text=True,
        timeout=20,
    )
    if result.returncode or len(
        [line for line in result.stdout.splitlines() if line.startswith("PASS ")]
    ) != len(files):
        raise ValueError("Checker failed: " + result.stdout + result.stderr)
    return result.stdout


def verify(p: Puzzle, items: list[Article], layout: Layout) -> None:
    validate(p)
    review(p)
    records = {a.url: a for a in items}
    if len({w["source"]["url"] for w in p["words"]}) != 8:
        raise ValueError("Repeated article")
    for w in p["words"]:
        pair = layout.pairs[w["id"]]
        article = records[w["source"]["url"]]
        if (
            not prove(pair)
            or pair.article != article
            or w["source"] != article.source()
            or pair.answer != w["answer"]
            or pair.clue != w["clue"]
            or w["topic"] != article.topic
        ):
            raise ValueError("Provenance mismatch")


def run_board(
    day: str, identity: str, items: list[Article], boards: list[Layout], state: State
) -> tuple[Puzzle, Layout, dict]:
    index, ranking = select(boards, state)
    layout = boards[index]
    p = layout.export(identity, day)
    p["plays"] = play(p, items)
    verify(p, items, layout)
    return (
        p,
        layout,
        {
            "selected": index,
            "ranking": ranking,
            "metrics": metrics(p["plays"]),
            "validation": "geometry, provenance and replay passed",
            "evidence": {k: v.evidence() for k, v in layout.pairs.items()},
        },
    )


def dates(submit: str, now: date | None = None) -> list[str]:
    d = date.fromisoformat(submit)
    if d != (now or datetime.now(IST).date()):
        raise ValueError("Finalization requires the actual submission day in India")
    days = [(d - timedelta(days=i)).isoformat() for i in (3, 2, 1)]
    if set(days) & set(
        TRAIN
        + DEMO
        + DEV
        + [
            "2026-12-08",
            "2026-12-17",
            "2026-12-21",
            "2026-12-27",
            "2026-12-28",
            "2026-12-29",
            "2026-12-30",
        ]
    ):
        raise ValueError(
            "Overlap with previous development or training. Choose unseen dates."
        )
    return days


def prepare(day: str) -> tuple[list[Article], list[Layout], dict]:
    items = edition(day)
    pool = extract(items)
    boards = portfolio(pool, seed=SEED, limit=COUNT)
    manifest = [
        a.source()
        | {"published": a.posted, "topic": a.topic, "sha256": signature(asdict(a))}
        for a in items
    ]
    return (
        items,
        boards,
        {
            "sources": manifest,
            "corpus": signature(manifest),
            "candidates": len(pool),
            "boards": len(boards),
            "portfolio": signature(
                [(b.grid, [v.clue for v in b.pairs.values()]) for b in boards]
            ),
        },
    )


def create(folder: Path, days: list[str], kind: str) -> dict:
    if folder.exists():
        raise FileExistsError(f"{folder} exists. Choose a fresh run path.")
    run = {
        "id": str(uuid4()),
        "started": datetime.now(IST).isoformat(),
        "kind": kind,
        "dates": days,
        "revision": revision(),
        "config": freeze(),
        "python": sys.version.split()[0],
    }
    dump(folder / "run.json", run)
    return run


def train(folder: Path) -> None:
    run = create(folder, TRAIN, "training")
    state: State = {}
    dump(folder / "state-0.json", state)
    log = []
    for n, day in enumerate(TRAIN, 1):
        start = time.monotonic()
        items, boards, manifest = prepare(day)
        p, b, info = run_board(day, f"round-{n}", items, boards, state)
        after, trace = update(state, p, b)
        prior_index, _ = select(boards, {})
        entry = {
            "round": n,
            "news_date": day,
            "puzzle_id": p["puzzle_id"],
            "run_id": run["id"],
            "scores": {r["persona"]: r["words_solved"] for r in p["plays"]},
            "gave_up": {r["persona"]: r["gave_up"] for r in p["plays"]},
            "before": state,
            "after": after,
            "initial_choice": prior_index,
            "initial_choice_under_current_policy": rank(boards[prior_index], state),
            "duration_s": round(time.monotonic() - start, 3),
            **info,
            **trace,
        }
        log.append(entry)
        dump(folder / f"manifest-{n}.json", manifest)
        dump(folder / f"round-{n}.json", p)
        dump(folder / f"state-{n}.json", after)
        dump(folder / "improvement-log.json", log)
        state = json.loads((folder / f"state-{n}.json").read_text())
        print(day, entry["scores"], info["metrics"]["distance"], flush=True)
    run["frozen"] = signature(state)
    run["log_digest"] = signature(log)
    dump(folder / "run.json", run)


def restore(folder: Path) -> tuple[dict, State]:
    run = json.loads((folder / "run.json").read_text())
    log = json.loads((folder / "improvement-log.json").read_text())
    state = json.loads((folder / "state-5.json").read_text())
    if (
        signature(run["config"]) != signature(freeze())
        or run["dates"] != TRAIN
        or run["frozen"] != signature(state)
        or run["log_digest"] != signature(log)
        or len(log) != 5
    ):
        raise ValueError("Frozen experiment changed or incomplete")
    return run, state


def evaluate(training: Path, output: Path, submission: str | None = None) -> None:
    days = dates(submission) if submission else DEMO
    parent, state = restore(training)
    run = create(output, days, "final" if submission else "rehearsal")
    run.update(parent=parent["id"], frozen=parent["frozen"])
    results = []
    for n, day in enumerate(days, 1):
        start = time.monotonic()
        items, boards, manifest = prepare(day)
        dump(output / f"manifest-{n}.json", manifest)
        row: dict[str, Any] = {
            "news_date": day,
            "corpus": manifest["corpus"],
            "portfolio": manifest["portfolio"],
            "prepare_s": round(time.monotonic() - start, 3),
        }
        for arm, policy in (("baseline", {}), ("adaptive", state)):
            start = time.monotonic()
            identity = (
                f"final-{n}" if submission and arm == "adaptive" else f"{arm}-{n}"
            )
            p, _, info = run_board(day, identity, items, boards, policy)
            dump(output / f"{identity}.json", p)
            row[arm] = {
                **info,
                "id": identity,
                "plays": p["plays"],
                "seconds": round(time.monotonic() - start, 3),
            }
        print(
            day,
            [
                (name, [p["words_solved"] for p in row[name]["plays"]])
                for name in ("baseline", "adaptive")
            ],
            flush=True,
        )
        results.append(row)
    if signature(state) != parent["frozen"]:
        raise ValueError("Evaluation mutated checkpoint")
    summary = {
        arm: metrics([p for row in results for p in row[arm]["plays"]])
        for arm in ("baseline", "adaptive")
    }
    run.update(results=results, summary=summary)
    dump(output / "run.json", run)
    print(summary)


def audit(folder: Path, checker: Path = CHECKER) -> str:
    run = json.loads((folder / "run.json").read_text())
    names = {
        "training": ["round"],
        "rehearsal": ["adaptive", "baseline"],
        "final": ["final", "baseline"],
    }[run["kind"]]
    files = [
        folder / f"{prefix}-{i}.json"
        for prefix in names
        for i in range(1, len(run["dates"]) + 1)
    ]
    for f in files:
        p = json.loads(f.read_text())
        validate(p)
        review(p)
    result = official(files, checker)
    (folder / "checker.txt").write_text(result)
    return result
