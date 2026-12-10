"""
search.py
=========================
Builds the Pyserini index and ranks faculty for a student's request.

How to run:
    python search.py build      # build the index from data/docs (run preprocess.py first)
    python search.py            # type queries and see the results

How the frontend uses it:
    from search import search_contacts
    results = search_contacts("I want to build chatbots")
    # 10 contacts, best first. Show results[:3] first.

Ranking methods (compared in evaluate.py):
    bm25     BM25 on the whole profile (the MP1 baseline)
    fielded  BM25 over several fields, with research text weighted highest
    hybrid   fielded search for the query AND for Ollama's expanded terms,
             merged with reciprocal rank fusion (like MP2 Task 3)
"""

import json
import subprocess
import sys
from pathlib import Path

# ---------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------
PROJECT_DIR = Path(__file__).resolve().parent
DOCS_DIR = PROJECT_DIR / "data" / "docs"
INDEX_DIR = PROJECT_DIR / "data" / "index"

OLLAMA_MODEL = "llama3.2"

# How much a match in each field counts. "contents" holds the whole page.
FIELD_WEIGHTS = {"contents": 1.0, "research": 2.0, "publications": 0.7, "courses": 0.5}

# Words that appear on almost every profile, so they only add noise to a query
NOISE_WORDS = ["professor", "professors", "faculty", "mentor", "someone", "who", "find", "looking",
               "interested", "want", "work", "works", "working", "research", "build", "uiuc", "people"]

# Common acronyms -> full form, so "ML" also matches "machine learning"
ACRONYMS = {
    "ai": "artificial intelligence",
    "ml": "machine learning",
    "nlp": "natural language processing",
    "hci": "human computer interaction",
    "llm": "large language models",
    "cv": "computer vision",
    "hpc": "high performance computing",
    "os": "operating systems",
    "db": "databases",
}


# ---------------------------------------------------------------------
# Index
# ---------------------------------------------------------------------
def build_index():
    """Same Pyserini command as MP1, plus extra fields we can weight separately."""
    cmd = [
        sys.executable, "-m", "pyserini.index.lucene",
        "--collection", "JsonCollection",
        "--input", str(DOCS_DIR),
        "--index", str(INDEX_DIR),
        "--generator", "DefaultLuceneDocumentGenerator",
        "--fields", "research", "publications", "courses",
        "--threads", "1",
        "--storeRaw",
    ]
    subprocess.run(cmd, check=True)


# The searcher takes a few seconds to load (it starts Java), so we load it
# once, the first time it is needed, and reuse it for every search.
searcher = None


def get_searcher():
    global searcher
    if searcher is None:
        from pyserini.search.lucene import LuceneSearcher
        searcher = LuceneSearcher(str(INDEX_DIR))
        searcher.set_bm25(k1=0.9, b=0.4)
    return searcher


# ---------------------------------------------------------------------
# Query processing
# ---------------------------------------------------------------------
def clean_query(query):
    """Drop noise words and add the full form of acronyms (ML -> machine learning)."""
    kept_words = []
    for word in query.split():
        lower_word = word.lower().strip(".,?!'")
        if lower_word in NOISE_WORDS:
            continue
        kept_words.append(word)
        if lower_word in ACRONYMS:
            kept_words.append(ACRONYMS[lower_word])

    if not kept_words:              # everything was a noise word: use the query as typed
        return query
    return " ".join(kept_words)


# Ollama answers we already got, so a repeated query does not call the model again
ollama_cache = {}


