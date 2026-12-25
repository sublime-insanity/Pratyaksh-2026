"""Was a site proven tonight? The answer is worked out afresh every time, so silence can never look like proof."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class Status(StrEnum):
    PROVEN = "proven"
    FAILED = "failed"  # a video shows that riders can't see the site
    SILENT = "silent"  # nothing clear arrived by the deadline
    LATE = "late"  # a good video came, but after the deadline
    EXCUSED = "excused"  # an officer let this night go
    WAITING = "waiting"  # the deadline hasn't passed yet


NEEDS_SOMEONE = {Status.FAILED, Status.SILENT, Status.LATE}


@dataclass(frozen=True)
class Proof:
    received_at: datetime
    outcome: str | None  # "pass", "fail", "unknown", or None if the check never finished


def judge_night(proofs: Iterable[Proof], deadline: datetime, now: datetime, excused: bool = False) -> Status:
    """Only a clear pass before the deadline, with no fail after it, counts as proven."""
    passes: list[datetime] = []
    failed = False
    for proof in sorted(proofs, key=lambda p: p.received_at):
        if proof.outcome == "fail":
            passes, failed = [], True
        elif proof.outcome == "pass":
            passes.append(proof.received_at)
    if failed and not passes:
        return Status.FAILED  # an excuse can't hide a danger someone has filmed
    if excused:
        return Status.EXCUSED
    if passes:
        return Status.PROVEN if passes[0] <= deadline else Status.LATE
    return Status.SILENT if now > deadline else Status.WAITING
