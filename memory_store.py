"""
memory_store.py — ChromaDB-backed vector memory + blockchain interaction log.

Collections:
  agent_memory   — episodic memories (past Q&A)
  doc_chunks     — document chunk embeddings

All Q&A interactions are also written to the blockchain ledger.
"""

from __future__ import annotations
import logging
from typing import List, Dict, Any, Optional, Tuple

import chromadb
from chromadb.config import Settings

from blockchain import Blockchain

logger = logging.getLogger(__name__)

# ─── ChromaDB Setup ───────────────────────────────────────────────────────────

_client: Optional[chromadb.PersistentClient] = None
_episodic: Optional[chromadb.Collection] = None
_doc_chunks: Optional[chromadb.Collection] = None


def _get_client() -> chromadb.PersistentClient:
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(
            path="./data",
            settings=Settings(anonymized_telemetry=False),
        )
    return _client


def _get_episodic() -> chromadb.Collection:
    global _episodic
    if _episodic is None:
        _episodic = _get_client().get_or_create_collection(
            name="agent_memory",
            metadata={"hnsw:space": "cosine"},
        )
    return _episodic


def _get_doc_chunks() -> chromadb.Collection:
    global _doc_chunks
    if _doc_chunks is None:
        _doc_chunks = _get_client().get_or_create_collection(
            name="doc_chunks",
            metadata={"hnsw:space": "cosine"},
        )
    return _doc_chunks


# ─── Blockchain Setup ─────────────────────────────────────────────────────────

_bc: Optional[Blockchain] = None


def _get_bc() -> Blockchain:
    global _bc
    if _bc is None:
        _bc = Blockchain()
    return _bc


# ─── Episodic Memory ──────────────────────────────────────────────────────────

def store_memory(
    memory_id: str,
    text: str,
    embedding: List[float],
    metadata: Optional[Dict[str, str]] = None,
) -> bool:
    """Store a single episodic memory in ChromaDB."""
    if not embedding:
        logger.warning("Empty embedding — skipping store_memory.")
        return False

    meta = {"source": "episodic", "type": "interaction", **(metadata or {})}
    try:
        col = _get_episodic()
        # Upsert so re-runs don't throw duplicate errors
        col.upsert(
            ids=[memory_id],
            documents=[text],
            embeddings=[embedding],
            metadatas=[meta],
        )
        return True
    except Exception as e:
        logger.error("store_memory error: %s", e)
        return False


def retrieve_memory(
    embedding: List[float],
    n_results: int = 5,
) -> List[str]:
    """Return top-k episodic memory texts most similar to the query embedding."""
    if not embedding:
        return []
    try:
        result = _get_episodic().query(
            query_embeddings=[embedding],
            n_results=min(n_results, get_memory_count() or 1),
            include=["documents", "distances"],
        )
        docs = result.get("documents", [[]])[0]
        return [d for d in docs if d]
    except Exception as e:
        logger.error("retrieve_memory error: %s", e)
        return []


def get_memory_count() -> int:
    try:
        return _get_episodic().count()
    except Exception:
        return 0


# ─── Document Chunks ─────────────────────────────────────────────────────────

def store_chunk(
    chunk_id: str,
    text: str,
    embedding: List[float],
    source_name: str = "upload",
) -> bool:
    """Store a document chunk in the doc_chunks collection."""
    if not embedding:
        return False
    try:
        _get_doc_chunks().upsert(
            ids=[chunk_id],
            documents=[text],
            embeddings=[embedding],
            metadatas=[{"source": source_name, "type": "doc_chunk"}],
        )
        return True
    except Exception as e:
        logger.error("store_chunk error: %s", e)
        return False


def retrieve_chunks(
    embedding: List[float],
    n_results: int = 5,
) -> List[str]:
    """Return top-k document chunk texts most similar to the query embedding."""
    if not embedding:
        return []
    try:
        count = _get_doc_chunks().count()
        if count == 0:
            return []
        result = _get_doc_chunks().query(
            query_embeddings=[embedding],
            n_results=min(n_results, count),
            include=["documents", "distances"],
        )
        docs = result.get("documents", [[]])[0]
        return [d for d in docs if d]
    except Exception as e:
        logger.error("retrieve_chunks error: %s", e)
        return []


def get_chunk_count() -> int:
    try:
        return _get_doc_chunks().count()
    except Exception:
        return 0


def clear_doc_chunks():
    """Remove all document chunks (useful when re-uploading a document)."""
    try:
        client = _get_client()
        client.delete_collection("doc_chunks")
        global _doc_chunks
        _doc_chunks = None
    except Exception as e:
        logger.error("clear_doc_chunks error: %s", e)


# ─── Blockchain Wrapper ───────────────────────────────────────────────────────

def store_interaction(query: str, response: str):
    """Append a Q&A pair to the blockchain ledger."""
    try:
        _get_bc().add_block(query=query, response=response)
    except Exception as e:
        logger.error("store_interaction (blockchain) error: %s", e)


def verify_memory_chain() -> Tuple[bool, List[Dict[str, Any]]]:
    """Verify the blockchain's integrity. Returns (is_valid, report)."""
    return _get_bc().verify_chain()


def get_blockchain_dicts() -> List[Dict[str, Any]]:
    return _get_bc().as_dicts


def get_blockchain() -> "Blockchain":
    return _get_bc()
