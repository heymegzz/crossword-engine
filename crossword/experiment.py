"""Deterministic portfolio comparison. Evaluation cannot call the state updater."""

import hashlib
import json
import subprocess
import sys
import time
from collections import Counter
from dataclasses import asdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

from .content import extract, prove
from .grid import Layout, Puzzle, portfolio, validate
from .news import IST, Article, edition, snapshot
from .policy import PRIOR, State, metrics, rank, select, update
from .scoring import LIMIT, play, review
from .summary import breakdown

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
    temp = path.with_name("." + path.name + "." + str(uuid4()) + ".tmp")
    temp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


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
        "protocol": digest(Path("docs/protocol.md").read_bytes()),
        "dependency_lock": digest(Path("pyproject.toml").read_bytes()),
        "reader": signature(
            {
                name: files[name]
                for name in (
                    "reader.py",
                    "news.py",
                    "beats.py",
                    "scoring.py",
                    "grid.py",
                )
            }
        ),
        "schema": 2,
        "weights": {
            "worst": 0.4,
            "recent": 0.11,
            "crossing": 0.018,
            "quality": 0.10,
            "styles": 0.11,
        },
        "partition": {
            "development": DEV,
            "training": TRAIN,
            "rehearsal": DEMO,
            "reserved": RESERVED,
        },
        "fixed_reader": True,
        "prior": PRIOR,
        "source_lock": digest(Path("scripts/verify_sources.py").read_bytes()),
        "seed": SEED,
        "limit": COUNT,
        "model": "beta-attempt-v2",
        "reader_model": "weighted-context-v2",
        "prior_counts": list(PRIOR),
        "limits": dict(LIMIT),
        "features": ["reader", "depth", "access"],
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
    if not files or len({f.resolve().parent for f in files}) != 1:
        raise ValueError("Supply a nonempty set from a single directory")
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
    day: str,
    identity: str,
    items: list[Article],
    boards: list[Layout],
    state: State,
    recent: frozenset[str] = frozenset(),
) -> tuple[Puzzle, Layout, dict]:
    if any(a.day != day for a in items):
        raise ValueError("Mixed edition")
    index, ranking = select(boards, state, recent)
    layout = boards[index]
    p = layout.export(identity, day)
    p["plays"] = play(p, items)
    verify(p, items, layout)
    return (
        p,
        layout,
        {
            "selected": index,
            "clue_styles": dict(Counter(c.style for c in layout.pairs.values())),
            "topics": dict(Counter(c.article.topic for c in layout.pairs.values())),
            "reason_for_choice": "Lowest predicted cost among valid boards using reader-specific expected distance, quality, topic mix and crossings.",
            "reader_hash": freeze()["reader"],
            "state_used": signature(state),
            "board_digest": signature(p),
            "corpus_size": len(items),
            "recent": sorted(recent),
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
    if days != RESERVED:
        raise ValueError("Submission split differs from the reserved dates")
    return days


def prepare(day: str) -> tuple[list[Article], list[Layout], dict]:
    start = time.monotonic()
    official_day = day in RESERVED
    items = edition(day, official=official_day)
    edition_info = snapshot(day, official=official_day, offline=True)
    counts: Counter[str] = Counter()
    pool = extract(items, counts)
    diagnostics: dict = {}
    boards = portfolio(pool, seed=SEED, limit=COUNT, stats=diagnostics)
    manifest = [
        a.source()
        | {
            "published": a.posted,
            "topic": a.topic,
            "sha256": signature(
                {k: v for k, v in asdict(a).items() if k != "received"}
            ),
            "received": a.received,
            "content_hash": signature([a.title, a.body]),
            "publisher_id": a.identity,
            "sections": a.sections,
            "modified": a.modified,
        }
        for a in items
    ]
    return (
        items,
        boards,
        {
            "sources": manifest,
            "feed": {k: v for k, v in edition_info.items() if k != "posts"},
            "availability": dict(Counter(a.topic for a in items)),
            "available_answers": dict(Counter(p.article.topic for p in pool)),
            "candidate_rejections": dict(counts),
            "search": diagnostics,
            "latency_s": round(time.monotonic() - start, 4),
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
    folder.mkdir(parents=True, exist_ok=False)
    run = {
        "id": str(uuid4()),
        "started": datetime.now(IST).isoformat(),
        "kind": kind,
        "dates": days,
        "version": "2.0.0",
        "revision": revision(),
        "config": freeze(),
        "python": sys.version.split()[0],
    }
    dump(folder / "run.json", run)
    return run


def fingerprints(path: Path) -> dict:
    return {
        f.name: digest(f.read_bytes())
        for f in sorted(path.glob("*.json"))
        if f.name
        not in {"run.json", "source-audit.json", "metadata.json", "second-pass.json"}
    }


def seal(path: Path, run: dict) -> None:
    run["artifacts"] = fingerprints(path)
    run["checksum"] = signature(run)
    dump(path / "run.json", run)


def check_seal(folder: Path, run: dict) -> None:
    if signature({k: v for k, v in run.items() if k != "checksum"}) != run.get(
        "checksum"
    ) or run.get("artifacts") != fingerprints(folder):
        raise ValueError("Artifact drift or incomplete run")
    if signature(freeze()) != signature(run["config"]):
        raise ValueError("Incompatible engine or player configuration")


def verify_run(training: Path, folder: Path, days: list[str], kind: str) -> dict:
    parent, checkpoint = restore(training)
    run = json.loads((folder / "run.json").read_text())
    check_seal(folder, run)
    if (
        run["kind"] != kind
        or run.get("parent_checksum") != parent["checksum"]
        or run["parent"] != parent["id"]
        or run["frozen"] != signature(checkpoint)
        or run["dates"] != days
        or len(run["results"]) != len(days)
    ):
        raise ValueError("Incompatible run identity")
    for j, row in enumerate(run["results"], 1):
        if row["news_date"] != days[j - 1]:
            raise ValueError("Unexpected evaluation date")
        manifest = json.loads((folder / f"manifest-{j}.json").read_text())
        for arm in ("baseline", "adaptive"):
            cell = row[arm]
            if (
                cell["reader_hash"] != parent["config"]["reader"]
                or cell["portfolio"] != row["portfolio"]
                or cell["corpus"] != row["corpus"]
                or manifest["portfolio"] != row["portfolio"]
                or manifest["corpus"] != row["corpus"]
                or cell["state_used"]
                != signature(checkpoint if arm == "adaptive" else {})
            ):
                raise ValueError("Pair mismatch")
            p = json.loads((folder / f"{cell['id']}.json").read_text())
            if (
                signature(p) != cell["board_digest"]
                or p["plays"] != cell["plays"]
                or p["news_date"] != row["news_date"]
            ):
                raise ValueError("Corrupt evaluation")
        if row["adaptive"]["recent"] != row["baseline"]["recent"]:
            raise ValueError("Unpaired history")
    return run


def train(folder: Path) -> None:
    run = create(folder, TRAIN, "training")
    state: State = {}
    dump(folder / "state-0.json", state)
    log: list[dict] = []
    for n, day in enumerate(TRAIN, 1):
        start = time.monotonic()
        items, boards, manifest = prepare(day)
        recent = frozenset(
            w["answer"] for previous in log[-2:] for w in previous["entries"]
        )
        p, b, info = run_board(day, f"round-{n}", items, boards, state, recent)
        if info["reader_hash"] != run["config"]["reader"]:
            raise ValueError("Reader changed during training")
        after, trace = update(state, p, b)
        prior_index, _ = select(boards, {}, recent)
        previous_choice, old_ranking = select(
            boards, log[-1]["before"] if log else {}, recent
        )
        selection = {
            "previous_index": previous_choice,
            "prior_index": prior_index,
            "chosen": info["selected"],
            "pool_digest": manifest["portfolio"],
            "risk_before": old_ranking["expected_distance"],
            "cost_difference": round(
                rank(boards[previous_choice], state, recent)["cost"]
                - info["ranking"]["cost"],
                6,
            ),
            "before_words": {
                k: v.answer for k, v in boards[previous_choice].pairs.items()
            },
            "after_words": {k: v.answer for k, v in b.pairs.items()},
            "changed": previous_choice != info["selected"],
            "measured_scores": [a["words_solved"] for a in p["plays"]],
        }
        if log:
            log[-1]["following"] = selection
        entry = {
            "round": n,
            "news_date": day,
            "puzzle_id": p["puzzle_id"],
            "run_id": run["id"],
            "scores": {r["persona"]: r["words_solved"] for r in p["plays"]},
            "gave_up": {r["persona"]: r["gave_up"] for r in p["plays"]},
            "before": state,
            "after": after,
            "entries": [
                {"answer": v.answer, "style": v.style, "topic": v.article.topic}
                for v in b.pairs.values()
            ],
            "decision": selection,
            "following": None,
            "initial_choice": prior_index,
            "initial_choice_under_current_policy": rank(
                boards[prior_index], state, recent
            ),
            "duration_s": round(time.monotonic() - start, 3),
            **info,
            "corpus": manifest["corpus"],
            "portfolio": manifest["portfolio"],
            "reader_unchanged": True,
            "search": manifest.get("search", {}),
            **trace,
        }
        log.append(entry)
        dump(folder / f"manifest-{n}.json", manifest)
        dump(folder / f"round-{n}.json", p)
        dump(folder / f"state-{n}.json", after)
        dump(folder / "improvement-log.json", log)
        state = json.loads((folder / f"state-{n}.json").read_text())
        print(day, entry["scores"], info["metrics"]["distance"], flush=True)
    if signature(freeze()) != signature(run["config"]):
        raise ValueError("Implementation changed while training")
    plays = [json.loads((folder / f"round-{i}.json").read_text()) for i in range(1, 6)]
    run.update(
        metrics=metrics([v for p in plays for v in p["plays"]]),
        analysis=breakdown(plays, log),
    )
    run["frozen"] = signature(state)
    run["log_digest"] = signature(log)
    seal(folder, run)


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
    check_seal(folder, run)
    prev: State = {}
    for i, row in enumerate(log, 1):
        q = json.loads((folder / f"round-{i}.json").read_text())
        saved = json.loads((folder / f"state-{i}.json").read_text())
        if (
            row["round"] != i
            or row["news_date"] != TRAIN[i - 1]
            or row["run_id"] != run["id"]
            or row["before"] != prev
            or row["after"] != saved
            or row["reader_hash"] != run["config"]["reader"]
            or row["board_digest"] != signature(q)
            or row["state_used"] != signature(prev)
        ):
            raise ValueError("Broken state transition")
        if q["news_date"] != row["news_date"] or q["puzzle_id"] != row["puzzle_id"]:
            raise ValueError("Round identity mismatch")
        recomputed = {k: list(v) for k, v in prev.items()}
        for difference in row["changes"]:
            a, b = recomputed.get(difference["feature"], PRIOR)
            recomputed[difference["feature"]] = [
                a + difference["hits"],
                b + difference["misses"],
            ]
        if recomputed != saved:
            raise ValueError("Observation record inconsistent with checkpoint")
        prev = saved
    if prev != state:
        raise ValueError("Fifth update missing")
    if signature(run["metrics"]) != signature(
        metrics(
            [
                r
                for i in range(1, 6)
                for r in json.loads((folder / f"round-{i}.json").read_text())["plays"]
            ]
        )
    ):
        raise ValueError("Score mismatch")
    return run, state


def evaluate(training: Path, output: Path, submission: str | None = None) -> None:
    days = dates(submission) if submission else DEMO
    if submission and output.exists() and (output / "run.json").exists():
        verify_run(training, output, days, "final")
        return
    parent, state = restore(training)
    run = create(output, days, "final" if submission else "rehearsal")
    run.update(
        parent=parent["id"], frozen=parent["frozen"], parent_checksum=parent["checksum"]
    )
    dump(output / "run.json", run)
    results = []
    training_log = json.loads((training / "improvement-log.json").read_text())
    common = frozenset(w["answer"] for row in training_log[-2:] for w in row["entries"])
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
            p, _, info = run_board(day, identity, items, boards, policy, common)
            if info["reader_hash"] != parent["config"]["reader"]:
                raise ValueError("Reader mismatch")
            dump(output / f"{identity}.json", p)
            row[arm] = {
                **info,
                "portfolio": manifest["portfolio"],
                "corpus": manifest["corpus"],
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
    for arm, statistics in summary.items():
        manifest_entries = [r[arm] for r in results]
        ps = [
            json.loads((output / (entry["id"] + ".json")).read_text())
            for entry in manifest_entries
        ]
        statistics["analysis"] = breakdown(ps, manifest_entries)
    run["delta_by_date"] = [
        {
            "date": r["news_date"],
            "learned_minus_initial": r["adaptive"]["metrics"]["distance"]
            - r["baseline"]["metrics"]["distance"],
        }
        for r in results
    ]
    if signature(freeze()) != signature(parent["config"]):
        raise ValueError("Implementation drift")
    seal(output, run)
    print(
        {
            k: {
                f: v
                for f, v in m.items()
                if f in ("joint_rate", "distance", "hit_rate", "worst", "accuracy")
            }
            for k, m in summary.items()
        }
    )


def audit(folder: Path, checker: Path = CHECKER) -> str:
    run = json.loads((folder / "run.json").read_text())
    check_seal(folder, run)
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
