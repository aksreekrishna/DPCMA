"""
tests/test_suite.py — Full DPCMA test suite.

Run with: pytest tests/test_suite.py -v
"""

import pytest
import hashlib
import json
import os
import sys

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


# ─── Embedding Tests ──────────────────────────────────────────────────────────

class TestEmbedding:
    def test_returns_list(self):
        from embedding import get_embedding
        emb = get_embedding("Hello world")
        assert isinstance(emb, list)

    def test_correct_dimension(self):
        from embedding import get_embedding
        emb = get_embedding("What is artificial intelligence?")
        assert len(emb) == 384

    def test_normalized(self):
        import math
        from embedding import get_embedding
        emb = get_embedding("Test sentence for normalization")
        magnitude = math.sqrt(sum(x**2 for x in emb))
        assert abs(magnitude - 1.0) < 1e-4

    def test_empty_input_returns_empty(self):
        from embedding import get_embedding
        assert get_embedding("") == []
        assert get_embedding("   ") == []

    def test_batch_embeddings(self):
        from embedding import get_batch_embeddings
        texts = ["First text", "Second text", "Third text"]
        embeddings = get_batch_embeddings(texts)
        assert len(embeddings) == 3
        assert all(len(e) == 384 for e in embeddings)

    def test_different_texts_different_embeddings(self):
        from embedding import get_embedding
        e1 = get_embedding("blockchain technology")
        e2 = get_embedding("cooking recipes")
        assert e1 != e2


# ─── Blockchain Tests ─────────────────────────────────────────────────────────

class TestBlockchain:
    def setup_method(self, method):
        """Use a temp ledger file for each test."""
        self.ledger_file = "_test_ledger.json"
        # Remove if exists
        if os.path.exists(self.ledger_file):
            os.remove(self.ledger_file)

        from blockchain import Blockchain
        self.bc = Blockchain(ledger_file=self.ledger_file)

    def teardown_method(self, method):
        if os.path.exists(self.ledger_file):
            os.remove(self.ledger_file)

    def test_genesis_block_created(self):
        assert len(self.bc.chain) == 1
        assert self.bc.chain[0].query == "GENESIS"

    def test_add_block_increases_length(self):
        self.bc.add_block("What is AI?", "AI is …")
        assert len(self.bc.chain) == 2

    def test_block_links_correctly(self):
        self.bc.add_block("Q1", "A1")
        self.bc.add_block("Q2", "A2")
        assert self.bc.chain[1].previous_hash == self.bc.chain[0].hash
        assert self.bc.chain[2].previous_hash == self.bc.chain[1].hash

    def test_hash_is_sha256(self):
        block = self.bc.chain[0]
        assert len(block.hash) == 64    # SHA-256 hex = 64 chars
        assert all(c in "0123456789abcdef" for c in block.hash)

    def test_verify_chain_valid(self):
        self.bc.add_block("Q1", "A1")
        self.bc.add_block("Q2", "A2")
        valid, report = self.bc.verify_chain()
        assert valid is True
        assert all(r["hash_ok"] and r["link_ok"] for r in report)

    def test_verify_chain_detects_tamper(self):
        self.bc.add_block("Q1", "A1")
        self.bc.add_block("Q2", "A2")
        # Manually tamper (without updating hash)
        self.bc.chain[1].response = "HACKED"
        valid, report = self.bc.verify_chain()
        assert valid is False
        assert any(not r["hash_ok"] for r in report)

    def test_simulate_tamper(self):
        self.bc.add_block("Q1", "A1")
        msg = self.bc.simulate_tamper(block_index=1, field="response", new_value="TAMPERED")
        assert "TAMPERED" in msg
        valid, _ = self.bc.verify_chain()
        assert valid is False

    def test_persistence(self):
        self.bc.add_block("persistent Q", "persistent A")
        # Re-load from file
        from blockchain import Blockchain
        bc2 = Blockchain(ledger_file=self.ledger_file)
        assert len(bc2.chain) == 2
        assert bc2.chain[1].query == "persistent Q"

    def test_restore_from_backup(self):
        self.bc.add_block("Q1", "A1")
        backup = [b.to_dict() for b in self.bc.chain]
        self.bc.simulate_tamper(1)
        self.bc.restore_from_backup(backup)
        valid, _ = self.bc.verify_chain()
        assert valid is True


# ─── Document Parser Tests ────────────────────────────────────────────────────

