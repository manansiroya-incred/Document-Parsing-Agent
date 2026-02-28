from __future__ import annotations

import hashlib
from dataclasses import dataclass


@dataclass(frozen=True)
class DedupeResult:
    is_duplicate: bool
    reason: str | None = None
    image_hash: str | None = None


def average_hash_bgr(image_bgr, hash_size: int = 8) -> str:
    """
    Simple perceptual aHash.
    Returns hex string of bits.
    """
    import cv2
    import numpy as np

    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    resized = cv2.resize(gray, (hash_size, hash_size), interpolation=cv2.INTER_AREA)
    avg = resized.mean()
    bits = (resized > avg).astype(np.uint8).flatten()
    # pack bits to bytes
    by = np.packbits(bits).tobytes()
    return by.hex()


def content_sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

