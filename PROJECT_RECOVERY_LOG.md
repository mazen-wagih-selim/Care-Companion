# PROJECT RECOVERY & DEPLOYMENT LOG — Down Syndrome Support Assistant

**Last Updated:** 2026-12-02T12:36:30+02:00  
**Status:** LOCAL LAUNCHERS, CHROME AUTO-OPEN, BILINGUAL (ARABIC + ENGLISH) RAG, GITHUB REPOSITORY (`Care-Companion`), AND SUBMISSION ARCHIVE COMPLETE — Awaiting Hugging Face Write Token / Render Authorization to Push Live Cloud Container.

---

## 1. Local Launchers & Browser Opening (Completed & Verified)

- **`start_support_agent.py`** & **`start_support_agent.bat`**:
  - Automatically re-executes inside `.venv\Scripts\python.exe` BEFORE importing standard modules (protecting against the broken global Python 3.14 `tempfile` installation).
  - Checks `http://127.0.0.1:8001/agent/api/health` to prevent duplicate server processes.
  - Starts Care Companion on `http://127.0.0.1:8001/agent` (with `GET /` redirecting cleanly to `/agent`) and automatically opens **Google Chrome** (or **Microsoft Edge**).
  - Keeps the terminal window open with a clear error trace if any startup failure occurs.
- **`start_retrieval_lab.py`** & **`start_retrieval_lab.bat`**:
  - Same self-healing `.venv` re-execution, duplicate-process guard, error pause protection, and automatic Chrome/Edge launch to `http://127.0.0.1:8000/`.

---

## 2. Bilingual Arabic & English Support (Completed & Verified)

- **Cross-Lingual Retrieval (`src/language_utils.py`):**
  - Detects Arabic vs. English automatically (`detect_language()`).
  - Translates Arabic caregiver/medical queries into precise English clinical search terms (via OpenRouter with a deterministic 70+ entry Arabic-to-English Down Syndrome medical glossary fallback) so the intact `1,455`-chunk ChromaDB index (`sentence-transformers/all-MiniLM-L6-v2`) retrieves authoritative guideline chunks with high recall without modifying or losing indexed documents.
- **Bilingual Grounded Generation & RTL UI (`src/agent_prompts.py`, `src/agent_runtime.py`, `src/image_gen.py`, `app/agent_static/`):**
  - Responds in natural Modern Standard Arabic (`العربية`) when asked in Arabic and in English when asked in English, preserving source citations (`document_X.pdf`, `page`).
  - Supports Arabic image requests and generates Arabic captions paired with English `FLUX.1-dev` visual prompts from conversation history.
  - Automatic `RTL`/`LTR` (`dir="rtl"` / `dir="ltr"`) layout, structured activity/referral/next-steps cards, and one-click Arabic & English starter prompt chips in Care Companion UI.

---

## 3. GitHub Repository & Clean Submission Package (Completed & Verified)

- **GitHub Repository URL:** `https://github.com/mazen-wagih-selim/Care-Companion` (Public, `main` branch)
- **Pre-Upload Secret Scan:** Verified `0` secret hits across all `76` tracked files (`.env`, `.venv/`, `.agent-logs/`, duplicate folders, and `*.zip` excluded via `.gitignore`).
- **Portable Index Paths:** `chroma/index_meta.json` and `src/vectorstore.py` now store and resolve portable relative paths (`"data"` and `"chroma/indexes/20261202T090552Z"`).
- **Google Drive Submission Package:** `C:\Users\abc\Downloads\Graduation project\Care-Companion-Submission.zip` (generated via `git archive`, containing only clean source code, docs, PDFs, and ChromaDB index — zero secrets or `.venv`).

---

## 4. Public Cloud Deployment Architecture Ready (`app/cloud_app.py`, `Dockerfile`, `render.yaml`)

- **`app/cloud_app.py`** serves **both** Care Companion (`/agent` and `/`) and Retrieval Lab (`/lab` and `/api/*`) on a single cloud port (`${PORT:-7860}`).
- **`Dockerfile`** installs CPU PyTorch, pre-caches `sentence-transformers/all-MiniLM-L6-v2`, and bundles `data/` + `chroma/` so container restarts preserve all `1,455` chunks.
- **Next Step:** Authorize Hugging Face Space creation (16 GB RAM Free Tier, recommended) or Render Blueprint deployment to publish and verify the live public HTTPS URL.
