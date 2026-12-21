"""First installation: create .venv, install every package and download the models.

    python scripts/first_setup.py            # do everything
    python scripts/first_setup.py --dry-run  # only print the steps

Needs Python 3.12+, Node.js and an internet connection, and downloads well over 1 GB.
Safe to run again: it keeps an existing .venv, .env and database.
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = "facebook/wav2vec2-xlsr-53-espeak-cv-ft"
# The phoneme model, the local transcript and the AI voice used to try the model.
MODEL_PACKAGES = ["torch>=2.6", "transformers>=4.48,<6", "huggingface-hub>=0.26"]
MODEL_PACKAGES += ["faster-whisper>=1.1,<2", "edge-tts"]
DOWNLOAD_MODEL = (
    "from huggingface_hub import snapshot_download; "
    f"snapshot_download('{MODEL}', allow_patterns=['*.json', 'pytorch_model.bin'])"
)

Step = tuple[str, list[str], Path]


def build_steps(root: Path, python: str, npm: str) -> list[Step]:
    """Return (title, command, folder) for each installation step, in order."""
    pip = [python, "-m", "pip", "install"]
    steps: list[Step] = [
        ("Python packages", [*pip, "-r", "requirements-dev.txt"], root),
        ("Model packages", [*pip, *MODEL_PACKAGES], root),
        ("Phoneme model", [python, "-c", DOWNLOAD_MODEL], root),
    ]
    # Also fetches the British dictionary, once the pronunciation check is in the app.
    assets = Path("scripts") / "download_phonetic_assets.py"
    if (root / assets).exists():
        steps.append(("British dictionary", [python, str(assets)], root))
    steps.append(("Database", [python, str(Path("scripts") / "init_db.py")], root))
    steps.append(("Frontend packages", [npm, "ci"], root / "frontend"))
    return steps


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Install everything, models included.")
    parser.add_argument("--dry-run", action="store_true", help="only print the steps")
    dry_run = parser.parse_args(argv).dry_run

    if sys.version_info < (3, 12):  # noqa: UP036 (run by the system Python)
        print("Python 3.12 or newer is required.")
        return 1
    npm = shutil.which("npm")
    if npm is None:
        print("npm not found. Install Node.js, then run this again.")
        return 1

    venv = ROOT / ".venv"
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    steps = build_steps(ROOT, str(python), npm)
    if not python.exists():
        steps.insert(0, ("Virtual environment", [sys.executable, "-m", "venv", str(venv)], ROOT))

    for title, command, folder in steps:
        print(f"\n== {title}: {subprocess.list2cmdline(command)}", flush=True)
        if not dry_run and subprocess.run(command, cwd=folder).returncode != 0:
            print(f"\nStep '{title}' failed. Fix the error above and run this again.")
            return 1

    env_file = ROOT / ".env"
    if not env_file.exists() and not dry_run:
        shutil.copyfile(ROOT / ".env.example", env_file)
        print("\nCreated .env: add your OPENROUTER_API_KEY to it.")
    if shutil.which("ffmpeg") is None:
        print("\nffmpeg not found: experiments/try_phonetic_model.py needs it.")
    print("\nDry run, nothing changed." if dry_run else "\nSetup complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
