"""Phonetic pronunciation check: recognised phonemes against British dictionary phonemes."""

from open_english_teacher.pronunciation.blocks import CorrectionBlock, group_wrong_words
from open_english_teacher.pronunciation.checker import (
    PronunciationChecker,
    build_default_checker,
    format_report,
)
from open_english_teacher.pronunciation.dictionary import BritfoneDictionary
from open_english_teacher.pronunciation.llm_steps import LLMTranscriber
from open_english_teacher.pronunciation.models import PronunciationReport, WordScore
from open_english_teacher.pronunciation.scoring import score_sentence, use_spoken_examples

__all__ = [
    "BritfoneDictionary",
    "CorrectionBlock",
    "LLMTranscriber",
    "PronunciationChecker",
    "PronunciationReport",
    "WordScore",
    "build_default_checker",
    "format_report",
    "group_wrong_words",
    "score_sentence",
    "use_spoken_examples",
]
