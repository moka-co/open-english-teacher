"""Per-word pronunciation error: wrong phonemes / phonemes of the dictionary word."""

import re
from collections.abc import Callable

from open_english_teacher.pronunciation.dictionary import BritfoneDictionary
from open_english_teacher.pronunciation.models import WordScore
from open_english_teacher.pronunciation.phonemes import VOWELS, from_model, matches

# Provisional (no evaluation dataset yet): a word is wrong if its error is above this.
DEFAULT_WRONG_WORD_THRESHOLD = 0.25

# Returns the heard symbols of each word, or None if it cannot split them.
Splitter = Callable[[list[str], list[str]], list[list[str]] | None]

WORD_PATTERN = re.compile(r"[^\W_]+(?:'[^\W_]+)*")

# A phoneme that matches anything, standing in for a word the dictionary does not have.
_ANY = None


def split_words(sentence: str) -> list[str]:
    """Return the lowercase words of a sentence."""
    return WORD_PATTERN.findall(sentence.replace("’", "'").lower())


def _variants(words: list[str], dictionary: BritfoneDictionary) -> list[list[list[str | None]]]:
    """Accepted pronunciations of each word in this sentence."""
    looked_up = [dictionary.lookup(word) for word in words]
    result: list[list[list[str | None]]] = []
    for index, word in enumerate(words):
        variants: list[list[str | None]] = [list(variant) for variant in looked_up[index]]
        following = looked_up[index + 1] if index + 1 < len(words) else []
        # Linking r: "car is" is said with an r that "car" alone does not have.
        if word.endswith(("r", "re")) and any(entry[0][0] in VOWELS for entry in following):
            variants += [[*variant, "ɹ"] for variant in variants if variant[-1] != "ɹ"]
        result.append(variants or [[_ANY] * len(word)])
    return result


def _align(variants: list[list[list[str | None]]], heard: list[str]) -> list[tuple[int, int]]:
    """Split `heard` between the words so that the total number of errors is smallest.

    Returns the `(start, end)` of each word.
    """
    # A cell is (cost, -start of the current word): on a tie, the word starts as late as
    # possible, so an extra sound goes to the word before it.
    row: list[int] = list(range(len(heard) + 1))
    trace: list[list[int]] = []
    for word_variants in variants:
        best: list[tuple[int, int]] = []
        for variant in word_variants:
            column = [(cost, -start) for start, cost in enumerate(row)]
            for phoneme in variant:
                skip = 0 if phoneme is _ANY else 1
                current = [(column[0][0] + skip, column[0][1])]
                for j, symbol in enumerate(heard, start=1):
                    differs = 0 if phoneme is _ANY or matches(phoneme, symbol) else 1
                    current.append(
                        min(
                            (column[j - 1][0] + differs, column[j - 1][1]),
                            (column[j][0] + skip, column[j][1]),
                            (current[j - 1][0] + 1, current[j - 1][1]),
                        )
                    )
                column = current
            best = [min(pair) for pair in zip(best, column, strict=True)] if best else column
        row = [cost for cost, _ in best]
        trace.append([-negative_start for _, negative_start in best])

    spans: list[tuple[int, int]] = []
    end = len(heard)
    for starts in reversed(trace):
        spans.append((starts[end], end))
        end = starts[end]
    return spans[::-1]


def _distance(expected: list[str], heard: list[str]) -> int:
    """Edit distance between the expected and the heard phonemes of one word."""
    previous = list(range(len(heard) + 1))
    for i, phoneme in enumerate(expected, start=1):
        current = [i]
        for j, symbol in enumerate(heard, start=1):
            differs = 0 if matches(phoneme, symbol) else 1
            current.append(min(previous[j - 1] + differs, previous[j] + 1, current[j - 1] + 1))
        previous = current
    return previous[-1]


def _is_faithful(segments: list[list[str]], word_count: int, heard: list[str]) -> bool:
    """A split is usable only if it has one part per word and changes no symbol."""
    return len(segments) == word_count and [s for part in segments for s in part] == heard


def _align_segments(variants: list[list[list[str | None]]], heard: list[str]) -> list[list[str]]:
    """Split the model's symbols by word without a splitter."""
    # Align on converted phonemes, remembering which model symbol each one came from.
    converted = [(phoneme, i) for i, symbol in enumerate(heard) for phoneme in from_model(symbol)]
    spans = _align(variants, [phoneme for phoneme, _ in converted])
    segments: list[list[str]] = []
    taken = 0
    for _, end in spans:
        # A symbol that stands for two phonemes belongs to the first word that uses it.
        last = converted[end - 1][1] + 1 if end else 0
        segments.append(heard[taken : max(taken, last)])
        taken = max(taken, last)
    return segments


def score_sentence(
    sentence: str,
    heard: list[str],
    dictionary: BritfoneDictionary,
    *,
    splitter: Splitter | None = None,
    threshold: float = DEFAULT_WRONG_WORD_THRESHOLD,
) -> list[WordScore]:
    """Score each word of `sentence` against the model's `heard` symbols."""
    words = split_words(sentence)
    if not words:
        return []
    variants = _variants(words, dictionary)
    segments = splitter(words, heard) if splitter is not None else None
    if segments is None or not _is_faithful(segments, len(words), heard):
        segments = _align_segments(variants, heard)

    scores: list[WordScore] = []
    for word, word_variants, segment in zip(words, variants, segments, strict=True):
        heard_text = " ".join(segment)
        known = [variant for variant in word_variants if _ANY not in variant]
        if not known:
            scores.append(
                WordScore(word=word, error=None, wrong=False, expected="", heard=heard_text)
            )
            continue
        part = [phoneme for symbol in segment for phoneme in from_model(symbol)]
        error, expected = min(
            (min(_distance(variant, part) / len(variant), 1.0), variant) for variant in known
        )
        scores.append(
            WordScore(
                word=word,
                error=round(error, 2),
                wrong=error > threshold,
                expected=" ".join(expected),
                heard=heard_text,
            )
        )
    return scores
