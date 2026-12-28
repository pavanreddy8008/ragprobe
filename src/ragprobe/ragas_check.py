"""Cross-check RAGProbe's judge against Ragas, a popular open-source RAG evaluation library.

Score with Ragas (uses the API):   uv run python -m ragprobe.ragas_check score
Compare (free, uses saved scores): uv run python -m ragprobe.ragas_check report
"""

import argparse
import asyncio
import json
import math
import os
from pathlib import Path

from ragprobe.agreement import cohens_kappa, percent_agreement
from ragprobe.calibrate import load_judged_cases, load_labels

SCORES = Path("results/ragas_scores.json")
REPORT = Path("results/ragas_comparison.json")
THRESHOLD = 0.5
DEFAULT_JUDGE_MODEL = "gpt-6.1-terra"
CHECKS = {"faithful": "ragas_faithfulness", "correct": "ragas_correctness"}


def clean_score(value: object) -> float | None:
    """Return a usable 0-1 number, or None if Ragas gave nothing valid."""
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return None if math.isnan(number) else number


def to_verdicts(scores: dict[str, float | None], threshold: float = THRESHOLD) -> dict[str, bool]:
    """Turn 0-1 scores into pass/fail. Cases without a valid score are left out."""
    return {case_id: score >= threshold for case_id, score in scores.items() if score is not None}


def show(score: float | None) -> str:
    return "n/a" if score is None else f"{score:.2f}"


async def score_all() -> None:
    from dotenv import load_dotenv
    from openai import AsyncOpenAI, OpenAI
    from ragas.llms import llm_factory
    from ragas.metrics.collections import FactualCorrectness, Faithfulness

    from ragprobe.demo.retrieval import Retriever

    load_dotenv()
    model = os.getenv("OPENAI_JUDGE_MODEL", DEFAULT_JUDGE_MODEL)
    llm = llm_factory(model, client=AsyncOpenAI())
    faithfulness = Faithfulness(llm=llm)
    correctness = FactualCorrectness(llm=llm, mode="recall")
    retriever = Retriever(OpenAI())

    cases = load_judged_cases()
    print(f"Scoring {len(cases)} answers with Ragas (model: {model})...")
    rows = []
    for number, case in enumerate(cases, start=1):
        contexts = [chunk.text for chunk in retriever.retrieve(case["question"], k=3)]
        try:
            f = await faithfulness.ascore(
                user_input=case["question"],
                response=case["answer"],
                retrieved_contexts=contexts,
            )
            c = await correctness.ascore(
                response=case["answer"], reference=case["reference_answer"]
            )
            f_score, c_score = clean_score(f.value), clean_score(c.value)
        except Exception as error:  # keep going if one case fails
            print(f"  {case['id']}: Ragas failed ({error})")
            f_score = c_score = None
        rows.append({"id": case["id"], "ragas_faithfulness": f_score, "ragas_correctness": c_score})
        print(f"  [{number}/{len(cases)}] {case['id']}: "
              f"faithfulness {show(f_score)}, correctness {show(c_score)}")

    SCORES.parent.mkdir(parents=True, exist_ok=True)
    SCORES.write_text(json.dumps(rows, indent=2), encoding="utf-8", newline="\n")
    print(f"\nSaved Ragas scores to {SCORES}")


def compare(a: list[bool], b: list[bool]) -> dict[str, float]:
    if not a:
        return {"cases": 0, "agreement": 0.0, "kappa": 0.0}
    return {"cases": len(a), "agreement": percent_agreement(a, b), "kappa": cohens_kappa(a, b)}


def report() -> None:
    if not SCORES.exists():
        print("No Ragas scores yet. Run: uv run python -m ragprobe.ragas_check score")
        return
    rows = json.loads(SCORES.read_text(encoding="utf-8"))
    judged = {case["id"]: case for case in load_judged_cases()}
    human = load_labels()
    output: dict = {"threshold": THRESHOLD, "checks": {}}

    print(f"\nRagas vs RAGProbe (Ragas score >= {THRESHOLD} counts as PASS)")
    for check, field in CHECKS.items():
        scores = {row["id"]: row[field] for row in rows}
        valid = [s for s in scores.values() if s is not None]
        ragas = to_verdicts(scores)

        ids = [i for i in ragas if i in judged]
        vs_judge = compare([bool(judged[i][check]) for i in ids], [ragas[i] for i in ids])

        human_ids = [i for i in ragas if i in human and i in judged]
        truth = [getattr(human[i], check) for i in human_ids]
        judge_vs_human = compare([bool(judged[i][check]) for i in human_ids], truth)
        ragas_vs_human = compare([ragas[i] for i in human_ids], truth)

        disagreements = [
            {"id": i, "ragprobe": "PASS" if judged[i][check] else "FAIL", "ragas_score": scores[i]}
            for i in ids
            if bool(judged[i][check]) != ragas[i]
        ]
        mean_score = sum(valid) / len(valid) if valid else 0.0

        print(f"\n{check.upper()}  (Ragas mean score {mean_score:.2f} over {len(valid)} cases)")
        print(f"  Ragas vs RAGProbe judge   agreement {vs_judge['agreement']:.2f}  "
              f"kappa {vs_judge['kappa']:.2f}  ({vs_judge['cases']} cases)")
        print("  Against your grades:")
        print(f"    RAGProbe judge          agreement {judge_vs_human['agreement']:.2f}  "
              f"kappa {judge_vs_human['kappa']:.2f}  ({judge_vs_human['cases']} cases)")
        print(f"    Ragas                   agreement {ragas_vs_human['agreement']:.2f}  "
              f"kappa {ragas_vs_human['kappa']:.2f}  ({ragas_vs_human['cases']} cases)")
        print(f"  Disagreements with the RAGProbe judge: {len(disagreements)}")
        for d in disagreements:
            print(f"    {d['id']}  RAGProbe {d['ragprobe']}, Ragas score {show(d['ragas_score'])}")

        output["checks"][check] = {
            "ragas_mean": mean_score,
            "vs_ragprobe_judge": vs_judge,
            "ragprobe_judge_vs_human": judge_vs_human,
            "ragas_vs_human": ragas_vs_human,
            "disagreements": disagreements,
        }

    REPORT.write_text(json.dumps(output, indent=2), encoding="utf-8", newline="\n")
    print(f"\nSaved to {REPORT}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Cross-check RAGProbe with Ragas.")
    parser.add_argument("command", choices=["score", "report"])
    args = parser.parse_args()
    if args.command == "score":
        asyncio.run(score_all())
    else:
        report()


if __name__ == "__main__":
    main()