class TestDocumentParser:
    def test_read_txt(self):
        from document_parser import read_txt
        import io
        content = b"Hello, this is a test document."
        result = read_txt(io.BytesIO(content))
        assert "Hello" in result

    def test_word_count(self):
        from document_parser import word_count
        assert word_count("Hello world") == 2
        assert word_count("") == 0

    def test_char_count(self):
        from document_parser import char_count
        assert char_count("Hello") == 5
        assert char_count("") == 0


# ─── RAG Pipeline Tests ───────────────────────────────────────────────────────

class TestRAG:
    def test_split_text_basic(self):
        from rag import split_text
        text = "A" * 1500
        chunks = split_text(text, chunk_size=500, overlap=80)
        assert len(chunks) > 0
        assert all(len(c) <= 500 for c in chunks)

    def test_split_text_overlap(self):
        from rag import split_text
        text = "Hello world. " * 100
        chunks = split_text(text, chunk_size=50, overlap=10)
        # With overlap, consecutive chunks should share some content
        assert len(chunks) > 1

    def test_split_text_empty(self):
        from rag import split_text
        assert split_text("") == []
        assert split_text("   ") == []

    def test_store_and_retrieve_document(self):
        from rag import store_document, retrieve_document_chunks_raw
        from memory_store import clear_doc_chunks

        clear_doc_chunks()
        text = "The Turing Test evaluates machine intelligence. It was proposed by Alan Turing in 1950."
        n_stored, chunks = store_document(text, source_name="test_doc")
        assert n_stored > 0

        results = retrieve_document_chunks_raw("What is the Turing Test?", n_results=3)
        assert len(results) > 0
        combined = " ".join(results)
        assert "Turing" in combined


# ─── Storage Comparison Tests ─────────────────────────────────────────────────

class TestStorageComparison:
    def test_compare_storage_returns_dict(self):
        from storage_comparison import compare_storage
        result = compare_storage()
        assert "memory_storage_kb" in result
        assert "blockchain_storage_kb" in result
        assert isinstance(result["memory_storage_kb"], float)

    def test_benchmark_write_speed(self):
        from storage_comparison import benchmark_write_speed
        result = benchmark_write_speed(n_samples=5)
        assert "json_avg_ms" in result
        assert "blockchain_avg_ms" in result
        assert "chromadb_avg_ms" in result
        assert all(v >= 0 for v in [
            result["json_avg_ms"],
            result["blockchain_avg_ms"],
            result["chromadb_avg_ms"],
        ])

    def test_benchmark_retrieval_speed(self):
        from storage_comparison import benchmark_retrieval_speed
        result = benchmark_retrieval_speed(n_queries=5)
        assert "chromadb_query_avg_ms" in result
        assert "json_scan_avg_ms" in result

    def test_integrity_score(self):
        from storage_comparison import compute_integrity_score
        result = compute_integrity_score()
        assert "is_valid" in result
        assert "score_pct" in result
        assert 0.0 <= result["score_pct"] <= 100.0


# ─── Integration Test ─────────────────────────────────────────────────────────

class TestIntegration:
    """End-to-end: document upload → RAG retrieval → blockchain storage."""

    def test_full_pipeline_no_llm(self):
        """
        Tests everything except the LLM call (avoids Ollama dependency in CI).
        """
        from rag import store_document, retrieve_document_context
        from memory_store import store_interaction, verify_memory_chain, clear_doc_chunks
        from embedding import get_embedding
        from memory_store import store_memory

        clear_doc_chunks()

        # 1. Index a document
        doc_text = ("Neural networks are inspired by the biological neural networks "
                    "that constitute animal brains. Deep learning uses multiple layers.")
        n_stored, _ = store_document(doc_text, source_name="integration_test")
        assert n_stored > 0

        # 2. Retrieve context for a query
        context = retrieve_document_context("What are neural networks?")
        assert "neural" in context.lower() or "network" in context.lower()

        # 3. Store interaction in blockchain
        store_interaction("What are neural networks?", "They are inspired by brains.")

        # 4. Verify chain
        valid, _ = verify_memory_chain()
        assert valid is True

        # 5. Store episodic memory
        mem_text = "User: What are neural networks?\nAgent: They are inspired by brains."
        emb = get_embedding(mem_text)
        ok = store_memory("integration_001", mem_text, emb)
        assert ok is True
