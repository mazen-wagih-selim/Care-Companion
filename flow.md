# Architecture Flow

This document describes the current architecture in the workspace and the exact path from a caregiver's query to the structured LLM response.

The project has two related applications:

1. **Support Agent** on port `8001`: the user-facing Down Syndrome care assistant. It retrieves evidence, asks one LLM call to classify and answer, and returns a structured result.
2. **Retrieval Lab** on port `8000`: the administration and inspection UI used to ingest PDFs and inspect the Chroma retrieval results. The Support Agent uses the index created by this application.

The active implementation is the root-level `app/` and `src/` directories. The `Down-Syndrome-Support-Assistant/` directory is a separate, older or parallel copy and is not imported by the root application.

## High-Level Architecture

```text
PDF files in data/
        |
        v
Retrieval Lab: /api/ingest
        |
        +--> PyMuPDF page documents
        +--> chunking strategy + citation metadata
        +--> embedding model
        +--> persisted Chroma index
        +--> chroma/index_meta.json

Browser at /agent
        |
        | POST /agent/api/chat
        v
app/agent_app.py
        |
        v
AgentPipeline.handle_message()
        |
        +--> in-memory session/profile update
        +--> RAGPipeline.retrieve()
        |       +--> load active index metadata
        |       +--> load embedding model and Chroma index
        |       +--> vector search
        |       +--> lexical reranking and similarity filtering
        |
        +--> build_unified_prompt()
        |       +--> user query
        |       +--> patient profile
        |       +--> last eight history entries
        |       +--> retrieved evidence chunks
        |
        +--> Groq chat completion
        |       +--> unified routing and answer generation
        |       +--> JSON-only response
        |
        +--> JSON parsing and fallback if needed
        +--> save assistant message in session memory
        v
Browser renders answer, case, citations, and retrieval diagnostics
```

## 1. Startup and Browser Entry

### Support Agent

1. `python run_agent_pipeline.py` starts Uvicorn with `app.agent_app:app` on `127.0.0.1:8001`.
2. Importing `app.agent_app` creates a FastAPI application and one global `AgentPipeline` instance.
3. `GET /agent` returns `app/agent_static/index.html`.
4. The HTML loads `app/agent_static/styles.css` and `app/agent_static/app.js`.
5. The browser creates a session ID, initializes a patient profile, requests deterministic alerts, and displays the chat interface.

### Retrieval Lab

1. `python run.py` starts Uvicorn with `app.main:app` on `127.0.0.1:8000`.
2. `GET /` returns `app/static/index.html`.
3. The page loads its CSS and JavaScript, calls `/api/options` to populate controls, and calls `/api/status` to display the current index.

Both FastAPI modules add the repository root to `sys.path` and attempt to load environment variables from `.env` with `python-dotenv`.

## 2. Building the Knowledge Index

The Support Agent expects an existing index. Build it from the Retrieval Lab by selecting parameters and pressing **Process**.

1. `app/static/app.js` sends the selected embedding model, chunk method, chunk size, overlap, and `k` to `POST /api/ingest`.
2. `app/main.py` validates the request with `IngestRequest`, creates `PipelineParams`, and returns a Server-Sent Events stream.
3. `RAGPipeline.ingest()` validates the parameters again and calls `list_pdfs()` in `src/loaders.py`.
4. Every `*.pdf` in `data/` is loaded with `PyMuPDFLoader`. Each page becomes a LangChain `Document` containing filename, page number, page label, and source metadata.
5. `chunk_documents()` selects one of five strategies: recursive, character, token, sentence-window, or markdown-aware splitting.
6. `_attach_citations()` adds a stable chunk ID, citation string, chunk settings, and embedding model to every non-empty chunk. Metadata is converted to Chroma-safe primitive values.
7. `build_embeddings()` creates the selected Hugging Face or OpenAI embedding implementation. Local models use CUDA when available and CPU otherwise. E5 models receive the required `query:` and `passage:` prefixes.
8. `create_index()` creates a timestamped Chroma collection using cosine distance.
9. Chunks are added in batches of 32 through `add_chunk_batch()`.
10. `save_index_meta()` writes the active settings and source statistics to `chroma/index_meta.json`. Older timestamped indexes are deleted by `prune_old_indexes()`.
11. Progress events are serialized by `_sse()` and consumed by the Retrieval Lab frontend until the `complete` event arrives.

