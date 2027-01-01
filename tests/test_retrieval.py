from dataclasses import fields, replace
from unittest import TestCase

from crossword.content import extract
from crossword.grid import portfolio
from crossword.news import ART, NEWS, SPORT, Article
from crossword.reader import Clue, View, choose, recall, restrict
from crossword.scoring import public_clues
from tests.test_grid import fixture


class Retrieval(TestCase):
    def setUp(self):
        self.tuple = tuple((0, i) for i in range(5))
        self.data = [
            Article(
                "https://example.org/s",
                "A club announces a tournament",
                "2026-03-10T11:30:00+05:30",
                SPORT,
                "Japan launches a space telescope in Tokyo.",
            ),
            Article(
                "https://example.org/f",
                "France visits an art gallery",
                "2026-03-10T12:30:00+05:30",
                ART,
                "Spain launches a gallery in Turin.",
            ),
            Article(
                "https://example.org/c",
                "Nepal opens a laboratory in Paris",
                "2026-03-10T11:00:00+05:30",
                NEWS,
                "Lyon stages a technology summit in April.",
            ),
        ]

    def solve(self, question, beat, known=None, data=None):
        clue = Clue("3D", question, self.tuple)
        view = restrict((clue,), data or self.data, beat)
        return choose([clue], recall(view), known or {})[1]

    def test_lexical_and_blank(self):
        q = "City where Japan launched a space telescope"
        self.assertEqual(self.solve(q, SPORT), "TOKYO")
        self.assertNotEqual(self.solve(q, NEWS), "TOKYO")
        for beat in [ART, SPORT, NEWS]:
            self.assertEqual(
                self.solve("Nepal opens a laboratory in ___", beat), "PARIS"
            )
            self.assertEqual(
                self.solve("City where Nepal opened a laboratory", beat), "PARIS"
            )

    def test_no_evidence(self):
        self.assertEqual(
            self.solve("Place where the mayor founded a dance school", SPORT), ""
        )
        self.assertEqual(self.solve("City", SPORT, {(0, 0): "T"}), "")
        self.assertEqual(
            self.solve(
                "City where Japan launched a space telescope", SPORT, {(0, 0): "X"}
            ),
            "",
        )

    def test_margin_and_support(self):
        story = self.data[0]
        clone = replace(
            story,
            url="https://example.org/copy",
            body=story.body.replace("Tokyo", "Kyoto"),
        )
        docs = [story, clone]
        q = "City where Japan launched a space telescope"
        self.assertEqual(self.solve(q, SPORT, data=docs), "")
        self.assertEqual(self.solve(q, SPORT, {(0, 0): "K"}, docs), "KYOTO")
        self.assertEqual(
            self.solve(q, SPORT, {(0, 0): "T"}, list(reversed(docs))), "TOKYO"
        )

    def test_hidden_body_and_mapping(self):
        view = restrict((), self.data, SPORT)
        self.assertNotIn("Turin", str(view))
        self.assertNotIn("Lyon", str(view))
        self.assertEqual({x.name for x in fields(View)}, {"clues", "documents"})
        self.assertTrue(all(type(t) is str for t in view.documents))
        self.assertEqual(
            restrict(
                (),
                [
                    self.data[0],
                    replace(self.data[1], body="Fabricated report"),
                    self.data[2],
                ],
                SPORT,
            ),
            view,
        )
        self.assertIn("France visits an art gallery", view.documents)
        self.assertNotIn("https", repr(view))

    def test_no_puzzle_transfer(self):
        items = fixture()
        p = portfolio(extract(items), limit=1)[0].export("fixture", "2026-03-10")
        clues = public_clues(p)
        x = restrict(clues, items, SPORT)
        opts = recall(x)
        other = restrict(clues, items, NEWS)
        recall(other)
        for w in p["words"]:
            w["answer"] = "X" * len(w["answer"])
            w["source"] = {"url": "https://example.org/"}
            w["topic"] = "other"
        p["grid"] = ["#########"] * 9
        self.assertEqual(public_clues(p), clues)
        self.assertEqual(recall(x), opts)
        self.assertFalse(any("example.org" in str(c) for c in clues))
