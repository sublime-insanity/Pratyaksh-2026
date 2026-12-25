"""What everyone can see: where to take care. No names, notes, photos or record links."""

from fastapi import APIRouter, Request

from .nights import Status
from .sites import describe
from .store import Store

router = APIRouter(prefix="/api/map")

REPORTS = {"pothole": "Pothole", "open_manhole": "Open manhole", "unsafe_road_work": "Unsafe road work", "not_sure": "Road hazard"}


@router.get("")
def pins(request: Request) -> list[dict]:
    store: Store = request.app.state.store
    found = []
    for site in store.open_sites():
        proven = describe(store, site)["status"] == Status.PROVEN
        found.append({
            "what": site["name"],
            "state": "proven" if proven else "not_proven",
            "latitude": site["latitude"],
            "longitude": site["longitude"],
            "example": bool(site["example"]),
        })
    for report in store.open_reports():
        if report["latitude"] is not None:
            found.append({
                "what": REPORTS[report["kind"]],
                "state": report["status"],
                "latitude": report["latitude"],
                "longitude": report["longitude"],
                "example": bool(report["example"]),
            })
    return found
