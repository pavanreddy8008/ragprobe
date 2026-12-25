from ragprobe.dataset import GoldenCase
from ragprobe.review import next_id


def make_case(case_id: str) -> GoldenCase:
    return GoldenCase(
        id=case_id,
        question="What does Part B cover?",
        relevant_pages=[32],
        reference_answer="Doctor visits.",
        question_type="coverage",
    )


def test_first_id_is_q001():
    assert next_id([]) == "q001"


def test_next_id_follows_the_highest_number():
    assert next_id([make_case("q001"), make_case("q007")]) == "q008"


def test_draft_ids_are_ignored():
    assert next_id([make_case("d045")]) == "q001"