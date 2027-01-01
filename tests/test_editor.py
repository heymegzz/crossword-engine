from collections import Counter
from dataclasses import replace
from unittest import TestCase

from crossword.content import (
    complete,
    extract,
    hint,
    leak,
    proposals,
    prove,
    safe,
    split_story,
)
from crossword.news import BASE, NEWS, Article


def item(title, detail="", n=0):
    return Article(
        BASE + f"fixture-{n}/",
        title,
        "2026-03-10T13:12:00+05:30",
        NEWS,
        detail or title + ".",
    )


class Editorial(TestCase):
    def test_administration_review(self):
        tail = " CM Jane Smith reviews transport policy"
        self.assertIn(
            (
                "administration",
                "relationship",
                "State whose CM Jane Smith reviewed transport policy",
            ),
            proposals("Example" + tail, "State", "", tail),
        )

    def test_context_and_tense(self):
        self.assertNotEqual(
            hint("SERIES", "The team swept the ODI series in June"), "On screen"
        )
        self.assertFalse(complete("The couple also attended the ceremony"))
        self.assertFalse(
            complete("City where Inaugural of Winter Games are set to take place")
        )
        tail = " Assembly to hold an emergency session in March"
        self.assertIn(
            (
                "agenda",
                "relationship",
                "State whose Assembly is due to hold an emergency session in March",
            ),
            proposals("Example" + tail, "State", "", tail),
        )

    def test_no_missing_transition(self):
        self.assertFalse(complete("Next, she will open a village project on Friday"))

    def test_initials(self):
        t = "Dr. D. Rao and K. M. Roy beat U.S. opponents by 3.5 points at 9 a.m. in London. Japan won the title."
        self.assertEqual(
            split_story(t), [t.rsplit(". Japan")[0] + ".", "Japan won the title."]
        )

    def test_negative_cases(self):
        for title in [
            "A film opens with Indian Grandmaster D.",
            "Akashvani reports a new initiative for",
            "Tokyo welcomes singing duo K. M.",
            "A long trip in winter between",
            "Delhi PM meets a delegation from abroad and",
            "Sanction order extends talks with …",
            "A new edition of the annual games is",
            "Paris to host festival in",
            "The minister said he had visited Chennai",
            "Japan opens new tennis centre at",
            "Japan wins the final of the",
            "A total of eight athletes in Mumbai will take",
            "Minister says India has approved a plan",
        ]:
            self.assertFalse(extract([item(title)]), title)

    def test_context(self):
        self.assertNotEqual(
            hint("SOLAR", "State adds rooftop solar power in Pune"), "Space"
        )
        self.assertFalse(hint("AIR", "Air Force starts flights"))
        self.assertFalse(hint("SHOOTING", "Camera team begins shooting a movie"))

    def test_leakage(self):
        for answer, clue in [
            ("INDIA", "All In, Dia"),
            ("CUP", "FA Cups"),
            ("COLOUR", "Colorful skies"),
            ("SHOWS", "Brand new show"),
            ("DELHI", "New DEL-HI office"),
        ]:
            self.assertTrue(leak(answer, clue))
        self.assertFalse(leak("ROME", "Capital where the debate opened"))

    def test_evidence_reconstruction(self):
        report = item("Japan launches a space telescope in Tokyo")
        options = extract(
            [report, item("Canada defeats France in a hockey qualifier", n=3)]
        )
        self.assertTrue(all(prove(p) for p in options))
        self.assertIn("blank", {p.style for p in options})
        self.assertGreaterEqual(len({p.style for p in options}), 3)
        p = next(p for p in options if p.answer == "TOKYO")
        self.assertIn("where Japan launched", p.clue)
        for fake in [
            replace(p, clue=p.clue.replace("launched", "cancelled")),
            replace(
                p,
                article=replace(
                    report,
                    title=report.title.replace("launches", "cancels"),
                    body="Tokyo is in Japan.",
                ),
            ),
            replace(p, answer="NEWYORK"),
            replace(p, offset=1),
            replace(p, clue=p.clue + " in 2030"),
            replace(p, clue=p.clue.replace("Japan", "Nepal")),
        ]:
            self.assertFalse(prove(fake))

    def test_sensitive_and_boundary(self):
        for bad in [
            "Nine construction workers die from toxic gases",
            "Several miners died of injuries",
            "Actor dies after an accident",
            "A report of sexual assault",
            "Investigators confirm a suicide",
            "Families mourn the loss",
            "Two killed in a violent crash",
            "Hospital treating wounded victims",
        ]:
            self.assertFalse(safe(bad))
            self.assertFalse(
                extract([item("Japan launches a space telescope in Tokyo", bad)])
            )
        for ok in [
            "Tournament ends in a sudden-death playoff",
            "Diet survey focuses on school lunches",
            "Retailers launch a new drive for blood donation",
            "Peace talks resume after a ceasefire",
            "Artists dye fabrics at a Delhi exhibition",
        ]:
            self.assertTrue(safe(ok), ok)

    def test_empty_pool(self):
        diagnostics: Counter[str] = Counter()
        self.assertEqual(extract([item("Nine people die in fire")], diagnostics), [])
        self.assertTrue(diagnostics)