The persisted data is split into two parts:

- `chroma/indexes/<timestamp>/`: Chroma's vector database files.
- `chroma/index_meta.json`: the pointer and configuration needed to reopen the active index.

## 3. Query-to-LLM Flow

This is the live path for a user message.

### Step 1: User submits a message

`app/agent_static/app.js` performs:

```json
{
  "message": "What activities can support speech development?",
  "session_id": "session-...",
  "patient_profile": {
    "age_years": 6,
    "down_syndrome_type": "Trisomy 21",
    "development_stage": "Early childhood"
  },
  "k": 5
}
```

The request is sent to `POST /agent/api/chat`.

### Step 2: FastAPI validates and forwards

`app/agent_app.py` parses the body with `ChatRequest`:

- `message` must contain at least one character.
- `session_id` defaults to `default-session`.
- `patient_profile` defaults to an empty dictionary.
- `k` must be between 1 and 10 and defaults to 5.

The endpoint calls `agent_pipeline.handle_message(...)` and returns its dictionary as JSON.

### Step 3: Session state is updated

`AgentPipeline.handle_message()` asks `AgentMemoryStore` for the session. A new `AgentSession` is created if necessary; an incoming profile is merged into the stored profile. The user message is appended to history with its role and UTC timestamp.

This memory is process-local. It is lost when the server restarts and is not backed by a database.

### Step 4: Evidence is retrieved

`handle_message()` calls `self.pipeline.retrieve(user_input, k)`.

`RAGPipeline.retrieve()`:

1. Reads `chroma/index_meta.json` with `load_index_meta()`.
2. Fails with a clear error if ingestion has not created an index.
3. Reconstructs `PipelineParams` from the saved index configuration.
4. Loads the cached embedding model with `get_cached_embeddings()`.
5. Opens the persisted Chroma collection with `load_index()`.
6. Rebuilds the index if an incompatible old Chroma configuration is detected.
7. Calls `retrieve_chunks()` in `src/retrieval.py`.

`retrieve_chunks()` performs the following ranking work:

1. Trims and validates the query.
2. Expands a few recognized terms, such as heart defects or leukemia, to improve semantic recall.
3. Requests a candidate pool from Chroma using vector similarity.
4. Converts Chroma cosine distance to a score using `1 - distance`, clamped to the range 0 to 1.
5. Computes lexical overlap between query terms and document terms.
6. Adds lexical and rare-term bonuses to the semantic score.
7. Sorts candidates by the combined rerank score.
8. Keeps at most `k` candidates, then removes weak results using:

   ```text
   threshold = max(0.55, top_similarity - 0.10)
   ```

9. Returns the selected chunks, scores, source metadata, and retrieval diagnostics.

The retrieval result is not yet an answer. It is the evidence packet that will be supplied to the LLM.

### Step 5: The prompt is assembled

`build_unified_prompt()` creates two messages:

- `UNIFIED_AGENT_SYSTEM_PROMPT` from `src/agent_prompts.py`: instructions for classification, evidence grounding, medical caution, output shape, and JSON-only formatting.
- A JSON user prompt containing:
  - `user_query`
  - `patient_profile`
  - the most recent eight history entries
  - `evidence_context`

`build_evidence_context()` converts each retrieved chunk into a labeled block containing filename, page, similarity, and text. The LLM therefore receives the source excerpts and their citation metadata in the same request as the question.

### Step 6: One LLM call routes and answers

`_llm_request()` in `src/agent_runtime.py`:

