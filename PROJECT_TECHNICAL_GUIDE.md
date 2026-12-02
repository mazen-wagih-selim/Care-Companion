# PROJECT TECHNICAL GUIDE — Down Syndrome Support Assistant

**Target Audience:** Project authors, university graduation defense presenters, and future developers who want a clear, from-the-ground-up explanation of how every concept and file in this project works.

---

## 1. What the Project Does (Plain-English Overview)

Parents and caregivers of individuals with Down Syndrome often need trustworthy answers to urgent health and developmental questions:
- *"When should my newborn have an echocardiogram or thyroid test?"*
- *"What physical therapy exercises can I do at home for a 6-month-old with low muscle tone (hypotonia)?"*
- *"My 10-year-old has neck pain and is refusing to walk — what should I do?"*

If a caregiver asks a standard AI chatbot (like a raw LLM without grounding), the AI relies on its general internet training memory. It might sound confident while inventing a screening schedule or missing a critical clinical red flag (such as atlantoaxial spinal instability). In healthcare, **a confident hallucination is dangerous**.

The **Down Syndrome Support Assistant** solves this problem using **Retrieval-Augmented Generation (RAG)** combined with **Clinical Guardrails** and **Case Routing**. It consists of two web applications:
1. **Retrieval Lab (`http://127.0.0.1:8000`)**: The engineering dashboard where medical guideline PDFs are ingested, split into chunks, converted into mathematical vectors (embeddings), stored in a **ChromaDB** database, and searched.
2. **Care Companion Support Agent (`http://127.0.0.1:8001/agent`)**: The caregiver chat application that remembers the patient's profile (age, Down Syndrome type, developmental stage, screening history), flags overdue screenings automatically, retrieves exact guideline passages from ChromaDB, and uses a Large Language Model (via **Groq**) under strict rules to answer **only** from the retrieved medical guidelines—with clickable page citations.

> **Important Directory Note:** On your machine, `c:\Users\abc\Downloads\Graduation project` contains the **full project** (both the Retrieval Lab and the Care Companion Support Agent, plus the built ChromaDB database and tests). The nested subfolder `c:\Users\abc\Downloads\Graduation project\Down-Syndrome-Support-Assistant-main` contains only the **Retrieval Lab** half of the project.

---

## 2. Core AI & RAG Concepts Explained Simply

### 2.1 What is RAG (Retrieval-Augmented Generation)?
Instead of asking an AI model to answer from memory, **RAG** works like an **open-book exam**:
1. **Retrieval (Finding the right pages in the textbook):** When the user asks a question, the system searches a library of verified medical PDFs (`data/*.pdf`) and pulls out the top 5 most relevant paragraphs ("chunks").
2. **Augmented Prompting (Handing the pages to the AI):** The system pastes those exact paragraphs into a hidden instruction sheet (the prompt) and tells the AI: *"Answer the user's question using ONLY these paragraphs. Cite the file name and page number for every claim. If the answer isn't in these paragraphs, say 'I don't have reliable information on this topic.'"*
3. **Generation (Writing the grounded answer):** The AI reads the retrieved paragraphs and writes a clear, caregiver-friendly summary with citations.

### 2.2 What are Embeddings?
Computers cannot directly compare the *meaning* of two sentences using simple `Ctrl+F` keyword search. For example:
- Sentence A: *"Heart evaluation for an infant"*
- Sentence B: *"Pediatric echocardiogram in newborns"*

They share zero keywords, yet they mean almost the same thing!
An **Embedding Model** (in this project, `BAAI/bge-base-en-v1.5` or `all-MiniLM-L6-v2`) converts any piece of text into a list of numbers—called a **vector** (for example, a list of 768 floating-point numbers like `[0.021, -0.084, 0.119, ...]`).
- Texts with similar meanings produce vectors that point in almost the same direction in 768-dimensional space.
- We measure how close two vectors are using **Cosine Similarity** (a score from `0.0` = completely unrelated to `1.0` = identical meaning).

