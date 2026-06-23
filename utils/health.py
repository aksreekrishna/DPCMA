"""
utils/health.py — System health probes for the sidebar status panel.

Every branch is wrapped in its own try/except so one failing import
cannot corrupt the returned dict structure.
Returns: Dict[str, {"state": "ok"|"warn"|"err", "msg": str}]
"""

from __future__ import annotations
from typing import Dict


def _safe(state: str, msg: str) -> Dict[str, str]:
    """Always return a clean dict, even if inputs are weird."""
    return {"state": str(state), "msg": str(msg)[:60]}


def check_health() -> Dict[str, Dict[str, str]]:
    results: Dict[str, Dict[str, str]] = {}

    # ── Sentence Transformers / Embeddings ────────────────────────────────────
    try:
        from embedding import embedding_dimension
        dim = embedding_dimension()
        results["Embeddings"] = _safe("ok", f"MiniLM-L6-v2 ({dim}d)")
    except Exception as e:
        results["Embeddings"] = _safe("err", str(e))

    # ── ChromaDB ──────────────────────────────────────────────────────────────
    try:
        from memory_store import get_memory_count, get_chunk_count
        mem  = get_memory_count()
        docs = get_chunk_count()
        results["ChromaDB"] = _safe("ok", f"{mem} memories, {docs} doc chunks")
    except Exception as e:
        results["ChromaDB"] = _safe("err", str(e))

    # ── Python Blockchain ─────────────────────────────────────────────────────
    try:
        from memory_store import get_blockchain_dicts, verify_memory_chain
        blocks      = len(get_blockchain_dicts())
        valid, _rpt = verify_memory_chain()
        state       = "ok" if valid else "warn"
        msg         = f"{blocks} blocks · {'valid ✓' if valid else 'TAMPERED ✗'}"
        results["Blockchain"] = _safe(state, msg)
    except Exception as e:
        results["Blockchain"] = _safe("err", str(e))

    # ── Ollama LLM ────────────────────────────────────────────────────────────
    try:
        from agent import check_ollama_available
        ok, msg = check_ollama_available()
        results["Ollama LLM"] = _safe("ok" if ok else "warn", msg)
    except Exception as e:
        results["Ollama LLM"] = _safe("err", str(e))

    # ── Web Search (duckduckgo-search) ────────────────────────────────────────
    try:
        from agent import check_web_search_available
        ok, msg = check_web_search_available()
        results["Web Search"] = _safe("ok" if ok else "warn", msg)
    except Exception as e:
        results["Web Search"] = _safe("warn", "pip install duckduckgo-search")

    return results