1. Checks that `GROQ_API_KEY` exists.
2. Creates a `groq.Groq` client.
3. Calls `client.chat.completions.create()` with the configured `GROQ_MODEL` or the default `openai/gpt-oss-120b`.
4. Sends the system prompt and JSON user prompt.
5. Uses low-variance settings: `temperature=0.2` and `top_p=0.9`.
6. Returns the text from the first model choice.

The current `handle_message()` path deliberately uses one unified call. The model both chooses `case_1` through `case_4` and generates the matching response in that same JSON result. The four cases are:

| Case | Meaning | Typical request |
| --- | --- | --- |
| `case_1` | Medical question | Screening, symptoms, risks, or factual health information |
| `case_2` | Activity recommendation | Therapy, exercise, routines, nutrition, or caregiver activities |
| `case_3` | Health alert | Overdue screening, missing follow-up, or a profile risk signal |
| `case_4` | Specialist referral | Urgent symptoms or a situation needing specialist review |

The system prompt requires factual claims to come only from `evidence_context`, asks for cautious caregiver-friendly language, and defines a JSON schema for each case.

### Step 7: JSON is parsed and fallback behavior is applied

`_parse_json_response()` removes optional Markdown code fences and parses the model output. If the response contains surrounding text, it attempts to parse the substring from the first `{` to the last `}`.

If the call fails, the JSON is invalid, or the case is missing/unknown:

1. `classify_case()` applies deterministic keyword and profile rules.
2. `_fallback_response_for_case()` returns a conservative response.
3. For medical and activity requests, `_fallback_result()` preserves up to three retrieved evidence excerpts and their citations when possible.
4. If there is no evidence, the assistant says it does not have reliable information.

### Step 8: History is saved and the HTTP response is returned

The assistant result is serialized and appended to the same session history. The endpoint returns:

```json
{
  "case": "case_2",
  "case_label": "ACTIVITY_RECOMMENDATION",
  "result": {
    "answer": "...",
    "recommendations": [],
    "sources": [],
    "confidence": "moderate"
  },
  "retrieval": {
    "query": "...",
    "chunks": []
  }
}
```

`agent_static/app.js` displays `result.answer`, styles alerts and referrals based on the selected case, and makes returned sources selectable in the Evidence panel. It then calls `/agent/api/alerts` to refresh deterministic care alerts.

## 4. Deterministic Health Alerts

Health alerts are separate from LLM generation. `POST /agent/api/alerts` calls `AgentPipeline.evaluate_alerts()`, which delegates to `evaluate_health_alerts()`.

The rules can detect:

- Overdue cardiac screening
- Thyroid screening due after 12 months
- Overdue hearing testing
- Sudden behavior or symptom patterns such as neck pain, refusal to walk, sleep apnea, or mood change
- Memory or cognitive change in an adult patient
- A milestone record marked as screening overdue

The endpoint returns `{ "alerts": [...], "count": n }`. This means the alert badge does not depend on the LLM being available.

## 5. Alternate and Supporting Runtime Paths

`src/agent_runtime.py` also exposes `route_query_with_llm()`, `build_case_prompt()`, and `response_from_case()`. These implement a separate router-then-case-response pattern for callers that want two-stage routing and generation. They are tested and available, but `AgentPipeline.handle_message()` currently uses `build_unified_prompt()` and one model call instead.

## 6. File Reference: Active Root Project

### Root files

| File | Specific function |
| --- | --- |
| `AGENT_CONTEXT.md` | Project or agent context notes used by contributors and coding agents. |
| `README.md` | Setup, environment variables, startup commands, API overview, and high-level RAG explanation. The live implementation in `src/agent_runtime.py` is authoritative where wording differs. |
| `questions_to_use.md` | Evaluation questions and expected cases used by the RAG evaluation tooling. |
| `requirements.txt` | Python dependencies for FastAPI, LangChain, Chroma, embeddings, PDF parsing, PyTorch, dotenv, and Groq. |
| `run.py` | Starts the Retrieval Lab FastAPI app on port 8000 with Uvicorn reload enabled. |
| `run_agent_pipeline.py` | Starts the Support Agent FastAPI app on port 8001 with Uvicorn reload enabled. |
| `.env` | Local secrets and model configuration, especially `GROQ_API_KEY`, `GROQ_MODEL`, and optionally `OPENAI_API_KEY`. It should not be committed. |
| `.gitignore` | Git exclusions for local or generated files. |
| `.vscode/settings.json` | Workspace-specific VS Code settings. |
| `flow.md` | This architecture and file-flow reference. |

