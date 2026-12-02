# PROJECT ARCHITECTURE — Down Syndrome Support Assistant

This document describes the verified software architecture of the **Down Syndrome Support Assistant** across both its **Retrieval Lab** (`port 8000`) and **Care Companion Support Agent** (`port 8001`) applications, backed by code-traced Mermaid diagrams.

---

## 1. System Overview & Component Responsibilities

The system is architected as **two modular FastAPI web applications** sharing a single core RAG engine (`src/`) and a single persistent **ChromaDB** vector store (`chroma/`):

1. **Retrieval Lab Application (`run.py` → `app/main.py` + `app/static/`)**
   - **Responsibility:** Corpus ingestion, chunking/embedding experimentation, ChromaDB index building, and raw semantic/lexical retrieval inspection.
   - **Port:** `127.0.0.1:8000`
2. **Care Companion Support Agent (`run_agent_pipeline.py` → `app/agent_app.py` + `app/agent_static/`)** *(located in parent root `c:\Users\abc\Downloads\Graduation project`)*
   - **Responsibility:** Caregiver conversational UI, patient profile management, deterministic proactive clinical alerts, single-call LLM case routing (`case_1`..`case_5`), grounded answer generation via Groq (`openai/gpt-oss-120b`), and interactive evidence verification.
   - **Port:** `127.0.0.1:8001`
3. **Shared Core RAG Engine (`src/config.py`, `loaders.py`, `chunking.py`, `embeddings.py`, `vectorstore.py`, `retrieval.py`, `pipeline.py`)**
   - **Responsibility:** Stateless orchestration of PDF parsing (`PyMuPDFLoader`), 5-strategy text chunking, local Hugging Face / OpenAI embedding generation, ChromaDB persistence, and hybrid semantic + lexical retrieval.
4. **Agent Routing & Grounding Engine (`src/agent_prompts.py`, `src/agent_runtime.py`)** *(located in parent root)*
   - **Responsibility:** In-memory session/profile state (`AgentMemoryStore`), prompt assembly (`build_unified_prompt()`), Groq API communication (`_llm_request()`), citation normalization (`_normalise_sources()`), deterministic fallback classification/extraction (`classify_case()`, `_fallback_result()`), and rule-based health alert evaluation (`evaluate_health_alerts()`).

---

## 2. Diagram 1: Overall System Architecture

```mermaid
flowchart TB
    subgraph Client["Browser Frontends"]
        UI_Lab["Retrieval Lab UI<br/>(app/static/index.html + app.js)<br/>http://127.0.0.1:8000"]
        UI_Agent["Care Companion UI<br/>(app/agent_static/index.html + app.js)<br/>http://127.0.0.1:8001/agent"]
    end

    subgraph FastAPI_Layer["FastAPI Web Backends"]
        API_Lab["Retrieval Lab API<br/>(run.py -> app/main.py)"]
        API_Agent["Support Agent API<br/>(run_agent_pipeline.py -> app/agent_app.py)"]
    end

    subgraph Agent_Layer["Agent Runtime & Prompts (src/)"]
        Runtime["AgentPipeline<br/>(src/agent_runtime.py)"]
        Memory["AgentMemoryStore<br/>(In-RAM Sessions & Profiles)"]
        Alerts["evaluate_health_alerts()<br/>(Deterministic Clinical Rules)"]
        Prompts["UNIFIED_AGENT_SYSTEM_PROMPT<br/>(src/agent_prompts.py)"]
        Fallback["classify_case() + _fallback_result()<br/>(Deterministic Extractive Fallback)"]
    end

    subgraph RAG_Core["Core RAG Engine (src/)"]
        Pipeline["RAGPipeline<br/>(src/pipeline.py)"]
        Config["PipelineParams & Catalogs<br/>(src/config.py)"]
        Loaders["PyMuPDFLoader Wrapper<br/>(src/loaders.py)"]
        Chunking["5-Strategy Chunker & Citations<br/>(src/chunking.py)"]
        Embed["Embedding Factory & LRU Cache<br/>(src/embeddings.py)"]
        VStore["ChromaDB Manager<br/>(src/vectorstore.py)"]
        Retrieve["Hybrid Semantic + Lexical Retriever<br/>(src/retrieval.py)"]
    end

    subgraph Storage_External["Persistent Storage & External Models"]
        PDFs[("data/*.pdf<br/>(Medical Guideline PDFs)")]
        ChromaDB[("chroma/indexes/<timestamp>/<br/>chroma.sqlite3 + HNSW binary<br/>chroma/index_meta.json")]
        HF["Local Hugging Face Models<br/>(BAAI/bge-base-en-v1.5 / MiniLM)<br/>PyTorch CPU/CUDA"]
        OpenAI["OpenAI Embeddings API<br/>(Optional: OPENAI_API_KEY)"]
        Groq["Groq Cloud LLM API<br/>(GROQ_API_KEY)<br/>Model: openai/gpt-oss-120b"]
    end

    UI_Lab -->|"GET /api/options, /api/status<br/>POST /api/ingest (SSE), /api/retrieve"| API_Lab
    UI_Agent -->|"GET /agent/api/health, /session<br/>POST /agent/api/chat, /alerts"| API_Agent

    API_Lab --> Pipeline
    API_Agent --> Runtime
    Runtime --> Memory
    Runtime --> Alerts
    Runtime --> Prompts
    Runtime --> Pipeline
    Runtime -->|"JSON Chat Completion"| Groq
    Runtime -.->|"On Missing Key / Error"| Fallback

    Pipeline --> Config
    Pipeline --> Loaders
    Pipeline --> Chunking
    Pipeline --> Embed
    Pipeline --> VStore
    Pipeline --> Retrieve

    Loaders --> PDFs
    Embed --> HF
    Embed -.-> OpenAI
    VStore --> ChromaDB
    Retrieve --> ChromaDB
```

