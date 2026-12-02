# PROJECT AUDIT REPORT — Down Syndrome Support Assistant (RAG System)

**Audit Date:** 2026-11-29  
**Audit Mode:** STRICT READ-ONLY (Zero source code, environment, or database modifications performed)  
**Active IDE Workspace:** `c:\Users\abc\Downloads\Graduation project\Down-Syndrome-Support-Assistant-main`  
**Parent Complete Project Root:** `c:\Users\abc\Downloads\Graduation project`

---

## 1. Executive Summary

This report presents a comprehensive, code-verified engineering recovery and audit of the **Down Syndrome Support Assistant** graduation project.

### Key Architectural Discovery: The Two-Directory Split
Our first and most critical finding explains why several modules (`app/agent_app.py`, `src/agent_runtime.py`, `src/agent_prompts.py`, `tests/`, and `chroma/`) appeared in your memory or IDE history while your currently opened subfolder (`Down-Syndrome-Support-Assistant-main`) only showed a subset of files:

1. **Parent Folder (`c:\Users\abc\Downloads\Graduation project`) — Complete Two-App System (v2):**
   Contains **both** the **Retrieval Lab** (`run.py`, port `8000`) and the **Care Companion Support Agent** (`run_agent_pipeline.py`, port `8001`), plus the pre-built **ChromaDB vector database** (`chroma/`, 1,455 embedded chunks from 11 PDFs using `BAAI/bge-base-en-v1.5`), lexical reranking in `src/retrieval.py`, Groq LLM integration (`src/agent_runtime.py`, `src/agent_prompts.py`), and the unit/evaluation test suite (`tests/`).
2. **Opened Subfolder (`c:\Users\abc\Downloads\Graduation project\Down-Syndrome-Support-Assistant-main`) — Baseline Retrieval Lab Template (v1):**
   Contains only the standalone **Retrieval Lab** (`run.py`, port `8000`) with 14 PDFs in `data/` (including `content_1.pdf`..`content_4.pdf`), no `chroma/` folder yet, no agent router/LLM runtime, and no `tests/` directory.
3. **Sibling Folder (`c:\Users\abc\Downloads\Graduation project\Down-Syndrome-Support-Assistant`) & Earlier Copy (`C:\Users\abc\Downloads\Down-Syndrome-Support-Assistant-main`):**
   Historical copies from August–September 2026. The August copy in `C:\Users\abc\Downloads\Down-Syndrome-Support-Assistant-main` still holds a populated `.venv` directory and a built `chroma/` index.

### Critical Blockers Found (Summary)
- **P0-1 (Git Repository Root Contamination):** A `.git` directory exists at `C:\Users\abc\.git`, turning your entire Windows user home directory into a single Git repository and causing the IDE "too many active changes" warning.
- **P0-2 (Broken Python 3.12 Interpreter & Missing Packages on Python 3.14):** Python 3.12 (`C:\Users\abc\AppData\Local\Programs\Python\Python312`) was partially uninstalled — its `Lib\site-packages` (containing `chromadb`, `langchain`, `torch`, `sentence-transformers`, `fastapi`, `pymupdf`, `jupyterlab`) still exists on disk, but `python.exe` is missing! Meanwhile, the active global `python.exe` is **Python 3.14.10**, which has `Crawl4AI` and `playwright` installed but **none** of the RAG dependencies (`fastapi`, `uvicorn`, `chromadb`, `langchain`, `torch`, `sentence-transformers`, `pymupdf`, `groq`).
- **P0-3 (Hardcoded External Machine Paths in `chroma/index_meta.json`):** The existing ChromaDB metadata file in `c:\Users\abc\Downloads\Graduation project\chroma\index_meta.json` hardcodes `"persist_dir": "D:\\Drafts\\Projects\\hackathon\\fainal\\chroma\\indexes\\20260819T092424Z"` and `"data_dir": "D:\\Drafts\\Projects\\hackathon\\fainal\\data"`. On this machine (`C:\Users\abc\...`), `RAGPipeline.retrieve()` checks if `D:\Drafts\...` exists and raises `FileNotFoundError("No Chroma index found. Run Process first.")` even though the valid SQLite/HNSW database (`1,455` chunks, `768-d`) is sitting right next to it!
- **P1-1 (Missing `.env` & `GROQ_API_KEY`):** Neither directory currently contains a `.env` file. Without `GROQ_API_KEY`, the Support Agent gracefully falls back to deterministic rule-based classification (`classify_case()`) and extractive raw chunk output (`_fallback_result()`), rather than live LLM generation.

---

## 2. Project Purpose

The **Down Syndrome Support Assistant** is an evidence-grounded clinical decision support and caregiver Q&A system built around authoritative Down Syndrome medical guidelines (AAP 2022 Pediatric Guidelines, GDSF 2024 Adult Care Guidelines, JAMA Guidelines, CDC, NIH/NICHD, NYS DOH Early Intervention, APTA ChoosePT, and PubMed Nutrition/Exercise reviews).

It serves two primary workflows:
1. **Retrieval Lab (`http://127.0.0.1:8000`)**: An interactive RAG experimentation workbench allowing engineers to select from 22 embedding models (19 local Hugging Face models + 3 OpenAI models), 5 chunking strategies (`recursive`, `character`, `token`, `sentence`, `markdown`), configurable chunk sizes (`100–3000`), chunk overlaps (`50–100`), and `k` (`1–20`), stream live PDF ingestion progress via Server-Sent Events (SSE), and inspect retrieved chunks with similarity metrics.
2. **Care Companion Support Agent (`http://127.0.0.1:8001/agent`)**: A caregiver-facing chat assistant with patient profile personalization (`age_years`, `down_syndrome_type`, `development_stage`, `thyroid_status`), deterministic proactive clinical alerts, single-call LLM case routing (`case_1` Medical Q&A, `case_2` Activity Recommendation, `case_3` Health Alert, `case_4` Specialist Referral, `case_5` General Conversation), strict citation grounding, and an interactive Evidence Drawer.

