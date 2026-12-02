"""Language detection and cross-lingual Arabic -> English query translation for RAG."""

from __future__ import annotations

import re
from typing import Any, Callable

ARABIC_CHAR_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]")
LATIN_CHAR_RE = re.compile(r"[A-Za-z]")

ARABIC_MEDICAL_GLOSSARY: list[tuple[str, str]] = [
    ("متلازمة داون", "Down Syndrome"),
    ("داون", "Down Syndrome"),
    ("التثلث الصبغي", "Trisomy 21"),
    ("الفسيفسائي", "Mosaic Down Syndrome"),
    ("الانتقال الكروموسومي", "Translocation Down Syndrome"),
    ("الغدة الدرقية", "thyroid TSH screening hypothyroidism"),
    ("قصور الغدة", "hypothyroidism thyroid function"),
    ("فرط نشاط الغدة", "hyperthyroidism"),
    ("هرمون الغدة", "TSH free T4 thyroid"),
    ("القلب", "cardiac congenital heart defect"),
    ("عيوب القلب", "congenital heart defects AVSD VSD"),
    ("إيكو", "echocardiogram cardiac evaluation"),
    ("تخطيط صدى القلب", "echocardiogram"),
    ("العلاج الطبيعي", "physical therapy motor exercises"),
    ("ارتخاء العضلات", "hypotonia low muscle tone"),
    ("ضعف العضلات", "hypotonia muscle strength"),
    ("التخاطب", "speech therapy language communication"),
    ("النطق", "speech development verbal communication"),
    ("الكلام", "speech therapy early communication"),
    ("لغة الإشارة", "sign language AAC communication"),
    ("المهارات الحركية الدقيقة", "fine motor skills toddler home activities"),
    ("المهارات الحركية", "motor skills development milestones"),
    ("المشي", "walking balance gross motor"),
    ("الجلوس", "supported sitting tummy time"),
    ("وقت البطن", "tummy time infant exercises"),
    ("انقطاع النفس", "obstructive sleep apnea sleep study"),
    ("الشخير", "sleep apnea snoring"),
    ("النوم", "sleep apnea screening"),
    ("ألم الرقبة", "neck pain atlantoaxial instability spinal cord compression"),
    ("وجع الرقبة", "neck pain atlantoaxial instability"),
    ("الفقرات العنقية", "atlantoaxial instability cervical spine"),
    ("عدم استقرار الفقرات", "atlantoaxial instability"),
    ("الزهايمر", "Alzheimer disease dementia"),
    ("فقدان الذاكرة", "memory loss cognitive decline dementia"),
    ("الذاكرة", "memory decline adult cognitive assessment"),
    ("الخرف", "dementia Alzheimer neurologist"),
    ("حساسية القمح", "celiac disease gluten screening"),
    ("السيلياك", "celiac disease anti-tTG IgA"),
    ("الجهاز الهضمي", "gastrointestinal celiac feeding"),
    ("السمع", "hearing test audiogram screening"),
    ("اختبار السمع", "hearing evaluation audiogram"),
    ("النظر", "vision eye ophthalmology screening"),
    ("العيون", "vision eye exam pediatric ophthalmologist"),
    ("الإبصار", "vision screening"),
    ("التغذية", "nutrition diet healthy eating vitamins"),
    ("السمنة", "obesity weight management BMI growth chart"),
    ("زيادة الوزن", "weight gain obesity thyroid screening"),
    ("فقدان الوزن", "rapid weight loss evaluation"),
    ("الرضاعة", "infant feeding nursing hypotonia"),
    ("البلع", "swallowing feeding therapy"),
    ("الحمام", "toileting independence routine"),
    ("الدم", "complete blood count CBC hemoglobin"),
    ("فقر الدم", "anemia iron ferritin"),
    ("اللوكيميا", "leukemia bruising fatigue"),
    ("سرطان الدم", "leukemia"),
    ("التوحد", "autism spectrum disorder developmental pediatrician"),
    ("التواصل البصري", "eye contact communication autism evaluation"),
    ("الاكتئاب", "depression mental health psychiatrist"),
    ("تغير السلوك", "sudden behavior change medical evaluation"),
    ("تشنج", "seizure neurology urgent referral"),
    ("السكري", "diabetes screening adult"),
    ("حديثي الولادة", "newborn infant"),
    ("مولود", "newborn"),
    ("رضيع", "infant baby"),
    ("للرضع", "infants"),
    ("طفل", "child pediatric"),
    ("مراهق", "teenager adolescent"),
    ("بالغ", "adult"),
    ("كبار السن", "older adults"),
    ("فحوصات", "recommended screening tests schedule"),
    ("فحص", "screening test evaluation"),
    ("كشف", "medical checkup screening"),
    ("متأخر", "overdue screening alert"),
    ("تمارين", "home exercises therapy activities"),
    ("أنشطة", "daily activities developmental support"),
    ("نشاط", "activity recommendation"),
    ("طبيب مختص", "specialist referral doctor"),
    ("أخصائي", "specialist referral"),
]

