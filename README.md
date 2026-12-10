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

## Relevant Files

| File | What it does |
|---|---|
| `preprocess.py` | Loads faculty from Supabase, removes directory pages, separates profile sections, extracts contact information, and creates `data/docs/docs.jsonl`. |
| `search.py` | Builds the Pyserini index and provides `search_contacts(query)`, returning 10 ranked contacts. |
| `evaluate.py` | Calculates Precision@10, nDCG@10, and nDCG@3 for each ranking method. |
| `queries.tsv` | Contains 25 test queries. |

## Run

```bash
pip install -r requirements.txt
python preprocess.py
python search.py build
python search.py
python evaluate.py pool
python evaluate.py
```

Alternatively, use Member 1's local JSONL file:

```bash
python preprocess.py jsonl
```

Requirements:
- Java 21
- Ollama running with `llama3.2`
- `.env` containing `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`

The Supabase anon key returns no rows because Row Level Security is enabled.

## Ranking Methods

- **BM25:** Baseline BM25 ranking (k1=0.9, b=0.4) across the full profile.
- **Fielded BM25:** Searches individual profile fields, giving research text twice the weight. Removes noise words and expands acronyms.
- **Hybrid (default):** Uses Ollama to expand queries, then combines results through reciprocal rank fusion. Falls back to fielded BM25 if Ollama is unavailable.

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
