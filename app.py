"""
app.py - Backend Flask + REST API untuk UNY Smart Assistant (USA-RAG)

Jalankan:
    pip install -r requirements.txt
    ollama pull llama3.1:8b          # atau set LLM_BACKEND=openai + OPENAI_API_KEY
    export ADMIN_TOKEN="ganti-dengan-token-rahasia"
    python app.py                    # http://localhost:5000  |  admin: /admin
"""

from __future__ import annotations

import hmac
import logging
import os
import threading
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timezone
from functools import wraps

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

from rag_engine import (
    ALLOWED_EXTENSIONS, CATEGORIES, DOC_CATEGORIES, UNITS,
    DuplicateDocumentError, EmbeddingUnavailable, EmptyDocumentError, RAGEngine,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("usa-rag.app")

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = int(os.getenv("MAX_UPLOAD_MB", "25")) * 1024 * 1024
app.config["JSON_AS_ASCII"] = False

ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")
engine = RAGEngine()

# Sesuaikan URL berikut dengan alamat resmi terbaru milik UNY.
QUICK_LINKS = [
    {"label": "Siakad UNY", "desc": "Sistem informasi akademik", "url": "https://siakad.uny.ac.id"},
    {"label": "Presensi Mobile", "desc": "Presensi perkuliahan", "url": "https://presensi.uny.ac.id"},
    {"label": "Digital Library UNY", "desc": "Perpustakaan digital", "url": "https://library.uny.ac.id"},
]
QUICK_ACTIONS = [
    "Cara pengajuan dispensasi UKT",
    "Syarat pendaftaran Yudisium",
    "Batas maksimal SKS per semester",
    "Prosedur Cuti Akademik",
]

# --------------------------------------------------------------------------- #
# Keamanan sederhana
# --------------------------------------------------------------------------- #
if not ADMIN_TOKEN:
    log.warning("ADMIN_TOKEN belum diatur: API admin terbuka tanpa autentikasi (hanya untuk pengembangan!).")


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if ADMIN_TOKEN:
            supplied = request.headers.get("X-Admin-Token", "")
            if not hmac.compare_digest(supplied, ADMIN_TOKEN):
                return jsonify(error="Token admin tidak valid."), 401
        return fn(*args, **kwargs)
    return wrapper


_hits: dict[str, deque] = defaultdict(deque)
_hits_lock = threading.Lock()


def rate_limited(limit: int = 20, window: int = 60) -> bool:
    """Pembatas sederhana per IP (in-memory). Gunakan Redis/Flask-Limiter untuk produksi."""
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "?").split(",")[0].strip()
    now = time.time()
    with _hits_lock:
        q = _hits[ip]
        while q and now - q[0] > window:
            q.popleft()
        if len(q) >= limit:
            return True
        q.append(now)
    return False


# --------------------------------------------------------------------------- #
# Halaman
# --------------------------------------------------------------------------- #
@app.get("/")
def index():
    return render_template("index.html")


@app.get("/admin")
def admin():
    return render_template(
        "admin.html", units=UNITS, categories=DOC_CATEGORIES, auth_required=bool(ADMIN_TOKEN),
        accept=",".join(sorted(ALLOWED_EXTENSIONS)),
    )


# --------------------------------------------------------------------------- #
# API publik
# --------------------------------------------------------------------------- #
@app.get("/api/config")
def api_config():
    return jsonify(categories=CATEGORIES, quick_links=QUICK_LINKS, quick_actions=QUICK_ACTIONS)


@app.get("/api/health")
def api_health():
    return jsonify(status="ok", **engine.stats())


@app.post("/api/chat")
def api_chat():
    if rate_limited():
        return jsonify(error="Terlalu banyak permintaan. Coba lagi sebentar lagi."), 429
    payload = request.get_json(silent=True) or {}
    message = str(payload.get("message", "")).strip()
    category = str(payload.get("category", CATEGORIES[0]))
    history = payload.get("history", [])

    if not message:
        return jsonify(error="Pertanyaan tidak boleh kosong."), 400
    if len(message) > 1000:
        return jsonify(error="Pertanyaan terlalu panjang (maksimal 1000 karakter)."), 400
    if category not in CATEGORIES:
        category = CATEGORIES[0]
    if not isinstance(history, list):
        history = []

    try:
        return jsonify(engine.answer(message, category, history))
    except EmbeddingUnavailable as exc:
        return jsonify(error=str(exc)), 503
    except Exception:
        log.exception("Gagal memproses chat")
        return jsonify(error="Terjadi kesalahan di server saat memproses pertanyaan."), 500


