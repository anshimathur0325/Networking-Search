"""
preprocess.py
=========================
Loads faculty profiles from Supabase, cleans them, and writes the documents
that Pyserini indexes.

How to run:
    python preprocess.py            # load from Supabase (needs .env)
    python preprocess.py jsonl      # load from Member 1's faculty_output/uiuc_faculty.jsonl

Why we parse raw_text ourselves:
    Member 1's Ollama extraction left most structured fields empty
    (skills 0/98, contact 6/98). But every profile page uses the same headings
    ("Education", "Research Areas", "Recent Courses Taught", ...), so we split
    the page text by those headings instead.

Output:
    data/docs/docs.jsonl -> one JSON document per faculty member
"""

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------
PROJECT_DIR = Path(__file__).resolve().parent
DOCS_DIR = PROJECT_DIR / "data" / "docs"
LOCAL_JSONL_FILE = PROJECT_DIR / "faculty_output" / "uiuc_faculty.jsonl"

# Pages in the directory that list many people instead of one person
LISTING_PAGES = ["all-faculty", "department-faculty", "affiliate-faculty", "emeritus-faculty"]

# Heading on the profile page -> field it goes into in our search document.
# "other" sections stay searchable in "contents" but get no extra weight.
HEADINGS = {
    "Research Statement": "research",
    "Research Interests": "research",
    "Research Areas": "research",
    "Recent Courses Taught": "courses",
    "Selected Articles in Journals": "publications",
    "Articles in Conference Proceedings": "publications",
    "Books Authored or Co-Authored": "publications",
    "Books Edited or Co-Edited": "publications",
    "Chapters in Books": "publications",
    "Patents": "publications",
    "Reports": "publications",
    "Education": "other",
    "Biography": "other",
    "Academic Positions": "other",
    "For More Information": "other",
    "Teaching Honors": "other",
    "Research Honors": "other",
    "Other Honors": "other",
    "Honors": "other",
    "Undergraduate Research Opportunities": "other",
    "Professional Highlights": "other",
    "Teaching Statement": "other",
    "Journal Editorships": "other",
    "Professional Societies": "other",
    "Service on Department Committees": "other",
    "Service on College Committees": "other",
    "Service on Campus Committees": "other",
    "Other Professional Activities": "other",
    "Professional Registrations": "other",
}


# ---------------------------------------------------------------------
# Loading the data
# ---------------------------------------------------------------------
def load_from_supabase():
    """Read every row of the faculty table."""
    from supabase import create_client

    # The table has Row Level Security on, so the publishable (anon) key returns 0 rows.
    # Use the secret / service role key, and only on the backend.
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    client = create_client(url, key)

    response = client.table("faculty").select("*").limit(5000).execute()
    return response.data


def load_from_jsonl(path=LOCAL_JSONL_FILE):
    """
    Read Member 1's local export.

    The notebook writes the two characters backslash + n between records
    instead of a real newline, so the whole file is one line. We read the
    JSON objects one after another and skip whatever separates them.
    """
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()

    decoder = json.JSONDecoder()
    records = []
    position = 0
    while position < len(text):
        if text.startswith("\\n", position):        # literal backslash + n
            position += 2
        elif text[position].isspace():               # real newline or space
            position += 1
        else:
            record, position = decoder.raw_decode(text, position)
            records.append(record)
    return records


# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------
def clean_text(text):
    """Collapse line breaks, tabs, and repeated spaces into single spaces."""
    if not text:
        return ""
    text = text.replace("\xa0", " ")               
    return " ".join(text.split())


def get_netid(url):
    """https://.../all-faculty/hanj -> 'hanj' (used as the document id)."""
    return url.rstrip("/").split("/")[-1]


def is_profile_page(url):
    """True for one person's profile, False for directory pages (Staff, All Faculty, ...)."""
    if "/about/people/all-faculty/" not in url:
        return False
    return get_netid(url) not in LISTING_PAGES


def find_headings(text):
    """
    Find where each heading starts in the page text.
    Returns a list of (position, heading) sorted by position.

    Rules:
    - only the first occurrence of each heading counts
    - skip "Education" inside "Computers and Education" (text before it ends in "and ")
    - check longer headings first, so "Honors" inside "Teaching Honors" is not counted twice
    """
    found = []
    taken = []          # (start, end) character ranges already used by a heading

    headings_longest_first = sorted(HEADINGS.keys(), key=len, reverse=True)
    for heading in headings_longest_first:
        start = 0
        while True:
            position = text.find(heading, start)
            if position == -1:
                break
            end = position + len(heading)

            overlaps = False
            for taken_start, taken_end in taken:
                if position < taken_end and end > taken_start:
                    overlaps = True
            if text[:position].endswith("and ") or overlaps:
                start = position + 1      # keep looking further in the text
                continue

            found.append((position, heading))
            taken.append((position, end))
            break

    found.sort()
    return found


