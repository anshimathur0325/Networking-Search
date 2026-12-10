
# Illinois Connect - Frontend and Evaluation

Illinois Connect helps students discover UIUC faculty
members based on research interests and academic expertise.

## Features

- Faculty search interface built with Streamlit
- Ranked faculty profiles
- Research information, publications, courses, and contact details
- Links to original faculty webpages
- Interactive relevance feedback
- Precision@10 and nDCG@10 evaluation
- Evaluation history and CSV exports

## Project Architecture

Faculty data is collected from university webpages and
stored in Supabase or exported to a local JSONL file.

The preprocessing script converts these records into
searchable documents. Pyserini builds a Lucene index,
and the retrieval engine ranks faculty using BM25,
fielded BM25, and optional Ollama query expansion.

The search adapter connects the retrieval engine to
the Streamlit frontend.

## Setup

Install the Python dependencies:

    python -m pip install -r requirements.txt

A compatible Java and Pyserini environment is required.

Prepare the faculty documents using the local export:

    python preprocess.py jsonl

Alternatively, run preprocessing using Supabase with
the required environment variables configured:

    python preprocess.py

Build the search index:

    python search.py build

Launch the frontend:

    python -m streamlit run app.py

Ollama with llama3.2 is optional for basic search.
It is required to demonstrate LLM-based query expansion.

## Frontend Integration

The frontend calls search_faculty() in search_adapter.py.

The adapter calls the retrieval engine's rank() function
and converts indexed documents into frontend profiles.

The original document IDs, ranking order, and scores
are preserved for evaluation.

If the search backend is unavailable, the interface
can still load, but searching is disabled.

## Evaluation

Users can assign relevance grades to retrieved profiles:

- 0: Not relevant
- 1: Somewhat relevant
- 2: Very relevant

Precision@10 measures the number of relevant results
among the first ten positions divided by ten.

nDCG@10 measures ranking quality while assigning
greater importance to highly relevant results near
the top of the ranking.

Interactive feedback is stored locally in feedback.jsonl.

Interactive nDCG uses the retrieved profiles as its
judgment set and does not account for relevant profiles
that were not retrieved.

The separate evaluate.py script compares retrieval
methods using predefined queries and pooled relevance
judgments.

The hybrid method may fall back to fielded BM25 for
short queries or when Ollama is unavailable.

## Testing

Run the automated tests:

    python -m unittest discover -v

The adapter tests use mocked retrieval results and do
not require Java, Pyserini, Ollama, or a Lucene index.

End-to-end testing requires the actual search backend.

## Relevant Files

- app.py: Streamlit frontend
- search_adapter.py: Retrieval integration
- search.py: Retrieval and ranking
- preprocess.py: Faculty document preprocessing
- evaluation.py: Interactive evaluation metrics
- evaluate.py: Retrieval method comparison
- test_search.py: Adapter unit tests
- test_evaluation.py: Evaluation unit tests

## Limitations

Faculty information is automatically extracted and
may be incomplete or outdated.

Users should refer to the original faculty webpages
for official information.
