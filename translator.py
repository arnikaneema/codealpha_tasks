"""
translator.py - Translation Service Module for LinguaAI

This module handles communication with external translation APIs.
By keeping API logic separate from Flask routes (in app.py), the codebase stays
modular, testable, and easy to swap or extend with new translation providers.

Supported providers (configured via TRANSLATION_PROVIDER in .env):
- mymemory (default, free REST API, no key required; optional email/key for higher quota)
- deepl (requires DEEPL_API_KEY)
- google (requires GOOGLE_TRANSLATE_API_KEY)
- libretranslate (uses LIBRETRANSLATE_URL and optional LIBRETRANSLATE_API_KEY)
"""

import html
import os
import re
from typing import Dict, List

import requests

# Maximum characters allowed per translation request from the UI
MAX_TEXT_LENGTH = 2000

# Timeout (in seconds) for outbound HTTP calls to external translation APIs
REQUEST_TIMEOUT_SECONDS = 12

# Supported languages with display names, native labels, and BCP-47 speech codes
# All 52 languages below are verified against the active MyMemory Neural MT API.
SUPPORTED_LANGUAGES: List[Dict[str, str]] = [
    # Core popular languages
    {"code": "en", "name": "English", "native": "English", "speech_code": "en-US"},
    {"code": "hi", "name": "Hindi", "native": "हिन्दी", "speech_code": "hi-IN"},
    {"code": "fr", "name": "French", "native": "Français", "speech_code": "fr-FR"},
    {"code": "es", "name": "Spanish", "native": "Español", "speech_code": "es-ES"},
    {"code": "de", "name": "German", "native": "Deutsch", "speech_code": "de-DE"},
    {"code": "ja", "name": "Japanese", "native": "日本語", "speech_code": "ja-JP"},
    {"code": "zh-CN", "name": "Chinese (Simplified)", "native": "简体中文", "speech_code": "zh-CN"},
    {"code": "ar", "name": "Arabic", "native": "العربية", "speech_code": "ar-SA"},
    {"code": "pt", "name": "Portuguese", "native": "Português", "speech_code": "pt-PT"},
    {"code": "it", "name": "Italian", "native": "Italiano", "speech_code": "it-IT"},
    {"code": "ru", "name": "Russian", "native": "Русский", "speech_code": "ru-RU"},
    {"code": "ko", "name": "Korean", "native": "한국어", "speech_code": "ko-KR"},
    {"code": "bn", "name": "Bengali", "native": "বাংলা", "speech_code": "bn-IN"},
    {"code": "ta", "name": "Tamil", "native": "தமிழ்", "speech_code": "ta-IN"},
    {"code": "tr", "name": "Turkish", "native": "Türkçe", "speech_code": "tr-TR"},
    {"code": "nl", "name": "Dutch", "native": "Nederlands", "speech_code": "nl-NL"},
    {"code": "id", "name": "Indonesian", "native": "Bahasa Indonesia", "speech_code": "id-ID"},
    {"code": "vi", "name": "Vietnamese", "native": "Tiếng Việt", "speech_code": "vi-VN"},
    # Indian & South Asian regional languages
    {"code": "mr", "name": "Marathi", "native": "मराठी", "speech_code": "mr-IN"},
    {"code": "gu", "name": "Gujarati", "native": "ગુજરાતી", "speech_code": "gu-IN"},
    {"code": "pa", "name": "Punjabi", "native": "ਪੰਜਾਬੀ", "speech_code": "pa-IN"},
    {"code": "ur", "name": "Urdu", "native": "اردو", "speech_code": "ur-PK"},
    {"code": "te", "name": "Telugu", "native": "తెలుగు", "speech_code": "te-IN"},
    {"code": "kn", "name": "Kannada", "native": "ಕನ್ನಡ", "speech_code": "kn-IN"},
    {"code": "ml", "name": "Malayalam", "native": "മലയാളം", "speech_code": "ml-IN"},
    {"code": "ne", "name": "Nepali", "native": "नेपाली", "speech_code": "ne-NP"},
    {"code": "si", "name": "Sinhala", "native": "සිංහල", "speech_code": "si-LK"},
    {"code": "or", "name": "Odia", "native": "ଓଡ଼ିଆ", "speech_code": "or-IN"},
    {"code": "as", "name": "Assamese", "native": "অসমীয়া", "speech_code": "as-IN"},
    # Additional global languages
    {"code": "af", "name": "Afrikaans", "native": "Afrikaans", "speech_code": "af-ZA"},
    {"code": "bg", "name": "Bulgarian", "native": "Български", "speech_code": "bg-BG"},
    {"code": "ca", "name": "Catalan", "native": "Català", "speech_code": "ca-ES"},
    {"code": "zh-TW", "name": "Chinese (Traditional)", "native": "繁體中文", "speech_code": "zh-TW"},
    {"code": "hr", "name": "Croatian", "native": "Hrvatski", "speech_code": "hr-HR"},
    {"code": "cs", "name": "Czech", "native": "Čeština", "speech_code": "cs-CZ"},
    {"code": "da", "name": "Danish", "native": "Dansk", "speech_code": "da-DK"},
    {"code": "tl", "name": "Filipino (Tagalog)", "native": "Filipino", "speech_code": "fil-PH"},
    {"code": "fi", "name": "Finnish", "native": "Suomi", "speech_code": "fi-FI"},
    {"code": "el", "name": "Greek", "native": "Ελληνικά", "speech_code": "el-GR"},
    {"code": "he", "name": "Hebrew", "native": "עברית", "speech_code": "he-IL"},
    {"code": "hu", "name": "Hungarian", "native": "Magyar", "speech_code": "hu-HU"},
    {"code": "ms", "name": "Malay", "native": "Bahasa Melayu", "speech_code": "ms-MY"},
    {"code": "no", "name": "Norwegian", "native": "Norsk", "speech_code": "nb-NO"},
    {"code": "fa", "name": "Persian", "native": "فارسی", "speech_code": "fa-IR"},
    {"code": "pl", "name": "Polish", "native": "Polski", "speech_code": "pl-PL"},
    {"code": "ro", "name": "Romanian", "native": "Română", "speech_code": "ro-RO"},
    {"code": "sr", "name": "Serbian", "native": "Srpski", "speech_code": "sr-RS"},
    {"code": "sk", "name": "Slovak", "native": "Slovenčina", "speech_code": "sk-SK"},
    {"code": "sw", "name": "Swahili", "native": "Kiswahili", "speech_code": "sw-KE"},
    {"code": "sv", "name": "Swedish", "native": "Svenska", "speech_code": "sv-SE"},
    {"code": "th", "name": "Thai", "native": "ไทย", "speech_code": "th-TH"},
    {"code": "uk", "name": "Ukrainian", "native": "Українська", "speech_code": "uk-UA"},
]

