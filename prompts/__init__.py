"""Prompt loading helpers."""

from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent


def load_prompt(name: str) -> str:
    """Load a prompt file by its name from this package directory."""
    prompt_path = PROMPTS_DIR / name
    if prompt_path.parent != PROMPTS_DIR or not prompt_path.is_file():
        raise FileNotFoundError(f"Prompt file not found: {name}")
    return prompt_path.read_text(encoding="utf-8")
