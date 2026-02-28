from __future__ import annotations

from typing import Any

import numpy as np

from kyc_agent.ocr.base import OCRLine, OCRResult


class PaddleOCRClient:
    """
    PaddleOCR wrapper returning line-level text + confidence + bbox.
    """

    def __init__(self, lang: str = "en"):
        # Import lazily so module import doesn't fail if deps missing until used.
        from paddleocr import PaddleOCR  # type: ignore

        # det/rec models will auto-download on first run
        self._ocr = PaddleOCR(use_angle_cls=True, lang=lang)

    def extract(self, image_bgr: Any) -> OCRResult:
        # Paddle expects RGB ndarray
        import cv2

        rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
        out = self._ocr.ocr(rgb)

        lines: list[OCRLine] = []
        texts: list[str] = []
        confs: list[float] = []

        # out format: [ [ [box], (text, conf) ], ... ]
        if out and out[0]:
            for item in out[0]:
                box = item[0]
                text, conf = item[1]
                # flatten box points to xyxy
                xs = [p[0] for p in box]
                ys = [p[1] for p in box]
                bbox = [int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys))]
                c = float(conf)
                lines.append(OCRLine(text=str(text), confidence=c, bbox=bbox))
                texts.append(str(text))
                confs.append(c)

        full_text = "\n".join(texts)
        mean_conf = float(np.mean(confs)) if confs else 0.0

        return OCRResult(full_text=full_text, lines=lines, mean_confidence=mean_conf)

