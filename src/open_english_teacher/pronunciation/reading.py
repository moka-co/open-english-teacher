"""Checks on the text a recording is scored against."""

from difflib import SequenceMatcher

from open_english_teacher.pronunciation.scoring import WORD_PATTERN


def is_possible_transcript(transcript: str, heard: list[str]) -> bool:
    """False when there are more words than sounds, which no speech can produce.

    It happens when the model writes its own notes instead of the student's words.
    """
    return len(WORD_PATTERN.findall(transcript)) <= max(1, len(heard))


def use_sentence_words(transcript: str, sentence: str) -> str:
    """Correct words of `transcript` that were misheard while `sentence` was being read.

    Words the student added, repeated or skipped stay as they were transcribed, and so
    does speech that is not a reading of the sentence.
    """
    text = transcript.replace("’", "'")
    spoken = list(WORD_PATTERN.finditer(text))
    target = WORD_PATTERN.findall(sentence.replace("’", "'"))
    expected = [word.lower() for word in target]
    matcher = SequenceMatcher(None, [word[0].lower() for word in spoken], expected, autojunk=False)
    if 2 * sum(block.size for block in matcher.get_matching_blocks()) < len(spoken):
        return transcript
    # From the end, so that earlier positions stay valid.
    for kind, start, end, target_start, target_end in reversed(matcher.get_opcodes()):
        if kind == "replace" and end - start == target_end - target_start:
            for word, right in reversed(
                list(zip(spoken[start:end], target[target_start:target_end], strict=True))
            ):
                # A word of the sentence in another place was repeated, not misheard.
                if word[0].lower() not in expected:
                    text = text[: word.start()] + right + text[word.end() :]
    return text
