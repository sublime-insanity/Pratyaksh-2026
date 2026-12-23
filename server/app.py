"""Pratyaksh server: answers the API and serves the built web app."""

import os
from datetime import datetime, timezone
from pathlib import Path

# Must be set before OpenCV loads. Refuses pictures that unpack to an enormous size.
os.environ.setdefault("OPENCV_IO_MAX_IMAGE_PIXELS", str(80_000_000))

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

from . import checks, reports
from .store import Store

ROOT = Path(__file__).resolve().parent.parent
WEB_BUILD = ROOT / "web" / "dist"
DATA = Path(os.environ.get("PRATYAKSH_DATA", ROOT / "data" / "local"))
MOST_BYTES = 60_000_000


def create_app(web_build: Path = WEB_BUILD, data: Path = DATA) -> FastAPI:
    app = FastAPI(title="Pratyaksh")
    app.state.store = Store(data)
    web_build = web_build.resolve()

    @app.middleware("http")
    async def refuse_huge_uploads(request: Request, call_next):
        if request.method == "POST":
            size = request.headers.get("content-length", "")
            if not size.isdigit():
                return JSONResponse({"detail": "The size of the upload is missing."}, 411)
            if int(size) > MOST_BYTES:
                return JSONResponse({"detail": "This file is too large."}, 413)
        return await call_next(request)

    app.include_router(checks.router)
    app.include_router(reports.router)

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "time": datetime.now(timezone.utc).isoformat()}

    @app.api_route("/api/{path:path}", methods=["GET", "POST"], include_in_schema=False)
    def unknown_api(path: str) -> None:
        # Without this, a mistyped API address would return the home page.
        raise HTTPException(404, "No such API address")

    @app.get("/{path:path}", include_in_schema=False)
    def web(path: str) -> FileResponse:
        index = web_build / "index.html"
        if not index.is_file():
            raise HTTPException(503, "The web app is not built. Run ./run.sh")
        wanted = (web_build / path).resolve()
        if wanted.is_relative_to(web_build) and wanted.is_file():
            return FileResponse(wanted)
        if Path(path).suffix:
            raise HTTPException(404, "No such file")
        # Page addresses such as /control are handled inside the web app.
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    return app


app = create_app()
