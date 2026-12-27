"""Grade answers: a rule-based refusal check plus an LLM judge for
faithfulness and correctness."""

from openai import OpenAI
from pydantic import BaseModel

from ragprobe.system import Context

FAITHFULNESS_INSTRUCTIONS = """You grade an AI assistant's answer for FAITHFULNESS.

You will get the QUESTION the user asked, the CONTEXT passages (the only information the
assistant was allowed to use), and the assistant's ANSWER. Decide whether every factual
claim in the answer is supported by the context.
- Facts and conditions stated in the QUESTION may be assumed true. An answer that applies
  a rule from the context to the situation described in the question is supported.
- Page citations like [page 32] are not claims; ignore them.
- Ignore style, tone, length, and minor rewording that does not change the meaning.
- Do NOT fail an answer for leaving information out; completeness is graded separately.
- If any claim is missing from the context or contradicts it, passed must be false.
Give a one-sentence reason. If it fails, name the unsupported claim."""

CORRECTNESS_INSTRUCTIONS = """You grade an AI assistant's answer for CORRECTNESS.

You will get the QUESTION, a REFERENCE answer written and checked by a human, and the
assistant's ANSWER. passed is true if the answer gives the key facts of the reference
answer and does not contradict it.
- Extra correct detail is fine.
- Missing the main fact, or giving a different number, date, or rule, is a fail.
Give a one-sentence reason."""


class Verdict(BaseModel):
    """The judge's decision for one check."""

    passed: bool
    reason: str


def _normalize(text: str) -> str:
    """Lowercase, straighten curly apostrophes, drop a final period."""
    return text.replace("\u2019", "'").lower().strip().rstrip(".")


def is_refusal(answer: str, refusal_text: str) -> bool:
    """True if the answer contains the system's refusal sentence."""
    return _normalize(refusal_text) in _normalize(answer)


class Judge:
    """Uses an LLM to grade answers, returning pass/fail with a reason."""

    def __init__(self, client: OpenAI, model: str) -> None:
        self.client = client
        self.model = model

    def _grade(self, instructions: str, content: str) -> Verdict:
        response = self.client.responses.parse(
            model=self.model,
            instructions=instructions,
            input=content,
            text_format=Verdict,
        )
        if response.output_parsed is None:
            raise RuntimeError("The judge model returned no verdict.")
        return response.output_parsed

    def faithfulness(self, question: str, answer: str, contexts: list[Context]) -> Verdict:
        context_text = "\n\n".join(f"[page {c.page}]\n{c.text}" for c in contexts)
        return self._grade(
            FAITHFULNESS_INSTRUCTIONS,
            f"QUESTION:\n{question}\n\nCONTEXT:\n{context_text}\n\nANSWER:\n{answer}",
        )

    def correctness(self, question: str, answer: str, reference: str) -> Verdict:
        return self._grade(
            CORRECTNESS_INSTRUCTIONS,
            f"QUESTION:\n{question}\n\nREFERENCE:\n{reference}\n\nANSWER:\n{answer}",
        )