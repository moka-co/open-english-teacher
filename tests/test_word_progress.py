from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from open_english_teacher.agent import build_tutor_graph
from open_english_teacher.main import create_app
from open_english_teacher.pronunciation import PronunciationChecker, WordScore
from open_english_teacher.sessions import SessionStore
from open_english_teacher.words import WordStore, transition_word_status
from pronunciation_fakes import FakeRecognizer, FakeTranscriber, make_dictionary
from test_voice_api import RecordingFakeChatModel, _make_wav_b64

AUDIO = _make_wav_b64([2000, -2000, 1500])


def test_transition_word_status_when_unseen_and_correct_marks_learned_and_increments_new() -> None:
    # Arrange
    current_status = "unseen"

    # Act
    transition = transition_word_status(current_status, wrong=False)

    # Assert
    assert transition.status == "learned"
    assert transition.times_wrong_delta == 0
    assert transition.new_words_learned_delta == 1
    assert transition.words_corrected_delta == 0


@pytest.mark.parametrize("current_status", ["unseen", "learned", "wrong", "corrected"])
def test_transition_word_status_when_any_status_and_wrong_marks_wrong_and_increments_times_wrong(
    current_status: str,
) -> None:
    # Arrange
    # current_status provided by parametrize

    # Act
    transition = transition_word_status(current_status, wrong=True)  # type: ignore[arg-type]

    # Assert
    assert transition.status == "wrong"
    assert transition.times_wrong_delta == 1
    assert transition.new_words_learned_delta == 0
    assert transition.words_corrected_delta == 0


def test_transition_word_status_when_wrong_and_then_correct_marks_corrected_never_new() -> None:
    # Arrange
    current_status = "wrong"

    # Act
    transition = transition_word_status(current_status, wrong=False)

    # Assert
    assert transition.status == "corrected"
    assert transition.times_wrong_delta == 0
    assert transition.new_words_learned_delta == 0
    assert transition.words_corrected_delta == 1


@pytest.mark.parametrize("current_status", ["learned", "corrected"])
def test_transition_word_status_when_already_learned_or_corrected_and_correct_keeps_status(
    current_status: str,
) -> None:
    # Arrange
    # current_status provided by parametrize

    # Act
    transition = transition_word_status(current_status, wrong=False)  # type: ignore[arg-type]

    # Assert
    assert transition.status == current_status
    assert transition.times_wrong_delta == 0
    assert transition.new_words_learned_delta == 0
    assert transition.words_corrected_delta == 0


def test_word_store_when_word_corrected_then_wrong_then_corrected_counts_corrected_twice_never_new(
    tmp_path: Path,
) -> None:
    # Arrange
    session_store = SessionStore(data_dir=tmp_path)
    session = session_store.get_or_create_active_session()
    word_store = WordStore(data_dir=tmp_path)

    # Act & Assert — Recording 1: "ship" mispronounced
    word_store.record_scores(
        [WordScore(word="ship", error=0.33, wrong=True, expected="ʃ ɪ p", heard="ʃ iː p")],
        session_id=session.id,
    )
    ship = word_store.get_word("ship")
    assert ship is not None
    assert ship.status == "wrong"
    assert ship.times_wrong == 1
    current = session_store.get_session(session.id)
    assert current is not None
    assert current.new_words_learned == 0
    assert current.words_corrected == 0

    # Act & Assert — Recording 2: "ship" correct
    word_store.record_scores(
        [WordScore(word="ship", error=0.0, wrong=False, expected="ʃ ɪ p", heard="ʃ ɪ p")],
        session_id=session.id,
    )
    ship = word_store.get_word("ship")
    assert ship is not None
    assert ship.status == "corrected"
    assert ship.times_wrong == 1
    current = session_store.get_session(session.id)
    assert current is not None
    assert current.new_words_learned == 0
    assert current.words_corrected == 1

    # Act & Assert — Recording 3: "ship" mispronounced again
    word_store.record_scores(
        [WordScore(word="ship", error=0.33, wrong=True, expected="ʃ ɪ p", heard="ʃ iː p")],
        session_id=session.id,
    )
    ship = word_store.get_word("ship")
    assert ship is not None
    assert ship.status == "wrong"
    assert ship.times_wrong == 2
    current = session_store.get_session(session.id)
    assert current is not None
    assert current.new_words_learned == 0
    assert current.words_corrected == 1

    # Act & Assert — Recording 4: "ship" correct again
    word_store.record_scores(
        [WordScore(word="ship", error=0.0, wrong=False, expected="ʃ ɪ p", heard="ʃ ɪ p")],
        session_id=session.id,
    )
    ship = word_store.get_word("ship")
    assert ship is not None
    assert ship.status == "corrected"
    assert ship.times_wrong == 2
    current = session_store.get_session(session.id)
    assert current is not None
    assert current.new_words_learned == 0
    assert current.words_corrected == 2


