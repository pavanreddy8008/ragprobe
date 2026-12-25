"""Review LLM-drafted test questions one by one and build the golden dataset.

Review drafts:  uv run python -m ragprobe.review --pdf data/raw/medicare-and-you.pdf
Add your own:   uv run python -m ragprobe.review --pdf data/raw/medicare-and-you.pdf --add
"""

import argparse
import textwrap
from pathlib import Path
from typing import get_args

from pydantic import ValidationError

from ragprobe.dataset import GoldenCase, QuestionType, load_cases, save_cases
from ragprobe.synth import read_pages

GOLDEN = Path("data/golden/golden.jsonl")
DRAFTS = Path("data/golden/drafts.jsonl")
REJECTED = Path("data/golden/rejected.jsonl")
QUESTION_TYPES: tuple[str, ...] = get_args(QuestionType)
UNANSWERABLE_REFERENCE = (
    "The document does not contain this information; the system should decline to answer."
)


def load_if_exists(path: Path) -> list[GoldenCase]:
    """Load a JSONL file, or return an empty list if it doesn't exist yet."""
    return load_cases(path) if path.exists() else []


def next_id(cases: list[GoldenCase]) -> str:
    """Return the next free id: q001, q002, ..."""
    numbers = [
        int(case.id[1:])
        for case in cases
        if case.id.startswith("q") and case.id[1:].isdigit()
    ]
    return f"q{max(numbers, default=0) + 1:03d}"


def ask(prompt: str, default: str = "") -> str:
    """Ask for input; pressing Enter keeps the default shown in brackets."""
    suffix = f" [{default}]" if default else ""
    reply = input(f"{prompt}{suffix}: ").strip()
    return reply or default


def choose_type(default: str) -> str:
    """Show the numbered list of question types and return the chosen one."""
    for number, name in enumerate(QUESTION_TYPES, start=1):
        print(f"  {number}. {name}")
    while True:
        reply = ask("Question type number", str(QUESTION_TYPES.index(default) + 1))
        if reply.isdigit() and 1 <= int(reply) <= len(QUESTION_TYPES):
            return QUESTION_TYPES[int(reply) - 1]
        print("  Please type a number from the list.")


def ask_pages(page_count: int, default: list[int] | None = None) -> list[int]:
    """Ask for page numbers like '32' or '32, 33'."""
    default_text = ", ".join(str(page) for page in default) if default else ""
    while True:
        reply = ask("Page number(s), comma-separated", default_text)
        try:
            pages = [int(part) for part in reply.replace(" ", "").split(",") if part]
        except ValueError:
            print("  Use numbers like 32 or 32, 33.")
            continue
        if pages and all(1 <= page <= page_count for page in pages):
            return pages
        print(f"  Pages must be between 1 and {page_count}.")


def show_pages(pages: list[int], page_texts: list[str]) -> None:
    """Print the full text of each page, wrapped to fit the screen."""
    for page in pages:
        print(f"\n----- PAGE {page} -----")
        print(textwrap.fill(page_texts[page - 1], width=100))


def review_drafts(page_texts: list[str]) -> None:
    golden = load_if_exists(GOLDEN)
    rejected = load_if_exists(REJECTED)
    done = {case.source_id for case in golden + rejected if case.source_id}
    todo = [draft for draft in load_cases(DRAFTS) if draft.id not in done]
    print(f"{len(todo)} drafts left to review. Work is saved after every decision.")

    for position, draft in enumerate(todo, start=1):
        print("\n" + "=" * 100)
        show_pages(draft.relevant_pages, page_texts)
        print("\n" + "-" * 100)
        print(f"Draft {draft.id}  ({position}/{len(todo)})  type: {draft.question_type}")
        print(f"Q: {draft.question}")
        print(f"A: {draft.reference_answer}")

        choice = ""
        while choice not in ("k", "e", "d", "q"):
            choice = ask("[k]eep  [e]dit  [d]elete  [q]uit").lower()

        if choice == "q":
            print("Stopped. Run the same command later to continue.")
            return
        if choice == "d":
            rejected.append(draft.model_copy(update={"source_id": draft.id}))
            save_cases(rejected, REJECTED)
            print("  Deleted (saved to rejected.jsonl).")
            continue

        question, answer = draft.question, draft.reference_answer
        question_type, pages = draft.question_type, draft.relevant_pages
        if choice == "e":
            question = ask("Question", question)
            question_type = choose_type(question_type)
            if question_type == "unanswerable":
                pages, answer = [], UNANSWERABLE_REFERENCE
            else:
                pages = ask_pages(len(page_texts), pages)
                answer = ask("Reference answer", answer)

        try:
            case = GoldenCase(
                id=next_id(golden),
                question=question,
                relevant_pages=pages,
                reference_answer=answer,
                question_type=question_type,
                reviewed=True,
                source_id=draft.id,
            )
        except ValidationError as error:
            print(f"  Not saved, this draft will come back next time: {error}")
            continue
        golden.append(case)
        save_cases(golden, GOLDEN)
        print(f"  Saved as {case.id}.")

    print("\nAll drafts reviewed.")


def add_cases(page_texts: list[str]) -> None:
    golden = load_if_exists(GOLDEN)
    print("Add your own test cases. Press Enter on an empty question to stop.")
    while True:
        question = ask("\nQuestion")
        if not question:
            break
        question_type = choose_type("tricky")
        if question_type == "unanswerable":
            pages, answer = [], UNANSWERABLE_REFERENCE
        else:
            pages = ask_pages(len(page_texts))
            show_pages(pages, page_texts)
            answer = ask("\nReference answer (using only the page text above)")
        try:
            case = GoldenCase(
                id=next_id(golden),
                question=question,
                relevant_pages=pages,
                reference_answer=answer,
                question_type=question_type,
                reviewed=True,
            )
        except ValidationError as error:
            print(f"  Not saved: {error}")
            continue
        golden.append(case)
        save_cases(golden, GOLDEN)
        print(f"  Saved as {case.id}.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Review drafts or add golden test cases.")
    parser.add_argument("--pdf", required=True, help="path to the source PDF")
    parser.add_argument("--add", action="store_true", help="write your own test cases")
    args = parser.parse_args()

    page_texts = read_pages(args.pdf)
    if args.add:
        add_cases(page_texts)
    else:
        review_drafts(page_texts)


if __name__ == "__main__":
    main()