from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable, List, Tuple


@dataclass(frozen=True)
class PreprocessCandidate:
    rotation: int
    profile: str
    image_bgr: any


def rotate_bgr(image_bgr, degrees: int):
    import cv2

    if degrees % 360 == 0:
        return image_bgr
    if degrees % 360 == 90:
        return cv2.rotate(image_bgr, cv2.ROTATE_90_CLOCKWISE)
    if degrees % 360 == 180:
        return cv2.rotate(image_bgr, cv2.ROTATE_180)
    if degrees % 360 == 270:
        return cv2.rotate(image_bgr, cv2.ROTATE_90_COUNTERCLOCKWISE)
    raise ValueError(f"Unsupported rotation: {degrees}")


def profile_raw(image_bgr):
    return image_bgr


def profile_adaptive_thresh(image_bgr):
    import cv2
    import numpy as np

    img = image_bgr
    img = cv2.resize(img, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    denoised = cv2.medianBlur(gray, 3)
    thresh = cv2.adaptiveThreshold(
        denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 21, 5
    )
    kernel = np.ones((1, 1), np.uint8)
    processed = cv2.dilate(thresh, kernel, iterations=1)
    processed = cv2.erode(processed, kernel, iterations=1)
    return cv2.cvtColor(processed, cv2.COLOR_GRAY2BGR)


def iter_candidates(image_bgr, rotations: Iterable[int] = (0, 90, 180, 270)) -> List[PreprocessCandidate]:
    profiles: list[tuple[str, Callable]] = [
        ("raw", profile_raw),
        ("adaptive_thresh", profile_adaptive_thresh),
    ]
    out: list[PreprocessCandidate] = []
    for r in rotations:
        rotated = rotate_bgr(image_bgr, r)
        for name, fn in profiles:
            out.append(PreprocessCandidate(rotation=r, profile=name, image_bgr=fn(rotated)))
    return out