---

## 3. Technology Stack

| Layer | Technology / Library | Version Requirement (`requirements.txt`) | Actual Role in Codebase |
| :--- | :--- | :--- | :--- |
| **Web Backend** | `fastapi` + `uvicorn[standard]` + `pydantic` | `>=0.115.0` / `>=0.30.0` / `>=2.0.0` | Serves REST endpoints, SSE ingestion stream, and static HTML/JS/CSS frontends on ports `8000` and `8001`. |
| **Frontend UI** | Vanilla HTML5, CSS3, ES6 JavaScript | Native browser | Two zero-build SPA frontends: `app/static/` (Retrieval Lab) and `app/agent_static/` (Care Companion). |
| **RAG Framework** | `langchain`, `langchain-core`, `langchain-community` | `>=0.3.0` | Document abstraction (`Document`) and loader/vectorstore integration. |
| **PDF Parsing** | `pymupdf` (`fitz`) via `PyMuPDFLoader` | `>=1.24.0` | Extracts page text and metadata (`page`, `source`, `total_pages`) from PDFs in `data/`. |
| **Text Chunking** | `langchain-text-splitters` + custom regex + `tiktoken` | `>=0.3.0` / `>=0.7.0` | Implements 5 chunking methods (`RecursiveCharacterTextSplitter`, `CharacterTextSplitter`, `TokenTextSplitter`, custom `_sentence_chunks`, `MarkdownTextSplitter`). |
| **Embeddings** | `langchain-huggingface`, `sentence-transformers`, `torch`, `langchain-openai` | `>=0.1.0` / `>=3.0.0` / `>=2.2.0` / `>=0.2.0` | Generates normalized dense vectors locally on CPU/CUDA (default `all-MiniLM-L6-v2` or `BAAI/bge-base-en-v1.5`) or via OpenAI API. |
| **Vector Database** | `chromadb` + `langchain-chroma` | `>=0.5.0` / `>=0.2.0` | Persistent local HNSW cosine-distance vector store under `chroma/indexes/<timestamp>/`. |
| **LLM Generation** | `groq` Python SDK | `>=0.30.0` (in full root) | Calls Groq Chat Completions API (default model `openai/gpt-oss-120b`, `temperature=0.2`, `top_p=0.9`). |
| **Configuration** | `python-dotenv` | `>=1.0.0` | Loads `.env` from project root (`GROQ_API_KEY`, `GROQ_MODEL`, `OPENAI_API_KEY`). |

---

## 4. Workspace & Project Structure Audit

### 4.1 Investigation of the Git Warning (`C:\Users\abc`)
- **Command Verified:** `git rev-parse --show-toplevel`
- **Output:** `C:/Users/abc`
- **Root Cause:** Someone previously ran `git init` inside `C:\Users\abc`. Because neither `c:\Users\abc\Downloads\Graduation project` nor `c:\Users\abc\Downloads\Graduation project\Down-Syndrome-Support-Assistant-main` has its own `.git` folder (it was downloaded as a ZIP archive), Git walks up the parent directory tree and attaches to `C:\Users\abc\.git`. That causes the IDE to scan every file in `AppData`, `Downloads`, `Documents`, and `Desktop` as untracked Git changes.

### 4.2 Side-by-Side Comparison of the Project Directories

| Component / Path | Opened Workspace (`...\Down-Syndrome-Support-Assistant-main`) | Parent Folder (`c:\Users\abc\Downloads\Graduation project`) | Historical Folder (`C:\Users\abc\Downloads\Down-Syndrome-Support-Assistant-main`) |
| :--- | :--- | :--- | :--- |
| `run.py` (Port 8000) | Present (Retrieval Lab launcher) | Present (Retrieval Lab launcher) | Present |
| `run_agent_pipeline.py` (Port 8001) | **Missing** | **Present** (Support Agent launcher) | Missing |
| `app/main.py` & `app/static/` | Present | Present (identical) | Present |
| `app/agent_app.py` & `app/agent_static/` | **Missing** | **Present** (Care Companion UI & API) | Missing |
| `src/config.py`, `loaders.py`, `chunking.py`, `embeddings.py` | Present | Present (identical) | Present |
| `src/vectorstore.py` | Present (74 lines) | Present (83 lines — adds Chroma key migration safety) | Present |
| `src/retrieval.py` | Present (58 lines — pure cosine top-k) | Present (123 lines — query expansion + lexical reranking + adaptive threshold `0.55`) | Present |
| `src/pipeline.py` | Present (145 lines) | Present (158 lines — adds `_type` auto-rebuild fallback) | Present |
| `src/agent_prompts.py` & `src/agent_runtime.py` | **Missing** | **Present** (327 lines & 501 lines) | Missing |
| `chroma/` (Persisted Vector DB) | **Missing** (not built yet) | **Present** (`20260819T092424Z`, 1,455 chunks, 15.2 MB SQLite) | **Present** (built index + `.venv`) |
| `data/*.pdf` | **14 PDFs** (`content_1..4.pdf` + `document_1..10.pdf`) | **11 PDFs** (`document_1..10.pdf` + `document_12.pdf`) | 14 PDFs |
| `tests/` | **Missing** | **Present** (`test_agent_router.py`, `test_rag_evaluation.py`, `run_rag_evaluation.py`, `rag_test_log.json`) | Missing |
| `AGENT_CONTEXT.md` & `flow.md` | **Missing** | **Present** | Missing |
| `notebooks/Day1..Day4.ipynb` | Present (4 notebooks) | Present (4 identical notebooks) | Present |
| `docs/` | Present (5 PDFs + `Day2.txt`) | Present (5 PDFs + `Day2.txt`) | Present |

