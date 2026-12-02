# PROJECT RECOVERY LOG — Down Syndrome Support Assistant

**Last Updated:** 2026-11-30T00:28:00+02:00  
**Status:** RECOVERY + OPENROUTER CHAT + HUGGING FACE IMAGE GENERATION COMPLETE & VERIFIED — Both applications are live, ChromaDB (1,455 chunks) is preserved and actively retrieving, OpenRouter (`openai/gpt-4o-mini`) powers live conversational RAG responses, Hugging Face (`black-forest-labs/FLUX.1-dev`) generates context-aware illustrations from conversation history, all 17 unit tests pass, and both Web UIs passed headless Chromium + HTTP verification with zero errors.

---

## 1. Correct Project Root

- **Complete Working V2 Project Root:** `C:\Users\abc\Downloads\Graduation project`
  - Contains **Retrieval Lab** (`run.py` → `app/main.py` + `app/static/`), **Care Companion Support Agent** (`run_agent_pipeline.py` → `app/agent_app.py` + `app/agent_static/`), full `src/` (including `agent_runtime.py`, `agent_prompts.py`, `image_gen.py`, and hybrid semantic+lexical `retrieval.py`), pre-built **ChromaDB** database (`chroma/indexes/20260819T092424Z` with 1,455 chunks), and `tests/`.
- **Nested V1 Folder (`C:\Users\abc\Downloads\Graduation project\Down-Syndrome-Support-Assistant-main`):**
  - Contains only the baseline Retrieval Lab template.
- **Git Repository Contamination Issue:**
  - `C:\Users\abc\.git` exists in the Windows user home folder (Untouched per safety rules). All recovery and integration work was executed strictly inside `C:\Users\abc\Downloads\Graduation project`.

---

## 2. Python Version and Virtual Environment Location

- **Installed Python via `uv`:** `CPython 3.12.10` (`C:\Users\abc\AppData\Roaming\uv\python\cpython-3.12.10-windows-x86_64-none\python.exe`)
- **Project Virtual Environment:** `C:\Users\abc\Downloads\Graduation project\.venv`
  - **Interpreter Executable:** `C:\Users\abc\Downloads\Graduation project\.venv\Scripts\python.exe`

---

## 3. Selected AI Models & API Integration Details

### 3.1 Conversational AI Provider: OpenRouter
- **Environment Variables:** `OPENROUTER_API_KEY` and `OPENROUTER_MODEL` (configured in `C:\Users\abc\Downloads\Graduation project\.env`, excluded from Git via `.gitignore`).
- **Selected Model:** **`openai/gpt-4o-mini`** (`OPENROUTER_MODEL=openai/gpt-4o-mini`).
  - Verified live via `https://openrouter.ai/api/v1/chat/completions`.
  - Produces strict JSON responses matching `UNIFIED_AGENT_SYSTEM_PROMPT` (`case_1`..`case_5`), preserves multi-turn conversation history (`history[-8:]`), incorporates patient profile fields, and grounds medical claims in retrieved ChromaDB chunks with normalized page citations.
  - Includes automatic retry/backoff on HTTP 429 rate limits, 45-second timeout protection, optional Groq fallback if configured, and deterministic extractive fallback (`classify_case()` + `_fallback_result()`) if all remote LLM providers are unreachable.

### 3.2 Image Generation Provider: Hugging Face
- **Environment Variables:** `HF_TOKEN` and `HF_IMAGE_MODEL` (configured in `C:\Users\abc\Downloads\Graduation project\.env`).
- **Selected Model:** **`black-forest-labs/FLUX.1-dev`** (`HF_IMAGE_MODEL=black-forest-labs/FLUX.1-dev`).
- **Provider Investigation & Dual-Path Architecture (`src/image_gen.py`):**
  - Tested `black-forest-labs/FLUX.1-dev` against the Hugging Face Serverless Inference Router (`router.huggingface.co/fal-ai/...` and `hf-inference`), which returned `HTTP 402 Payment Required` because the Hugging Face account (`mazenwagih`, free tier) has depleted its monthly pre-paid Inference Provider router credits.
  - Verified that the **official Hugging Face ZeroGPU Space for `black-forest-labs/FLUX.1-dev`** (`https://black-forest-labs-flux-1-dev.hf.space/gradio_api/call/infer`, with `https://black-forest-labs-flux-1-schnell.hf.space` as automatic secondary fallback) authenticates with the exact same `HF_TOKEN` and generates high-resolution WebP/PNG images **for free with HTTP 200**.
  - Implemented `generate_image_with_huggingface()` in `src/image_gen.py` to try the Hugging Face `InferenceClient` router first (so if paid credits are added later, it uses them automatically) and seamlessly fall over to the authenticated official Hugging Face `black-forest-labs/FLUX.1-dev` Space API, returning a self-contained `data:image/webp;base64,...` data URL to the frontend without exposing `HF_TOKEN`.

### 3.3 Context-Driven Image Generation From Conversation History
- Implemented `build_contextual_image_prompt()` in `src/image_gen.py` and `AgentPipeline.generate_image_from_session()` in `src/agent_runtime.py`:
  1. When the user clicks **"✦ Illustrate conversation"** (`#imageBtn` calling `POST /agent/api/image`) or asks in chat (`"Illustrate this activity"`, `"Generate an image based on our conversation"`), the backend extracts the recent conversation history (`session.history`) for that `session_id`.
  2. OpenRouter (`openai/gpt-4o-mini`) synthesizes a tailored, family-friendly medical/activity illustration prompt and caption directly from the conversation context (with a deterministic prompt builder fallback if the LLM is offline).
  3. Hugging Face (`black-forest-labs/FLUX.1-dev`) generates the illustration and returns it to the Care Companion chat window inside a styled `<figure class="generated-figure">` card.

