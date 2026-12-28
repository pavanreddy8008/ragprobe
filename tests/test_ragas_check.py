from ragprobe.ragas_check import clean_score, to_verdicts


def test_scores_become_pass_fail_at_the_threshold():
    scores = {"q1": 0.9, "q2": 0.5, "q3": 0.2}
    assert to_verdicts(scores, threshold=0.5) == {"q1": True, "q2": True, "q3": False}


def test_cases_without_a_score_are_left_out():
    assert to_verdicts({"q1": None, "q2": 0.7}) == {"q2": True}


def test_bad_values_become_none():
    assert clean_score(float("nan")) is None
    assert clean_score(None) is None
    assert clean_score("0.75") == 0.75