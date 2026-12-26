import pytest

from ragprobe.metrics import hit_at_k, mean, recall_at_k, reciprocal_rank


def test_hit_when_relevant_page_is_inside_top_k():
    assert hit_at_k([58, 32, 28], [32], k=3) == 1.0


def test_no_hit_when_relevant_page_is_below_k():
    assert hit_at_k([58, 32, 28], [32], k=1) == 0.0


def test_reciprocal_rank_uses_first_relevant_position():
    assert reciprocal_rank([58, 32, 28], [32]) == 0.5
    assert reciprocal_rank([32, 58], [32]) == 1.0


def test_reciprocal_rank_is_zero_when_nothing_relevant():
    assert reciprocal_rank([1, 2, 3], [32]) == 0.0


def test_recall_counts_each_relevant_page_once():
    assert recall_at_k([28, 28, 40], [28, 32], k=3) == 0.5
    assert recall_at_k([28, 32], [28, 32], k=2) == 1.0


def test_recall_needs_relevant_pages():
    with pytest.raises(ValueError):
        recall_at_k([1, 2], [], k=2)


def test_mean():
    assert mean([]) == 0.0
    assert mean([1.0, 0.0]) == 0.5