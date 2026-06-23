"""
pages/5_🔐_Integrity.py — Tamper Detection & Integrity Dashboard

Demo flow:
  1. Verify chain (green)
  2. Simulate Tampering
  3. Verify chain again (red — tampering detected)
  4. Restore chain
"""

import streamlit as st
import pandas as pd
import copy

st.set_page_config(page_title="Integrity · DPCMA", page_icon="🔐", layout="wide")

from memory_store import get_blockchain, verify_memory_chain, get_blockchain_dicts

# ── Session state ─────────────────────────────────────────────────────────────
if "backup_chain" not in st.session_state:
    st.session_state.backup_chain = None   # pre-tamper snapshot
if "tamper_log" not in st.session_state:
    st.session_state.tamper_log = []

# ── Header ───────────────────────────────────────────────────────────────────
st.markdown("""
<h2 style='color:#f9fafb; margin-bottom:4px;'>🔐 Integrity Verification</h2>
<p style='color:#6b7280; margin-bottom:24px;'>
  Demonstrates the blockchain's tamper-detection capability.
  Simulate an attacker editing a block, then verify the chain detects the corruption.
</p>
""", unsafe_allow_html=True)

# ── Current status ────────────────────────────────────────────────────────────
is_valid, report = verify_memory_chain()
chain = get_blockchain_dicts()

if is_valid:
    st.success(f"✅ Blockchain is VALID — {len(chain)} blocks, chain integrity confirmed")
else:
    st.error(f"❌ TAMPERING DETECTED — {len(chain)} blocks, chain integrity compromised")

col1, col2, col3 = st.columns(3)
col1.metric("Total Blocks",     len(chain))
col2.metric("Valid Blocks",     sum(1 for r in report if r["hash_ok"] and r["link_ok"]))
col3.metric("Tampered Blocks",  sum(1 for r in report if not r["hash_ok"] or not r["link_ok"]))

st.divider()

# ── Demo Controls ─────────────────────────────────────────────────────────────
st.markdown("### 🧪 Live Tamper Demonstration")

bc = get_blockchain()

demo_col1, demo_col2, demo_col3 = st.columns(3)

# ── Verify ────────────────────────────────────────────────────────────────────
with demo_col1:
    if st.button("🔍 Verify Blockchain", type="primary", use_container_width=True):
        is_v, rpt = verify_memory_chain()
        if is_v:
            st.success("✅ Chain is VALID\nAll hashes match. No tampering detected.")
        else:
            st.error("❌ TAMPERING DETECTED\nHash or link mismatch found.")

# ── Tamper ────────────────────────────────────────────────────────────────────
with demo_col2:
    if st.button("⚠️ Simulate Tampering", type="secondary", use_container_width=True):
        if len(bc.chain) < 2:
            st.warning("Need at least 2 blocks (send a chat message first).")
        else:
            # Save backup before tampering
            st.session_state.backup_chain = [b.to_dict() for b in bc.chain]

            # Tamper block 1's response field
            msg = bc.simulate_tamper(
                block_index=1,
                field="response",
                new_value="⚠️ ATTACKER MODIFIED THIS BLOCK",
            )

            st.session_state.tamper_log.append(msg)
            st.error(f"🚨 Tampered!\n{msg}")
            st.rerun()

# ── Restore ───────────────────────────────────────────────────────────────────
with demo_col3:
    if st.button("♻️ Restore Chain", use_container_width=True):
        if st.session_state.backup_chain:
            bc.restore_from_backup(st.session_state.backup_chain)
            st.session_state.backup_chain = None
            st.session_state.tamper_log   = []
            st.success("✅ Chain restored from pre-tamper backup.")
            st.rerun()
        else:
            st.info("No backup available (chain may not have been tampered).")

st.divider()

