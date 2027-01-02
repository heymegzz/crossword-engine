"""Check joins between public records without a feed, keys or private receipts."""

from pathlib import Path
from unittest import TestCase

from crossword.publish import load
from crossword.scoring import LIMIT, replay

DATA = Path("docs/data")


class Views(TestCase):
    def test_replay_permissions_and_ids(self):
        catalog = load(DATA / "index.json")
        health = load(DATA / "health.json")
        train = load(DATA / "training.json")
        experiment = load(DATA / "evaluation.json")
        self.assertEqual(health["checkpoint"], train["frozen"])
        self.assertEqual(health["experiment"], experiment["id"])
        self.assertEqual(health["training"], experiment["parent"])
        self.assertEqual(health["revision"], train["revision"])
        self.assertEqual(health["count"], len(catalog["puzzles"]))
        expected = set()
        for entry in catalog["puzzles"]:
            key = entry["id"]
            expected.add(key)
            puzzle = load(DATA / "answers" / (key + ".json"))
            recordings = load(DATA / "players" / (key + ".json"))
            self.assertEqual([r["record"] for r in recordings], puzzle["plays"])
            for r in recordings:
                player = r["record"]
                who = player["persona"]
                self.assertEqual(LIMIT[who], r["limit"])
                _, events = replay(puzzle, who, player["attempts"])
                for attempt, event in zip(player["attempts"], events, strict=True):
                    w = next(v for v in puzzle["words"] if v["id"] == attempt["word"])
                    event["full"] = who == w["topic"] + "_fan"
                self.assertEqual(events, r["events"])
        for name in ("answers", "players"):
            self.assertEqual(expected, {f.stem for f in (DATA / name).glob("*.json")})

    def test_feedback_display(self):
        history = load(DATA / "learning.json")
        for index, row in enumerate(history):
            d = row["decision"]
            self.assertEqual(d["chosen"], row["selected"])
            self.assertEqual(d["measured_scores"], list(row["scores"].values()))
            self.assertEqual(
                row["following"], history[index + 1]["decision"] if index < 4 else None
            )
            for change in row["changes"]:
                a, b = row["after"][change["feature"]]
                self.assertAlmostEqual(a / (a + b), change["after"])
            self.assertTrue(
                all(
                    o["feature"] in {c["feature"] for c in row["changes"]}
                    for o in row["explanation"]
                )
            )
            self.assertTrue(all(e["verified"] for e in row["evidence"].values()))

    def test_comparison_alignment(self):
        run = load(DATA / "evaluation.json")
        for row in run["results"]:
            left, right = row["baseline"], row["adaptive"]
            for feature in ["portfolio", "corpus", "reader_hash", "recent"]:
                self.assertEqual(left[feature], right[feature])
            self.assertEqual(right["state_used"], run["frozen"])
            self.assertEqual(
                left["state_used"], load(DATA / "learning.json")[0]["state_used"]
            )
            self.assertEqual(
                right["plays"],
                load(DATA / "answers" / (right["id"] + ".json"))["plays"],
            )
            for arm in [left, right]:
                scores = [p["words_solved"] for p in arm["plays"]]
                self.assertEqual(
                    int(all(5 <= s <= 6 for s in scores)), arm["metrics"]["joint"]
                )
                self.assertEqual(
                    sum(max(5 - s, 0, s - 6) for s in scores) / 3,
                    arm["metrics"]["distance"],
                )
