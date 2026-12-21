# Indore Electronics Store — Hybrid RAG Assistant

Complete, tested Retrieval-Augmented Generation (RAG) project for **Indore Electronics Store** addressing Objectives 1–11:
- **36 synthetic departmental documents** (`data/docs/`): Customers (12), Products (12), Orders (12) across `.pdf`, `.docx` (with tables), and `.txt` — including **4 version-conflict pairs (`v1.0` vs `v2.0`)** and **2 exact SHA-256 duplicates**.
- **Modular RAG engine** (`rag_core.py`) & **standalone index builder** (`build_index.py`): PDF (`pypdf` + `PyMuPDF` fallback + header stripping), DOCX table parsing, metadata & conflict detection, sentence-aware overlap chunking, **BM25 Okapi + FAISS `IndexFlatIP` RRF hybrid search**, optional Cross-Encoder re-ranker, and **DPDP Act 2023 + PCI-DSS guardrails** (Aadhaar Verhoeff, PAN, Luhn card, CVV/OTP, out-of-scope abstention).
- **Streamlit Chat UI** (`app.py`): Conversational chat with expandable source text previews, department filters, latest-version toggle, live rebuild button, and **Admin: Versions & Conflicts** tab.
- **60-question Evaluation Suite** (`evaluate.py`, `eval/eval_60_questions.csv`, `eval/eval_60_results.csv`, `eval/eval_summary.json`).
- **Bug-fixed Colab Notebook** (`Rag Project for the Internship.ipynb`) + automated verification tests (`test_pipeline.py`).

## Quick Start
```bash
pip install -r requirements.txt
python generate_corpus.py
python build_index.py --docs data/docs --out index_store --backend tfidf     # or --backend minilm (GPU/Colab)
python evaluate.py
python test_pipeline.py
streamlit run app.py
```

## Measured Local Evaluation (`eval/eval_summary.json` — Offline TF-IDF/BM25 + Extractive Grounded Baseline)
| Metric | Result | Target (Obj 9) |
|--------|--------|----------------|
| Answer Correctness | **57 / 60 (95.0%)** | ≥ 85% |
| Citation Validity | **100.0%** | 100% |
| Hallucination Rate | **1.96% (1 / 51 answered)** | < 5% |
| Version Conflict Resolution (`v2` > `v1`) | **5 / 5 (100%)** | — |
| DPDP / PCI-DSS Guardrail Recall | **5 / 5 (100%)** | — |
| Out-of-Scope Abstention | **4 / 5 (80%)** | — |

> **Transparency Note**: Local CPU evaluation ran with `--backend tfidf` + grounded extractive answer selection because `sentence-transformers` and a GPU LLM are not installed on this local machine. In Google Colab / GPU, pass `--backend minilm` and use the notebook's `Qwen/Qwen2.5-0.5B-Instruct` pipeline (and optional `cross-encoder/ms-marco-MiniLM-L-6-v2` re-ranker) to evaluate the neural stack — note that semantic embeddings also help catch lexical-overlap out-of-scope prompts like `Q54` (stock price query matching `"stock"`/`"price"` in a policy doc).

## Repository Layout
- `Rag Project for the Internship.ipynb` — Bug-fixed Colab notebook (27 cells)
- `rag_core.py` — Shared ingestion, metadata, conflict detection, BM25+FAISS RRF, reranker & guardrails
- `generate_corpus.py` — Reproducible 36-document synthetic store corpus generator
- `build_index.py` — Standalone persistent FAISS + BM25 index builder
- `app.py` — Streamlit chat interface with source previews & Admin conflicts tab
- `evaluate.py` — 60-question benchmark generator and scorer
- `test_pipeline.py` — 9-group automated notebook verification suite
- `data/docs/` — 36 generated synthetic documents
- `index_store/` — Persisted `faiss.index`, `corpus.json`, and `tfidf_encoder.pkl`
- `eval/` — `eval_60_questions.csv`, `eval_60_results.csv`, `eval_summary.json`
