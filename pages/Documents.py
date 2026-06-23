"""
pages/2_📚_Documents.py — Document Knowledge Base

Upload PDF, DOCX, or TXT.
View extracted text, chunk breakdown, and semantic search over uploaded content.
"""

import streamlit as st

st.set_page_config(page_title="Documents · DPCMA", page_icon="📚", layout="wide")

from document_parser import extract_text, word_count, char_count
from rag import store_document, retrieve_document_chunks_raw, document_chunk_count
from memory_store import clear_doc_chunks

# ── Session ───────────────────────────────────────────────────────────────────
if "loaded_docs" not in st.session_state:
    st.session_state.loaded_docs = []   # list of {name, words, chars, chunks}

# ── Header ───────────────────────────────────────────────────────────────────
st.markdown("""
<h2 style='color:#f9fafb; margin-bottom:4px;'>📚 Document Knowledge Base</h2>
<p style='color:#6b7280; margin-bottom:24px;'>
  Upload PDF, DOCX, or TXT files. Content is chunked, embedded, and indexed for
  semantic retrieval during chat.
</p>
""", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("**Chunking Settings**")
    chunk_size = st.slider("Chunk size (chars)", 200, 1000, 500, step=50)
    chunk_overlap = st.slider("Overlap (chars)", 0, 200, 80, step=20)

    st.markdown("---")
    st.metric("Indexed Chunks", document_chunk_count())

    if st.button("🗑️ Clear Document Index"):
        clear_doc_chunks()
        st.session_state.loaded_docs = []
        st.success("Document index cleared.")
        st.rerun()

# ── Upload ───────────────────────────────────────────────────────────────────
uploaded = st.file_uploader(
    "Upload a document",
    type=["pdf", "docx", "txt"],
    accept_multiple_files=True,
    help="Multiple files supported. Each is chunked and indexed separately.",
)

if uploaded:
    for f in uploaded:
        already_loaded = any(d["name"] == f.name for d in st.session_state.loaded_docs)
        if already_loaded:
            st.info(f"'{f.name}' is already indexed.")
            continue

        with st.spinner(f"Processing {f.name}…"):
            text = extract_text(f)

            if not text.strip():
                st.error(f"Could not extract text from '{f.name}'.")
                continue

            n_stored, chunks = store_document(
                text,
                source_name=f.name,
                chunk_size=chunk_size,
                overlap=chunk_overlap,
            )

            st.session_state.loaded_docs.append({
                "name":   f.name,
                "words":  word_count(text),
                "chars":  char_count(text),
                "chunks": n_stored,
                "text":   text,
            })

        st.success(f"✅ **{f.name}** — {n_stored} chunks indexed into vector memory")

st.divider()

# ── Loaded Documents Summary ──────────────────────────────────────────────────
if st.session_state.loaded_docs:
    st.markdown("### 📋 Indexed Documents")

    cols = st.columns([3, 1, 1, 1])
    cols[0].markdown("**File**")
    cols[1].markdown("**Words**")
    cols[2].markdown("**Chars**")
    cols[3].markdown("**Chunks**")

    for doc in st.session_state.loaded_docs:
        c0, c1, c2, c3 = st.columns([3, 1, 1, 1])
        c0.markdown(f"📄 `{doc['name']}`")
        c1.markdown(f"{doc['words']:,}")
        c2.markdown(f"{doc['chars']:,}")
        c3.markdown(f"**{doc['chunks']}**")

    st.divider()

    # Document preview
    st.markdown("### 🔍 Document Preview")
    doc_names = [d["name"] for d in st.session_state.loaded_docs]
    selected = st.selectbox("Select document to preview", doc_names)

    if selected:
        doc_data = next(d for d in st.session_state.loaded_docs if d["name"] == selected)
        with st.expander("Full Extracted Text", expanded=False):
            st.text_area("Content", doc_data["text"], height=300)

    st.divider()

# ── Semantic Search Test ──────────────────────────────────────────────────────
st.markdown("### 🔎 Test Semantic Retrieval")
st.markdown("*Enter a query to see what chunks would be retrieved for the LLM.*")

test_query = st.text_input("Test query", placeholder="e.g. What is the main argument of the paper?")
n_test     = st.slider("Chunks to retrieve", 1, 8, 4, key="test_n")

if test_query:
    with st.spinner("Searching…"):
        chunks = retrieve_document_chunks_raw(test_query, n_results=n_test)

    if chunks:
        st.success(f"Retrieved {len(chunks)} relevant chunk(s):")
        for i, chunk in enumerate(chunks, 1):
            with st.expander(f"Chunk {i} ({len(chunk)} chars)"):
                st.markdown(chunk)
    else:
        st.warning("No relevant chunks found. Make sure you've uploaded and indexed a document first.")

else:
    if document_chunk_count() == 0:
        st.info("👆 Upload a document above to begin building the knowledge base.")
    else:
        st.info(f"Knowledge base ready — {document_chunk_count()} chunks indexed. Enter a query above to test retrieval.")
