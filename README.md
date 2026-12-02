# Care Companion — Down Syndrome Support Assistant

A bilingual (**Arabic & English**), medically grounded **Retrieval-Augmented Generation (RAG)** care companion and RAG experimentation platform designed for parents, caregivers, and advocates of individuals with Down Syndrome.

---

## 1. Project Overview & Purpose

Caregivers of individuals with Down Syndrome need trustworthy, easy-to-understand answers about medical screening schedules, developmental milestones, physical and speech therapy routines, nutrition, and red-flag symptoms that require urgent specialist evaluation. Standard ungrounded chatbots risk hallucinating clinical schedules or missing critical Down Syndrome comorbidities (such as congenital heart defects, hypothyroidism, sleep apnea, or atlantoaxial spinal instability).

**Care Companion** solves this by combining:
1. **Strict Clinical Grounding (RAG):** Every medical or developmental claim is retrieved from authoritative clinical guidelines (AAP Pediatric Guidelines, GDSF Adult Care Guidelines, CDC, NIH/NICHD, JAMA, NYS DOH Early Intervention, APTA ChoosePT, and PubMed reviews) indexed in a persistent **ChromaDB** vector database (`1,455` cited chunks across `372` pages).
2. **Bilingual Arabic & English Support (`العربية` & `English`):** Caregivers can ask questions naturally in either **Arabic** or **English**. Arabic questions automatically undergo cross-lingual clinical query translation for high-recall vector retrieval against English medical guidelines, and receive warm, natural Arabic answers with automatic Right-to-Left (`RTL`) formatting and verified PDF page citations.
3. **5-Case Clinical Triage & Proactive Care Alerts:** Classifies every interaction into:
   - `case_1` — **Medical Question** (screenings, comorbidities, symptoms)
   - `case_2` — **Activity Recommendation** (physical therapy, speech therapy, motor skills, nutrition, daily routines)
   - `case_3` — **Health Alert** (overdue thyroid/cardiac/hearing checks or symptom correlations)
   - `case_4` — **Specialist Referral** (urgent neurological, cardiac, or cognitive red flags)
   - `case_5` — **General Conversation**
4. **Context-Aware Educational Illustrations:** Generates supportive, family-friendly visual illustrations directly from the active conversation history via **Hugging Face (`black-forest-labs/FLUX.1-dev`)** without requiring users to write image prompts manually.

---

## 2. Main Applications

The repository includes two integrated FastAPI web applications:

| Application | Local Launcher | Local URL | Cloud Route | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **Care Companion** | `python start_support_agent.py` (or `start_support_agent.bat`) | `http://127.0.0.1:8001/agent` | `/agent` (and `/`) | Caregiver chat assistant (Arabic & English), patient profile drawer, deterministic care alerts, clickable source evidence drawer, and conversation-driven AI illustrations. |
| **Retrieval Lab** | `python start_retrieval_lab.py` (or `start_retrieval_lab.bat`) | `http://127.0.0.1:8000/` | `/lab` | RAG engineering workbench to configure embedding models, chunking strategies (`recursive`, `character`, `token`, `sentence`, `markdown`), chunk sizes/overlaps, rebuild ChromaDB via live SSE progress, and inspect top-k similarity scores. |

---

## 3. System Architecture

```text
Caregiver Browser (Arabic RTL / English LTR)
        │
        ├──► Care Companion UI (/agent) ──► POST /agent/api/chat
        │         │                           ├── Language Detection (Arabic / English)
        │         │                           ├── Cross-Lingual Clinical Query Translation (AR ──► EN)
        │         │                           ├── Hybrid RAG Retrieval (ChromaDB Vector + Lexical Reranking + 0.55 Guardrail)
        │         │                           ├── Unified Single-Call Triage & Grounded Generation (OpenRouter LLM)
        │         │                           └── Normalized Source Citations + Deterministic Fallback Safety Net
        │         │
        │         ├──► POST /agent/api/alerts ──► Deterministic Profile Screening Rules (Cardiac, Thyroid, Hearing, Neuro)
        │         └──► POST /agent/api/image  ──► Context Extraction ──► Hugging Face (FLUX.1-dev) Illustration
        │
        └──► Retrieval Lab UI (/ or /lab) ──► POST /api/ingest (PyMuPDF ──► Chunking ──► Embeddings ──► ChromaDB)
                                          ──► POST /api/retrieve (Scored & Cited Guideline Chunks)
```

---

## 4. Technology Stack

