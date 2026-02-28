from __future__ import annotations

import os
from dataclasses import dataclass
from typing import List


@dataclass(frozen=True)
class PageImage:
    page_index: int
    image_bgr: any  # OpenCV ndarray


def _load_image_bgr(path: str):
    import cv2

    img = cv2.imread(path)
    if img is None:
        raise ValueError(f"Could not read image: {path}")
    return img


def load_as_pages(path: str) -> List[PageImage]:
    """
    Loads an input path as one or more page images (OpenCV BGR).
    Supports:
    - Images: jpg/png/jpeg
    - PDFs: rendered to images (requires pdf2image + poppler on Windows)
    """
    ext = os.path.splitext(path)[1].lower()

    if ext in {".jpg", ".jpeg", ".png", ".webp"}:
        return [PageImage(page_index=0, image_bgr=_load_image_bgr(path))]

    if ext == ".pdf":
        # Render PDF pages to PIL images, then to OpenCV BGR
        try:
            from pdf2image import convert_from_path  # type: ignore
        except Exception as e:
            raise RuntimeError(
                "pdf2image is required for PDF inputs. Install it and ensure Poppler is available on PATH."
            ) from e

        pil_pages = convert_from_path(path)
        pages: List[PageImage] = []

        import cv2
        import numpy as np

        for i, pil_img in enumerate(pil_pages):
            rgb = np.array(pil_img.convert("RGB"))
            bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
            pages.append(PageImage(page_index=i, image_bgr=bgr))
        return pages

    raise ValueError(f"Unsupported input type: {ext}")

