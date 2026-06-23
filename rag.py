"""
rag.py — Full Retrieval-Augmented Generation pipeline.

Pipeline:
  Document Text
    → split_text()            # semantic chunking with overlap
    → get_batch_embeddings()  # batch encode all chunks
    → store_chunk()           # upsert into ChromaDB doc_chunks
    → retrieve_document_context()   # cosine similarity retrieval at query time
"""

from __future__ import annotations
import logging
import hashlib
from typing import List, Tuple

from embedding import get_embedding, get_batch_embeddings
from memory_store import store_chunk, retrieve_chunks, get_chunk_count

logger = logging.getLogger(__name__)

# ─── Chunking ─────────────────────────────────────────────────────────────────

def split_text(
    text: str,
    chunk_size: int = 500,
    overlap: int = 80,
) -> List[str]:
    """
    Split `text` into overlapping character-level chunks.

    chunk_size : target characters per chunk
    overlap    : characters shared between consecutive chunks
                 (preserves context at boundaries)
    """
    if not text or not text.strip():
        return []

    text = text.strip()
    chunks: List[str] = []
    start = 0
    step = max(1, chunk_size - overlap)

    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start += step

    return chunks


def _chunk_id(source_name: str, index: int, text: str) -> str:
    """Generate a deterministic, content-based chunk ID."""
    digest = hashlib.md5(text.encode()).hexdigest()[:8]
    return f"doc_{source_name}_{index}_{digest}"


# ─── Storage ──────────────────────────────────────────────────────────────────

def store_document(
    text: str,
    source_name: str = "upload",
    chunk_size: int = 500,
    overlap: int = 80,
) -> Tuple[int, List[str]]:
    """
    Chunk `text`, embed each chunk, and upsert into ChromaDB.

    Returns (num_chunks_stored, list_of_chunk_texts).
    """
    chunks = split_text(text, chunk_size=chunk_size, overlap=overlap)
    if not chunks:
        logger.warning("store_document: no chunks produced from text.")
        return 0, []

    # Batch encode for efficiency
    embeddings = get_batch_embeddings(chunks)

    stored = 0
    for i, (chunk, emb) in enumerate(zip(chunks, embeddings)):
        cid = _chunk_id(source_name, i, chunk)
        if store_chunk(cid, chunk, emb, source_name=source_name):
            stored += 1

    logger.info("Stored %d/%d chunks from '%s'", stored, len(chunks), source_name)
    return stored, chunks


# ─── Retrieval ────────────────────────────────────────────────────────────────

def retrieve_document_context(
    query: str,
    n_results: int = 4,
) -> str:
    """
    Encode `query`, retrieve the top-k most relevant document chunks,
    and return them joined as a context string.
    """
    emb = get_embedding(query)
    if not emb:
        return ""

    chunks = retrieve_chunks(emb, n_results=n_results)
    if not chunks:
        return ""

    return "\n\n---\n\n".join(chunks)


def retrieve_document_chunks_raw(
    query: str,
    n_results: int = 4,
) -> List[str]:
    """Return raw list of chunk strings (for display in UI)."""
    emb = get_embedding(query)
    if not emb:
        return []
    return retrieve_chunks(emb, n_results=n_results)


def document_chunk_count() -> int:
    return get_chunk_count()
