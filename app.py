"""
DPCMA - Decentralized Persistent Cognitive Memory Architecture
Main Application Entry Point
"""

import streamlit as st

st.set_page_config(
    page_title="DPCMA | Cognitive Memory Agent",
    page_icon="",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');
html, body, [class*="css"] { font-family: 'Space Grotesk', sans-serif; }
[data-testid="stSidebar"] { background: linear-gradient(180deg, #0a0a14 0%, #0d0d1f 100%); border-right: 1px solid #1e1e3a; }
[data-testid="stSidebar"] * { color: #c8ccd4 !important; }
[data-testid="stAppViewContainer"] { background: #070710; }
[data-testid="stMetric"] { background: #0f0f1e; border: 1px solid #1e1e3a; border-radius: 12px; padding: 16px; }
[data-testid="stMetricLabel"] { color: #6b7280 !important; font-size: 0.75rem; }
[data-testid="stMetricValue"] { color: #a78bfa !important; font-size: 1.6rem; font-weight: 700; }
.stButton > button { background: linear-gradient(135deg, #7c3aed, #4f46e5); color: white !important; border: none; border-radius: 8px; font-weight: 600; transition: all 0.2s; }
.stButton > button:hover { transform: translateY(-1px); box-shadow: 0 4px 20px rgba(124, 58, 237, 0.4); }
[data-testid="stExpander"] { background: #0f0f1e; border: 1px solid #1e1e3a; border-radius: 10px; }
hr { border-color: #1e1e3a; }
</style>
""", unsafe_allow_html=True)


# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(
        "<h2 style='color:#a78bfa;margin:0 0 4px 0;font-size:1.3rem;'> DPCMA</h2>"
        "<p style='color:#6b7280;font-size:0.8rem;margin:0 0 20px 0;'>Cognitive Memory Agent</p>",
        unsafe_allow_html=True,
    )

    st.markdown("---")
    st.markdown("**System Status**")

    # ── Health checks — fully defensive, no dict literals on same line as icons ──
    ICON_OK   = ""
    ICON_WARN = ""
    ICON_ERR  = ""
    ICON_UNK  = ""

    def _icon_for(state_str):
        s = str(state_str).strip().lower()
        if s == "ok":
            return ICON_OK
        if s == "warn":
            return ICON_WARN
        if s == "err":
            return ICON_ERR
        return ICON_UNK

    def _run_health():
        rows = []

        # Embeddings
        try:
            from embedding import embedding_dimension
            rows.append(("Embeddings", "ok", "MiniLM-L6-v2 (384d)"))
        except Exception as e:
            rows.append(("Embeddings", "err", str(e)[:50]))

        # ChromaDB
        try:
            from memory_store import get_memory_count, get_chunk_count
            m = get_memory_count()
            d = get_chunk_count()
            rows.append(("ChromaDB", "ok", str(m) + " memories, " + str(d) + " chunks"))
        except Exception as e:
            rows.append(("ChromaDB", "err", str(e)[:50]))

        # Blockchain
        try:
            from memory_store import get_blockchain_dicts, verify_memory_chain
            n = len(get_blockchain_dicts())
            ok, _ = verify_memory_chain()
            st = "ok" if ok else "warn"
            rows.append(("Blockchain", st, str(n) + " blocks"))
        except Exception as e:
            rows.append(("Blockchain", "err", str(e)[:50]))

        # Ollama
        try:
            from agent import check_ollama_available
            ok, msg = check_ollama_available()
            rows.append(("Ollama LLM", "ok" if ok else "warn", str(msg)[:50]))
        except Exception as e:
            rows.append(("Ollama LLM", "err", str(e)[:50]))

        # Web search
        try:
            from duckduckgo_search import DDGS  # noqa
            rows.append(("Web Search", "ok", "duckduckgo-search ready"))
        except ImportError:
            rows.append(("Web Search", "warn", "pip install duckduckgo-search"))
        except Exception as e:
            rows.append(("Web Search", "warn", str(e)[:50]))

        return rows

    try:
        health_rows = _run_health()
    except Exception as top_e:
        health_rows = [("Health", "err", str(top_e)[:50])]

    for svc_name, svc_state, svc_msg in health_rows:
        icon = _icon_for(svc_state)
        st.markdown(icon + " `" + str(svc_name) + "` — " + str(svc_msg))

    st.markdown("---")
    st.markdown("""
**Navigation**
-  Chat — Ask questions
-  Documents — Upload & query
-  Blockchain — Ledger viewer
-  Benchmarks — Storage analysis
-  Integrity — Tamper detection
-  Comparison — BC vs No-BC
""")
    st.markdown("---")
    st.markdown(
        "<p style='color:#374151;font-size:0.72rem;'>Final Year Project · DPCMA v2.0<br>Blockchain-Backed AI Memory</p>",
        unsafe_allow_html=True,
    )


# ── Landing Page ──────────────────────────────────────────────────────────────
st.markdown("""
<div style='text-align:center;padding:60px 0 40px 0;'>
  <div style='display:inline-block;background:linear-gradient(135deg,#7c3aed22,#4f46e522);
       border:1px solid #4f46e544;border-radius:20px;padding:8px 20px;margin-bottom:24px;'>
    <span style='color:#a78bfa;font-size:0.8rem;font-weight:600;letter-spacing:2px;'>FINAL YEAR PROJECT</span>
  </div>
  <h1 style='font-size:2.8rem;font-weight:700;color:#f9fafb;margin:0;line-height:1.15;'>
    Decentralized Persistent<br>
    <span style='background:linear-gradient(135deg,#a78bfa,#60a5fa);-webkit-background-clip:text;
    -webkit-text-fill-color:transparent;'>Cognitive Memory Architecture</span>
  </h1>
  <p style='color:#6b7280;max-width:580px;margin:20px auto 0;font-size:1rem;line-height:1.7;'>
    An autonomous AI agent with blockchain-backed episodic memory,
    RAG-powered document intelligence, and tamper-resistant storage.
  </p>
</div>
""", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

col1, col2, col3, col4 = st.columns(4)

mem_count = 0
bc_blocks = 0
try:
    from memory_store import get_memory_count, get_blockchain
    mem_count = get_memory_count()
    bc_blocks = len(get_blockchain())
except Exception:
    pass

col1.metric("Stored Memories", mem_count)
col2.metric("Blockchain Blocks", bc_blocks)
col3.metric("Embedding Dims", "384")
col4.metric("Architecture", "RAG + BC")

st.markdown("<br>", unsafe_allow_html=True)

c1, c2, c3 = st.columns(3)
with c1:
    st.markdown("""
<div style='background:#0f0f1e;border:1px solid #1e1e3a;border-radius:12px;padding:24px;'>
  <div style='font-size:1.8rem;margin-bottom:10px;'></div>
  <h3 style='color:#f9fafb;margin:0 0 8px 0;font-size:1rem;'>Intelligent Chat</h3>
  <p style='color:#6b7280;font-size:0.85rem;margin:0;'>
    Auto-switches between RAG, Web Search, and General LLM mode depending on what is available.
  </p>
</div>""", unsafe_allow_html=True)
with c2:
    st.markdown("""
<div style='background:#0f0f1e;border:1px solid #1e1e3a;border-radius:12px;padding:24px;'>
  <div style='font-size:1.8rem;margin-bottom:10px;'></div>
  <h3 style='color:#f9fafb;margin:0 0 8px 0;font-size:1rem;'>Document Intelligence</h3>
  <p style='color:#6b7280;font-size:0.85rem;margin:0;'>
    Upload PDF, DOCX, or TXT. Chunks are embedded and indexed for precise RAG retrieval.
  </p>
</div>""", unsafe_allow_html=True)
with c3:
    st.markdown("""
<div style='background:#0f0f1e;border:1px solid #1e1e3a;border-radius:12px;padding:24px;'>
  <div style='font-size:1.8rem;margin-bottom:10px;'></div>
  <h3 style='color:#f9fafb;margin:0 0 8px 0;font-size:1rem;'>BC vs No-BC Comparison</h3>
  <p style='color:#6b7280;font-size:0.85rem;margin:0;'>
    Same query, two pipelines. Side-by-side charts of time, storage, tokens, integrity.
  </p>
</div>""", unsafe_allow_html=True)

st.markdown("""
<p style='color:#374151;text-align:center;font-size:0.78rem;margin-top:40px;'>
Use the sidebar pages to navigate.
</p>
""", unsafe_allow_html=True)