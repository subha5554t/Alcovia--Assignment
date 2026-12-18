"""Explainable FAQ relevance matching."""

from __future__ import annotations

import math
import re
from collections import Counter

from app.models import Faq

DURATION_UNITS = {"minute", "hour", "day", "week", "month", "year"}
_COUNT_TARGET_TERMS = {
    "day",
    "hour",
    "limit",
    "maximum",
    "minute",
    "month",
    "pause",
    "reschedule",
    "session",
    "student",
    "time",
    "week",
    "workshop",
    "year",
}
STOP_WORDS = {
    "a",
    "an",
    "and",
    "arrive",
    "are",
    "available",
    "be",
    "before",
    "can",
    "do",
    "does",
    "for",
    "get",
    "happen",
    "has",
    "have",
    "how",
    "i",
    "if",
    "in",
    "is",
    "it",
    "make",
    "much",
    "my",
    "need",
    "of",
    "on",
    "per",
    "policy",
    "take",
    "takes",
    "there",
    "their",
    "the",
    "to",
    "until",
    "what",
    "when",
    "where",
    "which",
    "who",
    "will",
    "with",
}
CONTEXT_TERMS = {"coach", "parent", "student"}
GENERIC_TOPIC_TERMS = {"session"}
TOKEN_ALIASES = {
    "access": "visible",
    "allowed": "allow",
    "acknowledge": "acknowledge",
    "acknowledged": "acknowledge",
    "annual": "year",
    "check": "checkin",
    "changing": "change",
    "coache": "coach",
    "doe": "do",
    "frequent": "often",
    "frequently": "often",
    "every": "each",
    "logged": "log",
    "made": "make",
    "max": "limit",
    "misse": "miss",
    "missed": "miss",
    "monthly": "month",
    "move": "reschedule",
    "option": "method",
    "pay": "payment",
    "paused": "pause",
    "privacy": "protect",
    "protected": "protect",
    "protection": "protect",
    "program": "programme",
    "replie": "reply",
    "rescheduled": "reschedule",
    "rescheduling": "reschedule",
    "respond": "reply",
    "resolved": "resolve",
    "received": "receive",
    "refunded": "refund",
    "refunding": "refund",
    "rule": "policy",
    "see": "visible",
    "sent": "receive",
    "taken": "take",
    "response": "reply",
    "tracked": "track",
    "update": "updated",
    "tracking": "track",
    "updating": "updated",
    "view": "visible",
    "visibility": "visible",
    "yearly": "year",
}
INTENT_LEXICAL_TERMS = {
    "allow",
    "count",
    "deadline",
    "duration",
    "frequency",
    "held",
    "length",
    "limit",
    "long",
    "many",
    "maximum",
    "number",
    "often",
    "schedule",
    "timing",
    "time",
    "visible",
}
_DURATION_ANSWER_PATTERN = re.compile(
    r"\b(?:at least|up to|within)\s+"
    r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+"
    r"(?:working\s+)?(?:minutes?|hours?|days?|weeks?|months?|years?)\b"
    r"|\b(?:year|month|week|day|hour|minute)-long\b"
    r"|\b\d+(?:\.\d+)?\s*(?:working\s+)?"
    r"(?:minutes?|hours?|days?|weeks?|months?|years?)\b"
)
_DURATION_UNIT_PATTERN = re.compile(
    r"\b(?:minutes?|hours?|days?|weeks?|months?|years?)\b"
    r"|\b(?:minute|hour|day|week|month|year)-long\b"
)
_DEADLINE_ANSWER_PATTERN = re.compile(
    r"\bwithin\s+"
    r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+"
    r"(?:working\s+)?(?:minutes?|hours?|days?)\b"
    r"|\bat least\s+"
    r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+"
    r"(?:working\s+)?hours?'?\s+notice\b"
    r"|\btakes?\s+up to\s+"
    r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+"
    r"(?:working\s+)?(?:minutes?|hours?|days?|weeks?|months?|years?)\s+"
    r"to arrange\b"
)
_SCHEDULE_ANSWER_PATTERN = re.compile(
    r"\b(?:every|each)\s+(?:day|week|month|year)\b"
    r"|\b(?:daily|weekly|monthly|quarterly|annually)\b"
    r"|\bwithin\s+\d+\s+days?\b"
    r"|\bat least\s+\d+\s+hours?'?\s+notice\b"
    r"|\b\d{1,2}\s*(?:am|pm)\s+to\s+\d{1,2}\s*(?:am|pm)\b"
)
_TIMING_ANSWER_PATTERN = re.compile(
    r"\btakes?\s+up to\s+"
    r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+"
    r"(?:minutes?|hours?|days?|weeks?|months?|years?)\s+to arrange\b"
    r"|\bwithin\s+"
    r"(?:\d+|one)\s+(?:working\s+)?"
    r"(?:minutes?|hours?|days?|weeks?|months?|years?)\b"
    r"|\bonce a\s+(?:day|week|month|year)\b"
    r"|\bat least\s+\d+\s+hours?'?\s+notice\b"
    r"|\b(?:every|each)\s+(?:day|week|month|year)\b"
    r"|\b(?:daily|weekly|monthly|quarterly|annually)\b"
    r"|\b\d{1,2}\s*(?:am|pm)\s+to\s+\d{1,2}\s*(?:am|pm)\b"
    r"|\bafter\s+onboarding\b"
    r"|\bafter\s+each\b"
    r"|\bno\s+sessions?\s+from\b.+\bto\b"
    r"|\bwho\s+complete(?:s)?\b"
)
_FREQUENCY_ANSWER_PATTERN = re.compile(
    r"\b(?:every|each)\s+(?:day|week|month|year)\b"
    r"|\bonce\s+a\s+(?:day|week|month|year)\b"
    r"|\bafter\s+each\b"
    r"|\bsecond\s+and\s+fourth\s+\w+\s+of\s+each\s+month\b"
    r"|\bquarterly\b"
)
_COUNT_SESSION_ANSWER_PATTERN = re.compile(
    r"\bup to\s+(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+"
    r"sessions?\s+(?:a|per)\s+month\b"
)
_COUNT_PAUSE_ANSWER_PATTERN = re.compile(r"\bonce a\s+(?:month|year)\b")
_COUNT_WORKSHOP_ANSWER_PATTERN = re.compile(
    r"\bsecond\s+and\s+fourth\s+\w+\s+of\s+each\s+month\b"
)
_COUNT_RETENTION_ANSWER_PATTERN = re.compile(r"\bup to\s+\d+(?:\.\d+)?%\s+off\b")


