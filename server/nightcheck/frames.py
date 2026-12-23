"""Can the video be read, and is it dark?"""

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

LONG_SIDE = 640  # pixels; enough to see a reflector, small enough to be quick
MAX_SECONDS = 15.0
MAX_FRAMES = 900
MAX_PIXELS = 3840 * 2160


class Unreadable(Exception):
    pass


@dataclass(frozen=True)
class Video:
    grey: np.ndarray  # frames x height x width, 0-255 as the camera saved it
    times: np.ndarray  # seconds from the first frame


_CURVE = ((np.arange(256) / 255.0) ** 2.2).astype(np.float32)


def to_light(grey: np.ndarray) -> np.ndarray:
    """Brightness from 0 to 1 in proportion to real light. Cameras save a curved version of it."""
    return _CURVE[grey]


def read_video(path: Path) -> Video:
    capture = cv2.VideoCapture(str(path), cv2.CAP_ANY, [cv2.CAP_PROP_N_THREADS, 1])
    frames, times = [], []
    try:
        if not capture.isOpened():
            raise Unreadable("the file is not a video")
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            height, width = frame.shape[:2]
            if height * width > MAX_PIXELS:
                raise Unreadable("the video is too large")
            time = capture.get(cv2.CAP_PROP_POS_MSEC) / 1000.0  # of the frame just read
            if len(frames) >= MAX_FRAMES or (times and time - times[0] > MAX_SECONDS):
                raise Unreadable("the video is too long")
            scale = min(1.0, LONG_SIDE / max(height, width))
            small = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else frame
            frames.append(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY))
            times.append(time)
    except cv2.error as error:
        raise Unreadable("the video is damaged") from error
    finally:
        capture.release()
    if len(frames) < 2:
        raise Unreadable("the video has no frames")
    clock = np.asarray(times) - times[0]
    if np.any(np.diff(clock) <= 0):
        raise Unreadable("the video has no usable clock")
    return Video(np.stack(frames), clock)
