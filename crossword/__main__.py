"""Local entry point. No web request accepts an engine command."""

import sys
from argparse import ArgumentParser
from pathlib import Path

from .experiment import CHECKER, RUNS, audit, evaluate, train


def main() -> None:
    parser = ArgumentParser(prog="python -m crossword")
    sub = parser.add_subparsers(dest="task", required=True)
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
    if args.task == "train":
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