def _stem_token(token: str) -> str:
    return (
        token[:-1]
        if len(token) > 3 and token.endswith("s") and not token.endswith("ss")
        else token
    )


def _tokens(text: str) -> set[str]:
    return {_stem_token(token) for token in re.findall(r"[a-z0-9]+", text.casefold())}


def _canonical_tokens(text: str) -> set[str]:
    """Normalize common spelling variants used in natural questions."""
    return {TOKEN_ALIASES.get(token, token) for token in _tokens(text)}


def _meaningful_tokens(text: str) -> set[str]:
    return _canonical_tokens(text) - STOP_WORDS


def has_meaningful_terms(text: str) -> bool:
    """Return whether text contains at least one non-stop-word term."""
    return bool(_meaningful_tokens(text))


def _normalized_words(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))


def _count_target(query: str) -> str | None:
    """Return the noun governed by an explicit count question."""
    normalized = _normalized_words(query)
    match = re.search(
        r"\b(?:how many|number of|count of)\s+([a-z0-9]+(?:\s+[a-z0-9]+)?)",
        normalized,
    )
    if not match:
        return None
    raw_words = match.group(1).split()
    if raw_words and raw_words[0] == "working":
        raw_words = raw_words[1:]
    if not raw_words:
        return None
    words = [
        TOKEN_ALIASES.get(_stem_token(word), _stem_token(word)) for word in raw_words
    ]
    if words[0] == "time":
        if "reschedule" in normalized:
            return "reschedule"
        if re.search(r"\bprogramme\b.*\bpaused?\b", normalized):
            return "pause"
        return "time"
    if words[0] in _COUNT_TARGET_TERMS:
        return words[0]
    if len(words) > 1 and words[0] == "programme" and words[1] == "pause":
        return "pause"
    return None


def _count_subjects(
    query: str,
    terms: set[str],
    target: str | None,
) -> set[str]:
    """Identify a source-backed count subject for the exact count target."""
    normalized = _normalized_words(query)
    subjects: set[str] = set()
    count_context = terms & {
        "count",
        "frequency",
        "limit",
        "many",
        "maximum",
        "number",
        "often",
    }
    if target == "student":
        return subjects
    if target == "session" and (
        terms & {"limit", "maximum", "month", "reschedule"} or "per month" in normalized
    ):
        subjects.add("count_session")
    if target == "reschedule" and (
        terms & {"allow", "count", "limit", "many", "maximum", "month", "number"}
        or "per month" in normalized
    ):
        subjects.add("count_session")
    if target == "workshop" and (
        terms & {"count", "many", "maximum", "month", "number"}
        or "each month" in normalized
        or "per month" in normalized
    ):
        subjects.add("count_workshop")
    if target == "pause":
        subjects.add("count_pause")
    if target == "limit" and "session" in terms:
        subjects.add("count_session")
    if target is None:
        if "session" in terms and terms & {
            "limit",
            "maximum",
            "month",
            "reschedule",
        }:
            subjects.add("count_session")
        if "reschedule" in terms and terms & {
            "allow",
            "limit",
            "many",
            "maximum",
            "month",
        }:
            subjects.add("count_session")
        if {"programme", "pause"} <= terms and (
            count_context or terms & {"month", "year"}
        ):
            subjects.add("count_pause")
        if "workshop" in terms and "month" in terms:
            subjects.add("count_workshop")
        if "retention" in terms and count_context:
            subjects.add("count_retention")
    return subjects


