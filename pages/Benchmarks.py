"""
pages/4__Benchmarks.py — Storage Comparison & Performance Dashboard
"""

import streamlit as st
import time

st.set_page_config(page_title="Benchmarks · DPCMA", page_icon="", layout="wide")

from storage_comparison import (
    compare_storage,
    benchmark_write_speed,
    benchmark_retrieval_speed,
    run_full_benchmark,
)

# ── Header ───────────────────────────────────────────────────────────────────
st.markdown("""
<h2 style='color:#f9fafb; margin-bottom:4px;'> Storage Benchmarks</h2>
<p style='color:#6b7280; margin-bottom:24px;'>
  Quantitative comparison of Traditional JSON, ChromaDB vector storage,
  and Blockchain ledger — across write speed, retrieval speed, and storage size.
</p>
""", unsafe_allow_html=True)

# ── Current Storage Snapshot ──────────────────────────────────────────────────
st.markdown("###  Current Storage Snapshot")
sizes = compare_storage()

c1, c2, c3 = st.columns(3)
c1.metric("ChromaDB (KB)", sizes["memory_storage_kb"], help="Vector embeddings + documents")
c2.metric("Blockchain Ledger (KB)", sizes["blockchain_storage_kb"], help="blockchain_ledger.json")
c3.metric("Total (KB)", sizes["total_storage_kb"])

st.markdown("**Storage type characteristics:**")

table_html = """
<table style='width:100%; border-collapse:collapse; font-size:0.88rem;'>
<thead>
<tr style='background:#1e1e3a; color:#a78bfa;'>
  <th style='padding:10px; text-align:left;'>Storage Type</th>
  <th>Write</th>
  <th>Retrieval</th>
  <th>Integrity</th>
  <th>Scalability</th>
  <th>Tamper Resistance</th>
</tr>
</thead>
<tbody style='color:#c8ccd4;'>
<tr style='background:#0f0f1e;'>
  <td style='padding:8px;'>JSON / Flat File</td>
  <td> Fast</td><td> O(n) scan</td><td> None</td>
  <td> Limited</td><td> None</td>
</tr>
<tr style='background:#13131f;'>
  <td style='padding:8px;'>ChromaDB (Vector)</td>
  <td> Fast</td><td> Cosine ANN</td><td> None</td>
  <td> High</td><td> None</td>
</tr>
<tr style='background:#0f0f1e;'>
  <td style='padding:8px;'>Python SHA-256 Blockchain</td>
  <td> Medium</td><td> O(n)</td><td> Hash chain</td>
  <td> Limited</td><td> Detectable</td>
</tr>
<tr style='background:#13131f;'>
  <td style='padding:8px;'>Solidity Smart Contract (EVM)</td>
  <td> Slow (gas)</td><td> RPC call</td><td> Immutable</td>
  <td> Decentralized</td><td> Cryptographic</td>
</tr>
</tbody>
</table>
"""
st.markdown(table_html, unsafe_allow_html=True)

st.divider()

# ── Run Benchmarks ────────────────────────────────────────────────────────────
st.markdown("###  Performance Benchmark")
st.markdown("*Benchmarks run in-process for reproducibility. N=15 write samples, N=10 retrieval queries.*")

if st.button("▶ Run Full Benchmark Suite", type="primary"):
    with st.spinner("Running benchmarks… this takes ~10 seconds"):
        t_start = time.perf_counter()
        results = run_full_benchmark()
        elapsed = round(time.perf_counter() - t_start, 2)

    st.success(f"Benchmark completed in {elapsed}s")

    write  = results["write"]
    retr   = results["retrieval"]

    # Write speed
    st.markdown("#### Write Speed (avg per operation, ms)")
    wc1, wc2, wc3 = st.columns(3)
    wc1.metric("JSON Append",       f"{write['json_avg_ms']} ms")
    wc2.metric("Blockchain Block",  f"{write['blockchain_avg_ms']} ms")
    wc3.metric("ChromaDB Upsert",   f"{write['chromadb_avg_ms']} ms")

    # Write speed bar chart via Streamlit native
    import pandas as pd
    write_df = pd.DataFrame({
        "Method":  ["JSON File", "Blockchain", "ChromaDB"],
        "Avg Write (ms)": [
            write["json_avg_ms"],
            write["blockchain_avg_ms"],
            write["chromadb_avg_ms"],
        ],
    })
    st.bar_chart(write_df.set_index("Method"), color="#7c3aed")

    st.divider()

    # Retrieval speed
    st.markdown("#### Retrieval Speed (avg per query, ms)")
    rc1, rc2 = st.columns(2)
    rc1.metric("ChromaDB ANN Query",   f"{retr['chromadb_query_avg_ms']} ms",
               delta=f"{retr['json_scan_avg_ms'] - retr['chromadb_query_avg_ms']:.2f} ms vs JSON",
               delta_color="inverse")
    rc2.metric("JSON Linear Scan",     f"{retr['json_scan_avg_ms']} ms")

    retr_df = pd.DataFrame({
        "Method":       ["ChromaDB ANN", "JSON Linear Scan"],
        "Avg Query (ms)": [retr["chromadb_query_avg_ms"], retr["json_scan_avg_ms"]],
    })
    st.bar_chart(retr_df.set_index("Method"), color="#60a5fa")

    st.divider()

    # Summary table
    st.markdown("#### Summary Table")
    summary_data = {
        "Metric":  [
            "Avg Write Time (ms)",
            "Avg Query Time (ms)",
            "Storage Used (KB)",
            "Tamper Resistant",
            "Semantic Retrieval",
            "Decentralized",
        ],
        "JSON": [
            write["json_avg_ms"], retr["json_scan_avg_ms"],
            sizes["blockchain_storage_kb"], "❌", "❌", "❌"
        ],
        "ChromaDB": [
            write["chromadb_avg_ms"], retr["chromadb_query_avg_ms"],
            sizes["memory_storage_kb"], "❌", "✅", "❌"
        ],
        "Blockchain": [
            write["blockchain_avg_ms"], "N/A",
            sizes["blockchain_storage_kb"], "✅", "❌", "✅"
        ],
    }
    st.dataframe(pd.DataFrame(summary_data).set_index("Metric"), use_container_width=True)

    # Benchmark interpretation
    st.markdown("####  Interpretation")
    faster_by = round(retr["json_scan_avg_ms"] / max(retr["chromadb_query_avg_ms"], 0.001), 1)
    st.info(f"""
**Key Findings:**
- ChromaDB ANN retrieval is **~{faster_by}× faster** than JSON linear scan for semantic queries
- Blockchain writes are slower due to SHA-256 hashing + JSON serialization on every block
- Traditional JSON is fastest for sequential append but offers zero integrity guarantees
- ChromaDB trades write overhead for O(log n) cosine similarity lookup at scale
- The blockchain ledger's overhead is the *cost of trust* — every block proves its own validity
    """)
else:
    st.info("Click the button above to run the benchmark suite (~10 seconds).")

st.divider()

# ── Blockchain storage growth projection ──────────────────────────────────────
st.markdown("###  Blockchain Storage Growth Projection")

import pandas as pd

n_blocks = list(range(0, 10001, 500))
avg_block_bytes = 400   # approx bytes per block (query+response JSON)
projected_kb    = [round(n * avg_block_bytes / 1024, 1) for n in n_blocks]

proj_df = pd.DataFrame({"Blocks": n_blocks, "Estimated Size (KB)": projected_kb})
st.line_chart(proj_df.set_index("Blocks"))
st.caption("Estimated at ~400 bytes/block. Actual size depends on query/response length.")