def test_word_store_when_unchecked_or_repeated_words_in_recording_skips_unchecked_and_deduplicates(
    tmp_path: Path,
) -> None:
    # Arrange
    session_store = SessionStore(data_dir=tmp_path)
    session = session_store.get_or_create_active_session()
    word_store = WordStore(data_dir=tmp_path)
    scores = [
        WordScore(word="mark", error=None, wrong=False, expected="", heard=""),
        WordScore(word="the", error=0.0, wrong=False, expected="ð ə", heard="ð ə"),
        WordScore(word="the", error=0.5, wrong=True, expected="ð ə", heard="d ə"),
        WordScore(word="big", error=0.0, wrong=False, expected="b ɪ ɡ", heard="b ɪ ɡ"),
        WordScore(word="big", error=0.0, wrong=False, expected="b ɪ ɡ", heard="b ɪ ɡ"),
    ]

    # Act
    update = word_store.record_scores(scores, session_id=session.id)

    # Assert
    assert word_store.get_word("mark") is None
    the_word = word_store.get_word("the")
    assert the_word is not None
    assert the_word.status == "wrong"
    assert the_word.times_wrong == 1
    big_word = word_store.get_word("big")
    assert big_word is not None
    assert big_word.status == "learned"
    assert update.new_words_learned == 1
    assert update.words_corrected == 0
    current = session_store.get_session(session.id)
    assert current is not None
    assert current.new_words_learned == 1
    assert current.words_corrected == 0


def test_voice_chat_when_recordings_scored_updates_words_table_and_session_counters(
    tmp_path: Path,
) -> None:
    # Arrange
    dictionary = make_dictionary(tmp_path)
    recognizer = FakeRecognizer("ʃ iː p ɪ z b ɪ ɡ")
    checker = PronunciationChecker(
        recognizer=recognizer,
        transcriber=FakeTranscriber("Ship is big"),
        load_dictionary=lambda: dictionary,
    )
    graph = build_tutor_graph(model=RecordingFakeChatModel(recorded_messages=[]))
    client = TestClient(
        create_app(tutor_graph=graph, data_dir=tmp_path, pronunciation_checker=checker)
    )
    session = client.get("/api/sessions/current").json()["session"]
    session_id = session["id"]

    # Act — Turn 1: "ship" wrong, "is" and "big" right
    response_1 = client.post(
        "/api/voice/chat",
        json={"audio_base64": AUDIO, "session_id": session_id},
    )

    # Assert — Turn 1
    assert response_1.status_code == 200
    word_store = WordStore(data_dir=tmp_path)
    ship = word_store.get_word("ship")
    is_word = word_store.get_word("is")
    big = word_store.get_word("big")
    assert ship is not None and ship.status == "wrong" and ship.times_wrong == 1
    assert is_word is not None and is_word.status == "learned"
    assert big is not None and big.status == "learned"
    current_1 = client.get("/api/sessions/current").json()["session"]
    assert current_1["new_words_learned"] == 2
    assert current_1["words_corrected"] == 0

    # Act — Turn 2: all three words right
    recognizer.phonemes = "ʃ ɪ p ɪ z b ɪ ɡ"
    response_2 = client.post(
        "/api/voice/chat",
        json={"audio_base64": AUDIO, "session_id": session_id},
    )

    # Assert — Turn 2
    assert response_2.status_code == 200
    ship = word_store.get_word("ship")
    is_word = word_store.get_word("is")
    big = word_store.get_word("big")
    assert ship is not None and ship.status == "corrected" and ship.times_wrong == 1
    assert is_word is not None and is_word.status == "learned"
    assert big is not None and big.status == "learned"
    current_2 = client.get("/api/sessions/current").json()["session"]
    assert current_2["new_words_learned"] == 2
    assert current_2["words_corrected"] == 1