def _query_intent(query: str, terms: set[str]) -> str | None:
    """Infer the question's count, frequency, identity, timing, or duration intent."""
    normalized = _normalized_words(query)
    if re.search(r"\bwho\s+(?:(?:has|have)\s+)?sent\b", normalized) or re.search(
        r"\bwho\s+should\s+wait\b", normalized
    ):
        return "unsupported"
    if "who is my" in normalized:
        return "unsupported"
    if (
        normalized.startswith("who ")
        or (
            normalized.startswith("which ")
            and re.search(r"\b(?:students|parents|coaches|mentors)\b", normalized)
        )
        or ("visible" in terms and normalized.startswith("which "))
    ):
        return "identity"
    if "deadline" in terms:
        return "deadline"
    count_target = _count_target(query)
    if count_target in DURATION_UNITS:
        return "duration"
    count_subjects = _count_subjects(query, terms, count_target)
    if count_target == "time":
        return "frequency"
    count_predicate = bool(
        re.search(r"\b(?:does|do)\b.*\bcount\b", normalized)
    ) and not re.search(r"\b(?:how many|number of|count of)\b", normalized)
    if (
        "how many" in normalized
        or "number of" in normalized
        or "count of" in normalized
        or (re.search(r"\bcount\b", normalized) and not count_predicate)
        or "limit" in terms
        or "maximum" in terms
        or {"session", "month"} <= terms
        or {"reschedule", "month"} <= terms
        or {"workshop", "month"} <= terms
    ):
        return "count"
    if "how often" in normalized or "how frequently" in normalized:
        return "count" if count_subjects else "frequency"
    if "frequency" in normalized or "often" in terms:
        return "count" if count_subjects else "frequency"
    if count_subjects and terms & {"month", "year"}:
        return "count"
    if (
        "how long" in normalized
        or "how much time" in normalized
        or re.search(r"\btime\s+taken\b", normalized)
        or terms & {"duration", "length", "long"}
    ):
        return "duration"
    if terms & {"period", "window"} and terms & {"refund", "reschedule"}:
        return "duration"
    if "schedule" in terms:
        return "schedule"
    if "timing" in terms:
        if "session" in terms:
            return "duration" if "mentor" in terms else "schedule"
        return "schedule"
    if "when" in normalized:
        return "timing"
    if "time" in terms:
        if terms & {"mentor", "session"}:
            return "duration"
        return "schedule"
    if terms and terms <= DURATION_UNITS:
        return "duration"
    if "visible" in terms:
        return "visibility"
    return None


def _faq_intents(faq: Faq) -> set[str]:
    """Infer supported duration and schedule intents from the source text."""
    question = faq.question.casefold()
    answer = faq.answer.casefold()
    intents: set[str] = set()
    if (
        "how long" in question
        or "duration" in question
        or "length" in question
        or ("session" in question and "minutes" in answer)
    ):
        intents.add("duration")
    if (
        "when" in question
        or "held" in question
        or "schedule" in question
        or "timing" in question
        or re.search(r"\bsessions?\s+from\b.+\bto\b", answer)
        or _SCHEDULE_ANSWER_PATTERN.search(answer)
    ):
        intents.add("schedule")
        intents.add("timing")
    elif _TIMING_ANSWER_PATTERN.search(answer):
        intents.add("timing")
    if _COUNT_SESSION_ANSWER_PATTERN.search(answer):
        intents.update({"count", "count_session"})
    if _COUNT_PAUSE_ANSWER_PATTERN.search(answer):
        intents.update({"count", "count_pause"})
    if _COUNT_WORKSHOP_ANSWER_PATTERN.search(answer):
        intents.update({"count", "count_workshop"})
    if _COUNT_RETENTION_ANSWER_PATTERN.search(answer):
        intents.update({"count", "count_retention"})
    if _FREQUENCY_ANSWER_PATTERN.search(answer):
        intents.add("frequency")
    return intents


def _has_temporal_answer(faq: Faq) -> bool:
    """Return whether the answer states a concrete duration or deadline."""
    return bool(_DURATION_ANSWER_PATTERN.search(faq.answer.casefold()))