---

## 4. Files Created or Modified

### Modified Files
1. **`C:\Users\abc\Downloads\Graduation project\chroma\index_meta.json`** (Backed up at `chroma/index_meta.json.bak`): Repaired local paths to `chroma/indexes/20260819T092424Z`.
2. **`C:\Users\abc\Downloads\Graduation project\src\vectorstore.py`**: Added portable `resolve_persist_dir()`.
3. **`C:\Users\abc\Downloads\Graduation project\src\pipeline.py`**: Updated `retrieve()` and `status()` to use `resolve_persist_dir()`.
4. **`C:\Users\abc\Downloads\Graduation project\src\agent_runtime.py`**: Integrated OpenRouter (`OPENROUTER_API_KEY`, `OPENROUTER_MODEL`) into `_llm_request()` with retry/timeout handling, added `generate_image_from_session()`, and wired natural-language image requests in `handle_message()`.
5. **`C:\Users\abc\Downloads\Graduation project\app\agent_app.py`**: Added `POST /agent/api/image` endpoint and updated `GET /agent/api/health` to report both `model` and `image_model`.
6. **`C:\Users\abc\Downloads\Graduation project\app\agent_static\index.html`**: Added the **"✦ Illustrate conversation"** button (`#imageBtn`) in `.composer-actions`.
7. **`C:\Users\abc\Downloads\Graduation project\app\agent_static\app.js`**: Added inline `<figure>` image & caption rendering inside chat bubbles and wired `requestConversationImage()` to `POST /agent/api/image`.
8. **`C:\Users\abc\Downloads\Graduation project\app\agent_static\styles.css`**: Added responsive styling for `.generated-figure`, `.generated-image`, and `.image-prompt-meta`.
9. **`C:\Users\abc\Downloads\Graduation project\requirements.txt`**: Added explicit `httpx>=0.27.0` and `huggingface-hub>=0.25.0`.
10. **`C:\Users\abc\Downloads\Graduation project\tests\test_agent_router.py`**: Added 3 new unit tests covering image request detection, conversation-history prompt extraction, and `generate_image_from_session()` (total 17 unit tests).
11. **`C:\Users\abc\Downloads\Graduation project\.gitignore`**: Ensured `.env`, `.env.*` (except `!.env.example`), and `*.bak` are ignored by Git.
12. **`C:\Users\abc\Downloads\Graduation project\run.py` & `run_agent_pipeline.py`**: Scoped Uvicorn `reload_dirs=["app", "src"]`.

### Created Files
1. **`C:\Users\abc\Downloads\Graduation project\src\image_gen.py`**: Hugging Face image generation service and conversation-history prompt builder.
2. **`C:\Users\abc\Downloads\Graduation project\.env`**: Configured with `OPENROUTER_API_KEY`, `OPENROUTER_MODEL=openai/gpt-4o-mini`, `HF_TOKEN`, and `HF_IMAGE_MODEL=black-forest-labs/FLUX.1-dev` (excluded from Git).
3. **`C:\Users\abc\Downloads\Graduation project\.env.example`**: Placeholder template for environment variables.
4. **`C:\Users\abc\Downloads\Graduation project\start_retrieval_lab.bat` & `start_support_agent.bat`**: One-click Windows batch launchers.
5. **`PROJECT_RECOVERY_LOG.md`** (in both root and nested subfolder).

---

## 5. Verification & Test Results

1. **Unit Test Suite (`.\.venv\Scripts\python.exe -m unittest discover -s tests -v`):**
   - **Ran 17 tests in `0.026s` — `OK`** (100% pass rate).
2. **Live Multi-Turn OpenRouter Chat + RAG Retrieval Verification (`POST /agent/api/chat`):**
   - **Turn 1:** Asked `"What physical therapy exercises are recommended for a 6-month-old baby with Down Syndrome who has low muscle tone?"` → OpenRouter (`openai/gpt-4o-mini`) classified as `case_2` (`ACTIVITY_RECOMMENDATION`), grounded response in retrieved ChromaDB guideline chunks, and returned normalized citations.
   - **Turn 2 (Conversation History Test):** Asked follow-up `"How often should we practice those exercises each day?"` in the same session → OpenRouter used session memory to answer specifically about tummy time and supported sitting for the 6-month-old baby.
3. **Live Hugging Face Image Generation From Conversation History (`POST /agent/api/image` & Browser UI `#imageBtn`):**
   - Clicked **"✦ Illustrate conversation"** in the Care Companion browser interface after a toddler fine-motor-skills chat turn (without manually typing an image prompt).
   - Backend automatically extracted the conversation context, generated a tailored illustration prompt via OpenRouter, rendered a 768x768 WebP illustration via Hugging Face `black-forest-labs/FLUX.1-dev` (`44,671` bytes base64 data URL), and displayed it inside the chat stream (`naturalWidth > 0` verified in headless Chromium with `0` console errors).

---

## 6. Current Application Status & URLs

- **Retrieval Lab:** **RUNNING & VERIFIED** at `http://127.0.0.1:8000`
- **Care Companion Support Agent:** **RUNNING & VERIFIED** at `http://127.0.0.1:8001/agent`
