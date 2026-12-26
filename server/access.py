"""Engineers need this code once, to make their account. Run this file to print it."""

import os
import secrets
from pathlib import Path

LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"  # none that look alike


def engineer_code(folder: Path) -> str:
    if chosen := os.environ.get("PRATYAKSH_CODE"):
        return chosen
    path = folder / "engineer-code.txt"
    if not path.is_file():
        folder.mkdir(parents=True, exist_ok=True)
        path.touch(mode=0o600)
        path.write_text("".join(secrets.choice(LETTERS) for _ in range(10)))
    return path.read_text().strip()


if __name__ == "__main__":
    from .app import DATA

    print(engineer_code(DATA))
