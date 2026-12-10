
import unittest
import tempfile

from pathlib import Path
from unittest.mock import patch

from evaluation import (
    precision_at_k,
    ndcg_at_k,
    save_feedback,
    load_feedback,
    evaluate_ranked_ids
)


class TestEvaluation(unittest.TestCase):

    def test_perfect_precision(self):
        self.assertEqual(
            precision_at_k([2] * 10), 1.0
        )

    def test_half_relevant(self):
        ratings = [2, 1, 2, 1, 2, 0, 0, 0, 0, 0]

        self.assertEqual(
            precision_at_k(ratings), 0.5
        )

    def test_no_relevant_results(self):
        self.assertEqual(
            precision_at_k([0] * 10), 0.0
        )

    def test_fewer_than_ten_results(self):
        self.assertEqual(
            precision_at_k([2, 1, 2]), 0.3
        )

    def test_perfect_ranking(self):
        ratings = [2, 2, 1, 1, 0, 0]

        self.assertAlmostEqual(
            ndcg_at_k(ratings), 1.0
        )

    def test_poor_ranking(self):
        good = [2, 2, 1, 0, 0]
        bad = [0, 0, 1, 2, 2]

        self.assertGreater(
            ndcg_at_k(good),
            ndcg_at_k(bad)
        )

    def test_no_relevance_ndcg(self):
        self.assertEqual(
            ndcg_at_k([0, 0, 0]), 0.0
        )

    def test_empty_results(self):
        self.assertEqual(precision_at_k([]), 0.0)
        self.assertEqual(ndcg_at_k([]), 0.0)

    def test_invalid_rating(self):
        with self.assertRaises(ValueError):
            precision_at_k([2, 5, 1])

    def test_independent_ideal_ranking(self):
        actual = [1, 0]
        ideal = [2, 2, 1]

        self.assertLess(
            ndcg_at_k(actual, ideal_ratings=ideal),
            1.0
        )

    def test_independent_judgments(self):
        ranked_ids = ["a", "b"]

        judgments = {
            "a": 1,
            "b": 0,
            "c": 2
        }

        metrics = evaluate_ranked_ids(
            ranked_ids, judgments
        )

        self.assertEqual(
            metrics["precision_at_10"], 0.1
        )

        self.assertLess(
            metrics["ndcg_at_10"], 1.0
        )

    def test_missing_judgment(self):
        with self.assertRaises(ValueError):
            evaluate_ranked_ids(
                ["a", "b"],
                {"a": 2}
            )

    def test_duplicate_ranked_ids(self):
        with self.assertRaises(ValueError):
            evaluate_ranked_ids(
                ["a", "a"],
                {"a": 2}
            )

    def test_incomplete_feedback(self):
        with self.assertRaises(ValueError):
            save_feedback(
                "robotics",
                [{"id": "1"}],
                []
            )

    def test_feedback_storage(self):

        with tempfile.TemporaryDirectory() as folder:

            path = Path(folder) / "feedback.jsonl"

            with patch("evaluation.FEEDBACK_PATH", path):

                results = [{
                    "id": "test-1",
                    "name": "Test Professor",
                    "score": 5.0
                }]

                save_feedback(
                    "robotics",
                    results,
                    [2],
                    search_model="test"
                )

                feedback = load_feedback()

                self.assertEqual(len(feedback), 1)

                entry = feedback[0]

                self.assertEqual(
                    entry["query"], "robotics"
                )

                self.assertEqual(
                    entry["precision_at_10"], 0.1
                )

                self.assertEqual(
                    entry["results"][0]["relevance"], 2
                )

                self.assertEqual(
                    entry["search_model"], "test"
                )

                self.assertEqual(
                    entry["results"][0]["id"], "test-1"
                )


if __name__ == "__main__":
    unittest.main()
