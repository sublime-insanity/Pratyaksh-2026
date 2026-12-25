"""Saves a trained network for the server: python -m model.export NAME [--to FOLDER]

It also chooses, for each hazard, the score from which the model may name it. That uses the "tune" photos only.
"""

import argparse
import json
import warnings
from pathlib import Path

import numpy as np
import torch

from .photos import KINDS, ROOT, load_split
from .train import load_net, tuning_scores
from .views import SIDE

SERVER = ROOT / "server" / "hazards"
RIGHT_WHEN_SURE = 0.9  # of the photos it names a hazard in, this share should really have it
ENOUGH = 15  # photos named, before that share means anything
NEVER = 2.0  # above any score, so the hazard is never named


def sure_from(scores: np.ndarray, truth: np.ndarray, right: float = RIGHT_WHEN_SURE) -> float:
    """The lowest score where the answers above it are right often enough."""
    order = np.argsort(-scores, kind="stable")
    named = np.arange(1, len(order) + 1)
    good = np.nonzero((np.cumsum(truth[order]) / named >= right) & (named >= ENOUGH))[0]
    return float(scores[order][good[-1]]) if len(good) else NEVER


def main(name: str, folder: Path) -> None:
    net = load_net(name)
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    found = tuning_scores(net.to(device), {s: load_split(s)["tune"] for s in ("india", "rome")}, device)
    limits = {kind: {view: sure_from(s[:, k], t[:, k]) for view, (s, t) in found.items()} for k, kind in enumerate(KINDS)}
    print(limits)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        torch.onnx.export(net.cpu().eval(), torch.zeros(1, 3, SIDE, SIDE), str(folder / "hazards.onnx"), opset_version=17, dynamo=False)
    # The app is for Indian roads, so those set the limit: the stricter of whole photos and close-ups.
    facts = {"side": SIDE, "kinds": {kind: round(max(limits[kind]["india"], limits[kind]["india_close"]), 4) for kind in KINDS}, "right_when_sure": RIGHT_WHEN_SURE}
    (folder / "hazards.json").write_text(json.dumps(facts, indent=2) + "\n")
    print("saved", facts["kinds"])


if __name__ == "__main__":
    options = argparse.ArgumentParser()
    options.add_argument("name")
    options.add_argument("--to", type=Path, default=SERVER, help="another folder, to compare before replacing")
    o = options.parse_args()
    main(o.name, o.to)
