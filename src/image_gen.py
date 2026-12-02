"""Hugging Face image generation service using conversation history context."""

from __future__ import annotations

import base64
import io
import json
import os
import re
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parent.parent
try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
except ImportError:
    pass

from src.language_utils import detect_language, is_arabic_text

DEFAULT_HF_IMAGE_MODEL = os.getenv("HF_IMAGE_MODEL", "black-forest-labs/FLUX.1-dev")

IMAGE_PROMPT_SYSTEM_INSTRUCTIONS = """
You are a medical-education art director for a Down Syndrome caregiver support assistant.
Your task is to write a single, warm, family-friendly, supportive visual illustration prompt (40-75 words) IN ENGLISH based ONLY on the provided conversation history and optional user request.

STRICT RULES:
1. Create an educational illustration, developmental activity illustration, or supportive care visual that directly reflects the topic discussed in the recent conversation (for example: speech therapy flashcards, tummy time / physical therapy exercises, healthy high-fiber colorful meal, peaceful bedtime routine, or friendly pediatric clinic checkup).
2. Do NOT invent patient-specific diagnoses, medical chart text, or scary clinical imagery.
3. Style: warm, encouraging, modern storybook / editorial healthcare illustration, soft natural lighting, gentle teal and warm amber accents, clean composition, no text overlays or watermarks.
4. `image_prompt` MUST ALWAYS be in English (for the text-to-image model).
5. Write `caption` in Arabic (`العربية`) if `caption_language` is "ar", otherwise write `caption` in English.
6. Output valid JSON only:
{"image_prompt": "...", "caption": "Short 1-sentence caregiver-friendly caption explaining the illustration"}
""".strip()


def is_image_generation_request(user_input: str) -> bool:
    """Detect when a chat message (English or Arabic) is asking to generate an illustration/image."""
    raw = (user_input or "").strip()
    text = raw.lower()
    if not text:
        return False
    patterns = [
        r"\b(?:generate|create|draw|make|show|produce|render|illustrate)\b.*\b(?:image|picture|illustration|visual|drawing|diagram|photo|poster)\b",
        r"\b(?:image|picture|illustration|visual|drawing)\b.*\b(?:of|for|about|showing|based on|from)\b",
        r"^illustrate\b",
        r"\bcan you (?:illustrate|draw|show me a picture|show an image)\b",
        r"(?:ولد|ولّد|أنشئ|انشئ|اعمل|اصنع|اعرض|أعطني|اعطني|ارسم|صمم).*(?:صورة|صوره|رسمة|رسمه|توضيح)",
        r"^(?:ارسم|صورة توضيحية|رسم توضيحي)",
    ]
    return any(re.search(pattern, text) for pattern in patterns)


def extract_conversation_topic(
    history: list[dict[str, Any]],
    user_hint: str = "",
) -> dict[str, str]:
    """Extract the most relevant educational/care topic from recent conversation turns."""
    recent_turns: list[str] = []
    last_topic = ""
    for entry in reversed(history[-10:]):
        role = entry.get("role", "user")
        raw_content = str(entry.get("content", "")).strip()
        if not raw_content:
            continue
        if role == "assistant" and raw_content.startswith("{"):
            try:
                parsed = json.loads(raw_content)
                answer_text = str(parsed.get("answer") or "").strip()
                recs = parsed.get("recommendations") or []
                rec_text = ""
                if isinstance(recs, list) and recs:
                    first_rec = recs[0]
                    if isinstance(first_rec, dict):
                        rec_text = f" Activity: {first_rec.get('activity') or first_rec.get('title') or ''} - {first_rec.get('how') or first_rec.get('details') or ''}"
                combined = f"{answer_text}{rec_text}".strip()
                if combined:
                    recent_turns.append(f"Assistant: {combined[:500]}")
                    if not last_topic:
                        last_topic = combined[:320]
            except Exception:
                recent_turns.append(f"Assistant: {raw_content[:400]}")
        else:
            if not is_image_generation_request(raw_content) and not last_topic:
                last_topic = raw_content[:260]
            recent_turns.append(f"Caregiver: {raw_content[:300]}")
        if len(recent_turns) >= 6:
            break

    recent_turns.reverse()
    context_summary = "\n".join(recent_turns).strip()
    return {
        "context_summary": context_summary,
        "last_topic": last_topic or user_hint or "supportive Down Syndrome developmental care activity at home",
    }


