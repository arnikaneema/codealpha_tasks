"""Flask web application for CampusHelp AI – Smart College FAQ Chatbot."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Dict

_CURRENT_DIR = str(Path(__file__).resolve().parent)
if _CURRENT_DIR not in sys.path:
    sys.path.insert(0, _CURRENT_DIR)

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import BadRequest

from chatbot import CampusFAQChatbot, DEFAULT_CONFIDENCE_THRESHOLD

MAX_QUESTION_LENGTH = 500


def create_app(
    faq_path: str | None = None,
    confidence_threshold: float | None = None,
) -> Flask:
    """Application factory for CampusHelp AI."""
    app = Flask(__name__)

    threshold = confidence_threshold
    if threshold is None:
        env_threshold = os.environ.get("CAMPUSHELP_THRESHOLD")
        if env_threshold is not None:
            try:
                threshold = float(env_threshold)
            except ValueError:
                threshold = DEFAULT_CONFIDENCE_THRESHOLD
        else:
            threshold = DEFAULT_CONFIDENCE_THRESHOLD

    chatbot = CampusFAQChatbot(
        faq_path=faq_path,
        confidence_threshold=threshold,
    )
    app.config["CHATBOT"] = chatbot

    @app.get("/")
    def index():
        """Serve the CampusHelp AI chat interface."""
        return render_template(
            "index.html",
            faq_count=len(chatbot.faqs),
            categories=chatbot.get_categories(),
            suggestions=chatbot.get_suggested_questions(limit=8),
            disclaimer=chatbot.metadata.get(
                "disclaimer",
                "Sample FAQ answers are illustrative and must be customized with verified institutional information before real-world use.",
            ),
        )

    @app.get("/api/health")
    def health():
        """Return service health and dataset statistics."""
        return jsonify(
            {
                "status": "ok",
                "service": "CampusHelp AI",
                "faq_count": len(chatbot.faqs),
                "category_count": len(chatbot.get_categories()),
                "confidence_threshold": chatbot.confidence_threshold,
            }
        )

    @app.get("/api/faqs/suggestions")
    def suggestions():
        """Return categories and suggested questions from the active FAQ dataset."""
        return jsonify(
            {
                "faq_count": len(chatbot.faqs),
                "categories": chatbot.get_categories(),
                "suggestions": chatbot.get_suggested_questions(limit=10),
                "disclaimer": chatbot.metadata.get("disclaimer", ""),
            }
        )

    @app.post("/api/chat")
    def chat():
        """Accept a natural-language question in JSON and return the FAQ match."""
        if not request.is_json:
            return (
                jsonify(
                    {
                        "error": "Invalid Content-Type. Expected application/json.",
                        "matched": False,
                    }
                ),
                400,
            )

        try:
            payload: Any = request.get_json(force=False, silent=False)
        except BadRequest:
            return (
                jsonify(
                    {
                        "error": "Malformed JSON request body.",
                        "matched": False,
                    }
                ),
                400,
            )

        if not isinstance(payload, dict):
            return (
                jsonify(
                    {
                        "error": "Request body must be a JSON object.",
                        "matched": False,
                    }
                ),
                400,
            )

        raw_question = payload.get("question")
        if raw_question is None and "message" in payload:
            raw_question = payload.get("message")

        if raw_question is None:
            return (
                jsonify(
                    {
                        "error": "Missing required field 'question'.",
                        "matched": False,
                    }
                ),
                400,
            )

        if not isinstance(raw_question, str):
            return (
                jsonify(
                    {
                        "error": "Field 'question' must be a string.",
                        "matched": False,
                    }
                ),
                400,
            )

        question = raw_question.strip()
        if not question:
            return (
                jsonify(
                    {
                        "error": "Question cannot be empty. Please type your campus question.",
                        "matched": False,
                        "similarity_score": 0.0,
                    }
                ),
                400,
            )

        if len(question) > MAX_QUESTION_LENGTH:
            return (
                jsonify(
                    {
                        "error": f"Question is too long (maximum {MAX_QUESTION_LENGTH} characters).",
                        "matched": False,
                    }
                ),
                400,
            )

        result: Dict[str, Any] = chatbot.get_response(question)
        return jsonify(result), 200

    @app.errorhandler(404)
    def handle_not_found(_error):
        if request.path.startswith("/api/"):
            return jsonify({"error": "API endpoint not found."}), 404
        return render_template("index.html", faq_count=len(chatbot.faqs), categories=chatbot.get_categories(), suggestions=chatbot.get_suggested_questions(limit=8), disclaimer=chatbot.metadata.get("disclaimer", "")), 404

    @app.errorhandler(405)
    def handle_method_not_allowed(_error):
        if request.path.startswith("/api/"):
            return jsonify({"error": "HTTP method not allowed for this endpoint."}), 405
        return jsonify({"error": "Method not allowed."}), 405

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        app.logger.exception("Unhandled server error: %s", error)
        return (
            jsonify(
                {
                    "error": "An internal server error occurred while processing your request.",
                    "matched": False,
                }
            ),
            500,
        )

    return app


app = create_app()


if __name__ == "__main__":
    port = 5055
    debug = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    app.run(host="127.0.0.1", port=port, debug=debug)
