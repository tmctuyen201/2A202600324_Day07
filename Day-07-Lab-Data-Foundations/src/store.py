from __future__ import annotations

from typing import Any, Callable

from .chunking import _dot
from .embeddings import _mock_embed
from .models import Document


class EmbeddingStore:
    """
    A vector store for text chunks.

    Tries to use ChromaDB if available; falls back to an in-memory store.
    The embedding_fn parameter allows injection of mock embeddings for tests.
    """

    def __init__(
        self,
        collection_name: str = "documents",
        embedding_fn: Callable[[str], list[float]] | None = None,
    ) -> None:
        self._embedding_fn = embedding_fn or _mock_embed
        self._collection_name = collection_name
        self._use_chroma = False
        self._store: list[dict[str, Any]] = []
        self._collection: Any = None
        self._next_index = 0

        try:
            import chromadb
            self._chroma_client = chromadb.Client()
            self._collection = self._chroma_client.get_or_create_collection(
                name=collection_name,
                metadata={"hnsw:space": "ip"}  # inner product for similarity
            )
            self._use_chroma = True
        except Exception:
            self._use_chroma = False
            self._collection = None

    def _make_record(self, doc: Document) -> dict[str, Any]:
        """Build a normalized stored record for one document."""
        return {
            "id": doc.id,
            "content": doc.content,
            "embedding": self._embedding_fn(doc.content),
            "metadata": dict(doc.metadata),
        }

    def _search_records(self, query: str, records: list[dict[str, Any]], top_k: int) -> list[dict[str, Any]]:
        """Run in-memory similarity search over provided records using dot product."""
        if not records:
            return []
        query_emb = self._embedding_fn(query)
        scored: list[tuple[float, dict[str, Any]]] = []
        for record in records:
            score = _dot(query_emb, record["embedding"])
            scored.append((score, record))
        scored.sort(key=lambda x: x[0], reverse=True)
        # Return records with score injected, embedding excluded
        results: list[dict[str, Any]] = []
        for score, rec in scored[:top_k]:
            result = {k: v for k, v in rec.items() if k != "embedding"}
            result["score"] = score
            results.append(result)
        return results

    def add_documents(self, docs: list[Document]) -> None:
        """
        Embed each document's content and store it.

        For ChromaDB: use collection.add(ids=[...], documents=[...], embeddings=[...])
        For in-memory: append dicts to self._store
        """
        if self._use_chroma and self._collection is not None:
            ids: list[str] = []
            documents: list[str] = []
            embeddings: list[list[float]] = []
            for doc in docs:
                record_id = f"{doc.id}_{self._next_index}"
                self._next_index += 1
                ids.append(record_id)
                documents.append(doc.content)
                embeddings.append(self._embedding_fn(doc.content))
            self._collection.add(ids=ids, documents=documents, embeddings=embeddings)
        else:
            for doc in docs:
                self._store.append(self._make_record(doc))

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """
        Find the top_k most similar documents to query.

        For ChromaDB: use collection.query(query_embeddings=[...], n_results=top_k)
        For in-memory: compute dot product of query embedding vs all stored embeddings.
        """
        if self._use_chroma and self._collection is not None:
            query_emb = self._embedding_fn(query)
            results = self._collection.query(
                query_embeddings=[query_emb],
                n_results=top_k,
            )
            records: list[dict[str, Any]] = []
            if results and results.get("documents") and results.get("distances"):
                for doc_id, doc_text, distance in zip(
                    results["ids"][0], results["documents"][0], results["distances"][0]
                ):
                    # ChromaDB stores distance (lower is better); convert to similarity score
                    score = 1.0 / (1.0 + distance)
                    records.append({
                        "content": doc_text,
                        "score": score,
                        "metadata": {},
                        "id": doc_id,
                    })
            return records
        else:
            return self._search_records(query, self._store, top_k)

    def get_collection_size(self) -> int:
        """Return the total number of stored chunks."""
        if self._use_chroma and self._collection is not None:
            return self._collection.count()
        return len(self._store)

    def search_with_filter(self, query: str, top_k: int = 3, metadata_filter: dict = None) -> list[dict]:
        """
        Search with optional metadata pre-filtering.

        First filter stored chunks by metadata_filter, then run similarity search.
        """
        if self._use_chroma and self._collection is not None:
            where_filter = None
            if metadata_filter:
                where_filter = {k: v for k, v in metadata_filter.items()}
            query_emb = self._embedding_fn(query)
            results = self._collection.query(
                query_embeddings=[query_emb],
                n_results=top_k,
                where=where_filter,
            )
            records: list[dict[str, Any]] = []
            if results and results.get("documents") and results.get("distances"):
                for doc_id, doc_text, distance in zip(
                    results["ids"][0], results["documents"][0], results["distances"][0]
                ):
                    score = 1.0 / (1.0 + distance)
                    records.append({
                        "content": doc_text,
                        "score": score,
                        "metadata": {},
                        "id": doc_id,
                    })
            return records
        else:
            if metadata_filter:
                filtered = [
                    rec for rec in self._store
                    if all(rec["metadata"].get(k) == v for k, v in metadata_filter.items())
                ]
            else:
                filtered = self._store
            return self._search_records(query, filtered, top_k)

    def delete_document(self, doc_id: str) -> bool:
        """
        Remove all chunks belonging to a document.

        Returns True if any chunks were removed, False otherwise.
        """
        if self._use_chroma and self._collection is not None:
            try:
                all_items = self._collection.get()
                if all_items and all_items.get("ids"):
                    to_delete = [iid for iid in all_items["ids"] if iid.startswith(f"{doc_id}_")]
                    if to_delete:
                        self._collection.delete(ids=to_delete)
                        return True
            except Exception:
                pass
            return False
        else:
            before = len(self._store)
            self._store = [rec for rec in self._store if rec["id"] != doc_id]
            return len(self._store) < before
