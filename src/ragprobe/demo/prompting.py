"""Build the prompt that tells the LLM how to answer from retrieved chunks."""

from ragprobe.demo.retrieval import RetrievedChunk

NO_ANSWER = "I don't know based on the provided documents."

SYSTEM_PROMPT = f"""You answer questions about Medicare using ONLY the context provided.

Rules:
1. Use only facts that appear in the context. Never use outside knowledge.
2. After each fact, cite the page it came from in square brackets, like [page 33].
3. If the context does not contain the answer, reply with exactly: {NO_ANSWER}
4. Keep the answer clear and concise, in plain English."""


def format_context(chunks: list[RetrievedChunk]) -> str:
    """Join the chunks into one block, each labelled with its page number."""
    return "\n\n".join(f"[page {chunk.page}]\n{chunk.text}" for chunk in chunks)


def build_user_prompt(question: str, chunks: list[RetrievedChunk]) -> str:
    """Put the context first, then the question."""
    return f"Context:\n{format_context(chunks)}\n\nQuestion: {question}"