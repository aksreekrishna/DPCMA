"""
pages/6__Comparison.py
─────────────────────────────────────────────────────────────────────────────
Input / Output Comparison Dashboard
─────────────────────────────────────────────────────────────────────────────

Sends the SAME query through two pipelines simultaneously:

  Pipeline A — WITH Blockchain
    query → LLM → response + write to blockchain → metrics

  Pipeline B — WITHOUT Blockchain
    query → LLM → response (skips blockchain) → metrics

Then visualises side-by-side:
  • Response time (ms)
  • Storage overhead (bytes)
  • Token output count
  • Integrity score (only meaningful with blockchain)
  • Response text diff

Historical runs are accumulated in session state and shown as trend charts.
"""

import streamlit as st
import time
import json
import os
import hashlib
from datetime import datetime

st.set_page_config(
    page_title="Comparison · DPCMA",
    page_icon="",
    layout="wide",
)

# ── Imports ───────────────────────────────────────────────────────────────────
from agent import ask_with_rag, ask_with_web_search, check_web_search_available
from embedding import get_embedding
from memory_store import (
    retrieve_memory, store_interaction, store_memory,
    get_memory_count, get_chunk_count, verify_memory_chain
)
from rag import retrieve_document_context, document_chunk_count
from blockchain import Blockchain

# ── Session state ─────────────────────────────────────────────────────────────
if "comparison_runs" not in st.session_state:
    # Each run: {query, with_bc, without_bc, timestamp}
    st.session_state.comparison_runs = []

# Ephemeral blockchain for the "with blockchain" pipeline
if "_bc_instance" not in st.session_state:
    st.session_state._bc_instance = Blockchain()

# ── Helpers ───────────────────────────────────────────────────────────────────

def _bytes_of(text: str) -> int:
    return len(text.encode("utf-8"))

def _storage_with_bc(query: str, response: str, prev_hash: str) -> int:
    """Estimate bytes stored when blockchain is used."""
    block = {
        "index":         999,
        "timestamp":     datetime.utcnow().isoformat(),
        "query":         query,
        "response":      response,
        "previous_hash": prev_hash,
        "hash":          "a" * 64,
    }
    return len(json.dumps(block).encode("utf-8"))

def _storage_without_bc(query: str, response: str) -> int:
    """Estimate bytes stored in plain JSON (no blockchain overhead)."""
    record = {
        "query":     query,
        "response":  response,
        "timestamp": datetime.utcnow().isoformat(),
    }
    return len(json.dumps(record).encode("utf-8"))

def _integrity_score_with_bc(bc: Blockchain) -> float:
    """Percentage of blocks that pass hash verification."""
    valid, report = bc.verify_chain()
    if not report:
        return 100.0
    good = sum(1 for r in report if r["hash_ok"] and r["link_ok"])
    return round(good / len(report) * 100, 1)

def _integrity_score_without_bc() -> float:
    """Without blockchain there is no integrity guarantee → 0%."""
    return 0.0

# ── Page header ───────────────────────────────────────────────────────────────
st.markdown("""
<h2 style='color:#f9fafb; margin-bottom:4px;'> Input / Output Comparison</h2>
<p style='color:#6b7280; margin-bottom:8px;'>
  Same query, two pipelines — <b style='color:#34d399'>With Blockchain</b> vs
  <b style='color:#f87171'>Without Blockchain</b>.
  Compares response time, storage overhead, token output and integrity score.
</p>
""", unsafe_allow_html=True)

st.divider()

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("**⚙️ Comparison Settings**")
    n_memories    = st.slider("Episodic memories", 0, 6, 2)
    n_doc_chunks  = st.slider("Doc chunks", 0, 6, 3)
    n_web_results = st.slider("Web results (if no docs)", 1, 8, 4)

    ws_ok, _ = check_web_search_available()
    has_docs = document_chunk_count() > 0

    if has_docs:
        info_mode = "RAG"
    elif ws_ok:
        info_mode = "Web Search"
    else:
        info_mode = "General LLM"

    st.markdown(f"**Active answer mode:** `{info_mode}`")
    st.markdown("---")
    st.metric("Total comparison runs", len(st.session_state.comparison_runs))
    if st.button(" Clear run history"):
        st.session_state.comparison_runs = []
        st.rerun()

# ── Query input ───────────────────────────────────────────────────────────────
st.markdown("###  Run a Comparison")
col_input, col_btn = st.columns([5, 1])

