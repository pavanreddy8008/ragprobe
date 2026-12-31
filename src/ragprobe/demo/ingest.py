"""Load the Medicare PDF, split it into chunks, embed them, and store them in Qdrant.

Run with:  uv run python -m ragprobe.demo.ingest
Options:   --chunker fixed|sentence  --chunk-size 1000  --overlap 200  --collection medicare
"""

import argparse
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI
from pypdf import PdfReader
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from ragprobe.demo.chunking import Chunk, chunk_by_sentences, chunk_text

PDF_PATH = Path("data/raw/medicare-and-you.pdf")
DB_PATH = "data/qdrant"
COLLECTION = "medicare"
EMBED_MODEL = "text-embedding-3-small"
EMBED_DIM = 1536  # number of values in each embedding from this model
BATCH_SIZE = 100  # chunks sent to OpenAI per request


def load_chunks(
    pdf_path: Path, chunker: str = "fixed", size: int = 1000, overlap: int = 200
) -> list[Chunk]:
    """Read every page of the PDF and split each page into chunks."""
    reader = PdfReader(pdf_path)
    chunks: list[Chunk] = []
    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        if chunker == "sentence":
            chunks.extend(chunk_by_sentences(text, page_number, size, overlap))
        else:
            chunks.extend(chunk_text(text, page_number, size, overlap))
    return chunks


def embed(client: OpenAI, texts: list[str]) -> list[list[float]]:
    """Turn a list of texts into embeddings with one API call."""
    response = client.embeddings.create(model=EMBED_MODEL, input=texts)
    return [item.embedding for item in response.data]


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the vector database from the PDF.")
    parser.add_argument("--chunker", choices=["fixed", "sentence"], default="fixed")
    parser.add_argument("--chunk-size", type=int, default=1000)
    parser.add_argument("--overlap", type=int, default=200)
    parser.add_argument("--collection", default=COLLECTION)
    args = parser.parse_args()

    load_dotenv()  # reads OPENAI_API_KEY from the .env file
    openai_client = OpenAI()

    chunks = load_chunks(PDF_PATH, args.chunker, args.chunk_size, args.overlap)
    print(
        f"Created {len(chunks)} chunks ({args.chunker}, size {args.chunk_size}, "
        f"overlap {args.overlap}) into collection '{args.collection}'"
    )

    db = QdrantClient(path=DB_PATH)
    if db.collection_exists(args.collection):
        db.delete_collection(args.collection)  # start fresh on every run
    db.create_collection(
        collection_name=args.collection,
        vectors_config=VectorParams(size=EMBED_DIM, distance=Distance.COSINE),
    )

    for start in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[start : start + BATCH_SIZE]
        vectors = embed(openai_client, [c.text for c in batch])
        points = [
            PointStruct(
                id=start + i,
                vector=vector,
                payload={"chunk_id": chunk.id, "page": chunk.page, "text": chunk.text},
            )
            for i, (chunk, vector) in enumerate(zip(batch, vectors))
        ]
        db.upsert(collection_name=args.collection, points=points)
        print(f"Stored {start + len(batch)}/{len(chunks)} chunks")

    print(f"Done. Collection '{args.collection}' saved to {DB_PATH}")


if __name__ == "__main__":
    main()