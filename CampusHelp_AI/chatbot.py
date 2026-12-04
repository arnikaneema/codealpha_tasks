"""Core FAQ matching engine for CampusHelp AI.

Loads the FAQ JSON dataset, preprocesses entries via NLPProcessor, builds a
TF-IDF vector index using scikit-learn, and resolves user questions using
cosine similarity with a configurable confidence threshold.
"""

from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

_CURRENT_DIR = str(Path(__file__).resolve().parent)
if _CURRENT_DIR not in sys.path:
    sys.path.insert(0, _CURRENT_DIR)

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from nlp_processor import NLPProcessor

DEFAULT_CONFIDENCE_THRESHOLD = 0.28
FALLBACK_MESSAGE = (
    "I'm sorry, I couldn't find a reliable answer. "
    "Please try rephrasing your question."
)
EMPTY_QUERY_MESSAGE = "Please enter a question so I can help you."


@dataclass(frozen=True)
class FAQEntry:
    """Represents a single FAQ item loaded from the JSON dataset."""

    id: str
    category: str
    question: str
    answer: str
    alternative_phrasings: List[str]


class CampusFAQChatbot:
    """TF-IDF + Cosine Similarity FAQ chatbot independent of web transport."""

    def __init__(
        self,
        faq_path: Optional[str | Path] = None,
        confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
    ) -> None:
        if not 0.0 <= confidence_threshold <= 1.0:
            raise ValueError("confidence_threshold must be between 0.0 and 1.0.")

        self.faq_path = (
            Path(faq_path)
            if faq_path is not None
            else Path(__file__).resolve().parent / "faq_data.json"
        )
        self.confidence_threshold = confidence_threshold
        self.nlp = NLPProcessor()
        self.faqs: List[FAQEntry] = []
        self.metadata: Dict[str, Any] = {}
        self._indexed_phrases: List[Dict[str, Any]] = []
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
        self.tfidf_matrix = None
        self._vocab_terms: set[str] = set()

        self.reload()

    def reload(self) -> None:
        """Load the FAQ dataset from disk and rebuild the TF-IDF index."""
        self.faqs, self.metadata = self._load_dataset(self.faq_path)
        if not self.faqs:
            raise ValueError("FAQ dataset cannot be empty.")

        # Register domain vocabulary from all FAQ questions & phrasings for
        # light typo normalization without hardcoding question mappings.
        raw_vocab: set[str] = set()
        for entry in self.faqs:
            for phrase in [entry.question, *entry.alternative_phrasings]:
                tokens = self.nlp.remove_stopwords(self.nlp.tokenize(phrase))
                raw_vocab.update(tokens)
        self.nlp.set_vocabulary(raw_vocab)

        self._indexed_phrases = []
        corpus: List[str] = []
        for idx, entry in enumerate(self.faqs):
            all_phrasings = [entry.question, *entry.alternative_phrasings]
            for phrase in all_phrasings:
                processed = self.nlp.preprocess(phrase, apply_spell_check=False)
                if processed:
                    self._indexed_phrases.append(
                        {
                            "faq_index": idx,
                            "raw_phrase": phrase,
                            "processed": processed,
                        }
                    )
                    corpus.append(processed)

        if not corpus:
            raise ValueError("No valid indexable FAQ questions found in dataset.")

        self.tfidf_matrix = self.vectorizer.fit_transform(corpus)
        self._vocab_terms = set(self.vectorizer.vocabulary_.keys())

    @staticmethod
    def _load_dataset(path: Path) -> tuple[List[FAQEntry], Dict[str, Any]]:
        """Read and validate the FAQ JSON file."""
        if not path.exists():
            raise FileNotFoundError(f"FAQ dataset not found at: {path}")

        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)

        if not isinstance(data, dict) or "faqs" not in data:
            raise ValueError("FAQ JSON must be an object containing a 'faqs' list.")

        raw_faqs = data["faqs"]
        if not isinstance(raw_faqs, list):
            raise ValueError("'faqs' field in FAQ JSON must be a list.")

        entries: List[FAQEntry] = []
        seen_ids: set[str] = set()
        for item in raw_faqs:
            if not isinstance(item, dict):
                raise ValueError("Each FAQ entry must be a JSON object.")

            for required_key in ("id", "category", "question", "answer"):
                if not item.get(required_key) or not isinstance(
                    item[required_key], str
                ):
                    raise ValueError(
                        f"FAQ entry missing valid string field '{required_key}'."
                    )

            faq_id = item["id"].strip()
            if faq_id in seen_ids:
                raise ValueError(f"Duplicate FAQ id detected: {faq_id}")
            seen_ids.add(faq_id)

            alt = item.get("alternative_phrasings") or []
            if not isinstance(alt, list) or not all(isinstance(p, str) for p in alt):
                raise ValueError(
                    f"FAQ '{faq_id}' has invalid 'alternative_phrasings'; expected list of strings."
                )

            entries.append(
                FAQEntry(
                    id=faq_id,
                    category=item["category"].strip(),
                    question=item["question"].strip(),
                    answer=item["answer"].strip(),
                    alternative_phrasings=[p.strip() for p in alt if p.strip()],
                )
            )

        metadata = data.get("metadata", {})
        return entries, metadata if isinstance(metadata, dict) else {}

    def _compute_adjusted_scores(self, query_tokens: List[str]) -> tuple[List[float], float]:
        """Compute TF-IDF cosine similarity for each indexed FAQ phrase.

        Scales scores gently by in-vocabulary token coverage when a query
        contains mostly unknown terms, preventing L2 normalization from inflating
        a single generic word overlap (e.g., 'college') into a false positive.
        """
        processed_query = " ".join(query_tokens)
        query_vector = self.vectorizer.transform([processed_query])

        if query_vector.nnz == 0:
            return [0.0] * len(self._indexed_phrases), 0.0

        raw_scores = cosine_similarity(query_vector, self.tfidf_matrix).flatten()

        in_vocab_count = sum(1 for tok in query_tokens if tok in self._vocab_terms)
        vocab_coverage = in_vocab_count / max(len(query_tokens), 1)
        # Keep full score when >= 50% of content tokens exist in FAQ vocabulary;
        # damp proportionally when most content tokens are out-of-vocabulary.
        coverage_factor = (
            1.0 if vocab_coverage >= 0.5 else math.sqrt(vocab_coverage / 0.5) * vocab_coverage
        )

        adjusted = [float(score) * coverage_factor for score in raw_scores]
        return adjusted, vocab_coverage

    def get_response(self, user_question: str) -> Dict[str, Any]:
        """Match a natural-language user question to the best FAQ answer."""
        if not isinstance(user_question, str) or not user_question.strip():
            return {
                "matched": False,
                "answer": EMPTY_QUERY_MESSAGE,
                "matched_question": None,
                "faq_id": None,
                "category": None,
                "similarity_score": 0.0,
                "threshold": self.confidence_threshold,
                "processed_query": "",
                "status": "empty_input",
            }

        query_tokens = self.nlp.preprocess_tokens(user_question, apply_spell_check=True)
        processed_query = " ".join(query_tokens)

        if not query_tokens:
            return {
                "matched": False,
                "answer": FALLBACK_MESSAGE,
                "matched_question": None,
                "faq_id": None,
                "category": None,
                "similarity_score": 0.0,
                "threshold": self.confidence_threshold,
                "processed_query": "",
                "status": "low_confidence",
            }

        scores, _ = self._compute_adjusted_scores(query_tokens)

        # Aggregate maximum phrase similarity per FAQ entry.
        best_score_per_faq: Dict[int, float] = {}
        for phrase_meta, score in zip(self._indexed_phrases, scores):
            faq_idx = phrase_meta["faq_index"]
            if faq_idx not in best_score_per_faq or score > best_score_per_faq[faq_idx]:
                best_score_per_faq[faq_idx] = score

        best_faq_idx = max(best_score_per_faq, key=lambda idx: best_score_per_faq[idx])
        best_score = round(best_score_per_faq[best_faq_idx], 4)

        if best_score >= self.confidence_threshold:
            matched_faq = self.faqs[best_faq_idx]
            return {
                "matched": True,
                "answer": matched_faq.answer,
                "matched_question": matched_faq.question,
                "faq_id": matched_faq.id,
                "category": matched_faq.category,
                "similarity_score": best_score,
                "threshold": self.confidence_threshold,
                "processed_query": processed_query,
                "status": "matched",
            }

        return {
            "matched": False,
            "answer": FALLBACK_MESSAGE,
            "matched_question": None,
            "faq_id": None,
            "category": None,
            "similarity_score": best_score,
            "threshold": self.confidence_threshold,
            "processed_query": processed_query,
            "status": "low_confidence",
        }

    def get_categories(self) -> List[Dict[str, Any]]:
        """Return all FAQ categories with item counts and sample questions."""
        grouped: Dict[str, List[str]] = {}
        for faq in self.faqs:
            grouped.setdefault(faq.category, []).append(faq.question)
        return [
            {
                "category": cat,
                "count": len(questions),
                "sample_question": questions[0],
            }
            for cat, questions in grouped.items()
        ]

    def get_suggested_questions(self, limit: int = 8) -> List[Dict[str, str]]:
        """Return diverse suggested questions across distinct categories."""
        suggestions: List[Dict[str, str]] = []
        seen_categories: set[str] = set()

        # Prioritize the college timings question and one question per category.
        for faq in self.faqs:
            if faq.category not in seen_categories:
                seen_categories.add(faq.category)
                suggestions.append(
                    {
                        "id": faq.id,
                        "category": faq.category,
                        "question": faq.question,
                    }
                )
            if len(suggestions) >= limit:
                break
        return suggestions