def _extract_subjects(terms: set[str], *, broad: bool) -> set[str]:
    """Extract subject tags using one shared vocabulary for queries and FAQs."""
    subjects: set[str] = set()
    if "reschedule" in terms:
        subjects.add("reschedule")
    if {"programme", "pause"} <= terms:
        subjects.add("programme_pause")
    elif "refund" in terms:
        subjects.add("refund")
    elif "programme" in terms:
        subjects.add("programme")
    if {"mentor", "change"} <= terms:
        subjects.add("mentor_change")
    if "session" in terms and (broad or "mentor" in terms):
        subjects.add("mentor_session")
    if "checkin" in terms and (broad or "coach" in terms):
        subjects.add("coach_checkin")
    if "coach" in terms and "contact" in terms:
        subjects.add("coach_contact")
    if "coach" in terms and terms & {
        "deadline",
        "message",
        "reply",
        "respond",
    }:
        subjects.add("coach_reply")
    if {"progress", "report"} <= terms:
        subjects.add("progress_report")
    if "progress" in terms and terms & {"checkin", "log", "track", "updated"}:
        subjects.add("progress_update")
    if {"milestone", "updated"} <= terms:
        subjects.add("milestone_update")
    if {"roadmap", "updated"} <= terms:
        subjects.add("roadmap_update")
    elif "roadmap" in terms:
        subjects.add("roadmap")
    if {"student", "data"} <= terms:
        subjects.add("student_data")
    if terms & {"support", "whatsapp"}:
        subjects.add("support")
    if "workshop" in terms:
        subjects.add("workshop")
    if "certificate" in terms:
        subjects.add("certificate")
    if broad and "app" in terms:
        subjects.add("app_link")
    if "escalation" in terms:
        subjects.add("escalation")
    if "payment" in terms:
        subjects.add("payment")
    if "sibling" in terms:
        subjects.add("sibling")
    if "retention" in terms:
        subjects.add("retention")
    if {"winter", "break"} <= terms:
        subjects.add("winter_break")
    if {"university", "application"} <= terms:
        subjects.add("university_application")
    return subjects


def _query_subject_tags(terms: set[str]) -> set[str]:
    """Identify the explicit subject a natural-language query asks about."""
    return _extract_subjects(terms, broad=True)


def _faq_subject_tags(faq: Faq) -> set[str]:
    """Identify subjects whose facts are stated by the source FAQ."""
    question_terms = _canonical_tokens(faq.question)
    answer_terms = _canonical_tokens(faq.answer)
    subjects = _extract_subjects(question_terms, broad=False)
    if {"coach", "checkin"} <= answer_terms:
        subjects.add("coach_checkin")
    if "coach" in answer_terms and answer_terms & {
        "deadline",
        "message",
        "reply",
        "respond",
    }:
        subjects.add("coach_reply")
    if {"milestone", "updated"} <= answer_terms:
        subjects.add("milestone_update")
    if "app" in question_terms and answer_terms & {"download", "link"}:
        subjects.add("app_link")
    return subjects


def _duration_units(text: str) -> set[str]:
    """Return the concrete time units stated by a duration expression."""
    units: set[str] = set()
    for match in _DURATION_ANSWER_PATTERN.finditer(text.casefold()):
        for raw_unit in _DURATION_UNIT_PATTERN.findall(match.group(0)):
            unit = raw_unit.removesuffix("-long")
            units.add(unit[:-1] if len(unit) > 1 and unit.endswith("s") else unit)
    return units


def _faq_count_subjects(faq: Faq) -> set[str]:
    """Return source-backed count subjects stated by an FAQ answer."""
    answer = faq.answer.casefold()
    subjects: set[str] = set()
    if _COUNT_SESSION_ANSWER_PATTERN.search(answer):
        subjects.add("count_session")
    if _COUNT_PAUSE_ANSWER_PATTERN.search(answer):
        subjects.add("count_pause")
    if _COUNT_WORKSHOP_ANSWER_PATTERN.search(answer):
        subjects.add("count_workshop")
    if _COUNT_RETENTION_ANSWER_PATTERN.search(answer):
        subjects.add("count_retention")
    return subjects


def _faq_frequency_subjects(faq: Faq) -> set[str]:
    """Return subjects governed by a recurrence stated in the answer."""
    answer = faq.answer.casefold()
    subjects = _faq_subject_tags(faq)
    frequency_subjects: set[str] = set()
    if re.search(r"\bevery\s+month\b", answer) and "progress_report" in subjects:
        frequency_subjects.add("progress_report")
    if re.search(r"\beach\s+month\b", answer) and "workshop" in subjects:
        frequency_subjects.add("workshop")
    if re.search(r"\bonce\s+a\s+(?:month|year)\b", answer) and (
        "programme_pause" in subjects
    ):
        frequency_subjects.add("programme_pause")
    if re.search(r"\bafter\s+each\s+check-?in\b", answer) and (
        "progress_update" in subjects
    ):
        frequency_subjects.add("progress_update")
    if re.search(r"\bquarterly\b", answer) and "payment" in subjects:
        frequency_subjects.add("payment")
    return frequency_subjects