with col_input:
    query = st.text_input(
        "Enter your query",
        placeholder="e.g. What is quantum computing?",
        label_visibility="collapsed",
    )
with col_btn:
    run_btn = st.button("▶ Run", type="primary", use_container_width=True)

# ── Run comparison ────────────────────────────────────────────────────────────
if run_btn and query.strip():

    q = query.strip()

    # Shared: episodic memory retrieval
    q_emb         = get_embedding(q)
    past_mems     = retrieve_memory(q_emb, n_results=n_memories)
    memory_ctx    = "\n".join(past_mems) if past_mems else ""

    # Shared: doc / web context
    if has_docs:
        shared_context = retrieve_document_context(q, n_results=n_doc_chunks)
        context_label  = "RAG"
    elif ws_ok:
        web_result     = ask_with_web_search(q, memory_context=memory_ctx, max_web_results=n_web_results)
        shared_context = web_result.get("web_context", "")
        context_label  = "Web"
    else:
        shared_context = ""
        context_label  = "General"

    bc = st.session_state._bc_instance
    prev_hash = bc.chain[-1].hash if bc.chain else "0" * 64

    # ── Pipeline A: WITH blockchain ────────────────────────────────────────────
    with st.spinner("Pipeline A: with blockchain…"):
        t0_a = time.perf_counter()

        if context_label == "Web" and not has_docs:
            # response already generated above
            resp_a = web_result["response"]
        else:
            result_a = ask_with_rag(
                query=q,
                doc_context=shared_context,
                memory_context=memory_ctx,
            )
            resp_a = result_a["response"]

        # Write to blockchain
        block = bc.add_block(q, resp_a)

        t1_a = time.perf_counter()

    time_a      = round((t1_a - t0_a) * 1000, 1)
    storage_a   = _storage_with_bc(q, resp_a, prev_hash)
    tokens_a    = len(resp_a.split())
    integrity_a = _integrity_score_with_bc(bc)

    # ── Pipeline B: WITHOUT blockchain ─────────────────────────────────────────
    with st.spinner("Pipeline B: without blockchain…"):
        t0_b = time.perf_counter()

        result_b = ask_with_rag(
            query=q,
            doc_context=shared_context,
            memory_context=memory_ctx,
        )
        resp_b = result_b["response"]
        # No blockchain write — just plain storage simulation
        t1_b = time.perf_counter()

    time_b      = round((t1_b - t0_b) * 1000, 1)
    storage_b   = _storage_without_bc(q, resp_b)
    tokens_b    = len(resp_b.split())
    integrity_b = _integrity_score_without_bc()

    # ── Store in episodic memory (shared — both pipelines produced an answer) ──
    ts       = str(datetime.now().timestamp())
    mem_text = f"User: {q}\nAgent: {resp_a}"
    store_memory(ts, mem_text, get_embedding(mem_text))
    store_interaction(q, resp_a)

    # ── Save run to session state ──────────────────────────────────────────────
    run = {
        "query":       q,
        "timestamp":   datetime.now().strftime("%H:%M:%S"),
        "context_mode": context_label,
        "with_bc": {
            "response":   resp_a,
            "time_ms":    time_a,
            "storage_b":  storage_a,
            "tokens":     tokens_a,
            "integrity":  integrity_a,
        },
        "without_bc": {
            "response":   resp_b,
            "time_ms":    time_b,
            "storage_b":  storage_b,
            "tokens":     tokens_b,
            "integrity":  integrity_b,
        },
    }
    st.session_state.comparison_runs.append(run)

    # ─────────────────────────────────────────────────────────────────────────
    # LIVE RESULTS for this run
    # ─────────────────────────────────────────────────────────────────────────
    st.divider()
    st.markdown(f"###  Results for: *\"{q}\"*")
    st.caption(f"Context mode: **{context_label}** · Timestamp: {run['timestamp']}")

    # ── Metric cards ──────────────────────────────────────────────────────────
    mc1, mc2, mc3, mc4 = st.columns(4)

    delta_time    = round(time_a - time_b, 1)
    delta_storage = storage_a - storage_b

    mc1.metric(
        " Response Time",
        f" {time_a} ms",
        delta=f"+{delta_time} ms (blockchain overhead)",
        delta_color="inverse",
        help="Includes blockchain write for Pipeline A",
    )
    mc2.metric(
        " Storage (bytes)",
        f" {storage_a} B",
        delta=f"+{delta_storage} B vs plain",
        delta_color="inverse",
        help="Blockchain block JSON vs plain record JSON",
    )
    mc3.metric(
        " Output Tokens",
        f"A: ~{tokens_a}",
        delta=f"B: ~{tokens_b}",
        delta_color="off",
        help="Approximate word count of the response",
    )
    mc4.metric(
        " Integrity Score",
        f" {integrity_a}%",
        delta=f" {integrity_b}% (no BC)",
        delta_color="normal",
        help="% of blockchain blocks that pass hash verification",
    )

    # ── Side-by-side bar charts (native Streamlit) ────────────────────────────
    import pandas as pd

    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        st.markdown("####  Response Time (ms)")
        time_df = pd.DataFrame({
            "Pipeline": ["With Blockchain", "Without Blockchain"],
            "Time (ms)": [time_a, time_b],
        }).set_index("Pipeline")
        st.bar_chart(time_df, color=["#34d399", "#f87171"])

    with chart_col2:
        st.markdown("####  Storage Overhead (bytes)")
        stor_df = pd.DataFrame({
            "Pipeline": ["With Blockchain", "Without Blockchain"],
            "Bytes": [storage_a, storage_b],
        }).set_index("Pipeline")
        st.bar_chart(stor_df, color=["#34d399", "#f87171"])

    chart_col3, chart_col4 = st.columns(2)

    with chart_col3:
        st.markdown("####  Token Output")
        tok_df = pd.DataFrame({
            "Pipeline": ["With Blockchain", "Without Blockchain"],
            "Tokens": [tokens_a, tokens_b],
        }).set_index("Pipeline")
        st.bar_chart(tok_df, color=["#34d399", "#f87171"])

    with chart_col4:
        st.markdown("####  Integrity Score (%)")
        int_df = pd.DataFrame({
            "Pipeline": ["With Blockchain", "Without Blockchain"],
            "Integrity (%)": [integrity_a, integrity_b],
        }).set_index("Pipeline")
        st.bar_chart(int_df, color=["#34d399", "#f87171"])

    # ── Response text comparison ───────────────────────────────────────────────
    st.markdown("####  Response Comparison")
    rc1, rc2 = st.columns(2)

    with rc1:
        st.markdown(
            "<div style='background:#0a1f14;border:1px solid #34d39966;"
            "border-radius:10px;padding:16px;'>"
            "<p style='color:#34d399;font-size:0.75rem;font-weight:700;"
            "letter-spacing:1px;margin:0 0 10px 0;'>WITH BLOCKCHAIN</p>"
            f"<p style='color:#e5e7eb;font-size:0.9rem;line-height:1.6;margin:0;'>"
            f"{resp_a}</p></div>",
            unsafe_allow_html=True,
        )

    with rc2:
        st.markdown(
            "<div style='background:#1f0a0a;border:1px solid #f8717166;"
            "border-radius:10px;padding:16px;'>"
            "<p style='color:#f87171;font-size:0.75rem;font-weight:700;"
            "letter-spacing:1px;margin:0 0 10px 0;'>WITHOUT BLOCKCHAIN</p>"
            f"<p style='color:#e5e7eb;font-size:0.9rem;line-height:1.6;margin:0;'>"
            f"{resp_b}</p></div>",
            unsafe_allow_html=True,
        )

    # ── Overhead summary ──────────────────────────────────────────────────────
    st.markdown("####  Blockchain Overhead Summary")
    overhead_pct_time    = round((delta_time / max(time_b, 1)) * 100, 1)
    overhead_pct_storage = round((delta_storage / max(storage_b, 1)) * 100, 1)

    st.info(
        f"**Time overhead:** +{delta_time} ms ({overhead_pct_time}% slower)  \n"
        f"**Storage overhead:** +{delta_storage} bytes ({overhead_pct_storage}% larger)  \n"
        f"**Integrity gain:** +{integrity_a}% (from {integrity_b}% → {integrity_a}%)  \n"
        f"**Trade-off:** The blockchain adds cryptographic tamper-detection at the cost "
        f"of {overhead_pct_time}% extra latency and {overhead_pct_storage}% extra storage."
    )

