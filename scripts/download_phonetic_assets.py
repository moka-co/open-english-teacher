"""Download the phoneme model, the British dictionary and the local transcription model.

About 1.8 GB from Hugging Face (into its cache) and 370 kB from GitHub (into `data/`).
Needs `pip install -r requirements-phonetic.txt`. Run once, by hand, from the project root.
"""

import sys
from pathlib import Path
from urllib.request import urlretrieve

ROOT = Path(__file__).resolve().parents[1]
BRITFONE_URL = (
    "https://raw.githubusercontent.com/JoseLlarena/Britfone/master/britfone.main.3.0.1.csv"
)


def main() -> None:
    sys.path.insert(0, str(ROOT / "src"))
    from faster_whisper import download_model
    from huggingface_hub import snapshot_download

    from open_english_teacher.pronunciation.dictionary import DICTIONARY_PATH
    from open_english_teacher.pronunciation.recognizer import MODEL_NAME
    from open_english_teacher.voice.transcription import WHISPER_MODEL

    target = ROOT / "data" / DICTIONARY_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    urlretrieve(BRITFONE_URL, target)
    print(f"Dictionary saved to {target}")

    snapshot_download(MODEL_NAME, allow_patterns=["*.json", "pytorch_model.bin"])
    print(f"Model {MODEL_NAME} is in the Hugging Face cache")

    download_model(WHISPER_MODEL)
    print(f"Whisper {WHISPER_MODEL} is in the Hugging Face cache")


if __name__ == "__main__":
    main()