---

## 3. Diagram 2: Document Ingestion Pipeline (`POST /api/ingest`)

```mermaid
sequenceDiagram
    autonumber
    actor User as Engineer (Retrieval Lab UI)
    participant JS as app/static/app.js
    participant API as app/main.py
    participant Pipe as RAGPipeline.ingest()
    participant Load as src/loaders.py
    participant Chunk as src/chunking.py
    participant Emb as src/embeddings.py
    participant VS as src/vectorstore.py
    participant DB as chroma/ Filesystem

    User->>JS: Select model, chunk method, size, overlap & click "Process"
    JS->>API: POST /api/ingest (JSON payload)
    API->>Pipe: Validate PipelineParams & start SSE generator
    Pipe-->>JS: SSE {stage: "start", percent: 2}
    Pipe->>Load: list_pdfs(data_dir)
    Load-->>Pipe: Sorted list of *.pdf paths
    loop For each PDF file in data/
        Pipe-->>JS: SSE {stage: "load", message: "Parsing PDF (i/N)", percent: 8..30}
        Pipe->>Load: load_pdf(pdf_path) via PyMuPDFLoader
        Load-->>Pipe: Page Documents with filename, page, page_label
    end
    Pipe-->>JS: SSE {stage: "chunk", percent: 32}
    Pipe->>Chunk: chunk_documents(documents, params)
    Note over Chunk: Splits via recursive/character/token/sentence/markdown<br/>Attaches chunk_id ("file::p1::c0") & citation ("file, p.1")<br/>Sanitizes metadata for ChromaDB
    Chunk-->>Pipe: Cited Document chunks (e.g., 1,455 chunks)
    Pipe-->>JS: SSE {stage: "reset", percent: 38}
    Pipe->>Emb: clear_embedding_cache() & build_embeddings(model_id)
    Pipe->>VS: create_index(embeddings, "chroma/indexes/<timestamp>")
    VS->>DB: Initialize Chroma HNSW cosine collection ("rag_documents")
    loop Batches of 32 chunks (EMBED_BATCH_SIZE = 32)
        Pipe->>VS: add_chunk_batch(vectorstore, batch)
        VS->>Emb: embed_documents(batch_texts)
        VS->>DB: Insert vectors, documents, metadata & chunk_ids
        Pipe-->>JS: SSE {stage: "embed", percent: 40..90}
    end
    Pipe->>VS: save_index_meta(params, extra_counts)
    VS->>DB: Write chroma/index_meta.json
    Pipe->>VS: prune_old_indexes(keep_dir=new_persist_dir)
    VS->>DB: Delete older timestamped folders in chroma/indexes/
    Pipe-->>JS: SSE {stage: "complete", percent: 100, result: {...}}
    JS->>User: Update Index Badge & enable "Find" button
```

---

## 4. Diagram 3: Query, Hybrid Retrieval & Unified Agent Pipeline (`POST /agent/api/chat`)

