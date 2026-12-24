from ragprobe.synth import select_pages


def test_short_pages_are_never_selected():
    pages = ["x" * 1000, "short", "y" * 1000]
    assert select_pages(pages, n=3, min_chars=600) == [1, 3]


def test_same_seed_gives_same_pages():
    pages = ["x" * 1000] * 20
    assert select_pages(pages, n=5, seed=7) == select_pages(pages, n=5, seed=7)


def test_never_picks_more_pages_than_exist():
    assert len(select_pages(["x" * 1000] * 3, n=10)) == 3