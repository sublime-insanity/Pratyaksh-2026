"""Is any gap between reflectors too wide? Plain arithmetic, so every answer can be explained."""

from dataclasses import dataclass, field
from enum import StrEnum

from .reflectors import Box


class Outcome(StrEnum):
    PASS = "pass"
    FAIL = "fail"
    UNKNOWN = "unknown"


class Reason(StrEnum):
    COVERED = "covered"
    GAP = "gap"
    NO_REFLECTORS = "no_reflectors"
    NOT_REFLECTIVE = "not_reflective"
    UNREADABLE = "unreadable"
    TOO_SHORT = "too_short"
    TOO_BRIGHT = "too_bright"
    NO_TORCH = "no_torch"
    WRONG_PATTERN = "wrong_pattern"
    TOO_SHAKY = "too_shaky"
    UNCLEAR = "unclear"


@dataclass(frozen=True)
class Plan:
    """Set by the engineer for each site, never by the contractor."""

    width_m: float  # what fits between the two side guides on the phone screen
    max_gap_m: float  # widest stretch allowed with nothing reflecting
    left: float = 0.05  # the guide box, as fractions of the picture
    right: float = 0.95
    top: float = 0.30
    bottom: float = 0.85

    def __post_init__(self) -> None:
        if not 0 < self.max_gap_m < self.width_m:
            raise ValueError("the widest allowed gap must be more than 0 and less than the site width")
        if not (0 <= self.left < self.right <= 1 and 0 <= self.top < self.bottom <= 1):
            raise ValueError("the guide box must be inside the picture")


@dataclass(frozen=True)
class Gap:
    left: float
    right: float
    metres: float


@dataclass(frozen=True)
class Result:
    outcome: Outcome
    reason: Reason
    message: str
    gap: Gap | None = None
    reflectors: list[Box] = field(default_factory=list)
    measured: dict[str, float] = field(default_factory=dict)


def widest_gap(patches: list[Box], plan: Plan) -> Gap:
    """The widest stretch of the guide box, edge to edge, where nothing shone back."""
    spans = sorted(
        (max(p.left, plan.left), min(p.right, plan.right))
        for p in patches
        # A road sign above the site must not fill a gap in the barriers.
        if plan.top <= (p.top + p.bottom) / 2 <= plan.bottom and p.right > plan.left and p.left < plan.right
    )
    best, reached = (plan.left, plan.left), plan.left
    for left, right in [*spans, (plan.right, plan.right)]:
        if left - reached > best[1] - best[0]:
            best = (reached, left)
        reached = max(reached, right)
    return Gap(*best, metres=(best[1] - best[0]) / (plan.right - plan.left) * plan.width_m)


def decide(sure: list[Box], maybe: list[Box], plan: Plan, dull: list[Box] | None = None) -> Result:
    """Dull objects only change the advice given with a fail. They can never turn it into anything better."""
    sure_gap = widest_gap(sure, plan)
    # Every sure patch is also a possible one.
    maybe_gap = widest_gap([*sure, *maybe], plan)
    if sure_gap.metres <= plan.max_gap_m:
        return Result(
            Outcome.PASS,
            Reason.COVERED,
            f"Reflectors shone back, with no gap wider than the {plan.max_gap_m:g} m allowed.",
            sure_gap,
            sure,
        )
    if maybe_gap.metres > plan.max_gap_m:
        if dull and widest_gap([*sure, *maybe, *dull], plan).metres <= plan.max_gap_m:
            return Result(
                Outcome.FAIL,
                Reason.NOT_REFLECTIVE,
                "Barriers seem to be up, but riders can’t see some of them. Add reflective tape and record again.",
                maybe_gap,
                maybe,
            )
        if maybe_gap.metres >= plan.width_m * 0.999:
            return Result(Outcome.FAIL, Reason.NO_REFLECTORS, "Nothing on this site shone back.", maybe_gap, maybe)
        return Result(
            Outcome.FAIL,
            Reason.GAP,
            f"Nothing shone back for about {maybe_gap.metres:.1f} m. The most allowed here is {plan.max_gap_m:.1f} m.",
            maybe_gap,
            maybe,
        )
    return Result(
        Outcome.UNKNOWN,
        Reason.UNCLEAR,
        "Some reflectors were too faint to be sure. Move closer, or clean the reflectors, and record again.",
        sure_gap,
        sure,
    )