### `app/`

| File | Specific function |
| --- | --- |
| `app/__init__.py` | Marks `app` as a Python package. It contains no application workflow. |
| `app/main.py` | FastAPI backend for the Retrieval Lab. Defines request models, serves the retrieval UI, exposes `/api/options`, `/api/status`, `/api/ingest`, and `/api/retrieve`, and converts ingestion events to SSE. |
| `app/agent_app.py` | FastAPI backend for the Support Agent. Serves `/agent`, exposes health, chat, alert, and session endpoints, and forwards chat requests to the global `AgentPipeline`. |
| `app/static/index.html` | Retrieval Lab page structure: embedding/chunk controls, Process action, query form, metrics, and result area. |
| `app/static/app.js` | Retrieval Lab browser controller. Loads options/status, sends ingestion requests, parses SSE progress, sends retrieval queries, and renders chunks and similarity metrics. |
| `app/static/styles.css` | Visual styling for the Retrieval Lab interface. |
| `app/agent_static/index.html` | Support Agent page structure: patient profile, alerts, chat area, and evidence panel. |
| `app/agent_static/app.js` | Support Agent browser controller. Maintains the temporary session ID/profile, posts chat and alert requests, renders responses, and displays source evidence. |
| `app/agent_static/styles.css` | Visual styling for the Support Agent interface. |

### `src/`

| File | Specific function |
| --- | --- |
| `src/__init__.py` | Marks `src` as a Python package. |
| `src/config.py` | Central configuration: data/index paths, Chroma collection name, validation limits, embedding model catalog, chunk method catalog, defaults, `PipelineParams`, and UI option serialization. |
| `src/loaders.py` | Finds PDFs and loads them page by page with `PyMuPDFLoader`, attaching filename, page, source, and loader metadata. |
| `src/chunking.py` | Implements all chunking strategies and attaches stable IDs, citation metadata, and Chroma-safe metadata to chunks. |
| `src/embeddings.py` | Builds Hugging Face or OpenAI embedding objects, selects CUDA/CPU, applies E5 prefixes, and caches up to two embedding instances. |
| `src/vectorstore.py` | Creates/opens Chroma collections, writes index metadata, adds document batches, and removes obsolete timestamped indexes. |
| `src/retrieval.py` | Queries Chroma, expands selected terms, combines semantic similarity with lexical reranking, filters weak results, and returns cited evidence. |
| `src/pipeline.py` | Orchestrates ingestion and retrieval. It is the shared boundary used by both FastAPI applications. |
| `src/agent_prompts.py` | Defines the unified routing-plus-answer system prompt and the individual prompts/response schemas for cases 1 through 4. |
| `src/agent_runtime.py` | Owns agent sessions, routing enums, Groq calls, JSON parsing, evidence formatting, prompt assembly, deterministic fallback responses, alert rules, and `AgentPipeline.handle_message()`. |

## 7. Data, Index, Documentation, and Evaluation Files

