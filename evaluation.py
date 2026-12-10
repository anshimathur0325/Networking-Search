
import json
import math

from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4


FEEDBACK_PATH = Path(__file__).parent / "feedback.jsonl"


def validate_ratings(ratings):
    if any(rating not in (0, 1, 2) for rating in ratings):
        raise ValueError("Ratings must be 0, 1, or 2.")


def precision_at_k(ratings, k=10):
    if k <= 0:
        raise ValueError("k must be positive.")

    validate_ratings(ratings)

    relevant = sum(rating > 0 for rating in ratings[:k])

    return relevant / k


def dcg(ratings, k=10):
    if k <= 0:
        raise ValueError("k must be positive.")

    validate_ratings(ratings)

    total = 0.0

    for index, rating in enumerate(ratings[:k]):
        gain = (2 ** rating) - 1
        discount = math.log2(index + 2)

        total += gain / discount

    return total


def ndcg_at_k(ratings, k=10, ideal_ratings=None):
    actual_score = dcg(ratings, k)

    # Interactive feedback uses the retrieved results
    # unless a larger judgment set is supplied.
    if ideal_ratings is None:
        ideal_ratings = ratings

    ideal_order = sorted(ideal_ratings, reverse=True)
    ideal_score = dcg(ideal_order, k)

    if ideal_score == 0:
        if actual_score > 0:
            raise ValueError("Invalid ideal relevance ratings.")

        return 0.0

    if actual_score > ideal_score + 1e-9:
        raise ValueError(
            "The ideal ranking must include all judged results."
        )

    return actual_score / ideal_score


def save_feedback(
    query,
    results,
    ratings,
    search_model="temporary_keyword_v2"
):
    if not query.strip():
        raise ValueError("The query cannot be empty.")

    if not results:
        raise ValueError("There are no results to evaluate.")

    if len(results) != len(ratings):
        raise ValueError("Every result must have a rating.")

    validate_ratings(ratings)

    entry = {
        "evaluation_id": str(uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "query": query,
        "search_model": search_model,
        "result_count": len(results),
        "precision_at_10": precision_at_k(ratings),
        "ndcg_at_10": ndcg_at_k(ratings),
        "evaluation_scope": "retrieved_results",
        "results": []
    }

    for index, profile in enumerate(results):
        score = profile.get("score")

        entry["results"].append({
            "rank": index + 1,
            "id": str(
                profile.get("id")
                or profile.get("record_id")
                or profile.get("source_url")
                or ""
            ),
            "name": profile.get("name"),
            "score": float(score) if score is not None else None,
            "relevance": ratings[index]
        })

    with FEEDBACK_PATH.open("a", encoding="utf-8") as file:
        file.write(json.dumps(entry, ensure_ascii=False) + "\n")

    return entry


def load_feedback():
    if not FEEDBACK_PATH.exists():
        return []

    feedback = []

    with FEEDBACK_PATH.open("r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                feedback.append(json.loads(line))

    return feedback


def evaluate_ranked_ids(ranked_ids, judgments, k=10):
    """
    Evaluate a ranking against independently assigned
    relevance judgments.

    judgments maps faculty IDs to relevance grades.
    Every returned profile must have a judgment.
    """

    top_ids = ranked_ids[:k]

    if len(top_ids) != len(set(top_ids)):
        raise ValueError("Duplicate faculty IDs in ranking.")

    missing = [
        faculty_id for faculty_id in top_ids
        if faculty_id not in judgments
    ]

    if missing:
        raise ValueError(
            "Some retrieved profiles have not been judged."
        )

    ratings = [
        judgments[faculty_id]
        for faculty_id in top_ids
    ]

    ideal_ratings = list(judgments.values())

    return {
        "precision_at_10": precision_at_k(ratings, k),
        "ndcg_at_10": ndcg_at_k(
            ratings,
            k,
            ideal_ratings=ideal_ratings
        )
    }
