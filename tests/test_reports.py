from __future__ import annotations

from reports.reporting import build_pdf_report


def test_pdf_report_contains_valid_pdf_header() -> None:
    report = build_pdf_report(
        {
            "id": "test-case",
            "examiner_name": "Examiner",
            "description": "Routine evidence review",
            "evidence_path": "C:\\Evidence",
        },
        {
            "model_version": "weighted-rules-v1",
            "started_at": "2026-12-14T10:00:00+00:00",
            "ended_at": "2026-12-14T10:01:00+00:00",
            "input_hashes_json": "{}",
            "errors_json": "[]",
        },
        [
            {
                "score": 55,
                "category": "document",
                "full_path": "C:\\Evidence\\notes.pdf",
                "modified_at": "2026-12-14T09:00:00+00:00",
                "sha256": "a" * 64,
                "reasons_json": '["Selected file type: document."]',
                "review_status": "needs_review",
                "review_notes": "",
            }
        ],
        "1.0.0",
    )

    assert report.startswith(b"%PDF")
    assert len(report) > 500
