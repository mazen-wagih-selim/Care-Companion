# PROJECT HANDOFF DOCUMENT — Down Syndrome Support Assistant

**Last Updated:** 2026-11-29  
**Current Stage:** Phase 1–19 Read-Only Deep Audit & Technical Documentation COMPLETE. Waiting for User Approval before Phase 20+ Environment Recovery & Bug Repair.  
**Active IDE Workspace:** `c:\Users\abc\Downloads\Graduation project\Down-Syndrome-Support-Assistant-main`  
**Complete Parent Project Root:** `c:\Users\abc\Downloads\Graduation project`

---

## 1. Project Identity & Purpose

- **Project Name:** Down Syndrome Support Assistant (Retrieval Lab + Care Companion Support Agent)
- **Domain:** Medically grounded, citation-backed Retrieval-Augmented Generation (RAG) clinical decision support and caregiver Q&A assistant for Down Syndrome health, developmental activities, proactive screening alerts, and specialist referrals.
- **Core Design Principle:** Every medical claim must trace to an authoritative PDF chunk in `data/*.pdf` (AAP 2022, GDSF 2024, JAMA, CDC, NIH/NICHD, NYS DOH, APTA, PubMed). When evidence similarity falls below the guardrail threshold (`0.55`), or when the corpus does not cover a question, the system must refuse gracefully (`"I don't have reliable information on this topic."`).

---

## 2. Critical Workspace Layout Discovery (Read First!)

There are **multiple copies** of this project on disk. Understanding their exact differences prevents confusion or accidental data loss:

1. **`c:\Users\abc\Downloads\Graduation project` (THE COMPLETE V2 PROJECT ROOT):**
   - Contains **both** applications:
     - **Retrieval Lab** (`run.py` → `app/main.py` + `app/static/`, port `8000`)
     - **Care Companion Support Agent** (`run_agent_pipeline.py` → `app/agent_app.py` + `app/agent_static/`, port `8001`)
   - Contains the complete `src/` package (`config.py`, `loaders.py`, `chunking.py`, `embeddings.py`, `vectorstore.py`, `retrieval.py` with lexical reranking + query expansion, `pipeline.py`, `agent_prompts.py`, `agent_runtime.py`).
   - Contains the pre-built **ChromaDB persistent database** (`chroma/index_meta.json` + `chroma/indexes/20260819T092424Z/` with `1,455` embedded chunks across `372` pages from `11` PDFs using `BAAI/bge-base-en-v1.5`).
   - Contains the unit and evaluation test suite (`tests/test_agent_router.py`, `tests/test_rag_evaluation.py`, `tests/run_rag_evaluation.py`, `tests/rag_test_log.json`).
   - Contains `AGENT_CONTEXT.md` and `flow.md`.
