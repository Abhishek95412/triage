from __future__ import annotations

import sqlite3
from pathlib import Path

from app import create_app


def _csrf_token(client) -> str:
    with client.session_transaction() as current_session:
        return current_session["_csrf_token"]


def test_case_scan_review_and_exports(tmp_path: Path, monkeypatch) -> None:
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    (evidence / "notes.pdf").write_bytes(b"sample evidence")
    database = tmp_path / "forensiscan.sqlite3"
    monkeypatch.setenv("FORENSISCAN_ADMIN_USERNAME", "examiner")
    monkeypatch.setenv("FORENSISCAN_ADMIN_PASSWORD", "long-enough-password")
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "DATABASE": str(database),
        }
    )
    client = app.test_client()

    client.get("/login")
    login = client.post(
        "/login",
        data={
            "username": "examiner",
            "password": "long-enough-password",
            "csrf_token": _csrf_token(client),
        },
    )
    assert login.status_code == 302
    client.get("/")
    created = client.post(
        "/cases/new",
        data={
            "examiner_name": "Test Examiner",
            "description": "Routine review",
            "evidence_path": str(evidence),
            "csrf_token": _csrf_token(client),
        },
        follow_redirects=False,
    )
    assert created.status_code == 302
    case_id = created.headers["Location"].rstrip("/").split("/")[-1]

    scanned = client.post(
        f"/cases/{case_id}/scan",
        data={"recent_days": "30", "csrf_token": _csrf_token(client)},
        follow_redirects=False,
    )
    assert scanned.status_code == 302
    findings = client.get(f"/cases/{case_id}")
    assert findings.status_code == 200
    assert b"notes.pdf" in findings.data
    assert b"not a probability" in findings.data

    with sqlite3.connect(database) as db:
        finding_id = db.execute("SELECT id FROM findings").fetchone()[0]
    reviewed = client.post(
        f"/findings/{finding_id}/review",
        data={
            "review_status": "relevant",
            "review_notes": "Retain for review",
            "csrf_token": _csrf_token(client),
        },
    )
    assert reviewed.status_code == 302

    csv_report = client.get(f"/cases/{case_id}/export.csv")
    pdf_report = client.get(f"/cases/{case_id}/export.pdf")
    assert csv_report.status_code == 200
    assert b"leads for examiner review, not proof of wrongdoing" in csv_report.data
    assert pdf_report.status_code == 200
    assert pdf_report.data.startswith(b"%PDF")

    with sqlite3.connect(database) as db:
        review_status = db.execute(
            "SELECT review_status FROM findings WHERE id = ?", (finding_id,)
        ).fetchone()[0]
        audit_count = db.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
    assert review_status == "relevant"
    assert audit_count >= 4


def test_app_refuses_non_loopback_requests(tmp_path: Path) -> None:
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "DATABASE": str(tmp_path / "forensiscan.sqlite3"),
        }
    )
    response = app.test_client().get("/", environ_base={"REMOTE_ADDR": "192.0.2.1"})

    assert response.status_code == 403
