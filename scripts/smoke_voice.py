"""Send the test speech to the real tutor model and check that it was understood.

This calls OpenRouter, so it needs OPENROUTER_API_KEY and uses a little credit.
It is run by hand only, never by pytest or CI. Chats and logs go to a temporary
folder, so `data/` is not touched.
"""

import base64
import gc
import shutil
import sys
import tempfile
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
SPEECH_WAV = ROOT / "tests" / "fixtures" / "speech" / "hello_teacher.wav"


def run_turns(client) -> tuple | None:
    """Send the speech, then a text question about it. Return both responses."""
    session_id = client.get("/api/sessions/current").json()["session"]["id"]
    audio_b64 = base64.b64encode(SPEECH_WAV.read_bytes()).decode("ascii")

    start = perf_counter()
    voice = client.post(
        "/api/voice/chat", json={"audio_base64": audio_b64, "session_id": session_id}
    )
    print(f"Voice turn: HTTP {voice.status_code} in {perf_counter() - start:.1f}s")
    print(voice.json())
    if voice.status_code != 200:
        return None

    history = client.get("/api/sessions/current").json()["messages"]
    question = {"role": "user", "content": "Which city did I say I visited?"}
    follow_up = client.post(
        "/api/chat", json={"messages": [*history, question], "session_id": session_id}
    )
    print(f"Follow-up: HTTP {follow_up.status_code}")
    print(follow_up.json())
    if follow_up.status_code != 200:
        return None
    return voice, follow_up


def main() -> int:
    sys.path.insert(0, str(ROOT / "src"))
    from fastapi.testclient import TestClient

    from open_english_teacher.main import create_app

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    data_dir = tempfile.mkdtemp(prefix="smoke-voice-")
    try:
        results = run_turns(TestClient(create_app(data_dir=data_dir)))
    finally:
        # Close leftover SQLite connections so Windows lets the folder be removed.
        gc.collect()
        shutil.rmtree(data_dir, ignore_errors=True)
    if results is None:
        return 1
    voice, follow_up = results

    understood = "edinburgh" in voice.json()["reply"].lower()
    remembered = "edinburgh" in follow_up.json()["reply"].lower()
    print(f"Speech understood: {understood}. Remembered on the next turn: {remembered}.")
    return 0 if understood and remembered else 1


if __name__ == "__main__":
    raise SystemExit(main())
