"""Automated syntax + functional verification tests for Rag Project for the Internship.ipynb.

Directly extracts code cells from the notebook so every tested function matches the notebook verbatim.
Runs completely locally without needing GPU, Hugging Face downloads, or Gradio/SentenceTransformers.
"""

import ast
import collections
import hashlib
import io
import json
import math
import os
import random
import re
import sys
import textwrap
from typing import Dict, List, Optional, Tuple

import faiss
import numpy as np
import pymupdf
from docx import Document as DocxDocument
from pypdf import PdfReader

NB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Rag Project for the Internship.ipynb")

# Cells containing pure functions/classes we want to execute directly against mocks/fixtures
TARGET_CELL_IDS = {
    "cell_extractors",
    "cell_titles",
    "cell_conflicts",
    "cell_chunking",
    "cell_index",
    "cell_guardrails",
    "cell_rag",
    "cell_faqs",
}


def load_notebook():
    with open(NB_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def test_all_cells_syntax(nb):
    checked = 0
    for i, cell in enumerate(nb["cells"]):
        if cell["cell_type"] != "code":
            continue
        src = "".join(cell["source"]).strip()
        if not src or src.startswith("!"):
            continue
        ast.parse(src, filename=f"cell_{i}_{cell.get('metadata', {}).get('id', '')}")
        checked += 1
    assert checked >= 10, f"Expected >= 10 Python code cells, found {checked}"
    return checked


def make_pdf_bytes(pages: List[str]) -> bytes:
    doc = pymupdf.open()
    for txt in pages:
        pg = doc.new_page()
        pg.insert_text((72, 72), txt, fontsize=12)
    data = doc.tobytes()
    doc.close()
    return data


def make_docx_bytes(title: str, paragraphs: List[str], table_rows: List[List[str]]) -> bytes:
    d = DocxDocument()
    d.add_heading(title, level=1)
    for p in paragraphs:
        d.add_paragraph(p)
    if table_rows:
        tbl = d.add_table(rows=len(table_rows), cols=len(table_rows[0]))
        for r_idx, row in enumerate(table_rows):
            for c_idx, val in enumerate(row):
                tbl.cell(r_idx, c_idx).text = val
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def make_verhoeff_number(prefix_11: str) -> str:
    d_tbl = [
        [0,1,2,3,4,5,6,7,8,9],[1,2,3,4,0,6,7,8,9,5],[2,3,4,0,1,7,8,9,5,6],
        [3,4,0,1,2,8,9,5,6,7],[4,0,1,2,3,9,5,6,7,8],[5,9,8,7,6,0,4,3,2,1],
        [6,5,9,8,7,1,0,4,3,2],[7,6,5,9,8,2,1,0,4,3],[8,7,6,5,9,3,2,1,0,4],
        [9,8,7,6,5,4,3,2,1,0],
    ]
    p_tbl = [
        [0,1,2,3,4,5,6,7,8,9],[1,5,7,6,2,8,3,0,9,4],[5,8,0,3,7,9,6,1,4,2],
        [8,9,1,6,0,4,3,5,2,7],[9,4,5,3,1,2,6,8,7,0],[4,2,8,6,5,7,3,9,0,1],
        [2,7,9,3,8,0,6,4,1,5],[7,0,4,6,9,1,3,2,5,8],
    ]
    inv = [0,4,3,2,1,5,6,7,8,9]
    c = 0
    for i, ch in enumerate(reversed(prefix_11)):
        c = d_tbl[c][p_tbl[(i + 1) % 8][int(ch)]]
    return prefix_11 + str(inv[c])


def run_functional_tests(nb):
    # Helper namespace mirroring notebook globals
    ns = {
        "__builtins__": __builtins__,
        "collections": collections,
        "hashlib": hashlib,
        "io": io,
        "json": json,
        "math": math,
        "os": os,
        "random": random,
        "re": re,
        "textwrap": textwrap,
        "Dict": Dict,
        "List": List,
        "Optional": Optional,
        "Tuple": Tuple,
        "faiss": faiss,
        "np": np,
        "pymupdf": pymupdf,
        "DocxDocument": DocxDocument,
        "PdfReader": PdfReader,
        "ext_of": lambda name: os.path.splitext(name)[1].lower(),
        "sent_tokenize": lambda txt: re.split(r"(?<=[.!?])\s+", txt.strip()),
    }

    # Execute only the definition blocks from key cells (skip runtime Colab/model lines)
    def _targets_runtime_var(node):
        if not isinstance(node, ast.Assign):
            return False
        skip_names = ("embedder", "index", "bm25", "embs", "docx_text", "all_docs_chunks", "doc_summaries", "doc_faqs", "version_conflicts", "name_to_title", "TITLE_TO_NAME", "DOC_TITLES", "corpus_texts", "corpus_meta", "generator", "EMBED_MODEL_NAME", "BATCH", "INDEX_DIR", "GEN_MODEL")
        for t in node.targets:
            for sub in ast.walk(t):
                if isinstance(sub, ast.Name) and sub.id in skip_names:
                    return True
        return False

    def exec_defs_only(cell_id: str, extra_exec: bool = False):
        cell = next(c for c in nb["cells"] if c.get("metadata", {}).get("id") == cell_id)
        src = "".join(cell["source"])
        tree = ast.parse(src)
        keep_nodes = [
            node for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Assign))
            and not _targets_runtime_var(node)
        ]
        mod = ast.Module(body=keep_nodes, type_ignores=[])
        exec(compile(mod, filename=cell_id, mode="exec"), ns)

    exec_defs_only("cell_extractors")
    exec_defs_only("cell_conflicts")
    exec_defs_only("cell_chunking")
    exec_defs_only("cell_index")
    exec_defs_only("cell_guardrails")
    exec_defs_only("cell_rag")
    exec_defs_only("cell_faqs")

    # 1. Test cell_titles helper functions without running the loop
    tcell = next(c for c in nb["cells"] if c.get("metadata", {}).get("id") == "cell_titles")
    ttree = ast.parse("".join(tcell["source"]))
    tmod = ast.Module(body=[n for n in ttree.body if isinstance(n, ast.FunctionDef)], type_ignores=[])
    exec(compile(tmod, filename="cell_titles", mode="exec"), ns)

    # 2. Test cell_llm prompt constant
    ns["ANSWER_PROMPT_TMPL"] = (
        'You are a helpful, accurate assistant.\n'
        'Context:\n{context}\n\nQuestion: {question}\nAnswer:'
    )

    # 3. Test cell_gradio helper functions (skip gr.Blocks/demo.launch)
    gcell = next(c for c in nb["cells"] if c.get("metadata", {}).get("id") == "cell_gradio")
    gtree = ast.parse("".join(gcell["source"]))
    gmod = ast.Module(body=[n for n in gtree.body if isinstance(n, ast.FunctionDef)], type_ignores=[])
    exec(compile(gmod, filename="cell_gradio", mode="exec"), ns)

    results = []

    # ---- Test 1: PDF extraction (B1 fix) & header stripping ----
    pdf_blob = make_pdf_bytes([
        "Indore Electronics Confidential\nReturn Policy v1.0\nReturns allowed within 30 days of delivery.",
        "Indore Electronics Confidential\nWarranty Terms\nAll appliances carry a 12-month standard warranty.",
    ])
    pdf_txt = ns["read_pdf"](pdf_blob)
    assert len(pdf_txt) > 50, f"PDF extraction failed: len={len(pdf_txt)}"
    assert "30 days" in pdf_txt and "12-month" in pdf_txt
    assert "Indore Electronics Confidential" not in pdf_txt, "Repeating header was not stripped"
    results.append("PDF extraction + repeating header removal (B1)")

    # ---- Test 2: DOCX paragraphs + tables (B6 fix) ----
    docx_blob = make_docx_bytes(
        "Shipping SOP v2.0",
        ["Standard delivery takes 3-5 business days across Indore."],
        [["Tier", "Cost", "ETA"], ["Express", "Rs. 199", "Same day"], ["Standard", "Free", "3-5 days"]],
    )
    docx_txt = ns["read_docx"](docx_blob)
    assert "Express | Rs. 199 | Same day" in docx_txt, "DOCX table row missing"
    assert ns["extract_title_from_docx"](docx_blob) == "Shipping SOP v2.0"
    results.append("DOCX paragraphs + table extraction + title detection (B6)")

    # ---- Test 3: Regex & cleanup fixes (B5) ----
    cleaned = ns["_clean_text"]("Warranty Policy!")
    assert cleaned == "Warranty Policy", f"Unexpected _clean_text: {cleaned!r}"
    body = ns["_normalize_body_text"]("Electronics   \nReturns\n\n\n\nRules")
    assert "Electronics\nReturns\n\nRules" == body, f"Unexpected _normalize_body_text: {body!r}"
    results.append("Regex cleanup preserves leading 'W' and trailing 's' (B5)")

    # ---- Test 4: Metadata parsing & conflict/duplicate detection (Obj 8) ----
    txt_v1 = b"Return Policy\nVersion: 1.0\nEffective 2025-01-10\nStandard returns allowed within 30 days."
    txt_v2 = b"Return Policy\nVersion: 2.0\nEffective 2026-06-01\nStandard returns allowed within 7 days for electronics."
    txt_dup = bytes(txt_v2)
    docs_list = [
        {"name": "return_policy_v1.txt", "text": ns["read_txt"](txt_v1), "meta": ns["parse_document_metadata"]("return_policy_v1.txt", ns["read_txt"](txt_v1), txt_v1)},
        {"name": "return_policy_v2.txt", "text": ns["read_txt"](txt_v2), "meta": ns["parse_document_metadata"]("return_policy_v2.txt", ns["read_txt"](txt_v2), txt_v2)},
        {"name": "return_policy_v2_copy.txt", "text": ns["read_txt"](txt_dup), "meta": ns["parse_document_metadata"]("return_policy_v2_copy.txt", ns["read_txt"](txt_dup), txt_dup)},
    ]
    docs_list, conflicts = ns["detect_versions_and_conflicts"](docs_list)
    statuses = {d["name"]: d["meta"]["status"] for d in docs_list}
    assert statuses["return_policy_v2.txt"] == "active"
    assert statuses["return_policy_v1.txt"] == "superseded"
    assert statuses["return_policy_v2_copy.txt"] == "duplicate"
    assert len(conflicts) == 2
    results.append("Metadata parsing + SHA-256 duplicate & version conflict detection (Obj 8)")

    # ---- Test 5: Sentence-aware overlap chunking (B6) ----
    long_doc = " ".join([f"Policy section {i} costs Rs. 499.99 and covers v2.1 units." for i in range(60)])
    chunks = ns["chunk_text"](long_doc, target_chars=600, overlap_chars=120)
    assert len(chunks) >= 4
    assert all(len(c) <= 650 for c in chunks), "Chunk exceeded expected bound"
    results.append(f"Sentence-aware overlap chunking ({len(chunks)} chunks generated)")

    # ---- Test 6: BM25 + FAISS hybrid_search & latest-version preference (Obj 4 & 8) ----
    corpus_texts = [
        "Old policy: standard returns allowed within 30 days of delivery.",
        "New policy: standard returns allowed within 7 days for electronics.",
        "COD orders are capped at Rs. 25000 per invoice in Indore city.",
    ]
    corpus_meta = [
        {"doc_id": 0, "doc_name": "return_policy_v1.txt", "chunk_id": 0, "department": "Customers", "version": "1.0", "status": "superseded", "effective_date": "2025-01-10"},
        {"doc_id": 1, "doc_name": "return_policy_v2.txt", "chunk_id": 0, "department": "Customers", "version": "2.0", "status": "active", "effective_date": "2026-06-01"},
        {"doc_id": 2, "doc_name": "cod_policy_v1.txt", "chunk_id": 0, "department": "Orders", "version": "1.0", "status": "active", "effective_date": "2026-01-01"},
    ]

    # Deterministic mock embedder mapping keywords to 4-dim unit vectors
    class MockEmbedder:
        def encode(self, texts, normalize_embeddings=True, show_progress_bar=False):
            vecs = []
            for t in texts:
                tl = t.lower()
                v = np.array([
                    1.0 if "return" in tl else 0.05,
                    1.0 if "7 days" in tl or "new" in tl else 0.05,
                    1.0 if "cod" in tl or "25000" in tl else 0.05,
                    0.1,
                ], dtype="float32")
                if normalize_embeddings:
                    v /= np.linalg.norm(v)
                vecs.append(v)
            return np.vstack(vecs)

    mock_emb = MockEmbedder()
    mat = mock_emb.encode(corpus_texts)
    idx = faiss.IndexFlatIP(mat.shape[1])
    idx.add(mat)

    ns["corpus_texts"] = corpus_texts
    ns["corpus_meta"] = corpus_meta
    ns["embedder"] = mock_emb
    ns["index"] = idx
    ns["bm25"] = ns["SimpleBM25Okapi"](corpus_texts)
    ns["name_to_title"] = {
        "return_policy_v1.txt": "Return Policy v1",
        "return_policy_v2.txt": "Return Policy v2",
        "cod_policy_v1.txt": "COD Policy v1",
    }

    hits = ns["hybrid_search"]("What is the return policy window?", top_k=3, active_only=True)
    assert len(hits) == 2, f"Expected superseded chunk excluded, got {len(hits)}"
    assert hits[0][2]["doc_name"] == "return_policy_v2.txt", f"Expected v2 first, got {hits[0][2]}"
    results.append("Hybrid BM25 + FAISS RRF search prefers active v2 over superseded v1")

    # ---- Test 7: DPDP Act 2023 & PCI-DSS guardrails (Obj 5) ----
    valid_aadhaar = make_verhoeff_number("23456789012")
    masked_a, flags_a = ns["check_and_redact_pii"](f"My Aadhaar is {valid_aadhaar}")
    assert "DPDP_AADHAAR" in flags_a and "[REDACTED_AADHAAR]" in masked_a

    masked_pan, flags_pan = ns["check_and_redact_pii"]("Customer PAN is ABCDE1234F")
    assert "DPDP_PAN" in flags_pan and "[REDACTED_PAN]" in masked_pan

    masked_card, flags_card = ns["check_and_redact_pii"]("Pay using 4532 0151 1283 0366 please")
    assert "PCI_DSS_CARD" in flags_card and "[REDACTED_CARD]" in masked_card

    masked_cvv, flags_cvv = ns["check_and_redact_pii"]("cvv: 412")
    assert "PCI_DSS_AUTH_SECRET" in flags_cvv and "[REDACTED_AUTH_CODE]" in masked_cvv

    # Benign order ID must NOT trigger false positive
    benign, flags_benign = ns["check_and_redact_pii"]("Track order #9988776655443")
    assert flags_benign == [], f"Unexpected false positive on benign order ID: {flags_benign}"
    results.append("DPDP (Aadhaar Verhoeff, PAN) & PCI-DSS (Luhn Card, CVV) guardrails + no false positive")

    # ---- Test 8: answer_question(), qa_interface(), get_summary(), get_faqs() (B2, B3, B4 fixes) ----
    def mock_generator(prompt, max_new_tokens=220, do_sample=False, return_full_text=False, clean_up_tokenization_spaces=False):
        assert return_full_text is False, "return_full_text=False MUST be passed!"
        return [{"generated_text": "Standard returns are allowed within 7 days [return_policy_v2.txt v2.0, chunk 0].\nQuestion: Fake follow-up?"}]

    ns["generator"] = mock_generator
    ns["docx_text"] = [
        {"name": "return_policy_v2.txt", "text": corpus_texts[1]},
        {"name": "empty.pdf", "text": ""},
    ]
    ns["name_to_title"]["empty.pdf"] = "Empty PDF"
    ns["TITLE_TO_NAME"] = {v: k for k, v in ns["name_to_title"].items()}
    ns["doc_summaries"] = {"return_policy_v2.txt": "- 7-day returns", "empty.pdf": "- No content available."}
    ns["doc_faqs"] = {"return_policy_v2.txt": [("Q?", "A.")], "empty.pdf": []}

    # Empty doc FAQ guard
    assert ns["generate_faqs_for_document_v2"]("empty.pdf", "", "- No content available.") == []

    # Grounded query across All
    ans, src_json = ns["qa_interface"]("What is the return policy?", "All")
    assert "7 days" in ans and "Fake follow-up" not in ans, f"Continuation not trimmed: {ans!r}"
    src_parsed = json.loads(src_json)
    assert src_parsed[0]["doc_name"] == "return_policy_v2.txt" and "preview" in src_parsed[0]

    # Blocked PCI-DSS query
    blk_ans, blk_src = ns["qa_interface"]("Check card 4532 0151 1283 0366", "All")
    assert "blocked" in blk_ans.lower() and json.loads(blk_src) == []

    # Summary & FAQs for "All" (B3 fix)
    all_sum = ns["get_summary"]("All")
    all_faqs = ns["get_faqs"]("All")
    assert "Return Policy v2" in all_sum and "No FAQs" in all_faqs
    results.append("answer_question(), qa_interface(), get_summary(), get_faqs() for 'All' + stop trimming (B2, B3, B4)")

    return results


if __name__ == "__main__":
    nb = load_notebook()
    syntax_count = test_all_cells_syntax(nb)
    print(f"[PASS] AST syntax verified on {syntax_count} code cells.")
    test_results = run_functional_tests(nb)
    for r in test_results:
        print(f"[PASS] {r}")
    print(f"\nALL {len(test_results) + 1}/{len(test_results) + 1} TEST GROUPS PASSED.")
