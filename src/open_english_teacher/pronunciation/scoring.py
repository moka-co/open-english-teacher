"""Per-word pronunciation error: wrong phonemes / phonemes of the dictionary word."""

import re

from open_english_teacher.config import DEFAULT_WRONG_WORD_THRESHOLD
from open_english_teacher.pronunciation.dictionary import BritfoneDictionary
from open_english_teacher.pronunciation.models import WordScore
from open_english_teacher.pronunciation.phonemes import SECOND_CHOICE, VOWELS, from_model, matches

WORD_PATTERN = re.compile(r"[^\W_]+(?:'[^\W_]+)*")

# Small words that are normally said with a weak vowel, except at the end of a sentence.
WEAK_WORDS = frozenset("a an and are as at can for of than the them to was".split())
# Before a vowel sound these two change: "the app" /ðiː/, "to add" /tʊ/.
WEAK_VOWEL_BEFORE_VOWEL = {"the": "iː", "to": "ʊ"}

# Normal British forms that the dictionary does not list.
EXTRA_VARIANTS = {"our": ["ɑː", "ɑː ə"], "ours": ["ɑː z", "ɑː ə z"]}

# A phoneme that matches anything, standing in for a word the dictionary does not have.
_ANY = None


def _variants(words: list[str], dictionary: BritfoneDictionary) -> list[list[list[str | None]]]:
    """Accepted pronunciations of each word in this sentence."""
    looked_up = [dictionary.lookup(word) for word in words]
    result: list[list[list[str | None]]] = []
    for index, word in enumerate(words):
        variants: list[list[str | None]] = [list(variant) for variant in looked_up[index]]
        variants += [extra.split() for extra in EXTRA_VARIANTS.get(word, ())]
        following = looked_up[index + 1] if index + 1 < len(words) else []
        # Linking r: "car is" is said with an r that "car" alone does not have.
        if word.endswith(("r", "re")) and any(entry[0][0] in VOWELS for entry in following):
            variants += [[*variant, "ɹ"] for variant in variants if variant[-1] != "ɹ"]
        result.append(variants or [[_ANY] * len(word)])
    return result


def _align(variants: list[list[list[str | None]]], heard: list[str]) -> tuple[int, list[int]]:
    """Split `heard` between the words so that the total number of errors is smallest.

    Returns that number and the end of each word.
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

    ends: list[int] = []
    end = len(heard)
    for starts in reversed(trace):
        ends.append(end)
        end = starts[end]
    return row[-1], ends[::-1]


def _align_segments(variants: list[list[list[str | None]]], heard: list[str]) -> list[list[str]]:
    """Split the model's symbols by word."""
    # Align on converted phonemes, remembering which model symbol each one came from.
    converted = [(phoneme, i) for i, symbol in enumerate(heard) for phoneme in from_model(symbol)]
    _, ends = _align(variants, [phoneme for phoneme, _ in converted])
    segments: list[list[str]] = []
    taken = 0
    for end in ends:
        # A symbol that stands for two phonemes belongs to the first word that uses it.
        last = converted[end - 1][1] + 1 if end else 0
        segments.append(heard[taken : max(taken, last)])
        taken = max(taken, last)
    return segments


def _in_british_symbols(expected: list[str | None], segment: list[str]) -> str:
    """What was heard, with each accepted sound written as the dictionary writes it.

    The model and the dictionary use different symbols for some sounds, such as ɔ and ɒ,
    and a difference in writing must not look like a mistake.
    """
    heard = [(phoneme, i) for i, symbol in enumerate(segment) for phoneme in from_model(symbol)]
    rows, columns = len(expected), len(heard)
    # cost[i][j]: errors left when `i` expected and `j` heard phonemes are already used.
    cost = [[rows - i + columns - j for j in range(columns + 1)] for i in range(rows + 1)]
    for i in reversed(range(rows)):
        for j in reversed(range(columns)):
            differs = 0 if matches(expected[i], heard[j][0]) else 1
            cost[i][j] = min(cost[i + 1][j + 1] + differs, cost[i + 1][j] + 1, cost[i][j + 1] + 1)

    accepted: dict[int, list[str]] = {}
    refused: set[int] = set()
    i = j = 0
    while j < columns:
        phoneme, symbol_index = heard[j]
        if i < rows and matches(expected[i], phoneme) and cost[i][j] == cost[i + 1][j + 1]:
            accepted.setdefault(symbol_index, []).append(expected[i])
            i, j = i + 1, j + 1
        elif i < rows and cost[i][j] == cost[i + 1][j] + 1:
            i += 1
        else:
            refused.add(symbol_index)
            if i < rows and cost[i][j] == cost[i + 1][j + 1] + 1:
                i += 1
            j += 1
    return " ".join(
        " ".join(accepted[index])
        if index in accepted and index not in refused
        else symbol.split(SECOND_CHOICE)[0]
        for index, symbol in enumerate(segment)
    )


