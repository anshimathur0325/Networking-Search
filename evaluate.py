"""
evaluate.py
=========================
Compares the ranking methods with Precision@10 and nDCG@10, using the same
formulas as MP1. Also reports nDCG@3, since the frontend shows the top 3 first.

How to run:
    python evaluate.py pool     # writes judging_pool.csv: the top 10 of every method for each query
                                # -> fill the "label" column: 2 = strong match, 1 = partial, 0 = not relevant
    python evaluate.py          # reads the labels and prints the scores

Profiles nobody labeled count as not relevant.
"""

import csv
import json
import sys

import numpy as np

from search import get_searcher, rank

METHODS = ["bm25", "fielded", "hybrid"]
QUERY_FILE = "queries.tsv"
POOL_FILE = "judging_pool.csv"


# ---------------------------------------------------------------------
# Loading queries and labels
# ---------------------------------------------------------------------
def load_queries(query_file=QUERY_FILE):
    """Each line: query id <tab> query text."""
    queries = {}
    with open(query_file, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                qid, query = line.strip().split("\t", 1)
                queries[qid] = query
    return queries


def load_qrels(pool_file=POOL_FILE):
    """Same structure as MP1: qrels[qid][docid] = relevance label."""
    qrels = {}
    with open(pool_file, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            label = row["label"].strip()
            if label == "":
                continue
            if row["qid"] not in qrels:
                qrels[row["qid"]] = {}
            qrels[row["qid"]][row["docid"]] = int(label)
    return qrels


# ---------------------------------------------------------------------
# Judging pool
# ---------------------------------------------------------------------
def make_pool():
    """
    Collect the top 10 of every method for every query into one CSV to label.
    Rows are sorted by docid and don't say which method found them, so the
    labels aren't biased toward one method.
    """
    searcher = get_searcher()
    rows = []
    for qid, query in load_queries().items():
        docids = set()
        for method in METHODS:
            for docid, score in rank(query, method):
                docids.add(docid)

        for docid in sorted(docids):
            profile = json.loads(searcher.doc(docid).raw())
            rows.append({
                "qid": qid,
                "query": query,
                "docid": docid,
                "name": profile["name"],
                "research": profile["research"][:300],
                "label": "",
            })

    with open(POOL_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["qid", "query", "docid", "name", "research", "label"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} rows to {POOL_FILE}. Fill the label column with 2, 1 or 0.")


# ---------------------------------------------------------------------
# Search + metrics (MP1)
# ---------------------------------------------------------------------
def search(queries, method, top_k=10):
    """results[qid] = [(docid, score), ...], same structure as MP1."""
    results = {}
    for qid, query in queries.items():
        results[qid] = rank(query, method, top_k)
    return results


def compute_ndcg(results, qrels, k=10):
    def dcg(relevances):
        return sum((2 ** rel - 1) / np.log2(i + 2) for i, rel in enumerate(relevances[:k]))

    ndcg_scores = []
    for qid, query_results in results.items():
        if qid not in qrels:
            continue
        relevances_current = [qrels[qid].get(docid, 0) for docid, _ in query_results]
        idcg = dcg(sorted(qrels[qid].values(), reverse=True))
        if idcg == 0:
            continue
        ndcg_scores.append(dcg(relevances_current) / idcg)

    if not ndcg_scores:
        return 0.0
    return np.mean(ndcg_scores)


def compute_precision(results, qrels, k=10):
    precision_scores = []
    for qid, query_results in results.items():
        if qid not in qrels:
            continue
        relevant_count = 0
        for docid, _ in query_results[:k]:
            if qrels[qid].get(docid, 0) > 0:
                relevant_count += 1
        precision_scores.append(relevant_count / k)

    if not precision_scores:
        return 0.0
    return np.mean(precision_scores)


# ---------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------
def main():
    queries = load_queries()
    qrels = load_qrels()

    print(f"{'method':<10}{'P@10':>8}{'nDCG@10':>10}{'nDCG@3':>9}")
    for method in METHODS:
        results = search(queries, method)
        precision = compute_precision(results, qrels, k=10)
        ndcg_10 = compute_ndcg(results, qrels, k=10)
        ndcg_3 = compute_ndcg(results, qrels, k=3)       # the top 3 is what users see first
        print(f"{method:<10}{precision:>8.4f}{ndcg_10:>10.4f}{ndcg_3:>9.4f}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "pool":
        make_pool()
    else:
        main()

