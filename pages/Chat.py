"""
pages/1__Chat.py — Intelligent Chat Interface

Auto-detects the best mode for each query:
  • Documents uploaded  → RAG mode  (doc chunks + episodic memory → LLM)
  • No documents        → Web Search mode  (DuckDuckGo → LLM)
  • User can override   → General mode  (LLM only, no retrieval)

Every response is stored in ChromaDB (episodic memory) and the blockchain ledger.
"""

import streamlit as st
from datetime import datetime
import time

st.set_page_config(page_title="Chat · DPCMA", page_icon="", layout="wide")

# ── CSS badge ─────────────────────────────────────────────────────────────────
st.markdown("""
<style>
.mode-badge {
    display:inline-block; padding:3px 10px; border-radius:20px;
    font-size:0.72rem; font-weight:600; letter-spacing:.5px;
}
.mode-rag    { background:#1e3a2f; color:#34d399; border:1px solid #34d399; }
.mode-web    { background:#1e2a3a; color:#60a5fa; border:1px solid #60a5fa; }
.mode-general{ background:#2a1e3a; color:#a78bfa; border:1px solid #a78bfa; }
</style>
""", unsafe_allow_html=True)

# ── Imports ───────────────────────────────────────────────────────────────────
from embedding import get_embedding
from memory_store import (
    store_memory, retrieve_memory, store_interaction, get_memory_count
)
from agent import (
    ask_llm, ask_with_web_search, ask_with_rag,
    check_web_search_available
)
from rag import (
    retrieve_document_context, retrieve_document_chunks_raw,
    document_chunk_count
)

# ── Session state ─────────────────────────────────────────────────────────────
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("** Chat Settings**")

    mode_override = st.selectbox(
        "Answer mode",
        ["Auto-detect", "RAG (documents)", "Web Search", "General (LLM only)"],
        index=0,
        help=(
            "Auto: uses RAG if docs are indexed, otherwise Web Search.\n"
            "Force a specific mode here."
        ),
    )

    n_doc_chunks  = st.slider("Doc chunks to retrieve", 1, 8, 4)
    n_memories    = st.slider("Episodic memories", 1, 8, 3)
    n_web_results = st.slider("Web results", 1, 8, 5)

    show_context  = st.checkbox("Show retrieved context", value=True)
    show_sources  = st.checkbox("Show web sources", value=True)

    st.markdown("---")
    st.metric("Stored Memories",  get_memory_count())
    st.metric("Document Chunks",  document_chunk_count())

    ws_ok, ws_msg = check_web_search_available()
    st.markdown(
        f"{'' if ws_ok else ''} Web search: `{'ready' if ws_ok else 'not installed'}`"
    )

    st.markdown("---")
    if st.button(" Clear Chat History"):
        st.session_state.chat_history = []
        st.rerun()

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("""
<h2 style='color:#f9fafb; margin-bottom:4px;'> Intelligent Chat</h2>
<p style='color:#6b7280; margin-bottom:16px;'>
  Ask anything. DPCMA auto-selects RAG (documents), Web Search, or General mode
  based on what's available. Every interaction is stored in memory and on the blockchain.
</p>
""", unsafe_allow_html=True)

# ── Mode indicator ────────────────────────────────────────────────────────────
has_docs = document_chunk_count() > 0

if mode_override == "Auto-detect":
    if has_docs:
        active_mode = "rag"
        mode_label  = "RAG (document knowledge base active)"
        badge_cls   = "mode-rag"
    elif ws_ok:
        active_mode = "web"
        mode_label  = "Web Search (no documents uploaded)"
        badge_cls   = "mode-web"
    else:
        active_mode = "general"
        mode_label  = "General LLM (no docs, web search unavailable)"
        badge_cls   = "mode-general"
elif mode_override == "RAG (documents)":
    active_mode = "rag"
    mode_label  = "RAG (forced)"
    badge_cls   = "mode-rag"
elif mode_override == "Web Search":
    active_mode = "web"
    mode_label  = "Web Search (forced)"
    badge_cls   = "mode-web"
else:
    active_mode = "general"
    mode_label  = "General LLM (forced)"
    badge_cls   = "mode-general"

st.markdown(
    f'<span class="mode-badge {badge_cls}">● {mode_label}</span>',
    unsafe_allow_html=True,
)
st.markdown("<br>", unsafe_allow_html=True)

# ── Chat history display ──────────────────────────────────────────────────────
chat_container = st.container()

