"""Measure how well a retriever finds the right pages for the golden questions.

Run with:  uv run python -m ragprobe.eval_retrieval
"""

import argparse
import json
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable

from ragprobe.dataset import GoldenCase, load_cases
from ragprobe.metrics import hit_at_k, mean, recall_at_k, reciprocal_rank

# Any function that takes (question, k) and returns ranked page numbers.
PageRetriever = Callable[[str, int], list[int]]
TOP_K = 5


@dataclass
class CaseResult:
    """The retrieval scores for one golden question."""

    id: str
    question: str
    question_type: str
    relevant_pages: list[int]
    retrieved_pages: list[int]
    hit_at_1: float
    hit_at_3: float
    hit_at_5: float
    reciprocal_rank: float
    recall_at_5: float


def evaluate_case(case: GoldenCase, retrieve: PageRetriever) -> CaseResult:
    retrieved = retrieve(case.question, TOP_K)
    relevant = case.relevant_pages
    return CaseResult(
        id=case.id,
        question=case.question,
        question_type=case.question_type,
        relevant_pages=relevant,
        retrieved_pages=retrieved,
        hit_at_1=hit_at_k(retrieved, relevant, 1),
        hit_at_3=hit_at_k(retrieved, relevant, 3),
        hit_at_5=hit_at_k(retrieved, relevant, 5),
        reciprocal_rank=reciprocal_rank(retrieved, relevant),
        recall_at_5=recall_at_k(retrieved, relevant, 5),
    )


def evaluate(cases: list[GoldenCase], retrieve: PageRetriever) -> list[CaseResult]:
    """Score every answerable case; unanswerable ones have no pages to find."""
    return [
        evaluate_case(case, retrieve)
        for case in cases
        if case.question_type != "unanswerable"
    ]


def summarize(results: list[CaseResult]) -> dict[str, float]:
    return {
        "cases": len(results),
        "hit@1": mean([r.hit_at_1 for r in results]),
        "hit@3": mean([r.hit_at_3 for r in results]),
        "hit@5": mean([r.hit_at_5 for r in results]),
        "mrr": mean([r.reciprocal_rank for r in results]),
        "recall@5": mean([r.recall_at_5 for r in results]),
    }


def summarize_by_type(results: list[CaseResult]) -> dict[str, dict[str, float]]:
    groups: dict[str, list[CaseResult]] = defaultdict(list)
    for result in results:
        groups[result.question_type].append(result)
    return {name: summarize(group) for name, group in sorted(groups.items())}


def print_report(results: list[CaseResult], skipped: int) -> None:
    summary = summarize(results)
    print(
        f"\nRetrieval results on {summary['cases']} answerable questions "
        f"({skipped} unanswerable skipped)\n"
    )
    for name in ("hit@1", "hit@3", "hit@5", "mrr", "recall@5"):
        print(f"  {name:<9} {summary[name]:.2f}")

    print(f"\n  {'type':<13}{'n':>4}{'hit@3':>8}{'mrr':>7}")
    for name, stats in summarize_by_type(results).items():
        print(f"  {name:<13}{stats['cases']:>4}{stats['hit@3']:>8.2f}{stats['mrr']:>7.2f}")

    misses = [r for r in results if r.hit_at_5 == 0]
    print(f"\nMisses (correct page not in top 5): {len(misses)}")
    for r in misses:
        print(f"  {r.id}  wanted {r.relevant_pages}  got {r.retrieved_pages}  | {r.question}")


def save_results(results: list[CaseResult], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "summary": summarize(results),
        "by_type": summarize_by_type(results),
        "cases": [asdict(r) for r in results],
    }
    path.write_text(json.dumps(data, indent=2), encoding="utf-8", newline="\n")


def demo_retriever(collection: str = "medicare") -> PageRetriever:
    """Connect RAGProbe to the Medicare demo bot's retriever."""
    from dotenv import load_dotenv
    from openai import OpenAI

    from ragprobe.demo.retrieval import Retriever

    load_dotenv()
    retriever = Retriever(OpenAI(), collection=collection)
    return lambda question, k: [chunk.page for chunk in retriever.retrieve(question, k=k)]


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate retrieval on the golden set.")
    parser.add_argument("--golden", default="data/golden/golden.jsonl")
    parser.add_argument("--out", default="results/retrieval_baseline.json")
    args = parser.parse_args()

    cases = load_cases(args.golden)
    results = evaluate(cases, demo_retriever())
    print_report(results, skipped=len(cases) - len(results))
    save_results(results, args.out)
    print(f"\nSaved detailed results to {args.out}")


if __name__ == "__main__":
    main()