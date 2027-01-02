"""Compile read-only resources for a static origin. Never copy article text or the checker."""

import json
from pathlib import Path
from typing import Any

from .experiment import DEMO, RESERVED, dump, restore, signature, verify_run
from .grid import Puzzle, validate
from .scoring import LIMIT, replay, review

SITE = Path("docs")
REPO = "https://github.com/heymegzz/crossword-engine"


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf8"))


def playable(p: Puzzle) -> dict:
    return {
        "id": p["puzzle_id"],
        "date": p["news_date"],
        "mask": ["".join("#" if c == "#" else "." for c in row) for row in p["grid"]],
        "entries": [
            {k: w[k] for k in ("id", "row", "col", "clue", "direction", "topic")}
            | {"size": len(w["answer"])}
            for w in p["words"]
        ],
    }


def publish(training: Path, experiment: Path, site: Path = SITE) -> None:
    if (
        site == SITE
        and (site / "data/index.json").is_file()
        and load(site / "data/index.json")["kind"] == "final"
        and load(experiment / "run.json")["kind"] != "final"
    ):
        raise ValueError("Preserve the evaluated archive")
    parent, state = restore(training)
    kind = load(experiment / "run.json")["kind"]
    run = verify_run(training, experiment, RESERVED if kind == "final" else DEMO, kind)
    if run["parent"] != parent["id"] or run["frozen"] != signature(state):
        raise ValueError("Experiment mismatch")
    log = load(training / "improvement-log.json")
    api = site / "data"
    puzzles = []
    remove_after_publish = (
        set(api.glob("*.json"))
        | set((api / "answers").glob("*.json"))
        | set((api / "players").glob("*.json"))
    )
    obsolete_prefix = "adaptive-" if kind == "final" else "final-"
    for folder, prefix, size in [
        (experiment, "final" if run["kind"] == "final" else "adaptive", 3),
        (training, "round", 5),
    ]:
        for i in range(size, 0, -1):
            name = f"{prefix}-{i}"
            p = load(folder / f"{name}.json")
            validate(p)
            review(p)
            view = playable(p)
            dump(api / f"{name}.json", view)
            dump(api / "answers" / f"{name}.json", p)
            tries = [
                {
                    "record": r,
                    "limit": LIMIT[r["persona"]],
                    "events": [
                        event
                        | {"full": event["topic"] == r["persona"].removesuffix("_fan")}
                        for event in replay(p, r["persona"], r["attempts"])[1]
                    ],
                }
                for r in p["plays"]
            ]
            dump(api / "players" / f"{name}.json", tries)
            puzzles.append(
                {
                    "id": name,
                    "date": p["news_date"],
                    "kind": "Training" if prefix == "round" else run["kind"].title(),
                }
            )
    dump(api / "learning.json", log)
    dump(api / "evaluation.json", run)
    if kind == "rehearsal":
        dump(
            api / "baseline.json",
            [load(experiment / f"baseline-{i}.json") for i in (1, 2, 3)],
        )
    dump(api / "training.json", parent)
    dump(
        api / "index.json",
        {
            "puzzles": puzzles,
            "repo": REPO,
            "kind": run["kind"],
            "training": parent["id"],
            "test": run["id"],
        },
    )
    dump(
        api / "health.json",
        {
            "status": "ok",
            "count": len(puzzles),
            "kind": run["kind"],
            "version": 2,
            "training": parent["id"],
            "experiment": run["id"],
            "checkpoint": parent["frozen"],
            "revision": parent["revision"],
        },
    )
    for old in remove_after_publish:
        if old.name.startswith(obsolete_prefix) and old.stem.split("-")[-1].isdigit():
            old.unlink()
    for path in (training, experiment):
        for manifest in sorted(path.glob("manifest-*.json")):
            dump(api / "provenance" / path.name / manifest.name, load(manifest))
        (api / f"{path.name}-check.txt").write_text((path / "checker.txt").read_text())


if __name__ == "__main__":
    from .experiment import RUNS

    if (RUNS / "final").exists():
        raise SystemExit("Use finalize for the dated deployment.")
    publish(RUNS / "training", RUNS / "demo")
