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
        if site["place"] == "missing":
            continue  # the control room says loudly that riders aren't warned here
        # Nobody has checked a place the crew sent, so a good video can't calm that warning yet.
        proven = site["place"] == "confirmed" and describe(store, site)["status"] == Status.PROVEN
        found.append({
            "what": site["name"],
            "kind": "road_work",
            "state": "proven" if proven else "not_proven",
            "latitude": site["latitude"],
            "longitude": site["longitude"],
            "example": bool(site["example"]),
        })
    for report in store.open_reports():
        if report["latitude"] is not None:
            found.append({
                "what": REPORTS[report["kind"]],
                "kind": report["kind"],
                "state": report["status"],
                "latitude": report["latitude"],
                "longitude": report["longitude"],
                "example": bool(report["example"]),
            })
    return found
