# CampusHelp AI – Smart College FAQ Chatbot

**Your Smart Campus Information Assistant**  
*CodeAlpha Artificial Intelligence Internship — Task 2*

CampusHelp AI is a full-stack, locally executed intelligent FAQ chatbot built with **Python**, **Flask**, **NLTK**, and **Scikit-learn**. It understands natural-language student queries—even when phrased differently from stored FAQ entries or containing minor typos—using text preprocessing, **TF-IDF vectorization**, and **cosine similarity** with a configurable confidence threshold.

> **Important Disclaimer (Illustrative Dataset):**  
> The FAQ entries in `faq_data.json` are **illustrative demonstration examples only**. They do not represent verified policies, fees, schedules, placement statistics, or official contact details of any real institution. Replace the dataset with verified institutional information before any real-world deployment.

---

## Key Features

- **100% Local NLP Matching (No Paid APIs or LLMs):** Runs completely offline using NLTK and Scikit-learn.
- **NLP Preprocessing Pipeline (`nlp_processor.py`):**
  - Lowercasing, contraction expansion, and punctuation cleanup.
  - Tokenization using NLTK's `RegexpTokenizer` (requires no runtime NLTK corpus downloads).
  - Stopword removal using a built-in English stopword list (with optional local NLTK stopword enrichment).
  - Vocabulary-aware light spelling normalization via `difflib`.
  - Stemming via NLTK's `PorterStemmer`.
- **TF-IDF & Cosine Similarity Engine (`chatbot.py`):**
  - Indexes 50 structured FAQs (and their alternative phrasings) across 10 campus categories using `TfidfVectorizer` (unigrams + bigrams).
  - Computes cosine similarity against the user query and returns the highest-scoring FAQ only when it meets the confidence threshold (default `0.28`).
  - Returns a polite fallback response when confidence is too low rather than guessing unrelated answers.
- **REST API & Input Validation (`app.py`):**
  - `GET /` — Serves the responsive web interface.
  - `POST /api/chat` — Validates JSON input and returns `{ matched, answer, matched_question, faq_id, category, similarity_score, threshold, processed_query, status }`.
  - `GET /api/faqs/suggestions` — Lists FAQ categories and sample suggestions.
  - `GET /api/health` — Returns service health and dataset statistics.
- **Modern Responsive UI (`templates/index.html`, `static/`):**
  - Navy & soft-blue SaaS interface with desktop sidebar & mobile drawer.
  - Welcome card, clickable suggested questions, user/bot message bubbles, timestamps, typing indicator, smooth auto-scroll, similarity badges, and Clear Chat button.

---

## Project Structure

```text
CampusHelp_AI/
├── app.py                  # Flask application factory, routes, and error handling
├── chatbot.py              # CampusFAQChatbot TF-IDF + cosine similarity engine
├── nlp_processor.py        # Offline-safe NLTK text preprocessing & stemming
├── faq_data.json           # 50 illustrative FAQs across 10 campus categories
├── requirements.txt        # Python dependencies
├── README.md               # Project documentation
├── templates/
│   └── index.html          # Main chatbot interface
├── static/
│   ├── css/
│   │   └── style.css       # Responsive navy/blue SaaS styling
│   └── js/
│       └── script.js       # Frontend chat logic and API integration
└── tests/
    └── test_chatbot.py     # Automated unit & Flask API integration tests
```

---

## FAQ Categories Covered (`faq_data.json`)

1. Admissions
2. Courses and academics
3. Attendance
4. Examinations
5. Fees and payments
6. Placements and internships
7. Library
8. Campus facilities
9. Student support
10. Events and activities

---

## Getting Started

### 1. Install Dependencies

```bash
cd CampusHelp_AI
pip install -r requirements.txt
```

### 2. Run the Application

```bash
python app.py
```

Then open `http://127.0.0.1:5000` in your browser.

Optional environment variables:
- `PORT`: Server port (default `5000`)
- `CAMPUSHELP_THRESHOLD`: Cosine similarity threshold between `0.0` and `1.0` (default `0.28`)
- `FLASK_DEBUG`: Set `true` for development reload mode

---

## Running Automated Tests

```bash
cd CampusHelp_AI
pytest -v
```

The test suite verifies:
- Offline NLTK preprocessing, stopword removal, stemming, and spelling normalization
- Dataset integrity (`>= 40` FAQs across all 10 required categories)
- Direct question matching, paraphrased matching (e.g., *"When does the college close?"* → *"What are the college timings?"*), and typo tolerance
- Low-confidence fallback on unrelated queries
- Flask endpoints, empty inputs, and malformed JSON error handling
