PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS examiners (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cases (
    id TEXT PRIMARY KEY,
    examiner_id INTEGER NOT NULL REFERENCES examiners(id),
    examiner_name TEXT NOT NULL,
    description TEXT NOT NULL,
    evidence_path TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scan_runs (
    id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(id),
    started_at TEXT NOT NULL,
    ended_at TEXT,
    config_json TEXT NOT NULL,
    model_version TEXT NOT NULL,
    input_hashes_json TEXT NOT NULL,
    errors_json TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('running', 'complete', 'failed'))
);

CREATE TABLE IF NOT EXISTS findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_run_id TEXT NOT NULL REFERENCES scan_runs(id),
    name TEXT NOT NULL,
    extension TEXT NOT NULL,
    full_path TEXT NOT NULL,
    size_bytes INTEGER NOT NULL CHECK (size_bytes >= 0),
    created_at TEXT,
    modified_at TEXT,
    accessed_at TEXT,
    sha256 TEXT,
    category TEXT NOT NULL,
    score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100),
    reasons_json TEXT NOT NULL,
    review_status TEXT NOT NULL DEFAULT 'needs_review'
        CHECK (review_status IN ('relevant', 'not_relevant', 'needs_review')),
    review_notes TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id TEXT REFERENCES cases(id),
    operator TEXT NOT NULL,
    action TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    tool_version TEXT NOT NULL,
    errors TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_cases_created_at ON cases(created_at);
CREATE INDEX IF NOT EXISTS idx_scan_runs_case_started ON scan_runs(case_id, started_at);
CREATE INDEX IF NOT EXISTS idx_findings_scan_score ON findings(scan_run_id, score DESC);
