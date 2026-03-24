import logging
from pathlib import Path

import chromadb

from app.config import settings

logger = logging.getLogger(__name__)

_collection: chromadb.Collection | None = None


def get_collection() -> chromadb.Collection:
    global _collection
    if _collection is None:
        client = chromadb.PersistentClient(
            path=str(settings.knowledge_base_dir / "chroma_db")
        )
        _collection = client.get_or_create_collection(
            name="safety_standards",
            metadata={"hnsw:space": "cosine"},
        )
    return _collection


def ingest_standards_document(file_path: Path, source_name: str) -> int:
    collection = get_collection()
    text = file_path.read_text(encoding="utf-8")

    chunks = _chunk_text(text, chunk_size=1000, overlap=200)
    if not chunks:
        return 0

    ids = [f"{source_name}_{i}" for i in range(len(chunks))]
    metadatas = [{"source": source_name, "chunk_index": i} for i in range(len(chunks))]

    collection.upsert(documents=chunks, ids=ids, metadatas=metadatas)
    logger.info("Ingested %d chunks from %s", len(chunks), source_name)
    return len(chunks)


def query_standards(query: str, *, n_results: int = 5) -> list[dict]:
    collection = get_collection()

    if collection.count() == 0:
        return []

    results = collection.query(query_texts=[query], n_results=n_results)

    matched = []
    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    for doc, meta, dist in zip(documents, metadatas, distances):
        matched.append({
            "content": doc,
            "source": meta.get("source", "unknown"),
            "relevance_score": round(1.0 - dist, 4),
        })

    return matched


def _chunk_text(text: str, chunk_size: int = 1000, overlap: int = 200) -> list[str]:
    if not text.strip():
        return []

    paragraphs = text.split("\n\n")
    chunks: list[str] = []
    current_chunk = ""

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        if len(current_chunk) + len(para) + 2 > chunk_size and current_chunk:
            chunks.append(current_chunk.strip())
            overlap_text = current_chunk[-overlap:] if len(current_chunk) > overlap else ""
            current_chunk = overlap_text + "\n\n" + para
        else:
            current_chunk = current_chunk + "\n\n" + para if current_chunk else para

    if current_chunk.strip():
        chunks.append(current_chunk.strip())

    return chunks
