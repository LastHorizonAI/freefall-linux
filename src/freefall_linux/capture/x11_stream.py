from __future__ import annotations

from dataclasses import dataclass
from typing import Optional
import mss
from PIL import Image, ImageChops, ImageStat


@dataclass
class FramePacket:
    image: Image.Image
    left: int
    top: int
    width: int
    height: int
    delta_score: float


def compute_frame_delta(prev_img: Optional[Image.Image], curr_img: Image.Image) -> float:
    """Return normalized mean pixel difference (0.0 to 1.0) on 64x36 grayscale thumbnails."""
    if prev_img is None:
        return 1.0
    thumb_size = (64, 36)
    a = prev_img.convert("L").resize(thumb_size, Image.Resampling.BILINEAR)
    b = curr_img.convert("L").resize(thumb_size, Image.Resampling.BILINEAR)
    diff = ImageChops.difference(a, b)
    mean_diff = ImageStat.Stat(diff).mean[0]
    return mean_diff / 255.0


class X11ScreenStream:
    """Change-gated X11 screen/region capture using mss + Pillow."""

    def __init__(self, monitor_index: int = 1, change_threshold: float = 0.012) -> None:
        self.monitor_index = monitor_index
        self.change_threshold = change_threshold
        self._last_image: Optional[Image.Image] = None

    def grab_if_changed(self, region: Optional[dict[str, int]] = None) -> Optional[FramePacket]:
        with mss.mss() as sct:
            target = region if region is not None else sct.monitors[self.monitor_index]
            raw = sct.grab(target)
            img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")

        delta = compute_frame_delta(self._last_image, img)
        if delta < self.change_threshold:
            return None

        self._last_image = img
        return FramePacket(
            image=img,
            left=int(target["left"]),
            top=int(target["top"]),
            width=int(target["width"]),
            height=int(target["height"]),
            delta_score=delta,
        )

    def reset(self) -> None:
        self._last_image = None
