
import json
from pathlib import Path


DATA_PATH = (
    Path(__file__).parent
    / "faculty_output"
    / "uiuc_faculty.jsonl"
)


def load_profiles():
    profiles = []
    seen_urls = set()

    prefix = (
        "https://siebelschool.illinois.edu"
        "/about/people/all-faculty/"
    )

    excluded_pages = {
        "department-faculty",
        "affiliate-faculty",
        "emeritus-faculty"
    }

    with DATA_PATH.open("r", encoding="utf-8-sig") as file:
        for line in file:

            if not line.strip():
                continue

            profile = json.loads(line)

            name = (profile.get("name") or "").strip()
            url = (profile.get("source_url") or "").strip()

            if not name or not url:
                continue

            if not url.startswith(prefix):
                continue

            page = url.rstrip("/").split("/")[-1]

            if page in excluded_pages:
                continue

            normalized_url = url.rstrip("/")

            if normalized_url in seen_urls:
                continue

            seen_urls.add(normalized_url)

            profile["id"] = (
                profile.get("id")
                or profile.get("record_id")
                or normalized_url
            )

            profiles.append(profile)

    return profiles


if __name__ == "__main__":
    profiles = load_profiles()

    print(f"Loaded {len(profiles)} faculty profiles.")

    for profile in profiles[:5]:
        print(profile["name"])