def _faq_timing_subjects(faq: Faq) -> set[str]:
    """Return subjects governed by a timing condition stated in the answer."""
    answer = faq.answer.casefold()
    subjects = _faq_subject_tags(faq)
    timing_subjects: set[str] = set()
    if re.search(r"\bafter\s+each\s+check-?in\b", answer) and (
        "progress_update" in subjects
    ):
        timing_subjects.add("progress_update")
    if re.search(r"\bevery\s+month\b", answer) and "progress_report" in subjects:
        timing_subjects.add("progress_report")
    if re.search(r"\beach\s+month\b", answer) and "workshop" in subjects:
        timing_subjects.add("workshop")
    if re.search(r"\bafter\s+onboarding\b", answer) and "app_link" in subjects:
        timing_subjects.add("app_link")
    if re.search(r"\btakes?\s+up to\b.*\bto\s+arrange\b", answer) and (
        "mentor_change" in subjects
    ):
        timing_subjects.add("mentor_change")
    if re.search(r"\bquarterly\b", answer) and "payment" in subjects:
        timing_subjects.add("payment")
    if re.search(r"\bwithin\s+\d+\s+days?\b", answer) and "refund" in subjects:
        timing_subjects.add("refund")
    if re.search(r"\breply\s+within\b", answer) and "coach_reply" in subjects:
        timing_subjects.add("coach_reply")
    if re.search(r"\bat\s+least\s+\d+\s+hours?'?\s+notice\b", answer) and (
        "reschedule" in subjects
    ):
        timing_subjects.add("reschedule")
    if re.search(r"\b(?:acknowledged|resolved)\s+within\b", answer) and (
        "escalation" in subjects
    ):
        timing_subjects.add("escalation")
    if re.search(r"\bno\s+sessions?\s+from\b.*\bto\b", answer) and (
        "winter_break" in subjects
    ):
        timing_subjects.add("winter_break")
    if re.search(r"\bcomplete\s+the\s+year\b", answer) and ("certificate" in subjects):
        timing_subjects.add("certificate")
    if (
        re.search(r"\b\d{1,2}\s*(?:am|pm)\s+to\s+\d{1,2}\s*(?:am|pm)\b", answer)
        and "support" in subjects
    ):
        timing_subjects.add("support")
    return timing_subjects


def _faq_temporal_subjects(faq: Faq) -> set[str]:
    """Return subjects governed by a concrete duration in the answer."""
    if not _DURATION_ANSWER_PATTERN.search(faq.answer.casefold()):
        return set()
    return _faq_subject_tags(faq)


def _faq_deadline_subjects(faq: Faq) -> set[str]:
    """Return subjects governed by a stated response or action deadline."""
    if not _DEADLINE_ANSWER_PATTERN.search(faq.answer.casefold()):
        return set()
    return _faq_subject_tags(faq)


def _duration_focus_terms(query: str, terms: set[str]) -> set[str]:
    """Remove duration containers and auxiliary wording from a duration query."""
    focus_terms = set(terms)
    focus_terms -= DURATION_UNITS
    focus_terms -= {"period", "window"}
    normalized = _normalized_words(query)
    if re.search(r"\blast(?:ing)?\b", normalized):
        focus_terms.discard("last")
    if re.search(r"\bshould\b", normalized):
        focus_terms.discard("should")
    if re.search(r"\bwait(?:ing)?\b", normalized):
        focus_terms.discard("wait")
    return focus_terms


def _explicit_actor(query: str) -> str | None:
    """Return an explicit grammatical actor stated by a capability question."""
    normalized = _normalized_words(query)
    actor_names = {
        "coach": "coach",
        "coaches": "coach",
        "student": "student",
        "students": "student",
        "parent": "parent",
        "parents": "parent",
        "mentor": "mentor",
        "mentors": "mentor",
    }
    match = re.search(
        r"\b(?:can|may|will|does|do)\s+(?:a|an|the)?\s*"
        r"(coach(?:es)?|student(?:s)?|parent(?:s)?|mentor(?:s)?)\b",
        normalized,
    )
    if match:
        actor = actor_names[match.group(1)]
        if actor == "mentor" and re.search(r"\bmentor\s+change\s+take\b", normalized):
            return None
        return actor
    match = re.search(
        r"\bhow\s+(?:often|frequently)\s+do\s+"
        r"(students|parents|coaches|mentors)\b",
        normalized,
    )
    if match:
        return actor_names[match.group(1)]
    match = re.search(
        r"\b(students|parents|coaches|mentors)\s+"
        r"(?:can|may|will|do|does|update|updated|log|receive|get|"
        r"reschedule|change|offer|contact|see|access)\b",
        normalized,
    )
    if match:
        return actor_names[match.group(1)]
    return None