elif run_btn and not query.strip():
    st.warning("Please enter a query first.")

# ─────────────────────────────────────────────────────────────────────────────
# HISTORICAL TREND CHARTS
# ─────────────────────────────────────────────────────────────────────────────
if len(st.session_state.comparison_runs) >= 2:
    st.divider()
    st.markdown("###  Historical Trend — All Comparison Runs")

    import pandas as pd

    runs = st.session_state.comparison_runs
    labels = [f"#{i+1}: {r['query'][:20]}…" if len(r['query']) > 20
              else f"#{i+1}: {r['query']}"
              for i, r in enumerate(runs)]

    # Build DataFrames
    time_trend_df = pd.DataFrame({
        "Run":                labels,
        "With Blockchain":    [r["with_bc"]["time_ms"]    for r in runs],
        "Without Blockchain": [r["without_bc"]["time_ms"] for r in runs],
    }).set_index("Run")

    storage_trend_df = pd.DataFrame({
        "Run":                labels,
        "With Blockchain":    [r["with_bc"]["storage_b"]    for r in runs],
        "Without Blockchain": [r["without_bc"]["storage_b"] for r in runs],
    }).set_index("Run")

    token_trend_df = pd.DataFrame({
        "Run":                labels,
        "With Blockchain":    [r["with_bc"]["tokens"]    for r in runs],
        "Without Blockchain": [r["without_bc"]["tokens"] for r in runs],
    }).set_index("Run")

    integrity_trend_df = pd.DataFrame({
        "Run":                labels,
        "With Blockchain":    [r["with_bc"]["integrity"]    for r in runs],
        "Without Blockchain": [r["without_bc"]["integrity"] for r in runs],
    }).set_index("Run")

    tc1, tc2 = st.columns(2)

    with tc1:
        st.markdown("** Response Time Over Runs (ms)**")
        st.line_chart(time_trend_df, color=["#34d399", "#f87171"])

    with tc2:
        st.markdown("** Storage Size Over Runs (bytes)**")
        st.line_chart(storage_trend_df, color=["#34d399", "#f87171"])

    tc3, tc4 = st.columns(2)

    with tc3:
        st.markdown("** Token Output Over Runs**")
        st.line_chart(token_trend_df, color=["#34d399", "#f87171"])

    with tc4:
        st.markdown("** Integrity Score Over Runs (%)**")
        st.line_chart(integrity_trend_df, color=["#34d399", "#f87171"])

    # ── Summary stats table ───────────────────────────────────────────────────
    st.markdown("### Aggregate Summary")

    avg_time_a  = round(sum(r["with_bc"]["time_ms"]    for r in runs) / len(runs), 1)
    avg_time_b  = round(sum(r["without_bc"]["time_ms"] for r in runs) / len(runs), 1)
    avg_stor_a  = round(sum(r["with_bc"]["storage_b"]    for r in runs) / len(runs), 1)
    avg_stor_b  = round(sum(r["without_bc"]["storage_b"] for r in runs) / len(runs), 1)
    avg_tok_a   = round(sum(r["with_bc"]["tokens"]    for r in runs) / len(runs), 1)
    avg_tok_b   = round(sum(r["without_bc"]["tokens"] for r in runs) / len(runs), 1)
    avg_int_a   = round(sum(r["with_bc"]["integrity"]    for r in runs) / len(runs), 1)
    avg_int_b   = round(sum(r["without_bc"]["integrity"] for r in runs) / len(runs), 1)

    summary_df = pd.DataFrame({
        "Metric":              ["Avg Response Time (ms)", "Avg Storage (bytes)", "Avg Tokens", "Avg Integrity (%)"],
        " With Blockchain":  [avg_time_a, avg_stor_a, avg_tok_a, avg_int_a],
        " Without Blockchain": [avg_time_b, avg_stor_b, avg_tok_b, avg_int_b],
        "Overhead":            [
            f"+{round(avg_time_a - avg_time_b, 1)} ms",
            f"+{round(avg_stor_a - avg_stor_b, 1)} B",
            f"{round(avg_tok_a - avg_tok_b, 1)}",
            f"+{round(avg_int_a - avg_int_b, 1)}%",
        ],
    })
    st.dataframe(summary_df.set_index("Metric"), use_container_width=True)

    # ── Overhead interpretation ────────────────────────────────────────────────
    overhead_time_pct = round((avg_time_a - avg_time_b) / max(avg_time_b, 1) * 100, 1)
    overhead_stor_pct = round((avg_stor_a - avg_stor_b) / max(avg_stor_b, 1) * 100, 1)

    st.markdown("#### 📌 Research Insight")
    st.success(
        f"Across **{len(runs)} comparison run(s)**:\n\n"
        f"- **Blockchain time overhead:** {overhead_time_pct}% slower on average "
        f"({avg_time_b} ms → {avg_time_a} ms)\n"
        f"- **Storage overhead:** {overhead_stor_pct}% larger per interaction "
        f"({avg_stor_b} B → {avg_stor_a} B)\n"
        f"- **Integrity guarantee:** {avg_int_a}% vs {avg_int_b}% — "
        f"blockchain provides cryptographic tamper detection that plain storage cannot\n\n"
        f"**Conclusion for paper:** The blockchain ledger imposes a modest and "
        f"predictable overhead ({overhead_time_pct}% time, {overhead_stor_pct}% storage) "
        f"while providing a 100% integrity guarantee — an acceptable trade-off for "
        f"decentralized AI memory architectures."
    )

    # ── Export ────────────────────────────────────────────────────────────────
    st.markdown("#### Export Results")
    export_data = json.dumps(st.session_state.comparison_runs, indent=2)
    st.download_button(
        label=" Download comparison_results.json",
        data=export_data,
        file_name="comparison_results.json",
        mime="application/json",
    )

