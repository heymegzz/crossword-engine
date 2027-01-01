from itertools import product
from math import prod
from random import Random
from unittest import TestCase

from crossword.content import extract
from crossword.grid import Slot, place, portfolio, scan, validate
from crossword.policy import PERSONAS, distance, metrics, risk
from tests.test_grid import fixture


def trio(scores):
    return [
        {
            "persona": who,
            "words_solved": s,
            "attempts": [{"guess": "X"}] * s + [{"guess": ""}] * (8 - s),
            "gave_up": False,
        }
        for who, s in zip(PERSONAS, scores, strict=True)
    ]


class Mathematics(TestCase):
    def test_joint_and_spread(self):
        m = metrics(trio([5, 5, 6]) + trio([4, 4, 4]) + trio([8, 8, 8]))
        self.assertEqual(m["joint"], 1)
        self.assertAlmostEqual(m["joint_rate"], 1 / 3)
        self.assertAlmostEqual(m["spread"], 1 / 3)
        self.assertEqual(m["attempts"], 72)
        self.assertEqual(m["per_puzzle_spread"], [1, 0, 0])
        for x in [[5, 5, 5], [5, 6, 6], [6, 5, 6], [6, 6, 6]]:
            self.assertEqual(metrics(trio(x))["joint"], 1)
        for x in [[4, 5, 5], [5, 6, 7], [8, 8, 8]]:
            self.assertEqual(metrics(trio(x))["joint"], 0)
        with self.assertRaises(ValueError):
            metrics(trio([5, 6, 6])[:2])

    def test_exact_enumeration(self):
        chances = [0.7, 0.45, 0.56, 0.65, 0.81, 0.3, 0.12, 0.68]
        for limit in [3, 4, 6]:
            loss = 0.0
            for vector in product([False, True], repeat=8):
                prob = prod(
                    p if v else 1 - p for v, p in zip(vector, chances, strict=True)
                )
                streak = total = 0
                for v in vector:
                    total += v
                    streak = 0 if v else streak + 1
                    if streak == limit:
                        break
                loss += prob * distance(total)
            self.assertAlmostEqual(risk(chances, limit), loss, places=12)

    def test_same_start_and_board_invariants(self):
        rng = Random(36)
        pool = extract(fixture())
        both = False
        for seed in rng.sample(range(100), 9):
            boards = portfolio(pool, seed=seed, limit=2)
            for layout in boards:
                p = layout.export("test", "2026-03-10")
                validate(p)
                numbered = scan(p["grid"])
                same = {k[:-1] for k in numbered if k.endswith("D")} & {
                    k[:-1] for k in numbered if k.endswith("A")
                }
                for key in same:
                    a = numbered[key + "A"]
                    d = numbered[key + "D"]
                    self.assertEqual((a.row, a.col), (d.row, d.col))
                    both = True
                self.assertEqual(len({w["answer"] for w in p["words"]}), 8)
                self.assertEqual(len(layout.pairs), 8)
        self.assertTrue(both)

    def test_invalid_letters_overlaps_and_budget(self):
        self.assertIsNone(place({}, Slot(0, 0, "across", "TO")))
        self.assertIsNone(place({}, Slot(0, 0, "across", "A-B")))
        board = place({}, Slot(0, 0, "across", "APPLE"))
        assert board
        self.assertIsNone(place(board, Slot(0, 0, "across", "APPLE")))
        with self.assertRaisesRegex(ValueError, "budget"):
            portfolio([], limit=-1)
        with self.assertRaises(ValueError):
            scan(["##ABC####", "##E######"] + ["#########"] * 7)
        with self.assertRaises(ValueError):
            scan(["ABCDEFGHI", "#########", "ABCDEFGHI"] + ["#########"] * 6)