TRANSLATION_SYSTEM_PROMPT = (
    "You are a clinical search query translator for a Down Syndrome medical RAG system. "
    "Translate the user's Arabic question into a concise, accurate English search query "
    "(8 to 25 words) using standard medical terminology (e.g., Down Syndrome, newborn screening, "
    "echocardiogram, TSH thyroid, hypotonia physical therapy, speech therapy, atlantoaxial instability). "
    "Output ONLY the English search query with no quotes, markdown, or extra commentary."
)


def is_arabic_text(text: str) -> bool:
    """Return True if the input string contains Arabic script characters."""
    return bool(text and ARABIC_CHAR_RE.search(text))


def detect_language(text: str) -> str:
    """Detect whether the user message is Arabic ('ar') or English ('en')."""
    if is_arabic_text(text):
        return "ar"
    return "en"


def _normalize_arabic(text: str) -> str:
    """Normalize common Arabic letter variants and diacritics for robust substring matching."""
    text = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", text)
    text = re.sub(r"[أإآ]", "ا", text)
    text = text.replace("ة", "ه").replace("ى", "ي")
    # Also expand attached 'لل' (e.g., للغدة -> ل الغدة) so definite-article glossary terms match
    text = re.sub(r"\bلل", "ل ال", text)
    return text


def glossary_translate_arabic_query(query: str) -> str:
    """Deterministic offline mapping of Arabic clinical/caregiving terms to English search keywords."""
    raw = (query or "").strip()
    if not raw:
        return ""
    norm_query = _normalize_arabic(raw)

    matched_terms: list[str] = []
    seen: set[str] = set()
    for ar_phrase, en_terms in ARABIC_MEDICAL_GLOSSARY:
        norm_phrase = _normalize_arabic(ar_phrase)
        if (ar_phrase in raw or norm_phrase in norm_query) and en_terms not in seen:
            matched_terms.append(en_terms)
            seen.add(en_terms)

    # Preserve any Latin medical acronyms/numbers already present in the query (e.g., TSH, B12, 6)
    latin_tokens = re.findall(r"[A-Za-z0-9]+", raw)
    if latin_tokens:
        matched_terms.append(" ".join(latin_tokens))

    if matched_terms:
        combined = " ".join(matched_terms)
        if "down syndrome" not in combined.lower():
            combined = f"Down Syndrome {combined}"
        return combined.strip()

    return ""


def translate_query_for_retrieval(
    query: str,
    llm_caller: Callable[[str, str], str] | None = None,
) -> str:
    """Translate an Arabic query into English for high-recall retrieval against English PDF guidelines."""
    if detect_language(query) != "ar":
        return query

    glossary_query = glossary_translate_arabic_query(query)

    if llm_caller is not None:
        try:
            translated = (llm_caller(TRANSLATION_SYSTEM_PROMPT, query.strip()) or "").strip()
            translated = re.sub(r"^[\"'`]+|[\"'`]+$", "", translated).strip()
            # Ensure the translation actually produced English text and isn't an error blob
            if translated and LATIN_CHAR_RE.search(translated) and len(translated) <= 300:
                if "down syndrome" not in translated.lower() and " متلازمة داون" in f" {query}":
                    translated = f"{translated} Down Syndrome"
                return translated
        except Exception:
            pass

    return glossary_query if glossary_query else f"Down Syndrome health care guidelines {query}"
