"""Fake phonetic models and a tiny dictionary. No real model is ever called."""

from pathlib import Path

from open_english_teacher.pronunciation import BritfoneDictionary

# A few lines in the Britfone format, written for the tests.
DICTIONARY_LINES = """\
THE(1), ð ə
THE(2), ð iː
A(1), ə
A(2), ˈeɪ
OF(1), ə v
OF(2), ˈɒ v
SHIP, ʃ ˈɪ p
IS, ˈɪ z
BIG, b ˈɪ g
CAR, k ˈɑː
CHOP, tʃ ˈɒ p
CUP, k ˈɐ p
RED, ɹ ˈɛ d
OUR, ˈaʊ ə
NEW, n j ˈuː
THINK, θ ˈɪ ŋ k
"""


def make_dictionary(directory: Path) -> BritfoneDictionary:
    path = directory / "britfone.csv"
    path.write_text(DICTIONARY_LINES, encoding="utf-8")
    return BritfoneDictionary.from_file(path)


class FakeRecognizer:
    """Returns a fixed space-separated phoneme string for any audio."""

    def __init__(self, phonemes: str, error: Exception | None = None) -> None:
        self.phonemes = phonemes
        self.error = error
        self.calls: list[bytes] = []

    def recognise(self, wav_bytes: bytes) -> list[str]:
        self.calls.append(wav_bytes)
        if self.error is not None:
            raise self.error
        return self.phonemes.split()


class FakeTranscriber:
    def __init__(self, sentence: str) -> None:
        self.sentence = sentence
        self.contexts: list[str | None] = []

    def transcribe(self, wav_bytes: bytes, *, tutor_message: str | None) -> str:
        self.contexts.append(tutor_message)
        return self.sentence
