"""Visual look registry — fragment shaders sharing a common uniform contract."""

from __future__ import annotations

from pathlib import Path

LOOKS_DIR = Path(__file__).resolve().parent / "shaders" / "looks"

# name → short description for --list-looks / docs
LOOKS: dict[str, str] = {
    "fluid": "Teal fluid field, rings, live oscilloscope (default)",
    "minimal": "Dark field, crisp scope line, soft onset ring",
    "ink": "High-contrast ink/paper hatch with red onset blot",
    "dawn": "Warm morning sky, rising sun disc, live oscilloscope",
    "tape": "Dark trading grid, candle bars, live oscilloscope",
}


def list_looks() -> list[str]:
    return sorted(LOOKS.keys())


def resolve_look_fragment(name: str) -> Path:
    key = name.strip().lower()
    if key not in LOOKS:
        known = ", ".join(list_looks())
        raise ValueError(f"Unknown look '{name}'. Choose from: {known}")
    path = LOOKS_DIR / f"{key}.frag"
    if not path.exists():
        raise FileNotFoundError(f"Look shader missing: {path}")
    return path
