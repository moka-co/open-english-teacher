"""Run the pronunciation check on one recording and describe the result to the tutor."""

import logging
import threading
from collections.abc import Callable
from pathlib import Path

from open_english_teacher.config import DEFAULT_WRONG_WORD_THRESHOLD
from open_english_teacher.pronunciation.blocks import group_wrong_words
from open_english_teacher.pronunciation.dictionary import DICTIONARY_PATH, BritfoneDictionary
from open_english_teacher.pronunciation.llm_steps import LLMTranscriber, Transcriber
from open_english_teacher.pronunciation.models import PronunciationReport, WordScore
from open_english_teacher.pronunciation.reading import is_possible_transcript, use_sentence_words
from open_english_teacher.pronunciation.recognizer import (
    PhonemeRecognizer,
    Wav2Vec2PhonemeRecognizer,
)
from open_english_teacher.pronunciation.scoring import score_sentence

logger = logging.getLogger(__name__)


class PronunciationChecker:
    """(raw audio) -> per-word scores."""

    def __init__(
        self,
        *,
        recognizer: PhonemeRecognizer,
        transcriber: Transcriber,
        load_dictionary: Callable[[], BritfoneDictionary],
        threshold: float = DEFAULT_WRONG_WORD_THRESHOLD,
    ) -> None:
        self.recognizer = recognizer
        self.transcriber = transcriber
        self.threshold = threshold
        self._load_dictionary = load_dictionary
        self._dictionary: BritfoneDictionary | None = None
        self._lock = threading.Lock()

    def _get_dictionary(self) -> BritfoneDictionary:
        with self._lock:
            if self._dictionary is None:
                self._dictionary = self._load_dictionary()
            return self._dictionary

    def warmup(self) -> None:
        """Pre-load Britfone dictionary and phonetic model if supported."""
        self._get_dictionary()
        warmup_recognizer = getattr(self.recognizer, "warmup", None)
        if callable(warmup_recognizer):
            warmup_recognizer()

    def check(
        self, wav_bytes: bytes, *, tutor_message: str | None, sentence: str | None = None
    ) -> PronunciationReport:
        """Score a recording. Failures are logged and reported as `unavailable`.

        `sentence` is the one the student was asked to read, if any.
        """
        try:
            # Local steps first, so a missing model or dictionary costs no LLM call.
            dictionary = self._get_dictionary()
            heard = self.recognizer.recognise(wav_bytes)
            spoken = self.transcriber.transcribe(wav_bytes, tutor_message=tutor_message)
            if not is_possible_transcript(spoken, heard):
                raise ValueError("the transcript has more words than the sounds that were heard")
            if sentence is not None:
                spoken = use_sentence_words(spoken, sentence)
            words = score_sentence(spoken, heard, dictionary, threshold=self.threshold)
        except Exception as exc:
            logger.warning("Pronunciation check unavailable: %s", exc)
            return PronunciationReport(status="unavailable")
        if not words:
            return PronunciationReport(status="no_english")
        return PronunciationReport(status="checked", sentence=spoken, words=words)


def _verdict(score: WordScore, *, deferred: bool = False) -> str:
    if score.error is None:
        return f"- {score.word}: NOT CHECKED (not in the dictionary)"
    if score.wrong:
        if deferred:
            return f"- {score.word}: DEFERRED (later block — do not mention or praise yet)"
        heard = f"heard /{score.heard}/" if score.heard else "not heard"
        return f"- {score.word}: MISPRONOUNCED (expected /{score.expected}/, {heard})"
    return f"- {score.word}: OK"


def format_report(report: PronunciationReport, *, practice_note: str | None = None) -> str:
    """Describe the result in the text sent to the tutor with the student's audio."""
    if report.status == "checked":
        blocks = group_wrong_words(report.words)
        active_wrong = set(blocks[0].wrong_indices) if blocks else set()
        lines = [f'Pronunciation check by the phonetic model, scored as: "{report.sentence}"']
        if blocks:
            lines.append(f'Active correction block (1 of {len(blocks)}): "{blocks[0].text}"')
        for index, score in enumerate(report.words):
            lines.append(_verdict(score, deferred=score.wrong and index not in active_wrong))
        if practice_note:
            lines.extend(["", practice_note])
        return "\n".join(lines)
    reason = (
        "not available for this recording"
        if report.status == "unavailable"
        else "no English speech to score"
    )
    base = f"Pronunciation check: {reason}. Do not judge or praise the student's pronunciation."
    if practice_note:
        return f"{base}\n\n{practice_note}"
    return base


def build_default_checker(
    data_dir: Path | str = Path("data"),
    *,
    threshold: float = DEFAULT_WRONG_WORD_THRESHOLD,
) -> PronunciationChecker:
    """The real check. Nothing is loaded or called until the first recording."""
    return PronunciationChecker(
        recognizer=Wav2Vec2PhonemeRecognizer(),
        transcriber=LLMTranscriber(),
        load_dictionary=lambda: BritfoneDictionary.from_file(Path(data_dir) / DICTIONARY_PATH),
        threshold=threshold,
    )
