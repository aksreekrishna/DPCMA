"""
web3_bridge.py — Python integration with the CognitiveMemoryLedger Solidity contract.

Usage:
  1. Deploy the contract via Hardhat (see blockchain/scripts/deploy.js)
  2. Set environment variables:
       DPCMA_CONTRACT_ADDRESS=0x...
       WEB3_PROVIDER_URI=http://127.0.0.1:7545
  3. Use SolidityBridge in your Python code:
       bridge = SolidityBridge()
       bridge.store_memory("What is AI?", "Artificial Intelligence…")
       valid, fail_idx = bridge.verify_chain()
"""

from __future__ import annotations
import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Defaults — override with environment variables
DEFAULT_RPC   = "http://127.0.0.1:7545"     # Ganache default
DEPLOY_FILE   = Path(__file__).parent / "deployment.json"


class SolidityBridge:
    """
    High-level interface to the CognitiveMemoryLedger Solidity contract.
    Falls back gracefully when Web3 / Ganache is not available.
    """

    def __init__(
        self,
        rpc_uri:          Optional[str] = None,
        contract_address: Optional[str] = None,
        deployer_index:   int = 0,
    ):
        self._rpc_uri     = rpc_uri or os.getenv("WEB3_PROVIDER_URI", DEFAULT_RPC)
        self._addr_override = contract_address or os.getenv("DPCMA_CONTRACT_ADDRESS")
        self._deployer_idx = deployer_index
        self._w3          = None
        self._contract    = None
        self._account     = None
        self._connected   = False

        self._try_connect()

    # ── Connection ────────────────────────────────────────────────────────────

    def _load_deployment(self) -> Optional[Dict[str, Any]]:
        """Load ABI + address from the deployment.json file produced by Hardhat."""
        if not DEPLOY_FILE.exists():
            logger.warning("deployment.json not found at %s", DEPLOY_FILE)
            return None
        with open(DEPLOY_FILE) as f:
            return json.load(f)

    def _try_connect(self):
        """Attempt to connect to the EVM node and bind the contract. Fails silently."""
        try:
            from web3 import Web3

            self._w3 = Web3(Web3.HTTPProvider(self._rpc_uri))
            if not self._w3.is_connected():
                logger.warning("Web3: cannot reach %s", self._rpc_uri)
                return

            # Load ABI + address
            deploy = self._load_deployment()
            if not deploy:
                logger.warning("Web3: no deployment.json — contract unavailable")
                return

            addr = self._addr_override or deploy.get("contractAddress")
            abi  = deploy.get("abi")

            if not addr or not abi:
                logger.warning("Web3: missing contract address or ABI")
                return

            self._contract = self._w3.eth.contract(
                address=Web3.to_checksum_address(addr),
                abi=abi,
            )
            accounts = self._w3.eth.accounts
            if not accounts:
                logger.warning("Web3: no accounts available in node")
                return

            self._account   = accounts[self._deployer_idx]
            self._connected = True
            logger.info("Web3 connected: %s | contract: %s", self._rpc_uri, addr)

        except ImportError:
            logger.warning("web3 package not installed — on-chain storage disabled")
        except Exception as e:
            logger.warning("Web3 connection error: %s", e)

    @property
    def is_connected(self) -> bool:
        return self._connected

    # ── Write ─────────────────────────────────────────────────────────────────

    def store_memory(
        self,
        query: str,
        response: str,
        gas_limit: int = 500_000,
    ) -> Optional[str]:
        """
        Call `storeMemory(query, response)` on the contract.
        Returns the transaction hash hex string, or None on failure.
        """
        if not self._connected:
            logger.debug("Web3 not connected — skipping on-chain store")
            return None
        try:
            tx_hash = self._contract.functions.storeMemory(
                query, response
            ).transact({
                "from":  self._account,
                "gas":   gas_limit,
            })
            receipt = self._w3.eth.wait_for_transaction_receipt(tx_hash)
            logger.info("storeMemory tx: %s | status: %s", tx_hash.hex(), receipt.status)
            return tx_hash.hex()
        except Exception as e:
            logger.error("storeMemory error: %s", e)
            return None

    # ── Read ──────────────────────────────────────────────────────────────────

    def chain_length(self) -> Optional[int]:
        if not self._connected:
            return None
        try:
            return self._contract.functions.chainLength().call()
        except Exception as e:
            logger.error("chainLength error: %s", e)
            return None

    def get_block(self, index: int) -> Optional[Dict[str, Any]]:
        if not self._connected:
            return None
        try:
            b = self._contract.functions.getBlock(index).call()
            return {
                "blockIndex":   b[0],
                "timestamp":    b[1],
                "query":        b[2],
                "response":     b[3],
                "previousHash": b[4].hex(),
                "currentHash":  b[5].hex(),
                "agentId":      b[6],
            }
        except Exception as e:
            logger.error("getBlock error: %s", e)
            return None

    def get_all_blocks(self, page_size: int = 50) -> List[Dict[str, Any]]:
        """Retrieve the entire chain in pages."""
        if not self._connected:
            return []
        try:
            total  = self._contract.functions.chainLength().call()
            blocks = []
            for start in range(0, total, page_size):
                count = min(page_size, total - start)
                raw   = self._contract.functions.getBlockRange(start, count).call()
                for b in raw:
                    blocks.append({
                        "blockIndex":   b[0],
                        "timestamp":    b[1],
                        "query":        b[2],
                        "response":     b[3],
                        "previousHash": b[4].hex(),
                        "currentHash":  b[5].hex(),
                        "agentId":      b[6],
                    })
            return blocks
        except Exception as e:
            logger.error("get_all_blocks error: %s", e)
            return []

    def verify_chain(self) -> Tuple[Optional[bool], Optional[int]]:
        """
        Returns (is_valid, first_fail_index).
        first_fail_index is None if chain is valid.
        """
        if not self._connected:
            return None, None
        try:
            valid, first_fail = self._contract.functions.verifyChain().call()
            return valid, (None if first_fail == -1 else first_fail)
        except Exception as e:
            logger.error("verifyChain error: %s", e)
            return None, None

    def latest_hash(self) -> Optional[str]:
        if not self._connected:
            return None
        try:
            return self._contract.functions.latestHash().call().hex()
        except Exception as e:
            logger.error("latestHash error: %s", e)
            return None

    def connection_info(self) -> Dict[str, Any]:
        return {
            "connected":       self._connected,
            "rpc_uri":         self._rpc_uri,
            "account":         self._account,
            "chain_length":    self.chain_length(),
            "latest_hash":     self.latest_hash(),
        }


# ── Singleton helper ──────────────────────────────────────────────────────────

_bridge: Optional[SolidityBridge] = None


def get_bridge() -> SolidityBridge:
    global _bridge
    if _bridge is None:
        _bridge = SolidityBridge()
    return _bridge
