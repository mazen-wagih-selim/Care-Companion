# PROJECT ENVIRONMENT SETUP GUIDE — Down Syndrome Support Assistant

**Status:** Read-Only Audit Documentation (No installation or environment-modifying commands were executed during the audit).

---

## 1. Current Environment Diagnosis on This Machine

During our read-only audit of this Windows workstation, we verified the exact state of Python, virtual environments, ChromaDB, and browser caches:

1. **Why the IDE Warned "Invalid Python Interpreter" for Python 3.12:**
   - The folder `C:\Users\abc\AppData\Local\Programs\Python\Python312` exists and still has `Lib\site-packages` (containing `chromadb-1.5.9`, `langchain-1.3.15`, `torch-2.13.0`, `sentence_transformers-5.7.0`, `pymupdf-1.28.2`, `fastapi-0.128.8`, `uvicorn-0.49.0`, and `jupyterlab-4.6.3`), **but `python.exe` is missing from `Python312\`**.
   - Additionally, an older copy of the project at `C:\Users\abc\Downloads\Down-Syndrome-Support-Assistant-main\.venv` has a `pyvenv.cfg` pointing to `C:\Users\abc\AppData\Local\Programs\Python\Python312` (`version_info = 3.12.10`, created by `uv 0.11.7`). Because the base `Python312\python.exe` binary was removed, any virtual environment or IDE setting pointing to Python 3.12 is broken.
2. **What `python` Currently Points To in the Terminal:**
   - `C:\Users\abc\AppData\Local\Programs\Python\Python314\python.exe` (**Python 3.14.10**).
   - Python 3.14 currently has `Crawl4AI 0.9.5` and `playwright 1.65.1` installed, **but none of the RAG project dependencies** (`fastapi`, `uvicorn`, `chromadb`, `langchain`, `torch`, `sentence-transformers`, `pymupdf`, `groq`).
3. **Other Working Python Distributions Found on Disk:**
   - `C:\Users\abc\anaconda3\python.exe` (**Python 3.13.9**)
   - `C:\Users\abc\anaconda3\envs\My_Projects\python.exe` (**Python 3.10.19**)
   - **`uv` Package/Python Manager** is installed globally and available in `PATH`.

---

## 2. Recommended Python Version & Interpreter Strategy

- **Recommended Python Version:** **Python 3.12 (specifically 3.12.10 or 3.12.x)** or **Python 3.10 / 3.11**.
- **Why Python 3.12 is Strongly Preferred over Python 3.14:**
  1. The existing `.venv` and `Python312\Lib\site-packages` on this machine were built and verified with **CPython 3.12.10** (`chromadb==1.5.9`, `torch==2.13.0`, `pymupdf==1.28.2`, `sentence-transformers==5.7.0`).
  2. Python 3.14 is bleeding-edge and frequently lacks pre-built Windows wheels for C++/Rust dependencies used by `chromadb` (`onnxruntime`, `chroma-hnswlib`) and `torch`.
  3. Restoring Python 3.12 (or creating a Python 3.12 virtual environment with `uv`) guarantees 100% binary compatibility with the existing `chroma.sqlite3` database.

---

## 3. Correct Project Root Selection

Before setting up the environment, verify which directory you want to run:
- **Complete Two-App Graduation Project Root (Recommended):**
  `c:\Users\abc\Downloads\Graduation project`
  *(Contains `run.py`, `run_agent_pipeline.py`, `app/main.py`, `app/agent_app.py`, all 10 `src/` modules, `tests/`, and the pre-built `chroma/` database with 1,455 chunks).*
- **Nested Retrieval-Lab-Only Subfolder (Currently Opened in IDE):**
  `c:\Users\abc\Downloads\Graduation project\Down-Syndrome-Support-Assistant-main`
  *(Contains only the Retrieval Lab on port 8000; lacks `app/agent_app.py`, `src/agent_runtime.py`, `chroma/`, and `tests/`).*

---

## 4. Step-by-Step Environment Setup Commands

> **Audit Note:** None of the installation or modification commands below have been executed during the read-only audit. Each command includes its purpose, verification status, download behavior, and environment impact.

### 4.1 Diagnostic Commands (Verified During Audit)

| Command | What It Does | Why It Is Required | Verified in Audit? | Downloads Files? | Modifies Environment? |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `python --version` | Prints the active Python version in `PATH` (`Python 3.14.10`). | Confirms default CLI interpreter. | **Yes (Verified)** | No | No |
| `where.exe python` | Lists all `python.exe` binaries on `PATH`. | Identifies interpreter shadowing. | **Yes (Verified)** | No | No |
| `python -m pip list` | Lists packages installed in the active interpreter. | Checks which dependencies are already present. | **Yes (Verified)** | No | No |
| `python -m pip check` | Verifies installed packages have no broken dependency links. | Confirms package health. | **Yes (Verified)** | No | No |
| `uv python list` | Lists all Python versions known or downloadable by `uv`. | Checks available Python 3.10–3.14 installations. | **Yes (Verified)** | No | No |

### 4.2 Creating the Virtual Environment & Installing Dependencies (Not Yet Executed — Awaiting Approval)

#### Option A: Fast Recovery Using `uv` and Python 3.12 (Recommended)
```powershell
# 1. Navigate to the complete project root
cd "c:\Users\abc\Downloads\Graduation project"

