from typing import Callable

from .store import EmbeddingStore


class KnowledgeBaseAgent:
    """
    An agent that answers questions using a vector knowledge base.

    Retrieval-augmented generation (RAG) pattern:
        1. Retrieve top-k relevant chunks from the store.
        2. Build a prompt with the chunks as context.
        3. Call the LLM to generate an answer.
    """

    def __init__(self, store: EmbeddingStore, llm_fn: Callable[[str], str]) -> None:
        self._store = store
        self._llm_fn = llm_fn

    def answer(self, question: str, top_k: int = 3) -> str:
        """Retrieve chunks, build prompt, call llm_fn, return answer."""
        results = self._store.search(question, top_k=top_k)
        if not results:
            context = "(No relevant documents found.)"
        else:
            context_parts = []
            for i, r in enumerate(results, start=1):
                context_parts.append(f"[Document {i}]\n{r['content']}")
            context = "\n\n".join(context_parts)
        prompt = (
            "You are a helpful assistant. Use the provided context to answer the question.\n\n"
            f"Context:\n{context}\n\n"
            f"Question: {question}\n\n"
            "Answer:"
        )
        return self._llm_fn(prompt)