---

## 5. Python Environment & Interpreter Audit

### 5.1 Installed Python Distributions on This Machine
We executed read-only diagnostics (`python --version`, `where.exe python`, `uv python list`, and directory scans of `C:\Users\abc\AppData\Local\Programs\Python` and `C:\Users\abc\anaconda3`):

1. **Python 3.14.10 (Global Default in `PATH`):**
   - **Executable:** `C:\Users\abc\AppData\Local\Programs\Python\Python314\python.exe`
   - **Installed Packages:** Has `Crawl4AI 0.9.5`, `playwright 1.65.1`, `patchright 1.64.4`, `pydantic 2.14.3`, `tiktoken 0.14.0`, `tokenizers 0.23.3`, `huggingface_hub 2.4.0`, `python-dotenv 1.2.4`, `openai 3.50.0`, `numpy 2.5.4`, `scipy 1.18.1`, `nltk 3.10.4`, `rank-bm25 0.2.2`.
   - **Missing Packages for this RAG Project:** `fastapi`, `uvicorn`, `chromadb`, `langchain`, `langchain-core`, `langchain-community`, `langchain-chroma`, `langchain-huggingface`, `langchain-text-splitters`, `langchain-openai`, `sentence-transformers`, `torch`, `pymupdf`, `groq`.
   - **Compatibility Note:** Python 3.14 is bleeding-edge; several compiled C/Rust wheels (`chromadb` / `onnxruntime` / `torch`) frequently encounter wheel availability issues on Python 3.14 compared to Python 3.10–3.12.

