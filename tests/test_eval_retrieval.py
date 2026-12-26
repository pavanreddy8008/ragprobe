from ragprobe.dataset import GoldenCase
from ragprobe.eval_retrieval import evaluate, summarize


def make_case(case_id: str, pages: list[int], question_type: str = "fact") -> GoldenCase:
    return GoldenCase(
        id=case_id,
        question=f"Question {case_id}?",
        relevant_pages=pages,
        reference_answer="Answer.",
        question_type=question_type,
    )


def fake_retriever(question: str, k: int) -> list[int]:
    ranked = {"Question q001?": [10, 20, 30], "Question q002?": [5, 6, 7]}
    return ranked[question][:k]


def test_unanswerable_cases_are_skipped():
    unanswerable = GoldenCase(
        id="q003",
        question="Best plan in Connecticut?",
        relevant_pages=[],
        reference_answer="Not in the document.",
        question_type="unanswerable",
    )
    results = evaluate([make_case("q001", [10]), unanswerable], fake_retriever)
    assert [r.id for r in results] == ["q001"]


def test_summary_averages_over_cases():
    results = evaluate([make_case("q001", [20]), make_case("q002", [99])], fake_retriever)
    summary = summarize(results)
    assert summary["hit@3"] == 0.5  # q001 found at position 2, q002 missed
    assert summary["mrr"] == 0.25  # (1/2 + 0) / 2