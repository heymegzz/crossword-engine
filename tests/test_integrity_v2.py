import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from crossword import experiment as exp
from crossword import news
from tests import test_news
from tests.test_pipeline import controlled


class Snapshots(TestCase):
    def batch(self):
        fixture = test_news.Archive()
        fixture.setUp()
        return [
            fixture.post
            | {
                "link": news.BASE + f"story-{i}/",
                "title": {"rendered": w + " starts a film festival in London"},
                "content": {
                    "rendered": (
                        w
                        + " launches a festival in London to discuss the future of cinema. "
                    )
                    * 4
                },
            }
            for i, w in enumerate(
                "Japan Canada Belgium Germany Persia Spain Turkey Ghana Malta Kenya".split()
            )
        ]

    def test_atomic_cache_corruption_and_no_substitution(self):
        with (
            TemporaryDirectory() as d,
            patch.object(news, "CACHE", Path(d)),
            patch.object(news, "request") as fetch,
        ):
            good = self.batch()
            day = "2025-04-05"
            fetch.side_effect = [(json.dumps(good[:5]).encode(), 2), TimeoutError()]
            with self.assertRaises(TimeoutError):
                news.edition(day)
            self.assertFalse(list(Path(d).iterdir()))
            fetch.side_effect = [(json.dumps(good).encode(), 1)]
            a = news.edition(day)
            self.assertEqual(len(a), 10)
            self.assertEqual(len({r.url for r in a}), 10)
            self.assertEqual(news.edition(day, offline=True), a)
            self.assertEqual(fetch.call_count, 3)
            f = next(Path(d).glob("*.json"))
            f.write_text(f.read_text().replace("Japan", "Antarctica"))
            with self.assertRaises(ValueError):
                news.edition(day)
            with self.assertRaises(ValueError):
                news.edition("2025-04-06", offline=True)
            self.assertEqual(fetch.call_count, 3)

    def test_restrictions(self):
        for i in ("2026-12-31", "2027-01-01", "2027-01-02"):
            with patch("crossword.news.urlopen") as net:
                with self.assertRaises(ValueError):
                    news.request(i)
                net.assert_not_called()
        for sample in ["../dummy", "2025-04-31", "2025-01-01T10:30", "later"]:
            with self.assertRaises(ValueError):
                news.eligible(sample)

    @patch("crossword.experiment.prepare", side_effect=controlled)
    def test_all_frozen_files_are_committed_to_checkpoint(self, prep):
        with TemporaryDirectory() as d:
            base = Path(d)
            f = base / "train"
            exp.train(f)
            h, _ = exp.restore(f)
            log = json.loads((f / "improvement-log.json").read_text())
            for i, row in enumerate(log):
                self.assertEqual(row["reader_hash"], h["config"]["reader"])
                self.assertEqual(row["state_used"], exp.signature(row["before"]))
                self.assertEqual(
                    row["following"], log[i + 1]["decision"] if i < 4 else None
                )
            for name in (
                "round-2.json",
                "state-0.json",
                "manifest-3.json",
                "state-4.json",
                "improvement-log.json",
            ):
                p = f / name
                prior = p.read_bytes()
                p.write_bytes(b"{}")
                with self.assertRaises(ValueError):
                    exp.restore(f)
                p.write_bytes(prior)
            before = exp.freeze()
            with (
                patch.object(
                    exp, "freeze", return_value=before | {"reader": "corrupt"}
                ),
                self.assertRaises(ValueError),
            ):
                exp.restore(f)
            with (
                patch.object(exp, "freeze", return_value=before | {"schema": 0}),
                self.assertRaises(ValueError),
            ):
                exp.restore(f)
            with patch.object(
                exp,
                "update",
                side_effect=AssertionError("test feedback entered training"),
            ):
                exp.evaluate(f, base / "study")
            run = exp.verify_run(f, base / "study", exp.DEMO, "rehearsal")
            self.assertEqual(run["frozen"], h["frozen"])
            with self.assertRaises(ValueError):
                exp.verify_run(f, base / "study", exp.RESERVED, "final")
            result = base / "study" / "baseline-2.json"
            result.write_text(result.read_text() + " ")
            with self.assertRaises(ValueError):
                exp.verify_run(f, base / "study", exp.DEMO, "rehearsal")

    def test_atomic_dump(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "test.json"
            exp.dump(path, {"id": "first"})
            with self.assertRaises(ValueError):
                exp.dump(path, {"number": float("nan")})
            self.assertEqual(json.loads(path.read_text()), {"id": "first"})
            with (
                patch.object(Path, "replace", side_effect=OSError("interruption")),
                self.assertRaises(OSError),
            ):
                exp.dump(path, {"id": "second"})
            self.assertEqual(json.loads(path.read_text()), {"id": "first"})
            self.assertEqual([p.name for p in Path(d).iterdir()], ["test.json"])