def _without_soft_y(variant: list[str | None]) -> list[str | None]:
    """The phonetic model often misses the y sound of "new", even in a British voice."""
    return ["n", *variant[2:]] if variant[:3] == ["n", "j", "uː"] else variant


def _natural_variants(
    word: str, variants: list[list[str | None]], following: list[list[str | None]]
) -> list[list[str | None]]:
    """The forms of a small word that sound natural before the next word."""
    next_sound = following[0][0]
    before_vowel = next_sound is not _ANY and next_sound[0] in VOWELS
    vowel = WEAK_VOWEL_BEFORE_VOWEL.get(word, "ə") if before_vowel else "ə"
    return [variant for variant in variants if vowel in variant] or variants


def _weak_phrase(words: list[str], index: int) -> str:
    """The small word up to the next full word: "to the" alone would be read as strong forms."""
    end = index + 1
    while end < len(words) - 1 and words[end] in WEAK_WORDS:
        end += 1
    return " ".join(words[index : end + 1])


def use_spoken_examples(examples: list[str] | None, words: list[WordScore]) -> list[str] | None:
    """Play small words inside a short phrase, so that their weak form is heard."""
    if examples is None:
        return None
    # Reversed, so that the first wrong occurrence wins: it is the one being corrected.
    spoken = {s.word: s.example for s in reversed(words) if s.wrong and s.example}
    return [spoken.get(example.lower(), example) for example in examples]


def score_sentence(
    sentence: str,
    heard: list[str],
    dictionary: BritfoneDictionary,
    *,
    threshold: float = DEFAULT_WRONG_WORD_THRESHOLD,
) -> list[WordScore]:
    """Score each word of `sentence` against the model's `heard` symbols."""
    words = WORD_PATTERN.findall(sentence.replace("’", "'").lower())
    variants = _variants(words, dictionary)
    segments = _align_segments(variants, heard)

    scores: list[WordScore] = []
    for index, (word, word_variants, segment) in enumerate(
        zip(words, variants, segments, strict=True)
    ):
        heard_text = " ".join(segment)
        if _ANY in word_variants[0]:
            scores.append(
                WordScore(
                    word=word,
                    error=None,
                    wrong=False,
                    expected="",
                    heard=" ".join(symbol.split(SECOND_CHOICE)[0] for symbol in segment),
                    model_heard=heard_text,
                )
            )
            continue
        part = [phoneme for symbol in segment for phoneme in from_model(symbol)]

        def error_of(variant: list[str | None], part: list[str] = part) -> float:
            return min(_align([[variant]], part)[0] / len(variant), 1.0)

        # Every form is accepted, but the advice is the one that fits this sentence.
        error = min(error_of(form) for v in word_variants for form in (v, _without_soft_y(v)))
        is_weak = word in WEAK_WORDS and index + 1 < len(words)
        advised = (
            _natural_variants(word, word_variants, variants[index + 1])
            if is_weak
            else word_variants
        )
        closest = min(advised, key=error_of)
        scores.append(
            WordScore(
                word=word,
                error=round(error, 2),
                wrong=error > threshold,
                expected=" ".join(closest),
                heard=_in_british_symbols(closest, segment),
                model_heard=heard_text,
                example=_weak_phrase(words, index) if is_weak else None,
            )
        )
    return scores
