"""Explainable FAQ relevance matching."""

from __future__ import annotations

import re

from app.models import Faq

MINIMUM_RELEVANCE = 0.5
STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "can",
    "do",
    "for",
    "how",
    "i",
    "if",
    "in",
    "is",
    "my",
    "of",
    "on",
    "the",
    "to",
    "what",
    "when",
    "where",
    "with",
}


def _tokens(text: str) -> set[str]:
    raw_tokens = re.findall(r"[a-z0-9]+", text.casefold())
    return {
        token[:-1] if len(token) > 3 and token.endswith("s") else token
        for token in raw_tokens
    }


def _meaningful_tokens(text: str) -> set[str]:
    return _tokens(text) - STOP_WORDS


def has_meaningful_terms(text: str) -> bool:
    """Return whether text contains at least one non-stop-word term."""
    return bool(_meaningful_tokens(text))


def relevance_score(query: str, faq: Faq) -> float:
    """Return the fraction of meaningful query terms found in an FAQ."""
    query_terms = _meaningful_tokens(query)
    if not query_terms:
        return 0.0
    searchable_terms = _tokens(faq.question) | _tokens(faq.answer)
    matched_terms = query_terms & searchable_terms
    return len(matched_terms) / len(query_terms)


def search_faqs(faqs: list[Faq], query: str) -> list[Faq]:
    """Rank relevant FAQs by score and then by recency."""
    scored = [
        (relevance_score(query, faq), faq)
        for faq in faqs
        if relevance_score(query, faq) >= MINIMUM_RELEVANCE
    ]
    scored.sort(
        key=lambda item: (
            -item[0],
            -item[1].updated_at.toordinal(),
            item[1].faq_id,
        )
    )
    return [faq for _score, faq in scored]
