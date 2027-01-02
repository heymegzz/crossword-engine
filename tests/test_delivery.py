"""Exercise the rendering and staging path with historical plays only."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch
from zipfile import ZipFile

from crossword.experiment import CHECKER, RUNS, dump, official
from crossword.publish import load
from crossword.release import bind_sources, recover_partial, sealed_bundle
from crossword.report import finding, report


class ReleaseStage(TestCase):
    def test_publisher_changes_and_missing_rows(self):
        api = Path("docs/data")
        if load(api / "index.json")["kind"] == "final":
            src = load(api / "final-sources.json")
            prefix = "final"
        else:
            src = load(api / "paired-sources.json")[40:64]
            prefix = "adaptive"
        records = sorted((api / "answers").glob(prefix + "-?.json"))
        run = load(api / "evaluation.json")
        bind_sources(records, src, run, api / "provenance/demo")
        for mutation in [
            {"verified": False},
            {"source_id": 0},
            {"content_hash": "unexpected"},
            {"modified": "unknown"},
            {"matched_spans": []},
        ]:
            with self.subTest(issue=mutation), self.assertRaises(ValueError):
                bind_sources(
                    records, [src[0] | mutation, *src[1:]], run, api / "provenance/demo"
                )
        with self.assertRaises(ValueError):
            bind_sources(records, src[:-1], run, api / "provenance/demo")

    def test_preserve_unfinished_and_stale(self):
        days = ["2001-01-01", "2001-01-02", "2001-01-03"]
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "isolated"
            for rec in (
                {"dates": days, "kind": "final"},
                {"dates": days, "kind": "final", "id": "training"},
            ):
                dump(path / "run.json", rec)
                recover_partial(path, days)
                self.assertFalse(path.exists())
            self.assertEqual(len(list(Path(tmp).glob("interrupted-*"))), 2)
            dump(path / "run.json", rec | {"checksum": "stale"})
            recover_partial(path, days)
            self.assertTrue(path.exists())
            with self.assertRaises(ValueError):
                recover_partial(path, days[::-1])

    def test_reports_for_directions(self):
        api = Path("docs/data")
        log = load(api / "learning.json")
        for left, right, word in [
            (1, 0, "fell"),
            (0, 1, "rose"),
            (1, 1, "held steady"),
            (0.6, 0.5, "fell"),
        ]:
            with self.subTest(relation=word), TemporaryDirectory() as td:
                run = deepcopy(load(api / "evaluation.json"))
                run["summary"]["baseline"]["distance"] = left
                run["summary"]["adaptive"]["distance"] = right
                run["summary"]["baseline"]["joint"] = 2
                run["summary"]["adaptive"]["joint"] = 0
                self.assertIn(word, finding(run))
                pdf = report(Path(td), "Example Reader", log, run)
                self.assertEqual(pdf.read_bytes().count(b"/Type /Page\n"), 1)
                self.assertIn("2/3", pdf.with_suffix(".md").read_text())

    @skipUnless(
        CHECKER.exists() and (RUNS / "demo/run.json").exists(),
        "Local historical experiment and original checker required",
    )
    def test_private_archive_retry(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            run = load(RUNS / "demo/run.json")
            log = load(RUNS / "training/improvement-log.json")
            user = {
                "name": "Sample Reader",
                "recipient": "sample@example.invalid",
                "subject": "Practice",
            }
            with (
                patch("crossword.release.draft", side_effect=OSError("interrupted")),
                self.assertRaises(OSError),
            ):
                sealed_bundle(root, log, run, RUNS / "demo", user)
            self.assertFalse(list(root.iterdir()))
            out = sealed_bundle(root, log, run, RUNS / "demo", user)
            stamp = (out / "submission.zip").stat().st_mtime_ns
            self.assertEqual(out, sealed_bundle(root, log, run, RUNS / "demo", user))
            self.assertEqual((out / "submission.zip").stat().st_mtime_ns, stamp)
            with ZipFile(out / "submission.zip") as z:
                self.assertEqual(len(z.namelist()), 6)
                z.extractall(root / "copy")
            self.assertEqual(
                official(sorted((root / "copy").glob("adaptive-?.json"))).count(
                    "PASS "
                ),
                3,
            )
            (out / "submission.zip").write_bytes(b"incomplete")
            with self.assertRaises(ValueError):
                sealed_bundle(root, log, run, RUNS / "demo", user)
