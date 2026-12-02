"""Router + case-handling runtime for the Down Syndrome agent pipeline."""

from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
except ImportError:
    pass

from src.agent_prompts import CASE_PROMPTS, MAIN_ROUTER_SYSTEM_PROMPT, UNIFIED_AGENT_SYSTEM_PROMPT
from src.image_gen import (
    DEFAULT_HF_IMAGE_MODEL,
    build_contextual_image_prompt,
    generate_image_with_huggingface,
    is_image_generation_request,
)
from src.language_utils import detect_language, translate_query_for_retrieval
from src.pipeline import RAGPipeline

OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini")
DEFAULT_GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
DEFAULT_MODEL = DEFAULT_OPENROUTER_MODEL if os.getenv("OPENROUTER_API_KEY") else DEFAULT_GROQ_MODEL


class CaseType(str, Enum):
    MEDICAL_QUESTION = "case_1"
    ACTIVITY_RECOMMENDATION = "case_2"
    HEALTH_ALERT = "case_3"
    SPECIALIST_REFERRAL = "case_4"
    GENERAL_CONVERSATION = "case_5"


@dataclass
class AgentSession:
    session_id: str
    history: list[dict[str, Any]] = field(default_factory=list)
    profile: dict[str, Any] = field(default_factory=dict)
    alerts: list[dict[str, Any]] = field(default_factory=list)

    def add_message(self, role: str, content: str, **metadata: Any) -> None:
        self.history.append({
            "role": role,
            "content": content,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **metadata,
        })


class AgentMemoryStore:
    def __init__(self) -> None:
        self.sessions: dict[str, AgentSession] = {}

    def get_or_create(self, session_id: str, profile: dict[str, Any] | None = None) -> AgentSession:
        if session_id not in self.sessions:
            self.sessions[session_id] = AgentSession(session_id=session_id, profile=profile or {})
        elif profile:
            self.sessions[session_id].profile.update(profile)
        return self.sessions[session_id]


