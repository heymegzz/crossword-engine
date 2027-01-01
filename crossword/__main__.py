"""Local entry point. No web request accepts an engine command."""

import sys
from argparse import ArgumentParser
from pathlib import Path

from .experiment import CHECKER, RUNS, audit, evaluate, train


def main() -> None:
    parser = ArgumentParser(prog="python -m crossword")
    sub = parser.add_subparsers(dest="task", required=True)
    demo = sub.add_parser(
        "demo", help="Run a new five-day experiment and historical comparison"
    )
    demo.add_argument(
        "--offline",
        action="store_true",
        help="Fail immediately on a missing local snapshot",
    )
    demo.add_argument("--out", type=Path)
    new = sub.add_parser("train")
    new.add_argument("--out", type=Path, default=RUNS / "training")
    for cmd in ("rehearse", "evaluate"):
        ev = sub.add_parser(cmd)
        ev.add_argument("--training", type=Path, default=RUNS / "training")
        if cmd != "rehearse":
            ev.add_argument("--submit", required=True)
        ev.add_argument(
            "--out",
            type=Path,
            default=RUNS / ("demo" if cmd == "rehearse" else "final"),
        )
    check = sub.add_parser("check")
    check.add_argument("folder", type=Path)
    check.add_argument("--checker", type=Path, default=CHECKER)
    release = sub.add_parser("finalize")
    release.add_argument("--submit", required=True)
    args = parser.parse_args()
    if args.task == "demo":
        from uuid import uuid4

        from .experiment import DEMO, TRAIN
        from .news import snapshot

        out = args.out or RUNS / "walkthrough" / str(uuid4())
        if out.exists():
            raise FileExistsError(f"{out} already exists")
        if args.offline:
            for day in TRAIN + DEMO:
                snapshot(day, offline=True)
        print(
            (
                "Cached replay"
                if args.offline
                else "Historical experiment using cache or publisher"
            ),
            out,
        )
        train(out / "training")
        evaluate(out / "training", out / "demo")
    elif args.task == "train":
        train(args.out)
    elif args.task == "check":
        print(audit(args.folder, args.checker))
    elif args.task == "finalize":
        from .release import finalize

        finalize(args.submit)
    else:
        evaluate(args.training, args.out, getattr(args, "submit", None))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, OSError) as exc:
        sys.exit(f"Stopped: {exc}")
