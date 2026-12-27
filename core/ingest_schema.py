"""Additive schema; Core is the only SQLite owner."""
V7 = """
CREATE TABLE import_drafts(
 id TEXT PRIMARY KEY, source_key TEXT NOT NULL, revision INTEGER NOT NULL,
 state TEXT NOT NULL, signature TEXT NOT NULL, stable_since REAL NOT NULL,
 payload TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL);
CREATE INDEX import_source ON import_drafts(source_key,updated);
CREATE TABLE import_plans(
 draft_id TEXT NOT NULL REFERENCES import_drafts(id), revision INTEGER NOT NULL,
 hash TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(draft_id,revision));
CREATE TABLE import_jobs(
 id TEXT PRIMARY KEY, draft_id TEXT NOT NULL REFERENCES import_drafts(id),
 revision INTEGER NOT NULL, plan_hash TEXT NOT NULL, epoch TEXT NOT NULL,
 state TEXT NOT NULL, updated REAL NOT NULL, error TEXT,
 UNIQUE(draft_id,revision));
CREATE UNIQUE INDEX import_single_active ON import_jobs((1))
 WHERE state NOT IN ('completed','cancelled','failed','rolled_back');
CREATE TABLE import_reservations(
 path TEXT PRIMARY KEY, job_id TEXT NOT NULL REFERENCES import_jobs(id));
CREATE TABLE import_receipts(
 job_id TEXT PRIMARY KEY REFERENCES import_jobs(id), plan_hash TEXT NOT NULL,
 published TEXT NOT NULL, committed REAL NOT NULL);
CREATE TABLE import_events(
 job_id TEXT NOT NULL REFERENCES import_jobs(id), seq INTEGER NOT NULL,
 phase TEXT NOT NULL, at REAL NOT NULL, PRIMARY KEY(job_id,seq));
CREATE TABLE import_analysis(
 audio_identity TEXT NOT NULL, method TEXT NOT NULL, version TEXT NOT NULL,
 parameters TEXT NOT NULL, result TEXT NOT NULL, measured REAL NOT NULL,
 PRIMARY KEY(audio_identity,method,version,parameters));
"""