def _clean_json_text(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```\s*$", "", text)
    return text.strip()


def _parse_json_response(raw: str) -> dict[str, Any]:
    cleaned = _clean_json_text(raw)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            candidate = cleaned[start : end + 1]
            return json.loads(candidate)
        raise ValueError("Model response was not valid JSON.")


def _llm_request(system_prompt: str, user_prompt: str, model: str | None = None) -> str:
    openrouter_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    groq_key = os.getenv("GROQ_API_KEY", "").strip()

    if openrouter_key:
        import time
        import httpx

        target_model = (model or os.getenv("OPENROUTER_MODEL") or DEFAULT_OPENROUTER_MODEL).strip()
        headers = {
            "Authorization": f"Bearer {openrouter_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": os.getenv("PUBLIC_APP_URL", "http://127.0.0.1:8001/agent"),
            "X-Title": "Down Syndrome Care Companion",
        }
        payload = {
            "model": target_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.2,
            "top_p": 0.9,
        }
        last_err: Exception | None = None
        for attempt in range(2):
            try:
                with httpx.Client(timeout=45.0) as client:
                    resp = client.post(OPENROUTER_API_URL, headers=headers, json=payload)
                if resp.status_code == 429 and attempt == 0:
                    time.sleep(1.5)
                    continue
                if resp.status_code != 200:
                    raise RuntimeError(f"OpenRouter HTTP {resp.status_code}: {resp.text[:240]}")
                data = resp.json()
                choices = data.get("choices") or []
                text = (choices[0].get("message", {}).get("content") or "") if choices else ""
                if not text:
                    raise RuntimeError("OpenRouter returned an empty response.")
                return text
            except Exception as exc:
                last_err = exc
                if attempt == 0:
                    time.sleep(0.8)
        if not groq_key:
            raise RuntimeError(f"OpenRouter API error: {last_err}") from last_err

    if not groq_key:
        raise RuntimeError("Neither OPENROUTER_API_KEY nor GROQ_API_KEY is set in the .env file.")

    try:
        from groq import Groq

        groq_model = model or os.getenv("GROQ_MODEL") or DEFAULT_GROQ_MODEL
        client = Groq(api_key=groq_key)
        response = client.chat.completions.create(
            model=groq_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
            top_p=0.9,
        )
    except ImportError as exc:
        raise RuntimeError("The groq package is not installed.") from exc
    except Exception as exc:
        raise RuntimeError(f"Groq API error: {exc}") from exc

    text = response.choices[0].message.content or ""
    if not text:
        raise RuntimeError("Groq returned an empty response.")
    return text


def classify_case(user_input: str, profile: dict[str, Any] | None = None) -> CaseType:
    text = (user_input or "").strip().lower()
    if not text:
        return CaseType.GENERAL_CONVERSATION

    profile = profile or {}
    proactive_alert = bool(profile.get("cardiac_screening_status") == "overdue") or bool(
        profile.get("is_overdue_screening")
    )
    urgent_symptoms = any(
        token in text
        for token in [
            "neurologist",
            "neurosurgeon",
            "psychologist",
            "specialist",
            "emergency",
            "neck pain",
            "sudden behavior change",
            "memory decline",
            "trouble walking",
            "refusal to walk",
            "ألم الرقبة",
            "وجع الرقبة",
            "يرفض المشي",
            "صعوبة المشي",
            "فقدان الذاكرة",
            "تشنج",
            "طوارئ",
            "أخصائي",
            "طبيب أعصاب",
            "جراح أعصاب",
        ]
    )
    if (
        proactive_alert
        or "overdue" in text
        or "screening is overdue" in text
        or "متأخر" in text
        or "فات موعد" in text
        or "لم يجر" in text
    ):
        return CaseType.HEALTH_ALERT
    if urgent_symptoms:
        return CaseType.SPECIALIST_REFERRAL
    if any(
        token in text
        for token in [
            "exercise",
            "therapy",
            "speech",
            "physical therapy",
            "routine",
            "nutrition",
            "diet",
            "daily habits",
            "feeding",
            "toilet",
            "activity",
            "habits",
            "home activities",
            "تمارين",
            "علاج طبيعي",
            "تخاطب",
            "نطق",
            "أنشطة",
            "نشاط",
            "روتين",
            "تغذية",
            "نظام غذائي",
            "مهارات",
            "تدريب",
        ]
    ):
        return CaseType.ACTIVITY_RECOMMENDATION
    if any(
        token in text
        for token in [
            "what is",
            "symptom",
            "screening",
            "test",
            "diagnose",
            "risk",
            "thyroid",
            "heart defect",
            "sleep apnea",
            "cardiac",
            "hearing",
            "vision",
            "ما هي",
            "ما هو",
            "متى",
            "فحص",
            "فحوصات",
            "أعراض",
            "تشخيص",
            "الغدة",
            "القلب",
            "انقطاع النفس",
            "السمع",
            "النظر",
            "متلازمة داون",
        ]
    ):
        return CaseType.MEDICAL_QUESTION
    if any(token in text for token in ["specialist", "doctor", "neurologist", "neurosurgeon", "psychologist", "طبيب مختص"]):
        return CaseType.SPECIALIST_REFERRAL
    return CaseType.GENERAL_CONVERSATION


def route_query_with_llm(user_input: str, profile: dict[str, Any] | None = None) -> CaseType:
    try:
        response = _llm_request(
            MAIN_ROUTER_SYSTEM_PROMPT,
            json.dumps({"user_input": user_input, "profile": profile or {}}, ensure_ascii=False),
        )
        payload = _parse_json_response(response)
        case = payload.get("case")
        if case in {item.value for item in CaseType}:
            return CaseType(case)
    except Exception:
        pass
    return classify_case(user_input, profile)


def build_evidence_context(retrieved: dict[str, Any]) -> str:
    chunks = retrieved.get("chunks", [])
    if not chunks:
        return "No evidence chunks were retrieved."

    blocks = []
    for chunk in chunks:
        filename = chunk.get("filename") or "unknown"
        page = chunk.get("page_label") or "n/a"
        similarity = chunk.get("similarity", 0.0)
        text = chunk.get("text", "").strip().replace("\n", " ")
        blocks.append(
            f"[Source: {filename} | page: {page} | similarity: {similarity}]\n{text}"
        )
    return "\n\n".join(blocks)


def build_case_prompt(case: CaseType, query: str, profile: dict[str, Any], history: list[dict[str, Any]], retrieved: dict[str, Any]) -> tuple[str, str]:
    system_prompt = CASE_PROMPTS[case.value]
    context = build_evidence_context(retrieved)
    memory = json.dumps(history[-8:], ensure_ascii=False)
    user_prompt = json.dumps(
        {
            "user_query": query,
            "patient_profile": profile,
            "conversation_history": memory,
            "evidence_context": context,
            "routing_case": case.value,
        },
        ensure_ascii=False,
    )
    return system_prompt, user_prompt


def build_unified_prompt(
    query: str,
    profile: dict[str, Any],
    history: list[dict[str, Any]],
    retrieved: dict[str, Any],
    response_language: str = "en",
) -> tuple[str, str]:
    context = build_evidence_context(retrieved)
    memory = json.dumps(history[-8:], ensure_ascii=False)
    user_prompt = json.dumps(
        {
            "user_query": query,
            "response_language": response_language,
            "patient_profile": profile,
            "conversation_history": memory,
            "evidence_context": context,
        },
        ensure_ascii=False,
    )
    return UNIFIED_AGENT_SYSTEM_PROMPT, user_prompt


def _normalise_sources(raw_sources: Any, retrieved: dict[str, Any]) -> list[dict[str, Any]]:
    """Return one citation shape, enriched from retrieved chunk metadata."""
    chunks = retrieved.get("chunks", [])
    retrieved_sources: list[dict[str, Any]] = []
    for chunk in chunks:
        metadata = chunk.get("metadata") or {}
        title = chunk.get("filename") or chunk.get("citation") or "Guideline source"
        retrieved_sources.append({
            "title": title,
            "year": metadata.get("year") or "n/a",
            "page": chunk.get("page_label") or metadata.get("page_label") or "section reference",
            "confidence": "moderate" if chunk.get("similarity", 0) >= 0.65 else "low",
        })

    if not isinstance(raw_sources, list):
        raw_sources = []
    normalised: list[dict[str, Any]] = []
    for index, source in enumerate(raw_sources):
        if isinstance(source, str):
            source = {"title": source}
        if not isinstance(source, dict):
            continue
        fallback = retrieved_sources[index] if index < len(retrieved_sources) else {}
        title = source.get("title") or source.get("filename") or source.get("name") or fallback.get("title")
        year = source.get("year") or source.get("publication_year") or fallback.get("year")
        page = source.get("page") or source.get("page_label") or source.get("section") or fallback.get("page")
        confidence = source.get("confidence") or fallback.get("confidence") or "low"
        if title:
            normalised.append({
                "title": str(title),
                "year": year if year is not None else "n/a",
                "page": page if page is not None else "section reference",
                "confidence": str(confidence),
            })

    if normalised:
        return normalised

    unique_sources: list[dict[str, Any]] = []
    seen: set[tuple[Any, Any]] = set()
    for source in retrieved_sources:
        key = (source["title"], source["page"])
        if key not in seen:
            unique_sources.append(source)
            seen.add(key)
    return unique_sources


def _fallback_result(retrieved: dict[str, Any], lang: str = "en") -> dict[str, Any]:
    """Return useful, strictly extractive evidence when generation is unavailable."""
    chunks = retrieved.get("chunks", [])
    sources = []
    excerpts = []
    seen_sources = set()
    for chunk in chunks[:3]:
        filename = chunk.get("filename") or "Guideline source"
        page = chunk.get("page_label") or "n/a"
        source_key = (filename, page)
        if source_key not in seen_sources:
            sources.append({
                "title": filename,
                "year": chunk.get("metadata", {}).get("year", "n/a"),
                "page": page,
                "confidence": "moderate" if chunk.get("similarity", 0) >= 0.65 else "low",
            })
            seen_sources.add(source_key)
        text = " ".join((chunk.get("text") or "").split())
        if text:
            excerpts.append(f"[{filename}, page {page}] {text[:700]}")

    if not excerpts:
        no_info_msg = (
            "لا تتوفر لدي معلومات موثوقة حول هذا الموضوع في الإرشادات الطبية المتاحة."
            if lang == "ar"
            else "I don't have reliable information on this topic."
        )
        return {
            "answer": no_info_msg,
            "sources": [],
            "can_answer": False,
            "confidence": "low",
            "generation_status": "fallback_no_evidence",
        }

    intro = (
        "خدمة التوليد الذكي غير متاحة مؤقتاً. تم استرجاع المقتطفات الطبية الموثقة التالية من الإرشادات المعتمدة؛ يُرجى مراجعتها مع الطبيب المختص:\n\n"
        if lang == "ar"
        else "The answer service is temporarily unavailable. The following relevant guideline excerpts were retrieved; please review them with a clinician:\n\n"
    )
    return {
        "answer": intro + "\n\n".join(excerpts),
        "sources": sources,
        "can_answer": True,
        "confidence": "moderate",
        "generation_status": "fallback_extracts",
    }


def _fallback_response_for_case(case: CaseType, retrieved: dict[str, Any], lang: str = "en") -> dict[str, Any]:
    if case == CaseType.GENERAL_CONVERSATION:
        greeting = (
            "مرحباً! أنا مساعد الرعاية لمتلازمة داون (Care Companion). يمكنني مساعدتك في الأسئلة الطبية، الأنشطة التنموية والتمارين، تنبيهات الفحوصات الدورية، أو الإحالة للطبيب المختص."
            if lang == "ar"
            else "Hello! I am AGE, a Down Syndrome support assistant. I can help with health questions, activities, screenings, or specialist referrals."
        )
        return {
            "answer": greeting,
            "confidence": "high",
        }
    if case in {CaseType.MEDICAL_QUESTION, CaseType.ACTIVITY_RECOMMENDATION}:
        return _fallback_result(retrieved, lang=lang)
    if case == CaseType.HEALTH_ALERT:
        if lang == "ar":
            return {
                "alert_type": "risk_flag",
                "title": "تنبيه متابعة طبية",
                "answer": "توجد متابعة طبية مستحقة بناءً على بيانات الملف الصحي. يُرجى مراجعة جدول الفحوصات الدورية مع الطبيب.",
                "sources": [],
                "urgency": "watch",
                "confidence": "low",
            }
        return {
            "alert_type": "risk_flag",
            "title": "Clinical follow-up alert",
            "answer": "A follow-up check is due based on the available profile information. Please validate the patient record against the relevant screening schedule.",
            "sources": [],
            "urgency": "watch",
            "confidence": "low",
        }
    if lang == "ar":
        return {
            "answer": "يُنصح بمراجعة طبيب مختص بناءً على الأعراض المذكورة.",
            "specialist": "طبيب أطفال أو أخصائي حسب الأعراض",
            "reasoning": "تتطلب هذه الحالة تقييماً سريرياً مباشراً من طبيب مختص.",
            "sources": [],
            "confidence": "low",
        }
    return {
        "answer": "A specialist referral is appropriate based on the information provided.",
        "specialist": "general practitioner or specialist depending on symptoms",
        "reasoning": "This situation requires a clinician to assess the patient beyond standard guidance.",
        "sources": [],
        "confidence": "low",
    }


def response_from_case(case: CaseType, query: str, profile: dict[str, Any], history: list[dict[str, Any]], retrieved: dict[str, Any]) -> dict[str, Any]:
    system_prompt, user_prompt = build_case_prompt(case, query, profile, history, retrieved)
    try:
        raw = _llm_request(system_prompt, user_prompt)
        return _parse_json_response(raw)
    except Exception:
        return _fallback_response_for_case(case, retrieved)


def evaluate_health_alerts(profile: dict[str, Any], milestone_data: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    profile = profile or {}
    milestone_data = milestone_data or {}
    alerts: list[dict[str, Any]] = []

    age_years = float(profile.get("age_years", 0) or 0)
    age_months = float(profile.get("age_months", age_years * 12) or 0)

    if str(profile.get("cardiac_screening_status", "")).lower() == "overdue":
        alerts.append({
            "code": "CARDIAC_SCREENING_OVERDUE",
            "title": "Cardiac screening overdue",
            "message": "The patient has a cardiac screening status flagged as overdue. Follow the recommended timetable and recheck the last echocardiogram.",
            "severity": "watch",
        })

    if age_months >= 12 and str(profile.get("thyroid_status", "")).lower() in {"missing", "overdue", "not_done"}:
        alerts.append({
            "code": "THYROID_CHECK_OVERDUE",
            "title": "Thyroid screening due",
            "message": "Annual thyroid follow-up is important in Down Syndrome; consider checking TSH and free T4 if the child is overdue.",
            "severity": "watch",
        })

    if profile.get("hearing_test_status") == "overdue":
        alerts.append({
            "code": "HEARING_SCREENING_OVERDUE",
            "title": "Hearing screening overdue",
            "message": "Hearing checks should continue at regular intervals. A missed follow-up may identify a treatable issue.",
            "severity": "watch",
        })

    if profile.get("sudden_behavior_change") or str(profile.get("symptom_cluster", "")).lower() in {"neck pain", "refuses to walk", "sleep apnea", "mood change"}:
        alerts.append({
            "code": "NEUROLOGIC_OR_SLEEP_ALERT",
            "title": "Possible secondary cause of behavioral change",
            "message": "Sudden behavior change may reflect thyroid or sleep apnea rather than a primary psychiatric issue. Check for underlying medical contributors before assuming psychiatric cause.",
            "severity": "urgent",
        })

    if profile.get("adult_age") or age_years >= 18:
        if profile.get("memory_decline") or profile.get("cognitive_change"):
            alerts.append({
                "code": "COGNITIVE_DECLINE_REFERRAL",
                "title": "Memory or cognition change in adult patient",
                "message": "Cognitive decline in an adult with Down Syndrome warrants clinical assessment and specialist review.",
                "severity": "urgent",
            })

    if not alerts and milestone_data:
        milestone_data = milestone_data or {}
        if milestone_data.get("screening_overdue"):
            alerts.append({
                "code": "MILESTONE_SCREENING_OVERDUE",
                "title": "Milestone-based follow-up overdue",
                "message": "A patient milestone check indicates a screening follow-up is late.",
                "severity": "watch",
            })

    return alerts


class AgentPipeline:
    def __init__(self) -> None:
        self.pipeline = RAGPipeline()
        self.memory = AgentMemoryStore()

    def handle_message(self, user_input: str, session_id: str, profile: dict[str, Any] | None = None, k: int = 5) -> dict[str, Any]:
        session = self.memory.get_or_create(session_id, profile or {})
        prior_history = list(session.history)
        lang = detect_language(user_input)
        session.add_message("user", user_input)

        if is_image_generation_request(user_input):
            try:
                img_res = self.generate_image_from_session(
                    session_id=session_id,
                    user_hint=user_input,
                    history_override=prior_history,
                    record_in_history=False,
                    language=lang,
                )
                result = {
                    "answer": img_res["caption"],
                    "image_url": img_res["image_url"],
                    "image_prompt": img_res["image_prompt"],
                    "image_model": img_res["model"],
                    "sources": [],
                    "confidence": "high",
                }
            except Exception as exc:
                err_msg = (
                    f"تعذر إنشاء الصورة التوضيحية حالياً ({exc}). لا تزال المحادثة والإرشادات الطبية متاحة بالكامل."
                    if lang == "ar"
                    else f"I couldn't generate the illustration right now ({exc}). Chat and medical guidance remain fully available."
                )
                result = {
                    "answer": err_msg,
                    "sources": [],
                    "confidence": "low",
                }
            session.add_message("assistant", json.dumps({"answer": result["answer"], "image_prompt": result.get("image_prompt", "")}, ensure_ascii=False))
            return {
                "case": CaseType.GENERAL_CONVERSATION.value,
                "case_label": "IMAGE_ILLUSTRATION",
                "language": lang,
                "result": result,
                "retrieval": {"query": user_input, "chunks": [], "retrieved_count": 0},
            }

        search_query = (
            translate_query_for_retrieval(user_input, llm_caller=_llm_request)
            if lang == "ar"
            else user_input
        )
        retrieved = self.pipeline.retrieve(search_query, k)
        if lang == "ar":
            retrieved["original_query"] = user_input
            retrieved["translated_query"] = search_query

        system_prompt, user_prompt = build_unified_prompt(
            user_input, session.profile, session.history, retrieved, response_language=lang
        )
        try:
            payload = _parse_json_response(_llm_request(system_prompt, user_prompt))
            case_value = payload.get("case")
            if case_value not in {item.value for item in CaseType}:
                raise ValueError("Model response did not include a valid case.")
            case = CaseType(case_value)
            result = {
                key: value for key, value in payload.items()
                if key not in {"case", "reason"}
            }
            result["sources"] = (
                []
                if case == CaseType.GENERAL_CONVERSATION
                else _normalise_sources(result.get("sources"), retrieved)
            )
        except Exception:
            case = classify_case(user_input, session.profile)
            result = _fallback_response_for_case(case, retrieved, lang=lang)
            result["sources"] = (
                []
                if case == CaseType.GENERAL_CONVERSATION
                else _normalise_sources(result.get("sources"), retrieved)
            )

        if case == CaseType.HEALTH_ALERT:
            alert_title = str(result.get("title") or ("تنبيه صحي" if lang == "ar" else "Health alert"))
            alert = {
                "code": f"CHAT_HEALTH_ALERT:{alert_title}",
                "title": alert_title,
                "message": str(result.get("answer") or "A health alert was flagged for this patient."),
                "severity": str(result.get("urgency") or "watch"),
            }
            if not any(item["code"] == alert["code"] for item in session.alerts):
                session.alerts.append(alert)

        session.add_message("assistant", json.dumps(result, ensure_ascii=False))
        return {
            "case": case.value,
            "case_label": case.name,
            "language": lang,
            "result": result,
            "retrieval": retrieved,
        }

    def evaluate_alerts(
        self,
        profile: dict[str, Any],
        milestone_data: dict[str, Any] | None = None,
        session_id: str = "default-session",
    ) -> dict[str, Any]:
        alerts = evaluate_health_alerts(profile, milestone_data)
        session = self.memory.get_or_create(session_id)
        existing_codes = {alert["code"] for alert in alerts}
        alerts.extend(alert for alert in session.alerts if alert["code"] not in existing_codes)
        return {"alerts": alerts, "count": len(alerts)}

    def generate_image_from_session(
        self,
        session_id: str,
        user_hint: str = "",
        history_override: list[dict[str, Any]] | None = None,
        record_in_history: bool = True,
        language: str | None = None,
    ) -> dict[str, Any]:
        session = self.memory.get_or_create(session_id)
        history = history_override if history_override is not None else session.history
        prompt_bundle = build_contextual_image_prompt(
            history=history,
            user_hint=user_hint,
            llm_caller=_llm_request,
            language=language,
        )
        gen = generate_image_with_huggingface(prompt_bundle["prompt"])
        response_payload = {
            "ok": True,
            "session_id": session_id,
            "caption": prompt_bundle["caption"],
            "image_prompt": prompt_bundle["prompt"],
            "context_used": prompt_bundle["context_used"],
            "image_url": gen["image_data_url"],
            "model": gen["model"],
            "provider": gen["provider"],
        }
        if record_in_history:
            if user_hint:
                session.add_message("user", f"[Image Request] {user_hint}")
            session.add_message(
                "assistant",
                json.dumps(
                    {
                        "answer": prompt_bundle["caption"],
                        "image_prompt": prompt_bundle["prompt"],
                        "image_model": gen["model"],
                    },
                    ensure_ascii=False,
                ),
            )
        return response_payload


if __name__ == "__main__":
    print(classify_case("What screening tests should a newborn with Down Syndrome have?"))
