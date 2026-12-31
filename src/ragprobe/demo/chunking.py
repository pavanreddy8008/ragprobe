"""Split page text into overlapping chunks for retrieval."""

import re
from dataclasses import dataclass
from dataclasses import dataclass


@dataclass
class Chunk:
    """One piece of the document, with the page it came from."""

    id: str
    text: str
    page: int


def chunk_text(
    text: str, page: int, chunk_size: int = 1000, overlap: int = 200
) -> list[Chunk]:
    """Split one page of text into chunks of up to chunk_size characters.

    Each chunk repeats the last `overlap` characters of the previous one,
    so a sentence cut at a boundary still appears whole in one chunk.
    """
    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    # Collapse line breaks and repeated spaces from the PDF into single spaces.
    text = " ".join(text.split())

    chunks: list[Chunk] = []
    start = 0
    index = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(Chunk(id=f"p{page}-c{index}", text=text[start:end], page=page))
        if end >= len(text):
            break
        start = end - overlap  # step back so chunks overlap
        index += 1
    return chunks

SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def split_sentences(text: str) -> list[str]:
    """Clean up spacing, then split after every . ! or ? followed by a space."""
    text = " ".join(text.split())
    return [sentence for sentence in SENTENCE_END.split(text) if sentence]


def chunk_by_sentences(
    text: str, page: int, max_chars: int = 1000, overlap_chars: int = 200
) -> list[Chunk]:
    """Pack whole sentences into chunks of up to max_chars characters.

    A chunk never ends mid-sentence. The last sentences of each chunk (up to
    overlap_chars) are repeated at the start of the next one.
    """
    if overlap_chars >= max_chars:
        raise ValueError("overlap must be smaller than max_chars")

    chunks: list[Chunk] = []
    current: list[str] = []
    for sentence in split_sentences(text):
        if current and len(" ".join(current + [sentence])) > max_chars:
            chunks.append(Chunk(id=f"p{page}-c{len(chunks)}", text=" ".join(current), page=page))
            overlap: list[str] = []
            for previous in reversed(current):
                if len(" ".join([previous] + overlap)) > overlap_chars:
                    break
                overlap.insert(0, previous)
            current = overlap
        current.append(sentence)

    if current:
        chunks.append(Chunk(id=f"p{page}-c{len(chunks)}", text=" ".join(current), page=page))
    return chunks