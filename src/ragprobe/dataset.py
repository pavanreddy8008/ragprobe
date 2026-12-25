"""The golden dataset: test questions with their correct pages and reference answers."""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, model_validator

QuestionType = Literal[
    "fact", "coverage", "eligibility", "tricky", "multi_page", "unanswerable"
]


class GoldenCase(BaseModel):
    """One test case: a question and the known correct answer."""

    id: str = Field(min_length=1)
    question: str = Field(min_length=5)
    relevant_pages: list[int] = Field(default_factory=list)
    reference_answer: str = Field(min_length=1)
    question_type: QuestionType
    reviewed: bool = False
    source_id: str | None = None    

    @model_validator(mode="after")
    def check_pages_match_type(self) -> "GoldenCase":
        """Answerable questions need pages; unanswerable ones must have none."""
        if any(page < 1 for page in self.relevant_pages):
            raise ValueError("page numbers start at 1")
        if self.question_type == "unanswerable" and self.relevant_pages:
            raise ValueError("unanswerable questions must have no relevant pages")
        if self.question_type != "unanswerable" and not self.relevant_pages:
            raise ValueError("answerable questions need at least one relevant page")
        return self


def load_cases(path: str | Path) -> list[GoldenCase]:
    """Read a JSONL file and check every line is a valid test case."""
    cases: list[GoldenCase] = []
    seen_ids: set[str] = set()
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue  # allow blank lines
        try:
            case = GoldenCase.model_validate_json(line)
        except ValidationError as error:
            raise ValueError(f"{path}, line {line_number}: {error}") from error
        if case.id in seen_ids:
            raise ValueError(f"{path}, line {line_number}: duplicate id {case.id!r}")
        seen_ids.add(case.id)
        cases.append(case)
    return cases


def save_cases(cases: list[GoldenCase], path: str | Path) -> None:
    """Write test cases to a JSONL file, one per line."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(case.model_dump_json() + "\n" for case in cases)
    path.write_text(text, encoding="utf-8", newline="\n")