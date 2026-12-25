"""The control room opens with an engineer code. Run this file to print the code."""

import hmac
import os
import secrets
from pathlib import Path
from typing import Annotated
from urllib.parse import unquote

from fastapi import Header, HTTPException, Request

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


def engineers_only(request: Request, x_engineer_code: Annotated[str, Header()] = "") -> None:
    if not hmac.compare_digest(unquote(x_engineer_code).encode(), request.app.state.code.encode()):
        raise HTTPException(401, "That engineer code isn’t right.")


if __name__ == "__main__":
    from .app import DATA

    print(engineer_code(DATA))
