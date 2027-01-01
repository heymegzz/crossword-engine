from unittest import TestCase

from crossword.content import extract, folded
from crossword.grid import Slot, place, portfolio, scan, validate
from crossword.news import TOPICS, Article


def fixture():
    # Repeated identical masked headlines now fail the ambiguity check. A distinct,
    # public event number gives each synthetic dispatch its own retrieval cue.
    batch = [
        Article(
            f"https://example.org/{i}",
            f"{name} reports tourism boom as trade expands by {i + 3}%",
            "2026-03-10T09:00:00+05:30",
            TOPICS[i % 4],
            f"Flights to {name} attract visitors on route {i + 20}. Local officials presented findings in Paris.",
        )
        for i, name in enumerate(
            [
                "Japan",
                "China",
                "Nepal",
                "Bhutan",
                "Germany",
                "France",
                "Spain",
                "Italy",
                "Canada",
                "Sweden",
                "Ireland",
                "Oman",
                "Egypt",
                "Qatar",
                "Kenya",
                "Belgium",
                "Austria",
                "Syria",
                "Norway",
                "Greece",
                "London",
                "Tokyo",
            ]
        )
    ]

    from dataclasses import replace

    return [
        replace(
            item,
            body=f"The tourism board of {neighbour.title.split()[0]} approved an expansion in {item.title.split()[0]} with {i + 10} hotels.",
        )
        for i, (item, neighbour) in enumerate(
            zip(batch, batch[5:] + batch[:5], strict=True)
        )
    ]


class Geometry(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = portfolio(extract(fixture()), limit=2)[0]

    def test_runs(self):
        p = self.layout.export("dev", "2026-03-10")
        validate(p)
        self.assertEqual(len(scan(p["grid"])), 8)
        for w in p["words"]:
            self.assertEqual(p["grid"][w["row"] - 1][w["col"] - 1], w["answer"][0])
            self.assertNotIn(w["answer"], folded(w["clue"]))
        for key, value in [
            ("row", 0),
            ("col", 10),
            ("answer", p["words"][1]["answer"]),
            ("id", p["words"][1]["id"]),
            ("clue", " ".join(p["words"][0]["answer"])),
        ]:
            copy = self.layout.export("dev", "2026-03-10")
            copy["words"][0][key] = value
            with self.assertRaises(ValueError):
                validate(copy)

    def test_bounds_sides_conflicts(self):
        b = place({}, Slot(0, 0, "across", "CAT"))
        assert b
        self.assertIsNotNone(place(b, Slot(0, 0, "down", "CAR")))
        for s in [
            Slot(0, 0, "down", "BAT"),
            Slot(1, 0, "across", "CAR"),
            Slot(2, 2, "down", "DOG"),
            Slot(8, 0, "down", "DOG"),
            Slot(0, 3, "down", "DOG"),
            Slot(-1, 0, "down", "ACE"),
        ]:
            self.assertIsNone(place(b, s))

    def test_reconstruction(self):
        for g in [
            ["X" * 9] * 8,
            ["!" * 9] * 9,
            ["AB#######"] + ["#########"] * 8,
            ["CAT###DOG"] + ["#########"] * 8,
        ]:
            with self.assertRaises(ValueError):
                scan(g)
        with self.assertRaises(ValueError):
            portfolio([])
        self.assertEqual(folded("Ha-i.t i"), "HAITI")

    def test_evidence(self):
        for pair in extract(fixture()):
            self.assertIn(
                pair.answer, (pair.article.title + " " + pair.article.body).upper()
            )
            self.assertNotIn(pair.answer, folded(pair.clue))
