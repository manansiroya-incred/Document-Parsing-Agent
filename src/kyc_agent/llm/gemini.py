from __future__ import annotations

import base64
import json
import os
from dataclasses import dataclass
from typing import Any, Optional

from dotenv import load_dotenv


load_dotenv()


@dataclass(frozen=True)
class GeminiResult:
    text: str
    parsed_json: Optional[dict[str, Any]]


class GeminiClient:
    def __init__(self, model: str = "gemini-2.5-flash"):
        import google.generativeai as genai  # type: ignore

        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise RuntimeError("GOOGLE_API_KEY is not set")
        genai.configure(api_key=api_key)
        self._model = genai.GenerativeModel(model)

    @staticmethod
    def _encode_image(path: str) -> tuple[str, str]:
        ext = os.path.splitext(path)[1].lower().lstrip(".") or "jpeg"
        if ext == "jpg":
            ext = "jpeg"
        with open(path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("utf-8")
        mime = f"image/{ext}"
        return mime, b64

    def classify_doc_type(self, image_path: str, prompt: str) -> str:
        mime, b64 = self._encode_image(image_path)
        resp = self._model.generate_content(
            [
                {"mime_type": mime, "data": base64.b64decode(b64)},
                prompt,
            ]
        )
        return (resp.text or "").strip().upper()

    def extract_json(self, image_path: str, prompt: str) -> GeminiResult:
        mime, b64 = self._encode_image(image_path)
        resp = self._model.generate_content(
            [
                {"mime_type": mime, "data": base64.b64decode(b64)},
                prompt,
            ]
        )
        text = (resp.text or "").strip()

        parsed = None
        try:
            # model may wrap JSON in code fences
            cleaned = text.replace("```json", "").replace("```", "").strip()
            parsed = json.loads(cleaned)
        except Exception:
            parsed = None

        return GeminiResult(text=text, parsed_json=parsed)

