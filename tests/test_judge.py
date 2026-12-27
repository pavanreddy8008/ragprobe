from ragprobe.judge import is_refusal

REFUSAL = "I don't know based on the provided documents."


def test_exact_refusal_is_detected():
    assert is_refusal("I don't know based on the provided documents.", REFUSAL)


def test_refusal_detection_ignores_case_curly_apostrophe_and_period():
    assert is_refusal("I don\u2019t know based on the provided documents", REFUSAL)


def test_normal_answer_is_not_a_refusal():
    assert not is_refusal("The Part B deductible is $283 in 2026. [page 32]", REFUSAL)