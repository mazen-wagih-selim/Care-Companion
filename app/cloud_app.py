"""Unified FastAPI application serving BOTH Care Companion (/agent) and Retrieval Lab (/lab) on a single port for public cloud deployment."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
except ImportError:
    pass

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.agent_runtime import AgentPipeline, DEFAULT_HF_IMAGE_MODEL, DEFAULT_MODEL
from src.config import (
    CHUNK_OVERLAP_MAX,
    CHUNK_OVERLAP_MIN,
    CHUNK_SIZE_MAX,
    CHUNK_SIZE_MIN,
    DEFAULT_CHUNK_METHOD,
    DEFAULT_CHUNK_OVERLAP,
    DEFAULT_CHUNK_SIZE,
    DEFAULT_EMBEDDING_MODEL,
    DEFAULT_K,
    K_MAX,
    K_MIN,
    PipelineParams,
    ui_options,
)

AGENT_STATIC_DIR = ROOT / "app" / "agent_static"
LAB_STATIC_DIR = ROOT / "app" / "static"

app = FastAPI(
    title="Down Syndrome Care Companion & Retrieval Lab",
    version="2.0.0",
)

app.mount("/agent/static", StaticFiles(directory=str(AGENT_STATIC_DIR)), name="agent_static")
app.mount("/static", StaticFiles(directory=str(LAB_STATIC_DIR)), name="static")

agent_pipeline = AgentPipeline()
rag_pipeline = agent_pipeline.pipeline


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    session_id: str = "default-session"
    patient_profile: dict = {}
    k: int = Field(default=5, ge=1, le=10)


class AlertRequest(BaseModel):
    profile: dict = {}
    milestone_data: dict = {}
    session_id: str = "default-session"


class ImageGenerationRequest(BaseModel):
    session_id: str = "default-session"
    message: str = ""


class IngestRequest(BaseModel):
    embedding_model: str = DEFAULT_EMBEDDING_MODEL
    chunk_method: str = DEFAULT_CHUNK_METHOD
    chunk_size: int = Field(default=DEFAULT_CHUNK_SIZE, ge=CHUNK_SIZE_MIN, le=CHUNK_SIZE_MAX)
    chunk_overlap: int = Field(
        default=DEFAULT_CHUNK_OVERLAP, ge=CHUNK_OVERLAP_MIN, le=CHUNK_OVERLAP_MAX
    )
    k: int = Field(default=DEFAULT_K, ge=K_MIN, le=K_MAX)


class RetrieveRequest(BaseModel):
    query: str
    k: int = Field(default=DEFAULT_K, ge=K_MIN, le=K_MAX)


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"


@app.get("/")
def root() -> RedirectResponse:
    return RedirectResponse(url="/agent")


@app.get("/agent")
def agent_index() -> FileResponse:
    return FileResponse(AGENT_STATIC_DIR / "index.html")


@app.get("/lab")
@app.get("/retrieval-lab")
def lab_index() -> FileResponse:
    return FileResponse(LAB_STATIC_DIR / "index.html")


@app.get("/agent/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "down_syndrome_care_companion_cloud",
        "model": DEFAULT_MODEL,
        "image_model": DEFAULT_HF_IMAGE_MODEL,
        "index": rag_pipeline.status(),
    }


@app.post("/agent/api/chat")
def chat(body: ChatRequest) -> dict:
    return agent_pipeline.handle_message(
        user_input=body.message,
        session_id=body.session_id,
        profile=body.patient_profile,
        k=body.k,
    )


@app.post("/agent/api/image")
def generate_image(body: ImageGenerationRequest) -> dict:
    try:
        return agent_pipeline.generate_image_from_session(
            session_id=body.session_id,
            user_hint=body.message,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/agent/api/alerts")
def alerts(body: AlertRequest) -> dict:
    return agent_pipeline.evaluate_alerts(body.profile, body.milestone_data, body.session_id)


@app.get("/agent/api/session/{session_id}")
def session_state(session_id: str) -> dict:
    session = agent_pipeline.memory.get_or_create(session_id)
    return {"session_id": session.session_id, "history": session.history, "profile": session.profile}


@app.get("/api/options")
def options() -> dict:
    return ui_options()


@app.get("/api/status")
def status() -> dict:
    return rag_pipeline.status()


@app.post("/api/ingest")
def ingest(body: IngestRequest) -> StreamingResponse:
    params = PipelineParams(
        embedding_model=body.embedding_model,
        chunk_method=body.chunk_method,
        chunk_size=body.chunk_size,
        chunk_overlap=body.chunk_overlap,
        k=body.k,
    )

    def generate():
        try:
            params.validate()
            for event in rag_pipeline.ingest(params):
                yield _sse(event)
        except Exception as exc:
            yield _sse({"stage": "error", "message": str(exc), "percent": 0})

    return StreamingResponse(generate(), media_type="text/event-stream")


@app.post("/api/retrieve")
def retrieve(body: RetrieveRequest) -> dict:
    try:
        return rag_pipeline.retrieve(body.query, body.k)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