### 2.3 What does ChromaDB do?
**ChromaDB** is our local **Vector Database** stored inside the `chroma/` folder.
- During **Ingestion ("Process")**, ChromaDB saves every PDF chunk's text, its 768-number embedding vector, and its citation metadata (`filename`, `page_label`, `chunk_id`) into an SQLite database (`chroma.sqlite3`) and a fast HNSW (Hierarchical Navigable Small World) binary search index (`data_level0.bin`, `header.bin`).
- During **Retrieval ("Find" or Chat)**, ChromaDB takes the user's embedded question vector and finds the closest matching document chunks in milliseconds without re-reading the PDFs.

### 2.4 What does the LLM (Groq) do?
Once ChromaDB retrieves the best guideline chunks, `src/agent_runtime.py` sends them to a Large Language Model hosted on **Groq** (`openai/gpt-oss-120b`). The LLM acts as both a **Clinical Triage Router** and a **Grounded Medical Summarizer**:
- It classifies the user's message into one of **5 cases**:
  - `case_1` (**Medical Question**): Factual questions about conditions, risks, or screening schedules.
  - `case_2` (**Activity Recommendation**): Home exercises, physical/speech therapy routines, nutrition, or daily habits.
  - `case_3` (**Health Alert**): Overdue screenings or symptom patterns suggesting a secondary condition (e.g., hypothyroidism or sleep apnea).
  - `case_4` (**Specialist Referral**): Urgent symptoms requiring a specialist (e.g., neck pain/weakness → neurosurgeon; adult memory loss → neurologist).
  - `case_5` (**General Conversation**): Greetings (`"hi"`, `"thank you"`) that don't require medical citations.
- It formats the response as strict **JSON** containing the plain-language answer, next steps, confidence level (`high`, `moderate`, `low`), and source citations.

---

## 3. Step-by-Step Walkthrough: How Documents Are Processed (Ingestion)

When you open the **Retrieval Lab** (`http://127.0.0.1:8000`) and click **Process**:

1. **Frontend Request (`app/static/app.js` → `POST /api/ingest`)**:
   The browser sends your chosen parameters (`embedding_model`, `chunk_method`, `chunk_size`, `chunk_overlap`, `k`) to FastAPI (`app/main.py`).
2. **Parameter Validation (`src/config.py` → `PipelineParams.validate()`)**:
   Verifies the model ID is one of the 22 supported models, chunk method is one of the 5 methods, `100 <= chunk_size <= 3000`, `50 <= chunk_overlap <= 100`, and `chunk_overlap < chunk_size`.
3. **PDF Loading (`src/loaders.py` → `list_pdfs()` & `load_pdf()`)**:
   Finds every `.pdf` file in `data/` and reads them page-by-page using LangChain's `PyMuPDFLoader`. Each page becomes a `Document` object stamped with:
   - `filename` (e.g., `"document_1.pdf"`)
   - `page` (0-indexed, e.g., `0`) and `page_label` (1-indexed for humans, e.g., `1`)
