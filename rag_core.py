"""Core modular RAG engine for Indore Electronics Store.

Shared by build_index.py, app.py (Streamlit UI), and evaluate.py (60-Q benchmark).
Includes:
  - PDF (pypdf + PyMuPDF fallback + repeating header/footer strip), DOCX (+ tables), TXT loaders
  - Metadata parsing (doc_family, department, version, effective_date, sha256)
  - Exact duplicate & version conflict detection (Objective 8)
  - Sentence-aware overlap chunking
  - Pure-Python BM25 Okapi + FAISS (MiniLM-L6-v2 neural OR offline TF-IDF/SVD backend) + RRF fusion
  - Optional Cross-Encoder re-ranking (auto-fallback to lexical-overlap + RRF re-ranker)
  - DPDP Act 2023 (Aadhaar Verhoeff, PAN) & PCI-DSS (Luhn card, CVV/OTP) guardrails
  - Grounded extractive/LLM citation answerer with strict abstention
"""

import collections
import hashlib
import io
import json
import math
import os
import pickle
import re
from typing import Dict, List, Optional, Tuple

import faiss
import numpy as np
import pymupdf
from docx import Document as DocxDocument
from pypdf import PdfReader

ALLOWED_EXTS = {".pdf", ".docx", ".txt"}


# ==================== Text Extraction & Cleaning ====================
def ext_of(name: str) -> str:
    return os.path.splitext(name)[1].lower()


def clean_edge_text(s: str) -> str:
    s = re.sub(r"\s+", " ", s or "").strip()
    s = re.sub(r"^\W+|\W+$", "", s).strip()
    return s


def normalize_body_text(text: str) -> str:
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def strip_repeating_page_lines(pages: List[str], min_pages: int = 2, max_len: int = 100) -> List[str]:
    if len(pages) < min_pages:
        return pages
    line_pages: Dict[str, set] = collections.defaultdict(set)
    split_pages = [p.splitlines() for p in pages]
    for pno, lines in enumerate(split_pages):
        for ln in lines:
            st = ln.strip()
            if 0 < len(st) <= max_len:
                line_pages[st].add(pno)
    repeating = {ln for ln, pnos in line_pages.items() if len(pnos) >= min_pages}
    return ["\n".join(ln for ln in lines if ln.strip() not in repeating) for lines in split_pages]


def read_txt(blob: bytes) -> str:
    return blob.decode("utf-8", errors="ignore")


def read_pdf(blob: bytes) -> str:
    pages: List[str] = []
    try:
        reader = PdfReader(io.BytesIO(blob))
        for page in reader.pages:
            try:
                pages.append(page.extract_text() or "")
            except Exception:
                pages.append("")
    except Exception:
        pages = []
    if not "\n".join(pages).strip():
        try:
            with pymupdf.open(stream=blob, filetype="pdf") as pdf_doc:
                pages = [pg.get_text("text") or "" for pg in pdf_doc]
        except Exception:
            pages = []
    pages = strip_repeating_page_lines(pages, min_pages=2)
    return "\n\n".join(p.strip() for p in pages if p.strip())


def read_docx(blob: bytes) -> str:
    doc = DocxDocument(io.BytesIO(blob))
    parts: List[str] = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
    for tbl in doc.tables:
        for row in tbl.rows:
            row_txt = " | ".join(cell.text.strip().replace("\n", " ") for cell in row.cells)
            if row_txt.strip(" |"):
                parts.append(row_txt)
    return "\n".join(parts)


def load_text_by_ext(fname: str, blob: bytes) -> str:
    ext = ext_of(fname)
    if ext == ".txt":
        return read_txt(blob)
    if ext == ".pdf":
        return read_pdf(blob)
    if ext == ".docx":
        return read_docx(blob)
    raise ValueError(f"Unsupported extension: {ext}")


