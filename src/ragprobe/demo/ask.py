"""Ask the Medicare RAG bot a question.

Run with:  uv run python -m ragprobe.demo.ask "your question here"
"""

import sys

from ragprobe.demo.rag import RAGPipeline


def main() -> None:
    question = " ".join(sys.argv[1:]) or "What does Part B cover?"
    result = RAGPipeline().answer(question)

    print(f"Question: {result.question}\n")
    print(f"Answer ({result.model}):\n{result.answer}\n")
    print("Retrieved from:")
    for chunk in result.contexts:
        print(f"  page {chunk.page}  (score {chunk.score:.3f})")


if __name__ == "__main__":
    main()