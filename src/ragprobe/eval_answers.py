"""Grade the full RAG system's answers: correctness, faithfulness, and refusals.

Run with:  uv run python -m ragprobe.eval_answers
"""

import argparse
import json
import os
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from ragprobe.dataset import GoldenCase, load_cases
from ragprobe.judge import Judge, is_refusal
from ragprobe.metrics import mean
from ragprobe.system import AnswerFn, Context, SystemAnswer

DEFAULT_JUDGE_MODEL = "gpt-6.1-terra"


@dataclass
class AnswerResult:
    """Everything about one golden question: the answer, the grades, and a diagnosis."""

    id: str
    question: str
    question_type: str
    relevant_pages: list[int]
    reference_answer: str
    answer: str
    context_pages: list[int]
    refused: bool
    retrieval_hit: bool | None
    faithful: bool | None
    faithfulness_reason: str
    correct: bool | None
    correctness_reason: str
    diagnosis: str


def diagnose(
    question_type: str,
    refused: bool,
    retrieval_hit: bool | None,
    faithful: bool | None,
    correct: bool | None,
) -> str:
    """Name the most likely reason a case passed or failed."""
    if question_type == "unanswerable":
        return "ok" if refused else "answered_unanswerable"
    if refused:
        return "refused_but_page_found" if retrieval_hit else "refused_page_missed"
    if faithful is False:
        return "unfaithful"
    if correct:
        return "ok"
    return "wrong_but_page_found" if retrieval_hit else "wrong_page_missed"


def evaluate_case(
    case: GoldenCase, answer_fn: AnswerFn, judge: Judge, refusal_text: str
) -> AnswerResult:
    output = answer_fn(case.question)
    pages = [context.page for context in output.contexts]
    refused = is_refusal(output.answer, refusal_text)
    answerable = case.question_type != "unanswerable"
    retrieval_hit = bool(set(pages) & set(case.relevant_pages)) if answerable else None

    faithful, faithfulness_reason = None, ""
    correct, correctness_reason = None, ""
    if answerable and refused:
        correct, correctness_reason = False, "Refused to answer an answerable question."
    elif answerable:
        f = judge.faithfulness(case.question, output.answer, output.contexts)
        c = judge.correctness(case.question, output.answer, case.reference_answer)
        faithful, faithfulness_reason = f.passed, f.reason
        correct, correctness_reason = c.passed, c.reason

    return AnswerResult(
        id=case.id,
        question=case.question,
        question_type=case.question_type,
        relevant_pages=case.relevant_pages,
        reference_answer=case.reference_answer,
        answer=output.answer,
        context_pages=pages,
        refused=refused,
        retrieval_hit=retrieval_hit,
        faithful=faithful,
        faithfulness_reason=faithfulness_reason,
        correct=correct,
        correctness_reason=correctness_reason,
        diagnosis=diagnose(case.question_type, refused, retrieval_hit, faithful, correct),
    )


def evaluate(
    cases: list[GoldenCase], answer_fn: AnswerFn, judge: Judge, refusal_text: str
) -> list[AnswerResult]:
    results = []
    for number, case in enumerate(cases, start=1):
        result = evaluate_case(case, answer_fn, judge, refusal_text)
        print(f"  [{number}/{len(cases)}] {case.id}: {result.diagnosis}")
        results.append(result)
    return results


def summarize(results: list[AnswerResult]) -> dict[str, float]:
    answerable = [r for r in results if r.question_type != "unanswerable"]
    unanswerable = [r for r in results if r.question_type == "unanswerable"]
    answered = [r for r in answerable if not r.refused]
    return {
        "answerable": len(answerable),
        "unanswerable": len(unanswerable),
        "answer_accuracy": mean([1.0 if r.correct else 0.0 for r in answerable]),
        "faithfulness": mean([1.0 if r.faithful else 0.0 for r in answered]),
        "false_refusal_rate": mean([1.0 if r.refused else 0.0 for r in answerable]),
        "refusal_accuracy": mean([1.0 if r.refused else 0.0 for r in unanswerable]),
    }


def print_report(results: list[AnswerResult]) -> None:
    s = summarize(results)
    print(
        f"\nAnswer quality on {s['answerable']} answerable + "
        f"{s['unanswerable']} unanswerable questions\n"
    )
    print(f"  answer accuracy     {s['answer_accuracy']:.2f}   correct answers / answerable questions")
    print(f"  faithfulness        {s['faithfulness']:.2f}   answers fully supported by retrieved text")
    print(f"  false refusal rate  {s['false_refusal_rate']:.2f}   answerable questions the bot refused")
    print(f"  refusal accuracy    {s['refusal_accuracy']:.2f}   unanswerable questions correctly refused")

    print("\nDiagnosis:")
    for name, count in Counter(r.diagnosis for r in results).most_common():
        print(f"  {name:<24}{count:>3}")

    problems = [r for r in results if r.diagnosis != "ok"]
    print(f"\nCases to investigate: {len(problems)}")
    for r in problems:
        reason = r.faithfulness_reason if r.diagnosis == "unfaithful" else r.correctness_reason
        print(f"\n  {r.id} [{r.diagnosis}] {r.question}")
        print(f"    wanted pages {r.relevant_pages}, got {r.context_pages}")
        print(f"    answer: {r.answer[:200]}")
        if reason:
            print(f"    judge: {reason}")


def save_results(results: list[AnswerResult], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"summary": summarize(results), "cases": [asdict(r) for r in results]}
    path.write_text(json.dumps(data, indent=2), encoding="utf-8", newline="\n")


def demo_system(top_k: int = 3, collection: str = "medicare") -> tuple[AnswerFn, str]:
    """Connect RAGProbe to the Medicare demo bot. Returns the answer function
    and the bot's exact refusal sentence."""
    from ragprobe.demo.prompting import NO_ANSWER
    from ragprobe.demo.rag import RAGPipeline

    pipeline = RAGPipeline(top_k=top_k, collection=collection)

    def answer(question: str) -> SystemAnswer:
        result = pipeline.answer(question)
        contexts = [Context(page=c.page, text=c.text) for c in result.contexts]
        return SystemAnswer(answer=result.answer, contexts=contexts)

    return answer, NO_ANSWER


def main() -> None:
    parser = argparse.ArgumentParser(description="Grade the RAG system's answers.")
    parser.add_argument("--golden", default="data/golden/golden.jsonl")
    parser.add_argument("--out", default="results/answers_baseline.json")
    args = parser.parse_args()

    load_dotenv()
    judge_model = os.getenv("OPENAI_JUDGE_MODEL", DEFAULT_JUDGE_MODEL)
    judge = Judge(OpenAI(), judge_model)
    answer_fn, refusal_text = demo_system()

    cases = load_cases(args.golden)
    print(f"Answering and grading {len(cases)} questions (judge: {judge_model})...")
    results = evaluate(cases, answer_fn, judge, refusal_text)
    print_report(results)
    save_results(results, args.out)
    print(f"\nSaved detailed results to {args.out}")


if __name__ == "__main__":
    main()