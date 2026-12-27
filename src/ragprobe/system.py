"""What RAGProbe needs from the system it tests.

Any RAG system can be evaluated if it provides a function that takes a
question and returns a SystemAnswer.
"""

from dataclasses import dataclass
from typing import Callable


@dataclass
class Context:
    """One retrieved passage the system used to answer."""

    page: int
    text: str


@dataclass
class SystemAnswer:
    """The system's answer, plus the passages it was based on."""

    answer: str
    contexts: list[Context]


# Any function that takes a question and returns a SystemAnswer.
AnswerFn = Callable[[str], SystemAnswer]