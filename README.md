# LinguaAI — AI Language Translation Tool
https://linguaai-translator-ziwr.onrender.com/ - LIVE LINK
A clean, modern, and responsive web application for translating text across 52 languages, built as **CodeAlpha Artificial Intelligence Internship — Task 1**.

## Features

- **Real-Time Multi-Language Translation (52 Languages)**:
  - **Popular Global Languages**: English, French, Spanish, German, Japanese, Chinese (Simplified & Traditional), Arabic, Portuguese, Italian, Russian, Korean, Turkish, Dutch, Indonesian, Vietnamese, Thai, Greek, Polish, Swahili, Ukrainian, Swedish, Norwegian, Danish, Finnish, Czech, Romanian, Hungarian, Hebrew, Persian, Malay, Filipino (Tagalog), Bulgarian, Croatian, Slovak, Serbian, Catalan, and Afrikaans.
  - **Indian & South Asian Regional Languages**: Hindi, Marathi, Gujarati, Punjabi, Urdu, Telugu, Kannada, Malayalam, Bengali, Tamil, Nepali, Sinhala, Odia, and Assamese.
- **Language Swap**: Instantly swap source and target languages with one click.
- **Text-to-Speech (TTS)**: Listen to the translated output using the browser's Web Speech API (`Listen` / `Stop`).
- **One-Click Copy**: Copy translated text directly to your clipboard with instant confirmation.
- **Clear Input & Output**: Reset the workspace quickly.
- **Character Counter**: Live character count (`0 / 2,000`) with visual warnings near the limit.
- **Persistent Translation History**: Automatically saves recent translations in `localStorage` so you can restore, copy, or delete past translations.
- **Loading & Error States**: Smooth shimmer/spinner animation during translation and clear error messages for empty input, invalid configuration, API limits, or network issues.
- **Responsive SaaS UI**: Minimal light-theme design with subtle purple & emerald accents that adapts cleanly to desktop, tablet, and mobile screens.

---

## Project Structure

```text
AI Translator/
├── app.py                  # Flask entry point and REST API routes
├── translator.py           # Modular translation API service (MyMemory, DeepL, Google, LibreTranslate)
├── requirements.txt        # Python package dependencies
├── .env.example            # Template for environment variables
├── .env                    # Local environment configuration (do not commit secrets)
├── .gitignore              # Files excluded from Git
├── README.md               # Project documentation
├── templates/
│   └── index.html          # Main HTML page served by Flask
└── static/
    ├── css/
    │   └── style.css       # Modern SaaS styling & responsive layout
    └── js/
        └── script.js       # Frontend interactivity, API fetch, TTS, history & validation
```

---

## Quick Start (Run Locally)

### 1. Create and activate a virtual environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

Copy `.env.example` to `.env`:
```powershell
Copy-Item .env.example .env
```

By default, `.env` uses `TRANSLATION_PROVIDER=mymemory`, which works **immediately and for free** without requiring a credit card or paid API key.

### 4. Start the Flask server

```bash
python app.py
```

Open your browser and visit: **http://127.0.0.1:5000**

---

## Translation API Configuration

All API configuration is kept on the backend in `.env` (never in frontend JavaScript).

| Provider (`TRANSLATION_PROVIDER`) | Cost / Plan | Required `.env` Variables | Notes |
|---|---|---|---|
| `mymemory` *(Default)* | **Free** (5,000 chars/day anonymous; **50,000 chars/day** with email) | None required (`MYMEMORY_EMAIL` optional) | Works out of the box via `https://api.mymemory.translated.net/get`. |
| `deepl` | Free tier (500,000 chars/month) & Paid plans | `DEEPL_API_KEY` | Sign up at DeepL API; free keys end with `:fx`. |
| `google` | Paid / Free trial (requires billing account) | `GOOGLE_TRANSLATE_API_KEY` | Uses Google Cloud Translation API v2. |
| `libretranslate` | Free if self-hosted; API key on hosted site | `LIBRETRANSLATE_URL`, optional `LIBRETRANSLATE_API_KEY` | Open-source translation server. |

> **Important:** If you select `deepl` or `google` without providing its API key in `.env`, LinguaAI will intentionally return a clear configuration error rather than faking translations.

---

## Backend API Endpoints

- `GET /` — Serves the LinguaAI web interface (`templates/index.html`).
- `GET /api/health` — Returns backend & translation provider readiness (`200` if configured, `503` if missing keys).
- `GET /api/languages` — Returns supported language codes, names, speech codes, and character limits.
- `POST /api/translate` — Accepts JSON `{ "text": "...", "source_lang": "en", "target_lang": "hi" }` and returns `{ "translated_text": "...", "source_lang": "en", "target_lang": "hi", "provider": "mymemory" }`.
---

# CampusHelp AI — Smart College FAQ Chatbot
https://campushelp-ai-janq.onrender.com/ - LIVE LINK
Built as **CodeAlpha Artificial Intelligence Internship — Task 2**.

An intelligent FAQ chatbot that helps students find answers to common college-related questions using Natural Language Processing (NLP), TF-IDF vectorization, and Cosine Similarity.

## Features

- **NLP Preprocessing:** Text normalization, tokenization, stopword removal, and stemming using NLTK.
- **TF-IDF Vectorization:** Converts FAQ questions into numerical representations.
- **Cosine Similarity:** Matches student queries with the most relevant FAQ.
- **50 Sample FAQs:** Covers 10 categories, including admissions, attendance, examinations, fees, placements, and library facilities.
- **Smart Fallback:** Handles unrelated or low-confidence questions.
- **Interactive Chat Interface:** Suggested questions, chat history, timestamps, and responsive design.
- **Flask Backend:** REST API for processing questions and returning answers.

## Project Structure

```text
CampusHelp_AI/
├── app.py
├── chatbot.py
├── nlp_processor.py
├── faq_data.json
├── requirements.txt
├── README.md
├── static/
│   ├── css/
│   └── js/
├── templates/
│   └── index.html
└── tests/
    └── test_chatbot.py
```

## Quick Start (Run Locally)

### 1. Navigate to the project folder

```bash
cd CampusHelp_AI
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Start the application

```bash
python app.py
```

### 4. Open in your browser

**http://127.0.0.1:5055**

## Run Tests

```bash
python -m pytest tests/test_chatbot.py -v
```

## Technologies Used

- Python
- Flask
- NLTK
- Scikit-learn
- TF-IDF
- Cosine Similarity
- HTML, CSS, JavaScript

**Note:** The FAQ dataset contains illustrative sample information. Replace it with verified institutional policies before real-world use.
