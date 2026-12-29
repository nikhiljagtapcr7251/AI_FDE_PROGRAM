from __future__ import annotations

import json
import math
import re
import threading
from collections import Counter
from io import BytesIO
from pathlib import Path
from typing import Any

from app.errors import RetrievalError
from app.schemas import DocumentCreateRequest, DocumentRecord, SourceReference

_TOKEN_RE = re.compile(r"[a-z0-9]{2,}")
_STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "can",
    "for",
    "from",
    "have",
    "how",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "our",
    "that",
    "the",
    "their",
    "this",
    "to",
    "use",
    "want",
    "we",
    "with",
}


def tokenize(text: str) -> list[str]:
    return [tok for tok in _TOKEN_RE.findall(text.casefold()) if tok not in _STOP_WORDS]


def chunk_text(text: str, *, chunk_size: int = 700, overlap: int = 120) -> list[str]:
    cleaned = " ".join(text.split())
    if len(cleaned) <= chunk_size:
        return [cleaned] if cleaned else []
    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(len(cleaned), start + chunk_size)
        chunks.append(cleaned[start:end])
        if end == len(cleaned):
            break
        start = max(0, end - overlap)
    return chunks


def extract_text_from_upload(filename: str, data: bytes) -> str:
    """Extract readable text from .txt, .md, .json, or .pdf uploads."""
    lower = filename.lower()
    if lower.endswith(".pdf"):
        try:
            from pypdf import PdfReader

            reader = PdfReader(BytesIO(data))
            pages = [page.extract_text() or "" for page in reader.pages]
            text = "\n\n".join(p.strip() for p in pages if p.strip())
            if not text:
                raise ValueError("PDF contained no extractable text.")
            return text
        except Exception as exc:
            raise ValueError(f"Unable to parse PDF file: {exc}") from exc

    if lower.endswith((".txt", ".md", ".markdown")):
        return data.decode("utf-8", errors="replace").strip()

    if lower.endswith(".json"):
        parsed = json.loads(data.decode("utf-8", errors="replace"))
        return json.dumps(parsed, indent=2)

    raise ValueError("Unsupported file type. Allowed formats: .pdf, .txt, .md, .json.")


