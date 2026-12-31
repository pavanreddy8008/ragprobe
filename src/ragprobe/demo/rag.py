"""The complete RAG pipeline: retrieve relevant chunks, then ask the LLM to answer."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv
from openai import OpenAI

from ragprobe.demo.ingest import COLLECTION
from ragprobe.demo.prompting import SYSTEM_PROMPT, build_user_prompt
from ragprobe.demo.retrieval import RetrievedChunk, Retriever

DEFAULT_CHAT_MODEL = "gpt-6-luna"


@dataclass
class RAGResult:
    """Everything RAGProbe needs to grade one answer."""

    question: str
    answer: str
    contexts: list[RetrievedChunk]
    model: str


class RAGPipeline:
    """Answers questions about the Medicare handbook with page citations."""

    def __init__(
        self, top_k: int = 3, model: str | None = None, collection: str = COLLECTION
    ) -> None:
        load_dotenv()
        self.client = OpenAI()
        self.retriever = Retriever(self.client, collection=collection)
        self.top_k = top_k
        self.model = model or os.getenv("OPENAI_CHAT_MODEL", DEFAULT_CHAT_MODEL)

    def answer(self, question: str) -> RAGResult:
        """Retrieve the top chunks, then generate a grounded answer."""
        chunks = self.retriever.retrieve(question, k=self.top_k)
        response = self.client.responses.create(
            model=self.model,
            instructions=SYSTEM_PROMPT,
            input=build_user_prompt(question, chunks),
        )
        return RAGResult(
            question=question,
            answer=response.output_text.strip(),
            contexts=chunks,
            model=self.model,
        )