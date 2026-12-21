"""Standalone persistent vector + BM25 index builder (Objective 3 & 10).

Usage:
    python build_index.py --docs data/docs --out index_store --backend tfidf
    python build_index.py --docs data/docs --out index_store --backend minilm   # Colab / GPU
"""

import argparse
import json
import os
import pickle

import faiss
import numpy as np

from rag_core import (
    ALLOWED_EXTS,
    LocalTFIDFEmbedder,
    chunk_text,
    detect_versions_and_conflicts,
    ext_of,
    extract_title,
    load_text_by_ext,
    normalize_body_text,
    parse_document_metadata,
)


def build_index(docs_dir: str = "data/docs", out_dir: str = "index_store", backend: str = "tfidf", target_chars: int = 1100, overlap_chars: int = 180):
    docs = []
    titles = {}
    for fname in sorted(os.listdir(docs_dir)):
        path = os.path.join(docs_dir, fname)
        if not os.path.isfile(path) or ext_of(fname) not in ALLOWED_EXTS:
            continue
        with open(path, "rb") as f:
            blob = f.read()
        if not blob:
            continue
        text = normalize_body_text(load_text_by_ext(fname, blob))
        meta = parse_document_metadata(fname, text, blob)
        titles[fname] = extract_title(fname, text, blob)
        docs.append({"name": fname, "text": text, "meta": meta})

    docs, conflicts = detect_versions_and_conflicts(docs)

    corpus_texts = []
    corpus_meta = []
    for doc_id, d in enumerate(docs):
        chunks = chunk_text(d["text"], target_chars=target_chars, overlap_chars=overlap_chars)
        m = d["meta"]
        for chunk_id, chunk in enumerate(chunks):
            corpus_texts.append(chunk)
            corpus_meta.append({
                "doc_id": doc_id,
                "doc_name": d["name"],
                "doc_family": m["doc_family"],
                "chunk_id": chunk_id,
                "department": m["department"],
                "version": m["version"],
                "effective_date": m["effective_date"],
                "sha256": m["sha256"],
                "status": m["status"],
            })

    os.makedirs(out_dir, exist_ok=True)
    if backend == "minilm":
        from sentence_transformers import SentenceTransformer
        embedder = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        embs = embedder.encode(corpus_texts, normalize_embeddings=True, show_progress_bar=False).astype("float32")
    else:
        embedder = LocalTFIDFEmbedder(max_features=2048).fit(corpus_texts)
        embs = embedder.encode(corpus_texts, normalize_embeddings=True).astype("float32")
        with open(os.path.join(out_dir, "tfidf_encoder.pkl"), "wb") as f:
            pickle.dump(embedder, f)

    index = faiss.IndexFlatIP(embs.shape[1])
    index.add(embs)
    faiss.write_index(index, os.path.join(out_dir, "faiss.index"))

    payload = {
        "backend": backend,
        "doc_count": len(docs),
        "active_docs": sum(1 for d in docs if d["meta"]["status"] == "active"),
        "superseded_docs": sum(1 for d in docs if d["meta"]["status"] == "superseded"),
        "duplicate_docs": sum(1 for d in docs if d["meta"]["status"] == "duplicate"),
        "vector_count": int(index.ntotal),
        "dimension": int(embs.shape[1]),
        "titles": titles,
        "docs_summary": [
            {"name": d["name"], "title": titles[d["name"]], "chars": len(d["text"]), **d["meta"]}
            for d in docs
        ],
        "conflicts": conflicts,
        "texts": corpus_texts,
        "meta": corpus_meta,
    }
    with open(os.path.join(out_dir, "corpus.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    print(
        f"Built index in '{out_dir}/' | backend={backend} | docs={len(docs)} "
        f"(active={payload['active_docs']}, superseded={payload['superseded_docs']}, dup={payload['duplicate_docs']}) "
        f"| vectors={index.ntotal} (dim={embs.shape[1]}) | conflicts={len(conflicts)}"
    )
    return payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build persistent FAISS + BM25 index for Indore Electronics Store RAG.")
    parser.add_argument("--docs", default="data/docs")
    parser.add_argument("--out", default="index_store")
    parser.add_argument("--backend", choices=["tfidf", "minilm"], default="tfidf")
    args = parser.parse_args()
    build_index(args.docs, args.out, args.backend)
