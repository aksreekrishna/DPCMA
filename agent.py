"""
agent.py — LLM reasoning layer using Ollama (Llama 3.2).

Modes
-----
1. RAG mode        : query + doc_context + memory_context → LLM
2. Web search mode : query → DuckDuckGo search → results injected as context → LLM
3. General mode    : query + memory_context only (no doc, no web) → LLM

The caller decides the mode; this module handles the prompt assembly and LLM call.
Web search is done via the `duckduckgo_search` package (pure Python, no API key).
"""

from __future__ import annotations
import logging
import time
from typing import Optional, List, Dict, Any

logger = logging.getLogger(__name__)

MODEL = "llama3.2:1b"

# ─── Prompt templates ────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are DPCMA, a Decentralized Persistent Cognitive Memory Agent.

You are backed by:
- A ChromaDB semantic vector store for long-term episodic memory
- A RAG pipeline that retrieves relevant document chunks
- A blockchain ledger that records every interaction immutably
- A live web search capability for real-time general knowledge

Rules:
- Prefer provided context (documents, web results, memory) over your training data.
- Ground answers in the supplied context and mention the source type briefly.
- If no context is relevant, answer from your training knowledge and say so.
- Never fabricate facts. Be concise but complete."""


def _build_prompt(
    query: str,
    doc_context: str = "",
    memory_context: str = "",
    web_context: str = "",
) -> str:
    sections: List[str] = []

    if doc_context.strip():
        sections.append(
            f"=== DOCUMENT CONTEXT (RAG retrieval) ===\n{doc_context.strip()}"
        )
    if web_context.strip():
        sections.append(
            f"=== WEB SEARCH RESULTS (live) ===\n{web_context.strip()}"
        )
    if memory_context.strip():
        sections.append(
            f"=== EPISODIC MEMORY (past interactions) ===\n{memory_context.strip()}"
        )

    context_block = (
        "\n\n".join(sections) if sections
        else "(No external context — answering from training knowledge)"
    )

    return (
        f"{SYSTEM_PROMPT}\n\n"
        f"{context_block}\n\n"
        f"=== USER QUESTION ===\n{query.strip()}\n\n"
        f"=== YOUR RESPONSE ==="
    )


# ─── Web Search ──────────────────────────────────────────────────────────────

def web_search(query: str, max_results: int = 5) -> List[Dict[str, str]]:
    """
    Search DuckDuckGo and return a list of {title, url, snippet} dicts.
    Requires: pip install duckduckgo-search
    Falls back to empty list if package missing or network error.
    """
    try:
        from duckduckgo_search import DDGS
        results = []
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                results.append({
                    "title":   r.get("title", ""),
                    "url":     r.get("href", ""),
                    "snippet": r.get("body", ""),
                })
        return results
    except ImportError:
        logger.warning("duckduckgo_search not installed. Run: pip install duckduckgo-search")
        return []
    except Exception as e:
        logger.warning("Web search error: %s", e)
        return []


def format_web_results(results: List[Dict[str, str]]) -> str:
    """Convert web search hits into a readable context block."""
    if not results:
        return ""
    lines = []
    for i, r in enumerate(results, 1):
        lines.append(
            f"[{i}] {r['title']}\n"
            f"    URL: {r['url']}\n"
            f"    {r['snippet']}"
        )
    return "\n\n".join(lines)


# ─── LLM call ────────────────────────────────────────────────────────────────

def ask_llm(
    query: str,
    doc_context: str = "",
    memory_context: str = "",
    web_context: str = "",
    model: str = MODEL,
) -> str:
    """
    Call Ollama with the assembled prompt.
    Returns the response string.
    """
    try:
        import ollama

        full_prompt = _build_prompt(
            query=query,
            doc_context=doc_context,
            memory_context=memory_context,
            web_context=web_context,
        )

        response = ollama.chat(
            model=model,
            messages=[{"role": "user", "content": full_prompt}],
            options={"temperature": 0.3, "num_predict": 800},
        )
        return response["message"]["content"].strip()

    except Exception as e:
        logger.error("LLM error: %s", e)
        return (
            f" LLM Error: {e}\n\n"
            f"Make sure Ollama is running and `{model}` is pulled:\n"
            f"  ollama pull {model}"
        )


# ─── High-level pipeline functions ────────────────────────────────────────────

def ask_with_web_search(
    query: str,
    memory_context: str = "",
    model: str = MODEL,
    max_web_results: int = 5,
) -> Dict[str, Any]:
    """
    Full web-search pipeline:
      1. DuckDuckGo search
      2. Format results as context
      3. LLM call
      4. Return response + metadata

    Returns dict with keys:
      response, web_results, web_context, response_time_ms, token_estimate
    """
    t0 = time.perf_counter()

    web_results = web_search(query, max_results=max_web_results)
    web_context = format_web_results(web_results)

    response = ask_llm(
        query=query,
        memory_context=memory_context,
        web_context=web_context,
        model=model,
    )

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

    return {
        "response":         response,
        "web_results":      web_results,
        "web_context":      web_context,
        "response_time_ms": elapsed_ms,
        "token_estimate":   len(response.split()),
        "mode":             "web_search",
    }


def ask_with_rag(
    query: str,
    doc_context: str = "",
    memory_context: str = "",
    model: str = MODEL,
) -> Dict[str, Any]:
    """
    RAG pipeline wrapper that also measures timing.
    Returns dict with keys:
      response, response_time_ms, token_estimate, mode
    """
    t0 = time.perf_counter()

    response = ask_llm(
        query=query,
        doc_context=doc_context,
        memory_context=memory_context,
        model=model,
    )

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

    return {
        "response":         response,
        "response_time_ms": elapsed_ms,
        "token_estimate":   len(response.split()),
        "mode":             "rag" if doc_context else "general",
    }


# ─── Health check ─────────────────────────────────────────────────────────────

def check_ollama_available(model: str = MODEL) -> tuple[bool, str]:
    try:
        import ollama
        models = ollama.list()
        available = [m["model"] for m in models.get("models", [])]
        if any(model in m for m in available):
            return True, f"Model '{model}' is ready"
        return False, f"Model '{model}' not found. Run: ollama pull {model}"
    except Exception as e:
        return False, f"Ollama unreachable: {e}"


def check_web_search_available() -> tuple[bool, str]:
    try:
        from duckduckgo_search import DDGS  # noqa: F401
        return True, "duckduckgo-search installed"
    except ImportError:
        return False, "Run: pip install duckduckgo-search"