| Path | Specific function |
| --- | --- |
| `data/*.pdf` | Source documents ingested into the knowledge base. The loader reads every PDF directly under `data/`. |
| `docs/*.pdf` | Reference, architecture, and day-by-day project documents. They are documentation assets and are not automatically ingested because ingestion reads `data/`, not `docs/`. |
| `docs/Day2.txt` | Plain-text project notes/reference material. It is not automatically ingested by the current PDF-only loader. |
| `chroma/index_meta.json` | Metadata pointer to the active index, including model, chunk parameters, source counts, and timestamp. |
| `chroma/indexes/<timestamp>/` | Generated Chroma persistence directory containing the vector database. It is rebuilt by ingestion and older directories are pruned. |
| `tests/test_agent_router.py` | Unit tests for case classification, prompt evidence inclusion, unified single-call behavior, alert rules, and evidence-preserving fallback behavior. |
| `tests/test_rag_evaluation.py` | Unit tests for evaluation question coverage, deterministic sampling, profile rotation, and evaluation-log writing. |
| `tests/run_rag_evaluation.py` | Evaluation runner that reads questions/profiles, invokes the agent/RAG flow, and writes structured evaluation results. |
| `tests/rag_test_log.json` | Generated or recorded RAG evaluation output. It is a result artifact, not runtime source code. |
| `notebooks/Day1_Document_Ingestion.ipynb` | Exploratory/document-ingestion notebook. |
| `notebooks/Day2_Retrieval_Optimization.ipynb` | Notebook for experimenting with retrieval and ranking quality. |
| `notebooks/Day3_Grounded_Generation.ipynb` | Notebook for grounded prompt and generation experiments. |
| `notebooks/Day4_Safety_Evaluation.ipynb` | Notebook for safety and response evaluation experiments. |
| `Down-Syndrome-Support-Assistant-main.zip` | Archived project copy; not imported or executed by the root application. |

## 8. Nested `Down-Syndrome-Support-Assistant/` Directory

This directory contains a second project copy. Its `README.md`, `requirements.txt`, `run.py`, `app/`, `src/`, `data/`, `docs/`, and `notebooks/` serve the same broad purposes as the root files, but the nested copy has its own imports and runtime. The root `run.py` imports `app.main` from the workspace root, so the nested copy is not part of the active request path.

The nested copy is useful as a historical/reference implementation:

- `Down-Syndrome-Support-Assistant/app/main.py`: nested Retrieval Lab backend.
- `Down-Syndrome-Support-Assistant/app/static/`: nested Retrieval Lab frontend.
- `Down-Syndrome-Support-Assistant/src/`: nested ingestion, embedding, chunking, vectorstore, and retrieval modules.
- `Down-Syndrome-Support-Assistant/data/`: nested copy of PDF source data, including additional content files.
- `Down-Syndrome-Support-Assistant/docs/`: nested documentation PDFs and notes.
- `Down-Syndrome-Support-Assistant/notebooks/`: nested copies of the four experiment notebooks.
- `Down-Syndrome-Support-Assistant/questions_to_use.md`: nested evaluation questions.
- `Down-Syndrome-Support-Assistant/run.py`: nested Retrieval Lab launcher.
- `Down-Syndrome-Support-Assistant/README.md`: nested project documentation.
- `Down-Syndrome-Support-Assistant/requirements.txt`: nested dependency specification.
- `Down-Syndrome-Support-Assistant/.gitignore`: nested Git exclusions.

Unlike the root project, the nested copy shown in this workspace does not contain the root agent modules `src/agent_runtime.py`, `src/agent_prompts.py`, `app/agent_app.py`, or `run_agent_pipeline.py`.

## 9. Important Operational Facts

- Run the Retrieval Lab's **Process** operation before using the Support Agent if `chroma/index_meta.json` does not point to a valid index.
- The LLM requires `GROQ_API_KEY`; without it, the agent uses deterministic fallback behavior where possible.
- OpenAI embedding options require `OPENAI_API_KEY`; local Hugging Face embeddings do not.
- Session memory is in RAM only, with no authentication or persistent conversation database.
- The response is informational and grounded in retrieved documents. It is not a diagnosis, emergency service, or replacement for a clinician.
- The browser receives structured JSON, not a streamed LLM response. Only ingestion progress uses Server-Sent Events.
- The standalone router helper exists, but the live chat endpoint uses one unified model call for both case selection and answer generation.