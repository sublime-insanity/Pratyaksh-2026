"""Night checks from a phone: ask for a pattern, send the video, get the answer."""

from datetime import datetime, timedelta, timezone
from threading import BoundedSemaphore
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, model_validator

from .nightcheck import Outcome, Plan, check_video, new_pattern
from .nightcheck.pattern import SLOT_SECONDS
from .store import Store

router = APIRouter(prefix="/api/night-checks")

PATTERN_LASTS = timedelta(minutes=3)  # long enough to record and send, too short to stage a scene
AT_ONCE = BoundedSemaphore(2)  # reading a video takes a lot of memory


class PracticePlan(BaseModel):
    """For real sites an engineer sets these two numbers. Here the person trying it does."""

    width_m: Annotated[float, Field(gt=0.2, le=60)]
    max_gap_m: Annotated[float, Field(gt=0.05, le=30)]

    @model_validator(mode="after")
    def gap_is_smaller(self) -> "PracticePlan":
        if self.max_gap_m >= self.width_m:
            raise ValueError("the widest allowed gap must be less than the site width")
        return self


@router.get("/guide")
def guide_box() -> dict[str, float]:
    """Where the site must sit in the picture. The phone draws this over the camera."""
    return {side: Plan.__dataclass_fields__[side].default for side in ("left", "right", "top", "bottom")}


@router.post("/practice", status_code=201)
def ask_for_practice_check(plan: PracticePlan, request: Request) -> dict:
    pattern = new_pattern()
    check_id = _store(request).ask_for_check(pattern, plan.width_m, plan.max_gap_m, practice=True)
    return {
        "id": check_id,
        "pattern": pattern,
        "slot_ms": round(SLOT_SECONDS * 1000),
    }


@router.post("/{check_id}/video")
def send_video(check_id: str, video: Annotated[UploadFile, File()], request: Request) -> dict:
    store = _store(request)
    check = store.find_check(check_id)
    if check is None:
        raise HTTPException(404, "This check doesn’t exist. Start again.")
    if datetime.now(timezone.utc) - datetime.fromisoformat(check["asked_at"]) > PATTERN_LASTS:
        raise HTTPException(410, "This torch pattern has run out. Start again.")
    if not store.claim_check(check_id):
        raise HTTPException(409, "A video was already sent for this check. Start again.")

    folder = store.folder / "night-checks"
    # The database made this id, so it is safe in a file name.
    path, picture = folder / f"{check['id']}.video", folder / f"{check['id']}.png"
    with path.open("wb") as out:
        while piece := video.file.read(1 << 20):
            out.write(piece)
    pattern = tuple(int(c) for c in check["pattern"])
    plan = Plan(check["width_m"], check["max_gap_m"])
    with AT_ONCE:
        result = check_video(path, pattern, plan, picture)
    store.finish_check(check_id, result.outcome, result.reason)
    return {
        "outcome": result.outcome,
        "reason": result.reason,
        "message": result.message,
        "practice": bool(check["practice"]),
        "gap_m": round(result.gap.metres, 1) if result.gap and result.outcome is not Outcome.PASS else None,
        "picture": f"/api/night-checks/{check_id}/picture" if picture.is_file() else None,
    }


@router.get("/{check_id}/picture")
def picture(check_id: str, request: Request) -> FileResponse:
    store = _store(request)
    check = store.find_check(check_id)
    path = store.folder / "night-checks" / f"{check['id']}.png" if check else None
    if path is None or not path.is_file():
        raise HTTPException(404, "No picture for this check")
    return FileResponse(path)


def _store(request: Request) -> Store:
    return request.app.state.store
