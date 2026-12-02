import json
import unittest
from unittest.mock import Mock, patch

from src.agent_runtime import (
    AgentMemoryStore,
    AgentPipeline,
    CaseType,
    _fallback_result,
    _normalise_sources,
    build_case_prompt,
    build_unified_prompt,
    classify_case,
    evaluate_health_alerts,
)
from src.image_gen import build_contextual_image_prompt, is_image_generation_request
from src.language_utils import detect_language, glossary_translate_arabic_query, translate_query_for_retrieval


class AgentRouterTests(unittest.TestCase):
    def test_classify_medical_question(self):
        result = classify_case("What screening tests should a newborn with Down Syndrome have?")
        self.assertEqual(result, CaseType.MEDICAL_QUESTION)

    def test_classify_general_conversation(self):
        self.assertEqual(classify_case("hi"), CaseType.GENERAL_CONVERSATION)
        self.assertEqual(classify_case("That sounds good, thank you!"), CaseType.GENERAL_CONVERSATION)

    def test_case_prompt_includes_evidence_context(self):
        system_prompt, user_prompt = build_case_prompt(
            CaseType.MEDICAL_QUESTION,
            "What are the signs of sleep apnea?",
            {"age_years": 7},
            [],
            {"chunks": [{"text": "Sleep apnea is common in Down Syndrome.", "filename": "sample.pdf", "page_label": "5"}]},
        )
        self.assertIn("evidence_context", user_prompt)
        self.assertIn("Sleep apnea is common in Down Syndrome.", user_prompt)
        self.assertIn("system prompt", system_prompt.lower())

    def test_unified_prompt_contains_routing_and_answer_instructions(self):
        system_prompt, user_prompt = build_unified_prompt(
            "What are the signs of sleep apnea?",
            {"age_years": 7},
            [],
            {"chunks": [{"text": "Sleep apnea is common in Down Syndrome."}]},
        )
        self.assertIn("single-call", system_prompt)
        self.assertIn('"case":"case_1"', system_prompt)
        self.assertIn('"case": "case_5"', system_prompt)
        self.assertIn("evidence_context", user_prompt)

    def test_case_5_response_does_not_get_retrieved_sources(self):
        pipeline = AgentPipeline.__new__(AgentPipeline)
        pipeline.memory = AgentMemoryStore()
        pipeline.pipeline = Mock()
        pipeline.pipeline.retrieve.return_value = {
            "chunks": [{"filename": "guideline.pdf", "page_label": 1, "text": "Medical text."}]
        }
        model_response = {
            "case": "case_5",
            "reason": "The user sent a greeting.",
            "answer": "Hello! How can I help?",
        }

        with patch("src.agent_runtime._llm_request", return_value=json.dumps(model_response)):
            response = pipeline.handle_message("hi", "general-conversation-test")

        self.assertEqual(response["case"], "case_5")
        self.assertEqual(response["result"]["answer"], "Hello! How can I help?")
        self.assertEqual(response["result"]["sources"], [])

    def test_handle_message_uses_one_model_call_for_routing_and_answer(self):
        pipeline = AgentPipeline.__new__(AgentPipeline)
        pipeline.memory = AgentMemoryStore()
        pipeline.pipeline = Mock()
        pipeline.pipeline.retrieve.return_value = {"chunks": []}
        model_response = {
            "case": "case_1",
            "reason": "The user asked a factual question.",
            "answer": "I don't have reliable information on this topic.",
            "sources": [],
            "can_answer": False,
            "confidence": "low",
        }

        with patch("src.agent_runtime._llm_request", return_value=json.dumps(model_response)) as request:
            response = pipeline.handle_message("What is this?", "single-call-test")

        self.assertEqual(request.call_count, 1)
        self.assertEqual(response["case"], "case_1")
        self.assertEqual(response["result"]["answer"], model_response["answer"])

    def test_evaluate_alerts_for_overdue_screening(self):
        profile = {
            "age_years": 2,
            "down_syndrome_type": "standard trisomy 21",
            "cardiac_screening_status": "overdue",
            "last_thyroid_check": "2023-02-01",
        }
        alerts = evaluate_health_alerts(profile, {})
        self.assertTrue(any(alert["code"] == "CARDIAC_SCREENING_OVERDUE" for alert in alerts))

    def test_case_3_chat_is_included_in_session_alerts(self):
        pipeline = AgentPipeline.__new__(AgentPipeline)
        pipeline.memory = AgentMemoryStore()
        pipeline.pipeline = Mock()
        pipeline.pipeline.retrieve.return_value = {"chunks": []}
        model_response = {
            "case": "case_3",
            "reason": "The screening is overdue.",
            "title": "Thyroid follow-up",
            "answer": "A thyroid follow-up is due.",
            "urgency": "watch",
        }

        with patch("src.agent_runtime._llm_request", return_value=json.dumps(model_response)):
            pipeline.handle_message("The thyroid screening is overdue.", "alert-session")

        alerts = pipeline.evaluate_alerts({}, {}, "alert-session")
        self.assertEqual(alerts["count"], 1)
        self.assertEqual(alerts["alerts"][0]["title"], "Thyroid follow-up")

    def test_fallback_keeps_retrieved_evidence_when_generation_is_unavailable(self):
        result = _fallback_result({
            "chunks": [{
                "filename": "guideline.pdf",
                "page_label": 12,
                "similarity": 0.72,
                "text": "Children with Down Syndrome should receive regular screening.",
                "metadata": {},
            }],
        })
        self.assertTrue(result["can_answer"])
        self.assertEqual(result["generation_status"], "fallback_extracts")
        self.assertIn("regular screening", result["answer"])
        self.assertEqual(result["sources"][0]["page"], 12)

    def test_sources_are_normalised_from_retrieved_metadata(self):
        sources = _normalise_sources(
            [{"filename": "PubMed Nutrition 2025.pdf", "page_label": 8}],
            {
                "chunks": [{
                    "filename": "PubMed Nutrition 2025.pdf",
                    "page_label": 8,
                    "similarity": 0.81,
                    "metadata": {"year": 2025},
                }],
            },
        )

        self.assertEqual(sources, [{
            "title": "PubMed Nutrition 2025.pdf",
            "year": 2025,
            "page": 8,
            "confidence": "moderate",
        }])

    def test_detect_image_generation_request(self):
        self.assertTrue(is_image_generation_request("Can you generate an image of this activity?"))
        self.assertTrue(is_image_generation_request("Illustrate the speech therapy exercise"))
        self.assertTrue(is_image_generation_request("ارسم صورة توضيحية لتمارين العلاج الطبيعي"))
        self.assertFalse(is_image_generation_request("What screening tests should a newborn have?"))

    def test_arabic_language_detection_and_query_translation(self):
        ar_q = "ما هي الفحوصات الطبية اللازمة لحديثي الولادة المصابين بمتلازمة داون للغدة الدرقية والقلب؟"
        self.assertEqual(detect_language(ar_q), "ar")
        self.assertEqual(detect_language("What screening tests are needed?"), "en")
        glossary_en = glossary_translate_arabic_query(ar_q)
        self.assertIn("Down Syndrome", glossary_en)
        self.assertIn("thyroid", glossary_en.lower())
        self.assertIn("cardiac", glossary_en.lower())
        translated = translate_query_for_retrieval(ar_q, llm_caller=None)
        self.assertIn("Down Syndrome", translated)

    def test_arabic_case_classification_and_pipeline_routing(self):
        self.assertEqual(
            classify_case("ما هي تمارين العلاج الطبيعي لرضيع يعاني من ارتخاء العضلات؟"),
            CaseType.ACTIVITY_RECOMMENDATION,
        )
        self.assertEqual(
            classify_case("طفلي يعاني من ألم الرقبة ويرفض المشي فجأة"),
            CaseType.SPECIALIST_REFERRAL,
        )
        pipeline = AgentPipeline.__new__(AgentPipeline)
        pipeline.memory = AgentMemoryStore()
        pipeline.pipeline = Mock()
        pipeline.pipeline.retrieve.return_value = {
            "chunks": [{"filename": "document_1.pdf", "page_label": 4, "similarity": 0.78, "text": "Newborn TSH and echocardiogram screening.", "metadata": {}}]
        }
        ar_model_reply = {
            "case": "case_1",
            "reason": "سؤال طبي حول فحوصات حديثي الولادة",
            "can_answer": True,
            "answer": "يوصى بإجراء فحص تخطيط صدى القلب وفحص الغدة الدرقية لحديثي الولادة المصابين بمتلازمة داون.",
            "next_steps": ["مراجعة طبيب الأطفال لحجز فحص الإيكو والغدة الدرقية"],
            "sources": [{"title": "document_1.pdf", "page": 4, "confidence": "high"}],
            "confidence": "high",
        }
        with patch(
            "src.agent_runtime._llm_request",
            side_effect=[
                "Down Syndrome newborn echocardiogram thyroid TSH screening",
                json.dumps(ar_model_reply, ensure_ascii=False),
            ],
        ):
            resp = pipeline.handle_message("ما هي فحوصات حديثي الولادة لمتلازمة داون؟", "ar-test-session")

        self.assertEqual(resp["language"], "ar")
        self.assertEqual(resp["case"], "case_1")
        self.assertIn("تخطيط صدى القلب", resp["result"]["answer"])
        pipeline.pipeline.retrieve.assert_called_once_with(
            "Down Syndrome newborn echocardiogram thyroid TSH screening", 5
        )

    def test_build_contextual_image_prompt_uses_conversation_history(self):
        history = [
            {"role": "user", "content": "What exercises help a 6-month-old baby with low muscle tone?"},
            {
                "role": "assistant",
                "content": json.dumps({
                    "answer": "Tummy time and supported sitting help strengthen neck and trunk muscles.",
                    "recommendations": [{"activity": "Tummy time on a firm mat", "how": "Place colorful toys within reach for 3-5 minutes"}],
                }),
            },
        ]
        bundle = build_contextual_image_prompt(history=history, user_hint="", llm_caller=None)
        self.assertIn("Tummy time", bundle["prompt"])
        self.assertIn("Tummy time", bundle["context_used"])

    def test_generate_image_from_session_returns_image_payload(self):
        pipeline = AgentPipeline.__new__(AgentPipeline)
        pipeline.memory = AgentMemoryStore()
        pipeline.pipeline = Mock()
        session = pipeline.memory.get_or_create("img-session")
        session.add_message("user", "What activities support speech development?")
        session.add_message("assistant", json.dumps({"answer": "Practice picture flashcards and sign language daily."}))

        fake_gen = {
            "ok": True,
            "model": "black-forest-labs/FLUX.1-dev",
            "provider": "huggingface-space",
            "mime_type": "image/webp",
            "image_data_url": "data:image/webp;base64,UklGRg==",
        }
        with patch("src.agent_runtime._llm_request", return_value=json.dumps({
            "image_prompt": "Warm illustration of a caregiver and child practicing speech flashcards",
            "caption": "Practicing speech flashcards together at home.",
        })), patch("src.agent_runtime.generate_image_with_huggingface", return_value=fake_gen):
            res = pipeline.generate_image_from_session("img-session")

        self.assertTrue(res["ok"])
        self.assertEqual(res["model"], "black-forest-labs/FLUX.1-dev")
        self.assertTrue(res["image_url"].startswith("data:image/"))
        self.assertIn("flashcards", res["image_prompt"])


if __name__ == "__main__":
    unittest.main()
