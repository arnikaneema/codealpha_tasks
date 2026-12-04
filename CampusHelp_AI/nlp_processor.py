"""NLP text preprocessing module for CampusHelp AI.

Provides offline-safe text cleaning, NLTK tokenization, stopword removal,
optional vocabulary-aware spelling normalization, and Porter stemming.
Avoids runtime NLTK corpus downloads so the application works reliably offline.
"""

from __future__ import annotations

import difflib
import re
from typing import Iterable, List, Optional, Set

from nltk.stem import PorterStemmer
from nltk.tokenize import RegexpTokenizer

# Comprehensive built-in English stopword list used as primary/fallback set
# so no external NLTK corpus download is required at runtime.
BUILTIN_STOPWORDS: Set[str] = {
    "a", "about", "above", "after", "again", "against", "all", "am", "an",
    "and", "any", "are", "aren", "arent", "as", "at", "be", "because", "been",
    "before", "being", "below", "between", "both", "but", "by", "can", "could",
    "couldn", "couldnt", "did", "didn", "didnt", "do", "does", "doesn",
    "doesnt", "doing", "don", "dont", "down", "during", "each", "few", "for",
    "from", "further", "had", "hadn", "hadnt", "has", "hasn", "hasnt", "have",
    "haven", "havent", "having", "he", "her", "here", "hers", "herself", "him",
    "himself", "his", "how", "i", "if", "in", "into", "is", "isn", "isnt",
    "it", "its", "itself", "just", "me", "more", "most", "mustn", "mustnt",
    "my", "myself", "no", "nor", "not", "now", "of", "off", "on", "once",
    "only", "or", "other", "our", "ours", "ourselves", "out", "over", "own",
    "re", "same", "shall", "shan", "shant", "she", "should", "shouldn",
    "shouldnt", "so", "some", "such", "than", "that", "the", "their",
    "theirs", "them", "themselves", "then", "there", "these", "they", "this",
    "those", "through", "to", "too", "under", "until", "up", "very", "was",
    "wasn", "wasnt", "we", "were", "weren", "werent", "what", "when", "where",
    "which", "while", "who", "whom", "why", "will", "with", "won", "wont",
    "would", "wouldn", "wouldnt", "you", "your", "yours", "yourself",
    "yourselves", "please", "tell", "know", "want", "need", "get", "got",
}

_CONTRACTIONS = (
    (r"\bwhat's\b", "what is"),
    (r"\bwhen's\b", "when is"),
    (r"\bwhere's\b", "where is"),
    (r"\bwho's\b", "who is"),
    (r"\bhow's\b", "how is"),
    (r"\bthere's\b", "there is"),
    (r"\bit's\b", "it is"),
    (r"\bi'm\b", "i am"),
    (r"\bi've\b", "i have"),
    (r"\bi'd\b", "i would"),
    (r"\bi'll\b", "i will"),
    (r"\bcan't\b", "cannot"),
    (r"\bwon't\b", "will not"),
    (r"\bdon't\b", "do not"),
    (r"\bdoesn't\b", "does not"),
    (r"\bdidn't\b", "did not"),
    (r"\bisn't\b", "is not"),
    (r"\baren't\b", "are not"),
    (r"\bn't\b", " not"),
)

_HYPHEN_COMPOUNDS = (
    (r"\bwi-fi\b", "wifi"),
    (r"\be-books?\b", "ebook"),
    (r"\be-resources?\b", "eresource"),
    (r"\be-mail\b", "email"),
    (r"\bre-evaluation\b", "reevaluation"),
    (r"\b10\+2\b", "10plus2"),
)


def _load_stopwords() -> Set[str]:
    """Combine built-in stopwords with local NLTK stopwords if available."""
    words = set(BUILTIN_STOPWORDS)
    try:
        from nltk.corpus import stopwords as nltk_stopwords

        words.update(w.lower() for w in nltk_stopwords.words("english"))
    except (LookupError, ImportError, OSError):
        # Safely fall back to BUILTIN_STOPWORDS without network downloads.
        pass
    return words


class NLPProcessor:
    """Preprocesses FAQ entries and user queries for TF-IDF vectorization."""

    def __init__(
        self,
        stopwords: Optional[Iterable[str]] = None,
        known_vocabulary: Optional[Iterable[str]] = None,
        spell_cutoff: float = 0.82,
    ) -> None:
        self.tokenizer = RegexpTokenizer(r"[a-z0-9]+")
        self.stemmer = PorterStemmer()
        self.stopwords: Set[str] = (
            set(stopwords) if stopwords is not None else _load_stopwords()
        )
        self.known_vocabulary: Set[str] = (
            set(known_vocabulary) if known_vocabulary is not None else set()
        )
        self.spell_cutoff = spell_cutoff

    def set_vocabulary(self, tokens: Iterable[str]) -> None:
        """Register known un-stemmed domain tokens for spelling normalization."""
        self.known_vocabulary = {
            token for token in tokens if len(token) >= 4 and token.isalpha()
        }

    def clean_text(self, text: str) -> str:
        """Lowercase text, normalize contractions/compounds, and strip punctuation."""
        if not isinstance(text, str):
            return ""
        cleaned = text.strip().lower()
        for pattern, replacement in _HYPHEN_COMPOUNDS:
            cleaned = re.sub(pattern, replacement, cleaned)
        for pattern, replacement in _CONTRACTIONS:
            cleaned = re.sub(pattern, replacement, cleaned)
        cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return cleaned

    def tokenize(self, text: str) -> List[str]:
        """Tokenize cleaned text using NLTK's RegexpTokenizer."""
        cleaned = self.clean_text(text)
        if not cleaned:
            return []
        return self.tokenizer.tokenize(cleaned)

    def remove_stopwords(self, tokens: Iterable[str]) -> List[str]:
        """Remove common stopwords and single-character noise tokens."""
        return [
            token
            for token in tokens
            if token not in self.stopwords and (len(token) > 1 or token.isdigit())
        ]

    def normalize_spelling(self, tokens: Iterable[str]) -> List[str]:
        """Correct minor spelling variations against known FAQ domain words."""
        if not self.known_vocabulary:
            return list(tokens)

        normalized: List[str] = []
        vocab_list = sorted(self.known_vocabulary)
        for token in tokens:
            if (
                len(token) >= 4
                and token.isalpha()
                and token not in self.known_vocabulary
            ):
                matches = difflib.get_close_matches(
                    token, vocab_list, n=1, cutoff=self.spell_cutoff
                )
                normalized.append(matches[0] if matches else token)
            else:
                normalized.append(token)
        return normalized

    def stem_tokens(self, tokens: Iterable[str]) -> List[str]:
        """Apply NLTK Porter stemming to each token."""
        return [self.stemmer.stem(token) for token in tokens]

    def preprocess_tokens(
        self, text: str, apply_spell_check: bool = True
    ) -> List[str]:
        """Run full NLP pipeline and return processed stems."""
        tokens = self.tokenize(text)
        filtered = self.remove_stopwords(tokens)
        if apply_spell_check:
            filtered = self.normalize_spelling(filtered)
            filtered = self.remove_stopwords(filtered)
        return self.stem_tokens(filtered)

    def preprocess(self, text: str, apply_spell_check: bool = True) -> str:
        """Run full NLP pipeline and return space-joined normalized string."""
        return " ".join(self.preprocess_tokens(text, apply_spell_check=apply_spell_check))