4. **Chunking & Citation Stamping (`src/chunking.py` → `chunk_documents()`)**:
   Splits the pages into smaller passages (~800 characters with 80 characters of overlap so sentences aren't cut in half without context). Then `_attach_citations()` stamps every chunk with:
   - `chunk_id`: e.g., `"document_1.pdf::p1::c0"`
   - `citation`: e.g., `"document_1.pdf, p.1"`
5. **Embedding & Indexing (`src/embeddings.py` & `src/vectorstore.py`)**:
   Loads the chosen embedding model (e.g., `BAAI/bge-base-en-v1.5`), creates a new timestamped folder `chroma/indexes/<timestamp>/`, embeds the chunks in batches of 32, writes `chroma/index_meta.json`, and deletes older index folders (`prune_old_indexes()`).
   Throughout steps 1–5, `RAGPipeline.ingest()` yields progress percentages (`2%` → `100%`) back to the browser via **Server-Sent Events (SSE)** so the progress bar animates smoothly.

---

## 4. Step-by-Step Walkthrough: How Questions Are Answered (Query & Agent Flow)

When a caregiver types a question into the **Care Companion Support Agent** (`http://127.0.0.1:8001/agent`) and clicks **Send**:

1. **Browser Request (`app/agent_static/app.js` → `POST /agent/api/chat`)**:
   Sends `{ message, session_id, patient_profile, k: 5 }` to `app/agent_app.py`.
2. **Session Memory Update (`src/agent_runtime.py` → `AgentMemoryStore`)**:
   Retrieves or creates the user's `AgentSession` in RAM, merges any updated patient profile fields (`age_years`, `down_syndrome_type`, `development_stage`, `thyroid_status`), and logs the user's message with a timestamp.
3. **Hybrid Retrieval & Guardrail Filtering (`src/pipeline.py` & `src/retrieval.py`)**:
   - Reads `chroma/index_meta.json` to find which embedding model (`BAAI/bge-base-en-v1.5`) and folder (`chroma/indexes/20260819T092424Z`) were used to build the database.
   - Expands medical terms if needed (`_expanded_query()` adds cardiac or leukemia clinical terms).
   - Queries ChromaDB for the top 100 candidate chunks by cosine distance (`similarity = 1 - distance`).
   - **Lexical Reranking:** Boosts chunks that contain exact keywords (especially rare medical terms) from the user's question:
     `rerank_score = similarity + 0.40 * lexical_overlap + 0.25 * rare_term_matches`.
   - **Similarity Guardrail:** Sorts by `rerank_score`, keeps the top candidates, and filters out any chunk whose semantic similarity is below `threshold = max(0.55, top_similarity - 0.10)`. If no chunk passes `0.55`, 0 chunks are returned so the LLM is forced to refuse rather than hallucinate!
4. **Unified Prompt Construction (`build_unified_prompt()`)**:
   Combines `UNIFIED_AGENT_SYSTEM_PROMPT` (`src/agent_prompts.py`) with a JSON user payload containing:
   - `user_query`
   - `patient_profile`
   - `conversation_history` (last 8 messages)
   - `evidence_context` (the retrieved chunks formatted with `[Source: filename | page: X | similarity: Y]`)
5. **Groq LLM Call & Fallback Safety Net (`_llm_request()`)**:
   - Calls Groq's `openai/gpt-oss-120b` model (`temperature=0.2`).
   - Parses the returned JSON (`_parse_json_response()`), normalizes the citations against the retrieved metadata (`_normalise_sources()`), and logs any `case_3` health alert into the session.
   - **What if Groq is offline or `GROQ_API_KEY` is missing?** The system never crashes! It catches the error, runs a deterministic keyword classifier (`classify_case()`), and returns the top 3 retrieved PDF excerpts directly to the caregiver (`_fallback_result()`).
6. **UI Rendering (`app/agent_static/app.js`)**:
   Displays the answer in the chat window (color-coded red for `case_3` warnings, amber for `case_4` specialist referrals), lists the sources below the message, updates the **Care Alerts** drawer via `POST /agent/api/alerts`, and lets the user click any message to inspect the source cards in the right-hand **Evidence** drawer.

---

## 5. Guide to Every Major Folder and Python File

### Root Files
- **`run.py`**: Starts the **Retrieval Lab** FastAPI server on `http://127.0.0.1:8000`.
- **`run_agent_pipeline.py`** *(in parent root)*: Starts the **Care Companion Support Agent** FastAPI server on `http://127.0.0.1:8001`.
- **`requirements.txt`**: Lists the 17 Python libraries required to run the backend, embeddings, ChromaDB, PDF parsing, and Groq LLM client.
- **`questions_to_use.md`**: A benchmark bank of 40 clinical test questions (Q1–Q40) divided across Cases 1–4 with difficulty ratings and expected guideline answers.
- **`AGENT_CONTEXT.md`** & **`flow.md`** *(in parent root)*: Hackathon design specification and detailed request-to-response trace documentation.

### `app/` (Web Servers & Frontends)
- **`app/main.py`**: FastAPI application for the Retrieval Lab (`/`, `/api/options`, `/api/status`, `/api/ingest`, `/api/retrieve`).
- **`app/static/` (`index.html`, `app.js`, `styles.css`)**: Dark-themed UI for the Retrieval Lab with sliders for chunk size/overlap/k, dropdowns for embedding models and chunking methods, SSE progress bar, and chunk similarity cards.
- **`app/agent_app.py`** *(in parent root)*: FastAPI application for the Care Companion Support Agent (`/agent`, `/agent/api/health`, `/agent/api/chat`, `/agent/api/alerts`, `/agent/api/session/{session_id}`).
- **`app/agent_static/` (`index.html`, `app.js`, `styles.css`)** *(in parent root)*: Calming teal-themed caregiver chat interface with a left slide-out **Patient Profile & Care Alerts** drawer and a right slide-out **Evidence** drawer.

### `src/` (Core RAG & Agent Engine)
- **`src/config.py`**: Central source of truth for directory paths (`DATA_DIR`, `CHROMA_DIR`, `INDEX_META_PATH`), parameter bounds, the 5 `CHUNK_METHODS`, the 22 `EMBEDDING_MODELS`, and the `PipelineParams` dataclass.
- **`src/loaders.py`**: Discovers PDFs in `data/` and loads pages with `PyMuPDFLoader`, attaching citation-ready page metadata.
- **`src/chunking.py`**: Implements the 5 text-splitting algorithms (`recursive`, `character`, `token`, `sentence`, `markdown`), attaches `chunk_id` and `citation` metadata, and sanitizes metadata for ChromaDB.
- **`src/embeddings.py`**: Factory that instantiates local `HuggingFaceEmbeddings` (with automatic CUDA/CPU detection and E5 `"query: "`/`"passage: "` prefixing) or `OpenAIEmbeddings`, wrapped in an `@lru_cache(maxsize=2)`.
- **`src/vectorstore.py`**: Creates and loads persistent ChromaDB collections (`rag_documents`, cosine distance), batches document insertions (32 chunks/batch), reads/writes `chroma/index_meta.json`, and prunes old timestamped index directories.
- **`src/retrieval.py`**: Queries ChromaDB, expands domain terms, computes hybrid semantic + lexical reranking scores, applies the `0.55` minimum similarity guardrail, and formats retrieved chunks.
- **`src/pipeline.py`**: Defines `RAGPipeline` (`ingest()`, `retrieve()`, `status()`), connecting `loaders.py`, `chunking.py`, `embeddings.py`, `vectorstore.py`, and `retrieval.py` into a clean API used by both FastAPI servers.
- **`src/agent_prompts.py`** *(in parent root)*: Contains `UNIFIED_AGENT_SYSTEM_PROMPT` (single-call router + grounded responder for Cases 1–5), `MAIN_ROUTER_SYSTEM_PROMPT`, and individual `CASE_PROMPTS`.
- **`src/agent_runtime.py`** *(in parent root)*: Contains `CaseType`, `AgentSession`, `AgentMemoryStore`, Groq API caller `_llm_request()`, JSON parser `_parse_json_response()`, deterministic fallback router `classify_case()`, extractive fallback `_fallback_result()`, rule-based alert engine `evaluate_health_alerts()`, and `AgentPipeline`.

### `data/`, `chroma/`, `notebooks/`, `docs/`, and `tests/`
- **`data/`**: Holds the source medical PDFs (`document_1.pdf` .. `document_12.pdf`, plus `content_1..4.pdf` in the subfolder).
- **`chroma/`** *(in parent root)*: Holds `index_meta.json` and `indexes/20260819T092424Z/` (the persisted 1,455-chunk vector database).
- **`notebooks/`**: Holds `Day1_Document_Ingestion.ipynb`, `Day2_Retrieval_Optimization.ipynb`, `Day3_Grounded_Generation.ipynb`, and `Day4_Safety_Evaluation.ipynb` (educational hackathon curriculum notebooks).
- **`docs/`**: Holds hackathon presentation slides and reference documents (`AI AGEDNDA.pdf`, `AI_Lifestyle_Companion_Architecture_Document.pdf`, `Day 1.pdf`, `Day 2.pdf`, `Day 3.pdf`, `Day2.txt`).
- **`tests/`** *(in parent root)*: Holds `test_agent_router.py`, `test_rag_evaluation.py`, `run_rag_evaluation.py`, and `rag_test_log.json`.
