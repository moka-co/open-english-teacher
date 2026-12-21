"""Run the pronunciation check on one recording and describe the result to the tutor."""

import logging
from collections.abc import Callable
from pathlib import Path

from open_english_teacher.pronunciation.dictionary import DICTIONARY_PATH, BritfoneDictionary
from open_english_teacher.pronunciation.llm_steps import (
    LLMTranscriber,
    LLMWordSplitter,
    Transcriber,
)
from open_english_teacher.pronunciation.models import PronunciationReport, WordScore
from open_english_teacher.pronunciation.recognizer import (
    PhonemeRecognizer,
    Wav2Vec2PhonemeRecognizer,
)
from open_english_teacher.pronunciation.scoring import (
    DEFAULT_WRONG_WORD_THRESHOLD,
    Splitter,
    score_sentence,
)

logger = logging.getLogger(__name__)


class PronunciationChecker:
    """(raw audio) -> per-word scores."""

    def __init__(
        self,
        *,
        recognizer: PhonemeRecognizer,
        transcriber: Transcriber,
        load_dictionary: Callable[[], BritfoneDictionary],
        splitter: Splitter | None = None,
        threshold: float = DEFAULT_WRONG_WORD_THRESHOLD,
    ) -> None:
        self.recognizer = recognizer
        self.transcriber = transcriber
        self.splitter = splitter
        self.threshold = threshold
        self._load_dictionary = load_dictionary
        self._dictionary: BritfoneDictionary | None = None

    def check(self, wav_bytes: bytes, *, tutor_message: str | None) -> PronunciationReport:
        """Score a recording. Failures are logged and reported as `unavailable`."""
        try:
            # Local steps first, so a missing model or dictionary costs no LLM call.
            if self._dictionary is None:
                self._dictionary = self._load_dictionary()
            heard = self.recognizer.recognise(wav_bytes)
            sentence = self.transcriber.transcribe(wav_bytes, tutor_message=tutor_message)
            words = score_sentence(
                sentence,
                heard,
                self._dictionary,
                splitter=self.splitter,
                threshold=self.threshold,
            )
        except Exception as exc:
            logger.warning("Pronunciation check unavailable: %s", exc)
            return PronunciationReport(status="unavailable")
        if not words:
            return PronunciationReport(status="no_english")
        return PronunciationReport(status="checked", sentence=sentence, words=words)


def _verdict(score: WordScore) -> str:
    if score.error is None:
        return f"- {score.word}: NOT CHECKED (not in the dictionary)"
    if score.wrong:
        heard = f"heard /{score.heard}/" if score.heard else "not heard"
        return f"- {score.word}: MISPRONOUNCED (expected /{score.expected}/, {heard})"
    return f"- {score.word}: OK"


def format_report(report: PronunciationReport) -> str:
    """Describe the result in the text sent to the tutor with the student's audio."""
    if report.status == "checked":
        header = f'Pronunciation check by the phonetic model, scored as: "{report.sentence}"'
        return "\n".join([header, *(_verdict(score) for score in report.words)])
    reason = (
        "not available for this recording"
        if report.status == "unavailable"
        else "no English speech to score"
    )
    return f"Pronunciation check: {reason}. Do not judge or praise the student's pronunciation."


def build_default_checker(data_dir: Path | str = Path("data")) -> PronunciationChecker:
    """The real check. Nothing is loaded or called until the first recording."""
    return PronunciationChecker(
        recognizer=Wav2Vec2PhonemeRecognizer(),
        transcriber=LLMTranscriber(),
        splitter=LLMWordSplitter(),
        load_dictionary=lambda: BritfoneDictionary.from_file(Path(data_dir) / DICTIONARY_PATH),
    )
