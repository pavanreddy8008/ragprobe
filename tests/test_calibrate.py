from ragprobe.calibrate import select_for_labeling


def make_cases() -> list[dict]:
    passed = [{"id": f"q{i:03d}", "faithful": True, "correct": True} for i in range(1, 21)]
    failed = [
        {"id": "q100", "faithful": False, "correct": True},
        {"id": "q101", "faithful": True, "correct": False},
    ]
    return passed + failed


def test_every_judge_failure_is_included():
    ids = select_for_labeling(make_cases(), n=10)
    assert "q100" in ids and "q101" in ids
    assert len(ids) == 10


def test_same_seed_gives_same_sample():
    cases = make_cases()
    assert select_for_labeling(cases, n=10) == select_for_labeling(cases, n=10)