"""Streamlit Chat Interface for Indore Electronics Store RAG Assistant (Objectives 7 & 8).

Run locally:
    streamlit run app.py
"""

import json
import os
import streamlit as st

from build_index import build_index
from rag_core import RAGStore

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOCS_DIR = os.path.join(BASE_DIR, "data", "docs")
INDEX_DIR = os.path.join(BASE_DIR, "index_store")

st.set_page_config(
    page_title="Indore Electronics Store — RAG Assistant",
    page_icon="⚡",
    layout="wide",
)


@st.cache_resource(show_spinner="Loading FAISS + BM25 hybrid index...")
def load_store(index_dir: str) -> RAGStore:
    if not os.path.exists(os.path.join(index_dir, "faiss.index")):
        build_index(DOCS_DIR, index_dir, backend="tfidf")
    return RAGStore(index_dir)


def load_index_summary(index_dir: str) -> dict:
    with open(os.path.join(index_dir, "corpus.json"), "r", encoding="utf-8") as f:
        return json.load(f)


store = load_store(INDEX_DIR)
summary = load_index_summary(INDEX_DIR)

# ---------------- Sidebar ----------------
with st.sidebar:
    st.title("⚡ Indore Electronics RAG")
    st.caption(f"Backend: `{store.backend}`  •  Vectors: **{summary['vector_count']}**")

    dept_filter = st.selectbox("Department Filter", ["All", "Customers", "Products", "Orders"])
    active_only = st.toggle("Prefer latest active versions only", value=True)
    top_k = st.slider("Retrieved source chunks (top_k)", 2, 8, 5)

    st.divider()
    st.subheader("Corpus Snapshot")
    c1, c2 = st.columns(2)
    c1.metric("Total Docs", summary["doc_count"])
    c2.metric("Active", summary["active_docs"])
    c3, c4 = st.columns(2)
    c3.metric("Superseded", summary["superseded_docs"])
    c4.metric("Duplicates", summary["duplicate_docs"])

    if st.button("Rebuild Index from data/docs"):
        build_index(DOCS_DIR, INDEX_DIR, backend=store.backend)
        st.cache_resource.clear()
        st.rerun()

# ---------------- Main Tabs ----------------
tab_chat, tab_admin, tab_docs = st.tabs([
    "💬 Staff Q&A Chat",
    "🛡️ Admin: Versions & Conflicts",
    "📚 Document Catalog",
])

with tab_chat:
    st.header("Indore Electronics Store — Staff Knowledge Assistant")
    st.caption(
        "Answers strictly from internal SOPs/FAQs with inline citations, DPDP Act 2023 & PCI-DSS guardrails, "
        "and automatic preference for the latest document version."
    )

    if "messages" not in st.session_state:
        st.session_state.messages = []

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("flags"):
                st.warning(f"Guardrail flags: {', '.join(msg['flags'])}")
            if msg.get("sources"):
                with st.expander(f"📄 Source Previews ({len(msg['sources'])} chunks)"):
                    for s in msg["sources"]:
                        st.markdown(
                            f"**{s['doc_name']}** (`v{s['version']}`, `{s['department']}`, chunk `{s['chunk_id']}`)  \n"
                            f"Rerank: `{s['rerank_score']}` | Dense: `{s['dense_score']}` | BM25: `{s['bm25_score']}`"
                        )
                        st.info(s["preview"])

    if prompt := st.chat_input("Ask about returns, warranties, shipping, COD, EMI, GST, or SOPs..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            res = store.answer_extractive(
                prompt,
                top_k=top_k,
                department=dept_filter,
                active_only=active_only,
            )
            st.markdown(res["answer"])
            if res["flags"]:
                st.warning(f"Guardrail flags: {', '.join(res['flags'])}")
            if res["sources"]:
                with st.expander(f"📄 Source Previews ({len(res['sources'])} chunks)"):
                    for s in res["sources"]:
                        st.markdown(
                            f"**{s['doc_name']}** (`v{s['version']}`, `{s['department']}`, chunk `{s['chunk_id']}`)  \n"
                            f"Rerank: `{s['rerank_score']}` | Dense: `{s['dense_score']}` | BM25: `{s['bm25_score']}`"
                        )
                        st.info(s["preview"])

        st.session_state.messages.append({
            "role": "assistant",
            "content": res["answer"],
            "sources": res["sources"],
            "flags": res["flags"],
        })

with tab_admin:
    st.header("Admin Review: Duplicate & Version Conflicts")
    st.write(
        "Automatically detects exact file duplicates (SHA-256) and outdated policy versions within the same "
        "`doc_family`. When **Prefer latest active versions only** is enabled, retrieval serves only the latest version."
    )
    conflicts = summary.get("conflicts", [])
    if not conflicts:
        st.success("No duplicate files or version conflicts detected.")
    else:
        st.dataframe(conflicts, use_container_width=True)

with tab_docs:
    st.header("Indexed Document Catalog")
    st.dataframe(summary.get("docs_summary", []), use_container_width=True)
