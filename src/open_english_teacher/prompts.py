"""Prompt template loading utilities."""

from pathlib import Path

DEFAULT_PROMPTS_DIR = Path(__file__).resolve().parents[2] / "prompts"


def load_prompt(name: str, *, prompts_dir: Path = DEFAULT_PROMPTS_DIR, **variables: str) -> str:
    """Load a Markdown prompt template and substitute `{variable}` placeholders."""
    prompt_path = prompts_dir / f"{name}.md"
    if not prompt_path.is_file():
        raise FileNotFoundError(f"Prompt file not found: {prompt_path}")

    content = prompt_path.read_text(encoding="utf-8")
    for key, value in variables.items():
        content = content.replace(f"{{{key}}}", value)
    return content.strip()
