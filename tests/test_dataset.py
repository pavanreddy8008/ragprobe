import pytest
from pydantic import ValidationError

from ragprobe.dataset import GoldenCase, load_cases, save_cases


def make_case(**overrides) -> GoldenCase:
    data = dict(
        id="q001",
        question="What does Part B cover?",
        relevant_pages=[32],
        reference_answer="Doctor visits and outpatient care.",
        question_type="coverage",
    )
    data.update(overrides)
    return GoldenCase(**data)


def test_valid_case_is_accepted():
    case = make_case()
    assert case.relevant_pages == [32]
    assert case.reviewed is False


def test_answerable_question_needs_a_page():
    with pytest.raises(ValidationError):
        make_case(relevant_pages=[])


def test_unanswerable_question_must_have_no_pages():
    with pytest.raises(ValidationError):
        make_case(question_type="unanswerable")  # still has page 32


def test_page_numbers_start_at_one():
    with pytest.raises(ValidationError):
        make_case(relevant_pages=[0])


def test_save_then_load_gives_same_cases(tmp_path):
    path = tmp_path / "golden.jsonl"
    cases = [make_case(), make_case(id="q002", question="Is there a deductible?")]
    save_cases(cases, path)
    assert load_cases(path) == cases


def test_duplicate_ids_are_rejected(tmp_path):
    path = tmp_path / "golden.jsonl"
    save_cases([make_case(), make_case()], path)
    with pytest.raises(ValueError, match="duplicate id"):
        load_cases(path)


def test_bad_line_reports_its_line_number(tmp_path):
    path = tmp_path / "golden.jsonl"
    good = make_case().model_dump_json()
    path.write_text(good + "\n" + '{"id": "q002"}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="line 2"):
        load_cases(path)