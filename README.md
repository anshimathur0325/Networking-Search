# Illinois Connect

Illinois Connect helps students discover UIUC faculty members based on research interests and academic expertise.

## Table of Contents
1. [Data Ingestion](#1-data-ingestion)
2. [Networking Search and Ranking](#2-networking-search-and-ranking-member-2)
3. [Frontend and Evaluation](#3-illinois-connect---frontend-and-evaluation)

---

# 1. Data Ingestion

*This section is not required to run the application. Run it only when updating the faculty database.*

## Setup
1. Install dependencies: `requests`, `beautifulsoup4`, `ollama`, `pydantic`, `supabase`, and `python-dotenv`.
2. Install Ollama and download a model: `ollama pull llama3.1:8b`.
3. Create a Supabase project and run the SQL schema provided in the notebook.
4. Add your Supabase URL and secret key to a `.env` file.

## Usage
Run the notebook cells in order to:
1. Find faculty profile URLs.
2. Scrape profile information.
3. Use Ollama to extract structured data.
4. Validate the results with Pydantic.
5. Save records locally and upload them to Supabase.

---

# 2. Networking Search and Ranking (Member 2)

This component turns the scraped faculty records into a searchable index and ranks faculty for a student's request. It returns the 10 best matches; the frontend shows the top 3 first.

## Relevant Files

| File | What it does |
|---|---|
| `preprocess.py` | Loads faculty records from Supabase (or the local JSONL export), removes directory pages, splits each profile page into sections, extracts contact information, and writes `data/docs/docs.jsonl`. |
| `search.py` | Builds the Pyserini (Lucene) index and ranks faculty. Provides `rank(query, method, top_k)`, used by the frontend adapter, and `search_contacts(query)`, which returns ranked contacts. |
| `evaluate.py` | Compares the ranking methods with Precision@10, nDCG@10, and nDCG@3. |
| `queries.tsv` | The 25 test queries used for evaluation. |
| `judging_pool.csv` | Relevance labels (0/1/2) for every pooled (query, faculty) pair; read by `evaluate.py`. |

## Requirements

- Python with Pyserini and Java 21 (the same setup as the course MPs)
- `python -m pip install -r requirements.txt`
- A `.env` file with `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` (only needed to load from Supabase). The table has Row Level Security enabled, so the publishable/anon key returns 0 rows; use the secret key and never commit `.env`.
- Optional: Ollama running with `llama3.2` (only needed for the `hybrid` method)

## Usage

```bash
python preprocess.py          # load from Supabase -> data/docs/docs.jsonl
python preprocess.py jsonl    # or: load from Member 1's faculty_output/uiuc_faculty.jsonl
python search.py build        # build the index in data/index
python search.py              # type queries in the terminal; type "exit" to quit
python evaluate.py            # print P@10, nDCG@10, nDCG@3 for each method
```

Queries can be a topic ("robotics"), a longer request ("I want to build chatbots and work on speech recognition"), a course ("who teaches CS 465"), or a name. The terminal shows the top 3 results in detail (name, position, email, office, research areas, profile link) and results 4–10 as a list.

From Python:

```python
from search import search_contacts, rank

search_contacts("machine learning")            # list of 10 dicts: name, position, email, office,
                                                # profile_url, research_areas, score
rank("machine learning", method="fielded")      # list of (docid, score); docid is the netid, e.g. "hanj"
```

`method` is one of `"bm25"`, `"fielded"`, or `"hybrid"`.

> **Warning:** `python evaluate.py pool` regenerates `judging_pool.csv` with empty labels. Only run it after changing the data or the ranking methods, and re-label afterwards.

## How It Works

### 1. Preprocessing (`preprocess.py`)

1. **Filter:** keeps only individual profile pages; 10 directory/listing pages (All Faculty, Staff, Director's Office, ...) are removed, leaving 88 profiles.
2. **Cut "Related News":** this section names *other* faculty (e.g. Jiawei Han's page mentions ChengXiang Zhai), which would cause false matches, so each page is cut there.
3. **Split into sections:** finds each heading's first occurrence (ignoring false matches such as "Education" in "Computers and Education") and groups the text into `research`, `courses`, and `publications` fields.
4. **Parse the header:** the text before the first heading contains the name (printed twice), pronouns, position, phone, email, and office. This recovered all 7 missing names and emails for 87 of 88 profiles.
5. **Merge Ollama fields:** research interests extracted by Ollama are added when they are not already in the page text.
6. **Write documents:** one JSON document per person with `id` (netid), display fields, `contents` (the whole page), and the separate fields above.

Tokenization, stopword removal, and Porter stemming are done by Pyserini's Lucene analyzer, so documents and queries are processed the same way.

### 2. Indexing (`search.py build`)

The same Pyserini `JsonCollection` indexing command as MP1, plus `--fields research publications courses` so these fields are indexed separately and can be weighted, and `--storeRaw` so display information is read back from the index.

### 3. Query processing

- **Cleaning:** removes words that appear on almost every profile ("professor", "research", "mentor", "interested", ...).
- **Acronym expansion:** adds full forms (ML → machine learning, NLP, HCI, AI, ...).
- **Ollama expansion (hybrid only):** for queries longer than 3 words, `llama3.2` lists the topics in the request plus up to 5 related technical terms (e.g. "chatbots" → "dialogue systems, conversational AI"). Settings: temperature 0, at most 40 output tokens, model kept loaded for 30 minutes, answers cached per query. If Ollama is not running, search continues without expansion.

### 4. Ranking methods

| Method | How it ranks |
|---|---|
| `bm25` | BM25 (k1 = 0.9, b = 0.4) on the whole profile with the query as typed. The MP1 baseline. |
| `fielded` | BM25 over weighted fields with the cleaned query: research 2.0, contents 1.0, publications 0.7, courses 0.5. |
| `hybrid` | Two fielded searches, one for the cleaned query and one for Ollama's terms, merged with reciprocal rank fusion (score = Σ 1 / (60 + rank)), as in MP2. Queries of 3 words or fewer use `fielded` directly. |

The frontend uses `hybrid` (`SEARCH_MODEL` in `search_adapter.py`).

## Evaluation

**Method.** 25 test queries (`queries.tsv`) cover short topics ("data mining"), natural-language requests ("I'm interested in making AI systems fair and private"), a course lookup, and an undergraduate-research request. For each query, the top 10 of every method were pooled (364 query–faculty pairs) and labeled 2 (strong match), 1 (partial match), or 0 (not relevant). The pool file does not show which method retrieved a profile, so labels are not biased toward a method. Unlabeled profiles count as not relevant.

Metrics use the same formulas as MP1: Precision@10 (a profile counts as relevant if its label is 1 or 2) and nDCG@10 with gain 2^rel − 1. nDCG@3 is added because the frontend shows the top 3 first.

**Results** (88 profiles, 25 queries):

| Method | P@10 | nDCG@10 | nDCG@3 |
|---|---|---|---|
| bm25 | 0.5480 | 0.8246 | 0.8095 |
| fielded | **0.6000** | **0.8553** | **0.8256** |
| hybrid | 0.5560 | 0.7969 | 0.7456 |

**Findings.**
- Field weighting improves on the BM25 baseline on every metric: a match in research text is a better signal than a match anywhere on the page.
- Hybrid only differs from fielded on the longer queries. There, `llama3.2` (3B) often added loosely related terms, and with equal weight in fusion these pulled less relevant faculty into the top 10, so hybrid scored below fielded. A larger model, or giving the original query more weight in fusion, may change this.
- For "making AI systems fair and private", no method retrieved the faculty who work on ML security and privacy, because their profiles do not use matching words. This shows the vocabulary-mismatch limit of keyword search.

---

# 3. Illinois Connect - Frontend and Evaluation

Illinois Connect helps students discover UIUC faculty members based on research interests and academic expertise.

## Features

- Faculty search interface built with Streamlit
- Ranked faculty profiles
- Research information, publications, courses, and contact details
- Links to original faculty webpages
- Interactive relevance feedback
- Precision@10 and nDCG@10 evaluation
- Evaluation history and CSV exports

## Project Architecture

Faculty data is collected from university webpages and stored in Supabase or exported to a local JSONL file.

The preprocessing script converts these records into searchable documents. Pyserini builds a Lucene index, and the retrieval engine ranks faculty using BM25, fielded BM25, and optional Ollama query expansion.

The search adapter connects the retrieval engine to the Streamlit frontend.

## Setup

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

A compatible Java and Pyserini environment is required.

Prepare faculty documents using the local export:

```bash
python preprocess.py jsonl
```

Alternatively, use Supabase with the required environment variables:

```bash
python preprocess.py
```

Build the search index:

```bash
python search.py build
```

Launch the frontend:

```bash
python -m streamlit run app.py
```

Ollama with `llama3.2` is optional for basic search but required for LLM-based query expansion.

## Frontend Integration

The frontend calls `search_faculty()` in `search_adapter.py`.

The adapter calls the retrieval engine's `rank()` function and converts indexed documents into frontend profiles.

Original document IDs, ranking order, and scores are preserved for evaluation.

If the search backend is unavailable, the interface can still load, but searching is disabled.

## Evaluation

Users assign relevance grades to retrieved profiles:

- **0:** Not relevant
- **1:** Somewhat relevant
- **2:** Very relevant

- **Precision@10:** Measures the proportion of relevant results among the first ten positions.
- **nDCG@10:** Measures ranking quality, giving greater importance to highly relevant results near the top.

Interactive feedback is stored locally in `feedback.jsonl`.

Interactive nDCG uses retrieved profiles as its judgment set and does not account for relevant profiles that were not retrieved.

The separate `evaluate.py` script compares retrieval methods using predefined queries and pooled relevance judgments.

The hybrid method may fall back to fielded BM25 for short queries or when Ollama is unavailable.

## Testing

Run automated tests:

```bash
python -m unittest discover -v
```

Adapter tests use mocked retrieval results and do not require Java, Pyserini, Ollama, or a Lucene index.

End-to-end testing requires the actual search backend.

## Relevant Files

| File | Description |
|---|---|
| `app.py` | Streamlit frontend |
| `search_adapter.py` | Retrieval integration |
| `search.py` | Retrieval and ranking |
| `preprocess.py` | Faculty document preprocessing |
| `evaluation.py` | Interactive evaluation metrics |
| `evaluate.py` | Retrieval method comparison |
| `test_search.py` | Adapter unit tests |
| `test_evaluation.py` | Evaluation unit tests |
