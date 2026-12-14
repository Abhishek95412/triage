from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path

import pytest

from scanner.folder_scanner import ScanConfig, scan_folder
from scanner.hash_utils import sha256_file
from scanner.risk_scoring import score_finding


def test_sha256_file_reads_chunks(tmp_path: Path) -> None:
    evidence = tmp_path / "large.bin"
    payload = b"evidence" * 1000
    evidence.write_bytes(payload)

    assert sha256_file(evidence, chunk_size=17) == hashlib.sha256(payload).hexdigest()


def test_sha256_rejects_nonpositive_chunk_size(tmp_path: Path) -> None:
    evidence = tmp_path / "empty"
    evidence.write_bytes(b"")

    with pytest.raises(ValueError):
        sha256_file(evidence, chunk_size=0)


def test_scoring_is_normalized_and_explained() -> None:
    both = score_finding(".exe", recently_modified=True)
    recent_only = score_finding(".txt", recently_modified=True)
    older_type = score_finding(".pdf", recently_modified=False)

    assert (both.score, recent_only.score, older_type.score) == (100, 45, 55)
    assert both.category == "executable"
    assert all("weight" in reason for reason in both.reasons[:2])
    assert "not a probability" in both.reasons[-1]


def test_scoring_weights_are_configurable_and_normalized() -> None:
    result = score_finding(
        ".exe",
        recently_modified=True,
        recent_weight=3,
        selected_type_weight=1,
    )

    assert result.score == 100
    assert "weight 3.00" in result.reasons[0]
    assert score_finding(".txt", True, recent_weight=3, selected_type_weight=1).score == 75


def test_scan_config_rejects_invalid_weights() -> None:
    with pytest.raises(ValueError):
        ScanConfig(recent_weight=0, selected_type_weight=0)


def test_scan_hashes_regular_files_and_skips_symlinks(tmp_path: Path) -> None:
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    data = b"read-only evidence"
    item = evidence / "report.pdf"
    item.write_bytes(data)
    fixed_now = datetime(2026, 12, 14, tzinfo=timezone.utc)
    old_timestamp = fixed_now.timestamp() - 3 * 86400
    import os

    os.utime(item, (old_timestamp, old_timestamp))
    outside = tmp_path / "outside.txt"
    outside.write_text("outside", encoding="utf-8")
    try:
        (evidence / "linked.txt").symlink_to(outside)
    except (OSError, NotImplementedError):
        pass

    result = scan_folder(evidence, ScanConfig(recent_days=2), now=fixed_now)

    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.sha256 == hashlib.sha256(data).hexdigest()
    assert finding.category == "document"
    assert finding.score == 55
    assert "Not modified within" in finding.reasons[0]
    assert item.read_bytes() == data


def test_scan_rejects_filesystem_root(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="root"):
        scan_folder(Path(tmp_path.anchor))


def test_scan_config_validates_date_window() -> None:
    with pytest.raises(ValueError):
        ScanConfig(recent_days=0)
