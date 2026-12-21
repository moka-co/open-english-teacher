"""Extraction and sanitization of structured `Examples: [...]` metadata from tutor replies."""

from __future__ import annotations

import json
import re

from open_english_teacher.voice.tts import MAX_PRONUNCIATION_TEXT_LENGTH

MAX_PRONUNCIATION_EXAMPLES = 5
_EXAMPLES_LINE = re.compile(r"^\s*(?:\*\*)?Examples(?:\*\*)?:(?:\*\*)?\s*(.*)$")


def split_examples(reply: str) -> tuple[str, list[str]]:
    """Strip a trailing `Examples: [...]` JSON line from a tutor reply and sanitize its items."""
    head, _, last_line = reply.rstrip().rpartition("\n")
    candidate_line = last_line.strip()
    if len(candidate_line) >= 2 and candidate_line.startswith("`") and candidate_line.endswith("`"):
        candidate_line = candidate_line[1:-1].strip()
    match = _EXAMPLES_LINE.match(candidate_line)
    cleaned_reply = head.rstrip()
    if not match or not cleaned_reply:
        return reply, []

    try:
        parsed = json.loads(match.group(1))
    except ValueError:
        return cleaned_reply, []
    if not isinstance(parsed, list):
        return cleaned_reply, []

    examples: dict[str, str] = {}
    for item in parsed:
        cleaned = " ".join(item.split()) if isinstance(item, str) else ""
        if len(cleaned) > MAX_PRONUNCIATION_TEXT_LENGTH or "/" in cleaned:
            continue
        if any(ch.isalpha() for ch in cleaned):
            examples.setdefault(cleaned.lower(), cleaned)
    return cleaned_reply, list(examples.values())[:MAX_PRONUNCIATION_EXAMPLES]
