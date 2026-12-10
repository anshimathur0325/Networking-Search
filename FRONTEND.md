# Illinois Connect: Frontend 

## Overview

Illinois Connect is a faculty search application that helps students discover researchers and potential mentors based on their academic interests. The frontend was developed using Python and Streamlit and provides a centralized interface for searching faculty profiles, viewing academic information, and evaluating retrieval performance.

## Features

- Search faculty by name, research interests, or expertise.
- Browse ranked faculty profiles.
- View educational backgrounds, research interests, skills, and publications.
- Access original faculty webpages.
- View matching terms and fields when provided by the search engine.
- Submit relevance ratings for individual search results.
- Save feedback locally across application sessions.
- Calculate Precision@10 and nDCG@10.
- View evaluation history and performance charts.
- Export evaluation summaries and individual relevance judgments as CSV files.
- Track progress through standard evaluation queries.

## Installation and Usage

Install the dependencies:

```bash
pip install -r requirements.txt
```

Run the application:

```bash
python -m streamlit run app.py
```

The application is available at http://localhost:8501.

## Project Files

| File | Purpose |
|---|---|
| app.py | Streamlit frontend and user interactions |
| data_loader.py | Local faculty data loading and filtering |
| search_adapter.py | Temporary retrieval implementation |
| evaluation.py | Evaluation metrics and feedback storage |
| evaluation_queries.json | Standard evaluation queries |
| test_evaluation.py | Tests for evaluation metrics and storage |
| test_search.py | Tests for temporary retrieval |
| .streamlit/config.toml | Application appearance |
| requirements.txt | Python dependencies |

## Relevance Feedback

After performing a search, users can rate each returned faculty profile using three relevance levels:

- 0: Not relevant
- 1: Somewhat relevant
- 2: Very relevant

Once all returned profiles have been rated, users can save their feedback. The application records the query, faculty identifiers, result ordering, relevance ratings, search model, and evaluation metrics.

Feedback is stored locally in feedback.jsonl. This file is excluded from version control.

Feedback is used to evaluate retrieval performance and does not automatically modify or retrain the search algorithm.

## Evaluation Metrics

### Precision@10

Precision@10 measures the proportion of the first ten results that are relevant to a query. Both somewhat relevant and very relevant profiles count as relevant.

The number of relevant results is divided by ten, including when fewer than ten results are returned.

### nDCG@10

Normalized Discounted Cumulative Gain measures ranking quality. Highly relevant profiles receive greater gain, and results appearing near the top of the ranking receive greater weight.

The interactive dashboard calculates nDCG using the returned profiles as its judgment set. This measures ordering quality within the retrieved results but does not account for relevant profiles that were not retrieved.

The evaluation module also supports independent relevance judgments for more comprehensive evaluation.

## Testing

Run the automated tests using:

```bash
python -m unittest discover -v
```

The tests cover metric calculations, feedback persistence, invalid inputs, query tokenization, result ranking, and result limits.

Manual interface testing should include successful searches, empty results, profile details, faculty website links, feedback submission, evaluation charts, CSV exports, and feedback persistence after restarting the application.

## Search Integration

The frontend currently uses a temporary weighted keyword search to support independent development and testing.

The search function follows this interface:

```python
search_faculty(query, top_k=10)
```

It returns a list of faculty dictionaries sorted by relevance.

The expected fields are id, name, position, affiliation, contact, education, experience, skills, projects, research_interests, publications, social_links, source_url, and score.

The matched_fields and matched_terms fields are optional.

Missing textual fields may be empty strings or null, and missing list fields may be empty lists or null.

The final retrieval implementation can be integrated through search_adapter.py while preserving the same function interface.

When integrating a new retrieval model, update SEARCH_MODEL to identify that model. This prevents evaluation results from different search implementations from being combined.

If the final retrieval implementation no longer uses the local JSONL file, update the profile count and local data initialization in app.py accordingly.

## Final Evaluation Plan

The evaluation_queries.json file contains ten standard queries covering different academic research areas.

After integrating the final retrieval algorithm, collect fresh relevance judgments and calculate Precision@10 and nDCG@10. Where possible, construct an independent relevance judgment set using faculty profiles beyond the returned results.

Temporary search results should not be reported as final retrieval performance.

## Limitations

Faculty profiles are automatically extracted from public university webpages and may contain incomplete or outdated information.

The temporary retrieval algorithm uses weighted keyword matching and does not understand semantic relationships between different research topics.

The current feedback storage is intended for local testing and is not a centralized multi-user database.
