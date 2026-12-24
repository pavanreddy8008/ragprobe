"""Draft golden test questions from a PDF with an LLM, for a human to review.

Run with:
    uv run python -m ragprobe.synth --pdf data/raw/medicare-and-you.pdf --n 50
"""

import argparse
import os
import random

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel
from pypdf import PdfReader

from ragprobe.dataset import GoldenCase, QuestionType, save_cases

DEFAULT_MODEL = "gpt-6-luna"
DRAFT_TYPES: list[QuestionType] = ["fact", "coverage", "eligibility"]

STYLE_HINTS: dict[str, str] = {
    "fact": "ask for one specific fact, such as an amount, a date, a time limit, or a phone number",
    "coverage": "ask whether, when, or how often Medicare covers a specific service or item",
    "eligibility": "ask who qualifies, when to sign up, or what rule applies in a situation",
}

INSTRUCTIONS = """You write test questions for evaluating a question-answering system.

You will receive one page from a document. Write ONE question that:
- a real person might ask, in their own everyday words (do NOT copy the page's headings or phrasing),
- is fully answered by this page alone,
- has a short, specific answer.

Then write the reference answer using ONLY facts from the page, in one or two sentences."""


class DraftQuestion(BaseModel):
    """The shape the LLM must return."""

    question: str
    reference_answer: str


def read_pages(pdf_path: str) -> list[str]:
    """Return the cleaned text of every page (index 0 is page 1)."""
    reader = PdfReader(pdf_path)
    return [" ".join((page.extract_text() or "").split()) for page in reader.pages]


def select_pages(
    page_texts: list[str], n: int, min_chars: int = 600, seed: int = 42
) -> list[int]:
    """Pick up to n page numbers at random from pages with enough text."""
    candidates = [
        number
        for number, text in enumerate(page_texts, start=1)
        if len(text) >= min_chars
    ]
    rng = random.Random(seed)
    return sorted(rng.sample(candidates, min(n, len(candidates))))


def draft_question(
    client: OpenAI, model: str, page_text: str, question_type: str
) -> DraftQuestion | None:
    """Ask the LLM for one question and answer based on a single page."""
    response = client.responses.parse(
        model=model,
        instructions=INSTRUCTIONS,
        input=f"Question style: {STYLE_HINTS[question_type]}\n\nPage text:\n{page_text}",
        text_format=DraftQuestion,
    )
    return response.output_parsed


def main() -> None:
    parser = argparse.ArgumentParser(description="Draft golden test questions from a PDF.")
    parser.add_argument("--pdf", required=True, help="path to the source PDF")
    parser.add_argument("--n", type=int, default=50, help="number of questions to draft")
    parser.add_argument("--out", default="data/golden/drafts.jsonl", help="output file")
    parser.add_argument("--seed", type=int, default=42, help="random seed for page choice")
    args = parser.parse_args()

    load_dotenv()
    client = OpenAI()
    model = os.getenv("OPENAI_CHAT_MODEL", DEFAULT_MODEL)

    page_texts = read_pages(args.pdf)
    pages = select_pages(page_texts, args.n, seed=args.seed)
    print(f"Drafting {len(pages)} questions from {len(page_texts)} pages with {model}...")

    drafts: list[GoldenCase] = []
    for i, page in enumerate(pages):
        question_type = DRAFT_TYPES[i % len(DRAFT_TYPES)]
        draft = draft_question(client, model, page_texts[page - 1], question_type)
        if draft is None:
            print(f"  [{i + 1}/{len(pages)}] page {page}: skipped (no answer from model)")
            continue
        drafts.append(
            GoldenCase(
                id=f"d{len(drafts) + 1:03d}",
                question=draft.question,
                relevant_pages=[page],
                reference_answer=draft.reference_answer,
                question_type=question_type,
                reviewed=False,
            )
        )
        print(f"  [{i + 1}/{len(pages)}] page {page}: {draft.question}")

    save_cases(drafts, args.out)
    print(f"Saved {len(drafts)} drafts to {args.out}")


if __name__ == "__main__":
    main()