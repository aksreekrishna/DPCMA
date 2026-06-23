"""
storage_comparison.py — Storage benchmarking and performance metrics.

Measures and compares:
  - ChromaDB (vector store)
  - JSON Blockchain ledger
  - Retrieval timing
  - Write timing
  - Integrity scoring
"""

from __future__ import annotations
import os
import json
import time
import logging
from typing import Dict, Any, List

logger = logging.getLogger(__name__)


# ─── Size Utilities ──────────────────────────────────────────────────────────

def _dir_size_bytes(path: str) -> int:
    total = 0
    if not os.path.exists(path):
        return 0
    for root, _, files in os.walk(path):
        for fname in files:
            try:
                total += os.path.getsize(os.path.join(root, fname))
            except OSError:
                pass
    return total


def _file_size_bytes(path: str) -> int:
    if os.path.exists(path):
        return os.path.getsize(path)
    return 0


def _to_kb(b: int) -> float:
    return round(b / 1024, 3)


# ─── Benchmark Runners ───────────────────────────────────────────────────────

def benchmark_write_speed(n_samples: int = 20) -> Dict[str, float]:
    """
    Measure average write time for:
      - JSON append (simulates traditional storage)
      - Blockchain block addition (SHA-256 + JSON persist)
      - ChromaDB upsert
    Returns times in milliseconds.
    """
    from embedding import get_embedding
    from memory_store import store_chunk
    from blockchain import Blockchain

    # ── JSON write ──
    tmp_file = "_bench_tmp.json"
    records: list = []
    json_times = []
    for i in range(n_samples):
        t0 = time.perf_counter()
        records.append({"id": i, "query": f"q{i}", "response": f"r{i}"})
        with open(tmp_file, "w") as f:
            json.dump(records, f)
        json_times.append((time.perf_counter() - t0) * 1000)
    if os.path.exists(tmp_file):
        os.remove(tmp_file)

    # ── Blockchain write ──
    bc_tmp = "_bench_bc.json"
    bc = Blockchain(ledger_file=bc_tmp)
    bc_times = []
    for i in range(n_samples):
        t0 = time.perf_counter()
        bc.add_block(f"benchmark query {i}", f"benchmark response {i}")
        bc_times.append((time.perf_counter() - t0) * 1000)
    if os.path.exists(bc_tmp):
        os.remove(bc_tmp)

    # ── ChromaDB write ──
    import chromadb
    from chromadb.config import Settings
    tmp_db = chromadb.EphemeralClient()
    col = tmp_db.create_collection("bench")
    chroma_times = []
    dummy_emb = [0.0] * 384
    for i in range(n_samples):
        t0 = time.perf_counter()
        col.upsert(ids=[f"b{i}"], documents=[f"bench doc {i}"], embeddings=[dummy_emb])
        chroma_times.append((time.perf_counter() - t0) * 1000)

    return {
        "json_avg_ms":       round(sum(json_times) / n_samples, 3),
        "blockchain_avg_ms": round(sum(bc_times) / n_samples, 3),
        "chromadb_avg_ms":   round(sum(chroma_times) / n_samples, 3),
        "n_samples":         n_samples,
    }


def benchmark_retrieval_speed(n_queries: int = 10) -> Dict[str, float]:
    """
    Measure average retrieval time from ChromaDB vs linear JSON scan.
    Returns times in milliseconds.
    """
    import chromadb
    import json, random

    # Build a small in-memory ChromaDB
    tmp_db = chromadb.EphemeralClient()
    col = tmp_db.create_collection("bench_ret")
    dummy_emb = [[random.random() for _ in range(384)] for _ in range(50)]
    texts = [f"document chunk number {i}" for i in range(50)]
    col.add(ids=[f"r{i}" for i in range(50)], documents=texts, embeddings=dummy_emb)

    # Build a JSON "database"
    json_records = [{"id": i, "text": t} for i, t in enumerate(texts)]

    # ChromaDB query times
    chroma_times = []
    for i in range(n_queries):
        qe = dummy_emb[i]
        t0 = time.perf_counter()
        col.query(query_embeddings=[qe], n_results=5)
        chroma_times.append((time.perf_counter() - t0) * 1000)

    # JSON scan times (brute force)
    json_times = []
    for i in range(n_queries):
        query_word = f"chunk {i}"
        t0 = time.perf_counter()
        _ = [r for r in json_records if query_word in r["text"]]
        json_times.append((time.perf_counter() - t0) * 1000)

    return {
        "chromadb_query_avg_ms": round(sum(chroma_times) / n_queries, 3),
        "json_scan_avg_ms":      round(sum(json_times) / n_queries, 3),
        "n_queries":             n_queries,
    }


# ─── Storage Size Snapshot ────────────────────────────────────────────────────

def compare_storage() -> Dict[str, Any]:
    """
    Return a snapshot of current storage sizes (KB).
    """
    chroma_bytes    = _dir_size_bytes("./data")
    bc_bytes        = _file_size_bytes("blockchain_ledger.json")

    return {
        "memory_storage_kb":     _to_kb(chroma_bytes),
        "blockchain_storage_kb": _to_kb(bc_bytes),
        "total_storage_kb":      _to_kb(chroma_bytes + bc_bytes),
        "chroma_bytes":          chroma_bytes,
        "blockchain_bytes":      bc_bytes,
    }


# ─── Integrity Score ─────────────────────────────────────────────────────────

def compute_integrity_score() -> Dict[str, Any]:
    """
    Run verify_chain() and compute an integrity percentage score.
    """
    from memory_store import verify_memory_chain
    is_valid, report = verify_memory_chain()

    total = len(report)
    issues = sum(1 for r in report if not r["hash_ok"] or not r["link_ok"])
    score = round((1 - issues / max(total, 1)) * 100, 1)

    return {
        "is_valid":    is_valid,
        "score_pct":   score,
        "total_blocks": total,
        "tampered_blocks": issues,
        "report":      report,
    }


# ─── Full Benchmark Suite ─────────────────────────────────────────────────────

def run_full_benchmark() -> Dict[str, Any]:
    """Run all benchmarks and return aggregated results."""
    sizes    = compare_storage()
    write    = benchmark_write_speed(n_samples=15)
    retrieval = benchmark_retrieval_speed(n_queries=10)
    integrity = compute_integrity_score()

    return {
        "storage": sizes,
        "write":   write,
        "retrieval": retrieval,
        "integrity": integrity,
    }
