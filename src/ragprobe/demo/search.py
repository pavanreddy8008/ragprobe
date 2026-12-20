"""Search the Medicare vector database.

Run with:  uv run python -m ragprobe.demo.search "your question here"
"""

import sys

from dotenv import load_dotenv
from openai import OpenAI

from ragprobe.demo.retrieval import Retriever


def main() -> None:
    load_dotenv()
    question = " ".join(sys.argv[1:]) or "When can I sign up for Medicare?"
    print(f"Question: {question}")

    retriever = Retriever(OpenAI())
    for rank, chunk in enumerate(retriever.retrieve(question, k=3), start=1):
        print(f"\n#{rank}  score {chunk.score:.3f}  |  page {chunk.page}")
        print(chunk.text[:300], "...")


if __name__ == "__main__":
    main()