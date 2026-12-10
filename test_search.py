
import unittest

from unittest.mock import patch
from search_adapter import search_faculty, tokenize


class TestSearch(unittest.TestCase):

    def test_cpp_tokenization(self):
        self.assertEqual(
            tokenize("C++"), {"c++"}
        )

    def test_csharp_tokenization(self):
        self.assertEqual(
            tokenize("C#"), {"c#"}
        )

    def test_dotnet_tokenization(self):
        self.assertEqual(
            tokenize(".NET"), {".net"}
        )

    def test_case_insensitive(self):
        self.assertEqual(
            tokenize("Machine Learning"),
            tokenize("machine learning")
        )

    def test_empty_query(self):
        self.assertEqual(
            search_faculty(""), []
        )

    def test_stop_words_only(self):
        self.assertEqual(
            search_faculty("find a professor"), []
        )

    def test_unmatched_query(self):

        profiles = [{
            "name": "Test Professor",
            "research_interests": ["Robotics"]
        }]

        with patch(
            "search_adapter.get_profiles",
            return_value=profiles
        ):
            self.assertEqual(
                search_faculty("xyznonexistent"), []
            )

    def test_cpp_does_not_match_c(self):

        profiles = [
            {
                "name": "Professor A",
                "skills": ["C"]
            },
            {
                "name": "Professor B",
                "skills": ["C++"]
            }
        ]

        with patch(
            "search_adapter.get_profiles",
            return_value=profiles
        ):
            results = search_faculty("C++")

            self.assertEqual(len(results), 1)

            self.assertEqual(
                results[0]["name"], "Professor B"
            )

    def test_ranking(self):

        profiles = [
            {
                "name": "Professor A",
                "publications": ["Machine learning"]
            },
            {
                "name": "Professor B",
                "research_interests": ["Machine learning"]
            }
        ]

        with patch(
            "search_adapter.get_profiles",
            return_value=profiles
        ):
            results = search_faculty("machine learning")

            self.assertEqual(
                results[0]["name"], "Professor B"
            )

    def test_matched_fields(self):

        profiles = [{
            "name": "Professor A",
            "research_interests": ["Robotics"]
        }]

        with patch(
            "search_adapter.get_profiles",
            return_value=profiles
        ):
            results = search_faculty("robotics")

            self.assertIn(
                "research interests",
                results[0]["matched_fields"]
            )

            self.assertIn(
                "robotics",
                results[0]["matched_terms"]
            )

    def test_result_limit(self):

        profiles = [
            {
                "name": f"Professor {i}",
                "research_interests": ["Robotics"]
            }
            for i in range(15)
        ]

        with patch(
            "search_adapter.get_profiles",
            return_value=profiles
        ):
            results = search_faculty(
                "robotics", top_k=10
            )

            self.assertEqual(len(results), 10)


if __name__ == "__main__":
    unittest.main()
