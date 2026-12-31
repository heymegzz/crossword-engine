"""Offline regression checks against the recorded rounds. Keep release files private."""

import json
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from crossword.experiment import CHECKER, DEMO, TRAIN, dates, official, signature
from crossword.grid import validate
from crossword.publish import load, playable
from crossword.release import finalize
from crossword.report import finding, report
from crossword.scoring import review
from scripts.verify_sources import metadata

API = Path("docs/data")


class Artifacts(TestCase):
    def test_public_contract_and_factual_chain(self):
        catalog = load(API / "index.json")
        log = load(API / "learning.json")
        meta = load(API / "training.json")
        self.assertEqual(meta["log_digest"], signature(log))
        self.assertEqual(len(catalog["puzzles"]), 8)
        self.assertEqual(len({e["date"] for e in catalog["puzzles"]}), 8)
        for row in catalog["puzzles"]:
            key = row["id"]
            p = load(API / "answers" / f"{key}.json")
            validate(p)
            review(p)
            v = load(API / f"{key}.json")
            self.assertEqual(playable(p), v)
            self.assertNotIn("answer", json.dumps(v))
            self.assertNotIn("url", json.dumps(v))
            self.assertNotIn("plays", v)
            self.assertEqual(
                [r["record"] for r in load(API / "players" / f"{key}.json")], p["plays"]
            )
            self.assertEqual(len({w["source"]["url"] for w in p["words"]}), 8)
            self.assertTrue(
                all(w["source"]["published_date"] == row["date"] for w in p["words"])
            )
            self.assertEqual(p["news_date"], row["date"])
        self.assertEqual([e["news_date"] for e in log], TRAIN)
        for prior, e in zip([{}] + [z["after"] for z in log[:-1]], log, strict=True):
            self.assertEqual(prior, e["before"])
            for ch in e["changes"]:
                f = ch["feature"]
                a, b = prior.get(f, [2, 1])
                self.assertEqual(e["after"][f], [a + ch["hits"], b + ch["misses"]])
        self.assertEqual(signature(log[-1]["after"]), meta["frozen"])

    def test_second_source_check(self):
        for name in ["source-audit.json", "final-sources.json"]:
            if name.startswith("final") and load(API / "index.json")["kind"] != "final":
                continue
            records = load(API / name)
            self.assertEqual(len(records), 24 if name.startswith("final") else 64)
            for row in records:
                p = load(API / "answers" / (row["puzzle"] + ".json"))
                w = next(w for w in p["words"] if w["id"] == row["word"])
                self.assertTrue(row["verified"])
                self.assertEqual(row["url"], w["source"]["url"])
                self.assertEqual(row["published"][:10], p["news_date"])
                self.assertEqual(
                    row["modified"][:10] != p["news_date"], row["later_day_edit"]
                )

    def test_dates_and_release_safety(self):
        with patch("crossword.release.evaluate") as evaluate:
            with self.assertRaises(ValueError):
                finalize("2999-01-01")
            evaluate.assert_not_called()
        with self.assertRaises(ValueError):
            dates("2026-12-19", date(2026, 12, 19))
        with self.assertRaises(ValueError):
            metadata("https://test.invalid/evil/")
        with TemporaryDirectory() as tmp:
            bad = Path(tmp) / "checker.py"
            bad.write_text("raise AssertionError")
            with self.assertRaises(ValueError):
                official([], bad)

    def test_report_from_metrics(self):
        run = load(API / "evaluation.json")
        log = load(API / "learning.json")
        if run["kind"] == "rehearsal":
            self.assertEqual(run["dates"], DEMO)
        self.assertIn(f"{run['summary']['adaptive']['distance']:.2f}", finding(run))
        with TemporaryDirectory() as tmp:
            pdf = report(Path(tmp), "Test Reader", log, run)
            self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))
            self.assertIn(finding(run), pdf.with_suffix(".md").read_text())

    def test_official_when_available(self):
        if not CHECKER.is_file():
            self.skipTest("Original checker kept outside repository")
        files = sorted((API / "answers").glob("*.json"))
        self.assertEqual(official(files).count("PASS"), len(files))
