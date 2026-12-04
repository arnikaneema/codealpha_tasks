"""Automated unit and API integration tests for CampusHelp AI."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

# Ensure CampusHelp_AI package modules are importable when pytest runs from any CWD.
PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from app import create_app
from chatbot import CampusFAQChatbot, FALLBACK_MESSAGE
from nlp_processor import NLPProcessor

REQUIRED_CATEGORIES = {
    "Admissions",
    "Courses and academics",
    "Attendance",
    "Examinations",
    "Fees and payments",
    "Placements and internships",
    "Library",
    "Campus facilities",
    "Student support",
    "Events and activities",
}


@pytest.fixture(scope="module")
def bot() -> CampusFAQChatbot:
    return CampusFAQChatbot()


@pytest.fixture(scope="module")
def client():
    app = create_app()
    app.config.update(TESTING=True)
    with app.test_client() as test_client:
        yield test_client


class TestNLPProcessor:
    """Verify offline-safe NLTK preprocessing pipeline."""

    def test_clean_tokenize_stopword_and_stemming(self):
        nlp = NLPProcessor()
        tokens = nlp.preprocess_tokens("What are the college timings?!")
        assert "what" not in tokens
        assert "are" not in tokens
        assert "the" not in tokens
        assert "colleg" in tokens
        assert "time" in tokens

    def test_empty_and_punctuation_only_input(self):
        nlp = NLPProcessor()
        assert nlp.preprocess("") == ""
        assert nlp.preprocess("   ??? !!!   ") == ""

    def test_spelling_normalization_with_vocabulary(self):
        nlp = NLPProcessor(known_vocabulary={"library", "attendance", "admission"})
        tokens = nlp.preprocess_tokens("libary attendence admision")
        assert "librari" in tokens
        assert "attend" in tokens
        assert "admiss" in tokens


class TestFAQDataset:
    """Verify faq_data.json structure, size, and category coverage."""

    def test_dataset_has_minimum_40_entries_and_all_categories(self, bot: CampusFAQChatbot):
        assert len(bot.faqs) >= 40
        found_categories = {faq.category for faq in bot.faqs}
        assert REQUIRED_CATEGORIES.issubset(found_categories)

    def test_unique_ids_and_nonempty_fields(self, bot: CampusFAQChatbot):
        ids = [faq.id for faq in bot.faqs]
        assert len(ids) == len(set(ids))
        for faq in bot.faqs:
            assert faq.question
            assert faq.answer
            assert faq.category


class TestChatbotMatching:
    """Verify TF-IDF + cosine similarity matching and threshold fallback."""

    def test_direct_faq_question(self, bot: CampusFAQChatbot):
        res = bot.get_response("What are the college timings?")
        assert res["matched"] is True
        assert res["faq_id"] == "FAQ-007"
        assert res["category"] == "Courses and academics"
        assert res["similarity_score"] >= 0.9

    def test_differently_worded_college_close_question(self, bot: CampusFAQChatbot):
        res = bot.get_response("When does the college close?")
        assert res["matched"] is True
        assert res["faq_id"] == "FAQ-007"
        assert res["matched_question"] == "What are the college timings?"
        assert res["similarity_score"] >= bot.confidence_threshold

    @pytest.mark.parametrize(
        ("query", "expected_category"),
        [
            ("Steps to apply for admission", "Admissions"),
            ("What are the campus working hours?", "Courses and academics"),
            ("How much attendance is needed for exams?", "Attendance"),
            ("Where can I download my exam admit card?", "Examinations"),
            ("Can I pay tuition fees in installments?", "Fees and payments"),
            ("How do I sign up for campus job placements?", "Placements and internships"),
            ("How many books can a student borrow from the library?", "Library"),
            ("How do I connect to campus Wi-Fi?", "Campus facilities"),
            ("I lost my student ID card, what should I do?", "Student support"),
            ("How can students join clubs and societies?", "Events and activities"),
        ],
    )
    def test_questions_across_all_categories(
        self, bot: CampusFAQChatbot, query: str, expected_category: str
    ):
        res = bot.get_response(query)
        assert res["matched"] is True
        assert res["category"] == expected_category
        assert res["similarity_score"] >= bot.confidence_threshold

    def test_spelling_variations_match_correctly(self, bot: CampusFAQChatbot):
        res = bot.get_response("How do I get my libary card?")
        assert res["matched"] is True
        assert res["category"] == "Library"

        res2 = bot.get_response("attendence shortage rules")
        assert res2["matched"] is True
        assert res2["category"] == "Attendance"

    @pytest.mark.parametrize(
        "unrelated_query",
        [
            "What is the recipe for chocolate cake?",
            "Who won the FIFA world cup?",
            "What is the best pizza near college?",
            "How to mine cryptocurrency at home?",
        ],
    )
    def test_unrelated_questions_trigger_low_confidence_fallback(
        self, bot: CampusFAQChatbot, unrelated_query: str
    ):
        res = bot.get_response(unrelated_query)
        assert res["matched"] is False
        assert res["answer"] == FALLBACK_MESSAGE
        assert res["matched_question"] is None
        assert res["category"] is None
        assert res["similarity_score"] < bot.confidence_threshold

    def test_empty_and_stopword_only_questions(self, bot: CampusFAQChatbot):
        empty_res = bot.get_response("   ")
        assert empty_res["matched"] is False
        assert empty_res["similarity_score"] == 0.0

        stopword_res = bot.get_response("what is the")
        assert stopword_res["matched"] is False
        assert stopword_res["answer"] == FALLBACK_MESSAGE


class TestFlaskAPI:
    """Verify Flask routes, JSON contracts, and error handling."""

    def test_index_page_renders(self, client):
        resp = client.get("/")
        assert resp.status_code == 200
        html = resp.get_data(as_text=True)
        assert "CampusHelp AI" in html
        assert "Your Smart Campus Information Assistant" in html

    def test_health_and_suggestions_endpoints(self, client):
        health = client.get("/api/health")
        assert health.status_code == 200
        health_data = health.get_json()
        assert health_data["status"] == "ok"
        assert health_data["faq_count"] >= 40

        sugg = client.get("/api/faqs/suggestions")
        assert sugg.status_code == 200
        sugg_data = sugg.get_json()
        assert len(sugg_data["categories"]) == 10
        assert len(sugg_data["suggestions"]) >= 8

    def test_chat_api_valid_and_fallback(self, client):
        resp = client.post(
            "/api/chat",
            json={"question": "When does the college close?"},
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["matched"] is True
        assert data["matched_question"] == "What are the college timings?"
        assert data["category"] == "Courses and academics"
        assert isinstance(data["similarity_score"], float)

        fallback_resp = client.post(
            "/api/chat",
            json={"question": "Tell me a joke about bananas"},
        )
        assert fallback_resp.status_code == 200
        fb_data = fallback_resp.get_json()
        assert fb_data["matched"] is False
        assert fb_data["answer"] == FALLBACK_MESSAGE

    def test_chat_api_empty_and_malformed_requests(self, client):
        # Empty string
        r1 = client.post("/api/chat", json={"question": "   "})
        assert r1.status_code == 400
        assert "error" in r1.get_json()

        # Missing question field
        r2 = client.post("/api/chat", json={"foo": "bar"})
        assert r2.status_code == 400

        # Non-string question
        r3 = client.post("/api/chat", json={"question": 12345})
        assert r3.status_code == 400

        # Non-object JSON
        r4 = client.post(
            "/api/chat",
            data=json.dumps(["a list"]),
            content_type="application/json",
        )
        assert r4.status_code == 400

        # Malformed JSON syntax
        r5 = client.post(
            "/api/chat",
            data="{bad json",
            content_type="application/json",
        )
        assert r5.status_code == 400

        # Wrong Content-Type
        r6 = client.post("/api/chat", data="question=hello")
        assert r6.status_code == 400

        # Overly long input
        r7 = client.post("/api/chat", json={"question": "a" * 501})
        assert r7.status_code == 400

        # Unknown API route & wrong HTTP method
        assert client.get("/api/nonexistent").status_code == 404
        assert client.get("/api/chat").status_code == 405