class RAGPipeline:
    """Hybrid trust-aware RAG pipeline supporting local TF-IDF and optional ChromaDB."""

    def __init__(
        self,
        knowledge_base_path: Path,
        *,
        backend: str = "local",
        min_score: float = 0.08,
        persist_dir: Path | None = None,
        embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2",
        ollama_base_url: str = "http://localhost:11434",
        ollama_embedding_model: str = "embeddinggemma:latest",
        ollama_timeout_seconds: float = 60.0,
    ) -> None:
        self.knowledge_base_path = knowledge_base_path
        self.backend = backend if backend in {"local", "chroma", "ollama"} else "local"
        self.min_score = min_score
        self.persist_dir = persist_dir
        self.embedding_model = embedding_model
        self.ollama_base_url = ollama_base_url
        self.ollama_embedding_model = ollama_embedding_model
        self.ollama_timeout_seconds = ollama_timeout_seconds
        self._lock = threading.RLock()
        self._documents: dict[str, DocumentRecord] = {}
        self._idf: dict[str, float] = {}
        self._doc_vectors: dict[str, dict[str, float]] = {}
        self._dense_vectors: dict[str, list[float]] = {}
        self._chroma_store: Any = None
        self.load_initial_documents()

    def load_initial_documents(self) -> None:
        with self._lock:
            self._documents.clear()
            if self.knowledge_base_path.exists():
                raw = json.loads(self.knowledge_base_path.read_text(encoding="utf-8"))
                for item in raw:
                    record = DocumentRecord(**item)
                    self._documents[record.source_id] = record
            self._rebuild_index()

    def _rebuild_index(self) -> None:
        """Build normalized TF-IDF vectors over all stored documents."""
        doc_tokens: dict[str, list[str]] = {}
        df: Counter[str] = Counter()
        for sid, doc in self._documents.items():
            full_text = f"{doc.title} {doc.title} {doc.category} {' '.join(doc.channels)} {doc.content}"
            toks = tokenize(full_text)
            doc_tokens[sid] = toks
            for term in set(toks):
                df[term] += 1

        total_docs = max(len(self._documents), 1)
        self._idf = {
            term: math.log((1 + total_docs) / (1 + count)) + 1.0
            for term, count in df.items()
        }

        self._doc_vectors = {}
        for sid, toks in doc_tokens.items():
            tf = Counter(toks)
            weights = {
                term: (1.0 + math.log(freq)) * self._idf.get(term, 1.0)
                for term, freq in tf.items()
            }
            norm = math.sqrt(sum(v * v for v in weights.values())) or 1.0
            self._doc_vectors[sid] = {t: v / norm for t, v in weights.items()}

        if self.backend == "chroma":
            self._try_init_chroma()
        elif self.backend == "ollama":
            self._try_init_ollama_embeddings()

    def _try_init_ollama_embeddings(self) -> None:
        """Compute and persist dense embeddings via local Ollama (e.g. embeddinggemma)."""
        try:
            import ollama

            cache_path: Path | None = None
            cached: dict[str, dict[str, Any]] = {}
            if self.persist_dir is not None:
                self.persist_dir.mkdir(parents=True, exist_ok=True)
                cache_path = self.persist_dir / "ollama_vectors.json"
                if cache_path.exists():
                    cached = json.loads(cache_path.read_text(encoding="utf-8"))

            client = ollama.Client(
                host=self.ollama_base_url, timeout=self.ollama_timeout_seconds
            )
            dense: dict[str, list[float]] = {}
            to_embed_ids: list[str] = []
            to_embed_texts: list[str] = []
            to_embed_sigs: list[str] = []

            for sid, doc in self._documents.items():
                if not doc.trusted:
                    continue
                text = f"{doc.title}\n{doc.category}\n{' '.join(doc.channels)}\n{doc.content}"
                sig = f"{self.ollama_embedding_model}:{doc.version}:{len(text)}"
                entry = cached.get(sid)
                if entry and entry.get("sig") == sig and entry.get("vec"):
                    dense[sid] = [float(x) for x in entry["vec"]]
                else:
                    to_embed_ids.append(sid)
                    to_embed_texts.append(text)
                    to_embed_sigs.append(sig)

            if to_embed_texts:
                resp = client.embed(
                    model=self.ollama_embedding_model, input=to_embed_texts
                )
                for sid, sig, vec in zip(
                    to_embed_ids, to_embed_sigs, resp.embeddings, strict=True
                ):
                    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
                    normalized = [float(v) / norm for v in vec]
                    dense[sid] = normalized
                    cached[sid] = {"sig": sig, "vec": normalized}
                if cache_path is not None:
                    cache_path.write_text(json.dumps(cached), encoding="utf-8")

            self._dense_vectors = dense
        except Exception:
            self._dense_vectors = {}
            self.backend = "local"

    def _try_init_chroma(self) -> None:
        """Attempt to initialize ChromaDB vector store; degrade cleanly to local TF-IDF."""
        try:
            from langchain_chroma import Chroma
            from langchain_core.documents import Document
            from langchain_huggingface import HuggingFaceEmbeddings

            embeddings = HuggingFaceEmbeddings(model_name=self.embedding_model)
            docs = []
            for rec in self._documents.values():
                if not rec.trusted:
                    continue
                for idx, chunk in enumerate(chunk_text(rec.content)):
                    docs.append(
                        Document(
                            page_content=chunk,
                            metadata={
                                "source_id": rec.source_id,
                                "title": rec.title,
                                "category": rec.category,
                                "version": rec.version,
                                "chunk": idx,
                            },
                        )
                    )
            kwargs: dict[str, Any] = {
                "documents": docs,
                "embedding": embeddings,
                "collection_name": "cxone-capstone-rag",
            }
            if self.persist_dir is not None:
                self.persist_dir.mkdir(parents=True, exist_ok=True)
                kwargs["persist_directory"] = str(self.persist_dir)
            self._chroma_store = Chroma.from_documents(**kwargs)
        except Exception:
            self._chroma_store = None
            self.backend = "local"

    def list_documents(self) -> list[DocumentRecord]:
        with self._lock:
            return sorted(self._documents.values(), key=lambda d: d.source_id)

    def get_document(self, source_id: str) -> DocumentRecord | None:
        with self._lock:
            return self._documents.get(source_id)

    def add_document(self, request: DocumentCreateRequest) -> DocumentRecord:
        record = DocumentRecord(
            source_id=request.source_id,
            title=request.title,
            category=request.category,
            channels=request.channels,
            version=request.version,
            trusted=request.trusted,
            content=request.content,
        )
        with self._lock:
            self._documents[record.source_id] = record
            self._rebuild_index()
        return record

    def delete_document(self, source_id: str) -> bool:
        with self._lock:
            existed = self._documents.pop(source_id, None) is not None
            if existed:
                self._rebuild_index()
            return existed

    def _cosine_score(
        self, query_vec: dict[str, float], doc_vec: dict[str, float]
    ) -> float:
        return sum(
            weight * doc_vec.get(term, 0.0) for term, weight in query_vec.items()
        )

    def search(
        self,
        query: str,
        *,
        channels: list[str] | None = None,
        top_k: int = 4,
        include_untrusted: bool = False,
        simulate_failure: bool = False,
    ) -> tuple[list[SourceReference], int]:
        """Return ranked citations plus count of untrusted documents filtered out."""
        if simulate_failure:
            raise RetrievalError(
                "Simulated retrieval backend outage: knowledge index is temporarily unavailable."
            )

        with self._lock:
            if not self._documents:
                return [], 0

            channel_set = {c.casefold() for c in (channels or []) if c.strip()}
            excluded_untrusted = 0

            # Optional Ollama dense semantic search when enabled & ready.
            if self.backend == "ollama" and self._dense_vectors:
                try:
                    import ollama

                    client = ollama.Client(
                        host=self.ollama_base_url, timeout=self.ollama_timeout_seconds
                    )
                    q_resp = client.embed(
                        model=self.ollama_embedding_model, input=[query]
                    )
                    q_raw = q_resp.embeddings[0]
                    q_norm = math.sqrt(sum(v * v for v in q_raw)) or 1.0
                    q_dense = [float(v) / q_norm for v in q_raw]
                    q_toks_set = set(tokenize(query))

                    dense_scored: list[SourceReference] = []
                    for sid, doc in self._documents.items():
                        if not doc.trusted and not include_untrusted:
                            excluded_untrusted += 1
                            continue
                        d_vec = self._dense_vectors.get(sid)
                        if not d_vec or len(d_vec) != len(q_dense):
                            continue
                        sim = sum(a * b for a, b in zip(q_dense, d_vec, strict=False))
                        doc_channels = {c.casefold() for c in doc.channels}
                        boost = 0.0
                        if channel_set and doc_channels:
                            boost = min(
                                0.08, 0.03 * len(channel_set.intersection(doc_channels))
                            )
                        final_score = max(0.0, min(1.0, sim + boost))
                        if sim >= max(0.25, self.min_score):
                            dense_scored.append(
                                SourceReference(
                                    source_id=doc.source_id,
                                    title=doc.title,
                                    category=doc.category,
                                    version=doc.version,
                                    score=round(final_score, 4),
                                    excerpt=self._best_excerpt(doc.content, q_toks_set),
                                )
                            )
                    dense_scored.sort(key=lambda s: (-s.score, s.source_id))
                    return dense_scored[:top_k], excluded_untrusted
                except Exception:
                    # Gracefully fall through to local TF-IDF retrieval.
                    pass

            # Optional ChromaDB dense search when explicitly enabled & loaded.
            if self.backend == "chroma" and self._chroma_store is not None:
                try:
                    results = self._chroma_store.similarity_search_with_score(
                        query, k=top_k * 2
                    )
                    dedup: dict[str, SourceReference] = {}
                    for doc, distance in results:
                        sid = str(doc.metadata.get("source_id", "unknown"))
                        record = self._documents.get(sid)
                        if record is None:
                            continue
                        if not record.trusted and not include_untrusted:
                            excluded_untrusted += 1
                            continue
                        score = max(0.0, min(1.0, 1.0 / (1.0 + float(distance))))
                        if sid not in dedup or score > dedup[sid].score:
                            dedup[sid] = SourceReference(
                                source_id=record.source_id,
                                title=record.title,
                                category=record.category,
                                version=record.version,
                                score=round(score, 4),
                                excerpt=doc.page_content[:280],
                            )
                    ranked_chroma = sorted(
                        dedup.values(), key=lambda s: (-s.score, s.source_id)
                    )
                    return ranked_chroma[:top_k], excluded_untrusted
                except Exception:
                    # Gracefully fall through to local TF-IDF retrieval.
                    pass

            q_toks = tokenize(query)
            if not q_toks:
                return [], 0

            tf = Counter(q_toks)
            q_weights = {
                term: (1.0 + math.log(freq)) * self._idf.get(term, 1.0)
                for term, freq in tf.items()
            }
            q_norm = math.sqrt(sum(v * v for v in q_weights.values())) or 1.0
            q_vec = {t: v / q_norm for t, v in q_weights.items()}

            scored: list[SourceReference] = []
            for sid, doc in self._documents.items():
                if not doc.trusted and not include_untrusted:
                    excluded_untrusted += 1
                    continue

                base = self._cosine_score(q_vec, self._doc_vectors.get(sid, {}))
                # Gentle channel alignment boost when requested channels overlap.
                doc_channels = {c.casefold() for c in doc.channels}
                channel_boost = 0.0
                if channel_set and doc_channels:
                    overlap = len(channel_set.intersection(doc_channels))
                    if overlap:
                        channel_boost = min(0.12, 0.04 * overlap)

                final_score = min(1.0, base + channel_boost)
                if base > 0.0 and final_score >= self.min_score:
                    excerpt = self._best_excerpt(doc.content, set(q_toks))
                    scored.append(
                        SourceReference(
                            source_id=doc.source_id,
                            title=doc.title,
                            category=doc.category,
                            version=doc.version,
                            score=round(final_score, 4),
                            excerpt=excerpt,
                        )
                    )

            scored.sort(key=lambda s: (-s.score, s.source_id))
            return scored[:top_k], excluded_untrusted

    @staticmethod
    def _best_excerpt(content: str, query_terms: set[str], max_len: int = 260) -> str:
        sentences = re.split(r"(?<=[.!?])\s+", content.strip())
        if not sentences:
            return content[:max_len]
        best = max(
            sentences,
            key=lambda s: sum(1 for tok in tokenize(s) if tok in query_terms),
        )
        return best[:max_len]
