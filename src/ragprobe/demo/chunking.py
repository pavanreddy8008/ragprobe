"""Split page text into overlapping chunks for retrieval."""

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