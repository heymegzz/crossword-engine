import json
from dataclasses import fields
from unittest import TestCase

from crossword.content import extract
from crossword.grid import portfolio
from crossword.news import TOPICS
from crossword.policy import PERSONAS, distance, rank, risk, select, update
from crossword.reader import Clue, choose, restrict
from crossword.scoring import LIMIT, play, public_clues, replay, review
from tests.test_grid import fixture


class Agents(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = fixture()
        cls.boards = portfolio(extract(cls.items), limit=25)

    def setUp(self):
        self.b = self.boards[0]
        self.p = self.b.export("trial", "2026-03-10")
        self.p["plays"] = play(self.p, self.items)

    def test_firewall(self):
        self.assertEqual({x.name for x in fields(Clue)}, {"key", "text", "cells"})
        for topic in TOPICS[:3]:
            v = restrict(public_clues(self.p), self.items, topic)
            self.assertEqual(len(v.clues), 8)
            self.assertEqual(
                len(v.documents),
                len(self.items) + sum(a.topic == topic for a in self.items),
            )
            for article in self.items:
                self.assertIn(article.title, v.documents)
                self.assertEqual(article.body in v.documents, article.topic == topic)
                self.assertNotIn(article.url, str(v))
            self.assertNotIn(self.p["grid"][0], v.documents)

    def test_same_reader_after_other_game(self):
        play(self.boards[1].export("b", "2026-03-10"), self.items)
        self.assertEqual(play(self.p, self.items), self.p["plays"])
        review(self.p)
        self.p["plays"][0]["words_solved"] += 1
        with self.assertRaises(ValueError):
            review(self.p)

    def test_confirmed_only(self):
        c = Clue("4D", "Blank", ((1, 1), (2, 1), (3, 1)))
        candidates = {"4D": [(1.4, "DOG"), (0.8, "CAT")]}
        self.assertEqual(choose([c], candidates, {})[1], "DOG")
        self.assertEqual(choose([c], candidates, {(1, 1): "C"})[1], "CAT")
        self.assertEqual(choose([c], candidates, {(1, 1): "X"})[1], "")

    def controlled(self, correct):
        for rec in self.p["plays"]:
            who = rec["persona"]
            actions = [
                {"word": w["id"], "guess": w["answer"] if correct else ""}
                for w in self.p["words"]
            ]
            rec.update(
                replay(self.p, who, actions if correct else actions[: LIMIT[who]])[0]
            )
        return update({}, self.p, self.b)

    def test_streak(self):
        for who, n in zip(PERSONAS, [3, 4, 6], strict=True):
            self.assertEqual(LIMIT[who], n)
            attempts = [
                {"word": w["id"], "guess": "" if i % 2 else "NO"}
                for i, w in enumerate(self.p["words"])
            ]
            self.assertTrue(replay(self.p, who, attempts[:n])[0]["gave_up"])
            with self.assertRaises(ValueError):
                replay(self.p, who, attempts[: n + 1])
            attempts[1]["guess"] = self.p["words"][1]["answer"]
            record, events = replay(self.p, who, attempts[: n + 1])
            self.assertFalse(record["gave_up"])
            self.assertEqual(record["words_solved"], 1)
            self.assertEqual(events[1]["streak"], 0)
            with self.assertRaises(ValueError):
                replay(self.p, who, attempts[1:2] * 2)

    def test_feedback_and_censoring(self):
        good, _ = self.controlled(True)
        poor, log = self.controlled(False)
        self.assertEqual(sum(x["misses"] for x in log["changes"]), 13)
        self.assertEqual(sum(x["hits"] for x in log["changes"]), 0)
        self.assertEqual(self.controlled(False)[0], poor)
        restored = json.loads(json.dumps(poor))
        self.assertEqual(select(self.boards, restored), select(self.boards, poor))
        self.assertNotEqual(select(self.boards, good)[0], select(self.boards, poor)[0])
        self.assertNotEqual(rank(self.b, good), rank(self.b, poor))

    def test_distribution(self):
        self.assertEqual(list(map(distance, range(9))), [5, 4, 3, 2, 1, 0, 0, 1, 2])
        self.assertEqual(risk([0] * 8, 3), 5)
        self.assertEqual(risk([1] * 8, 3), 2)
        self.assertEqual(risk([1] * 5 + [0] * 3, 3), 0)
        self.assertEqual(risk([0] * 3 + [1] * 5, 3), 5)
