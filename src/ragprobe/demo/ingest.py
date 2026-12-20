"""Load the Medicare PDF, split it into chunks, embed them, and store them in Qdrant.

Run with:  uv run python -m ragprobe.demo.ingest
"""

from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI
from pypdf import PdfReader
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from ragprobe.demo.chunking import Chunk, chunk_text

PDF_PATH = Path("data/raw/medicare-and-you.pdf")
DB_PATH = "data/qdrant"
COLLECTION = "medicare"
EMBED_MODEL = "text-embedding-3-small"
EMBED_DIM = 1536  # number of values in each embedding from this model
BATCH_SIZE = 100  # chunks sent to OpenAI per request


def load_chunks(pdf_path: Path) -> list[Chunk]:
    """Read every page of the PDF and split each page into chunks."""
    reader = PdfReader(pdf_path)
    chunks: list[Chunk] = []
    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        chunks.extend(chunk_text(text, page=page_number))
    return chunks


def embed(client: OpenAI, texts: list[str]) -> list[list[float]]:
    """Turn a list of texts into embeddings with one API call."""
    response = client.embeddings.create(model=EMBED_MODEL, input=texts)
    return [item.embedding for item in response.data]


def main() -> None:
    load_dotenv()  # reads OPENAI_API_KEY from the .env file
    openai_client = OpenAI()

    chunks = load_chunks(PDF_PATH)
    print(f"Created {len(chunks)} chunks from {PDF_PATH.name}")

    db = QdrantClient(path=DB_PATH)
    if db.collection_exists(COLLECTION):
        db.delete_collection(COLLECTION)  # start fresh on every run
    db.create_collection(
        collection_name=COLLECTION,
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
        db.upsert(collection_name=COLLECTION, points=points)
        print(f"Stored {start + len(batch)}/{len(chunks)} chunks")

    print("Done. Vector database saved to", DB_PATH)


if __name__ == "__main__":
    main()