2. **`c:\Users\abc\Downloads\Graduation project\Down-Syndrome-Support-Assistant-main` (CURRENTLY OPENED IDE SUBFOLDER — V1 BASELINE):**
   - Contains **only** the Retrieval Lab (`run.py`, `app/main.py`, `app/static/`, 7 files in `src/`, 14 PDFs in `data/`, `docs/`, `notebooks/`).
   - Missing `run_agent_pipeline.py`, `app/agent_app.py`, `app/agent_static/`, `src/agent_prompts.py`, `src/agent_runtime.py`, `chroma/`, and `tests/`.
   - **All 5 audit documentation files (`PROJECT_AUDIT_REPORT.md`, `PROJECT_TECHNICAL_GUIDE.md`, `PROJECT_ARCHITECTURE.md`, `PROJECT_ENVIRONMENT_SETUP.md`, `PROJECT_HANDOFF.md`) have been written to BOTH `c:\Users\abc\Downloads\Graduation project\Down-Syndrome-Support-Assistant-main\` and `c:\Users\abc\Downloads\Graduation project\` so they are immediately accessible regardless of which folder is opened in the IDE.**
3. **`C:\Users\abc\Downloads\Down-Syndrome-Support-Assistant-main` (HISTORICAL AUGUST 2026 COPY):**
   - Contains an earlier Retrieval Lab copy **with an intact `.venv\Lib\site-packages`** (`chromadb-1.5.9`, `langchain-1.3.15`, `torch-2.13.0`, `sentence_transformers-5.7.0`, `pymupdf-1.28.2`, `fastapi-0.141.1`, `uvicorn-0.52.3`).

---

## 3. Confirmed Technology Stack & Architecture

- **Backend Framework:** FastAPI + Uvicorn + Pydantic v2
- **Frontend:** Vanilla HTML5 / CSS3 / ES6 JavaScript (`app/static/` for Retrieval Lab; `app/agent_static/` for Care Companion)
- **PDF Ingestion:** `langchain_community.document_loaders.PyMuPDFLoader` (`pymupdf` / `fitz`)
- **Chunking:** `langchain_text_splitters` (`RecursiveCharacterTextSplitter`, `CharacterTextSplitter`, `TokenTextSplitter`, `MarkdownTextSplitter`) + custom regex sentence window splitter (`src/chunking.py`)
- **Embeddings:** `langchain_huggingface.HuggingFaceEmbeddings` (`sentence-transformers` + `torch`) with `@lru_cache(maxsize=2)` and E5 prefix wrapper, plus optional `langchain_openai.OpenAIEmbeddings` (`src/embeddings.py`)
- **Vector Database:** `chromadb` (`1.5.9`) via `langchain_chroma.Chroma` (`collection_name="rag_documents"`, `hnsw:space="cosine"`, batch size `32`)
- **Retrieval & Reranking:** Vector similarity search (`top 100` pool) + query expansion (`heart defects`, `leukemia`) + lexical overlap & rare-term bonus reranking + adaptive similarity threshold (`max(0.55, top_similarity - 0.10)`) (`src/retrieval.py`)
- **LLM & Agent Routing:** Single-call unified routing + grounded generation via **Groq Cloud API** (`groq` SDK, `GROQ_API_KEY`, default model `openai/gpt-oss-120b`, `temperature=0.2`, `top_p=0.9`) routing across 5 cases (`case_1`..`case_5`), with deterministic fallback classification (`classify_case()`) and extractive evidence fallback (`_fallback_result()`) (`src/agent_runtime.py`, `src/agent_prompts.py`)

---

## 4. Current Environment & ChromaDB Status

### 4.1 Python Interpreter Status
- **Global Default (`python` in PATH):** `C:\Users\abc\AppData\Local\Programs\Python\Python314\python.exe` (Python 3.14.10). Has `Crawl4AI` and `playwright`, **missing all RAG packages**.
- **Python 3.12 (`C:\Users\abc\AppData\Local\Programs\Python\Python312`):** `python.exe` binary was deleted/uninstalled, leaving behind `Lib\site-packages` (which has all RAG packages except `groq`) and breaking `C:\Users\abc\Downloads\Down-Syndrome-Support-Assistant-main\.venv`.
- **Anaconda Python:** `C:\Users\abc\anaconda3\python.exe` (Python 3.13.9) and `C:\Users\abc\anaconda3\envs\My_Projects\python.exe` (Python 3.10.19) are valid working executables.
- **`uv` CLI:** Installed and functional (`uv 0.11.7+`); can install/restore Python 3.12 and build `.venv` cleanly.

### 4.2 ChromaDB Status & Preservation Requirements
- **Location:** `c:\Users\abc\Downloads\Graduation project\chroma\indexes\20260819T092424Z\`
- **Health:** Verified via read-only `sqlite3` inspection: **intact and uncorrupted**.
  - Collection: `rag_documents` (`id: 1d9fda86-4e0a-4a70-bbf2-32b53c0ead7c`)
  - Dimension: `768` (Model: `BAAI/bge-base-en-v1.5`)
  - Metric: `cosine`
  - Count: `1,455` chunks from `372` pages across `11` PDFs (`document_1.pdf`..`document_10.pdf`, `document_12.pdf`).
- **Blocker (`P0-3`):** `chroma/index_meta.json` hardcodes `"persist_dir": "D:\\Drafts\\Projects\\hackathon\\fainal\\chroma\\indexes\\20260819T092424Z"` and `"data_dir": "D:\\Drafts\\Projects\\hackathon\\fainal\\data"`.
- **Preservation Rule:** Do **NOT** delete `chroma/`, do **NOT** click **Process** in the Retrieval Lab UI unless you intend to overwrite the index, and back up `chroma/` before running any write operations.

---

## 5. Documentation File Locations

All 5 documentation files exist in the project root:
1. `PROJECT_AUDIT_REPORT.md` — Deep audit findings, directory comparison, ChromaDB SQLite inspection, dependency & notebook audit, and classified issue table (`P0-1` through `P3-1`).
2. `PROJECT_TECHNICAL_GUIDE.md` — Beginner-friendly explanation of RAG, embeddings, ChromaDB, Groq routing, ingestion/query walkthroughs, and file-by-file reference.
3. `PROJECT_ARCHITECTURE.md` — System architecture breakdown and 4 verified Mermaid diagrams (Overall System, Ingestion Sequence, Query/Agent Sequence, Startup/Module DAG).
4. `PROJECT_ENVIRONMENT_SETUP.md` — Python interpreter diagnosis, `uv`/`venv` setup commands, `.env` template, ChromaDB path repair notes, and startup/test commands.
5. `PROJECT_HANDOFF.md` — This continuity document for future AI agents and sessions.

---

## 6. Known Issues Summary

| Issue ID | Priority | Summary | Status |
| :--- | :--- | :--- | :--- |
| **P0-1** | **P0** | Stray `C:\Users\abc\.git` repository in user home folder + IDE opened nested v1 subfolder (`Down-Syndrome-Support-Assistant-main`) instead of complete v2 parent folder (`c:\Users\abc\Downloads\Graduation project`). | Identified & Documented |
| **P0-2** | **P0** | `Python312\python.exe` is missing (breaking `.venv`) and active `Python314` lacks all RAG/FastAPI dependencies. | Identified & Documented |
| **P0-3** | **P0** | `chroma/index_meta.json` hardcodes `D:\Drafts\Projects\hackathon\fainal\...` paths from another machine, causing `FileNotFoundError` on retrieval. | Identified & Documented |
| **P1-1** | **P1** | `.env` file (`GROQ_API_KEY`) is missing; Support Agent runs in deterministic extractive fallback mode without it. | Identified & Documented |
| **P1-2** | **P1** | Corpus difference between parent `data/` (11 PDFs matching ChromaDB) and subfolder `data/` (14 PDFs including `content_1..4.pdf`, missing `document_12.pdf`). | Identified & Documented |
| **P2-1** | **P2** | Dead code branch in `_fallback_response_for_case()` (`src/agent_runtime.py` lines 335–341). | Identified & Documented |
| **P2-2** | **P2** | `Graduation project/README.md` inconsistently references `GEMINI_API_KEY` and two-call routing on lines 133 & 267 instead of unified Groq call. | Identified & Documented |
| **P2-3** | **P2** | `notebooks/Day1..Day4.ipynb` are hackathon curriculum notebooks importing non-existent `config`, `ingest`, and `query` modules. | Identified & Documented |
| **P2-4** | **P2** | UI profile field `thyroid_status` sends a date string (`"2024-03-01"`), while `evaluate_health_alerts()` checks for `"missing" | "overdue" | "not_done"`. | Identified & Documented |
| **P3-1** | **P3** | `app/agent_static/app.js` renders `result.answer` and `result.sources` but does not render rich case fields (`recommendations`, `next_steps`, `specialist`). | Identified & Documented |

---

## 7. Tasks & Command Verification Ledger

### Completed Tasks
- [x] Verified workspace directory structure, parent folder (`c:\Users\abc\Downloads\Graduation project`), nested subfolder (`Down-Syndrome-Support-Assistant-main`), and historical `Downloads` copy.
- [x] Diagnosed the `C:\Users\abc` Git repository warning via `git rev-parse --show-toplevel`.
- [x] Read and audited every Python file in `app/`, `src/`, `tests/`, and root entry points (`run.py`, `run_agent_pipeline.py`).
- [x] Read and audited all 4 Jupyter Notebooks (`notebooks/Day1..Day4.ipynb`), `README.md`, `AGENT_CONTEXT.md`, `flow.md`, `questions_to_use.md`, and `docs/Day2.txt`.
- [x] Inspected `chroma/index_meta.json` and queried `chroma.sqlite3` in read-only mode to verify collection name (`rag_documents`), vector dimension (`768`), distance metric (`cosine`), and embedding count (`1,455`).
- [x] Audited Python installations (`Python314`, broken `Python312`, `anaconda3`, `uv`) and confirmed Playwright Chromium cache in `C:\Users\abc\AppData\Local\ms-playwright`.
- [x] Created all 5 required documentation files (`PROJECT_AUDIT_REPORT.md`, `PROJECT_TECHNICAL_GUIDE.md`, `PROJECT_ARCHITECTURE.md`, `PROJECT_ENVIRONMENT_SETUP.md`, `PROJECT_HANDOFF.md`).

### Uncompleted Tasks (Pending User Approval)
- [ ] Consolidate or switch IDE workspace to `c:\Users\abc\Downloads\Graduation project` (or sync v2 files into the desired folder).
- [ ] Provision working Python 3.12 `.venv` and install/link dependencies (`requirements.txt` including `groq`).
- [ ] Fix `D:\Drafts\...` hardcoded paths in `chroma/index_meta.json` and add relative path resolution fallback in `src/pipeline.py` / `src/vectorstore.py`.
- [ ] Create `.env` with `GROQ_API_KEY` and pre-warm `BAAI/bge-base-en-v1.5` embedding cache.
- [ ] Run unit test suite (`python -m unittest discover -s tests`) and verify live startup of both FastAPI servers (`port 8000` and `port 8001`).

### Commands Verified (Read-Only)
- `Get-Location` / `git rev-parse --show-toplevel`
- `Get-ChildItem` directory inventories across project root, parent root, `Python312`, `ms-playwright`, and `.venv`
- `python --version` (`Python 3.14.10`)
- `where.exe python` / `where.exe pip`
- `python -m pip --version` / `python -m pip list` / `python -m pip check`
- `uv python list`
- Read-only `sqlite3` query against `chroma/indexes/20260819T092424Z/chroma.sqlite3`

### Commands Not Yet Tested (Skipped Due to Read-Only Audit Mode)
- `uv venv .venv --python 3.12` / `pip install -r requirements.txt`
- `python -m unittest discover -s tests`
- `python run.py`
- `python run_agent_pipeline.py`
- `python tests/run_rag_evaluation.py`

### Files Modified or Created
- **Existing Project Files Modified:** **NONE (0 files modified)**
- **New Documentation Files Created:**
  - `PROJECT_AUDIT_REPORT.md`
  - `PROJECT_TECHNICAL_GUIDE.md`
  - `PROJECT_ARCHITECTURE.md`
  - `PROJECT_ENVIRONMENT_SETUP.md`
  - `PROJECT_HANDOFF.md`
  *(Written to both `c:\Users\abc\Downloads\Graduation project\Down-Syndrome-Support-Assistant-main\` and `c:\Users\abc\Downloads\Graduation project\`)*

---

## 8. Exact Next Recommended Action

1. **Obtain User Approval** to exit Read-Only Audit Mode and begin the **Safe Recovery & Repair Plan**:
   - Work in `c:\Users\abc\Downloads\Graduation project` (or copy the missing v2 files `app/agent_app.py`, `app/agent_static/`, `src/agent_prompts.py`, `src/agent_runtime.py`, `run_agent_pipeline.py`, `chroma/`, `tests/` into `Down-Syndrome-Support-Assistant-main` if the user prefers to stay in the subfolder).
   - Repair `chroma/index_meta.json` (`D:\Drafts\...` → local path) and make `src/pipeline.py` resolve index paths relative to `CHROMA_DIR`.
   - Restore Python 3.12 `.venv` via `uv` and verify all 17 packages from `requirements.txt`.
   - Configure `.env` with `GROQ_API_KEY`, pre-warm `BAAI/bge-base-en-v1.5`, and run `python -m unittest discover -s tests`.

---

## Instructions for the Next AI Agent

The next agent must:

1. Read `PROJECT_HANDOFF.md` first.
2. Read `PROJECT_AUDIT_REPORT.md`.
3. Read `PROJECT_TECHNICAL_GUIDE.md`.
4. Read `PROJECT_ARCHITECTURE.md`.
5. Read `PROJECT_ENVIRONMENT_SETUP.md`.
6. Inspect the actual current project files (noting the relationship between `c:\Users\abc\Downloads\Graduation project` and its nested subfolder `Down-Syndrome-Support-Assistant-main`).
7. Verify that the project has not changed unexpectedly.
8. Continue from the documented stage (awaiting/executing approved environment and path repairs).
9. Avoid repeating completed audit work.
10. Preserve the existing architecture (two FastAPI apps on ports 8000 and 8001 + shared `src/` RAG and Groq agent runtime).
11. Preserve the existing ChromaDB database (`chroma/indexes/20260819T092424Z/`, `1,455` chunks, `BAAI/bge-base-en-v1.5`).
12. Never modify files outside the approved scope.
13. Ask for approval before implementation.
14. Update `PROJECT_HANDOFF.md` after every significant step.
