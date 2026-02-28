from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class DedupeHit:
    is_duplicate: bool
    reason: Optional[str] = None


class DedupeStore:
    """
    Very small on-disk index to flag likely duplicates.
    Stores:
    - image_hashes: set of perceptual hashes
    - id_tags: set of strict identifiers (already masked upstream if desired)

    This is a simple starting point; for production use a DB keyed by customer/application.
    """

    def __init__(self, index_path: Path):
        self.index_path = index_path
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        self._state = {"image_hashes": [], "id_tags": []}
        if self.index_path.exists():
            try:
                self._state = json.loads(self.index_path.read_text(encoding="utf-8"))
            except Exception:
                self._state = {"image_hashes": [], "id_tags": []}

    def check_and_add(self, image_hash: str | None, id_tag: str | None) -> DedupeHit:
        image_hashes = set(self._state.get("image_hashes") or [])
        id_tags = set(self._state.get("id_tags") or [])

        if image_hash and image_hash in image_hashes:
            return DedupeHit(is_duplicate=True, reason="image_hash_match")
        if id_tag and id_tag in id_tags:
            return DedupeHit(is_duplicate=True, reason="id_tag_match")

        if image_hash:
            image_hashes.add(image_hash)
        if id_tag:
            id_tags.add(id_tag)

        self._state = {"image_hashes": sorted(image_hashes), "id_tags": sorted(id_tags)}
        self.index_path.write_text(json.dumps(self._state, indent=2), encoding="utf-8")

        return DedupeHit(is_duplicate=False)

