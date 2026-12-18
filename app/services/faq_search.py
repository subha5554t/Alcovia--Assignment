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
GENERIC_QUERY_TERMS = {"coach", "session", "student"}
TOKEN_ALIASES = {
    "duration": "long",
    "held": "hold",
    "length": "long",
    "misse": "miss",
    "missed": "miss",
    "option": "method",
    "paused": "pause",
    "privacy": "protect",
    "protected": "protect",
    "protection": "protect",
    "program": "programme",
    "rescheduled": "reschedule",
    "rescheduling": "reschedule",
    "time": "hold",
    "tracked": "track",
    "tracking": "track",
}


def _tokens(text: str) -> set[str]:
    raw_tokens = re.findall(r"[a-z0-9]+", text.casefold())
    return {
        token[:-1]
        if len(token) > 3 and token.endswith("s") and not token.endswith("ss")
        else token
        for token in raw_tokens
    }


def _canonical_tokens(text: str) -> set[str]:
    """Normalize common spelling variants used in natural questions."""
    return {TOKEN_ALIASES.get(token, token) for token in _tokens(text)}


def _meaningful_tokens(text: str) -> set[str]:
    return _canonical_tokens(text) - STOP_WORDS


def has_meaningful_terms(text: str) -> bool:
    """Return whether text contains at least one non-stop-word term."""
    return bool(_meaningful_tokens(text))


def relevance_score(query: str, faq: Faq) -> float:
    """Return the fraction of meaningful query terms found in an FAQ."""
    query_terms = _meaningful_tokens(query)
    if not query_terms:
        return 0.0
    searchable_terms = _canonical_tokens(faq.question) | _canonical_tokens(faq.answer)
    matched_terms = query_terms & searchable_terms
    return len(matched_terms) / len(query_terms)


def _coverage(query_terms: set[str], searchable_terms: set[str]) -> float:
    if not query_terms:
        return 0.0
    return len(query_terms & searchable_terms) / len(query_terms)


def _ranking_score(query_terms: set[str], faq: Faq) -> float:
    """Measure support across the question and its explanatory answer."""
    searchable_terms = _canonical_tokens(faq.question) | _canonical_tokens(faq.answer)
    return _coverage(query_terms, searchable_terms)


def _is_definition_question(faq: Faq) -> bool:
    """Identify a broad explanatory FAQ, such as an overview question."""
    ordered = re.findall(r"[a-z0-9]+", faq.question.casefold())
    return ordered[:2] == ["what", "is"]


def search_faqs(faqs: list[Faq], query: str) -> list[Faq]:
    """Rank strongly supported FAQs by relevance, intent, and then recency."""
    all_query_terms = _meaningful_tokens(query)
    specific_terms = all_query_terms - GENERIC_QUERY_TERMS
    matching_terms = specific_terms or all_query_terms
    if not matching_terms:
        return []

    scored: list[tuple[float, float, Faq]] = []
    for faq in faqs:
        score = _ranking_score(matching_terms, faq)
        # Exactly half support is too weak and often comes from a generic word.
        if score > MINIMUM_RELEVANCE:
            question_coverage = _coverage(
                all_query_terms,
                _canonical_tokens(faq.question),
            )
            scored.append((score, question_coverage, faq))
    scored.sort(
        key=lambda item: (
            -item[0],
            -item[1],
            -int(_is_definition_question(item[2])),
            len(_meaningful_tokens(item[2].question)),
            -item[2].updated_at.toordinal(),
            item[2].faq_id,
        )
    )
    return [faq for _score, _question_coverage, faq in scored]
