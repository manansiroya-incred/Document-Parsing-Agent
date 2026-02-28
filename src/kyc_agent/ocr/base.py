from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, Sequence


@dataclass(frozen=True)
class OCRLine:
    text: str
    confidence: float  # 0..1
    bbox: list[int] | None = None  # [x1,y1,x2,y2]


@dataclass(frozen=True)
class OCRResult:
    full_text: str
    lines: Sequence[OCRLine]
    mean_confidence: float


class OCRClient(Protocol):
    def extract(self, image_bgr) -> OCRResult:  # image in OpenCV BGR format
        raise NotImplementedError