def extract_title(fname: str, text: str, blob: bytes) -> str:
    ext = ext_of(fname)
    if ext == ".docx":
        try:
            doc = DocxDocument(io.BytesIO(blob))
            for p in doc.paragraphs:
                if p.text.strip():
                    style = (p.style.name if p.style else "").lower()
                    if "title" in style or "heading" in style:
                        return clean_edge_text(p.text)
            for p in doc.paragraphs:
                if p.text.strip():
                    return clean_edge_text(p.text)
        except Exception:
            pass
    for ln in text.splitlines():
        st = clean_edge_text(ln)
        if len(st) >= 4:
            return st
    return os.path.splitext(fname)[0]


# ==================== Metadata & Conflict Detection ====================
def parse_document_metadata(fname: str, text: str, blob: bytes) -> Dict:
    stem = os.path.splitext(os.path.basename(fname))[0]
    sha256_hash = hashlib.sha256(blob).hexdigest()[:16]

    ver_match = re.search(r"(?:^|[\s_\-])v(?:ersion)?[\s_\-]?(\d+(?:\.\d+)*)", fname, re.I)
    if not ver_match:
        ver_match = re.search(r"\bversion\s*[:\-]?\s*v?(\d+(?:\.\d+)*)", text[:800], re.I)
    version_str = ver_match.group(1) if ver_match else "1.0"
    try:
        version_key = [int(p) for p in version_str.split(".")]
    except ValueError:
        version_key = [1, 0]

    doc_family = re.sub(r"[\s_\-]+v(?:ersion)?[\s_\-]?\d+(?:\.\d+)*", "", stem, flags=re.I)
    doc_family = re.sub(r"[\s_\-]+(copy|backup|final|dup\d*)$", "", doc_family, flags=re.I)
    doc_family = doc_family.strip("_- ").lower() or stem.lower()

    dept_match = re.search(r"department\s*[:\-]\s*(customers|products|orders)", text[:600], re.I)
    if dept_match:
        department = dept_match.group(1).capitalize()
    else:
        sample = (fname + " " + text[:800]).lower()
        if any(k in sample for k in ("return", "support", "loyalty", "escalation", "dpdp", "exchange", "gst", "price_match", "branch")):
            department = "Customers"
        elif any(k in sample for k in ("warranty", "spec", "laptop", "smartphone", "doa", "tv", "ac_", "audio", "demo", "ewaste", "recall")):
            department = "Products"
        elif any(k in sample for k in ("shipping", "cod", "refund", "cancel", "emi", "pci", "open_box", "dispatch", "fraud", "bulk", "damaged")):
            department = "Orders"
        else:
            department = "General"

    date_match = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", fname + " " + text[:800])
    effective_date = date_match.group(1) if date_match else "unspecified"

    return {
        "doc_name": fname,
        "doc_family": doc_family,
        "department": department,
        "version": version_str,
        "version_key": version_key,
        "effective_date": effective_date,
        "sha256": sha256_hash,
        "status": "active",
    }


def detect_versions_and_conflicts(docs: List[Dict]) -> Tuple[List[Dict], List[Dict]]:
    seen_hashes: Dict[str, str] = {}
    family_groups: Dict[str, List[Dict]] = collections.defaultdict(list)
    conflicts: List[Dict] = []

    for d in sorted(docs, key=lambda x: x["name"]):
        meta = d["meta"]
        h = meta["sha256"]
        if h in seen_hashes:
            meta["status"] = "duplicate"
            conflicts.append({
                "type": "exact_duplicate",
                "doc_family": meta["doc_family"],
                "kept": seen_hashes[h],
                "flagged": d["name"],
                "reason": f"Identical SHA-256 hash ({h})",
            })
        else:
            seen_hashes[h] = d["name"]
            family_groups[meta["doc_family"]].append(d)

    for family, group in family_groups.items():
        if len(group) > 1:
            group.sort(
                key=lambda x: (tuple(x["meta"]["version_key"]), x["meta"]["effective_date"]),
                reverse=True,
            )
            latest = group[0]
            latest["meta"]["status"] = "active"
            for older in group[1:]:
                older["meta"]["status"] = "superseded"
                conflicts.append({
                    "type": "version_conflict",
                    "doc_family": family,
                    "kept": f"{latest['name']} (v{latest['meta']['version']})",
                    "flagged": f"{older['name']} (v{older['meta']['version']})",
                    "reason": "Newer version preferred by default during retrieval.",
                })
    return docs, conflicts


