"""Retrieval metrics: how well did search find the right pages?

Each function compares the pages the retriever returned (in ranked order)
with the pages that truly contain the answer.
"""


def hit_at_k(retrieved_pages: list[int], relevant_pages: list[int], k: int) -> float:
    """1.0 if any relevant page appears in the top k results, else 0.0."""
    return 1.0 if set(retrieved_pages[:k]) & set(relevant_pages) else 0.0


def reciprocal_rank(retrieved_pages: list[int], relevant_pages: list[int]) -> float:
    """1 divided by the position of the first relevant page; 0.0 if none is found."""
    relevant = set(relevant_pages)
    for position, page in enumerate(retrieved_pages, start=1):
        if page in relevant:
            return 1.0 / position
    return 0.0


def recall_at_k(retrieved_pages: list[int], relevant_pages: list[int], k: int) -> float:
    """Share of the relevant pages that appear in the top k results."""
    relevant = set(relevant_pages)
    if not relevant:
        raise ValueError("recall needs at least one relevant page")
    return len(set(retrieved_pages[:k]) & relevant) / len(relevant)


def mean(values: list[float]) -> float:
    """Average of a list; 0.0 for an empty list."""
    return sum(values) / len(values) if values else 0.0