# --------------------------------------------------------------------------- #
# API admin
# --------------------------------------------------------------------------- #
@app.get("/api/documents")
@admin_required
def api_documents():
    docs = sorted(engine.list_documents(), key=lambda d: d["uploaded_at"], reverse=True)
    public = [{k: v for k, v in d.items() if k not in ("stored_name", "sha256")} for d in docs]
    return jsonify(documents=public, stats=engine.stats())


@app.post("/api/documents")
@admin_required
def api_upload():
    f = request.files.get("file")
    unit = request.form.get("unit", "")
    category = request.form.get("category", "")

    if not f or not f.filename:
        return jsonify(error="Pilih file terlebih dahulu."), 400
    if unit not in UNITS:
        return jsonify(error="Unit penerbit dokumen tidak valid."), 400
    if category not in DOC_CATEGORIES:
        return jsonify(error="Kategori dokumen tidak valid."), 400

    ext = os.path.splitext(f.filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return jsonify(error="Format harus PDF, DOCX, atau TXT."), 400
    name = secure_filename(f.filename) or f"dokumen{ext}"

    tmp = engine.cfg.UPLOAD_DIR / f"tmp_{uuid.uuid4().hex}{ext}"
    f.save(tmp)
    try:
        doc = engine.add_document(tmp, name, unit, category)
    except DuplicateDocumentError as exc:
        return jsonify(error=str(exc)), 409
    except EmptyDocumentError as exc:
        return jsonify(error=str(exc)), 422
    except EmbeddingUnavailable as exc:
        return jsonify(error=str(exc)), 503
    except Exception:
        log.exception("Gagal memproses upload")
        return jsonify(error="Dokumen gagal diproses. Periksa log server."), 500
    finally:
        tmp.unlink(missing_ok=True)

    return jsonify(ok=True, document={k: v for k, v in doc.items() if k not in ("stored_name", "sha256")}), 201


@app.delete("/api/documents/<doc_id>")
@admin_required
def api_delete(doc_id: str):
    if not engine.delete_document(doc_id):
        return jsonify(error="Dokumen tidak ditemukan."), 404
    return jsonify(ok=True)


# Re-index berjalan di thread latar belakang; status dipoll oleh halaman admin.
_reindex = {"running": False, "progress": 0, "message": "Belum pernah dijalankan", "error": None,
            "warnings": [], "started_at": None, "finished_at": None}
_reindex_lock = threading.Lock()


def _reindex_job(force: bool) -> None:
    def progress(done: int, total: int, msg: str) -> None:
        with _reindex_lock:
            _reindex["progress"] = int(done / total * 100) if total else 100
            _reindex["message"] = msg

    try:
        result = engine.rebuild_index(force=force, progress=progress)
        with _reindex_lock:
            _reindex.update(progress=100, warnings=result["warnings"],
                            message=f"Selesai: {result['documents']} dokumen, {result['chunks']} chunk")
    except Exception as exc:
        log.exception("Re-index gagal")
        with _reindex_lock:
            _reindex.update(error=str(exc), message="Re-index gagal")
    finally:
        with _reindex_lock:
            _reindex.update(running=False, finished_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))


@app.post("/api/reindex")
@admin_required
def api_reindex():
    force = bool((request.get_json(silent=True) or {}).get("force", False))
    with _reindex_lock:
        if _reindex["running"]:
            return jsonify(error="Re-index sedang berjalan."), 409
        _reindex.update(running=True, progress=0, error=None, warnings=[], message="Memulai…",
                        started_at=datetime.now(timezone.utc).isoformat(timespec="seconds"), finished_at=None)
    threading.Thread(target=_reindex_job, args=(force,), daemon=True).start()
    return jsonify(ok=True), 202


@app.get("/api/reindex/status")
@admin_required
def api_reindex_status():
    with _reindex_lock:
        return jsonify(dict(_reindex), stats=engine.stats())


@app.errorhandler(RequestEntityTooLarge)
def too_large(_):
    mb = app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
    return jsonify(error=f"Ukuran file melebihi batas {mb} MB."), 413


if __name__ == "__main__":
    app.run(host=os.getenv("HOST", "0.0.0.0"), port=int(os.getenv("PORT", "5000")), threaded=True)
