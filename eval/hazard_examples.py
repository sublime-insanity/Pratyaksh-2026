"""Makes the README picture: python -m eval.hazard_examples

Real phone photos from the test, picked at random within each group, so these are not the best-looking ones.
"""

import cv2
import numpy as np

from model.photos import ROOT, load_split
from model.views import FULL, crop
from server.hazards import look_for_hazard

GROUPS = {"right: said pothole": (True, True, 3), "missed: not sure": (False, True, 2), "no pothole: not sure": (False, False, 1)}


def main() -> None:
    photos = load_split("phone")["test"]
    wanted, tiles = {name: count for name, (*_, count) in GROUPS.items()}, {name: [] for name in GROUPS}
    for i in np.random.default_rng(4).permutation(len(photos)):
        image = crop(cv2.imread(str(photos[i].path)), FULL)
        sight = look_for_hazard(image)
        for name, (said, truth, _) in GROUPS.items():
            if wanted[name] and (sight.hazard == "pothole", photos[i].shows(0)) == (said, truth):
                wanted[name] -= 1
                if sight.area:
                    left, top, right, bottom = (round(e * 512) for e in sight.area)
                    cv2.rectangle(image, (left, top), (right, bottom), (28, 52, 217), 4)
                cv2.rectangle(image, (0, 462), (512, 512), (31, 24, 23), -1)
                cv2.putText(image, name, (14, 497), cv2.FONT_HERSHEY_SIMPLEX, 0.95, (255, 255, 255), 2, cv2.LINE_AA)
                tiles[name].append(cv2.copyMakeBorder(image, 0, 10, 0, 10, cv2.BORDER_CONSTANT, value=(255, 255, 255)))
        if not any(wanted.values()):
            break
    all_tiles = sum(tiles.values(), [])
    picture = np.vstack([np.hstack(all_tiles[:3]), np.hstack(all_tiles[3:6])])
    cv2.imwrite(str(ROOT / "docs" / "hazard-examples.jpg"), cv2.resize(picture, None, fx=0.7, fy=0.7, interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 82])


if __name__ == "__main__":
    main()