2. **Python 3.12 (`C:\Users\abc\AppData\Local\Programs\Python\Python312`) — Broken Installation (Missing Executable!):**
   - **Why the IDE Warned "Invalid Python Interpreter":** The folder `C:\Users\abc\AppData\Local\Programs\Python\Python312` still exists and contains `Lib\site-packages\` and `Scripts\`, **but `python.exe` itself is gone** from the root of `Python312`!
   - **Orphaned Virtual Environment:** The historical folder `C:\Users\abc\Downloads\Down-Syndrome-Support-Assistant-main\.venv` has `pyvenv.cfg` pointing to `home = C:\Users\abc\AppData\Local\Programs\Python\Python312` (`version_info = 3.12.10`, created by `uv 0.11.7`). Because the base `Python312\python.exe` was deleted, any `.venv` or IDE configuration pointing to Python 3.12 fails with an invalid interpreter warning.
   - **Valuable Discovery:** Both `Python312\Lib\site-packages` and `C:\Users\abc\Downloads\Down-Syndrome-Support-Assistant-main\.venv\Lib\site-packages` still contain the wheel files/packages installed when the project ran (`chromadb-1.5.9`, `fastapi-0.128.8`/`0.141.1`, `langchain-1.3.15`, `langchain_chroma-1.1.0`, `langchain_community-0.4.2`, `langchain_huggingface-1.2.2`, `pymupdf-1.28.2`, `sentence_transformers-5.7.0`, `torch-2.13.0`, `uvicorn-0.49.0`/`0.52.3`).

3. **Anaconda Python 3.13.9 & Conda Env `My_Projects` (Python 3.10.19):**
   - `C:\Users\abc\anaconda3\python.exe` (Python 3.13.9) — working executable, base conda packages only.
   - `C:\Users\abc\anaconda3\envs\My_Projects\python.exe` (Python 3.10.19) — working executable, minimal packages.
   - `uv` is also installed on the system and can provision a fresh `cpython-3.12.14` executable or virtual environment automatically.

---

## 6. Dependency Analysis (`requirements.txt`)

- **Opened Subfolder (`Down-Syndrome-Support-Assistant-main/requirements.txt`):** 16 packages (`langchain`, `langchain-community`, `langchain-chroma`, `langchain-huggingface`, `langchain-text-splitters`, `langchain-openai`, `langchain-core`, `chromadb`, `sentence-transformers`, `pymupdf`, `fastapi`, `uvicorn[standard]`, `pydantic`, `tiktoken`, `torch`, `python-dotenv`).
- **Parent Folder (`Graduation project/requirements.txt`):** Same 16 packages **plus** `groq>=0.30.0` (line 17) required by `src/agent_runtime.py`.
- **Unpinned Upper Bounds Risk:** Every dependency uses `>=` without an upper bound (e.g., `chromadb>=0.5.0`, `langchain>=0.3.0`). We verified from the preserved `.venv` that the project actually ran with `chromadb==1.5.9`, `langchain==1.3.15`, `langchain-chroma==1.1.0`, `sentence-transformers==5.7.0`, `torch==2.13.0`, `pymupdf==1.28.2`, and `fastapi==0.141.1`.

---

## 7. Complete RAG Architecture & Code Trace

The project implements a **7-Stage Grounded Clinical RAG Architecture** split across two FastAPI apps sharing `src/`:

1. **Document Loading (`src/loaders.py`)**:
   - `list_pdfs(data_dir)` locates all `*.pdf` files in `data/` sorted alphabetically.
   - `load_pdf(pdf_path)` parses each PDF with `PyMuPDFLoader(str(path)).load()` and enriches every page's `Document.metadata` with `source` (resolved absolute path), `filename`, `page` (0-indexed int), `page_label` (1-indexed int), `file_stem`, and `loader="PyMuPDFLoader"`.
2. **Text Cleaning & Chunking (`src/chunking.py`)**:
   - `chunk_documents(documents, params)` dispatches to one of 5 chunkers:
     - `recursive`: `RecursiveCharacterTextSplitter` with separators `["\n\n", "\n", ". ", "? ", "! ", "; ", ", ", " ", ""]`.
     - `character`: `CharacterTextSplitter` on `"\n\n"`.
     - `token`: `TokenTextSplitter` (using `tiktoken`), with automatic fallback to `RecursiveCharacterTextSplitter` if tokenizer initialization fails.
     - `sentence`: Custom `_sentence_chunks()` using regex `r"(?<=[.!?])\s+"` and a sliding sentence overlap buffer.
     - `markdown`: `MarkdownTextSplitter`.
   - `_attach_citations()` strips whitespace, drops empty chunks, generates deterministic chunk IDs (`{filename}::p{page_label}::c{index}`), formats human-readable citations (`{filename}, p.{page_label}`), records chunking/embedding parameters, and sanitizes metadata via `_chroma_safe_metadata()` (converting any non-primitive `str|int|float|bool` values to `str` and dropping `None`).
3. **Embedding Generation (`src/embeddings.py`)**:
   - `build_embeddings(model_id)` looks up the model in `EMBEDDING_MODELS` (`src/config.py`).
   - For `"provider": "huggingface"`, instantiates `HuggingFaceEmbeddings(model_name=model_id, model_kwargs={"device": _device()}, encode_kwargs={"normalize_embeddings": True})`.
   - Automatically detects E5 models (`_is_e5()`) and wraps them in `PrefixedEmbeddings` to prepend `"query: "` and `"passage: "`.
   - For `"provider": "openai"`, validates `OPENAI_API_KEY` and instantiates `OpenAIEmbeddings`.
   - `get_cached_embeddings(model_id)` uses `@lru_cache(maxsize=2)` to avoid reloading weights on every query.
4. **Vector Storage (`src/vectorstore.py`)**:
   - Uses `langchain_chroma.Chroma` with `collection_name="rag_documents"` and `collection_metadata={"hnsw:space": "cosine"}`.
   - Each ingestion run creates a new timestamped directory `chroma/indexes/<YYYYMMDDTHHMMSSZ>/`, inserts chunks in batches of `EMBED_BATCH_SIZE = 32` using `chunk_id` as the Chroma document ID, writes `chroma/index_meta.json`, and calls `prune_old_indexes()` to delete previous timestamped folders.
5. **Retrieval & Reranking (`src/retrieval.py`)**:
   - **Baseline version (`Down-Syndrome-Support-Assistant-main/src/retrieval.py`):** Runs `vectorstore.similarity_search_with_score(query, k=k)` and converts cosine distance to similarity (`clamp(1.0 - distance, 0.0, 1.0)`).
   - **Enhanced version (`Graduation project/src/retrieval.py`):**
     - Expands domain queries via `_expanded_query()` (adding `"congenital ventricular atrioventricular septal"` for heart defect queries and `"acute lymphoblastic myeloid bruising fatigue"` for leukemia queries).
     - Fetches a candidate pool of up to `LEXICAL_RERANK_POOL = 100` chunks from Chroma.
     - Tokenizes and stems plural `"s"` via `_query_terms()`.
     - Computes a hybrid `rerank_score = similarity + (0.40 * lexical_ratio) + (0.25 * rare_term_matches)`.
     - Sorts by `rerank_score`, keeps `max(k, 10)` candidates, and filters out chunks below an adaptive guardrail threshold: `threshold = max(0.55, top_candidate_similarity - 0.10)`.
6. **Agent Routing, Prompt Construction & LLM Generation (`src/agent_prompts.py` & `src/agent_runtime.py` in Parent Root)**:
   - `AgentPipeline.handle_message()` updates in-memory `AgentSession` (`history` + `profile`), retrieves evidence via `RAGPipeline.retrieve()`, and calls `build_unified_prompt()` which packs `UNIFIED_AGENT_SYSTEM_PROMPT` along with `user_query`, `patient_profile`, the last 8 conversation turns, and formatted `evidence_context` (`[Source: filename | page: X | similarity: Y]\ntext`).
   - `_llm_request()` calls Groq (`client.chat.completions.create`) with model `DEFAULT_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")`, `temperature=0.2`, `top_p=0.9`.
   - In a single unified JSON response, the LLM classifies the query into `case_1` (Medical Question), `case_2` (Activity Recommendation), `case_3` (Health Alert), `case_4` (Specialist Referral), or `case_5` (General Conversation) and outputs the case-specific JSON schema.
   - `_normalise_sources()` maps LLM-returned citations back to retrieved chunk metadata.
   - If `GROQ_API_KEY` is missing or the API call fails, `handle_message()` catches the exception, classifies the query deterministically with `classify_case()`, and returns extractive guideline snippets via `_fallback_response_for_case()`.