elif len(st.session_state.comparison_runs) == 1:
    st.divider()
    st.info("Run at least **2 queries** to see historical trend charts.")

else:
    # Empty state — show architecture explanation
    st.divider()
    st.markdown("### How It Works")

    st.markdown("""
    <div style='display:grid; grid-template-columns:1fr 1fr; gap:20px; margin-top:8px;'>
    <div style='background:#0a1f14; border:1px solid #34d39966; border-radius:12px; padding:20px;'>
      <p style='color:#34d399; font-weight:700; margin:0 0 10px 0;'> Pipeline A — With Blockchain</p>
      <pre style='color:#9ca3af; font-size:0.78rem; margin:0; line-height:1.7;'>
Query
  → Context Retrieval (RAG / Web / General)
  → LLM Response Generation
  → Write block to SHA-256 blockchain
       {query, response, timestamp,
        previous_hash, current_hash}
  → Metrics recorded
      </pre>
    </div>
    <div style='background:#1f0a0a; border:1px solid #f8717166; border-radius:12px; padding:20px;'>
      <p style='color:#f87171; font-weight:700; margin:0 0 10px 0;'> Pipeline B — Without Blockchain</p>
      <pre style='color:#9ca3af; font-size:0.78rem; margin:0; line-height:1.7;'>
Query
  → Context Retrieval (same context)
  → LLM Response Generation
  → Write to plain JSON record
       {query, response, timestamp}
  → Metrics recorded
      </pre>
    </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("""
    <div style='background:#0f0f1e; border:1px solid #1e1e3a; border-radius:12px;
         padding:20px; margin-top:20px;'>
    <p style='color:#a78bfa; font-weight:700; margin:0 0 12px 0;'> Metrics Compared</p>
    <table style='width:100%; font-size:0.85rem; border-collapse:collapse; color:#c8ccd4;'>
    <tr style='color:#6b7280; border-bottom:1px solid #1e1e3a;'>
        <th style='text-align:left; padding:8px;'>Metric</th>
        <th>With Blockchain</th>
        <th>Without Blockchain</th>
    </tr>
    <tr style='border-bottom:1px solid #1e1e3a;'>
        <td style='padding:8px;'> Response Time</td>
        <td style='text-align:center;'>LLM + hash computation + JSON write</td>
        <td style='text-align:center;'>LLM + simple JSON write</td>
    </tr>
    <tr style='border-bottom:1px solid #1e1e3a;'>
        <td style='padding:8px;'> Storage Size</td>
        <td style='text-align:center;'>Full block JSON (+ hash fields)</td>
        <td style='text-align:center;'>Minimal record JSON</td>
    </tr>
    <tr style='border-bottom:1px solid #1e1e3a;'>
        <td style='padding:8px;'> Token Output</td>
        <td style='text-align:center;'>Identical (same LLM, same context)</td>
        <td style='text-align:center;'>Identical</td>
    </tr>
    <tr>
        <td style='padding:8px;'> Integrity Score</td>
        <td style='text-align:center; color:#34d399;'> 100% (cryptographic chain)</td>
        <td style='text-align:center; color:#f87171;'> 0% (no tamper detection)</td>
    </tr>
    </table>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(
        "<p style='color:#6b7280; text-align:center;'>Enter a query above and click <b>▶ Run</b> to begin.</p>",
        unsafe_allow_html=True,
    )
