"""The night checker: does the light of a blinking torch come back from the barriers?

Each file answers one question, in this order:

    frames.py      Can the video be read, and is it dark?
    pattern.py     Does the light follow the torch pattern we asked for tonight?
    steady.py      How did the phone move, so frames can be lined up?
    reflectors.py  Where does torchlight shine back strongly, as only a reflector does?
    decide.py      Is any gap between reflectors too wide?
    check.py       Runs the questions and gives one answer.

"Pass" means tonight's proof was accepted. It never means the site is safe.
"""

from .check import check_video
from .decide import Outcome, Plan, Reason, Result
from .pattern import new_pattern

__all__ = ["Outcome", "Plan", "Reason", "Result", "check_video", "new_pattern"]
