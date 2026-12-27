import pytest

from ragprobe.agreement import cohens_kappa, confusion, percent_agreement


def test_perfect_agreement():
    a = [True, False, True]
    assert percent_agreement(a, a) == 1.0
    assert cohens_kappa(a, a) == 1.0


def test_kappa_worked_example():
    judge = [True, True, True, False]
    human = [True, True, False, False]
    assert percent_agreement(judge, human) == 0.75
    assert cohens_kappa(judge, human) == pytest.approx(0.5)


def test_always_pass_judge_scores_high_agreement_but_zero_kappa():
    human = [True] * 9 + [False]  # 9 good answers, 1 bad one
    lazy_judge = [True] * 10  # says PASS to everything
    assert percent_agreement(lazy_judge, human) == 0.9
    assert cohens_kappa(lazy_judge, human) == pytest.approx(0.0)


def test_confusion_counts():
    judge = [True, True, False, False]
    human = [True, False, True, False]
    assert confusion(judge, human) == {
        "both_pass": 1,
        "both_fail": 1,
        "judge_pass_human_fail": 1,
        "judge_fail_human_pass": 1,
    }


def test_lists_must_match():
    with pytest.raises(ValueError):
        percent_agreement([True], [True, False])