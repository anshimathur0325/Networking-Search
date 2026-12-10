
import json
import unittest

from unittest.mock import patch, MagicMock

from search_adapter import (
    search_faculty,
    get_profile_count
)


class TestSearchAdapter(unittest.TestCase):

    def test_empty_query(self):
        self.assertEqual(search_faculty(""), [])

    def test_whitespace_query(self):
        self.assertEqual(search_faculty("   "), [])

    def test_invalid_limit(self):
        self.assertEqual(
            search_faculty("robotics", top_k=0),
            []
        )

    @patch("search_adapter.rank")
    def test_no_results(self, mock_rank):
        mock_rank.return_value = []

        self.assertEqual(
            search_faculty("nonexistent"),
            []
        )

    @patch("search_adapter.get_searcher")
    def test_profile_count(self, mock_searcher):
        mock_searcher.return_value.num_docs = 81

        self.assertEqual(get_profile_count(), 81)

    @patch("search_adapter.get_searcher")
    @patch("search_adapter.rank")
    def test_profile_conversion(
        self, mock_rank, mock_searcher
    ):
        mock_rank.return_value = [
            ("faculty1", 2.5)
        ]

        profile = {
            "name": "Test Professor",
            "position": "Professor",
            "email": "test@example.com",
            "office": "Room 100",
            "profile_url": "https://example.com",
            "research_areas": "Robotics",
            "research": "Autonomous robotic systems",
            "courses": "Introduction to Robotics",
            "publications": "Robotics research paper"
        }

        document = MagicMock()
        document.raw.return_value = json.dumps(profile)

        mock_searcher.return_value.doc.return_value = document

        results = search_faculty("robotics")

        self.assertEqual(len(results), 1)

        result = results[0]

        self.assertEqual(result["id"], "faculty1")
        self.assertEqual(result["name"], "Test Professor")
        self.assertEqual(result["score"], 2.5)
        self.assertEqual(result["research_interests"], "Robotics")
        self.assertEqual(result["source_url"], "https://example.com")
        self.assertEqual(result["courses"], "Introduction to Robotics")

        self.assertIn(
            "Email: test@example.com",
            result["contact"]
        )

        self.assertIn(
            "Office: Room 100",
            result["contact"]
        )

    @patch("search_adapter.get_searcher")
    @patch("search_adapter.rank")
    def test_ranking_order(
        self, mock_rank, mock_searcher
    ):
        mock_rank.return_value = [
            ("faculty2", 5.0),
            ("faculty1", 3.0)
        ]

        document = MagicMock()
        document.raw.return_value = json.dumps({
            "name": "Test Professor"
        })

        mock_searcher.return_value.doc.return_value = document

        results = search_faculty("machine learning")

        self.assertEqual(
            [result["id"] for result in results],
            ["faculty2", "faculty1"]
        )

    @patch("search_adapter.get_searcher")
    @patch("search_adapter.rank")
    def test_missing_optional_fields(
        self, mock_rank, mock_searcher
    ):
        mock_rank.return_value = [
            ("faculty1", 1.0)
        ]

        document = MagicMock()
        document.raw.return_value = json.dumps({
            "name": "Test Professor"
        })

        mock_searcher.return_value.doc.return_value = document

        result = search_faculty("robotics")[0]

        self.assertEqual(result["contact"], [])
        self.assertEqual(result["source_url"], "")
        self.assertEqual(result["research_interests"], "")

    @patch("search_adapter.get_searcher")
    @patch("search_adapter.rank")
    def test_research_fallback(
        self, mock_rank, mock_searcher
    ):
        mock_rank.return_value = [
            ("faculty1", 1.0)
        ]

        document = MagicMock()
        document.raw.return_value = json.dumps({
            "name": "Test Professor",
            "research": "Distributed systems"
        })

        mock_searcher.return_value.doc.return_value = document

        result = search_faculty("systems")[0]

        self.assertEqual(
            result["research_interests"],
            "Distributed systems"
        )

    @patch("search_adapter.rank")
    def test_limit_forwarded(self, mock_rank):
        mock_rank.return_value = []

        search_faculty("robotics", top_k=3)

        mock_rank.assert_called_once_with(
            "robotics",
            method="hybrid",
            top_k=3
        )


if __name__ == "__main__":
    unittest.main()