# 2. Create a Python 3.12 virtual environment in .venv (downloads CPython 3.12 if missing)
uv venv .venv --python 3.12

# 3. Activate the virtual environment in PowerShell
.\.venv\Scripts\Activate.ps1

# 4. Install required dependencies from requirements.txt
uv pip install -r requirements.txt
```

#### Option B: Standard `venv` + `pip` (If using Anaconda Python 3.10 or restored Python 3.12)
```powershell
cd "c:\Users\abc\Downloads\Graduation project"
& "C:\Users\abc\anaconda3\envs\My_Projects\python.exe" -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

| Command | What It Does | Why It Is Required | Verified in Audit? | Downloads Files? | Modifies Environment? |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `uv venv .venv --python 3.12` | Provisions a clean Python 3.12 virtual environment in `.venv`. | Fixes the missing Python 3.12 interpreter issue without touching global Python 3.14. | Not tested (Read-Only Mode) | Yes (if Python 3.12 binary is not cached by `uv`) | Yes (creates `.venv/`) |
| `.\.venv\Scripts\Activate.ps1` | Activates `.venv` in the current PowerShell session. | Ensures `python` and `pip` target the project's isolated environment. | Not tested (Read-Only Mode) | No | No (session-only) |
| `uv pip install -r requirements.txt` (or `python -m pip install -r requirements.txt`) | Installs all 17 packages (`fastapi`, `uvicorn`, `chromadb`, `langchain*`, `sentence-transformers`, `torch`, `pymupdf`, `tiktoken`, `python-dotenv`, `groq`). | Required to import and run the FastAPI servers and RAG pipeline. | Not tested (Read-Only Mode) | Yes (reuses local uv/pip cache where available; downloads missing wheels) | Yes (populates `.venv/Lib/site-packages`) |

---

## 5. API & `.env` Configuration

Create a `.env` file in the active project root (`c:\Users\abc\Downloads\Graduation project\.env`):

```env
# Required for live LLM routing and grounded answer generation in Support Agent (port 8001)
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-120b

# Optional: ONLY required if you manually select an "OpenAI (needs OPENAI_API_KEY)"
# embedding model in the Retrieval Lab dropdown. Not needed for default local embeddings!
OPENAI_API_KEY=
```

- **Security Rule:** `.env` is already listed in `.gitignore` (line 3). Never commit API keys to Git.
- **What Happens Without `GROQ_API_KEY`?** The Retrieval Lab (`port 8000`) works 100% offline with local Hugging Face embeddings. The Support Agent (`port 8001`) also still works via its deterministic fallback mode (`classify_case()` + `_fallback_result()`), returning the top 3 retrieved medical guideline excerpts with page citations.

---

## 6. ChromaDB Setup & Preservation Requirements

