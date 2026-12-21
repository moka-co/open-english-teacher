"""Transcription of the intended words by the multimodal model."""

from typing import Protocol

from langchain_core.language_models.chat_models import BaseChatModel

from open_english_teacher.llm import create_openrouter_chat_model
from open_english_teacher.prompts import load_prompt
from open_english_teacher.voice.messages import build_audio_human_message


class Transcriber(Protocol):
    def transcribe(self, wav_bytes: bytes, *, tutor_message: str | None) -> str:
        """Return the English words the student meant to say, or "" if there are none."""
        ...


class LLMTranscriber:
    """Transcribes the intended words, which the phonemes are then compared against."""

    def __init__(self, model: BaseChatModel | None = None) -> None:
        self._model = model

    def transcribe(self, wav_bytes: bytes, *, tutor_message: str | None) -> str:
        if self._model is None:
            self._model = create_openrouter_chat_model(temperature=0)
        prompt = load_prompt("transcribe_intended", tutor_message=tutor_message or "(none)")
        message = build_audio_human_message(wav_bytes, prompt_text=prompt)
        sentence = str(self._model.invoke([message]).text).strip().strip('"').strip()
        return "" if sentence == "NONE" else sentence
