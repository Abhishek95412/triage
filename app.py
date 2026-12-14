"""Flask application factory and HTTP routes for ForensiScan."""

from __future__ import annotations

import csv
import io
import json
import logging
import os
import re
import secrets
import sqlite3
import uuid
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from typing import Any, Callable, TypeVar

from flask import (
    Flask,
    Response,
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from database.db import connect, init_db, transaction
from reports.reporting import build_pdf_report
from scanner.folder_scanner import ScanConfig, scan_folder

TOOL_VERSION = "1.0.0"
CASE_ID_PATTERN = re.compile(r"^[A-Fa-f0-9-]{36}$")
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{3,64}$")
F = TypeVar("F", bound=Callable[..., Any])


def _utc_now() -> str:
    """Return a timezone-aware ISO-8601 timestamp."""
    return datetime.now(timezone.utc).isoformat()


def _clean_text(value: str, *, limit: int, field: str) -> str:
    """Trim text and reject control characters and oversized values."""
    cleaned = value.strip()
    if not cleaned or len(cleaned) > limit:
        raise ValueError(f"{field} must be between 1 and {limit} characters.")
    if any(ord(char) < 32 and char not in "\t\n\r" for char in cleaned):
        raise ValueError(f"{field} contains unsupported control characters.")
    return cleaned


def _operator() -> str:
    return str(session.get("username", "system"))


def _audit(
    db: sqlite3.Connection,
    case_id: str | None,
    action: str,
    errors: str = "",
) -> None:
    db.execute(
        """INSERT INTO audit_log
           (case_id, operator, action, timestamp, tool_version, errors)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (case_id, _operator(), action, _utc_now(), TOOL_VERSION, errors[:4000]),
    )


def _ensure_database_outside_evidence(evidence_path: Path, database_path: str | Path) -> None:
    """Prevent application writes from occurring inside a selected evidence folder."""
    database = Path(database_path).resolve()
    try:
        database.relative_to(evidence_path.resolve())
    except ValueError:
        return
    raise ValueError("The application database is inside the evidence folder; choose another folder.")


def _csv_safe(value: Any) -> str:
    """Prevent spreadsheet applications from evaluating untrusted cells as formulas."""
    text = "" if value is None else str(value)
    if text.lstrip(" \t\r\n").startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


def _login_required(view: F) -> F:
    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        if "examiner_id" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped  # type: ignore[return-value]


def _get_case(db: sqlite3.Connection, case_id: str) -> sqlite3.Row:
    if not CASE_ID_PATTERN.fullmatch(case_id):
        abort(404)
    row = db.execute(
        """SELECT cases.*, examiners.username
           FROM cases JOIN examiners ON examiners.id = cases.examiner_id
           WHERE cases.id = ?""",
        (case_id,),
    ).fetchone()
    if row is None:
        abort(404)
    return row


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Create and configure the local ForensiScan web application."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("FORENSISCAN_SECRET_KEY") or secrets.token_urlsafe(32),
        DATABASE=str(Path(app.instance_path) / "forensiscan.sqlite3"),
        RECENT_DAYS=30,
        MAX_CONTENT_LENGTH=16 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if test_config:
        app.config.update(test_config)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    init_db(app.config["DATABASE"])
    app.logger.setLevel(logging.INFO)

    bootstrap_username = os.environ.get("FORENSISCAN_ADMIN_USERNAME")
    bootstrap_password = os.environ.get("FORENSISCAN_ADMIN_PASSWORD")
    if bootstrap_username and bootstrap_password:
        if not USERNAME_PATTERN.fullmatch(bootstrap_username) or len(bootstrap_password) < 12:
            raise RuntimeError(
                "Bootstrap credentials require a 3-64 character username and "
                "a password of at least 12 characters."
            )
        with connect(app.config["DATABASE"]) as db:
            db.execute(
                """INSERT OR IGNORE INTO examiners (username, password_hash, created_at)
                   VALUES (?, ?, ?)""",
                (bootstrap_username, generate_password_hash(bootstrap_password), _utc_now()),
            )

    @app.before_request
    def require_loopback() -> None:
        """Refuse requests not originating from the local machine."""
        remote_addr = request.remote_addr
        try:
            import ipaddress

            if remote_addr is None or not ipaddress.ip_address(remote_addr).is_loopback:
                abort(403)
        except ValueError:
            abort(403)

    @app.before_request
    def require_csrf_token() -> None:
        if request.method == "POST":
            expected = session.get("_csrf_token", "")
            supplied = request.form.get("csrf_token", "")
            if not expected or not supplied or not secrets.compare_digest(expected, supplied):
                abort(400)

    @app.context_processor
    def inject_tool_version() -> dict[str, str]:
        def csrf_token() -> str:
            token = session.get("_csrf_token")
            if token is None:
                token = secrets.token_urlsafe(32)
                session["_csrf_token"] = token
            return str(token)

        return {"tool_version": TOOL_VERSION, "csrf_token": csrf_token}

    @app.get("/")
    @_login_required
    def dashboard() -> str:
        with connect(app.config["DATABASE"]) as db:
            cases = db.execute(
                """SELECT c.*, COUNT(DISTINCT f.id) AS finding_count,
                          SUM(CASE WHEN f.review_status = 'needs_review' THEN 1 ELSE 0 END)
                              AS needs_review_count
                   FROM cases c
                   LEFT JOIN scan_runs s ON s.case_id = c.id AND s.status = 'complete'
                   LEFT JOIN findings f ON f.scan_run_id = s.id
                   GROUP BY c.id ORDER BY c.created_at DESC"""
            ).fetchall()
            counts = db.execute(
                """SELECT f.category, COUNT(*) AS count
                   FROM findings f
                   JOIN scan_runs s ON s.id = f.scan_run_id
                   WHERE s.status = 'complete'
                   GROUP BY f.category"""
            ).fetchall()
        return render_template("dashboard.html", cases=cases, counts=counts)

    @app.route("/login", methods=["GET", "POST"])
    def login() -> str | Response:
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            with connect(app.config["DATABASE"]) as db:
                examiner = db.execute(
                    "SELECT id, username, password_hash FROM examiners WHERE username = ?",
                    (username,),
                ).fetchone()
                if examiner and check_password_hash(examiner["password_hash"], password):
                    session.clear()
                    session["examiner_id"] = examiner["id"]
                    session["username"] = examiner["username"]
                    _audit(db, None, "login")
                    return redirect(url_for("dashboard"))
            flash("Invalid username or password.", "error")
        return render_template("login.html")

    @app.post("/logout")
    @_login_required
    def logout() -> Response:
        with connect(app.config["DATABASE"]) as db:
            _audit(db, None, "logout")
        session.clear()
        return redirect(url_for("login"))

    @app.route("/cases/new", methods=["GET", "POST"])
    @_login_required
    def new_case() -> str | Response:
        if request.method == "POST":
            try:
                examiner_name = _clean_text(
                    request.form.get("examiner_name", ""), limit=120, field="Examiner name"
                )
                description = _clean_text(
                    request.form.get("description", ""), limit=2000, field="Description"
                )
                raw_path = _clean_text(
                    request.form.get("evidence_path", ""), limit=2048, field="Evidence folder path"
                )
                if any(ord(char) < 32 for char in raw_path) or ".." in Path(raw_path).parts:
                    raise ValueError("Evidence folder path must not contain traversal components.")
                evidence_path = Path(raw_path).expanduser().resolve(strict=True)
                if not evidence_path.is_dir():
                    raise ValueError("Evidence folder path must point to an existing directory.")
                if evidence_path == Path(evidence_path.anchor):
                    raise ValueError("Scanning a filesystem root is not allowed.")
                _ensure_database_outside_evidence(evidence_path, app.config["DATABASE"])
                case_id = str(uuid.uuid4())
                with connect(app.config["DATABASE"]) as db, transaction(db):
                    db.execute(
                        """INSERT INTO cases
                           (id, examiner_id, examiner_name, description, evidence_path, created_at)
                           VALUES (?, ?, ?, ?, ?, ?)""",
                        (
                            case_id,
                            session["examiner_id"],
                            examiner_name,
                            description,
                            str(evidence_path),
                            _utc_now(),
                        ),
                    )
                    _audit(db, case_id, "case_created")
                flash("Case created. Evidence remains read-only.", "success")
                return redirect(url_for("case_findings", case_id=case_id))
            except (OSError, ValueError) as exc:
                flash(str(exc), "error")
        return render_template("new_case.html")

    @app.post("/cases/<case_id>/scan")
    @_login_required
    def scan_case(case_id: str) -> Response:
        try:
            config = ScanConfig(
                recent_days=int(request.form.get("recent_days", app.config["RECENT_DAYS"])),
                recent_weight=float(app.config.get("RECENT_WEIGHT", 0.45)),
                selected_type_weight=float(app.config.get("SELECTED_TYPE_WEIGHT", 0.55)),
            )
        except (TypeError, ValueError):
            abort(400)
        with connect(app.config["DATABASE"]) as db:
            case = _get_case(db, case_id)
            try:
                _ensure_database_outside_evidence(
                    Path(case["evidence_path"]), app.config["DATABASE"]
                )
            except ValueError:
                abort(400)
            run_id = str(uuid.uuid4())
            started_at = _utc_now()
            db.execute(
                """INSERT INTO scan_runs
                   (id, case_id, started_at, config_json, model_version,
                    input_hashes_json, errors_json, status)
                   VALUES (?, ?, ?, ?, ?, '{}', '[]', 'running')""",
                (run_id, case_id, started_at, json.dumps(config.to_dict()), config.model_version),
            )
            _audit(db, case_id, "scan_started")
        try:
            result = scan_folder(Path(case["evidence_path"]), config)
            ended_at = _utc_now()
            with connect(app.config["DATABASE"]) as db, transaction(db):
                db.executemany(
                    """INSERT INTO findings
                       (scan_run_id, name, extension, full_path, size_bytes, created_at,
                        modified_at, accessed_at, sha256, category, score, reasons_json)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    [
                        (
                            run_id,
                            item.name,
                            item.extension,
                            item.full_path,
                            item.size_bytes,
                            item.created_at,
                            item.modified_at,
                            item.accessed_at,
                            item.sha256,
                            item.category,
                            item.score,
                            json.dumps(item.reasons),
                        )
                        for item in result.findings
                    ],
                )
                db.execute(
                    """UPDATE scan_runs SET ended_at = ?, input_hashes_json = ?,
                              errors_json = ?, status = 'complete' WHERE id = ?""",
                    (
                        ended_at,
                        json.dumps(
                            {item.full_path: item.sha256 for item in result.findings},
                            sort_keys=True,
                        ),
                        json.dumps(result.errors),
                        run_id,
                    ),
                )
                _audit(
                    db,
                    case_id,
                    "scan_completed",
                    "\n".join(result.errors),
                )
            if result.errors:
                app.logger.warning("Scan %s completed with %s errors", run_id, len(result.errors))
            flash(
                f"Scan complete: {len(result.findings)} files recorded, "
                f"{len(result.errors)} read/permission errors.",
                "success",
            )
        except (OSError, ValueError) as exc:
            app.logger.exception("Scan failed for case %s", case_id)
            with connect(app.config["DATABASE"]) as db, transaction(db):
                db.execute(
                    """UPDATE scan_runs SET ended_at = ?, errors_json = ?, status = 'failed'
                       WHERE id = ?""",
                    (_utc_now(), json.dumps([str(exc)]), run_id),
                )
                _audit(db, case_id, "scan_failed", str(exc))
            flash("Scan failed. See the audit event for details.", "error")
        return redirect(url_for("case_findings", case_id=case_id))

    @app.get("/cases/<case_id>")
    @_login_required
    def case_findings(case_id: str) -> str:
        with connect(app.config["DATABASE"]) as db:
            case = _get_case(db, case_id)
            latest_run = db.execute(
                """SELECT * FROM scan_runs WHERE case_id = ? ORDER BY started_at DESC LIMIT 1""",
                (case_id,),
            ).fetchone()
            findings: list[dict[str, Any]] = []
            categories: list[sqlite3.Row] = []
            errors: list[str] = []
            scan_config = {"recent_days": app.config["RECENT_DAYS"]}
            if latest_run:
                scan_config = json.loads(latest_run["config_json"])
                rows = db.execute(
                    """SELECT * FROM findings WHERE scan_run_id = ?
                       ORDER BY score DESC, modified_at DESC, name COLLATE NOCASE""",
                    (latest_run["id"],),
                ).fetchall()
                findings = [dict(row) for row in rows]
                for item in findings:
                    item["reasons"] = json.loads(item["reasons_json"])
                categories = db.execute(
                    """SELECT category, COUNT(*) AS count FROM findings
                       WHERE scan_run_id = ? GROUP BY category""",
                    (latest_run["id"],),
                ).fetchall()
                errors = json.loads(latest_run["errors_json"])
        return render_template(
            "findings.html",
            case=case,
            scan=latest_run,
            findings=findings,
            categories=categories,
            errors=errors,
            scan_config=scan_config,
        )

    @app.post("/findings/<int:finding_id>/review")
    @_login_required
    def review_finding(finding_id: int) -> Response:
        status = request.form.get("review_status", "")
        notes = request.form.get("review_notes", "").strip()
        if status not in {"relevant", "not_relevant", "needs_review"} or len(notes) > 2000:
            abort(400)
        with connect(app.config["DATABASE"]) as db, transaction(db):
            finding = db.execute(
                """SELECT f.id, s.case_id FROM findings f
                   JOIN scan_runs s ON s.id = f.scan_run_id WHERE f.id = ?""",
                (finding_id,),
            ).fetchone()
            if finding is None:
                abort(404)
            db.execute(
                "UPDATE findings SET review_status = ?, review_notes = ? WHERE id = ?",
                (status, notes, finding_id),
            )
            _audit(db, finding["case_id"], f"finding_reviewed:{status}")
        return redirect(url_for("case_findings", case_id=finding["case_id"]))

    @app.get("/cases/<case_id>/export.csv")
    @_login_required
    def export_csv(case_id: str) -> Response:
        with connect(app.config["DATABASE"]) as db:
            case = _get_case(db, case_id)
            run = db.execute(
                "SELECT * FROM scan_runs WHERE case_id = ? ORDER BY started_at DESC LIMIT 1",
                (case_id,),
            ).fetchone()
            if run is None:
                abort(404)
            findings = db.execute(
                "SELECT * FROM findings WHERE scan_run_id = ? ORDER BY score DESC",
                (run["id"],),
            ).fetchall()
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(["ForensiScan report", TOOL_VERSION])
        writer.writerow(["Case ID", _csv_safe(case["id"])])
        writer.writerow(["Examiner", _csv_safe(case["examiner_name"])])
        writer.writerow(["Description", _csv_safe(case["description"])])
        writer.writerow(["Evidence folder", _csv_safe(case["evidence_path"])])
        writer.writerow(["Scan started", _csv_safe(run["started_at"])])
        writer.writerow(["Scan ended", _csv_safe(run["ended_at"] or "")])
        writer.writerow(["Input hashes", _csv_safe(run["input_hashes_json"])])
        writer.writerow(["Errors", _csv_safe(run["errors_json"])])
        writer.writerow(["Flagged items are leads for examiner review, not proof of wrongdoing."])
        writer.writerow([])
        writer.writerow(
            [
                "Name", "Extension", "Full path", "Size bytes", "Created", "Modified",
                "Accessed", "SHA-256", "Category", "Score", "Reasons", "Review status",
                "Review notes",
            ]
        )
        for item in findings:
            writer.writerow(
                [
                    _csv_safe(item["name"]), _csv_safe(item["extension"]),
                    _csv_safe(item["full_path"]), item["size_bytes"],
                    _csv_safe(item["created_at"]), _csv_safe(item["modified_at"]),
                    _csv_safe(item["accessed_at"]), _csv_safe(item["sha256"]),
                    _csv_safe(item["category"]), item["score"], _csv_safe(item["reasons_json"]),
                    _csv_safe(item["review_status"]), _csv_safe(item["review_notes"]),
                ]
            )
        return Response(
            output.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": f'attachment; filename="forensiscan-{case_id}.csv"'},
        )

    @app.get("/cases/<case_id>/export.pdf")
    @_login_required
    def export_pdf(case_id: str) -> Response:
        with connect(app.config["DATABASE"]) as db:
            case = _get_case(db, case_id)
            run = db.execute(
                "SELECT * FROM scan_runs WHERE case_id = ? ORDER BY started_at DESC LIMIT 1",
                (case_id,),
            ).fetchone()
            if run is None:
                abort(404)
            findings = db.execute(
                "SELECT * FROM findings WHERE scan_run_id = ? ORDER BY score DESC",
                (run["id"],),
            ).fetchall()
        pdf = build_pdf_report(dict(case), dict(run), [dict(row) for row in findings], TOOL_VERSION)
        return send_file(
            io.BytesIO(pdf),
            mimetype="application/pdf",
            as_attachment=True,
            download_name=f"forensiscan-{case_id}.pdf",
        )

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000, debug=False)
