"""The two text steps done by the multimodal model: transcription and splitting by word."""

import logging
from typing import Protocol

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage

from open_english_teacher.llm import create_openrouter_chat_model
from open_english_teacher.prompts import load_prompt
from open_english_teacher.voice.messages import build_audio_human_message

logger = logging.getLogger(__name__)


class Transcriber(Protocol):
    def transcribe(self, wav_bytes: bytes, *, tutor_message: str | None) -> str:
        """Return the English words the student meant to say, or "" if there are none."""
        ...


class _LLMStep:
    def __init__(self, model: BaseChatModel | None = None) -> None:
        self._model = model

    def _ask(self, message: HumanMessage) -> str:
        if self._model is None:
            self._model = create_openrouter_chat_model(temperature=0)
        return str(self._model.invoke([message]).text).strip()


class LLMTranscriber(_LLMStep):
    """Transcribes the intended words, which the phonemes are then compared against."""

    def transcribe(self, wav_bytes: bytes, *, tutor_message: str | None) -> str:
        prompt = load_prompt("transcribe_intended", tutor_message=tutor_message or "(none)")
        reply = self._ask(build_audio_human_message(wav_bytes, prompt_text=prompt))
        sentence = reply.strip('"').strip()
        return "" if sentence == "NONE" else sentence


class LLMWordSplitter(_LLMStep):
    """Splits the sentence's phoneme string by word. The caller checks nothing was changed."""

    def __call__(self, words: list[str], heard: list[str]) -> list[list[str]] | None:
        prompt = load_prompt("split_phonemes", words=" ".join(words), phonemes=" ".join(heard))
        try:
            reply = self._ask(HumanMessage(content=prompt))
        except Exception as exc:
            logger.warning("Word splitting failed, aligning locally instead: %s", exc)
            return None
        return [part.split() for part in reply.split("|")]
