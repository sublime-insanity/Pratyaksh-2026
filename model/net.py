"""A small network that marks where in a photo it sees a hazard, for now a pothole.

It starts from MobileNetV3, which already knows general pictures, and learns the hazards on top.
"""

import torch
from torch import nn
from torchvision.models import MobileNet_V3_Large_Weights, mobilenet_v3_large


class HazardNet(nn.Module):
    def __init__(self, kinds: int = 1, pretrained: bool = True) -> None:
        super().__init__()
        layers = mobilenet_v3_large(weights=MobileNet_V3_Large_Weights.IMAGENET1K_V2 if pretrained else None).features
        self.near, self.far = layers[:13], layers[13:16]  # 1/16 size with 112 channels, 1/32 size with 160
        self.near_in, self.far_in = nn.Conv2d(112, 96, 1), nn.Conv2d(160, 96, 1)
        self.head = nn.Sequential(
            nn.Conv2d(96, 96, 3, padding=1, bias=False), nn.BatchNorm2d(96), nn.ReLU(inplace=True), nn.Dropout2d(0.1), nn.Conv2d(96, kinds, 1)
        )
        nn.init.constant_(self.head[-1].bias, -4.0)  # hazards are rare, so start from "no"
        self.register_buffer("mean", torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1))
        self.register_buffer("spread", torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1))

    def forward(self, photo: torch.Tensor) -> torch.Tensor:
        """Takes RGB from 0 to 1. Gives one score per kind and cell, before the sigmoid."""
        near = self.near((photo - self.mean) / self.spread)
        far = nn.functional.interpolate(self.far_in(self.far(near)), scale_factor=2.0, mode="nearest")
        return self.head(self.near_in(near) + far)
