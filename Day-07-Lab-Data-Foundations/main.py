from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from src.agent import KnowledgeBaseAgent
from src.embeddings import (
    EMBEDDING_PROVIDER_ENV,
    LOCAL_EMBEDDING_MODEL,
    OPENAI_EMBEDDING_MODEL,
    LocalEmbedder,
    OpenAIEmbedder,
    _mock_embed,
)
from src.models import Document
from src.store import EmbeddingStore

# ── Privacy Policy RAG ────────────────────────────────────────────────────────
PRIVACY_FILES = [
    "data/01_Introduction_Scope.md",
    "data/02_Collection_Use.md",
    "data/03_Consent_Retention.md",
    "data/04_Security_Rights.md",
    "data/05_Appendix_Definitions.md",
]

# ── Original lab sample files ─────────────────────────────────────────────────
LAB_FILES = [
    "data/python_intro.txt",
    "data/vector_store_notes.md",
    "data/rag_system_design.md",
    "data/customer_support_playbook.txt",
    "data/chunking_experiment_report.md",
    "data/vi_retrieval_notes.md",
]

SAMPLE_FILES = PRIVACY_FILES  # privacy policy is now the default demo


def load_documents_from_files(
    file_paths: list[str],
    metadata_overrides: dict[str, dict] | None = None,
) -> list[Document]:
    """
    Load documents from file paths.

    Args:
        file_paths: List of paths to load.
        metadata_overrides: Optional dict keyed by file stem (without extension)
                            to inject extra metadata fields.
    """
    allowed_extensions = {".md", ".txt"}
    documents: list[Document] = []

    for raw_path in file_paths:
        path = Path(raw_path)

        if path.suffix.lower() not in allowed_extensions:
            print(f"Skipping unsupported file type: {path} (allowed: .md, .txt)")
            continue

        if not path.exists() or not path.is_file():
            print(f"Skipping missing file: {path}")
            continue

        content = path.read_text(encoding="utf-8")
        stem = path.stem

        base_meta = {"source": str(path), "extension": path.suffix.lower()}
        extra = (metadata_overrides or {}).get(stem, {})
        base_meta.update(extra)

        documents.append(
            Document(
                id=stem,
                content=content,
                metadata=base_meta,
            )
        )

    return documents


def demo_llm(prompt: str) -> str:
    """A simple mock LLM for manual RAG testing."""
    preview = prompt[:400].replace("\n", " ")
    return f"[DEMO LLM] Generated answer from prompt preview: {preview}..."


def _build_embedder() -> object:
    """Return the embedder based on EMBEDDING_PROVIDER env var."""
    load_dotenv(override=False)
    provider = os.getenv(EMBEDDING_PROVIDER_ENV, "mock").strip().lower()
    if provider == "local":
        try:
            return LocalEmbedder(model_name=os.getenv("LOCAL_EMBEDDING_MODEL", LOCAL_EMBEDDING_MODEL))
        except Exception:
            return _mock_embed
    elif provider == "openai":
        try:
            return OpenAIEmbedder(model_name=os.getenv("OPENAI_EMBEDDING_MODEL", OPENAI_EMBEDDING_MODEL))
        except Exception:
            return _mock_embed
    else:
        return _mock_embed


def _safe_preview(text: str, length: int = 120) -> str:
    """Truncate text, replace newlines, return safe string."""
    return text[:length].replace("\n", " ")


# ── Privacy Policy RAG ───────────────────────────────────────────────────────

PRIVACY_METADATA = {
    "01_Introduction_Scope": {
        "document_type": "policy_intro",
        "version": "v12",
        "language": "en",
    },
    "02_Collection_Use": {
        "document_type": "privacy_statement",
        "version": "v12",
        "language": "en",
    },
    "03_Consent_Retention": {
        "document_type": "privacy_statement",
        "version": "v12",
        "language": "en",
    },
    "04_Security_Rights": {
        "document_type": "privacy_statement",
        "version": "v12",
        "language": "en",
    },
    "05_Appendix_Definitions": {
        "document_type": "appendix",
        "version": "v12",
        "language": "en",
    },
}


