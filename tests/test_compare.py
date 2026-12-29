import pytest

from ragprobe.compare import Config, compare

CONFIG = Config(
    tolerance=0.02,
    minimums={"refusal_accuracy": 1.0},
    maximums={"false_refusal_rate": 0.10},
)


def answers_run(accuracy=0.89, faithfulness=0.98, false_refusal=0.05, refusal=1.0, cases=None):
    return {
        "summary": {
            "answerable": 57,
            "unanswerable": 5,
            "answer_accuracy": accuracy,
            "faithfulness": faithfulness,
            "false_refusal_rate": false_refusal,
            "refusal_accuracy": refusal,
        },
        "cases": cases or [],
    }


def test_identical_runs_pass():
    assert compare(answers_run(), answers_run(), CONFIG).passed


def test_small_drop_within_tolerance_passes():
    assert compare(answers_run(accuracy=0.89), answers_run(accuracy=0.88), CONFIG).passed


def test_large_drop_is_a_regression():
    result = compare(answers_run(accuracy=0.89), answers_run(accuracy=0.80), CONFIG)
    assert not result.passed
    assert [m.name for m in result.metrics if m.regressed] == ["answer_accuracy"]


def test_lower_is_better_for_false_refusals():
    assert compare(answers_run(false_refusal=0.05), answers_run(false_refusal=0.0), CONFIG).passed
    assert not compare(answers_run(false_refusal=0.05), answers_run(false_refusal=0.12), CONFIG).passed


def test_minimum_is_enforced_even_for_a_small_drop():
    # A 0.01 drop is within tolerance, but refusal accuracy must stay at 1.0.
    result = compare(answers_run(refusal=1.0), answers_run(refusal=0.99), CONFIG)
    assert not result.passed


def test_newly_failing_and_passing_cases_are_listed():
    before = answers_run(cases=[{"id": "q001", "diagnosis": "ok"}, {"id": "q002", "diagnosis": "unfaithful"}])
    after = answers_run(cases=[{"id": "q001", "diagnosis": "refused_but_page_found"}, {"id": "q002", "diagnosis": "ok"}])
    result = compare(before, after, CONFIG)
    assert result.newly_failing == ["q001"]
    assert result.newly_passing == ["q002"]


def test_cannot_compare_different_kinds():
    retrieval = {
        "summary": {"cases": 57, "hit@1": 0.77, "hit@3": 0.96, "hit@5": 1.0, "mrr": 0.87, "recall@5": 0.99},
        "cases": [],
    }
    with pytest.raises(ValueError):
        compare(retrieval, answers_run(), CONFIG)