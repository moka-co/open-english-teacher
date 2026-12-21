"""British pronunciations from the Britfone dictionary (MIT, downloaded, not committed)."""

import re
from pathlib import Path

from open_english_teacher.pronunciation.phonemes import from_dictionary

DICTIONARY_PATH = Path("dictionary") / "britfone.main.3.0.1.csv"


class BritfoneDictionary:
    """Maps a lowercase word to its British pronunciation variants."""

    def __init__(self, entries: dict[str, list[list[str]]]) -> None:
        self._entries = entries

    @classmethod
    def from_file(cls, path: Path) -> "BritfoneDictionary":
        """Load `WORD(n), p h o n e m e s` lines."""
        entries: dict[str, list[list[str]]] = {}
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            head, separator, pronunciation = line.partition(",")
            if not separator:
                continue
            word = re.sub(r"\(\d+\)$", "", head.strip()).lower()
            phonemes = from_dictionary(pronunciation.split())
            if word and phonemes:
                entries.setdefault(word, []).append(phonemes)
        return cls(entries)

    def lookup(self, word: str) -> list[list[str]]:
        """Return the pronunciation variants of a word, or an empty list if unknown."""
        return self._entries.get(word.lower(), [])
