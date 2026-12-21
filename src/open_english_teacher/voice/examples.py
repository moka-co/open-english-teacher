"""Extraction and sanitization of structured `Examples: [...]` metadata from tutor replies."""

from __future__ import annotations

import json
import re

from open_english_teacher.voice.tts import MAX_PRONUNCIATION_TEXT_LENGTH

MAX_PRONUNCIATION_EXAMPLES = 5
_EXAMPLES_LINE = re.compile(r"^\s*(?:\*\*)?Examples(?:\*\*)?:(?:\*\*)?\s*(.*)$")


def split_examples(reply: str) -> tuple[str, list[str]]:
    """Strip a trailing `Examples: [...]` JSON line from a tutor reply and sanitize its items."""
    stripped = reply.rstrip()
    if not stripped:
        return reply, []

    head, _, last_line = stripped.rpartition("\n")
    candidate_line = last_line.strip()
    if len(candidate_line) >= 2 and candidate_line.startswith("`") and candidate_line.endswith("`"):
        candidate_line = candidate_line[1:-1].strip()
    match = _EXAMPLES_LINE.match(candidate_line)
    if not match:
        return reply, []

    cleaned_reply = head.rstrip()
    if not cleaned_reply:
        return reply, []

    raw_payload = match.group(1).strip()
    try:
        parsed = json.loads(raw_payload)
    except ValueError:
        return cleaned_reply, []

    if not isinstance(parsed, list):
        return cleaned_reply, []

    examples: list[str] = []
    seen: set[str] = set()
    for item in parsed:
        if not isinstance(item, str):
            continue
        cleaned = " ".join(item.strip().split())
        if not cleaned or len(cleaned) > MAX_PRONUNCIATION_TEXT_LENGTH:
            continue
        if "/" in cleaned or not any(ch.isalpha() for ch in cleaned):
            continue
        key = cleaned.lower()
        if key in seen:
            continue
        seen.add(key)
        examples.append(cleaned)
        if len(examples) >= MAX_PRONUNCIATION_EXAMPLES:
            break

    return cleaned_reply, examples
