"""
embedding.py — Sentence embedding generation with singleton model loading.
Uses all-MiniLM-L6-v2 (384-dimensional, fast, high quality for semantic search).
"""

from __future__ import annotations
import logging
from functools import lru_cache
from typing import List

logger = logging.getLogger(__name__)

# Module-level singleton — loaded once, reused across all calls
_model = None


def _get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        logger.info("Loading SentenceTransformer model…")
        _model = SentenceTransformer("all-MiniLM-L6-v2")
        logger.info("Model loaded.")
    return _model


def get_embedding(text: str) -> List[float]:
    """
    Encode `text` into a 384-dimensional normalized embedding vector.
    Returns an empty list if `text` is blank.
    """
    if not text or not text.strip():
        return []

    model = _get_model()
    vector = model.encode(text.strip(), normalize_embeddings=True)
    return vector.tolist()


def get_batch_embeddings(texts: List[str]) -> List[List[float]]:
    """
    Batch-encode a list of strings.  More efficient than calling
    get_embedding() in a loop for large document chunks.
    """
    if not texts:
        return []

    texts = [t.strip() for t in texts if t and t.strip()]
    if not texts:
        return []

    model = _get_model()
    vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return [v.tolist() for v in vectors]


def embedding_dimension() -> int:
    """Return the dimensionality of the loaded model (384 for MiniLM-L6-v2)."""
    return 384
