"""PII redaction filter for application logs."""

from __future__ import annotations

import logging
import re

_STANDALONE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "<SSN_REDACTED>"),
    (
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "<EMAIL_REDACTED>",
    ),
    (
        re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b"),
        "<PHONE_REDACTED>",
    ),
)

_VALUE_LOOKAHEAD = r"(?=[A-Za-z0-9_-]*\d)"
_VALUE_BODY = r"[A-Za-z0-9_-]{6,}"

_KEY_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(rf"(\bcustomer\s+){_VALUE_LOOKAHEAD}({_VALUE_BODY})"),
    re.compile(rf"(\b(?:customer|aeroplan)_id[:=\s]+){_VALUE_LOOKAHEAD}({_VALUE_BODY})"),
    re.compile(r'("(?:customer|aeroplan)[_]?[Ii]d"\s*:\s*")([^"]+)(")'),
)

_CUSTOMER_REDACTION = "<CUSTOMER_ID_REDACTED>"


def _replace_keyed(match: re.Match[str]) -> str:
    """Replace only the sensitive value and keep the surrounding key text."""
    groups = match.groups()
    if len(groups) == 2:
        return f"{groups[0]}{_CUSTOMER_REDACTION}"
    if len(groups) == 3:
        return f"{groups[0]}{_CUSTOMER_REDACTION}{groups[2]}"
    return match.group(0)


def _redact(text: str) -> str:
    """Apply all redaction patterns in sequence."""
    for pattern, replacement in _STANDALONE_PATTERNS:
        text = pattern.sub(replacement, text)
    for pattern in _KEY_PATTERNS:
        text = pattern.sub(_replace_keyed, text)
    return text


class PiiRedactionFilter(logging.Filter):
    """Mutate ``LogRecord`` instances to remove PII before formatting."""

    def filter(self, record: logging.LogRecord) -> bool:  # noqa: A003
        try:
            original = record.getMessage()
        except Exception:
            return True

        if not isinstance(original, str) or not original:
            return True

        redacted = _redact(original)
        if redacted != original:
            record.msg = redacted
            record.args = None
        return True
