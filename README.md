# DPCMA — Decentralized Persistent Cognitive Memory Architecture
### Final Year Project · Blockchain-Backed AI Knowledge Assistant

---

## 📐 System Architecture

```
┌────────────────────────────────────────────────────────────────┐
│                    USER INTERFACE (Streamlit)                  │
│  Chat | Documents | Blockchain | Benchmarks | Integrity        │
└──────────────────────────┬─────────────────────────────────────┘
                           │
             ┌─────────────▼─────────────┐
             │   Query / Document Input   │
             └─────────────┬─────────────┘
                           │
          ┌────────────────▼────────────────┐
          │     Embedding Generation         │
          │  all-MiniLM-L6-v2 · 384 dims    │
          └────────────────┬────────────────┘
                           │
    ┌──────────────────────▼──────────────────────┐
    │           ChromaDB Vector Store              │
    │   Collections: agent_memory | doc_chunks     │
    └──────────────────────┬──────────────────────┘
                           │  Top-K cosine similarity retrieval
          ┌────────────────▼────────────────┐
          │       RAG Context Assembly       │
          │  Episode memory + Doc chunks     │
          └────────────────┬────────────────┘
                           │
          ┌────────────────▼────────────────┐
          │     Ollama LLM (Llama 3.2:1b)   │
          │     Temperature 0.3, 800 tokens  │
          └────────────────┬────────────────┘
                           │
    ┌──────────────────────▼──────────────────────┐
    │         Dual Blockchain Storage              │
    │  ① Python SHA-256 Ledger (local JSON)        │
    │  ② Solidity Smart Contract (EVM / Ganache)   │
    └─────────────────────────────────────────────┘
```

---

## 📁 Project Structure

```
dpcma/
├── app.py                      # Streamlit landing page (entry point)
├── agent.py                    # Ollama LLM wrapper
├── embedding.py                # SentenceTransformer encoder
├── memory_store.py             # ChromaDB + Blockchain integration
├── document_parser.py          # PDF / DOCX / TXT extraction
├── rag.py                      # Full RAG pipeline
├── blockchain.py               # Python SHA-256 blockchain
├── storage_comparison.py       # Benchmarking utilities
├── web3_bridge.py              # Web3.py ↔ Solidity bridge
├── requirements.txt
│
├── pages/
│   ├── 1_💬_Chat.py            # Chat interface
│   ├── 2_📚_Documents.py       # Document knowledge base
│   ├── 3_⛓️_Blockchain.py      # Ledger viewer
│   ├── 4_📊_Benchmarks.py      # Storage comparison dashboard
│   └── 5_🔐_Integrity.py       # Tamper detection demo
│
├── utils/
│   └── health.py               # System health checks
│
├── tests/
│   └── test_suite.py           # pytest test suite
│
└── blockchain/                 # Hardhat project
    ├── hardhat.config.js
    ├── package.json
    ├── contracts/
    │   └── CognitiveMemoryLedger.sol   # Solidity smart contract
    ├── scripts/
    │   └── deploy.js
    └── test/
        └── CognitiveMemoryLedger.test.js
```

---

## ⚡ Quick Start

### 1. Python Environment

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Install & Start Ollama

```bash
# Install: https://ollama.com/download
ollama pull llama3.2:1b
ollama serve                    # Keep running in a terminal
```

### 3. Run the App

```bash
streamlit run app.py
```

Open http://localhost:8501

---

## ⛓️ Blockchain (Solidity) Setup

### Prerequisites
- Node.js ≥ 18
- Ganache: `npm install -g ganache`

### Deploy the Contract

```bash
# Start Ganache
ganache --port 7545 --deterministic

# In a new terminal
cd blockchain
npm install
npx hardhat compile
npx hardhat run scripts/deploy.js --network ganache
```

This prints the contract address and saves `deployment.json` to the project root.

### Enable Web3 Integration

```bash
pip install web3
```

Create a `.env` file:
```
DPCMA_CONTRACT_ADDRESS=0x<address from deployment>
WEB3_PROVIDER_URI=http://127.0.0.1:7545
```

### Run Hardhat Tests

```bash
cd blockchain
npx hardhat test
```

---

## 🧪 Python Tests

```bash
pytest tests/test_suite.py -v
```

---

## 🔬 Research Contributions

### Novel Contributions for Paper / Patent

1. **Dual-Layer Memory Architecture (DLMA)**
   - Combines volatile semantic vector search (ChromaDB) with immutable
     blockchain provenance — neither prior AI systems nor prior blockchains
     do this together.

2. **Cognitive Memory Tamper-Evident Ledger (CMTEL)**
   - Every LLM interaction is hash-chained, making the agent's "memory
     history" cryptographically auditable — novel in AI agent literature.

3. **RAG-Blockchain Fusion Pipeline**
   - Retrieved document chunks and blockchain verification happen in the
     same pipeline, enabling cross-referencing retrieved content with its
     verified provenance.

4. **Decentralized Agent Memory Sharing Protocol (DAMPS)**
   - The smart contract's `authorisedAgents` whitelist enables future
     multi-agent memory sharing with access control — a basis for
     federated AI memory networks.

### Suggested Paper Sections

- Related Work: Blockchain + AI survey, RAG literature
- System Design: Architecture diagram (provided above)
- Experiments: Benchmark tables from `storage_comparison.py`
- Evaluation: Integrity score, retrieval accuracy vs. chunk size
- Future Work: Multi-agent memory sharing, IPFS storage layer

---

## 📊 Benchmarking Methodology

Run from the Benchmarks page or directly:
```python
from storage_comparison import run_full_benchmark
results = run_full_benchmark()
```

Metrics:
| Metric | Method |
|--------|--------|
| Write Speed | `time.perf_counter()` around each storage op, N=15 trials |
| Retrieval Speed | ANN query (ChromaDB) vs linear scan (JSON), N=10 trials |
| Storage Size | `os.path.getsize()` on data/ and blockchain_ledger.json |
| Integrity Score | % of blocks with valid hash + valid link |

---

## 🧱 Blockchain Data Model

```json
{
  "index":         1,
  "timestamp":     "2024-11-15T10:23:45.123456+00:00",
  "query":         "What is the Turing Test?",
  "response":      "The Turing Test, proposed by Alan Turing in 1950…",
  "previous_hash": "a3f8d2c1…",
  "hash":          "7b9e4f2a…"
}
```

Hash = `SHA-256(JSON.dumps({index, timestamp, query, response, previous_hash}, sort_keys=True))`
