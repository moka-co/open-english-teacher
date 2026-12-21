"""Prompt template loading utilities."""

from pathlib import Path

DEFAULT_PROMPTS_DIR = Path(__file__).resolve().parents[2] / "prompts"


def load_prompt(name: str, *, prompts_dir: Path | None = None, **variables: str) -> str:
    """Load a Markdown prompt template and substitute `{variable}` placeholders."""
    base_dir = Path(prompts_dir) if prompts_dir is not None else DEFAULT_PROMPTS_DIR
    filename = name if Path(name).suffix else f"{name}.md"
    prompt_path = base_dir / filename
    if not prompt_path.is_file():
        raise FileNotFoundError(f"Prompt file not found: {prompt_path}")

    content = prompt_path.read_text(encoding="utf-8")
    for key, value in variables.items():
        content = content.replace(f"{{{key}}}", str(value))
    return content.strip()
