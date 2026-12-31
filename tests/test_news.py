from unittest import TestCase
from unittest.mock import patch

from crossword.news import ART, BASE, NEWS, SPORT, classify, edition, parse


class Archive(TestCase):
    def setUp(self):
        self.post = {
            "title": {"rendered": "Film festival opens today in London"},
            "link": BASE + "story/",
            "content": {
                "rendered": "<p>An independent cinema screened films in London. </p>"
                * 5
                + "<script>ignore()</script>"
            },
            "date": "2025-04-05T00:01:00",
            "date_gmt": "2025-04-04T18:31:00",
            "categories": [37],
        }

    def test_publication(self):
        a = parse(self.post, "2025-04-05")
        self.assertNotIn("ignore", a.body)
        self.assertEqual((a.topic, a.day), (ART, "2025-04-05"))
        for change in [
            {"date_gmt": "2025-04-03T18:31:00"},
            {"link": "https://example.org/"},
            {"content": {"rendered": "tiny"}},
        ]:
            with self.assertRaises(ValueError):
                parse(self.post | change, "2025-04-05")
        with self.assertRaises(ValueError):
            parse(self.post, "2025-04-06")

    def test_topics(self):
        self.assertEqual(classify("Football finals", []), SPORT)
        self.assertEqual(classify("Budget vote", []), NEWS)
        self.assertEqual(classify("Weather update", []), "other")

    @patch("crossword.news.request")
    def test_future(self, get):
        with self.assertRaises(ValueError):
            edition("2999-01-01")
        get.assert_not_called()