SUPPORTED_LANGUAGE_CODES = {lang["code"] for lang in SUPPORTED_LANGUAGES}

# Target languages that do not use the Latin alphabet
NON_LATIN_SCRIPT_LANGS = {
    "hi", "ja", "zh-CN", "zh-TW", "ar", "ru", "ko", "bn", "ta",
    "mr", "gu", "pa", "ur", "te", "kn", "ml", "ne", "si", "or", "as",
    "th", "el", "uk", "he", "fa", "bg",
}

# Warning/error strings MyMemory sometimes places inside translatedText
MYMEMORY_ERROR_PREFIXES = (
    "MYMEMORY WARNING:",
    "QUERY LENGTH LIMIT EXCEEDED",
    "INVALID LANGUAGE PAIR",
    "PLEASE SELECT TWO DISTINCT LANGUAGES",
)


class ValidationError(Exception):
    """Raised when user input fails validation (HTTP 400)."""


class TranslationConfigError(Exception):
    """Raised when the selected translation API is missing required configuration (HTTP 503)."""


class TranslationAPIError(Exception):
    """Raised when the external translation API fails or returns an error (HTTP 502/429)."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


def get_active_provider() -> str:
    """Return the normalized translation provider name from environment variables."""
    return os.getenv("TRANSLATION_PROVIDER", "mymemory").strip().lower() or "mymemory"


def get_provider_status() -> Dict[str, object]:
    """
    Check whether the configured translation provider is ready to serve requests.
    Never exposes secret API key values—only boolean configuration state.
    """
    provider = get_active_provider()

    if provider == "mymemory":
        has_email = bool(os.getenv("MYMEMORY_EMAIL", "").strip())
        return {
            "provider": "mymemory",
            "display_name": "MyMemory Translation API",
            "configured": True,
            "requires_key": False,
            "message": (
                "Active (extended 50k chars/day quota)"
                if has_email
                else "Active (free tier)"
            ),
        }

    if provider == "deepl":
        configured = bool(os.getenv("DEEPL_API_KEY", "").strip())
        return {
            "provider": "deepl",
            "display_name": "DeepL API",
            "configured": configured,
            "requires_key": True,
            "message": "Configured" if configured else "Missing DEEPL_API_KEY in .env",
        }

    if provider == "google":
        configured = bool(os.getenv("GOOGLE_TRANSLATE_API_KEY", "").strip())
        return {
            "provider": "google",
            "display_name": "Google Cloud Translation API",
            "configured": configured,
            "requires_key": True,
            "message": "Configured" if configured else "Missing GOOGLE_TRANSLATE_API_KEY in .env",
        }

    if provider == "libretranslate":
        url = os.getenv("LIBRETRANSLATE_URL", "").strip()
        configured = bool(url)
        return {
            "provider": "libretranslate",
            "display_name": "LibreTranslate API",
            "configured": configured,
            "requires_key": False,
            "message": "Configured" if configured else "Missing LIBRETRANSLATE_URL in .env",
        }

    return {
        "provider": provider,
        "display_name": provider,
        "configured": False,
        "requires_key": True,
        "message": f"Unsupported TRANSLATION_PROVIDER '{provider}' in .env",
    }


def _split_text_into_chunks(text: str, max_chars: int = 450) -> List[str]:
    """
    Split text into chunks of at most `max_chars` characters while trying to
    preserve sentence and word boundaries. This is needed because MyMemory's
    free GET endpoint limits each query string to 500 characters.
    """
    if len(text) <= max_chars:
        return [text]

    chunks: List[str] = []
    # Split on sentence-ending punctuation followed by whitespace
    sentences = re.split(r"(?<=[.!?।。！？])\s+", text)
    current = ""

    for sentence in sentences:
        if len(sentence) > max_chars:
            # Flush anything accumulated so far
            if current:
                chunks.append(current)
                current = ""
            # Break overly long single sentence by words
            words = sentence.split(" ")
            part = ""
            for word in words:
                if len(word) > max_chars:
                    if part:
                        chunks.append(part)
                        part = ""
                    # Hard-slice very long unbroken strings
                    for i in range(0, len(word), max_chars):
                        chunks.append(word[i : i + max_chars])
                elif not part:
                    part = word
                elif len(part) + 1 + len(word) <= max_chars:
                    part = f"{part} {word}"
                else:
                    chunks.append(part)
                    part = word
            if part:
                chunks.append(part)
        elif not current:
            current = sentence
        elif len(current) + 1 + len(sentence) <= max_chars:
            current = f"{current} {sentence}"
        else:
            chunks.append(current)
            current = sentence

    if current:
        chunks.append(current)

    return chunks


def _validate_translation_output(
    source_text: str,
    translated_text: str,
    source_lang: str,
    target_lang: str,
) -> str:
    """
    Validate that the API returned a real, meaningful translation rather than
    an empty string, an inline warning message, or an unchanged echo of the input.
    """
    cleaned = str(translated_text).replace("\xa0", " ").strip()
    if not cleaned:
        raise TranslationAPIError("The translation service returned an empty result.")

    upper_cleaned = cleaned.upper()
    if any(upper_cleaned.startswith(prefix) for prefix in MYMEMORY_ERROR_PREFIXES):
        raise TranslationAPIError(f"Translation API error: {cleaned}", status_code=502)

    source_stripped = source_text.strip()
    has_letters = any(ch.isalpha() for ch in source_stripped)

    if source_lang != target_lang and has_letters:
        if cleaned.casefold() == source_stripped.casefold():
            alpha_words = [
                word for word in source_stripped.split() if any(c.isalpha() for c in word)
            ]
            cross_script = (
                source_lang in NON_LATIN_SCRIPT_LANGS
                or target_lang in NON_LATIN_SCRIPT_LANGS
            )
            if cross_script or len(alpha_words) >= 2:
                raise TranslationAPIError(
                    "The translation service returned the original text without translating it. Please try again.",
                    status_code=502,
                )

    return cleaned


def _translate_chunk_mymemory(chunk: str, source_lang: str, target_lang: str) -> str:
    """
    Translate a single <=450-character chunk via the MyMemory REST API.

    Note: We pass `mt=1` and `onlyprivate=1` to bypass MyMemory's public
    crowd-sourced Translation Memory (which can contain noisy or untranslated
    user submissions) and use Neural Machine Translation (`MT!`) directly.
    """
    params = {
        "q": chunk,
        "langpair": f"{source_lang}|{target_lang}",
        "mt": "1",
        "onlyprivate": "1",
    }

    email = os.getenv("MYMEMORY_EMAIL", "").strip()
    api_key = os.getenv("MYMEMORY_API_KEY", "").strip()
    if email:
        params["de"] = email
    if api_key:
        params["key"] = api_key

    try:
        response = requests.get(
            "https://api.mymemory.translated.net/get",
            params=params,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.Timeout as exc:
        raise TranslationAPIError(
            "The translation service timed out. Please try again in a moment.",
            status_code=504,
        ) from exc
    except requests.RequestException as exc:
        raise TranslationAPIError(
            "Could not reach the translation server. Please check your internet connection.",
            status_code=502,
        ) from exc

    if response.status_code == 429:
        raise TranslationAPIError(
            "Daily free translation limit reached on MyMemory. Add MYMEMORY_EMAIL in .env or try again later.",
            status_code=429,
        )

    if not response.ok:
        raise TranslationAPIError(
            f"Translation API returned HTTP {response.status_code}. Please try again.",
            status_code=502,
        )

    try:
        payload = response.json()
    except ValueError as exc:
        raise TranslationAPIError("Received invalid JSON from translation API.") from exc

    api_status = payload.get("responseStatus")
    if payload.get("quotaFinished") or api_status == 429:
        raise TranslationAPIError(
            "MyMemory free daily quota is exhausted. Configure MYMEMORY_EMAIL or switch providers in .env.",
            status_code=429,
        )

    if api_status != 200:
        detail = payload.get("responseDetails") or "Translation provider rejected the request."
        raise TranslationAPIError(f"Translation API error: {detail}", status_code=502)

    response_data = payload.get("responseData") or {}
    translated = response_data.get("translatedText")
    match_score = response_data.get("match")

    # Prefer explicit Neural Machine Translation entry from matches when present
    matches = payload.get("matches") or []
    mt_match = next(
        (
            m
            for m in matches
            if isinstance(m, dict)
            and (
                m.get("created-by") == "MT!"
                or m.get("reference") == "Machine Translation."
            )
            and m.get("translation")
        ),
        None,
    )
    if mt_match is not None:
        translated = mt_match.get("translation")
        if mt_match.get("match") is not None:
            match_score = mt_match.get("match")

    if translated is None:
        raise TranslationAPIError("Translation response was missing translatedText.")

    if isinstance(match_score, (int, float)) and match_score < 0.3:
        raise TranslationAPIError(
            "Translation confidence was too low to provide a reliable result. Please try again.",
            status_code=502,
        )

    return _validate_translation_output(chunk, str(translated), source_lang, target_lang)


def _translate_with_mymemory(text: str, source_lang: str, target_lang: str) -> str:
    """Translate full text (preserving paragraphs) using MyMemory."""
    paragraphs = text.split("\n")
    translated_paragraphs: List[str] = []

    for paragraph in paragraphs:
        if not paragraph.strip():
            translated_paragraphs.append("")
            continue
        chunks = _split_text_into_chunks(paragraph, max_chars=450)
        translated_chunks = [
            _translate_chunk_mymemory(chunk, source_lang, target_lang)
            for chunk in chunks
        ]
        translated_paragraphs.append(" ".join(translated_chunks))

    return "\n".join(translated_paragraphs)


def _translate_with_deepl(text: str, source_lang: str, target_lang: str) -> str:
    """Translate text using the DeepL REST API (requires DEEPL_API_KEY)."""
    api_key = os.getenv("DEEPL_API_KEY", "").strip()
    if not api_key:
        raise TranslationConfigError(
            "DeepL provider is selected, but DEEPL_API_KEY is not set in your .env file."
        )

    # Free DeepL API keys end with ':fx' and use api-free.deepl.com
    base_url = (
        "https://api-free.deepl.com/v2/translate"
        if api_key.endswith(":fx")
        else "https://api.deepl.com/v2/translate"
    )

    # DeepL expects uppercase base codes (e.g., ZH for zh-CN)
    deepl_source = source_lang.split("-")[0].upper()
    deepl_target = target_lang.split("-")[0].upper()

    try:
        response = requests.post(
            base_url,
            headers={"Authorization": f"DeepL-Auth-Key {api_key}"},
            data={
                "text": text,
                "source_lang": deepl_source,
                "target_lang": deepl_target,
            },
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.Timeout as exc:
        raise TranslationAPIError("DeepL API request timed out.", status_code=504) from exc
    except requests.RequestException as exc:
        raise TranslationAPIError(
            "Could not connect to DeepL API. Check your internet connection.",
            status_code=502,
        ) from exc

    if response.status_code == 403:
        raise TranslationConfigError("Invalid DEEPL_API_KEY. Please check your .env configuration.")
    if response.status_code == 456:
        raise TranslationAPIError("DeepL monthly character quota exceeded.", status_code=429)
    if not response.ok:
        raise TranslationAPIError(f"DeepL API returned HTTP {response.status_code}.", status_code=502)

    data = response.json()
    translations = data.get("translations") or []
    if not translations:
        raise TranslationAPIError("DeepL returned an empty translation response.")

    return translations[0].get("text", "")


def _translate_with_google(text: str, source_lang: str, target_lang: str) -> str:
    """Translate text using Google Cloud Translation API v2 (requires GOOGLE_TRANSLATE_API_KEY)."""
    api_key = os.getenv("GOOGLE_TRANSLATE_API_KEY", "").strip()
    if not api_key:
        raise TranslationConfigError(
            "Google provider is selected, but GOOGLE_TRANSLATE_API_KEY is not set in your .env file."
        )

    try:
        response = requests.post(
            "https://translation.googleapis.com/language/translate/v2",
            params={"key": api_key},
            json={
                "q": text,
                "source": source_lang,
                "target": target_lang,
                "format": "text",
            },
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.Timeout as exc:
        raise TranslationAPIError("Google Translate API timed out.", status_code=504) from exc
    except requests.RequestException as exc:
        raise TranslationAPIError(
            "Could not connect to Google Cloud Translation API.",
            status_code=502,
        ) from exc

    if response.status_code in (400, 403):
        raise TranslationConfigError(
            "Google Cloud Translation API rejected the key or request. Verify GOOGLE_TRANSLATE_API_KEY."
        )
    if response.status_code == 429:
        raise TranslationAPIError("Google Translate API rate limit exceeded.", status_code=429)
    if not response.ok:
        raise TranslationAPIError(f"Google Translate API returned HTTP {response.status_code}.", status_code=502)

    data = response.json()
    translations = (data.get("data") or {}).get("translations") or []
    if not translations:
        raise TranslationAPIError("Google Translate returned an empty response.")

    return html.unescape(translations[0].get("translatedText", ""))


def _translate_with_libretranslate(text: str, source_lang: str, target_lang: str) -> str:
    """Translate text using a LibreTranslate endpoint (self-hosted or hosted)."""
    url = os.getenv("LIBRETRANSLATE_URL", "").strip()
    if not url:
        raise TranslationConfigError(
            "LibreTranslate is selected, but LIBRETRANSLATE_URL is not set in your .env file."
        )

    payload = {
        "q": text,
        "source": source_lang.split("-")[0],
        "target": target_lang.split("-")[0],
        "format": "text",
    }
    api_key = os.getenv("LIBRETRANSLATE_API_KEY", "").strip()
    if api_key:
        payload["api_key"] = api_key

    try:
        response = requests.post(url, json=payload, timeout=REQUEST_TIMEOUT_SECONDS)
    except requests.Timeout as exc:
        raise TranslationAPIError("LibreTranslate request timed out.", status_code=504) from exc
    except requests.RequestException as exc:
        raise TranslationAPIError("Could not reach LibreTranslate server.", status_code=502) from exc

    if response.status_code in (401, 403):
        raise TranslationConfigError(
            "LibreTranslate requires a valid LIBRETRANSLATE_API_KEY in .env."
        )
    if not response.ok:
        raise TranslationAPIError(
            f"LibreTranslate returned HTTP {response.status_code}.",
            status_code=502,
        )

    data = response.json()
    translated = data.get("translatedText")
    if translated is None:
        raise TranslationAPIError("LibreTranslate response did not contain translatedText.")

    return str(translated)


def translate_text(text: str, source_lang: str, target_lang: str) -> Dict[str, str]:
    """
    Validate inputs and translate `text` from `source_lang` to `target_lang`
    using the configured provider.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValidationError("Please enter some text to translate.")

    cleaned_text = text.strip()
    if len(cleaned_text) > MAX_TEXT_LENGTH:
        raise ValidationError(
            f"Text exceeds the {MAX_TEXT_LENGTH}-character limit (currently {len(cleaned_text)} characters)."
        )

    if source_lang not in SUPPORTED_LANGUAGE_CODES:
        raise ValidationError(f"Unsupported source language: '{source_lang}'.")

    if target_lang not in SUPPORTED_LANGUAGE_CODES:
        raise ValidationError(f"Unsupported target language: '{target_lang}'.")

    provider = get_active_provider()

    # If source and target are identical, return cleanly without an external API call
    if source_lang == target_lang:
        return {
            "translated_text": cleaned_text,
            "source_lang": source_lang,
            "target_lang": target_lang,
            "provider": provider,
            "note": "Source and target languages are identical.",
        }

    if provider == "mymemory":
        translated = _translate_with_mymemory(cleaned_text, source_lang, target_lang)
    elif provider == "deepl":
        translated = _translate_with_deepl(cleaned_text, source_lang, target_lang)
    elif provider == "google":
        translated = _translate_with_google(cleaned_text, source_lang, target_lang)
    elif provider == "libretranslate":
        translated = _translate_with_libretranslate(cleaned_text, source_lang, target_lang)
    else:
        raise TranslationConfigError(
            f"Unsupported TRANSLATION_PROVIDER '{provider}'. Choose mymemory, deepl, google, or libretranslate."
        )

    validated_translation = _validate_translation_output(
        cleaned_text, translated, source_lang, target_lang
    )

    return {
        "translated_text": validated_translation,
        "source_lang": source_lang,
        "target_lang": target_lang,
        "provider": provider,
    }