def run_privacy_rag(question: str | None = None, top_k: int = 3) -> int:
    """
    Run the RAG pipeline on the FPT Software Privacy Policy documents.

    Loads 5 .md files extracted from Policy_Privacy Statement_v12.docx,
    embeds them, runs similarity search, and answers via KnowledgeBaseAgent.

    Args:
        question: Query string. Defaults to a summary question.
        top_k:    Number of chunks to retrieve.

    Returns:
        Exit code (0 = success, 1 = no files loaded).
    """
    print("=" * 60)
    print("  FPT Software Privacy Policy — RAG Pipeline")
    print("=" * 60)
    print(f"\nDocuments loaded from: data/*.md")
    for f in PRIVACY_FILES:
        print(f"  • {f}")

    docs = load_documents_from_files(PRIVACY_FILES, metadata_overrides=PRIVACY_METADATA)
    if not docs:
        print("\nNo documents loaded. Ensure .md files exist in data/")
        return 1

    print(f"\n[{len(docs)} documents loaded]")
    for doc in docs:
        print(f"  • {doc.id}  type={doc.metadata.get('document_type')}  lang={doc.metadata.get('language')}")

    embedder = _build_embedder()
    backend_name = getattr(embedder, "_backend_name", embedder.__class__.__name__)
    print(f"\nEmbedding backend: {backend_name}")

    store = EmbeddingStore(collection_name="fpt_privacy_policy", embedding_fn=embedder)
    store.add_documents(docs)

    n_stored = store.get_collection_size()
    print(f"EmbeddingStore — {n_stored} chunks stored")

    # ── Retrieval-only section ─────────────────────────────────────────────────
    query = question or (
        "What is the FPT Software Data Protection Policy and who does it apply to?"
    )

    print(f"\n--- Retrieval (top_k={top_k}) ---")
    print(f"Query: {query}")

    results = store.search(query, top_k=top_k)
    for i, r in enumerate(results, start=1):
        src = r["metadata"].get("source", "unknown")
        print(f"\n  [{i}] score={r['score']:.4f}  source={src}")
        print(f"      {_safe_preview(r['content'], 200)}...")

    # ── Metadata-filtered search ───────────────────────────────────────────────
    print(f"\n--- Filtered Search (document_type=privacy_statement, top_k={top_k}) ---")
    filtered = store.search_with_filter(
        query,
        top_k=top_k,
        metadata_filter={"document_type": "privacy_statement"},
    )
    for i, r in enumerate(filtered, start=1):
        print(f"  [{i}] score={r['score']:.4f}  doc_type={r['metadata'].get('document_type')}")
        print(f"      {_safe_preview(r['content'], 200)}...")

    # ── RAG Answer ─────────────────────────────────────────────────────────────
    print(f"\n--- KnowledgeBaseAgent Answer ---")
    print(f"Question: {query}")
    agent = KnowledgeBaseAgent(store=store, llm_fn=demo_llm)
    answer = agent.answer(query, top_k=top_k)
    print(f"\nAnswer:\n{answer}")

    return 0


# ── Generic demo (original lab behaviour) ─────────────────────────────────────

def run_manual_demo(question: str | None = None, sample_files: list[str] | None = None) -> int:
    files = sample_files or SAMPLE_FILES
    query = question or "Summarize the key information from the loaded files."

    print("=== Manual File Test ===")
    print("Accepted file types: .md, .txt")
    print("Input file list:")
    for file_path in files:
        print(f"  - {file_path}")

    docs = load_documents_from_files(files)
    if not docs:
        print("\nNo valid input files were loaded.")
        print("Create files matching the sample paths above, then rerun:")
        print("  python3 main.py")
        return 1

    print(f"\nLoaded {len(docs)} documents")
    for doc in docs:
        print(f"  - {doc.id}: {doc.metadata['source']}")

    embedder = _build_embedder()
    backend_name = getattr(embedder, "_backend_name", embedder.__class__.__name__)
    print(f"\nEmbedding backend: {backend_name}")

    store = EmbeddingStore(collection_name="manual_test_store", embedding_fn=embedder)
    store.add_documents(docs)

    print(f"\nStored {store.get_collection_size()} documents in EmbeddingStore")
    print("\n=== EmbeddingStore Search Test ===")
    print(f"Query: {query}")
    search_results = store.search(query, top_k=3)
    for index, result in enumerate(search_results, start=1):
        src = result["metadata"].get("source", "unknown")
        print(f"{index}. score={result['score']:.3f} source={src}")
        print(f"   content preview: {_safe_preview(result['content'])}...")

    print("\n=== KnowledgeBaseAgent Test ===")
    agent = KnowledgeBaseAgent(store=store, llm_fn=demo_llm)
    print(f"Question: {query}")
    print("Agent answer:")
    print(agent.answer(query, top_k=3))
    return 0


# ── CLI entry point ───────────────────────────────────────────────────────────

def main() -> int:
    args = sys.argv[1:]

    # --privacy flag → run privacy policy RAG
    if "--privacy" in args:
        args = [a for a in args if a != "--privacy"]
        question = " ".join(args).strip() if args else None
        return run_privacy_rag(question=question, top_k=3)

    # --lab flag → run original lab files
    if "--lab" in args:
        args = [a for a in args if a != "--lab"]
        question = " ".join(args).strip() if args else None
        return run_manual_demo(question=question, sample_files=LAB_FILES)

    # Default: run privacy policy RAG
    question = " ".join(args).strip() if args else None
    return run_privacy_rag(question=question, top_k=3)


if __name__ == "__main__":
    raise SystemExit(main())
