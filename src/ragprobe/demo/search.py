"""Search the Medicare vector database.

Run with:  uv run python -m ragprobe.demo.search "your question here"
"""

import sys

from dotenv import load_dotenv
from openai import OpenAI
from qdrant_client import QdrantClient

from ragprobe.demo.ingest import COLLECTION, DB_PATH, embed


def main() -> None:
    load_dotenv()
    question = " ".join(sys.argv[1:]) or "When can I sign up for Medicare?"
    print(f"Question: {question}")

    question_vector = embed(OpenAI(), [question])[0]
    db = QdrantClient(path=DB_PATH)
    results = db.query_points(
        collection_name=COLLECTION, query=question_vector, limit=3
    ).points

    for rank, hit in enumerate(results, start=1):
        print(f"\n#{rank}  score {hit.score:.3f}  |  page {hit.payload['page']}")
        print(hit.payload["text"][:300], "...")


if __name__ == "__main__":
    main()