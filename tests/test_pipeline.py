import json
from dataclasses import replace
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from crossword.content import extract
from crossword.experiment import (
    DEMO,
    RESERVED,
    TRAIN,
    dates,
    evaluate,
    restore,
    review,
    train,
    validate,
)
from crossword.grid import portfolio
from tests.test_grid import fixture


def controlled(day):
    items = [replace(a, posted=day + "T10:30:00+05:30") for a in fixture()]
    return items, portfolio(extract(items), limit=4), {"corpus": day, "portfolio": day}


class Experiment(TestCase):
    def test_partition(self):
        self.assertEqual(dates("2027-01-03", date(2027, 1, 3)), RESERVED)
        for d in ("2026-12-25", "2026-12-31"):
            with self.assertRaises(ValueError):
                dates(d, date.fromisoformat(d))
        with self.assertRaises(ValueError):
            dates("2027-01-03", date(2027, 1, 2))
        self.assertFalse(set(TRAIN) & set(DEMO + RESERVED))

    @patch("crossword.experiment.prepare", side_effect=controlled)
    def test_workflow(self, prep):
        with TemporaryDirectory() as folder:
            path = Path(folder)
            run = path / "train"
            train(run)
            with self.assertRaises(FileExistsError):
                train(run)
            log = json.loads((run / "improvement-log.json").read_text())
            self.assertEqual([e["news_date"] for e in log], TRAIN)
            self.assertEqual(log[0]["before"], {})
            for i in range(1, 5):
                self.assertEqual(log[i]["before"], log[i - 1]["after"])
            frozen = restore(run)
            self.assertEqual(frozen[1], log[-1]["after"])
            with patch("crossword.experiment.update", side_effect=AssertionError):
                evaluate(run, path / "eval")
            self.assertEqual(restore(run), frozen)
            self.assertEqual(prep.call_count, 8)
            for prefix in ("adaptive", "baseline"):
                for i in range(1, 4):
                    p = json.loads((path / "eval" / f"{prefix}-{i}.json").read_text())
                    validate(p)
                    review(p)
            (run / "state-5.json").write_text("{}")
            with self.assertRaises(ValueError):
                restore(run)
