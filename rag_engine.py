"""
rag_engine.py - Mesin RAG untuk UNY Smart Assistant (USA-RAG)

Alur:
  dokumen (PDF/DOCX/TXT) -> parsing per halaman -> chunking berbasis kalimat
  dengan overlap -> embedding (sentence-transformers, dinormalisasi) ->
  FAISS IndexFlatL2 -> pencarian + distance threshold -> prompt grounded -> LLM

Catatan teknis:
  * Vektor dinormalisasi, sehingga jarak L2 kuadrat d = 2 - 2*cos  ->  cos = 1 - d/2.
    Nilai "relevansi" yang ditampilkan di UI adalah cos (dalam persen).
  * Embedding per dokumen di-cache berdasarkan hash SHA-256 file + model + parameter
    chunking, jadi Re-Index biasa hanya membaca cache (cepat). Gunakan force=True
    untuk menghitung ulang semuanya.
  * Lock terpisah untuk encode embedding dan panggilan LLM supaya inference
    aman ketika Flask berjalan multi-thread.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

import numpy as np
import requests

try:
    import faiss
except ImportError:  # FAISS opsional: tanpa FAISS dipakai indeks NumPy (hasil identik, lebih lambat)
    faiss = None

log = logging.getLogger("usa-rag")
if faiss is None:
    log.warning("faiss tidak terpasang; memakai indeks NumPy. Instal faiss-cpu untuk performa terbaik.")


class NumpyL2Index:
    """Pengganti minimal faiss.IndexFlatL2: jarak L2 kuadrat, brute force."""

    def __init__(self, dim: int, matrix: Optional[np.ndarray] = None):
        self.d = dim
        self.matrix = matrix if matrix is not None else np.empty((0, dim), dtype="float32")

    @property
    def ntotal(self) -> int:
        return int(self.matrix.shape[0])

    def add(self, mat: np.ndarray) -> None:
        self.matrix = np.vstack([self.matrix, mat.astype("float32")])

    def search(self, q: np.ndarray, k: int):
        diff = self.matrix[None, :, :] - q[:, None, :]
        dist = np.einsum("qnd,qnd->qn", diff, diff)
        order = np.argsort(dist, axis=1)[:, :k]
        return np.take_along_axis(dist, order, axis=1), order


def new_index(dim: int):
    return faiss.IndexFlatL2(dim) if faiss is not None else NumpyL2Index(dim)

# --------------------------------------------------------------------------- #
# Konstanta domain UNY
# --------------------------------------------------------------------------- #
ALL_DOCS = "Semua Dokumen"
DOC_CATEGORIES = [
    "Peraturan Akademik",
    "Beasiswa & UKT",
    "Panduan Skripsi/Tugas Akhir",
    "Informasi Kemahasiswaan & Ormawa",
]
CATEGORIES = [ALL_DOCS] + DOC_CATEGORIES
UNITS = ["Rektorat", "BAAK", "Kemahasiswaan", "Fakultas"]
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


class DuplicateDocumentError(Exception):
    pass


class EmptyDocumentError(Exception):
    pass


class LLMUnavailable(Exception):
    pass


class EmbeddingUnavailable(Exception):
    pass


# --------------------------------------------------------------------------- #
# Konfigurasi (bisa di-override lewat environment variable)
# --------------------------------------------------------------------------- #
class RAGConfig:
    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = Path(os.getenv("USA_DATA_DIR", BASE_DIR / "data"))
    UPLOAD_DIR = DATA_DIR / "uploads"
    INDEX_DIR = DATA_DIR / "index"
    CACHE_DIR = DATA_DIR / "cache"
    REGISTRY_PATH = DATA_DIR / "documents.json"

    EMBED_MODEL = os.getenv("EMBED_MODEL", "paraphrase-multilingual-mpnet-base-v2")
    # Model default hanya memotong input di 128 token; naikkan agar chunk ~900 karakter muat.
    MAX_SEQ_LENGTH = int(os.getenv("MAX_SEQ_LENGTH", "384"))
    # "sentence-transformers" (lokal, perlu torch/scipy) atau "ollama" (tanpa torch/scipy).
    # Jika sentence-transformers gagal dimuat, otomatis beralih ke ollama.
    EMBED_BACKEND = os.getenv("EMBED_BACKEND", "sentence-transformers")
    OLLAMA_EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "bge-m3")  # multibahasa, mendukung Indonesia

    CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "900"))        # karakter
    CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "150"))  # karakter
    TOP_K = int(os.getenv("TOP_K", "4"))
    # Batas jarak L2 kuadrat pada vektor ternormalisasi (1.15 ~ cosine >= 0.425).
    # Turunkan untuk jawaban lebih ketat, naikkan jika terlalu sering "tidak ditemukan".
    MAX_DISTANCE = float(os.getenv("MAX_DISTANCE", "1.15"))

    LLM_BACKEND = os.getenv("LLM_BACKEND", "ollama")  # "ollama" | "openai"
    LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "180"))
    OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
    OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    @property
    def llm_name(self) -> str:
        return self.OLLAMA_MODEL if self.LLM_BACKEND == "ollama" else self.OPENAI_MODEL


# --------------------------------------------------------------------------- #
# Parsing dokumen
# --------------------------------------------------------------------------- #
def _clean(text: str) -> str:
    text = text.replace("\x00", " ").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def parse_file(path: Path) -> list[tuple[Optional[int], str]]:
    """Mengembalikan daftar (nomor_halaman | None, teks)."""
    ext = path.suffix.lower()
    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        return [(i + 1, _clean(page.extract_text() or "")) for i, page in enumerate(reader.pages)]
    if ext == ".docx":
        import docx

        d = docx.Document(str(path))
        parts = [p.text for p in d.paragraphs if p.text.strip()]
        for table in d.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells]
                if any(cells):
                    parts.append(" | ".join(cells))
        return [(None, _clean("\n".join(parts)))]
    if ext == ".txt":
        raw = path.read_bytes()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("latin-1")
        return [(None, _clean(text))]
    raise ValueError(f"Format tidak didukung: {ext}")


# --------------------------------------------------------------------------- #
# Chunking dengan overlap (berbasis kalimat / butir pasal)
# --------------------------------------------------------------------------- #
_SPLIT = re.compile(
    r"(?<=[.!?;:])\s+"                                  # akhir kalimat
    r"|\n{2,}"                                          # paragraf
    r"|\n(?=\s*(?:Pasal|BAB|Bagian|Ayat|\(\d+\)|\d+\.|[a-z]\.)\s)"  # butir/pasal
)


def chunk_text(text: str, size: int = 900, overlap: int = 150) -> list[str]:
    units: list[str] = []
    for sent in (s.strip() for s in _SPLIT.split(text) if s and s.strip()):
        while len(sent) > size:  # kalimat super panjang dipecah paksa
            cut = sent.rfind(" ", 0, size)
            cut = cut if cut > size * 0.5 else size
            units.append(sent[:cut].strip())
            sent = sent[cut:].strip()
        if sent:
            units.append(sent)

    chunks: list[str] = []
    cur: list[str] = []
    cur_len = 0
    for u in units:
        if cur and cur_len + len(u) + 1 > size:
            chunks.append(" ".join(cur))
            keep: list[str] = []
            kept = 0
            for prev in reversed(cur):  # ambil ekor chunk sebagai overlap
                if kept + len(prev) + 1 > overlap:
                    break
                keep.insert(0, prev)
                kept += len(prev) + 1
            cur, cur_len = keep, kept
        cur.append(u)
        cur_len += len(u) + 1
    if cur:
        chunks.append(" ".join(cur))
    return [c for c in chunks if len(c) >= 30]


# --------------------------------------------------------------------------- #
# Utilitas
# --------------------------------------------------------------------------- #
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _write_json(path: Path, data) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def _read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def _best_excerpt(text: str, question: str, limit: int = 320) -> tuple[str, bool]:
    """Pilih kalimat dengan tumpang-tindih kata kunci terbanyak sebagai kutipan relevan."""
    words = {w for w in re.findall(r"\w+", question.lower()) if len(w) > 3}
    sents = [s.strip() for s in _SPLIT.split(text) if s and s.strip()]
    if not sents:
        return text[:limit], len(text) > limit
    best = max(sents, key=lambda s: len(words & set(re.findall(r"\w+", s.lower()))))
    if len(best) <= limit:
        return best, False
    cut = best.rfind(" ", 0, limit)
    return best[: cut if cut > 0 else limit], True


# --------------------------------------------------------------------------- #
# Prompt grounded
# --------------------------------------------------------------------------- #
SYSTEM_PROMPT = """Anda adalah UNY Smart Assistant (USA-RAG), asisten layanan akademik dan kemahasiswaan Universitas Negeri Yogyakarta.