# ── Step-by-step demo explanation ─────────────────────────────────────────────
with st.expander("📘 How the Demo Works", expanded=False):
    st.markdown("""
**Step 1 — Verify Blockchain**
Walks every block, recomputes its SHA-256 hash, and checks it matches the stored hash.
Also verifies that each block's `previous_hash` equals the prior block's `hash`.

```
for each block i:
    recomputed = SHA-256(index + timestamp + query + response + previous_hash)
    if recomputed != block.hash → TAMPERED
    if block.previous_hash != chain[i-1].hash → LINK BROKEN
```

**Step 2 — Simulate Tampering**
Directly mutates a block's `response` field in memory and persists the file —
but deliberately does NOT recompute the hash. This simulates an attacker
editing the raw JSON ledger.

**Step 3 — Verify Again**
The next verification detects that block 1's hash no longer matches the
recomputed value, exposing the tampering.

**Step 4 — Restore Chain**
Loads the pre-tamper snapshot to return the system to a valid state.
    """)

# ── Tamper log ───────────────────────────────────────────────────────────────
if st.session_state.tamper_log:
    st.markdown("### 🪵 Tamper Log")
    for entry in st.session_state.tamper_log:
        st.warning(f"🚨 {entry}")

# ── Full verification report ─────────────────────────────────────────────────
st.markdown("### 📋 Block-by-Block Verification Report")

if not report:
    st.info("No blocks to verify yet.")
else:
    report_rows = []
    for r in report:
        status_icon = "✅" if (r["hash_ok"] and r["link_ok"]) else "❌"
        report_rows.append({
            "Block":       r["index"],
            "Timestamp":   r["timestamp"][:19],
            "Query":       r["query"],
            "Hash OK":     "✅" if r["hash_ok"] else "❌ MISMATCH",
            "Link OK":     "✅" if r["link_ok"] else "❌ BROKEN",
            "Status":      status_icon,
            "Issue":       r["issue"] if r["issue"] else "—",
        })

    df = pd.DataFrame(report_rows)
    st.dataframe(df, use_container_width=True, hide_index=True)

    # Integrity score
    total    = len(report_rows)
    tampered = sum(1 for r in report if not r["hash_ok"] or not r["link_ok"])
    score    = round((1 - tampered / max(total, 1)) * 100, 1)

    st.divider()
    st.markdown("### 🎯 Integrity Score")
    score_color = "#10b981" if score == 100 else ("#f59e0b" if score > 80 else "#ef4444")

    st.markdown(f"""
    <div style='background:#0f0f1e; border:1px solid #1e1e3a; border-radius:12px;
         padding:24px; text-align:center;'>
      <div style='font-size:3rem; font-weight:700; color:{score_color};'>{score}%</div>
      <div style='color:#6b7280; margin-top:8px;'>
        {total - tampered} of {total} blocks intact
      </div>
      <div style='color:{score_color}; margin-top:6px; font-weight:600;'>
        {'🔒 Chain Verified — No Tampering' if score == 100 else '🚨 Tampering Detected — Chain Compromised'}
      </div>
    </div>
    """, unsafe_allow_html=True)

st.divider()

# ── Cryptographic explanation ─────────────────────────────────────────────────
st.markdown("### 🔑 Cryptographic Foundation")
st.markdown("""
```
Block Structure:
┌──────────────────────────────────────────────────────┐
│  index          : integer (position in chain)         │
│  timestamp      : ISO 8601 UTC datetime               │
│  query          : user question string                │
│  response       : agent answer string                 │
│  previous_hash  : SHA-256 hash of prior block         │
│  hash           : SHA-256(index+ts+query+resp+prev)   │
└──────────────────────────────────────────────────────┘

Hash Computation:
  payload = JSON.dumps(
      {index, timestamp, query, response, previous_hash},
      sort_keys=True
  )
  hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()

Why This Is Tamper-Evident:
  • Changing any field changes the SHA-256 output
  • The changed hash breaks the next block's previous_hash
  • A chain-wide re-hash would require O(n) recomputation
    and would still be detectable with a trusted root hash
```
""")
