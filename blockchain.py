"""
blockchain.py — Python-native SHA-256 blockchain ledger.

Each block stores:
  - index
  - timestamp
  - query
  - response
  - previous_hash
  - hash  (SHA-256 of all above fields)

The chain is persisted as blockchain_ledger.json so it survives restarts.
"""

from __future__ import annotations
import hashlib
import json
import os
import copy
from datetime import datetime, timezone
from typing import List, Dict, Any

LEDGER_FILE = "blockchain_ledger.json"


class Block:
    """A single immutable memory record in the chain."""

    def __init__(
        self,
        index: int,
        query: str,
        response: str,
        previous_hash: str,
        timestamp: str | None = None,
    ):
        self.index = index
        self.timestamp = timestamp or datetime.now(timezone.utc).isoformat()
        self.query = query
        self.response = response
        self.previous_hash = previous_hash
        self.hash = self._compute_hash()

    # ── Hashing ─────────────────────────────────────────────────────────────

    def _payload(self) -> dict:
        """Return the fields that are included in the hash computation."""
        return {
            "index": self.index,
            "timestamp": self.timestamp,
            "query": self.query,
            "response": self.response,
            "previous_hash": self.previous_hash,
        }

    def _compute_hash(self) -> str:
        raw = json.dumps(self._payload(), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    # ── Serialisation ────────────────────────────────────────────────────────

    def to_dict(self) -> Dict[str, Any]:
        return {**self._payload(), "hash": self.hash}

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Block":
        block = cls.__new__(cls)
        block.index = d["index"]
        block.timestamp = d["timestamp"]
        block.query = d["query"]
        block.response = d["response"]
        block.previous_hash = d["previous_hash"]
        block.hash = d["hash"]
        return block


class Blockchain:
    """
    Append-only linked list of Blocks persisted to a JSON file.

    Usage:
        bc = Blockchain()
        bc.add_block("What is AI?", "Artificial Intelligence is …")
        valid, report = bc.verify_chain()
    """

    GENESIS_QUERY = "GENESIS"
    GENESIS_RESPONSE = "GENESIS"
    GENESIS_PREV_HASH = "0" * 64

    def __init__(self, ledger_file: str = LEDGER_FILE):
        self._file = ledger_file
        self.chain: List[Block] = self._load()

        if not self.chain:
            self._add_genesis()

    # ── Internal helpers ─────────────────────────────────────────────────────

    def _add_genesis(self):
        genesis = Block(
            index=0,
            query=self.GENESIS_QUERY,
            response=self.GENESIS_RESPONSE,
            previous_hash=self.GENESIS_PREV_HASH,
            timestamp="2024-01-01T00:00:00+00:00",
        )
        self.chain.append(genesis)
        self._save()

    def _save(self):
        with open(self._file, "w", encoding="utf-8") as f:
            json.dump([b.to_dict() for b in self.chain], f, indent=2, ensure_ascii=False)

    def _load(self) -> List[Block]:
        if not os.path.exists(self._file):
            return []
        try:
            with open(self._file, "r", encoding="utf-8") as f:
                raw = json.load(f)
            return [Block.from_dict(d) for d in raw]
        except (json.JSONDecodeError, KeyError):
            return []

    # ── Public API ───────────────────────────────────────────────────────────

    def add_block(self, query: str, response: str) -> Block:
        """Append a new interaction block and persist the chain."""
        prev = self.chain[-1]
        block = Block(
            index=len(self.chain),
            query=query,
            response=response,
            previous_hash=prev.hash,
        )
        self.chain.append(block)
        self._save()
        return block

    def verify_chain(self) -> tuple[bool, List[Dict[str, Any]]]:
        """
        Walk the chain and verify:
          1. Each block's stored hash matches a fresh computation.
          2. Each block's previous_hash matches the prior block's hash.

        Returns (is_valid, report_list).
        """
        report = []
        is_valid = True

        for i, block in enumerate(self.chain):
            entry: Dict[str, Any] = {
                "index": block.index,
                "timestamp": block.timestamp,
                "query": block.query[:60] + ("…" if len(block.query) > 60 else ""),
                "hash_ok": True,
                "link_ok": True,
                "issue": "",
            }

            # 1 — Recompute hash
            recomputed = block._compute_hash()
            if recomputed != block.hash:
                entry["hash_ok"] = False
                entry["issue"] = f"Hash mismatch (block {i} was tampered)"
                is_valid = False

            # 2 — Link verification (skip genesis)
            if i > 0:
                prev_hash = self.chain[i - 1].hash
                if block.previous_hash != prev_hash:
                    entry["link_ok"] = False
                    entry["issue"] += f" | prev_hash mismatch at block {i}"
                    is_valid = False

            report.append(entry)

        return is_valid, report

    def simulate_tamper(self, block_index: int = 1, field: str = "response", new_value: str = "TAMPERED DATA") -> str:
        """
        Directly mutate a block's field (without updating its hash),
        simulating an attacker's edit.  Persists the corrupt chain so
        verify_chain() can catch it.

        Returns a description of what was changed.
        """
        if block_index <= 0 or block_index >= len(self.chain):
            return f"Cannot tamper genesis or out-of-range block (valid: 1–{len(self.chain)-1})"

        target = self.chain[block_index]
        original = getattr(target, field, None)
        if original is None:
            return f"Field '{field}' does not exist on Block."

        setattr(target, field, new_value)
        # Deliberately NOT recomputing hash — this is what makes it detectable
        self._save()

        return (
            f"Block {block_index} field '{field}' changed from "
            f"'{str(original)[:40]}' → '{new_value}'"
        )

    def restore_from_backup(self, backup: List[Dict[str, Any]]):
        """Restore chain from a pre-tamper snapshot (for demo reset)."""
        self.chain = [Block.from_dict(d) for d in backup]
        self._save()

    @property
    def as_dicts(self) -> List[Dict[str, Any]]:
        return [b.to_dict() for b in self.chain]

    def __len__(self) -> int:
        return len(self.chain)
