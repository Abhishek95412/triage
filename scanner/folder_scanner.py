"""Read-only filesystem scanner for ordinary evidence folders."""

from __future__ import annotations

import logging
import math
import os
import stat
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from scanner.hash_utils import sha256_file
from scanner.risk_scoring import MODEL_VERSION, RULE_WEIGHTS, ScoreResult, score_finding

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class ScanConfig:
    """Controls recent-file flagging and scoring model version."""

    recent_days: int = 30
    model_version: str = MODEL_VERSION
    recent_weight: float = RULE_WEIGHTS["recently_modified"]
    selected_type_weight: float = RULE_WEIGHTS["selected_file_type"]

    def __post_init__(self) -> None:
        if not 1 <= self.recent_days <= 3650:
            raise ValueError("recent_days must be between 1 and 3650.")
        if self.model_version != MODEL_VERSION:
            raise ValueError(f"Unsupported scoring model version: {self.model_version}")
        weights = (self.recent_weight, self.selected_type_weight)
        if any(not math.isfinite(weight) or weight < 0 for weight in weights) or sum(weights) <= 0:
            raise ValueError("Rule weights must be finite, non-negative, and have a positive total.")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Finding:
    """Metadata, hash, and scored review indicators for one evidence file."""

    name: str
    extension: str
    full_path: str
    size_bytes: int
    created_at: str
    modified_at: str
    accessed_at: str
    sha256: str
    category: str
    score: int
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class ScanResult:
    """Findings and non-fatal per-file errors from one scan."""

    findings: tuple[Finding, ...]
    errors: tuple[str, ...]


def _iso_timestamp(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp, timezone.utc).isoformat()


def _created_timestamp(metadata: os.stat_result) -> str:
    created = getattr(metadata, "st_birthtime", metadata.st_ctime)
    return _iso_timestamp(created)


def _score_file(
    extension: str,
    modified_timestamp: float,
    cutoff: float,
    config: ScanConfig,
) -> ScoreResult:
    return score_finding(
        extension,
        modified_timestamp >= cutoff,
        recent_weight=config.recent_weight,
        selected_type_weight=config.selected_type_weight,
    )


def scan_folder(
    root: str | Path,
    config: ScanConfig | None = None,
    *,
    now: datetime | None = None,
) -> ScanResult:
    """Recursively inventory and hash regular files without writing to evidence."""
    config = config or ScanConfig()
    root_path = Path(root).resolve(strict=True)
    if not root_path.is_dir():
        raise ValueError("Evidence path must be a directory.")
    if root_path == Path(root_path.anchor):
        raise ValueError("Scanning a filesystem root is not allowed.")
    current_time = now or datetime.now(timezone.utc)
    cutoff = (current_time - timedelta(days=config.recent_days)).timestamp()
    findings: list[Finding] = []
    errors: list[str] = []

    def report_error(path: str, error: OSError) -> None:
        message = f"{path}: {error}"
        LOGGER.warning("Could not read evidence item %s: %s", path, error)
        errors.append(message)

    for current_root, dirs, filenames in os.walk(root_path, followlinks=False, onerror=lambda e: report_error(e.filename or str(root_path), e)):
        current_path = Path(current_root)
        dirs[:] = [
            name for name in dirs
            if not (current_path / name).is_symlink()
        ]
        for filename in filenames:
            file_path = current_path / filename
            try:
                if file_path.is_symlink():
                    continue
                metadata = file_path.stat(follow_symlinks=False)
                if not stat.S_ISREG(metadata.st_mode):
                    continue
                digest = sha256_file(file_path)
                extension = file_path.suffix.lower()
                scored = _score_file(extension, metadata.st_mtime, cutoff, config)
                findings.append(
                    Finding(
                        name=file_path.name,
                        extension=extension,
                        full_path=str(file_path),
                        size_bytes=metadata.st_size,
                        created_at=_created_timestamp(metadata),
                        modified_at=_iso_timestamp(metadata.st_mtime),
                        accessed_at=_iso_timestamp(metadata.st_atime),
                        sha256=digest,
                        category=scored.category,
                        score=scored.score,
                        reasons=scored.reasons,
                    )
                )
            except (OSError, PermissionError) as exc:
                report_error(str(file_path), exc)
    findings.sort(key=lambda finding: (-finding.score, finding.full_path.casefold()))
    return ScanResult(findings=tuple(findings), errors=tuple(errors))