- **Backend Framework:** Python 3.12, FastAPI, Uvicorn, Pydantic v2, HTTPX
- **Frontend Interface:** Vanilla HTML5, CSS3 (responsive + automatic `RTL`/`LTR` support), ES6 JavaScript
- **RAG & Document Processing:** LangChain (`langchain-core`, `langchain-community`, `langchain-text-splitters`, `langchain-huggingface`, `langchain-chroma`), PyMuPDF (`fitz`), Tiktoken
- **Embeddings & Vector Store:** Sentence-Transformers (`sentence-transformers/all-MiniLM-L6-v2` / `BAAI/bge-base-en-v1.5`), PyTorch (CPU/CUDA), ChromaDB (`1,455` persisted HNSW cosine vectors)
- **Conversational AI Provider:** OpenRouter API (`OPENROUTER_MODEL`, default `openai/gpt-4o-mini`) with optional Groq fallback and offline deterministic extractive fallback
- **Image Generation Provider:** Hugging Face Inference / ZeroGPU Spaces API (`HF_IMAGE_MODEL`, default `black-forest-labs/FLUX.1-dev`)
- **Containerization & Deployment:** Docker (`Dockerfile` + `app/cloud_app.py`) & Render Blueprint (`render.yaml`)

---

## 5. Installation Instructions (Local Setup)

### Prerequisites
- **Python 3.10 – 3.12** (Python 3.12 recommended)
- **Google Chrome** or **Microsoft Edge**

### Step 1: Clone the Repository
```bash
git clone https://github.com/mazen-wagih-selim/Care-Companion.git
cd Care-Companion
```

### Step 2: Create Virtual Environment & Install Dependencies
**Windows (PowerShell or Command Prompt):**
```powershell
python -m venv .venv
.\.venv\Scripts\activate
python -m pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Step 3: Configure Environment Variables
Copy `.env.example` to `.env` in the project root and provide your API credentials:
```bash
cp .env.example .env
```

Required environment variable names in `.env`:
- `OPENROUTER_API_KEY` — API key for OpenRouter conversational responses.
- `OPENROUTER_MODEL` — OpenRouter chat model ID (default: `openai/gpt-4o-mini`).
- `HF_TOKEN` — Hugging Face access token for context-aware image generation.
- `HF_IMAGE_MODEL` — Hugging Face text-to-image model ID (default: `black-forest-labs/FLUX.1-dev`).
- `PUBLIC_APP_URL` *(optional)* — Public deployment URL used for OpenRouter HTTP-Referer header.
- `OPENAI_API_KEY` *(optional)* — Only required if selecting OpenAI embeddings inside Retrieval Lab.

*(Note: Never commit `.env` to Git. Even without API keys, Retrieval Lab works 100% offline with local embeddings and Care Companion degrades gracefully to deterministic routing and extractive guideline citations.)*

---

## 6. Running the Applications Locally

### Start Care Companion (Support Agent)
Double-click **`start_support_agent.bat`** on Windows, or run:
```bash
python start_support_agent.py
```
- Automatically activates `.venv`, checks port `8001` to prevent duplicate server processes, starts the backend, and opens **`http://127.0.0.1:8001/agent`** directly in Google Chrome or Microsoft Edge.

### Start Retrieval Lab
Double-click **`start_retrieval_lab.bat`** on Windows, or run:
```bash
python start_retrieval_lab.py
```
- Automatically activates `.venv`, checks port `8000`, starts the backend, and opens **`http://127.0.0.1:8000/`** directly in Google Chrome or Microsoft Edge.

### Run Automated Tests
```bash
python -m unittest discover -s tests -v
```

---

## 7. Cloud Deployment

For public single-port cloud hosting (such as **Hugging Face Spaces Docker** or **Render**), `app/cloud_app.py` serves both interfaces together on `${PORT:-7860}`:
- `GET /` and `GET /agent` → **Care Companion**
- `GET /lab` → **Retrieval Lab**
- `GET /agent/api/health` → Health & ChromaDB index readiness probe

The repository includes a production `Dockerfile` (pre-caching the embedding model and bundling the `1,455`-chunk `chroma/` index and `data/*.pdf` corpus so restarts preserve full RAG state) and `render.yaml`. Set `OPENROUTER_API_KEY` and `HF_TOKEN` as secret environment variables in your hosting dashboard.

---

## 8. Important Clinical & Technical Limitations

- **Educational & Informational Use Only:** Care Companion summarizes published Down Syndrome care guidelines with source citations. It is **not** a medical device, does **not** diagnose conditions or prescribe medication dosages, and does **not** replace professional clinical evaluation or emergency services.
- **In-Memory Session State:** Conversation history and temporary profile edits are stored in process memory per `session_id` and reset when the server restarts (by design, to avoid storing persistent patient health records).
- **Index Rebuild Caution:** Clicking **Process** in Retrieval Lab re-chunks and re-embeds all PDFs in `data/` and replaces the active ChromaDB index. Use **Find** to search the existing `1,455`-chunk index without rebuilding.