def build_contextual_image_prompt(
    history: list[dict[str, Any]],
    user_hint: str = "",
    llm_caller: Any | None = None,
    language: str | None = None,
) -> dict[str, str]:
    """Build a tailored image generation prompt from conversation history."""
    extracted = extract_conversation_topic(history, user_hint)
    context_summary = extracted["context_summary"]
    last_topic = extracted["last_topic"]

    cleaned_hint = (user_hint or "").strip()
    caption_lang = language or ("ar" if (is_arabic_text(cleaned_hint) or is_arabic_text(context_summary)) else "en")
    if llm_caller is not None and (context_summary or cleaned_hint):
        try:
            user_payload = json.dumps(
                {
                    "recent_conversation": context_summary or "No prior turns yet.",
                    "user_image_request": cleaned_hint or "Illustrate the most helpful activity or care guidance from this conversation.",
                    "caption_language": caption_lang,
                },
                ensure_ascii=False,
            )
            raw = llm_caller(IMAGE_PROMPT_SYSTEM_INSTRUCTIONS, user_payload)
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
                cleaned = re.sub(r"\s*```\s*$", "", cleaned)
            start = cleaned.find("{")
            end = cleaned.rfind("}")
            if start != -1 and end != -1 and end > start:
                parsed = json.loads(cleaned[start : end + 1])
                prompt = str(parsed.get("image_prompt") or "").strip()
                caption = str(parsed.get("caption") or "").strip()
                if prompt:
                    default_cap = (
                        "صورة توضيحية داعمة مستندة إلى سياق المحادثة."
                        if caption_lang == "ar"
                        else f"Educational illustration based on: {last_topic[:120]}"
                    )
                    return {
                        "prompt": prompt,
                        "caption": caption or default_cap,
                        "context_used": context_summary[:600],
                    }
        except Exception:
            pass

    # Deterministic fallback prompt construction from conversation history
    focus = cleaned_hint if (cleaned_hint and not is_image_generation_request(cleaned_hint)) else last_topic
    focus = re.sub(r"\s+", " ", focus).strip()[:220]
    prompt = (
        f"Warm, friendly educational healthcare illustration showing a caregiver and child in a supportive home or clinic setting, "
        f"demonstrating: {focus}. Gentle natural lighting, encouraging pastel teal and warm cream color palette, "
        f"modern storybook vector illustration style, clear positive body language, no text or watermarks."
    )
    if caption_lang == "ar":
        caption = "صورة توضيحية تعليمية مُولّدة بناءً على سياق محادثتك الحالية."
    else:
        caption = f"Supportive care illustration generated from your conversation context ({focus[:100]})."
    return {
        "prompt": prompt,
        "caption": caption,
        "context_used": context_summary[:600],
    }


def _model_to_hf_space_urls(model_id: str) -> list[str]:
    slug = model_id.strip().lower().replace("/", "-").replace(".", "-")
    urls = [f"https://{slug}.hf.space"]
    for fallback in (
        "https://black-forest-labs-flux-1-dev.hf.space",
        "https://black-forest-labs-flux-1-schnell.hf.space",
    ):
        if fallback not in urls:
            urls.append(fallback)
    return urls


