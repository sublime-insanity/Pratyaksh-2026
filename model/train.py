"""Trains the hazard network: python -m model.train NAME [--epochs N] [--start OTHER] [--only india]

Only the "train" photos teach it. The "tune" photos choose the best round. The "test" photos are never opened here.
"""

import argparse
import json
import time

import cv2
import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset, WeightedRandomSampler
from torchvision.ops import sigmoid_focal_loss

from .net import HazardNet
from .photos import KINDS, ROOT, Photo, load_split
from .views import FULL, answer_grid, change_light, close_up, crop, random_view

RUNS = ROOT / "data" / "local" / "model-runs"
WORKERS = 2  # more would fill the memory of a 16 GB Mac

# How often each sort of photo is shown. Indian roads come first, because that is where the app is used.
MIX = {("india", "pothole"): 0.36, ("india", "none"): 0.29, ("rome", "pothole"): 0.17, ("rome", "none"): 0.18}


def to_tensor(image: np.ndarray) -> torch.Tensor:
    return torch.from_numpy(image[:, :, ::-1].copy()).permute(2, 0, 1)


class Lessons(Dataset):
    """Random views with random light. Every round looks different."""

    def __init__(self, photos: list[Photo]) -> None:
        self.photos = photos

    def __len__(self) -> int:
        return len(self.photos)

    def __getitem__(self, i: int):
        random = np.random.default_rng(int(torch.randint(2**31, (1,))))
        photo = self.photos[i]
        view = random_view(photo, random)
        image = change_light(crop(cv2.imread(str(photo.path)), view), random)
        grids = np.stack([np.stack(answer_grid(boxes, view)) for boxes in photo.boxes], axis=1)  # answer and counts, for each kind
        if random.random() < 0.5:
            image, grids = image[:, ::-1], grids[..., ::-1]
        return to_tensor(image), torch.from_numpy(grids.copy())


class Exam(Dataset):
    """The same views every time: whole photos, or simulated close-ups."""

    def __init__(self, photos: list[Photo], close: bool) -> None:
        self.photos, self.close = photos, close
        self.with_potholes = [p for p in photos if p.shows(0)]

    def __len__(self) -> int:
        return len(self.photos)

    def __getitem__(self, i: int):
        photo = self.photos[i]
        view = close_up(photo, np.random.default_rng(i), self.with_potholes) if self.close else FULL
        return to_tensor(crop(cv2.imread(str(photo.path)), view)), torch.tensor([photo.shows(k) for k in range(len(KINDS))])


def start_worker(_: int) -> None:
    cv2.setNumThreads(1)


def average_precision(scores: np.ndarray, truth: np.ndarray) -> float:
    order = np.argsort(-scores, kind="stable")
    right = np.cumsum(truth[order])
    return float((right / np.arange(1, len(order) + 1))[truth[order]].mean())


@torch.no_grad()
def photo_scores(net: HazardNet, photos: list[Photo], close: bool, device: str) -> tuple[np.ndarray, np.ndarray]:
    """For each photo and kind: its strongest cell, and whether the kind is really there."""
    net.eval()
    scores, truth = [], []
    for images, has in DataLoader(Exam(photos, close), 32, num_workers=WORKERS, worker_init_fn=start_worker):
        scores.append(net(images.to(device).float() / 255).sigmoid().amax((2, 3)).cpu().numpy())
        truth.append(has.numpy())
    return np.concatenate(scores), np.concatenate(truth)


def tuning_scores(net: HazardNet, tune: dict[str, list[Photo]], device: str) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    views = {"india": ("india", False), "india_close": ("india", True), "rome": ("rome", False)}
    return {view: photo_scores(net, tune[source], close, device) for view, (source, close) in views.items()}


def load_net(name: str) -> HazardNet:
    net = HazardNet(len(KINDS), pretrained=False)
    net.load_state_dict(torch.load(RUNS / f"{name}.pt", map_location="cpu", weights_only=True)["weights"])
    return net


def train(name: str, epochs: int, per_round: int, start: str | None = None, only: str | None = None, seed: int = 0) -> None:
    torch.manual_seed(seed)
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    splits = {source: load_split(source) for source in ("india", "rome")}
    mix = {sort: share for sort, share in MIX.items() if only in (None, sort[0])}
    lessons = [p for source, parts in splits.items() if only in (None, source) for p in parts["train"]]
    tune = {source: parts["tune"] for source, parts in splits.items()}
    net = (load_net(start) if start else HazardNet()).to(device)
    speed = 0.5 if start else 1.0  # smaller steps when carrying on from an earlier run
    own = [p for n, p in net.named_parameters() if not n.startswith(("near.", "far."))]
    borrowed = [p for n, p in net.named_parameters() if n.startswith(("near.", "far."))]
    optimiser = torch.optim.AdamW([{"params": own}, {"params": borrowed}], lr=1e-4, weight_decay=0.02)
    sorts = [(p.source, p.group) for p in lessons]
    chance = {sort: share / sorts.count(sort) for sort, share in mix.items()}
    batches = DataLoader(
        Lessons(lessons), 16, sampler=WeightedRandomSampler([chance[s] for s in sorts], per_round), num_workers=WORKERS,
        worker_init_fn=start_worker, persistent_workers=True, drop_last=True,
    )
    plan = torch.optim.lr_scheduler.OneCycleLR(optimiser, [2e-3 * speed, 4e-4 * speed], total_steps=epochs * len(batches), pct_start=0.15)
    steady = torch.optim.swa_utils.AveragedModel(net, multi_avg_fn=torch.optim.swa_utils.get_ema_multi_avg_fn(0.995), use_buffers=True)
    RUNS.mkdir(parents=True, exist_ok=True)
    best = 0.0
    for epoch in range(1, epochs + 1):
        started, total = time.time(), 0.0
        net.train()
        for images, grids in batches:
            answer, counts = grids.to(device).unbind(1)
            loss = (sigmoid_focal_loss(net(images.to(device).float() / 255), answer, alpha=0.5) * counts).sum() / (answer.sum() + 1)
            optimiser.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 5.0)
            optimiser.step()
            plan.step()
            steady.update_parameters(net)
            total += loss.detach()
        found = tuning_scores(steady.module, tune, device)
        scores = {view: round(average_precision(s[:, 0], t[:, 0]), 4) for view, (s, t) in found.items()}
        note = {"epoch": epoch, "loss": round(float(total) / len(batches), 3), **scores, "seconds": round(time.time() - started)}
        print(json.dumps(note), flush=True)
        if sum(scores.values()) > best:
            best = sum(scores.values())
            torch.save({"weights": steady.module.state_dict(), **note}, RUNS / f"{name}.new")
            (RUNS / f"{name}.new").replace(RUNS / f"{name}.pt")  # a failed save can't spoil the last good one


if __name__ == "__main__":
    options = argparse.ArgumentParser()
    options.add_argument("name")
    options.add_argument("--start")
    options.add_argument("--only", choices=["india", "rome"])
    options.add_argument("--epochs", type=int, default=8)
    options.add_argument("--per-round", type=int, default=3200)
    o = options.parse_args()
    train(o.name, o.epochs, o.per_round, o.start, o.only)