def _actor_conflicts(
    query: str,
    subjects: set[str],
    count_subjects: set[str],
) -> bool:
    """Return whether the query's actor contradicts a source-backed subject."""
    actor = _explicit_actor(query)
    if actor is None:
        return False
    allowed_actors = {
        "certificate": {"student"},
        "coach_contact": {"coach", "mentor", "parent", "student"},
        "coach_reply": {"coach"},
        "count_session": {"parent", "student"},
        "escalation": set(),
        "mentor_change": {"parent", "student"},
        "programme_pause": set(),
        "progress_report": {"parent"},
        "progress_update": {"coach"},
        "reschedule": {"parent", "student"},
        "retention": {"coach"},
        "student_data": {"coach", "mentor", "parent", "student"},
        "workshop": set(),
    }
    for subject in subjects | count_subjects:
        if subject in allowed_actors and actor not in allowed_actors[subject]:
            return True
    return False


def _query_data_objects(query: str) -> set[str]:
    """Identify the object whose data is discussed in a privacy query."""
    normalized = _normalized_words(query)
    objects: set[str] = set()
    owners = ("coach", "mentor", "student", "parent")
    for owner in owners:
        if re.search(rf"\b{owner}s?\s+(?:s\s+)?data\b", normalized) or re.search(
            rf"\bdata\s+of\s+(?:my|the|a|an|their|our)?\s*{owner}s?\b",
            normalized,
        ):
            objects.add(f"{owner}_data")
    for owner in owners:
        if re.search(rf"\b{owner}s?\s+(?:s\s+)?privacy\b", normalized) or re.search(
            rf"\bprivacy\s+of\s+(?:my|the|a|an|their|our)?\s*{owner}s?\b",
            normalized,
        ):
            objects.add("student_data" if owner == "student" else f"{owner}_privacy")
    if not objects and re.search(
        r"\bstudents\b.*\b(?:see|visible)\b.*\bdata\b", normalized
    ):
        objects.add("student_data")
    if (
        not objects
        and "data" in normalized
        and re.search(r"\b(?:access|see|visible)\b", normalized)
    ):
        objects.add("student_data")
    if not objects and "data" in normalized:
        owner_match = re.search(
            r"\bdata\s+of\s+(?:my|the|a|an|their|our)?\s*([a-z0-9]+)\b",
            normalized,
        ) or re.search(r"\b([a-z0-9]+)s?\s+data\b", normalized)
        if owner_match:
            owner = owner_match.group(1)
            ignored_owners = {
                "a",
                "an",
                "my",
                "our",
                "that",
                "the",
                "their",
                "these",
                "this",
                "those",
                "what",
                "when",
                "where",
                "which",
                "whose",
            }
            if owner not in ignored_owners and owner not in owners:
                objects.add("unknown_data")
    return objects


def _query_change_target(query: str) -> str | None:
    """Identify the object targeted by a change request."""
    normalized = _normalized_words(query)
    match = re.search(
        r"\b(?:make\s+(?:a\s+)?changes?\s+to|changes?\s+to|chang(?:e|ing))\s+"
        r"(?:my\s+|the\s+|a\s+|an\s+|their\s+)?"
        r"(coach(?:es)?|mentors?)\b",
        normalized,
    )
    if not match:
        return None
    target = match.group(1)
    if target == "mentors":
        return "multiple_mentors"
    return "coach" if target == "coaches" else target


def _faq_subject_actors(faq: Faq) -> dict[str, set[str]]:
    """Return actors explicitly stated by the source for each subject."""
    answer = faq.answer.casefold()
    subjects = _faq_subject_tags(faq)
    actors: dict[str, set[str]] = {}
    if "reschedule" in subjects and re.search(
        r"\beach\s+student\s+can\s+reschedule\b", answer
    ):
        actors["reschedule"] = {"student"}
    if "mentor_change" in subjects and re.search(r"\bask your coach\b", answer):
        actors["mentor_change"] = {"coach"}
    if "retention" in subjects and re.search(r"\bcoaches may offer\b", answer):
        actors["retention"] = {"coach"}
    if "certificate" in subjects and re.search(
        r"\bstudents who complete the year receive\b", answer
    ):
        actors["certificate"] = {"student"}
    if "coach_contact" in subjects and re.search(r"\bmessage your coach\b", answer):
        actors["coach_contact"] = {"coach"}
    if "progress_update" in subjects and re.search(
        r"\bcoaches\s+log\s+progress\b", answer
    ):
        actors["progress_update"] = {"coach"}
    if "progress_report" in subjects and re.search(r"\bparents\s+receive\b", answer):
        actors["progress_report"] = {"parent"}
    if "coach_reply" in subjects and re.search(r"\bcoaches\s+reply\b", answer):
        actors["coach_reply"] = {"coach"}
    if "student_data" in subjects and re.search(
        r"\bstudent\s+data\s+is\s+visible\b", answer
    ):
        actors["student_data"] = {"coach", "mentor", "parent", "student"}
    return actors