def _generate_via_hf_gradio_space(space_url: str, prompt: str, token: str) -> tuple[bytes, str]:
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    with httpx.Client(timeout=95.0, follow_redirects=True) as client:
        info_resp = client.get(f"{space_url}/gradio_api/info", headers=headers)
        if info_resp.status_code != 200:
            raise RuntimeError(f"Space info status {info_resp.status_code}")
        info = info_resp.json()
        infer_ep = info.get("named_endpoints", {}).get("/infer")
        if not infer_ep:
            raise RuntimeError(f"No /infer endpoint on {space_url}")

        args: list[Any] = []
        for param in infer_ep.get("parameters", []):
            pname = param.get("parameter_name")
            if pname == "prompt":
                args.append(prompt)
            elif pname in ("width", "height"):
                args.append(768)
            elif pname == "num_inference_steps":
                args.append(4 if "schnell" in space_url else 20)
            else:
                args.append(param.get("parameter_default"))

        call_resp = client.post(
            f"{space_url}/gradio_api/call/infer",
            headers=headers,
            json={"data": args},
        )
        if call_resp.status_code != 200:
            raise RuntimeError(f"Space call HTTP {call_resp.status_code}: {call_resp.text[:180]}")
        event_id = call_resp.json().get("event_id")
        if not event_id:
            raise RuntimeError("Missing event_id from Space")

        sse_resp = client.get(
            f"{space_url}/gradio_api/call/infer/{event_id}",
            headers=headers,
        )
        if sse_resp.status_code != 200:
            raise RuntimeError(f"Space SSE HTTP {sse_resp.status_code}")

        file_url = None
        mime_type = "image/webp"
        for line in sse_resp.text.splitlines():
            if line.startswith("data: "):
                raw_data = line[6:].strip()
                try:
                    payload = json.loads(raw_data)
                    if isinstance(payload, list) and payload and isinstance(payload[0], dict):
                        file_info = payload[0]
                        file_url = file_info.get("url")
                        if not file_url and file_info.get("path"):
                            file_url = f"{space_url}/gradio_api/file={file_info['path']}"
                        if file_info.get("mime_type"):
                            mime_type = file_info["mime_type"]
                except Exception:
                    continue

        if not file_url:
            raise RuntimeError(f"Space SSE did not return an image URL: {sse_resp.text[:220]}")

        img_resp = client.get(file_url, headers={"Authorization": f"Bearer {token}"})
        if img_resp.status_code != 200 or not img_resp.content:
            raise RuntimeError(f"Failed to download generated image ({img_resp.status_code})")
        content_type = img_resp.headers.get("content-type") or mime_type or "image/webp"
        return img_resp.content, content_type


def generate_image_with_huggingface(
    prompt: str,
    model_id: str | None = None,
) -> dict[str, Any]:
    """Generate an image via Hugging Face (`black-forest-labs/FLUX.1-dev`) and return a base64 data URL."""
    token = os.getenv("HF_TOKEN", "").strip()
    if not token:
        raise RuntimeError("HF_TOKEN is not configured in the backend environment (.env).")

    selected_model = (model_id or os.getenv("HF_IMAGE_MODEL") or DEFAULT_HF_IMAGE_MODEL).strip()
    errors: list[str] = []

    # 1. Try Hugging Face InferenceClient router first
    try:
        from huggingface_hub import InferenceClient

        client = InferenceClient(api_key=token, timeout=45)
        pil_image = client.text_to_image(prompt, model=selected_model)
        buffer = io.BytesIO()
        pil_image.save(buffer, format="PNG")
        img_bytes = buffer.getvalue()
        b64 = base64.b64encode(img_bytes).decode("ascii")
        return {
            "ok": True,
            "model": selected_model,
            "provider": "huggingface-inference-router",
            "mime_type": "image/png",
            "image_data_url": f"data:image/png;base64,{b64}",
        }
    except Exception as exc:
        errors.append(f"InferenceRouter({selected_model}): {str(exc)[:180]}")

    # 2. Try official Hugging Face ZeroGPU Space for black-forest-labs/FLUX.1-dev (and FLUX.1-schnell fallback)
    for space_url in _model_to_hf_space_urls(selected_model):
        try:
            img_bytes, content_type = _generate_via_hf_gradio_space(space_url, prompt, token)
            b64 = base64.b64encode(img_bytes).decode("ascii")
            resolved_model = (
                "black-forest-labs/FLUX.1-dev"
                if "flux-1-dev" in space_url
                else ("black-forest-labs/FLUX.1-schnell" if "flux-1-schnell" in space_url else selected_model)
            )
            return {
                "ok": True,
                "model": resolved_model,
                "provider": f"huggingface-space ({space_url})",
                "mime_type": content_type,
                "image_data_url": f"data:{content_type};base64,{b64}",
            }
        except Exception as exc:
            errors.append(f"HFSpace({space_url}): {str(exc)[:180]}")

    raise RuntimeError("Hugging Face image generation failed across providers: " + " | ".join(errors))
