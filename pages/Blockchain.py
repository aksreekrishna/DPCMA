"""
pages/3_⛓️_Blockchain.py — Blockchain Ledger Viewer

Shows all blocks, allows download of the ledger JSON.
"""

import streamlit as st
import pandas as pd
import json

st.set_page_config(page_title="Blockchain · DPCMA", page_icon="⛓️", layout="wide")

from memory_store import get_blockchain_dicts, get_blockchain, store_interaction, verify_memory_chain

# ── Header ───────────────────────────────────────────────────────────────────
st.markdown("""
<h2 style='color:#f9fafb; margin-bottom:4px;'>⛓️ Blockchain Ledger</h2>
<p style='color:#6b7280; margin-bottom:24px;'>
  Every agent interaction is stored as a cryptographically linked block.
  Each block's SHA-256 hash is computed from its content and the previous block's hash.
</p>
""", unsafe_allow_html=True)

# ── Quick stats ───────────────────────────────────────────────────────────────
chain = get_blockchain_dicts()
is_valid, report = verify_memory_chain()

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Blocks", len(chain))
col2.metric("Chain Status", "✅ Valid" if is_valid else "❌ Tampered")
col3.metric("Genesis Block", chain[0]["timestamp"][:10] if chain else "—")
col4.metric("Latest Block", chain[-1]["timestamp"][:19] if chain else "—")

st.divider()

# ── Chain visualisation ───────────────────────────────────────────────────────
st.markdown("### 🧱 Block Explorer")

if not chain:
    st.info("No blocks yet. Start chatting to generate blockchain entries.")
else:
    # Full table
    df_data = []
    for b in chain:
        df_data.append({
            "Index":     b["index"],
            "Timestamp": b["timestamp"][:19],
            "Query":     (b["query"][:50] + "…") if len(b["query"]) > 50 else b["query"],
            "Response":  (b["response"][:60] + "…") if len(b["response"]) > 60 else b["response"],
            "Prev Hash": b["previous_hash"][:16] + "…",
            "Hash":      b["hash"][:16] + "…",
        })

    df = pd.DataFrame(df_data)
    st.dataframe(df, use_container_width=True, hide_index=True)

    st.divider()

    # Block detail viewer
    st.markdown("### 🔍 Block Detail")
    idx = st.number_input("Select block index", min_value=0, max_value=len(chain)-1, value=0, step=1)

    if idx < len(chain):
        block = chain[idx]
        bcol1, bcol2 = st.columns([1, 1])

        with bcol1:
            st.markdown(f"**Index:** `{block['index']}`")
            st.markdown(f"**Timestamp:** `{block['timestamp']}`")
            st.markdown(f"**Previous Hash:**")
            st.code(block['previous_hash'], language=None)
            st.markdown(f"**Block Hash:**")
            st.code(block['hash'], language=None)

        with bcol2:
            st.markdown("**Query:**")
            st.info(block['query'])
            st.markdown("**Response:**")
            st.success(block['response'][:500] + ("…" if len(block['response']) > 500 else ""))

    st.divider()

    # ASCII chain visualization (first 5 blocks)
    st.markdown("### 🔗 Chain Linkage (first 5 blocks)")
    ascii_parts = []
    for b in chain[:5]:
        prev_short = b['previous_hash'][:12] + "…"
        curr_short = b['hash'][:12] + "…"
        label      = "GENESIS" if b['index'] == 0 else f"Block {b['index']}"
        ascii_parts.append(
            f"┌────────────────────────────────────┐\n"
            f"│ {label:36}│\n"
            f"│ prev: {prev_short:30}│\n"
            f"│ hash: {curr_short:30}│\n"
            f"└──────────────────┬─────────────────┘"
        )

    if len(chain) > 5:
        ascii_parts.append("         … (more blocks) …")

    st.code("\n          │\n          ▼\n".join(ascii_parts), language=None)

    st.divider()

    # Download
    st.markdown("### 💾 Export Ledger")
    ledger_json = json.dumps(chain, indent=2)
    st.download_button(
        label="⬇️ Download blockchain_ledger.json",
        data=ledger_json,
        file_name="blockchain_ledger.json",
        mime="application/json",
    )