```mermaid
sequenceDiagram
    autonumber
    actor Caregiver as Caregiver (Support Agent UI)
    participant UI as app/agent_static/app.js
    participant App as app/agent_app.py
    participant Agent as AgentPipeline.handle_message()
    participant Mem as AgentMemoryStore
    participant Pipe as RAGPipeline.retrieve()
    participant Ret as src/retrieval.py
    participant Chroma as ChromaDB (rag_documents)
    participant LLM as Groq API (openai/gpt-oss-120b)

    Caregiver->>UI: Enter question & click "Send"
    UI->>App: POST /agent/api/chat {message, session_id, patient_profile, k: 5}
    App->>Agent: handle_message(user_input, session_id, profile, k=5)
    Agent->>Mem: get_or_create(session_id, profile) & add_message("user", user_input)
    Agent->>Pipe: retrieve(user_input, k=5)
    Pipe->>Pipe: load_index_meta() from chroma/index_meta.json
    Pipe->>Pipe: get_cached_embeddings(meta["embedding_model"])
    Pipe->>Chroma: load_index(embeddings, meta["persist_dir"])
    Pipe->>Ret: retrieve_chunks(vectorstore, query, k=5)
    Note over Ret: 1. _expanded_query() adds heart/leukemia synonyms<br/>2. Fetch top 100 candidates via cosine distance<br/>3. similarity = clamp(1 - distance, 0, 1)<br/>4. rerank_score = similarity + 0.40*lexical + 0.25*rare_bonus<br/>5. Sort & keep top max(k, 10)<br/>6. Filter: keep chunks >= max(0.55, top_sim - 0.10)
    Ret-->>Pipe: Filtered cited chunks + similarity metrics
    Pipe-->>Agent: retrieved dict
    Agent->>Agent: build_unified_prompt(query, profile, history[-8:], retrieved)
    alt GROQ_API_KEY is configured and Groq API succeeds
        Agent->>LLM: _llm_request(UNIFIED_AGENT_SYSTEM_PROMPT, user_prompt_json)
        LLM-->>Agent: Single JSON response (case_1..case_5 + grounded answer + sources)
        Agent->>Agent: _parse_json_response() & _normalise_sources()
    else GROQ_API_KEY missing or API error / invalid JSON
        Agent->>Agent: classify_case(user_input, profile) (Deterministic rule router)
        Agent->>Agent: _fallback_response_for_case(case, retrieved) (Extractive top-3 chunks)
        Agent->>Agent: _normalise_sources()
    end
    opt If case == case_3 (HEALTH_ALERT)
        Agent->>Mem: Append alert to session.alerts
    end
    Agent->>Mem: add_message("assistant", json_result)
    Agent-->>App: {case, case_label, result, retrieval}
    App-->>UI: HTTP 200 JSON
    UI->>Caregiver: Render chat bubble, citations & Evidence drawer cards
    UI->>App: POST /agent/api/alerts (Refresh deterministic + session alerts)
```

---

## 5. Diagram 4: Application Startup & Module Dependency Graph

```mermaid
flowchart LR
    subgraph EntryPoints["CLI Entry Points"]
        RunLab["run.py<br/>(uvicorn app.main:app :8000)"]
        RunAgent["run_agent_pipeline.py<br/>(uvicorn app.agent_app:app :8001)"]
    end

    subgraph FastAPIApps["app/ Package"]
        MainPy["app/main.py"]
        AgentAppPy["app/agent_app.py"]
    end

    subgraph SrcPackage["src/ Package"]
        AgentRuntime["src/agent_runtime.py"]
        AgentPrompts["src/agent_prompts.py"]
        PipelinePy["src/pipeline.py"]
        ConfigPy["src/config.py"]
        LoadersPy["src/loaders.py"]
        ChunkingPy["src/chunking.py"]
        EmbeddingsPy["src/embeddings.py"]
        VectorstorePy["src/vectorstore.py"]
        RetrievalPy["src/retrieval.py"]
    end

    RunLab --> MainPy
    RunAgent --> AgentAppPy

    MainPy --> ConfigPy
    MainPy --> PipelinePy

    AgentAppPy --> AgentRuntime
    AgentRuntime --> AgentPrompts
    AgentRuntime --> PipelinePy

    PipelinePy --> ConfigPy
    PipelinePy --> LoadersPy
    PipelinePy --> ChunkingPy
    PipelinePy --> EmbeddingsPy
    PipelinePy --> VectorstorePy
    PipelinePy --> RetrievalPy

    ChunkingPy --> ConfigPy
    EmbeddingsPy --> ConfigPy
    VectorstorePy --> ConfigPy
```

### Module Dependency Cleanliness
- **Zero Circular Imports:** The dependency graph is a strict Directed Acyclic Graph (DAG). `src/config.py`, `src/loaders.py`, `src/retrieval.py`, and `src/agent_prompts.py` are leaf modules with no internal cross-imports.
- **Process-Local State Boundaries:**
  - `app/main.py` instantiates one module-level `pipeline = RAGPipeline()` (stateless; reads `chroma/index_meta.json` on each call).
  - `app/agent_app.py` instantiates one module-level `agent_pipeline = AgentPipeline()`, which holds `self.memory = AgentMemoryStore()` in process RAM and `self.pipeline = RAGPipeline()`.
  - `src/embeddings.py` holds an `@lru_cache(maxsize=2)` on `get_cached_embeddings(model_id)` so the 768-d PyTorch embedding model stays warm in memory across requests.
