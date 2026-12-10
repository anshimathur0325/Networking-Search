import json

from search import rank, get_searcher


SEARCH_MODEL = "hybrid"


def get_profile_count():
    return get_searcher().num_docs


def search_faculty(query, top_k=10):
    query = query.strip()

    if not query or top_k <= 0:
        return []

    # Retrieve ranked documents using Member 2's search engine.
    ranked_results = rank(
        query,
        method=SEARCH_MODEL,
        top_k=top_k
    )

    if not ranked_results:
        return []

    searcher = get_searcher()
    results = []

    for docid, score in ranked_results:
        profile = json.loads(
            searcher.doc(docid).raw()
        )

        email = profile.get("email") or ""
        office = profile.get("office") or ""

        contact = []

        if email:
            contact.append(f"Email: {email}")

        if office:
            contact.append(f"Office: {office}")

        # Convert backend documents into frontend profiles.
        result = {
            "id": docid,
            "name": profile.get("name") or "",
            "position": profile.get("position") or "",
            "source_url": profile.get("profile_url") or "",
            "research_interests": (
                profile.get("research_areas")
                or profile.get("research")
                or ""
            ),
            "research": profile.get("research") or "",
            "contact": contact,
            "email": email,
            "office": office,
            "publications": profile.get("publications") or "",
            "courses": profile.get("courses") or "",
            "score": float(score)
        }

        results.append(result)

    return results


if __name__ == "__main__":
    query = input("Enter a search query: ")

    results = search_faculty(query)

    print(f"\nFound {len(results)} results.\n")

    for rank_number, profile in enumerate(results, start=1):
        print(f"{rank_number}. {profile['name']}")
        print(f"Score: {profile['score']:.4f}")
        print(profile["research_interests"])
        print()