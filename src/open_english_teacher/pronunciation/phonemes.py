"""Symbol conversion between Britfone and the eSpeak phonemes of the wav2vec2 model.

Both sides are mapped to one British IPA notation before they are compared.
"""

STRESS_AND_TONE = "ˈˌˑ.0123456789"
# Joins the sound the model chose and a close second one: "ɑ|ɒ".
SECOND_CHOICE = "|"
VOWELS = set("aeiouyæɐɑɒɔəɚɛɜɪɨʉʊʌᵻɯøœ")

# One model or dictionary symbol -> the phonemes it stands for.
SYMBOLS: dict[str, tuple[str, ...]] = {
    "g": ("ɡ",),
    "e": ("ɛ",),
    "r": ("ɹ",),
    "ɾ": ("ɹ",),
    "ɻ": ("ɹ",),
    "r̩": ("ə", "ɹ"),
    "ɫ": ("l",),
    "a": ("æ",),
    "i": ("iː",),
    "u": ("uː",),
    "ɑ": ("ɑː",),
    "ɜ": ("ɜː",),
    "ɔ": ("ɒ",),
    "oː": ("ɔː",),
    "eə": ("ɛə",),
    "iə": ("ɪə",),
    "oʊ": ("əʊ",),
    "ɚ": ("ə",),
    "əl": ("ə", "l"),
    "l̩": ("ə", "l"),
    "n̩": ("ə", "n"),
    "aɪə": ("aɪ", "ə"),
    "aɪɚ": ("aɪ", "ə"),
    "ɑːɹ": ("ɑː", "ɹ"),
    "ɔːɹ": ("ɔː", "ɹ"),
    "oːɹ": ("ɔː", "ɹ"),
    "ɛɹ": ("ɛə", "ɹ"),
    "ɪɹ": ("ɪə", "ɹ"),
    "ʊɹ": ("ʊə", "ɹ"),
}

# Britfone writes the STRUT vowel as ɐ; eSpeak writes it ʌ and uses ɐ for a weak "a".
DICTIONARY_SYMBOLS: dict[str, tuple[str, ...]] = {"ɐ": ("ʌ",)}

# Weak vowels the model emits that may stand for either of two British phonemes.
HEARD_EQUIVALENTS: dict[str, frozenset[str]] = {
    "ɐ": frozenset({"ə", "ʌ"}),
    "ᵻ": frozenset({"ɪ", "ə"}),
    # The weak form of "a" or "of" often comes out as ʌ. Not the other way round.
    "ʌ": frozenset({"ə"}),
}


def _clean(symbol: str) -> str:
    cleaned = "".join(char for char in symbol if char not in STRESS_AND_TONE)
    # Length on a consonant (an Italian double consonant) is not a different phoneme.
    if len(cleaned) == 2 and cleaned[1] == "ː" and cleaned[0] not in VOWELS:
        return cleaned[0]
    return cleaned


def from_dictionary(symbols: list[str]) -> list[str]:
    """Convert Britfone symbols to the comparison notation."""
    return [
        phoneme
        for symbol in symbols
        for phoneme in DICTIONARY_SYMBOLS.get(_clean(symbol)) or from_model(symbol)
    ]


def from_model(symbol: str) -> tuple[str, ...]:
    """Convert one model symbol to zero or more phonemes in the comparison notation."""
    first, _, second = symbol.partition(SECOND_CHOICE)
    cleaned = _clean(first)
    phonemes = SYMBOLS.get(cleaned, (cleaned,) if cleaned else ())
    if second and len(phonemes) == 1:
        return (f"{phonemes[0]}{SECOND_CHOICE}{second}",)
    return phonemes


def matches(expected: str, heard: str) -> bool:
    """Return whether a heard phoneme counts as the expected one."""
    return any(
        expected == choice or expected in HEARD_EQUIVALENTS.get(choice, frozenset())
        for choice in heard.split(SECOND_CHOICE)
    )
