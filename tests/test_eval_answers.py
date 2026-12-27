from ragprobe.dataset import GoldenCase
from ragprobe.eval_answers import diagnose, evaluate, summarize
from ragprobe.judge import Verdict
from ragprobe.system import Context, SystemAnswer

REFUSAL = "I don't know based on the provided documents."


def test_refusal_with_right_page_is_flagged():
    # The Day 3 bug: right page retrieved, bot still refused.
    assert diagnose("coverage", True, True, None, False) == "refused_but_page_found"


def test_unanswerable_refused_is_ok():
    assert diagnose("unanswerable", True, None, None, None) == "ok"


def test_unanswerable_answered_is_flagged():
    assert diagnose("unanswerable", False, None, None, None) == "answered_unanswerable"


def test_unsupported_claim_is_unfaithful():
    assert diagnose("fact", False, True, False, True) == "unfaithful"


def test_wrong_answer_with_missing_page_blames_retrieval():
    assert diagnose("fact", False, False, True, False) == "wrong_page_missed"


class FakeJudge:
    """Pretend judge: every answer is faithful; correct only if it mentions $283."""

    def faithfulness(self, question, answer, contexts):
        return Verdict(passed=True, reason="Supported.")

    def correctness(self, question, answer, reference):
        return Verdict(passed="283" in answer, reason="Compared with reference.")


def fake_system(question: str) -> SystemAnswer:
    answers = {
        "How much is the Part B deductible?": SystemAnswer(
            "It is $283 in 2026. [page 32]", [Context(32, "deductible ($283 in 2026)")]
        ),
        "What does Part B cover?": SystemAnswer(REFUSAL, [Context(32, "some text")]),
        "Best plan in Connecticut?": SystemAnswer(REFUSAL, [Context(70, "plans")]),
    }
    return answers[question]


def test_summary_counts_refusals_and_accuracy():
    cases = [
        GoldenCase(id="q001", question="How much is the Part B deductible?",
                   relevant_pages=[32], reference_answer="$283 in 2026.", question_type="fact"),
        GoldenCase(id="q002", question="What does Part B cover?",
                   relevant_pages=[32], reference_answer="Doctor services.", question_type="coverage"),
        GoldenCase(id="q003", question="Best plan in Connecticut?",
                   relevant_pages=[], reference_answer="Not in the document.",
                   question_type="unanswerable"),
    ]
    summary = summarize(evaluate(cases, fake_system, FakeJudge(), REFUSAL))
    assert summary["answer_accuracy"] == 0.5  # q001 right, q002 refused
    assert summary["false_refusal_rate"] == 0.5  # q002 refused although answerable
    assert summary["refusal_accuracy"] == 1.0  # q003 correctly refused
    assert summary["faithfulness"] == 1.0  # the one answered case was supported