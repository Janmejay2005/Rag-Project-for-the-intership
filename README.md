# Indore Electronics Store — Local Hybrid RAG Assistant

This repository contains the bug-fixed and hardened Google Colab notebook (`Rag Project for the Internship.ipynb`) for the **Indore Electronics Store** Retrieval-Augmented Generation (RAG) internship project, plus an automated verification test suite (`test_pipeline.py`).

## Key Capabilities
- **Multi-format ingestion** (`.pdf`, `.docx`, `.txt`, up to 40 files): `pypdf` with `PyMuPDF` fallback, DOCX table extraction (`doc.tables`), and repeating page header/footer removal.
- **Metadata & version conflict tracking (Objective 8)**: Parses `doc_family`, `department`, `version`, `effective_date`, and `sha256` hash; flags exact duplicates and marks older versions as `superseded`.
- **Sentence-aware overlap chunking**: Preserves decimals/abbreviations and handles oversized sentences safely.
- **Hybrid search**: Normalized cosine-similarity `FAISS IndexFlatIP` (`all-MiniLM-L6-v2`) fused with pure-Python `SimpleBM25Okapi` via Reciprocal Rank Fusion (RRF), persisted to `index_store/`.
- **DPDP Act 2023 & PCI-DSS guardrails**: Aadhaar (Verhoeff checksum), PAN, Payment Card PAN (Luhn checksum), CVV/OTP detection, and low-confidence / out-of-scope refusal.
- **Grounded generation (`Qwen/Qwen2.5-0.5B-Instruct`)**: Uses `return_full_text=False`, stop-marker trimming, explicit inline citation instructions, and empty-document FAQ protection.
- **Interactive Gradio UI**: Ask Questions (with source snippet previews), Summaries, FAQs, and Admin Versions & Conflicts tab.

## Summary of Bugs Fixed from Original Commit (`a781944`)
| ID | Severity | Fix Applied |
|----|----------|-------------|
| B1 | Critical | Fixed `page.xtract_text()` typo in `read_pdf()` and added `PyMuPDF` fallback |
| B2 | Critical | Defined missing `answer_question()` called by `qa_interface()` for `"All"` scope |
| B3 | Critical | Replaced undefined `docs_text` with `docx_text` in `get_summary()` and `get_faqs()` |
| B4 | High | Added `return_full_text=False` and continuation trimming to stop prompt echoing |
| B5 | Medium | Fixed regexes `r's+\n'` → horizontal whitespace and `r'^W+\|\W+$'` → `r'^\W+\|\W+$'` |
| B6 | Medium | Added DOCX table extraction and sentence-aware overlap chunking |
| B7 | Low | Fixed `"You arre"` prompt typo, removed ignored `temperature` warning, switched `fitz` → `pymupdf` |
| B8 | Low | Removed duplicate helpers/unused imports; skipped FAQ generation on empty docs |

## Running the Automated Verification Tests
```bash
python test_pipeline.py
```

## Remaining Items Outside This Notebook
- Upload or generate the full 30–40 synthetic Indore Electronics Store policy/SOP documents in Colab.
- Optionally port the Gradio UI to Streamlit (`app.py`) if required by Objective 7.
- Author and execute the 60-question evaluation benchmark CSV (Objectives 6 & 9) on GPU to log measured accuracy, citation validity, and hallucination rate.
- Record the project demo video (Objective 10).
