"""Find the chunks most relevant to a question in the Qdrant vector database."""

from dataclasses import dataclass

from openai import OpenAI
from qdrant_client import QdrantClient

from ragprobe.demo.ingest import COLLECTION, DB_PATH, embed


@dataclass
class RetrievedChunk:
    """One search result: the chunk text, its page, and how similar it is."""

    chunk_id: str
    page: int
    text: str
    score: float


class Retriever:
    """Searches the vector database for chunks similar to a question."""

    def __init__(
        self, openai_client: OpenAI, db_path: str = DB_PATH, collection: str = COLLECTION
    ) -> None:
        self.openai_client = openai_client
        self.db = QdrantClient(path=db_path)
        self.collection = collection

    def retrieve(self, question: str, k: int = 3) -> list[RetrievedChunk]:
        """Return the k chunks whose meaning is closest to the question."""
        question_vector = embed(self.openai_client, [question])[0]
        hits = self.db.query_points(
            collection_name=self.collection, query=question_vector, limit=k
        ).points
        return [
            RetrievedChunk(
                chunk_id=hit.payload["chunk_id"],
                page=hit.payload["page"],
                text=hit.payload["text"],
                score=hit.score,
            )
            for hit in hits
        ]