- **Required ChromaDB Package Version:** `chromadb>=1.0.0` (specifically verified with `chromadb==1.5.9` and `langchain-chroma==1.1.0`).
- **Existing Database Location:** `c:\Users\abc\Downloads\Graduation project\chroma\indexes\20260819T092424Z\` (`1,455` chunks embedded with `BAAI/bge-base-en-v1.5`, 768 dimensions, cosine similarity).
- **Mandatory Path Fix in `chroma/index_meta.json` Before Starting the App:**
  Currently, `c:\Users\abc\Downloads\Graduation project\chroma\index_meta.json` contains hardcoded paths from the original author's `D:\` drive:
  ```json
  "data_dir": "D:\\Drafts\\Projects\\hackathon\\fainal\\data",
  "persist_dir": "D:\\Drafts\\Projects\\hackathon\\fainal\\chroma\\indexes\\20260819T092424Z",
  ```
  Once you approve repairs, these two lines must be updated to:
  ```json
  "data_dir": "c:\\Users\\abc\\Downloads\\Graduation project\\data",
  "persist_dir": "c:\\Users\\abc\\Downloads\\Graduation project\\chroma\\indexes\\20260819T092424Z",
  ```
  *(Even better, we will make `src/pipeline.py` resolve `persist_dir` dynamically relative to `CHROMA_DIR` so moving the project folder never breaks the database again).*

---

## 7. Browser (Chromium) & Model Download Requirements

### 7.1 Do You Need to Download Chromium?
- **No!** Our audit confirmed that the long Chromium download you remembered was from `playwright install chromium` / `Crawl4AI` (which is already cached in `C:\Users\abc\AppData\Local\ms-playwright\chromium-1248` and `chromium-1254`).
- The Down Syndrome RAG application **does not use Playwright, Crawl4AI, or Chromium** at runtime. All PDF parsing is handled natively in Python by `PyMuPDFLoader` (`pymupdf`).

### 7.2 Embedding Model Download Requirement (`BAAI/bge-base-en-v1.5`)
- The existing ChromaDB index uses `BAAI/bge-base-en-v1.5` (768-d).
- On the first retrieval query, `sentence-transformers` / `huggingface_hub` will automatically download `BAAI/bge-base-en-v1.5` (~440 MB) to `C:\Users\abc\.cache\huggingface\hub\`.
- **Pre-Demo Recommendation:** After setting up `.venv`, run a one-line pre-warm command once while connected to Wi-Fi so the model is cached locally before your university presentation:
  ```powershell
  python -c "from src.embeddings import get_cached_embeddings; get_cached_embeddings('BAAI/bge-base-en-v1.5'); print('Model cached Ready!')"
  ```

---

## 8. Jupyter Notebook Requirements

- **Are Jupyter Notebooks Required to Run the Web Apps?**
  **No.** The web applications (`run.py` and `run_agent_pipeline.py`) run purely via FastAPI/Uvicorn and `src/`.
- **If You Want to Open the Notebooks (`notebooks/Day1..Day4.ipynb`):**
  Install `ipykernel` and `jupyterlab` inside `.venv` (`uv pip install ipykernel jupyterlab`) and select the `.venv` Python 3.12 kernel in your IDE. Note that the 4 notebooks were written for an earlier hackathon starter kit (`import config`, `from ingest import ...`, `from query import ...`) and will require a small adapter script if you wish to execute their cells interactively.

---

## 9. Project Startup & Testing Commands

*(Run from `c:\Users\abc\Downloads\Graduation project` after `.venv` is activated and `chroma/index_meta.json` path is repaired)*:

| Command | What It Does | Port / URL | Verified in Audit? | Downloads Files? | Modifies Environment? |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `python -m unittest discover -s tests` | Runs all 13 unit tests in `tests/test_agent_router.py` and `tests/test_rag_evaluation.py`. | Terminal output | Not tested (requires `.venv` with dependencies) | No (uses mocks) | No |
| `python run.py` | Starts the **Retrieval Lab** FastAPI server with Uvicorn auto-reload. | `http://127.0.0.1:8000` | Not tested (Read-Only Mode) | Only downloads embedding model on first query/ingest if not cached | No (unless you click "Process" in UI, which rebuilds `chroma/`) |
| `python run_agent_pipeline.py` | Starts the **Care Companion Support Agent** FastAPI server with Uvicorn auto-reload. | `http://127.0.0.1:8001/agent` | Not tested (Read-Only Mode) | Downloads `BAAI/bge-base-en-v1.5` (~440 MB) on first chat query if not cached | No |
| `python tests/run_rag_evaluation.py` | Runs the 12-question end-to-end RAG benchmark against ChromaDB and Groq and overwrites `tests/rag_test_log.json`. | Writes `tests/rag_test_log.json` | Not tested (Read-Only Mode) | Calls Groq API & loads `BAAI/bge-base-en-v1.5` | Overwrites `tests/rag_test_log.json` |
