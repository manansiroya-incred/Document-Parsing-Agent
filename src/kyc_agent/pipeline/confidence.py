from __future__ import annotations

from dataclasses import dataclass


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


def confidence_from_agreement(base: float, agree: int, total: int) -> float:
    """
    Boost confidence when multiple independent passes agree.
    """
    if total <= 0:
        return clamp01(base)
    ratio = agree / total
    # small, bounded boost
    return clamp01(base + 0.15 * ratio)


def strict_id_confidence(valid: bool, ocr_mean_conf: float, agree: int, total: int) -> float:
    if not valid:
        return 0.0
    base = max(0.85, clamp01(ocr_mean_conf))
    # strict IDs with deterministic validation deserve high confidence
    boosted = confidence_from_agreement(base=base + 0.10, agree=agree, total=total)
    return clamp01(max(0.95, boosted))

