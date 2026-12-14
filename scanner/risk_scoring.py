"""Versioned weighted-rule review-priority scoring."""

from __future__ import annotations

import math
from dataclasses import dataclass

MODEL_VERSION = "weighted-rules-v1"
RULE_WEIGHTS = {"recently_modified": 0.45, "selected_file_type": 0.55}
TYPE_CATEGORIES = {
    ".exe": "executable",
    ".dll": "executable",
    ".sys": "executable",
    ".msi": "executable",
    ".zip": "archive",
    ".7z": "archive",
    ".rar": "archive",
    ".tar": "archive",
    ".gz": "archive",
    ".doc": "document",
    ".docx": "document",
    ".xls": "document",
    ".xlsx": "document",
    ".ppt": "document",
    ".pptx": "document",
    ".pdf": "document",
    ".rtf": "document",
}


@dataclass(frozen=True)
class ScoreResult:
    """A bounded review-priority score with human-readable rule explanations."""

    score: int
    reasons: tuple[str, ...]
    category: str


def score_finding(
    extension: str,
    recently_modified: bool,
    *,
    recent_weight: float = RULE_WEIGHTS["recently_modified"],
    selected_type_weight: float = RULE_WEIGHTS["selected_file_type"],
) -> ScoreResult:
    """Score a file 0-100 using normalized weighted indicators, never probability."""
    weights = (recent_weight, selected_type_weight)
    if any(not math.isfinite(weight) or weight < 0 for weight in weights) or sum(weights) <= 0:
        raise ValueError("Rule weights must be non-negative with a positive total.")
    normalized_extension = extension.lower()
    category = TYPE_CATEGORIES.get(normalized_extension, "other")
    type_match = category != "other"
    weighted_sum = (
        recent_weight * int(recently_modified)
        + selected_type_weight * int(type_match)
    )
    score = round((weighted_sum / sum(weights)) * 100)
    reasons: list[str] = []
    if recently_modified:
        reasons.append(
            f"Modified within the configured recent window "
            f"(weight {recent_weight:.2f})."
        )
    else:
        reasons.append(
            f"Not modified within the configured recent window "
            f"(weight {recent_weight:.2f})."
        )
    if type_match:
        reasons.append(
            f"Selected file type: {category} ({normalized_extension}; "
            f"weight {selected_type_weight:.2f})."
        )
    else:
        reasons.append(
            f"File type is not in the selected review set "
            f"(weight {selected_type_weight:.2f})."
        )
    reasons.append("Review priority only; this score is not a probability of wrongdoing.")
    return ScoreResult(score=score, reasons=tuple(reasons), category=category)