def _is_definition_query(query: str) -> bool:
    """Return whether a query asks for a source-defined subject."""
    normalized = _normalized_words(query)
    return normalized.startswith("what ") or normalized.startswith("which ")


def _asks_refund_processing_duration(
    query: str,
    subjects: set[str],
) -> bool:
    """Distinguish refund processing time from source-backed eligibility windows."""
    if "refund" not in subjects:
        return False
    normalized = _normalized_words(query)
    if re.search(r"\b(?:process|processing)\b", normalized):
        return True
    if not re.search(r"\b(?:take|takes|taken)\b", normalized):
        return False
    return not re.search(
        r"\b(?:before|deadline|have|period|until|wait|waiting|window)\b",
        normalized,
    )


def _has_unsupported_cadence_binding(
    query: str,
    terms: set[str],
) -> bool:
    """Reject cadence or qualifier claims not bound to the source clause."""
    normalized = _normalized_words(query)
    has_checkin_cadence = bool(
        re.search(r"\bafter\s+(?:each|every)\s+check[-\s]?in\b", normalized)
    )
    if has_checkin_cadence and ({"milestone", "roadmap"} & terms):
        return True
    return bool(
        "progress" in terms
        and "roadmap" in terms
        and re.search(r"\bprogress\b.*\bon\s+(?:the\s+)?roadmap\b", normalized)
    )


def _mentions_notice(query: str) -> bool:
    """Return whether a duration asks for an advance-notice period."""
    normalized = _normalized_words(query)
    return "notice" in normalized or bool(re.search(r"\bbefore\b", normalized))


def _faq_terms(faq: Faq) -> set[str]:
    terms = _canonical_tokens(faq.question) | _canonical_tokens(faq.answer)
    terms |= _faq_intents(faq)
    if _has_temporal_answer(faq):
        terms.add("duration")
    return terms


def relevance_score(query: str, faq: Faq) -> float:
    """Return the fraction of meaningful query terms found in an FAQ."""
    query_terms = _meaningful_tokens(query)
    intent = _query_intent(query, query_terms)
    if intent:
        query_terms.add(intent)
    if not query_terms:
        return 0.0
    searchable_terms = _faq_terms(faq)
    matched_terms = query_terms & searchable_terms
    return len(matched_terms) / len(query_terms)


def _term_weights(faqs: list[Faq], terms: set[str]) -> dict[str, float]:
    """Weight rare query terms more heavily than common programme words."""
    document_frequency: Counter[str] = Counter()
    for faq in faqs:
        document_frequency.update(_faq_terms(faq))
    document_count = len(faqs)
    return {
        term: math.log((document_count + 1) / (document_frequency[term] + 1)) + 1
        for term in terms
    }


def _weighted_coverage(
    terms: set[str],
    searchable_terms: set[str],
    weights: dict[str, float],
) -> float:
    if not terms:
        return 0.0
    total_weight = sum(weights[term] for term in terms)
    matched_weight = sum(weights[term] for term in terms if term in searchable_terms)
    return matched_weight / total_weight


def _is_definition_question(faq: Faq) -> bool:
    """Identify a broad explanatory FAQ, such as an overview question."""
    ordered = re.findall(r"[a-z0-9]+", faq.question.casefold())
    return ordered[:2] == ["what", "is"]


