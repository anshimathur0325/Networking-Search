
import re
from functools import lru_cache

from data_loader import load_profiles


SEARCH_MODEL = "temporary_keyword_v2"

STOP_WORDS = {
    "a", "an", "the", "in", "at", "of",
    "and", "for", "with", "who", "is",
    "find", "researchers", "professors",
    "professor", "faculty", "research",
    "someone", "interested", "looking",
    "i", "want", "to", "me", "on"
}


@lru_cache(maxsize=1)
def get_profiles():
    return load_profiles()


def tokenize(text):
    # Keep special programming language names intact.
    pattern = (
        r"(?<!\w)c\+\+(?!\w)"
        r"|(?<!\w)c#(?!\w)"
        r"|(?<!\w)\.net\b"
        r"|\b\w+\b"
    )

    return set(re.findall(pattern, text.lower()))


def search_faculty(query, top_k=10):
    query_words = tokenize(query) - STOP_WORDS

    if not query_words or top_k <= 0:
        return []

    profiles = get_profiles()
    results = []

    # Research interests and skills are more useful
    # than general information such as affiliation.
    fields = {
        "name": 5,
        "research_interests": 4,
        "skills": 4,
        "projects": 3,
        "publications": 2,
        "experience": 2,
        "education": 1,
        "position": 1,
        "affiliation": 1
    }

    for profile in profiles:
        score = 0
        matched_fields = []
        matched_terms = set()

        for field, weight in fields.items():
            text = str(profile.get(field) or "")
            words = tokenize(text)

            matches = query_words & words

            if matches:
                score += len(matches) * weight

                matched_fields.append(
                    field.replace("_", " ")
                )

                matched_terms.update(matches)

        if score == 0:
            continue

        # Favor profiles that match more of the query.
        coverage = len(matched_terms) / len(query_words)
        score *= coverage

        result = profile.copy()

        result["id"] = (
            profile.get("id")
            or profile.get("record_id")
            or profile.get("source_url")
        )

        result["score"] = float(score)
        result["matched_fields"] = matched_fields
        result["matched_terms"] = sorted(matched_terms)

        results.append(result)

    results.sort(
        key=lambda profile: (
            -profile["score"],
            profile.get("name") or ""
        )
    )

    return results[:top_k]


if __name__ == "__main__":
    query = input("Enter a search query: ")
    results = search_faculty(query)

    print(f"\nFound {len(results)} results.\n")

    for rank, profile in enumerate(results, start=1):
        print(f"{rank}. {profile['name']}")
        print(f"Score: {profile['score']:.2f}")
        print(f"Matched: {profile['matched_terms']}")
        print()
