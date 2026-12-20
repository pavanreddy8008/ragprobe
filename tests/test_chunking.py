import pytest

from ragprobe.demo.chunking import chunk_text


def test_short_text_gives_one_chunk():
    chunks = chunk_text("Hello Medicare", page=1)
    assert len(chunks) == 1
    assert chunks[0].text == "Hello Medicare"
    assert chunks[0].page == 1


def test_long_text_is_split_within_size_limit():
    chunks = chunk_text("a" * 2500, page=2, chunk_size=1000, overlap=200)
    assert len(chunks) == 3
    assert all(len(c.text) <= 1000 for c in chunks)


def test_neighbouring_chunks_overlap():
    text = " ".join(f"word{i}" for i in range(500))
    chunks = chunk_text(text, page=1, chunk_size=300, overlap=50)
    assert chunks[0].text[-50:] == chunks[1].text[:50]


def test_empty_page_gives_no_chunks():
    assert chunk_text("   \n  ", page=5) == []


def test_overlap_must_be_smaller_than_chunk_size():
    with pytest.raises(ValueError):
        chunk_text("some text", page=1, chunk_size=100, overlap=100)