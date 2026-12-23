"""Pratyaksh server: answers the API and serves the built web app."""

from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

WEB_BUILD = Path(__file__).resolve().parent.parent / "web" / "dist"


def create_app(web_build: Path = WEB_BUILD) -> FastAPI:
    app = FastAPI(title="Pratyaksh")
    web_build = web_build.resolve()

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "time": datetime.now(timezone.utc).isoformat()}

    @app.get("/api/{path:path}", include_in_schema=False)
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
