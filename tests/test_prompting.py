from ragprobe.demo.prompting import (
    NO_ANSWER,
    SYSTEM_PROMPT,
    build_user_prompt,
    format_context,
)
from ragprobe.demo.retrieval import RetrievedChunk


def make_chunk(page: int, text: str) -> RetrievedChunk:
    return RetrievedChunk(chunk_id=f"p{page}-c0", page=page, text=text, score=0.5)


def test_context_labels_every_chunk_with_its_page():
    context = format_context(
        [
            make_chunk(33, "Part B covers doctor visits."),
            make_chunk(34, "Part B covers outpatient care."),
        ]
    )
    assert "[page 33]\nPart B covers doctor visits." in context
    assert "[page 34]\nPart B covers outpatient care." in context


def test_user_prompt_puts_context_before_question():
    prompt = build_user_prompt("What does Part B cover?", [make_chunk(33, "Part B text")])
    assert prompt.startswith("Context:")
    assert prompt.endswith("Question: What does Part B cover?")


def test_system_prompt_has_refusal_and_citation_rules():
    assert NO_ANSWER in SYSTEM_PROMPT
    assert "[page" in SYSTEM_PROMPT