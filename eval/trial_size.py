"""How many road works would a field trial need? python -m eval.trial_size

The unsafe shares, visits and likeness are assumptions, to be replaced by what a pilot measures.
"""

from math import ceil, sqrt
from statistics import NormalDist


def visits_needed(now: float, hoped: float, false_alarm: float = 0.05, power: float = 0.8) -> float:
    """Independent visits per group to tell two shares apart."""
    z = NormalDist().inv_cdf
    middle = (now + hoped) / 2
    top = z(1 - false_alarm / 2) * sqrt(2 * middle * (1 - middle)) + z(power) * sqrt(now * (1 - now) + hoped * (1 - hoped))
    return (top / (now - hoped)) ** 2


def sites_needed(now: float, hoped: float, visits: int, likeness: float) -> int:
    """Visits to one site resemble each other, so they count for less than visits to different sites."""
    return ceil(visits_needed(now, hoped) * (1 + (visits - 1) * likeness) / visits)


if __name__ == "__main__":
    print("Unsafe now -> hoped, visits per site, likeness: sites in each group")
    for now, hoped in ((0.5, 0.25), (0.4, 0.2)):
        for likeness in (0.1, 0.2, 0.3):
            print(f"  {now:.0%} -> {hoped:.0%}, 8 visits, {likeness}: {sites_needed(now, hoped, 8, likeness)}")
    print(f"No wrong pass in 60 unsafe visits: the true rate is below {1 - 0.05 ** (1 / 60):.1%} (95% sure, if visits are independent)")