def parse_header(header, fallback_name):
    """
    The header is the text before the first heading, for example:
      "Timothy Bretl Timothy Bretl he/him/his Professor, Aerospace Engineering
       (217) 244-3126 tbretl@illinois.edu 158 Coordinated Science Laboratory"

    The name is printed twice, then pronouns, position, phone, email, and office.
    """
    words = header.split()

    # 1. Name: find the first n words that are repeated right after themselves
    name = fallback_name
    rest = words
    for n in range(1, 8):
        if len(words) >= 2 * n and words[:n] == words[n:2 * n]:
            name = " ".join(words[:n])
            rest = words[2 * n:]
            break

    # 2. Walk through the remaining words and sort them into position / phone / email / office
    position_words = []
    office_words = []
    email = ""
    phone = ""
    i = 0
    while i < len(rest):
        word = rest[i]
        if "@" in word and not email:
            email = word
        elif word.startswith("(") and word.endswith(")") and word[1:-1].isdigit() and not phone:
            # phone numbers look like "(217) 244-3126"
            if i + 1 < len(rest):
                phone = word + " " + rest[i + 1]
                i += 1
        elif "/" in word and word.split("/")[0].lower() in ("he", "she", "they"):
            pass                                  # pronouns, e.g. "he/him/his": not part of the position
        elif email:
            office_words.append(word)             # everything after the email is the office
        elif not phone:
            position_words.append(word)           # everything before phone/email is the position
        i += 1

    position = " ".join(position_words).strip(" ,")
    office = " ".join(office_words)
    if len(office) > 100:                         # page had no headings: this is body text, not an office
        office = ""

    return name, position, email, phone, office


# ---------------------------------------------------------------------
# Turning one record into one search document
# ---------------------------------------------------------------------
def make_profile(record):
    text = clean_text(record.get("raw_text"))

    # "Related News" names OTHER faculty, so a search for "Zhai" would return
    # Jiawei Han. Cut the page there.
    text = text.split("Related News")[0]

    # Split the page into the header and its sections
    headings = find_headings(text)
    if headings:
        header = text[:headings[0][0]]
    else:
        header = text

    fields = {"research": "", "courses": "", "publications": ""}
    research_areas = ""
    for index in range(len(headings)):
        position, heading = headings[index]
        section_start = position + len(heading)
        if index + 1 < len(headings):
            section_end = headings[index + 1][0]
        else:
            section_end = len(text)
        section_text = text[section_start:section_end].strip()

        field = HEADINGS[heading]
        if field in fields:
            fields[field] = fields[field] + " " + section_text
        if heading == "Research Areas":
            research_areas = section_text

    name, position, email, phone, office = parse_header(header, record.get("name", ""))

    # Add any research interests Ollama extracted that are not already on the page
    for interest in record.get("research_interests") or []:
        if interest.lower() not in fields["research"].lower():
            fields["research"] = fields["research"] + " " + interest

    return {
        "id": get_netid(record["source_url"]),        # e.g. "hanj", readable in qrels files
        "name": name,
        "position": position,
        "email": email,
        "office": office,
        "profile_url": record["source_url"],
        "research_areas": research_areas,
        "contents": text,                              # everything, used by plain BM25
        "research": fields["research"].strip(),
        "courses": fields["courses"].strip(),
        "publications": fields["publications"].strip(),
    }


# ---------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------
def main(source):
    if source == "jsonl":
        records = load_from_jsonl()
    else:
        records = load_from_supabase()

    profiles = {}
    for record in records:
        url = record.get("source_url", "")
        if is_profile_page(url):
            profile = make_profile(record)
            profiles[profile["id"]] = profile          # same id twice -> keep one

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    with open(DOCS_DIR / "docs.jsonl", "w", encoding="utf-8") as f:
        for profile in profiles.values():
            f.write(json.dumps(profile, ensure_ascii=False) + "\n")

    print(f"{len(records)} records -> {len(profiles)} faculty profiles written to {DOCS_DIR / 'docs.jsonl'}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        main(sys.argv[1])
    else:
        main("supabase")