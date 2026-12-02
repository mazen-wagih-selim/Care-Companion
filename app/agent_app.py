"""Standalone agent UI backend for the Down Syndrome router + grounding pipeline."""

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
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.agent_runtime import AgentPipeline, DEFAULT_HF_IMAGE_MODEL, DEFAULT_MODEL

STATIC_DIR = ROOT / "app" / "agent_static"
app = FastAPI(title="Down Syndrome Support Agent", version="1.0.0")
app.mount("/agent/static", StaticFiles(directory=str(STATIC_DIR)), name="agent_static")
agent_pipeline = AgentPipeline()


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


@app.get("/")
def root_redirect() -> RedirectResponse:
    return RedirectResponse(url="/agent")


@app.get("/agent")
def agent_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/agent/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "down_syndrome_agent",
        "model": DEFAULT_MODEL,
        "image_model": DEFAULT_HF_IMAGE_MODEL,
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
