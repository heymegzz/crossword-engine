from unittest import TestCase
from unittest.mock import patch

from crossword.news import ART, NEWS, SECTIONS, SPORT, classify, edition, parse
from tests import test_news


class Beats(TestCase):
    def test_secondary_activities_cannot_open_a_story(self):
        self.assertEqual(
            classify(
                "Local regiment marks the anniversary with a parade",
                [37],
                "The programme included music and screenings of films.",
            ),
            "other",
        )
        self.assertEqual(
            classify(
                "New cinema opens with premieres", [37], "Local leaders attended."
            ),
            ART,
        )
        self.assertEqual(
            classify(
                "Regional museum reopens this week",
                [37],
                "A dance troupe and an actress performed nearby.",
            ),
            "other",
        )

    def test_categories(self):
        self.assertEqual(SECTIONS[43], "health")
        for idx, expect in [
            (11, SPORT),
            (384, ART),
            (39, NEWS),
            (41706, "other"),
            (43, "other"),
            (33, "other"),
            (12, "other"),
            (1, "other"),
            (37, "other"),
        ]:
            self.assertEqual(classify("Local update", [idx]), expect)

    def test_out_of_beat(self):
        for title in [
            "Bird flu confirmed in Kollam district",
            "IMD warns of two cyclones in the Indian Ocean",
            "Brief snowfall suspends winter pilgrimage",
            "National Symposium of Poets in Kolkata",
            "Minister opens hospital in Assam",
            "PM Modi visits wildlife sanctuary",
            "Health department confirms dengue outbreak",
            "Delhi Traffic Police announces diversions for concert",
            "India marks Heritage Day",
            "Council records dense fog in northern districts",
            "An ordinary dispatch",
        ]:
            self.assertEqual(classify(title, [41706]), "other", title)

    def test_in_beat(self):
        for beat, titles in [
            (
                SPORT,
                [
                    "Cricket final in Pune",
                    "Chess title claimed after a draw",
                    "Football championship opens today",
                ],
            ),
            (
                NEWS,
                [
                    "Elections announced",
                    "Chip maker acquires music company",
                    "Cabinet approves hospital reform policy",
                    "GDP estimate rises again",
                    "Company unveils AI software",
                    "Budget vote",
                    "Voters head to polls",
                ],
            ),
            (
                ART,
                [
                    "Film festival opens in London",
                    "Celebrity wins music award",
                    "Actor speaks about cinema",
                    "Singer releases new album",
                    "President presents film awards",
                ],
            ),
        ]:
            for title in titles:
                self.assertEqual(classify(title, []), beat, title)
        self.assertEqual(
            classify(
                "Cultural festival opens",
                [],
                "The music concert included singers and dancers.",
            ),
            ART,
        )
        self.assertEqual(
            classify("Minister congratulates cricket champions", [41706]), SPORT
        )

    def test_late_edit(self):
        t = test_news.Archive()
        t.setUp()
        with self.assertRaises(ValueError):
            parse(
                t.post
                | {
                    "modified": "2025-04-06T00:01:00",
                    "modified_gmt": "2025-04-05T18:31:00",
                },
                "2025-04-05",
            )

    @patch("crossword.news.request")
    def test_reserved(self, fetch):
        from crossword.experiment import RESERVED

        for d in RESERVED:
            with self.assertRaises(ValueError):
                edition(d)
        fetch.assert_not_called()
