# ForensiScan

ForensiScan is a local, read-only digital evidence triage MVP. It inventories regular files in a selected folder, records metadata and SHA-256 hashes, and ranks review leads using transparent weighted rules. **Flagged items are leads for examiner review, not proof of wrongdoing. Scores are review priorities, not probabilities.**

## Requirements and setup

- Python 3.11+
- Windows, macOS, or Linux

From this directory, create and activate a virtual environment, then install dependencies:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Set a strong local secret and bootstrap examiner credentials before first start:

```powershell
$env:FORENSISCAN_SECRET_KEY = "replace-with-a-long-random-secret"
$env:FORENSISCAN_ADMIN_USERNAME = "examiner"
$env:FORENSISCAN_ADMIN_PASSWORD = "replace-with-a-password-of-at-least-12-characters"
python -m app
```

Open `http://127.0.0.1:5000`. The app refuses non-loopback requests. The initial examiner is created only when the configured credentials are present; passwords are stored as Werkzeug password hashes. The SQLite database is placed in Flask's instance directory by default. Override its location for tests/deployments using app configuration.

## Using the MVP

1. Sign in with the bootstrap examiner credentials.
2. Create a case and provide an existing evidence folder path. Filesystem roots and traversal components are rejected.
3. Run a scan. Files are opened read-only; symbolic links are skipped. Unreadable items are recorded as scan errors and do not stop the rest of the scan.
4. Review the ranked findings, filter by name/path, type, modified date, or folder, and save a relevance status and notes.
5. Export the latest completed scan as CSV or PDF.

The default recent-modification window is 30 days and is configurable for every scan (1–3650 days); the app default is `RECENT_DAYS`. Model `weighted-rules-v1` normalizes two configurable weights (`RECENT_WEIGHT` and `SELECTED_TYPE_WEIGHT` app configuration) to 0–100; defaults are recently modified (45%) and selected file type (55%). Selected types include common executables, archives, and documents. Each finding stores both rule explanations; no score is a probability or conclusion.

## Evidence safety and audit

The scanner does not create, rename, or delete anything under an evidence path. It reads file metadata and contents only. Hashes are computed in chunks. The app stores case metadata, scan inputs/configuration, finding records, examiner decisions, and audit events in SQLite. Protect the local machine and database appropriately; reports contain sensitive paths and evidence details.

## Tests

```powershell
pytest
```

## Extension points

`scanner/` is the source-adapter boundary. Future browser, USB, deleted-file, or disk-image support should be implemented as separate adapters with their own safety and validation controls. They are intentionally not included in this MVP.