def expand_with_ollama(query):
    """
    Ask Ollama for the topics in the request plus related terms
    (for example "chatbots" -> "dialogue systems, conversational AI").
    Returns "" if Ollama is not running, so search still works without it.
    """
    if query in ollama_cache:
        return ollama_cache[query]

    prompt = ("A student is searching for UIUC computer science faculty to contact. "
              "List the research topics in their request plus up to 5 closely related technical terms "
              "that a faculty profile on these topics would contain. Reply with the terms only, "
              f"separated by commas.\n\nStudent request: {query}")
    try:
        import ollama
        reply = ollama.chat(
            model=OLLAMA_MODEL,
            messages=[{"role": "user", "content": prompt}],
            options={"temperature": 0, "num_predict": 40},   # short answer = faster
            keep_alive="30m",                                # keep the model loaded between searches
        )
        expansion = reply["message"]["content"].replace("\n", " ")
    except Exception as e:
        print(f"(Ollama unavailable, searching without expansion: {e})")
        return ""

    ollama_cache[query] = expansion
    return expansion


# ---------------------------------------------------------------------
# Ranking
# ---------------------------------------------------------------------
def recip_rank_fusion(ranked_lists, k=60):
    """Same idea as MP2 Task 3: each list gives 1 / (k + rank) to each document in it."""
    fused_scores = {}
    for ranked_list in ranked_lists:
        for rank, (docid, score) in enumerate(ranked_list, start=1):
            if docid not in fused_scores:
                fused_scores[docid] = 0.0
            fused_scores[docid] += 1.0 / (k + rank)
    return sorted(fused_scores.items(), key=lambda x: x[1], reverse=True)


def rank(query, method="hybrid", top_k=10):
    """Returns a ranked list of (docid, score), best first."""
    searcher = get_searcher()

    # 1. Baseline: plain BM25 on the whole profile, query as typed (MP1)
    if method == "bm25":
        hits = searcher.search(query, k=top_k)
        return [(hit.docid, hit.score) for hit in hits]

    # 2. Fielded: cleaned query, research text counts most
    hits = searcher.search(clean_query(query), k=30, fields=FIELD_WEIGHTS)
    fielded_results = [(hit.docid, hit.score) for hit in hits]

    # Short queries ("robotics", "machine learning") already use the words profiles
    # use, so they skip Ollama. Ollama helps most with longer requests.
    if method == "fielded" or len(clean_query(query).split()) <= 3:
        return fielded_results[:top_k]

    # 3. Hybrid: also search for Ollama's terms, then merge the two lists
    expansion = expand_with_ollama(query)
    if not expansion:
        return fielded_results[:top_k]
    hits = searcher.search(expansion, k=30, fields=FIELD_WEIGHTS)
    expanded_results = [(hit.docid, hit.score) for hit in hits]

    fused = recip_rank_fusion([fielded_results, expanded_results])
    return fused[:top_k]


def search_contacts(query, method="hybrid", top_k=10):
    """The function the frontend calls: top_k ranked contacts, best first."""
    searcher = get_searcher()
    results = []
    for docid, score in rank(query, method, top_k):
        profile = json.loads(searcher.doc(docid).raw())
        results.append({
            "name": profile["name"],
            "position": profile["position"],
            "email": profile["email"],
            "office": profile["office"],
            "profile_url": profile["profile_url"],
            "research_areas": profile["research_areas"],
            "score": round(score, 4),
        })
    return results


# ---------------------------------------------------------------------
# Main: build the index, or type queries in a loop
# ---------------------------------------------------------------------
def show_results(results):
    """Top 3 in detail (what the frontend shows first), then the rest as a list."""
    if not results:
        print("No matching faculty found.")
        return
    for i, r in enumerate(results, start=1):
        if i <= 3:
            print(f"\n{i}. {r['name']} - {r['position']}")
            print(f"   {r['email']}  {r['office']}")
            print(f"   Research areas: {r['research_areas']}")
            print(f"   {r['profile_url']}")
        else:
            if i == 4:
                print("\nMore results:")
            print(f"{i}. {r['name']} - {r['position']}")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "build":
        build_index()
        return

    while True:
        query = input("\nWho are you looking for? (or 'exit'): ").strip()
        if not query:
            continue
        if query.lower() == "exit":
            print("Goodbye!")
            break
        show_results(search_contacts(query))


if __name__ == "__main__":
    main()