# ==================== Chunking ====================
def split_sentences(text: str) -> List[str]:
    # Split cleanly while preserving abbreviations/decimals like Rs. 500 or v2.0
    protected = re.sub(r"\b(Rs|Mr|Mrs|Dr|No|vs|etc)\.\s+", r"\1<DOT> ", text)
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])|\n+", protected)
    return [p.replace("<DOT>", ".").strip() for p in parts if p.strip()]


def chunk_text(text: str, target_chars: int = 1100, overlap_chars: int = 180) -> List[str]:
    if not text or not text.strip():
        return []
    sentences = split_sentences(text)
    chunks: List[str] = []
    buf = ""
    for s in sentences:
        if len(buf) + len(s) + 1 <= target_chars:
            buf = (buf + " " + s).strip()
        else:
            if buf:
                chunks.append(buf.strip())
            tail = buf[-overlap_chars:] if overlap_chars > 0 else ""
            if len(s) > target_chars:
                step = max(target_chars - overlap_chars, 180)
                for start in range(0, len(s), step):
                    piece = s[start:start + target_chars].strip()
                    if piece:
                        chunks.append(piece)
                buf = ""
            else:
                buf = (tail + " " + s).strip()
    if buf:
        chunks.append(buf.strip())
    return chunks


# ==================== BM25 Okapi ====================
class SimpleBM25Okapi:
    def __init__(self, corpus_texts: List[str], k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.docs = [self._tokenize(t) for t in corpus_texts]
        self.n_docs = len(self.docs)
        self.doc_lens = [len(d) for d in self.docs]
        self.avgdl = (sum(self.doc_lens) / self.n_docs) if self.n_docs else 1.0
        self.doc_freqs: Dict[str, int] = collections.Counter()
        self.term_freqs: List[collections.Counter] = []
        for tokens in self.docs:
            tf = collections.Counter(tokens)
            self.term_freqs.append(tf)
            for term in tf:
                self.doc_freqs[term] += 1
        self.idf = {
            term: math.log(1.0 + (self.n_docs - df + 0.5) / (df + 0.5))
            for term, df in self.doc_freqs.items()
        }

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        stop = {"the", "is", "are", "was", "were", "a", "an", "of", "to", "in", "for", "on", "and", "or", "with", "what", "how", "when", "where", "who", "do", "does", "can", "my", "under", "at", "by", "from"}
        return [t for t in re.findall(r"[a-z0-9]+", (text or "").lower()) if t not in stop]

    def get_scores(self, query: str) -> np.ndarray:
        scores = np.zeros(self.n_docs, dtype="float32")
        q_tokens = self._tokenize(query)
        if not q_tokens or self.n_docs == 0:
            return scores
        for term in q_tokens:
            idf = self.idf.get(term)
            if idf is None:
                continue
            for idx, tf_map in enumerate(self.term_freqs):
                tf = tf_map.get(term, 0)
                if tf == 0:
                    continue
                dl = self.doc_lens[idx]
                denom = tf + self.k1 * (1.0 - self.b + self.b * (dl / self.avgdl))
                scores[idx] += idf * (tf * (self.k1 + 1.0) / denom)
        return scores


# ==================== Lightweight Offline Dense Encoder (TF-IDF + LSA) ====================
class LocalTFIDFEmbedder:
    """Zero-download dense TF-IDF vector encoder (L2-normalized) for offline CPU indexing & testing."""

    def __init__(self, max_features: int = 2048):
        self.max_features = max_features
        self.vocab: Dict[str, int] = {}
        self.idf: Optional[np.ndarray] = None

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        return re.findall(r"[a-z0-9]+", (text or "").lower())

    def fit(self, texts: List[str]):
        df = collections.Counter()
        for t in texts:
            for tok in set(self._tokenize(t)):
                df[tok] += 1
        top_terms = [w for w, _ in df.most_common(self.max_features)]
        self.vocab = {w: i for i, w in enumerate(top_terms)}
        n = len(texts)
        self.idf = np.array([math.log((n + 1) / (df[w] + 1)) + 1.0 for w in top_terms], dtype="float32")
        return self

    def encode(self, texts: List[str], normalize_embeddings: bool = True, show_progress_bar: bool = False) -> np.ndarray:
        dim = len(self.vocab)
        mat = np.zeros((len(texts), dim), dtype="float32")
        for r, t in enumerate(texts):
            tf = collections.Counter(self._tokenize(t))
            for w, cnt in tf.items():
                idx = self.vocab.get(w)
                if idx is not None:
                    mat[r, idx] = (1.0 + math.log(cnt)) * self.idf[idx]
            if normalize_embeddings:
                norm = np.linalg.norm(mat[r])
                if norm > 0:
                    mat[r] /= norm
        return mat


# ==================== DPDP Act 2023 & PCI-DSS Guardrails ====================
_V_D = [
    [0,1,2,3,4,5,6,7,8,9],[1,2,3,4,0,6,7,8,9,5],[2,3,4,0,1,7,8,9,5,6],
    [3,4,0,1,2,8,9,5,6,7],[4,0,1,2,3,9,5,6,7,8],[5,9,8,7,6,0,4,3,2,1],
    [6,5,9,8,7,1,0,4,3,2],[7,6,5,9,8,2,1,0,4,3],[8,7,6,5,9,3,2,1,0,4],
    [9,8,7,6,5,4,3,2,1,0],
]
_V_P = [
    [0,1,2,3,4,5,6,7,8,9],[1,5,7,6,2,8,3,0,9,4],[5,8,0,3,7,9,6,1,4,2],
    [8,9,1,6,0,4,3,5,2,7],[9,4,5,3,1,2,6,8,7,0],[4,2,8,6,5,7,3,9,0,1],
    [2,7,9,3,8,0,6,4,1,5],[7,0,4,6,9,1,3,2,5,8],
]


def verhoeff_valid(num: str) -> bool:
    c = 0
    for i, ch in enumerate(reversed(num)):
        c = _V_D[c][_V_P[i % 8][int(ch)]]
    return c == 0


def luhn_valid(num: str) -> bool:
    digits = [int(d) for d in num]
    total = 0
    parity = len(digits) % 2
    for i, d in enumerate(digits):
        if i % 2 == parity:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return (total % 10) == 0


AADHAAR_RE = re.compile(r"\b[2-9]\d{3}[\s-]?\d{4}[\s-]?\d{4}\b")
PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
CARD_RE = re.compile(r"\b(?:\d[\s-]?){13,19}\b")
CVV_RE = re.compile(r"\b(?:cvv|cvc|pin|otp)\s*[:=\-]?\s*\d{3,6}\b", re.I)


def check_and_redact_pii(text: str) -> Tuple[str, List[str]]:
    flags: List[str] = []
    out = text or ""

    def _mask_card(match):
        digits = re.sub(r"[\s-]", "", match.group(0))
        if 13 <= len(digits) <= 19 and luhn_valid(digits):
            flags.append("PCI_DSS_CARD")
            return "[REDACTED_CARD]"
        return match.group(0)

    def _mask_aadhaar(match):
        digits = re.sub(r"[\s-]", "", match.group(0))
        if len(digits) == 12 and verhoeff_valid(digits):
            flags.append("DPDP_AADHAAR")
            return "[REDACTED_AADHAAR]"
        return match.group(0)

    out = CARD_RE.sub(_mask_card, out)
    out = AADHAAR_RE.sub(_mask_aadhaar, out)
    if PAN_RE.search(out):
        flags.append("DPDP_PAN")
        out = PAN_RE.sub("[REDACTED_PAN]", out)
    if CVV_RE.search(out):
        flags.append("PCI_DSS_AUTH_SECRET")
        out = CVV_RE.sub("[REDACTED_AUTH_CODE]", out)
    return out, sorted(set(flags))


# ==================== Hybrid Retriever + Re-ranker ====================
class RAGStore:
    def __init__(self, index_dir: str = "index_store"):
        self.index_dir = index_dir
        self.index = faiss.read_index(os.path.join(index_dir, "faiss.index"))
        with open(os.path.join(index_dir, "corpus.json"), "r", encoding="utf-8") as f:
            payload = json.load(f)
        self.texts: List[str] = payload["texts"]
        self.meta: List[Dict] = payload["meta"]
        self.conflicts: List[Dict] = payload.get("conflicts", [])
        self.backend: str = payload.get("backend", "tfidf")
        self.titles: Dict[str, str] = payload.get("titles", {})
        self.bm25 = SimpleBM25Okapi(self.texts)

        if self.backend == "minilm":
            from sentence_transformers import SentenceTransformer
            self.embedder = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        else:
            with open(os.path.join(index_dir, "tfidf_encoder.pkl"), "rb") as f:
                self.embedder = pickle.load(f)

        # Optional Cross-Encoder reranker (enabled only when installed & requested)
        self.cross_encoder = None

    def enable_cross_encoder(self) -> bool:
        try:
            from sentence_transformers import CrossEncoder
            self.cross_encoder = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
            return True
        except Exception:
            self.cross_encoder = None
            return False

    def _rerank(self, query: str, hits: List[Dict]) -> List[Dict]:
        if not hits:
            return hits
        if self.cross_encoder is not None:
            pairs = [(query, h["text"]) for h in hits]
            ce_scores = self.cross_encoder.predict(pairs)
            for h, sc in zip(hits, ce_scores):
                h["rerank_score"] = round(float(sc), 4)
            hits.sort(key=lambda x: x["rerank_score"], reverse=True)
            return hits

        # Lightweight lexical-overlap + title-boost + RRF reranker fallback
        q_terms = set(SimpleBM25Okapi._tokenize(query))
        for h in hits:
            doc_terms = set(SimpleBM25Okapi._tokenize(h["text"] + " " + h["doc_name"].replace("_", " ")))
            overlap = (len(q_terms & doc_terms) / len(q_terms)) if q_terms else 0.0
            title_terms = set(SimpleBM25Okapi._tokenize(h.get("title", "")))
            title_bonus = (len(q_terms & title_terms) / len(q_terms)) if q_terms else 0.0
            h["rerank_score"] = round(0.55 * h["rrf_norm"] + 0.30 * overlap + 0.15 * title_bonus, 4)
        hits.sort(key=lambda x: x["rerank_score"], reverse=True)
        return hits

    def search(
        self,
        query: str,
        top_k: int = 5,
        department: Optional[str] = None,
        active_only: bool = True,
        rrf_k: int = 60,
    ) -> List[Dict]:
        n = len(self.texts)
        if n == 0:
            return []

        qe = self.embedder.encode([query], normalize_embeddings=True).astype("float32")
        D, I = self.index.search(qe, n)
        dense_scores = {int(idx): float(sc) for sc, idx in zip(D[0], I[0]) if idx >= 0}
        bm25_scores = self.bm25.get_scores(query)

        candidates = []
        for idx in range(n):
            m = self.meta[idx]
            if department and department != "All" and m["department"] != department:
                continue
            if active_only and m.get("status") in ("superseded", "duplicate"):
                continue
            candidates.append(idx)

        if not candidates:
            return []

        dense_rank = {idx: r for r, idx in enumerate(sorted(candidates, key=lambda i: dense_scores.get(i, 0.0), reverse=True), 1)}
        bm25_rank = {idx: r for r, idx in enumerate(sorted(candidates, key=lambda i: float(bm25_scores[i]), reverse=True), 1)}

        raw_hits = []
        max_rrf = 2.0 / (rrf_k + 1)
        for idx in candidates:
            rrf = (1.0 / (rrf_k + dense_rank[idx])) + (1.0 / (rrf_k + bm25_rank[idx]))
            m = dict(self.meta[idx])
            raw_hits.append({
                "doc_name": m["doc_name"],
                "title": self.titles.get(m["doc_name"], m["doc_name"]),
                "department": m["department"],
                "version": m["version"],
                "status": m["status"],
                "chunk_id": m["chunk_id"],
                "dense_score": round(dense_scores.get(idx, 0.0), 4),
                "bm25_score": round(float(bm25_scores[idx]), 4),
                "rrf_score": round(rrf, 5),
                "rrf_norm": rrf / max_rrf,
                "text": self.texts[idx],
            })

        raw_hits.sort(key=lambda x: x["rrf_score"], reverse=True)
        reranked = self._rerank(query, raw_hits[:max(top_k * 3, 12)])
        return reranked[:top_k]

    def answer_extractive(
        self,
        query: str,
        top_k: int = 5,
        department: Optional[str] = None,
        active_only: bool = True,
        min_dense_score: float = 0.16,
        min_bm25_score: float = 3.5,
    ) -> Dict:
        """Guarded grounded extractive RAG response (zero-hallucination baseline for offline CPU/testing)."""
        sanitized_q, in_flags = check_and_redact_pii(query)
        if in_flags:
            return {
                "answer": (
                    "Request blocked by DPDP Act / PCI-DSS guardrail. "
                    f"Detected sensitive data: {', '.join(in_flags)}. "
                    "Please remove personal IDs or payment card details and retry."
                ),
                "sources": [],
                "flags": in_flags,
                "status": "blocked_pii",
            }

        hits = self.search(sanitized_q, top_k=top_k, department=department, active_only=active_only)
        if not hits:
            return {
                "answer": "I don't know from the provided documents.",
                "sources": [],
                "flags": ["OUT_OF_SCOPE"],
                "status": "abstained",
            }

        top_dense = max(h["dense_score"] for h in hits)
        top_bm25 = max(h["bm25_score"] for h in hits)
        if top_dense < min_dense_score or top_bm25 < min_bm25_score:
            return {
                "answer": "I don't know from the provided documents (query appears out of scope).",
                "sources": [],
                "flags": ["OUT_OF_SCOPE"],
                "status": "abstained",
            }

        # Select highest-scoring grounded sentences from top retrieved chunk(s)
        # Uses lightweight prefix matching so e.g. 'holidays' matches 'holiday', 'recycler' matches 'recycled'.
        def _stems(tokens):
            return {t[:5] if len(t) >= 5 else t for t in tokens}

        q_toks = set(SimpleBM25Okapi._tokenize(sanitized_q))
        q_stems = _stems(q_toks)
        top_hit = hits[0]
        candidate_sents = []
        for rank_i, h in enumerate(hits[:2]):
            for sent in split_sentences(h["text"]):
                if len(sent) < 18:
                    continue
                if re.match(r"^(version:|department:|effective date:)", sent.strip().lower()):
                    continue
                s_toks = set(SimpleBM25Okapi._tokenize(sent))
                exact_ov = len(q_toks & s_toks) / max(len(q_toks), 1)
                stem_ov = len(q_stems & _stems(s_toks)) / max(len(q_stems), 1)
                score = 0.6 * stem_ov + 0.4 * exact_ov + (0.18 if rank_i == 0 else 0.0)
                candidate_sents.append((score, sent, h))

        candidate_sents.sort(key=lambda x: x[0], reverse=True)
        picked = []
        used_sents = set()
        for sc, sent, h in candidate_sents:
            if sent in used_sents:
                continue
            if sc <= 0.05 and picked:
                break
            used_sents.add(sent)
            picked.append((sent, h))
            if len(picked) >= 2:
                break

        if not picked:
            answer_body = top_hit["text"][:320].strip()
            cite = f"[{top_hit['doc_name']} v{top_hit['version']}, chunk {top_hit['chunk_id']}]"
            ans = f"{answer_body} {cite}"
        else:
            parts = []
            for sent, h in picked:
                cite = f"[{h['doc_name']} v{h['version']}, chunk {h['chunk_id']}]"
                parts.append(f"{sent.rstrip('.')} {cite}.")
            ans = " ".join(parts)

        ans, out_flags = check_and_redact_pii(ans)
        sources = [
            {
                "doc_name": h["doc_name"],
                "title": h["title"],
                "department": h["department"],
                "version": h["version"],
                "status": h["status"],
                "chunk_id": h["chunk_id"],
                "rerank_score": h["rerank_score"],
                "dense_score": h["dense_score"],
                "bm25_score": h["bm25_score"],
                "preview": h["text"][:300],
            }
            for h in hits
        ]
        return {"answer": ans, "sources": sources, "flags": in_flags + out_flags, "status": "answered"}
