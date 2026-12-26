"""How urgent is it? Written rules add up points, and every point comes with its reason.

The photo model has no say here. The points are our own starting values, not from a road standard:
an engineering department should set its own.
"""

from .nights import Status

Points = list[tuple[int, str]]

TONIGHT = {
    Status.FAILED: (50, "Tonight’s video failed"),
    Status.SILENT: (50, "No proof tonight"),
    Status.LATE: (35, "Tonight’s proof came late"),
    Status.EXCUSED: (30, "Excused tonight, so not proven"),
    Status.WAITING: (15, "Not proven yet tonight"),
}
REPORTED = {
    "open_manhole": (50, "Open manhole"),
    "unsafe_road_work": (40, "Unsafe road work"),
    "pothole": (30, "Pothole"),
    "not_sure": (20, "Hazard not named"),
}


def site_points(status: Status, *, depth_m: float, in_lane: bool, lit: bool, missed_before: int, on_map: bool = True) -> Points:
    points: Points = [TONIGHT[status]] if status in TONIGHT else []
    if in_lane:
        points.append((20, "In the path of riders or walkers"))
    if depth_m >= 1:
        points.append((15, "At least 1 m deep"))
    elif depth_m >= 0.3:
        points.append((10, "At least 30 cm deep"))
    if not on_map:
        points.append((20, "No location, so riders aren’t warned"))
    if not lit:
        points.append((10, "No street light"))
    if missed_before:
        nights = "night" if missed_before == 1 else "nights"
        points.append((min(15, 5 * missed_before), f"Not proven on the {missed_before} {nights} before"))
    return points


def report_points(kind: str, confirmed: bool) -> Points:
    return [REPORTED[kind], *([(30, "Confirmed by an engineer")] if confirmed else [])]


def level(points: Points) -> str:
    """There is no "safe" level."""
    total = sum(p for p, _ in points)
    return "critical" if total >= 70 else "high" if total >= 45 else "watch"