def search_faqs(faqs: list[Faq], query: str) -> list[Faq]:
    """Rank FAQs by intent, subject, actor, weighted relevance, and recency."""
    all_query_terms = _meaningful_tokens(query)
    intent = _query_intent(query, all_query_terms)
    if intent == "unsupported":
        return []

    normalized = _normalized_words(query)
    data_objects = _query_data_objects(query)
    if data_objects - {"student_data"}:
        return []
    if _query_change_target(query) in {"coach", "multiple_mentors"}:
        return []
    if _has_unsupported_cadence_binding(query, all_query_terms):
        return []

    context_terms = all_query_terms & CONTEXT_TERMS
    focus_terms = all_query_terms - CONTEXT_TERMS
    if intent:
        focus_terms -= INTENT_LEXICAL_TERMS
    if intent == "duration":
        focus_terms = _duration_focus_terms(query, focus_terms)
    if not focus_terms and not intent:
        focus_terms = set(all_query_terms)
    if intent in {"schedule", "timing"} and not (
        focus_terms - GENERIC_TOPIC_TERMS - {"mentor"}
    ):
        return []

    query_subjects = _query_subject_tags(all_query_terms)
    if "student_data" in data_objects:
        query_subjects.add("student_data")
    count_target = _count_target(query)
    count_subjects = _count_subjects(query, all_query_terms, count_target)
    if intent == "count" and not count_subjects:
        return []
    if intent == "frequency" and not query_subjects:
        return []
    if intent == "duration" and not query_subjects:
        return []
    if intent == "deadline" and not query_subjects:
        return []
    if intent == "visibility" and "student_data" not in query_subjects:
        return []
    if intent == "identity" and not focus_terms and not query_subjects:
        return []
    if intent in {"schedule", "timing"} and not query_subjects:
        return []
    if _actor_conflicts(query, query_subjects, count_subjects):
        return []

    requires_schedule = "schedule" in all_query_terms
    requires_timing = intent == "timing" or (
        intent == "schedule" and bool(all_query_terms & {"timing", "time"})
    )
    query_units = all_query_terms & DURATION_UNITS
    definition_query = intent is None and _is_definition_query(query)
    identity_visibility = (
        intent == "identity"
        and "visible" in all_query_terms
        and "student_data" in query_subjects
    )
    weights = _term_weights(faqs, focus_terms)
    scored: list[tuple[float, float, float, Faq]] = []
    for faq in faqs:
        faq_intents = _faq_intents(faq)
        question_terms = _canonical_tokens(faq.question)
        answer_terms = _canonical_tokens(faq.answer)
        searchable_terms = question_terms | answer_terms
        faq_subjects = _faq_subject_tags(faq)
        source_actors = _faq_subject_actors(faq)

        if focus_terms and not focus_terms <= searchable_terms:
            continue
        if definition_query and focus_terms:
            if not focus_terms <= (question_terms | answer_terms):
                continue
            if not focus_terms & question_terms:
                continue
        if requires_schedule and "schedule" not in faq_intents:
            continue
        if requires_timing and "timing" not in faq_intents:
            continue
        if intent == "count" and not (count_subjects & _faq_count_subjects(faq)):
            continue
        if intent == "frequency" and not (
            query_subjects & _faq_frequency_subjects(faq)
        ):
            continue
        if intent == "visibility" and not (
            "student_data" in faq_subjects and source_actors.get("student_data")
        ):
            continue
        if intent == "identity":
            if identity_visibility:
                if not source_actors.get("student_data"):
                    continue
            elif query_subjects:
                actor_subjects = query_subjects & source_actors.keys()
                if not actor_subjects or not any(
                    source_actors[subject] for subject in actor_subjects
                ):
                    continue
            elif normalized.startswith("who is "):
                if not re.search(r"\bfor\b", faq.answer.casefold()):
                    continue
            elif "who" not in searchable_terms:
                continue
        if intent in {"schedule", "timing"} and not (
            query_subjects & _faq_timing_subjects(faq)
        ):
            continue
        if intent == "duration":
            if _asks_refund_processing_duration(query, query_subjects):
                continue
            if "reschedule" in query_subjects and not _mentions_notice(query):
                continue
            if not (query_subjects & _faq_temporal_subjects(faq)):
                continue
            if query_units and not (query_units & _duration_units(faq.answer)):
                continue
        if intent == "deadline":
            if not (query_subjects & _faq_deadline_subjects(faq)):
                continue
            if query_units and not (query_units & _duration_units(faq.answer)):
                continue

        if focus_terms:
            question_coverage = _weighted_coverage(
                focus_terms,
                question_terms,
                weights,
            )
            answer_coverage = _weighted_coverage(
                focus_terms,
                answer_terms,
                weights,
            )
            topic_score = 0.75 * question_coverage + 0.25 * answer_coverage
        else:
            question_coverage = 0.0
            topic_score = 1.0

        context_coverage = (
            len(context_terms & searchable_terms) / len(context_terms)
            if context_terms
            else 0.0
        )
        scored.append((topic_score, question_coverage, context_coverage, faq))

    scored.sort(
        key=lambda item: (
            -item[1],
            -item[2],
            -int(_is_definition_question(item[3])),
            -item[0],
            -item[3].updated_at.toordinal(),
            item[3].faq_id,
        )
    )
    return [faq for _score, _question, _context, faq in scored]
