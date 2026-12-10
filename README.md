# Networking Search: Search and Ranking (Member 2)

| File | What it does |
|---|---|
| `preprocess.py` | Loads faculty from Supabase, drops directory pages, splits each page into sections (research, courses, publications), pulls name/position/email/office, writes `data/docs/docs.jsonl` |
| `search.py` | Builds the Pyserini index and has `search_contacts(query)`, which returns 10 ranked contacts (the frontend shows the first 3) |
| `evaluate.py` | Precision@10, nDCG@10 and nDCG@3 for each ranking method |
| `queries.tsv` | 25 test queries |

## Run

```bash
pip install -r requirements.txt      # needs Java 21, like MP1-MP3; Ollama running with llama3.2
python preprocess.py                 # or: python preprocess.py jsonl  (Member 1's local file)
python search.py build
python search.py                     # try queries
python evaluate.py pool              # then fill the label column in judging_pool.csv
python evaluate.py
```

`.env` needs `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`. The anon key returns 0 rows because the table has Row Level Security on.

## Ranking methods

* **bm25:** BM25 (k1=0.9, b=0.4) on the whole profile. This is the MP1 baseline.
* **fielded:** BM25 across fields, with a match in research text counting twice. Noise words ("professor", "research") are removed and acronyms are expanded (ML → machine learning).
* **hybrid** (default): Ollama expands the request into related terms ("chatbots" → "dialogue systems"). Both searches are merged with reciprocal rank fusion, as in MP2. If Ollama isn't running, this method falls back to fielded.