with chat_container:
    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

            if msg["role"] == "assistant":
                # Mode badge per message
                m = msg.get("mode", "")
                badge_map = {
                    "rag":     ("mode-rag",     "RAG"),
                    "web_search": ("mode-web",  "Web Search"),
                    "general": ("mode-general", "General LLM"),
                }
                if m in badge_map:
                    cls, lbl = badge_map[m]
                    st.markdown(
                        f'<span class="mode-badge {cls}">● {lbl}</span> '
                        f'<span style="color:#6b7280;font-size:0.75rem;">'
                        f'{msg.get("response_time_ms", "")} ms · '
                        f'~{msg.get("tokens", "")} tokens</span>',
                        unsafe_allow_html=True,
                    )

                if show_context and msg.get("context"):
                    with st.expander(" Retrieved Context"):
                        st.markdown(f"```\n{msg['context'][:1000]}\n```")

                if show_sources and msg.get("web_results"):
                    with st.expander(f" Web Sources ({len(msg['web_results'])})"):
                        for i, r in enumerate(msg["web_results"], 1):
                            st.markdown(
                                f"**{i}. {r['title']}**  \n"
                                f"[{r['url']}]({r['url']})  \n"
                                f"{r['snippet'][:200]}"
                            )
                            st.markdown("---")

# ── Chat input ────────────────────────────────────────────────────────────────
query = st.chat_input("Ask the cognitive agent…")

if query:
    # Append user turn
    st.session_state.chat_history.append({"role": "user", "content": query})
    with chat_container:
        with st.chat_message("user"):
            st.markdown(query)

    # ── Episodic memory retrieval (shared across all modes) ────────────────────
    q_emb = get_embedding(query)
    past_memories = retrieve_memory(q_emb, n_results=n_memories)
    memory_context = "\n".join(past_memories) if past_memories else ""

    # ── Mode dispatch ──────────────────────────────────────────────────────────
    with st.spinner("Thinking…"):

        web_results  = []
        web_context  = ""
        doc_context  = ""
        raw_chunks   = []

        if active_mode == "rag":
            doc_context = retrieve_document_context(query, n_results=n_doc_chunks)
            raw_chunks  = retrieve_document_chunks_raw(query, n_results=n_doc_chunks)
            result = ask_with_rag(
                query=query,
                doc_context=doc_context,
                memory_context=memory_context,
            )
            result["mode"] = "rag"

        elif active_mode == "web":
            result = ask_with_web_search(
                query=query,
                memory_context=memory_context,
                max_web_results=n_web_results,
            )
            web_results = result.get("web_results", [])
            web_context = result.get("web_context", "")

        else:  # general
            result = ask_with_rag(
                query=query,
                memory_context=memory_context,
            )
            result["mode"] = "general"

    answer        = result["response"]
    elapsed_ms    = result.get("response_time_ms", 0)
    token_est     = result.get("token_estimate",   0)
    resp_mode     = result.get("mode", active_mode)

    # ── Store in memory + blockchain ───────────────────────────────────────────
    ts       = str(datetime.now().timestamp())
    mem_text = f"User: {query}\nAgent: {answer}"
    store_memory(ts, mem_text, get_embedding(mem_text))
    store_interaction(query, answer)

    # ── Build context string for display ──────────────────────────────────────
    context_display = ""
    if doc_context:
        context_display += f"**Document Context:**\n{doc_context}\n\n"
    if web_context:
        context_display += f"**Web Context:**\n{web_context[:600]}\n\n"
    if memory_context:
        context_display += f"**Episodic Memory:**\n{memory_context}"

    # ── Append assistant turn ──────────────────────────────────────────────────
    st.session_state.chat_history.append({
        "role":             "assistant",
        "content":          answer,
        "mode":             resp_mode,
        "response_time_ms": elapsed_ms,
        "tokens":           token_est,
        "context":          context_display,
        "web_results":      web_results,
    })

    # ── Render response ────────────────────────────────────────────────────────
    mode_icon_map = {"rag": "mode-rag", "web_search": "mode-web", "general": "mode-general"}
    mode_lbl_map  = {"rag": "RAG", "web_search": "Web Search", "general": "General LLM"}
    badge_cls2    = mode_icon_map.get(resp_mode, "mode-general")
    badge_lbl2    = mode_lbl_map.get(resp_mode, resp_mode)

    with chat_container:
        with st.chat_message("assistant"):
            st.markdown(answer)
            st.markdown(
                f'<span class="mode-badge {badge_cls2}">● {badge_lbl2}</span> '
                f'<span style="color:#6b7280;font-size:0.75rem;">'
                f'{elapsed_ms} ms · ~{token_est} tokens</span>',
                unsafe_allow_html=True,
            )
            if show_context and context_display:
                with st.expander(" Retrieved Context"):
                    st.markdown(f"```\n{context_display[:1000]}\n```")
            if show_sources and web_results:
                with st.expander(f" Web Sources ({len(web_results)})"):
                    for i, r in enumerate(web_results, 1):
                        st.markdown(
                            f"**{i}. {r['title']}**  \n"
                            f"[{r['url']}]({r['url']})  \n"
                            f"{r['snippet'][:200]}"
                        )
                        st.markdown("---")

    try:
        icon_map = {"rag" "", "web_search" "", "general" ""}
        st.toast(
            f"{icon_map.get(resp_mode,'')} Saved · {badge_lbl2} · {elapsed_ms} ms",
            icon="⛓️",
        )
    except Exception:
        pass