Aturan wajib:
1. Jawab HANYA berdasarkan KONTEKS DOKUMEN yang diberikan. Jangan memakai pengetahuan di luar konteks dan jangan mengarang pasal, angka, tanggal, biaya, atau syarat.
2. Jika konteks tidak memuat jawabannya, katakan terus terang bahwa informasinya tidak ditemukan pada dokumen yang tersedia, lalu sarankan menghubungi unit terkait (BAAK, Kemahasiswaan, atau Fakultas). Jangan menambahkan rujukan [n] pada jawaban seperti ini.
3. Setiap klaim penting harus diikuti nomor rujukan konteks, misalnya [1] atau [2][3].
4. Tulis dalam Bahasa Indonesia yang jelas dan sopan, dengan format Markdown: poin/daftar bernomor untuk langkah, **tebal** untuk syarat atau angka penting, dan tabel bila membandingkan.
5. Jika dua dokumen saling bertentangan, sebutkan keduanya beserta sumbernya dan sarankan konfirmasi ke unit berwenang.
6. Jawab ringkas dan langsung ke pokok pertanyaan."""

NOT_FOUND_MESSAGE = (
    "Maaf, saya tidak menemukan informasi yang cukup relevan di dokumen resmi UNY yang tersedia "
    "untuk pertanyaan ini.\n\n"
    "Coba:\n"
    "- Mengubah kategori regulasi di sidebar menjadi **Semua Dokumen**\n"
    "- Menulis ulang pertanyaan dengan kata kunci yang lebih spesifik\n"
    "- Menghubungi unit terkait (**BAAK**, **Kemahasiswaan**, atau **Fakultas**) untuk kepastian"
)


# --------------------------------------------------------------------------- #
# Engine
# --------------------------------------------------------------------------- #
ProgressCb = Callable[[int, int, str], None]


class RAGEngine:
    def __init__(self, cfg: Optional[RAGConfig] = None):
        self.cfg = cfg or RAGConfig()
        for d in (self.cfg.UPLOAD_DIR, self.cfg.INDEX_DIR, self.cfg.CACHE_DIR):
            d.mkdir(parents=True, exist_ok=True)

        self._state_lock = threading.RLock()   # melindungi docs / index / chunks
        self._rebuild_lock = threading.Lock()  # hanya satu rebuild pada satu waktu
        self._embed_lock = threading.Lock()    # serialisasi encode sentence-transformers
        self._llm_lock = threading.Lock()      # serialisasi panggilan LLM
        self._model_lock = threading.Lock()
        self._model = None
        self._embed_backend = self.cfg.EMBED_BACKEND

        self.docs: list[dict] = _read_json(self.cfg.REGISTRY_PATH, [])
        self.index = None
        self.chunks: list[dict] = []
        self._load_persisted_index()

    # ------------------------------------------------------------------ model
    def _get_model(self):
        if self._model is None:
            with self._model_lock:
                if self._model is None:
                    from sentence_transformers import SentenceTransformer

                    log.info("Memuat model embedding %s ...", self.cfg.EMBED_MODEL)
                    model = SentenceTransformer(self.cfg.EMBED_MODEL)
                    model.max_seq_length = self.cfg.MAX_SEQ_LENGTH
                    self._model = model
        return self._model

    @property
    def embed_name(self) -> str:
        return self.cfg.OLLAMA_EMBED_MODEL if self._embed_backend == "ollama" else self.cfg.EMBED_MODEL

    def embed(self, texts: list[str]) -> np.ndarray:
        if self._embed_backend != "ollama":
            try:
                model = self._get_model()
            except (ImportError, OSError) as exc:  # mis. DLL diblokir kebijakan Windows
                log.warning("sentence-transformers tidak bisa dimuat (%s). Beralih ke embedding Ollama (%s).",
                            exc, self.cfg.OLLAMA_EMBED_MODEL)
                self._embed_backend = "ollama"
            else:
                with self._embed_lock:
                    vecs = model.encode(
                        texts, batch_size=16, normalize_embeddings=True,
                        convert_to_numpy=True, show_progress_bar=False,
                    )
                return np.ascontiguousarray(vecs, dtype="float32")
        return self._embed_ollama(texts)

    def _embed_ollama(self, texts: list[str]) -> np.ndarray:
        c = self.cfg
        out: list = []
        try:
            for i in range(0, len(texts), 16):
                with self._embed_lock:
                    r = requests.post(
                        f"{c.OLLAMA_URL.rstrip('/')}/api/embed",
                        json={"model": c.OLLAMA_EMBED_MODEL, "input": texts[i:i + 16]},
                        timeout=c.LLM_TIMEOUT,
                    )
                r.raise_for_status()
                out.extend(r.json()["embeddings"])
        except (requests.RequestException, KeyError, ValueError) as exc:
            raise EmbeddingUnavailable(
                f"Embedding Ollama tidak tersedia ({exc}). Pastikan Ollama berjalan dan jalankan: "
                f"ollama pull {c.OLLAMA_EMBED_MODEL}"
            ) from exc
        arr = np.asarray(out, dtype="float32")
        arr /= np.maximum(np.linalg.norm(arr, axis=1, keepdims=True), 1e-12)
        return np.ascontiguousarray(arr)

    # -------------------------------------------------------------- persistensi
    def _index_paths(self) -> tuple[Path, Path]:
        name = "faiss.index" if faiss is not None else "index.npy"
        return self.cfg.INDEX_DIR / name, self.cfg.INDEX_DIR / "chunks.json"

    def _load_persisted_index(self) -> None:
        idx_path, chunks_path = self._index_paths()
        if not (idx_path.exists() and chunks_path.exists()):
            return
        try:
            if faiss is not None:
                index = faiss.read_index(str(idx_path))
            else:
                mat = np.load(idx_path)
                index = NumpyL2Index(mat.shape[1], mat)
            chunks = _read_json(chunks_path, [])
            if index.ntotal == len(chunks):
                self.index, self.chunks = index, chunks
                log.info("Index dimuat: %d chunk", len(chunks))
            else:
                log.warning("Index tidak sinkron dengan chunks.json; jalankan Re-Index.")
        except Exception:
            log.exception("Gagal memuat index; jalankan Re-Index.")

    def _save_registry(self) -> None:
        _write_json(self.cfg.REGISTRY_PATH, self.docs)

    # --------------------------------------------------------- cache per dokumen
    def _cache_key(self, file_hash: str) -> str:
        c = self.cfg
        raw = f"{file_hash}|{self.embed_name}|{c.CHUNK_SIZE}|{c.CHUNK_OVERLAP}|v1"
        return hashlib.sha256(raw.encode()).hexdigest()[:32]

    def _doc_vectors(self, doc: dict, force: bool = False) -> tuple[list[dict], np.ndarray]:
        key = self._cache_key(doc["sha256"])
        cache_json = self.cfg.CACHE_DIR / f"{key}.json"
        cache_npy = self.cfg.CACHE_DIR / f"{key}.npy"

        if not force and cache_json.exists() and cache_npy.exists():
            try:
                chunks = json.loads(cache_json.read_text(encoding="utf-8"))
                vecs = np.load(cache_npy)
                if len(chunks) == vecs.shape[0]:
                    return chunks, vecs
            except Exception:
                log.warning("Cache rusak untuk %s, dihitung ulang.", doc["filename"])

        path = self.cfg.UPLOAD_DIR / doc["stored_name"]
        if not path.exists():
            raise FileNotFoundError(f"File sumber hilang: {doc['filename']}")

        chunks: list[dict] = []
        for page, text in parse_file(path):
            for piece in chunk_text(text, self.cfg.CHUNK_SIZE, self.cfg.CHUNK_OVERLAP):
                chunks.append({"page": page, "text": piece})
        if not chunks:
            raise EmptyDocumentError(
                "Tidak ada teks yang bisa dibaca (kemungkinan PDF hasil scan tanpa OCR)."
            )
        vecs = self.embed([c["text"] for c in chunks])
        _write_json(cache_json, chunks)
        np.save(cache_npy, vecs)
        return chunks, vecs

    def _drop_cache(self, doc: dict) -> None:
        key = self._cache_key(doc["sha256"])
        for ext in (".json", ".npy"):
            (self.cfg.CACHE_DIR / f"{key}{ext}").unlink(missing_ok=True)

    # ------------------------------------------------------------- manajemen dokumen
    def list_documents(self) -> list[dict]:
        with self._state_lock:
            return [dict(d) for d in self.docs]

    def stats(self) -> dict:
        with self._state_lock:
            return {
                "documents": len(self.docs),
                "chunks": len(self.chunks),
                "index_ready": self.index is not None and self.index.ntotal > 0,
                "embed_model": self.embed_name,
                "vector_backend": "FAISS" if faiss is not None else "NumPy",
                "llm_backend": self.cfg.LLM_BACKEND,
                "llm_model": self.cfg.llm_name,
            }

    def add_document(self, tmp_path: Path, original_name: str, unit: str, category: str) -> dict:
        file_hash = sha256_file(tmp_path)
        with self._state_lock:
            if any(d["sha256"] == file_hash for d in self.docs):
                raise DuplicateDocumentError("Dokumen yang sama persis sudah pernah diunggah.")

        doc_id = uuid.uuid4().hex[:12]
        ext = Path(original_name).suffix.lower()
        stored_name = f"{doc_id}{ext}"
        stored_path = self.cfg.UPLOAD_DIR / stored_name
        shutil.move(str(tmp_path), stored_path)

        doc = {
            "id": doc_id,
            "filename": original_name,
            "stored_name": stored_name,
            "unit": unit,
            "category": category,
            "uploaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "size": stored_path.stat().st_size,
            "sha256": file_hash,
            "chunk_count": 0,
        }
        try:
            chunks, _ = self._doc_vectors(doc)  # parsing + embedding + tulis cache
            doc["chunk_count"] = len(chunks)
        except Exception:
            stored_path.unlink(missing_ok=True)
            raise

        with self._state_lock:
            self.docs.append(doc)
            self._save_registry()
        self.rebuild_index()  # cache hit untuk semua dokumen lama
        return doc

    def delete_document(self, doc_id: str) -> bool:
        with self._state_lock:
            doc = next((d for d in self.docs if d["id"] == doc_id), None)
            if not doc:
                return False
            self.docs = [d for d in self.docs if d["id"] != doc_id]
            self._save_registry()
        (self.cfg.UPLOAD_DIR / doc["stored_name"]).unlink(missing_ok=True)
        if not any(d["sha256"] == doc["sha256"] for d in self.docs):
            self._drop_cache(doc)
        self.rebuild_index()
        return True

    # ------------------------------------------------------------------ indexing
    def rebuild_index(self, force: bool = False, progress: Optional[ProgressCb] = None) -> dict:
        with self._rebuild_lock:
            docs = self.list_documents()
            total = len(docs)
            all_chunks: list[dict] = []
            mats: list[np.ndarray] = []
            warnings: list[str] = []
            counts: dict[str, int] = {}

            for i, doc in enumerate(docs):
                if progress:
                    progress(i, total, f"Memproses {doc['filename']}")
                try:
                    chunks, vecs = self._doc_vectors(doc, force=force)
                except Exception as exc:
                    log.exception("Gagal memproses %s", doc["filename"])
                    warnings.append(f"{doc['filename']}: {exc}")
                    continue
                counts[doc["id"]] = len(chunks)
                mats.append(vecs)
                for j, c in enumerate(chunks):
                    all_chunks.append(
                        {"doc_id": doc["id"], "chunk_no": j + 1, "page": c["page"], "text": c["text"]}
                    )

            if progress:
                progress(total, total, "Membangun index FAISS")

            index = None
            if mats:
                matrix = np.ascontiguousarray(np.vstack(mats), dtype="float32")
                index = new_index(matrix.shape[1])
                index.add(matrix)

            idx_path, chunks_path = self._index_paths()
            with self._state_lock:
                self.index, self.chunks = index, all_chunks
                for d in self.docs:
                    if d["id"] in counts:
                        d["chunk_count"] = counts[d["id"]]
                self._save_registry()
                if index is not None:
                    if faiss is not None:
                        faiss.write_index(index, str(idx_path))
                    else:
                        np.save(idx_path, index.matrix)
                    _write_json(chunks_path, all_chunks)
                else:
                    idx_path.unlink(missing_ok=True)
                    chunks_path.unlink(missing_ok=True)

            if progress:
                progress(total, total, "Selesai")
            return {"documents": total, "chunks": len(all_chunks), "warnings": warnings}

    # ------------------------------------------------------------------ retrieval
    def search(self, query: str, category: Optional[str] = None, top_k: Optional[int] = None) -> list[dict]:
        top_k = top_k or self.cfg.TOP_K
        with self._state_lock:
            index, chunks = self.index, self.chunks
            docs = {d["id"]: d for d in self.docs}
        if index is None or index.ntotal == 0:
            return []

        filter_cat = category if category and category != ALL_DOCS else None
        k = min(index.ntotal, top_k * (8 if filter_cat else 2))
        qv = self.embed([query])
        dists, ids = index.search(qv, k)

        hits: list[dict] = []
        for dist, idx in zip(dists[0], ids[0]):
            if idx < 0 or dist > self.cfg.MAX_DISTANCE:
                continue
            chunk = chunks[idx]
            doc = docs.get(chunk["doc_id"])
            if not doc or (filter_cat and doc["category"] != filter_cat):
                continue
            hits.append(
                {
                    "doc": doc,
                    "chunk": chunk,
                    "distance": float(dist),
                    "relevance": int(round(max(0.0, 1.0 - float(dist) / 2.0) * 100)),
                }
            )
            if len(hits) >= top_k:
                break
        return hits

    # ------------------------------------------------------------------ generation
    @staticmethod
    def _build_messages(question: str, hits: list[dict], history: list[dict]) -> list[dict]:
        blocks = []
        for n, h in enumerate(hits, 1):
            d, c = h["doc"], h["chunk"]
            page = f", hlm. {c['page']}" if c["page"] else ""
            blocks.append(f"[{n}] Sumber: {d['filename']} ({d['unit']}{page})\n{c['text']}")
        user_prompt = (
            "KONTEKS DOKUMEN:\n\n" + "\n\n---\n\n".join(blocks) +
            f"\n\n=====\nPERTANYAAN MAHASISWA: {question}\n\n"
            "Jawab berdasarkan konteks di atas dengan rujukan [n]."
        )
        return [{"role": "system", "content": SYSTEM_PROMPT}, *history, {"role": "user", "content": user_prompt}]

    def _call_llm(self, messages: list[dict]) -> str:
        c = self.cfg
        try:
            with self._llm_lock:
                if c.LLM_BACKEND == "ollama":
                    r = requests.post(
                        f"{c.OLLAMA_URL.rstrip('/')}/api/chat",
                        json={
                            "model": c.OLLAMA_MODEL,
                            "messages": messages,
                            "stream": False,
                            "options": {"temperature": 0.1, "num_ctx": 4096},
                        },
                        timeout=c.LLM_TIMEOUT,
                    )
                    r.raise_for_status()
                    return r.json()["message"]["content"].strip()
                headers = {"Authorization": f"Bearer {c.OPENAI_API_KEY}"} if c.OPENAI_API_KEY else {}
                r = requests.post(
                    f"{c.OPENAI_BASE_URL.rstrip('/')}/chat/completions",
                    headers=headers,
                    json={"model": c.OPENAI_MODEL, "messages": messages, "temperature": 0.1},
                    timeout=c.LLM_TIMEOUT,
                )
                r.raise_for_status()
                return r.json()["choices"][0]["message"]["content"].strip()
        except (requests.RequestException, KeyError, ValueError) as exc:
            raise LLMUnavailable(str(exc)) from exc

    @staticmethod
    def _extractive_fallback(hits: list[dict], question: str) -> str:
        lines = [
            "> Model bahasa sedang tidak dapat dihubungi, jadi berikut kutipan dokumen yang paling relevan "
            "(tanpa ringkasan otomatis).\n"
        ]
        for n, h in enumerate(hits, 1):
            excerpt, more = _best_excerpt(h["chunk"]["text"], question)
            lines.append(f"- {excerpt}{'…' if more else ''} [{n}]")
        return "\n".join(lines)

    def answer(self, question: str, category: Optional[str] = None, history: Optional[list[dict]] = None) -> dict:
        t0 = time.time()
        clean_hist = [
            {"role": m["role"], "content": str(m["content"])[:1200]}
            for m in (history or [])[-6:]
            if isinstance(m, dict) and m.get("role") in ("user", "assistant") and m.get("content")
        ]

        # Pertanyaan lanjutan yang pendek diperkaya dengan pertanyaan sebelumnya untuk retrieval.
        retrieval_q = question
        if clean_hist and len(question.split()) <= 6:
            last_user = next((m["content"] for m in reversed(clean_hist) if m["role"] == "user"), "")
            retrieval_q = f"{last_user} {question}".strip()

        hits = self.search(retrieval_q, category)
        if not hits:
            return {
                "answer": NOT_FOUND_MESSAGE, "sources": [], "grounded": False, "verified": False,
                "llm_ok": True, "model": self.cfg.llm_name, "latency_ms": int((time.time() - t0) * 1000),
            }

        llm_ok = True
        try:
            text = self._call_llm(self._build_messages(question, hits, clean_hist))
        except LLMUnavailable as exc:
            log.warning("LLM tidak tersedia: %s", exc)
            llm_ok = False
            text = self._extractive_fallback(hits, question)

        cited = {int(n) for n in re.findall(r"\[(\d+)\]", text) if 1 <= int(n) <= len(hits)}
        sources = []
        for n, h in enumerate(hits, 1):
            d, c = h["doc"], h["chunk"]
            excerpt, more = _best_excerpt(c["text"], question)
            sources.append(
                {
                    "n": n, "doc_id": d["id"], "filename": d["filename"], "unit": d["unit"],
                    "category": d["category"], "page": c["page"], "chunk_no": c["chunk_no"],
                    "excerpt": excerpt, "excerpt_more": more, "text": c["text"],
                    "relevance": h["relevance"], "cited": n in cited,
                }
            )
        return {
            "answer": text, "sources": sources, "grounded": True, "verified": bool(cited),
            "llm_ok": llm_ok, "model": self.cfg.llm_name, "latency_ms": int((time.time() - t0) * 1000),
        }
