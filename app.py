"""
app.py - Flask Backend Application for LinguaAI

Serves the frontend interface and provides REST API endpoints for:
- GET  /               -> Renders templates/index.html
- GET  /api/health     -> Returns server and translation provider readiness status
- GET  /api/languages  -> Returns the list of supported languages
- POST /api/translate  -> Validates input and returns translated text from translator.py
"""

import os
import sys

# Ensure the project root directory is on sys.path (needed on some Windows Python builds)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

from translator import (
    MAX_TEXT_LENGTH,
    SUPPORTED_LANGUAGES,
    TranslationAPIError,
    TranslationConfigError,
    ValidationError,
    get_provider_status,
    translate_text,
)

# Load environment variables from .env file (if present)
load_dotenv()

app = Flask(__name__)


@app.route("/")
def index():
    """Render the main LinguaAI translation page."""
    return render_template(
        "index.html",
        languages=SUPPORTED_LANGUAGES,
        max_chars=MAX_TEXT_LENGTH,
        provider_status=get_provider_status(),
    )


@app.route("/api/health", methods=["GET"])
def health_check():
    """Return application health and translation API configuration status."""
    status = get_provider_status()
    http_code = 200 if status["configured"] else 503
    return jsonify({"status": "ok" if status["configured"] else "misconfigured", **status}), http_code


@app.route("/api/languages", methods=["GET"])
def list_languages():
    """Return supported languages, total count, and max character limit."""
    return jsonify(
        {
            "languages": SUPPORTED_LANGUAGES,
            "count": len(SUPPORTED_LANGUAGES),
            "max_chars": MAX_TEXT_LENGTH,
        }
    )


@app.route("/api/translate", methods=["POST"])
def api_translate():
    """Translate user-provided text between source and target languages."""
    if not request.is_json:
        return jsonify({"error": "Request body must be valid JSON."}), 400

    data = request.get_json(silent=True) or {}
    text = data.get("text", "")
    source_lang = str(data.get("source_lang", "")).strip()
    target_lang = str(data.get("target_lang", "")).strip()

    try:
        result = translate_text(text=text, source_lang=source_lang, target_lang=target_lang)
        return jsonify(result), 200
    except ValidationError as exc:
        return jsonify({"error": str(exc)}), 400
    except TranslationConfigError as exc:
        return jsonify({"error": str(exc)}), 503
    except TranslationAPIError as exc:
        return jsonify({"error": str(exc)}), exc.status_code
    except Exception:
        return jsonify({"error": "An unexpected server error occurred while translating."}), 500


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "False").strip().lower() in ("true", "1", "yes")
    app.run(host="127.0.0.1", port=port, debug=debug)
