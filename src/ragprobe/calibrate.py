"""Check the LLM judge against your own grades.

Grade a sample:  uv run python -m ragprobe.calibrate label
See agreement:   uv run python -m ragprobe.calibrate report
"""

import argparse
import json
import random
import textwrap
from pathlib import Path

from pydantic import BaseModel

from ragprobe.agreement import cohens_kappa, confusion, percent_agreement

ANSWERS = Path("results/answers_baseline.json")
LABELS = Path("data/labels/human_labels.jsonl")
REPORT = Path("results/judge_agreement.json")
SAMPLE_SIZE = 30
REASON_FIELD = {"faithful": "faithfulness_reason", "correct": "correctness_reason"}


class HumanLabel(BaseModel):
    """Your own verdicts for one case."""

    id: str
    faithful: bool
    correct: bool
    note: str = ""


def load_judged_cases(path: Path = ANSWERS) -> list[dict]:
    """Cases the judge actually graded (answerable questions the bot did not refuse)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return [case for case in data["cases"] if case["faithful"] is not None]


def select_for_labeling(cases: list[dict], n: int = SAMPLE_SIZE, seed: int = 42) -> list[str]:
    """Every case the judge failed, plus random passes, up to n ids."""
    failed = [c["id"] for c in cases if not (c["faithful"] and c["correct"])]
    passed = [c["id"] for c in cases if c["faithful"] and c["correct"]]
    rng = random.Random(seed)
    extra = rng.sample(passed, min(max(n - len(failed), 0), len(passed)))
    return sorted(failed + extra)


def load_labels(path: Path = LABELS) -> dict[str, HumanLabel]:
    if not path.exists():
        return {}
    lines = path.read_text(encoding="utf-8").splitlines()
    labels = [HumanLabel.model_validate_json(line) for line in lines if line.strip()]
    return {label.id: label for label in labels}


def save_labels(labels: dict[str, HumanLabel], path: Path = LABELS) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(label.model_dump_json() + "\n" for label in labels.values())
    path.write_text(text, encoding="utf-8", newline="\n")


def ask_yes_no(prompt: str) -> bool | None:
    """Return True for y, False for n, None for q (quit)."""
    while True:
        reply = input(f"{prompt} (y/n, q to quit): ").strip().lower()
        if reply in ("y", "n", "q"):
            return {"y": True, "n": False, "q": None}[reply]
        print("  Please type y, n, or q.")


def label() -> None:
    from dotenv import load_dotenv
    from openai import OpenAI

    from ragprobe.demo.retrieval import Retriever

    load_dotenv()
    retriever = Retriever(OpenAI())
    cases = {case["id"]: case for case in load_judged_cases()}
    labels = load_labels()
    todo = [i for i in select_for_labeling(list(cases.values())) if i not in labels]
    print(f"{len(todo)} cases left to grade. The judge's verdicts are hidden from you.")

    for position, case_id in enumerate(todo, start=1):
        case = cases[case_id]
        chunks = retriever.retrieve(case["question"], k=3)
        print("\n" + "=" * 100)
        print(f"{case_id}  ({position}/{len(todo)})")
        print(f"\nQUESTION: {case['question']}")
        print("\nRETRIEVED TEXT (exactly what the bot saw):")
        for chunk in chunks:
            print(f"\n[page {chunk.page}]")
            print(textwrap.fill(chunk.text, width=100))
        if [chunk.page for chunk in chunks] != case["context_pages"]:
            print(f"\n  (Note: pages differ from the evaluation run: {case['context_pages']})")
        print(f"\nANSWER: {case['answer']}")

        faithful = ask_yes_no("\nFAITHFUL? Is every claim supported by the retrieved text?")
        if faithful is None:
            print("Stopped. Run the same command later to continue.")
            return
        print(f"\nREFERENCE ANSWER: {case['reference_answer']}")
        correct = ask_yes_no("CORRECT? Does the answer give the key facts of the reference?")
        if correct is None:
            print("Stopped. Run the same command later to continue.")
            return
        note = input("Note (optional, press Enter to skip): ").strip()

        labels[case_id] = HumanLabel(id=case_id, faithful=faithful, correct=correct, note=note)
        save_labels(labels)
        print("  Saved.")

    print("\nAll sampled cases graded. Now run: uv run python -m ragprobe.calibrate report")


def report() -> None:
    cases = {case["id"]: case for case in load_judged_cases()}
    labels = load_labels()
    ids = [case_id for case_id in labels if case_id in cases]
    if not ids:
        print("No grades yet. Run: uv run python -m ragprobe.calibrate label")
        return

    summary: dict[str, dict] = {}
    disagreements: list[dict] = []
    for check in ("faithful", "correct"):
        judge = [bool(cases[i][check]) for i in ids]
        human = [getattr(labels[i], check) for i in ids]
        summary[check] = {
            "agreement": percent_agreement(judge, human),
            "kappa": cohens_kappa(judge, human),
            **confusion(judge, human),
        }
        for case_id, j, h in zip(ids, judge, human):
            if j != h:
                disagreements.append({
                    "id": case_id,
                    "check": check,
                    "judge": "PASS" if j else "FAIL",
                    "you": "PASS" if h else "FAIL",
                    "judge_reason": cases[case_id][REASON_FIELD[check]],
                    "your_note": labels[case_id].note,
                })

    print(f"\nJudge vs your grades on {len(ids)} cases\n")
    print(f"  {'check':<12}{'agreement':>11}{'kappa':>8}")
    for check, stats in summary.items():
        print(f"  {check:<12}{stats['agreement']:>11.2f}{stats['kappa']:>8.2f}")

    for check, stats in summary.items():
        print(f"\n  {check}: both pass {stats['both_pass']}, both fail {stats['both_fail']}, "
              f"judge too lenient {stats['judge_pass_human_fail']}, "
              f"judge too strict {stats['judge_fail_human_pass']}")

    print(f"\nDisagreements: {len(disagreements)}")
    for d in disagreements:
        print(f"\n  {d['id']} {d['check']}: judge {d['judge']}, you {d['you']}")
        print(f"    judge: {d['judge_reason']}")
        if d["your_note"]:
            print(f"    you:   {d['your_note']}")

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(
        json.dumps({"cases": len(ids), "summary": summary, "disagreements": disagreements}, indent=2),
        encoding="utf-8",
        newline="\n",
    )
    print(f"\nSaved to {REPORT}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Calibrate the LLM judge against your grades.")
    parser.add_argument("command", choices=["label", "report"])
    args = parser.parse_args()
    label() if args.command == "label" else report()


if __name__ == "__main__":
    main()