7. **Deterministic Clinical Alerts (`evaluate_health_alerts()` in `src/agent_runtime.py`)**:
   - Runs independently of the LLM on `/agent/api/alerts` to flag overdue cardiac screening, overdue/missing thyroid screening (`age_months >= 12`), overdue hearing screening, neurologic/sleep behavioral red flags (`neck pain`, `refuses to walk`, `sleep apnea`, `mood change`), adult cognitive decline (`age_years >= 18`), and overdue milestone screenings.

---

## 8. Deep ChromaDB Architecture & Inspection

We inspected the actual binary and SQLite files in `c:\Users\abc\Downloads\Graduation project\chroma\` using Python's built-in `sqlite3` library in read-only mode:

- **Active Index Directory:** `c:\Users\abc\Downloads\Graduation project\chroma\indexes\20260819T092424Z\`
- **Database Files & Sizes:**
  - `chroma/index_meta.json` (`704 bytes`)
  - `chroma/indexes/20260819T092424Z/chroma.sqlite3` (`15,286,272 bytes` / ~15.3 MB)
  - `chroma/indexes/20260819T092424Z/724ce60d-2f1f-4ddb-af32-e24b316f688a/data_level0.bin` (`321,200 bytes`)
  - `chroma/indexes/20260819T092424Z/724ce60d-2f1f-4ddb-af32-e24b316f688a/header.bin` (`100 bytes`)
  - `chroma/indexes/20260819T092424Z/724ce60d-2f1f-4ddb-af32-e24b316f688a/length.bin` (`400 bytes`)
  - `chroma/indexes/20260819T092424Z/724ce60d-2f1f-4ddb-af32-e24b316f688a/link_lists.bin` (`0 bytes`)
- **Verified SQLite Internal State:**
  - **Collection ID:** `1d9fda86-4e0a-4a70-bbf2-32b53c0ead7c`
  - **Collection Name:** `rag_documents`
  - **Vector Dimension:** `768` (matches `BAAI/bge-base-en-v1.5`)
  - **Distance Metric:** `hnsw:space = cosine`
  - **Collection Config JSON:** `'{}'` (Chroma 1.x format; compatible with `chromadb==1.5.9`)
  - **Total Stored Embeddings:** `1,455` chunks across `372` pages from `11` PDFs (`document_1.pdf` through `document_10.pdf` and `document_12.pdf`, built with `chunk_method="recursive"`, `chunk_size=800`, `chunk_overlap=80`).
  - **Database Health:** **100% intact and uncorrupted.**
- **Critical Path Mismatch in `chroma/index_meta.json` (Issue P0-3):**
  - `chroma/index_meta.json` contains paths from the original teammate's machine (`D:\Drafts\Projects\hackathon\fainal\chroma\indexes\20260819T092424Z`).
  - When `RAGPipeline.retrieve()` runs on this computer, it passes `meta["persist_dir"]` (`D:\Drafts\...`) to `load_index()`, which checks `if not Path(persist_dir).exists(): raise FileNotFoundError("No Chroma index found. Run Process first.")`.
  - **Preservation Warning:** Also note that `RAGPipeline.retrieve()` has a `except KeyError` block that automatically triggers `self.ingest(params)` and `prune_old_indexes()` if a Chroma version mismatch occurs. Therefore, **never run with an incompatible ChromaDB version (<1.0) or trigger `Process` before backing up `chroma/`**, and update `chroma/index_meta.json` to point to the local path (or resolve it relative to `CHROMA_DIR`) during the repair phase.

---

## 9. Browser, Chromium & Model Download Investigation

### 9.1 Why You Remembered a Long Chromium Download
Your recollection of downloading Chromium via the terminal is **100% confirmed by system telemetry**, and we determined why it happened:
- **Evidence on Machine:**
  - Global Python 3.14 has `Crawl4AI 0.9.5`, `playwright 1.65.1`, `playwright-stealth 2.0.3`, and `patchright 1.64.4` installed.
  - `C:\Users\abc\AppData\Local\ms-playwright\` contains two full Chromium distributions (`chromium-1248`, `chromium-1254`, `chromium_headless_shell-1248`, `chromium_headless_shell-1254`, `ffmpeg-1013`, `winldd-1007`), which were downloaded via `playwright install chromium` or `crawl4ai-setup`.
- **Is Chromium Used by the RAG Application?**
  - **No.** Neither `src/` nor `app/` imports `playwright`, `crawl4ai`, or `selenium`. The RAG pipeline parses local PDFs in `data/` using `PyMuPDFLoader` (`pymupdf`).
  - Crawl4AI/Playwright Chromium was either used earlier during the hackathon to scrape web guidelines into PDFs, or installed globally for another project. **You do NOT need to re-download Chromium to run the Down Syndrome RAG system.**

### 9.2 Required Model Downloads
- **Hugging Face Embedding Models (`BAAI/bge-base-en-v1.5` & `sentence-transformers/all-MiniLM-L6-v2`):**
  - The existing ChromaDB index (`1,455` chunks) was embedded with **`BAAI/bge-base-en-v1.5`** (768-dimensional vectors, ~440 MB download).
  - The UI default in `src/config.py` is **`sentence-transformers/all-MiniLM-L6-v2`** (384-dimensional vectors, ~90 MB download).
  - Currently, `C:\Users\abc\.cache\huggingface\hub` does not exist or is empty on this user profile. On the first query against the existing database, `HuggingFaceEmbeddings` will download `BAAI/bge-base-en-v1.5` (~440 MB) from Hugging Face Hub once and cache it locally.

---

## 10. API & AI Model Integration Analysis

| Provider | Environment Variable | Model Name | Where Used | Fallback / Error Handling |
| :--- | :--- | :--- | :--- | :--- |
| **Groq Cloud API** | `GROQ_API_KEY`, `GROQ_MODEL` | Default: `openai/gpt-oss-120b` | `src/agent_runtime.py` (`_llm_request()`) for unified case classification & grounded answer generation. | If `GROQ_API_KEY` is unset or API errors occur, `handle_message()` catches the exception and runs deterministic `classify_case()` + `_fallback_response_for_case()` (returning top-3 extracted PDF chunks with citations). No retry/timeout parameters are explicitly passed to `Groq()`. |
| **Hugging Face (Local)** | None (runs locally via `torch` + `sentence-transformers`) | 19 models in `src/config.py` (Active DB uses `BAAI/bge-base-en-v1.5`; UI default is `all-MiniLM-L6-v2`) | `src/embeddings.py` (`build_embeddings()`) for document & query embedding. | Selects `"cuda"` if `torch.cuda.is_available()` else `"cpu"`. |
| **OpenAI API (Optional)** | `OPENAI_API_KEY` | `text-embedding-3-small`, `text-embedding-3-large`, `text-embedding-ada-002` | `src/embeddings.py` (`build_embeddings()`) only if user selects an OpenAI embedding model in the Retrieval Lab dropdown. | Raises `ValueError("OpenAI embeddings require OPENAI_API_KEY in the environment.")` if selected without key. Not needed for default local operation. |

> **Documentation Inconsistency Found (Issue P2-2):** `Graduation project/README.md` mentions `GEMINI_API_KEY` and "Gemini request" on lines 133 and 267, whereas lines 39–40 and the actual code (`src/agent_runtime.py`) exclusively use **Groq** (`GROQ_API_KEY` and `GROQ_MODEL=openai/gpt-oss-120b`).

---

## 11. Jupyter Notebooks Analysis (`notebooks/Day1..Day4.ipynb`)

We inspected all four notebooks (`Day1_Document_Ingestion.ipynb`, `Day2_Retrieval_Optimization.ipynb`, `Day3_Grounded_Generation.ipynb`, `Day4_Safety_Evaluation.ipynb`):
- **Origin & Purpose:** They are educational curriculum notebooks from the *"AI Clinical Decision Support Lite Hackathon · Plan B"* starter kit (referencing `data/WHO_Hypertension_Guideline_2021.pdf`).
- **Architectural Disconnect (Issue P2-3):**
  - The notebooks import modules from an older starter-kit layout that **does not exist** in this repository:
    - `import config` (at root, expecting `config.CHUNK_SIZE`, `config.OPENAI_CHAT_MODEL` — whereas this repo has `src/config.py` with `DEFAULT_CHUNK_SIZE`).
    - `from ingest import load_pdfs, chunk_documents, build_index, get_embedding_function` (no `ingest.py` exists; replaced by `src/loaders.py`, `src/chunking.py`, `src/embeddings.py`, `src/vectorstore.py`).
    - `from query import load_index, retrieve` (no `query.py` exists; replaced by `src/retrieval.py` and `src/pipeline.py`).
    - They also reference `../eval/Day2_Evaluation_Test_Set.csv`, `../eval/Day4_Starter_Benchmark.csv`, and `../schema/response_schema.json`, none of which exist in the repository.
- **Conclusion:** The notebooks are reference training material from the 5-day hackathon curriculum and are **not executed by the application**. Executing their cells as-is will immediately raise `ModuleNotFoundError: No module named 'config'` / `'ingest'`.

---

## 12. Tests & RAG Evaluation Audit (`tests/`)

In the complete project root (`c:\Users\abc\Downloads\Graduation project\tests\`), three test/evaluation files and one log artifact exist:
1. **`tests/test_agent_router.py` (159 lines):** `unittest` suite with 9 unit tests verifying `classify_case()`, `build_case_prompt()`, `build_unified_prompt()`, single-call LLM routing via `unittest.mock.patch`, `case_5` citation suppression, `evaluate_health_alerts()`, session alert persistence, extractive fallback behavior, and `_normalise_sources()`. Does not require external APIs or ChromaDB (uses mocks).
2. **`tests/test_rag_evaluation.py` (38 lines):** `unittest` suite with 4 unit tests verifying `questions_to_use.md` parsing (40 questions across `case_1..case_4`), deterministic seeded sampling (`choose_questions()`), profile rotation/overrides (`profile_for()`), and atomic JSON log writing (`write_log()`).
3. **`tests/run_rag_evaluation.py` (202 lines):** End-to-end RAG benchmark runner that samples 12 questions (seed `20260819`) from `questions_to_use.md`, pairs them with 5 rotating patient profiles (`newborn`, `infant`, `child`, `teenager`, `adult`) plus question-specific clinical overrides (`Q21..Q31`), runs `AgentPipeline.handle_message()`, and writes `tests/rag_test_log.json`.
4. **`tests/rag_test_log.json` (713 lines):** Recorded evaluation log from `2026-08-19T23:28:05Z` showing real end-to-end retrieval and Groq LLM answers across 12 test questions (`Q14`, `Q40`, `Q26`, `Q25`, etc.).
   - **Notable Finding in Recorded Log (Issue P2-4):** In `tests/rag_test_log.json`, several questions without explicit `PROFILE_OVERRIDES` received a mismatched rotating profile (e.g., `Q14` asks about exercise for an **adult** with Down Syndrome to reduce Alzheimer's risk, but `position=0` assigned the `newborn` 10-day-old profile; `Q40` asks about a child avoiding eye contact and was routed to `case_3` instead of `case_4`).

---

## 13. Confirmed Problems, Suspected Problems & Classification

### Confirmed Problems

| Issue ID | Priority | File Path(s) | Description | Evidence | Expected Impact | Recommended Action (Requires Approval) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **P0-1** | **P0 (Critical)** | `C:\Users\abc\.git` & Workspace Root | Entire Windows user directory `C:\Users\abc` is initialized as a Git repository, and the IDE opened the nested baseline subfolder (`Down-Syndrome-Support-Assistant-main`) instead of the complete parent project (`c:\Users\abc\Downloads\Graduation project`). | `git rev-parse --show-toplevel` outputs `C:/Users/abc`. Subfolder lacks `app/agent_app.py`, `src/agent_runtime.py`, `chroma/`, and `tests/`. | IDE displays "too many active changes" across the entire OS user profile; running from the subfolder misses the entire Care Companion Support Agent, tests, and Chroma database. | Open `c:\Users\abc\Downloads\Graduation project` as the primary workspace (or initialize a local `.git` repository inside the project root) and remove/rename the stray `C:\Users\abc\.git` folder if created accidentally. |
| **P0-2** | **P0 (Critical)** | Python Environment (`Python312` & `Python314`) | `Python312\python.exe` is missing (partially uninstalled), breaking existing `.venv` and IDE interpreter associations. Global `Python314` lacks all core RAG packages (`fastapi`, `uvicorn`, `chromadb`, `langchain*`, `torch`, `sentence-transformers`, `pymupdf`, `groq`). | `Python312\python.exe` does not exist; `python -m pip list` on Python 3.14 shows zero RAG/FastAPI packages installed. | Neither `python run.py`, `python run_agent_pipeline.py`, nor `python -m unittest` can start in the current terminal environment. | Restore Python 3.12 (`uv python install 3.12` or repair Python 3.12 installer) and create/relink a project `.venv` (reusing the cached wheels/site-packages or installing `requirements.txt`). |
| **P0-3** | **P0 (Critical)** | `c:\Users\abc\Downloads\Graduation project\chroma\index_meta.json` & `src/pipeline.py` | `chroma/index_meta.json` contains hardcoded `D:\Drafts\Projects\hackathon\fainal\...` paths for `persist_dir` and `data_dir` from another computer. | `index_meta.json` lines 7–8 point to `D:\Drafts\...`. `load_index()` checks `Path(persist_dir).exists()` and raises `FileNotFoundError`. | Even with dependencies installed, every query to `/api/retrieve` or `/agent/api/chat` will fail with HTTP 409 / `FileNotFoundError: No Chroma index found. Run Process first.` | Update `persist_dir` and `data_dir` in `chroma/index_meta.json` to the current machine's paths, and update `src/pipeline.py` / `src/vectorstore.py` to resolve `persist_dir` relative to `CHROMA_DIR` if the stored absolute path is from another machine. |
| **P1-1** | **P1 (High)** | `.env` (Project Root) | No `.env` file exists in either project directory (`GROQ_API_KEY` is unset). | File search for `*.env*` returned 0 files. `_llm_request()` raises `RuntimeError("GROQ_API_KEY is not set.")`. | Support Agent (`/agent/api/chat`) cannot call Groq LLM and falls back to deterministic keyword routing + raw chunk excerpts. | Create `.env` in the active project root with `GROQ_API_KEY=<your_key>` and `GROQ_MODEL=openai/gpt-oss-120b`. |
| **P1-2** | **P1 (High)** | `c:\Users\abc\Downloads\Graduation project\data\` vs `Down-Syndrome-Support-Assistant-main\data\` | Corpus split between folders: parent `data/` has 11 PDFs (`document_1..10.pdf`, `document_12.pdf`), whereas subfolder `data/` has 14 PDFs (`content_1..4.pdf`, `document_1..10.pdf`, missing `document_12.pdf`). | Directory listing comparison of both `data/` folders and `chroma/index_meta.json`. | The existing ChromaDB index (`1,455` chunks) matches the 11 PDFs in the parent `data/` folder. Re-running `Process` without awareness would overwrite the index or change the corpus. | Keep the 11 PDFs that match the existing `chroma/` index in the parent project; only merge `content_1..4.pdf` if you intentionally plan to rebuild the Chroma index. |
| **P2-1** | **P2 (Medium)** | `src/agent_runtime.py` (lines 333–341) | Unreachable dead code in `_fallback_response_for_case()` for `CaseType.ACTIVITY_RECOMMENDATION` and schema mismatch on fallback. | Line 333 checks `if case in {CaseType.MEDICAL_QUESTION, CaseType.ACTIVITY_RECOMMENDATION}: return _fallback_result(retrieved)`, making line 335 `if case == CaseType.ACTIVITY_RECOMMENDATION:` unreachable. | Minor; `_fallback_result()` is intentionally returned for both Case 1 and Case 2 (and tested by `test_agent_router.py`), leaving lines 335–341 dead code. | Clean up dead branch if refactoring is approved later. |
| **P2-2** | **P2 (Medium)** | `c:\Users\abc\Downloads\Graduation project\README.md` (lines 115–138, 267) | `README.md` contains outdated architectural statements claiming two-call routing and `GEMINI_API_KEY`, contradicting `flow.md` and `src/agent_runtime.py` (which uses one unified Groq call and `GROQ_API_KEY`). | Compare `README.md` lines 133/267 vs `src/agent_runtime.py` lines 29, 89–114, 441–458. | Confuses developers or graduation defense reviewers reading `README.md`. | Align `README.md` with `flow.md` and `src/agent_runtime.py` when edits are approved. |
| **P2-3** | **P2 (Medium)** | `notebooks/Day1..Day4.ipynb` | All 4 notebooks reference starter-kit files (`ingest.py`, `query.py`, `config.py`, `eval/*.csv`, `schema/response_schema.json`) that do not exist in the repository. | Direct code inspection of notebook cells in Section 11. | Running any notebook cell fails immediately with `ModuleNotFoundError`. | Treat `notebooks/` as historical hackathon curriculum artifacts, or add an adapter module if live notebook execution is desired for the defense. |
| **P2-4** | **P2 (Medium)** | `app/agent_static/app.js` (lines 186–194) & `src/agent_runtime.py` (lines 374–410) | Profile field mismatch between Support Agent UI and backend alert evaluator: UI sends `thyroid_status: "2024-03-01"` (a date string), whereas `evaluate_health_alerts()` checks `str(profile.get("thyroid_status", "")).lower() in {"missing", "overdue", "not_done"}`. | `app/agent_static/index.html` line 53 sets `value="2024-03-01"`, while `src/agent_runtime.py` line 385 checks for `"missing"`, `"overdue"`, or `"not_done"`. | Entering an old date (e.g., `2022-01-01`) in the UI's "Last thyroid" field will not trigger `THYROID_CHECK_OVERDUE` unless the user literally types `overdue` or `missing`. | Support date-diff parsing (>12 months old) in `evaluate_health_alerts()` in addition to status keywords when code fixes are approved. |
| **P3-1** | **P3 (Low)** | `app/agent_static/app.js` (lines 165–174) | Chat UI displays `result.answer` and `result.sources`, but does not render the rich structured fields (`recommendations`, `next_steps`, `what_to_watch`, `specialist`, `what_to_tell_the_doctor`, `while_waiting`) returned by the unified LLM JSON schema. | `app/agent_static/app.js` line 166 only passes `result.answer` and `result.sources` to `renderMessage()`. | The LLM generates rich structured guidance (e.g. home activity steps, specialist preparation checklist) that remains hidden in the JSON payload unless rendered in the UI. | Optional UI enhancement to render structured cards for `recommendations`, `next_steps`, and specialist referral details. |

### Suspected / Runtime-Dependent Risks
1. **First-Query Latency / Hugging Face Hub Download (`BAAI/bge-base-en-v1.5`):** Because `BAAI/bge-base-en-v1.5` (~440 MB) is not yet cached in `C:\Users\abc\.cache\huggingface\hub`, the very first call to `/api/retrieve` or `/agent/api/chat` will block while downloading the model weights over the internet. If demonstrated on slow Wi-Fi without pre-warming the cache, the first query will appear to hang for 1–3 minutes.
2. **Accidental Click on "Process" in Retrieval Lab During Demo:** Clicking **Process** in the Retrieval Lab (`http://127.0.0.1:8000`) immediately creates a new Chroma index using whatever embedding model is selected in the dropdown (defaulting to `all-MiniLM-L6-v2`), re-embeds all 372 pages on CPU (takingseveral minutes), and **deletes (`prune_old_indexes`) the existing `BAAI/bge-base-en-v1.5` index**!

---

## 14. Recommended Repair Plan (Awaiting User Approval)

Do **not** execute any of these steps until explicitly approved:

1. **Step 1 — Consolidate on the Complete Project Root (`c:\Users\abc\Downloads\Graduation project`):**
   - Switch the active workspace to `c:\Users\abc\Downloads\Graduation project` (or copy the missing agent/chroma/test files into `Down-Syndrome-Support-Assistant-main` if you prefer that folder name) and back up `chroma/indexes/20260819T092424Z/` before any testing.
2. **Step 2 — Fix the Python 3.12 Environment (`P0-2`):**
   - Re-provision the Python 3.12 base executable (`uv python install 3.12.10` or repair Python 3.12) so the existing `.venv` and `Python312\Lib\site-packages` (which already have `torch`, `chromadb 1.5.9`, `langchain`, `sentence-transformers`, `pymupdf`, `fastapi`, `uvicorn`) work immediately, then install `groq>=0.30.0`.
3. **Step 3 — Fix Hardcoded Paths in `chroma/index_meta.json` (`P0-3`):**
   - Update `persist_dir` and `data_dir` in `chroma/index_meta.json` to match the local machine path, and add a relative-path fallback in `src/vectorstore.py` / `src/pipeline.py` so the pre-built 1,455-chunk ChromaDB index loads instantaneously without rebuilding.
4. **Step 4 — Configure `.env` & Pre-Warm `BAAI/bge-base-en-v1.5` (`P1-1`):**
   - Create `.env` with `GROQ_API_KEY` and `GROQ_MODEL=openai/gpt-oss-120b`.
   - Pre-load `BAAI/bge-base-en-v1.5` once so weights are cached locally in `.cache/huggingface/` before the university demonstration.
5. **Step 5 — Run Unit Tests & Smoke-Test Both Servers:**
   - Run `python -m unittest discover -s tests` (verifying all 13 unit tests pass).
   - Start Retrieval Lab (`python run.py` on port `8000`) and Support Agent (`python run_agent_pipeline.py` on port `8001/agent`) and verify live query retrieval and grounded response generation.
