"""Persistent SQLite storage for projects, papers, jobs, Q&A history, and atomic extraction quota."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sqlite3
import threading
from typing import Any
import uuid

from app.config import APP_STATE_DB, MAX_EXTRACTED_PAPERS, PROJECTS_DIR, WORKSPACE_DIR
from app.security import QuotaExceededError


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class AppStorage:
    """Thread-safe persistent application store backed by SQLite WAL + project directories."""

    def __init__(
        self,
        db_path: Path = APP_STATE_DB,
        projects_dir: Path = PROJECTS_DIR,
        max_extracted_papers: int = MAX_EXTRACTED_PAPERS,
    ) -> None:
        self.db_path = Path(db_path).resolve()
        self.projects_dir = Path(projects_dir).resolve()
        # Never allow runtime overrides above the hard cap of 100.
        self.max_extracted_papers = max(1, min(100, int(max_extracted_papers)))
        self._lock = threading.RLock()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.projects_dir.mkdir(parents=True, exist_ok=True)
        self._init_db()
        self._recover_interrupted_jobs()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 30000")
        return conn

    def _init_db(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS projects (
                        project_id TEXT PRIMARY KEY,
                        name TEXT NOT NULL,
                        question TEXT NOT NULL DEFAULT '',
                        schema_sha256 TEXT,
                        schema_table_count INTEGER NOT NULL DEFAULT 0,
                        db_ready INTEGER NOT NULL DEFAULT 0,
                        db_paper_count INTEGER NOT NULL DEFAULT 0,
                        db_total_rows INTEGER NOT NULL DEFAULT 0,
                        db_fk_errors INTEGER NOT NULL DEFAULT 0,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS papers (
                        paper_id TEXT PRIMARY KEY,
                        project_id TEXT NOT NULL,
                        filename TEXT NOT NULL,
                        pdf_sha256 TEXT NOT NULL,
                        size_bytes INTEGER NOT NULL,
                        page_count INTEGER NOT NULL,
                        status TEXT NOT NULL DEFAULT 'uploaded',
                        extracted_rows INTEGER NOT NULL DEFAULT 0,
                        last_error TEXT,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        UNIQUE(project_id, pdf_sha256),
                        FOREIGN KEY(project_id) REFERENCES projects(project_id) ON DELETE CASCADE
                    );

                    -- Append-only global extraction ledger.
                    -- Every actual LLM extraction call consumes one immutable slot;
                    -- deleting papers, caches, or projects NEVER frees quota.
                    CREATE TABLE IF NOT EXISTS extraction_quota (
                        quota_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        project_id TEXT NOT NULL,
                        pdf_sha256 TEXT NOT NULL,
                        schema_sha256 TEXT NOT NULL,
                        filename TEXT NOT NULL,
                        status TEXT NOT NULL CHECK(status IN ('reserved', 'completed', 'failed')),
                        created_at TEXT NOT NULL,
                        completed_at TEXT
                    );

                    CREATE TABLE IF NOT EXISTS jobs (
                        job_id TEXT PRIMARY KEY,
                        project_id TEXT NOT NULL,
                        stage TEXT NOT NULL,
                        status TEXT NOT NULL,
                        progress REAL NOT NULL DEFAULT 0.0,
                        current_action TEXT NOT NULL DEFAULT '',
                        detail_json TEXT NOT NULL DEFAULT '{}',
                        logs_json TEXT NOT NULL DEFAULT '[]',
                        error TEXT,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        finished_at TEXT,
                        FOREIGN KEY(project_id) REFERENCES projects(project_id) ON DELETE CASCADE
                    );

                    CREATE TABLE IF NOT EXISTS qa_history (
                        qa_id TEXT PRIMARY KEY,
                        project_id TEXT NOT NULL,
                        question TEXT NOT NULL,
                        model TEXT NOT NULL,
                        answer_text TEXT NOT NULL,
                        claims_json TEXT NOT NULL DEFAULT '[]',
                        limitations_json TEXT NOT NULL DEFAULT '[]',
                        grounding_check_json TEXT NOT NULL DEFAULT '{}',
                        query_results_json TEXT NOT NULL DEFAULT '[]',
                        elapsed_seconds REAL NOT NULL DEFAULT 0.0,
                        created_at TEXT NOT NULL,
                        FOREIGN KEY(project_id) REFERENCES projects(project_id) ON DELETE CASCADE
                    );
                    """
                )
            finally:
                conn.close()

    def _recover_interrupted_jobs(self) -> None:
        """If the server was shut down mid-run, mark active jobs interrupted and release stale reservations."""
        now = utc_now()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(
                    """
                    UPDATE jobs
                    SET status = 'interrupted',
                        current_action = 'Interrupted by server restart. Already-extracted papers are saved; click Resume to continue.',
                        updated_at = ?,
                        finished_at = ?
                    WHERE status = 'running'
                    """,
                    (now, now),
                )
                conn.execute(
                    """
                    UPDATE papers
                    SET status = 'uploaded', updated_at = ?
                    WHERE status = 'extracting'
                    """,
                    (now,),
                )
                # Release in-flight reservations that never finished before crash.
                conn.execute(
                    """
                    UPDATE extraction_quota
                    SET status = 'failed', completed_at = ?
                    WHERE status = 'reserved'
                    """,
                    (now,),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
            finally:
                conn.close()

    # ------------------------------------------------------------------
    # Project directory helpers
    # ------------------------------------------------------------------
    def project_dir(self, project_id: str) -> Path:
        pdir = self.projects_dir / project_id
        pdir.mkdir(parents=True, exist_ok=True)
        return pdir

    def pdfs_dir(self, project_id: str) -> Path:
        d = self.project_dir(project_id) / "pdfs"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def cache_dir(self, project_id: str) -> Path:
        d = self.project_dir(project_id) / "cache"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def schema_path(self, project_id: str) -> Path:
        return self.project_dir(project_id) / "schema.json"

    def sqlite_path(self, project_id: str) -> Path:
        return self.project_dir(project_id) / "database.sqlite"

    def pdf_path(self, project_id: str, pdf_sha256: str) -> Path:
        return self.pdfs_dir(project_id) / f"{pdf_sha256}.pdf"

    # ------------------------------------------------------------------
    # Global 100-paper extraction quota ledger (atomic & bypass-proof)
    # ------------------------------------------------------------------
    def get_quota_status(self) -> dict[str, Any]:
        with self._lock:
            conn = self._connect()
            try:
                completed = int(
                    conn.execute(
                        "SELECT COUNT(*) FROM extraction_quota WHERE status = 'completed'"
                    ).fetchone()[0]
                )
                reserved = int(
                    conn.execute(
                        "SELECT COUNT(*) FROM extraction_quota WHERE status = 'reserved'"
                    ).fetchone()[0]
                )
                used = completed + reserved
                return {
                    "used": used,
                    "completed": completed,
                    "reserved": reserved,
                    "limit": self.max_extracted_papers,
                    "remaining": max(0, self.max_extracted_papers - used),
                }
            finally:
                conn.close()

    def is_extraction_already_recorded(
        self, project_id: str, pdf_sha256: str, schema_sha256: str
    ) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    """
                    SELECT status FROM extraction_quota
                    WHERE project_id = ? AND pdf_sha256 = ? AND schema_sha256 = ?
                    """,
                    (project_id, pdf_sha256, schema_sha256),
                ).fetchone()
                return bool(row and row["status"] == "completed")
            finally:
                conn.close()

    def reserve_extraction_slot(
        self, project_id: str, pdf_sha256: str, schema_sha256: str, filename: str
    ) -> int:
        """Atomically check and reserve 1 extraction slot before any LLM extraction call.

        Returns the new quota_id row ID. Raises QuotaExceededError if reserved + completed >= limit.
        """
        now = utc_now()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                used = int(
                    conn.execute(
                        "SELECT COUNT(*) FROM extraction_quota WHERE status IN ('reserved', 'completed')"
                    ).fetchone()[0]
                )
                if used >= self.max_extracted_papers:
                    conn.execute("ROLLBACK")
                    raise QuotaExceededError(
                        f"Extraction limit reached ({used}/{self.max_extracted_papers} papers). "
                        "No further LLM extractions are permitted under this demo quota."
                    )

                cur = conn.execute(
                    """
                    INSERT INTO extraction_quota (project_id, pdf_sha256, schema_sha256, filename, status, created_at)
                    VALUES (?, ?, ?, ?, 'reserved', ?)
                    """,
                    (project_id, pdf_sha256, schema_sha256, filename, now),
                )
                quota_id = int(cur.lastrowid)
                conn.execute("COMMIT")
                return quota_id
            except QuotaExceededError:
                raise
            except Exception:
                try:
                    conn.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
                raise
            finally:
                conn.close()

    def finalize_extraction_slot(self, quota_id: int, succeeded: bool) -> None:
        now = utc_now()
        new_status = "completed" if succeeded else "failed"
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(
                    """
                    UPDATE extraction_quota
                    SET status = ?, completed_at = ?
                    WHERE quota_id = ?
                    """,
                    (new_status, now, int(quota_id)),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
            finally:
                conn.close()

    # ------------------------------------------------------------------
    # Projects CRUD
    # ------------------------------------------------------------------
    def create_project(self, name: str, question: str = "") -> dict[str, Any]:
        project_id = uuid.uuid4().hex[:12]
        now = utc_now()
        clean_name = (name or "Untitled Research Project").strip()[:140]
        clean_q = (question or "").strip()[:2000]
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(
                    """
                    INSERT INTO projects (project_id, name, question, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (project_id, clean_name, clean_q, now, now),
                )
                conn.execute("COMMIT")
            finally:
                conn.close()
        self.project_dir(project_id)
        return self.get_project(project_id)  # type: ignore[return-value]

    def update_project(self, project_id: str, name: str | None = None, question: str | None = None) -> dict[str, Any]:
        now = utc_now()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                row = conn.execute("SELECT * FROM projects WHERE project_id = ?", (project_id,)).fetchone()
                if not row:
                    conn.execute("ROLLBACK")
                    raise KeyError(f"Project not found: {project_id}")
                new_name = row["name"] if name is None else (name.strip()[:140] or row["name"])
                new_q = row["question"] if question is None else question.strip()[:2000]
                conn.execute(
                    "UPDATE projects SET name = ?, question = ?, updated_at = ? WHERE project_id = ?",
                    (new_name, new_q, now, project_id),
                )
                conn.execute("COMMIT")
            finally:
                conn.close()
        return self.get_project(project_id)  # type: ignore[return-value]

    def update_project_artifacts(
        self,
        project_id: str,
        *,
        schema_sha256: str | None = None,
        schema_table_count: int | None = None,
        db_ready: bool | None = None,
        db_paper_count: int | None = None,
        db_total_rows: int | None = None,
        db_fk_errors: int | None = None,
    ) -> None:
        now = utc_now()
        fields: list[str] = ["updated_at = ?"]
        values: list[Any] = [now]
        if schema_sha256 is not None:
            fields.append("schema_sha256 = ?")
            values.append(schema_sha256)
        if schema_table_count is not None:
            fields.append("schema_table_count = ?")
            values.append(int(schema_table_count))
        if db_ready is not None:
            fields.append("db_ready = ?")
            values.append(1 if db_ready else 0)
        if db_paper_count is not None:
            fields.append("db_paper_count = ?")
            values.append(int(db_paper_count))
        if db_total_rows is not None:
            fields.append("db_total_rows = ?")
            values.append(int(db_total_rows))
        if db_fk_errors is not None:
            fields.append("db_fk_errors = ?")
            values.append(int(db_fk_errors))
        values.append(project_id)
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(f"UPDATE projects SET {', '.join(fields)} WHERE project_id = ?", values)
                conn.execute("COMMIT")
            finally:
                conn.close()

    def list_projects(self) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    """
                    SELECT p.*,
                           (SELECT COUNT(*) FROM papers pa WHERE pa.project_id = p.project_id) AS paper_count,
                           (SELECT COUNT(*) FROM papers pa WHERE pa.project_id = p.project_id AND pa.status = 'extracted') AS extracted_count,
                           (SELECT COUNT(*) FROM qa_history q WHERE q.project_id = p.project_id) AS qa_count
                    FROM projects p
                    ORDER BY p.updated_at DESC
                    """
                ).fetchall()
                return [self._hydrate_project(dict(r)) for r in rows]
            finally:
                conn.close()

    def get_project(self, project_id: str) -> dict[str, Any] | None:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    """
                    SELECT p.*,
                           (SELECT COUNT(*) FROM papers pa WHERE pa.project_id = p.project_id) AS paper_count,
                           (SELECT COUNT(*) FROM papers pa WHERE pa.project_id = p.project_id AND pa.status = 'extracted') AS extracted_count,
                           (SELECT COUNT(*) FROM qa_history q WHERE q.project_id = p.project_id) AS qa_count
                    FROM projects p
                    WHERE p.project_id = ?
                    """,
                    (project_id,),
                ).fetchone()
                if not row:
                    return None
                return self._hydrate_project(dict(row))
            finally:
                conn.close()

    def _hydrate_project(self, proj: dict[str, Any]) -> dict[str, Any]:
        pid = proj["project_id"]
        proj["db_ready"] = bool(proj["db_ready"]) and self.sqlite_path(pid).is_file()
        proj["has_schema"] = self.schema_path(pid).is_file()
        return proj

    def delete_project(self, project_id: str) -> bool:
        """Delete project files and metadata while preserving extraction_quota records."""
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                cur = conn.execute("DELETE FROM projects WHERE project_id = ?", (project_id,))
                conn.execute("COMMIT")
                deleted = cur.rowcount > 0
            finally:
                conn.close()
        if deleted:
            pdir = self.projects_dir / project_id
            if pdir.exists():
                shutil.rmtree(pdir, ignore_errors=True)
        return deleted

    # ------------------------------------------------------------------
    # Papers CRUD
    # ------------------------------------------------------------------
    def add_paper(
        self,
        project_id: str,
        filename: str,
        pdf_sha256: str,
        size_bytes: int,
        page_count: int,
        raw_bytes: bytes,
    ) -> tuple[dict[str, Any], bool]:
        """Store PDF on disk and register in DB. Returns (paper_dict, created_new)."""
        now = utc_now()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                existing = conn.execute(
                    "SELECT * FROM papers WHERE project_id = ? AND pdf_sha256 = ?",
                    (project_id, pdf_sha256),
                ).fetchone()
                if existing:
                    conn.execute("COMMIT")
                    return dict(existing), False

                current_count = int(
                    conn.execute(
                        "SELECT COUNT(*) FROM papers WHERE project_id = ?", (project_id,)
                    ).fetchone()[0]
                )
                if current_count >= self.max_extracted_papers:
                    conn.execute("ROLLBACK")
                    raise QuotaExceededError(
                        f"A project can hold at most {self.max_extracted_papers} papers."
                    )

                paper_id = uuid.uuid4().hex[:12]
                dest = self.pdf_path(project_id, pdf_sha256)
                dest.write_bytes(raw_bytes)
                conn.execute(
                    """
                    INSERT INTO papers (
                        paper_id, project_id, filename, pdf_sha256,
                        size_bytes, page_count, status, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 'uploaded', ?, ?)
                    """,
                    (paper_id, project_id, filename, pdf_sha256, size_bytes, page_count, now, now),
                )
                conn.execute("UPDATE projects SET updated_at = ? WHERE project_id = ?", (now, project_id))
                conn.execute("COMMIT")
                row = conn.execute("SELECT * FROM papers WHERE paper_id = ?", (paper_id,)).fetchone()
                return dict(row), True
            except Exception:
                try:
                    conn.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
                raise
            finally:
                conn.close()

    def list_papers(self, project_id: str) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    "SELECT * FROM papers WHERE project_id = ? ORDER BY created_at ASC",
                    (project_id,),
                ).fetchall()
                return [dict(r) for r in rows]
            finally:
                conn.close()

    def get_paper(self, project_id: str, paper_id: str) -> dict[str, Any] | None:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT * FROM papers WHERE project_id = ? AND paper_id = ?",
                    (project_id, paper_id),
                ).fetchone()
                return dict(row) if row else None
            finally:
                conn.close()

    def update_paper_status(
        self,
        paper_id: str,
        status: str,
        extracted_rows: int | None = None,
        last_error: str | None = None,
    ) -> None:
        now = utc_now()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                if extracted_rows is not None:
                    conn.execute(
                        """
                        UPDATE papers
                        SET status = ?, extracted_rows = ?, last_error = ?, updated_at = ?
                        WHERE paper_id = ?
                        """,
                        (status, int(extracted_rows), last_error, now, paper_id),
                    )
                else:
                    conn.execute(
                        """
                        UPDATE papers
                        SET status = ?, last_error = ?, updated_at = ?
                        WHERE paper_id = ?
                        """,
                        (status, last_error, now, paper_id),
                    )
                conn.execute("COMMIT")
            finally:
                conn.close()

    def delete_paper(self, project_id: str, paper_id: str) -> bool:
        """Delete a paper from the project (does NOT refund global extraction quota)."""
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                row = conn.execute(
                    "SELECT pdf_sha256 FROM papers WHERE project_id = ? AND paper_id = ?",
                    (project_id, paper_id),
                ).fetchone()
                if not row:
                    conn.execute("ROLLBACK")
                    return False
                pdf_sha = row["pdf_sha256"]
                conn.execute("DELETE FROM papers WHERE paper_id = ?", (paper_id,))
                conn.execute("UPDATE projects SET updated_at = ? WHERE project_id = ?", (utc_now(), project_id))
                conn.execute("COMMIT")
            finally:
                conn.close()
        self.pdf_path(project_id, pdf_sha).unlink(missing_ok=True)
        return True

    # ------------------------------------------------------------------
    # Jobs & Logs
    # ------------------------------------------------------------------
    def create_job(self, project_id: str, stage: str, current_action: str = "") -> dict[str, Any]:
        job_id = uuid.uuid4().hex[:12]
        now = utc_now()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(
                    """
                    INSERT INTO jobs (job_id, project_id, stage, status, progress, current_action, created_at, updated_at)
                    VALUES (?, ?, ?, 'running', 0.0, ?, ?, ?)
                    """,
                    (job_id, project_id, stage, current_action, now, now),
                )
                conn.execute("COMMIT")
                row = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
                return self._hydrate_job(dict(row))
            finally:
                conn.close()

    def update_job(
        self,
        job_id: str,
        *,
        status: str | None = None,
        progress: float | None = None,
        current_action: str | None = None,
        detail: dict[str, Any] | None = None,
        append_log: str | None = None,
        error: str | None = None,
        finished: bool = False,
    ) -> dict[str, Any]:
        now = utc_now()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                row = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
                if not row:
                    conn.execute("ROLLBACK")
                    raise KeyError(f"Job not found: {job_id}")
                logs = json.loads(row["logs_json"] or "[]")
                if append_log:
                    logs.append({"ts": now, "msg": append_log})
                    if len(logs) > 250:
                        logs = logs[-250:]
                new_detail = json.loads(row["detail_json"] or "{}")
                if detail:
                    new_detail.update(detail)
                new_status = status if status is not None else row["status"]
                new_prog = float(progress) if progress is not None else float(row["progress"])
                new_action = current_action if current_action is not None else row["current_action"]
                new_error = error if error is not None else row["error"]
                fin = now if finished else row["finished_at"]
                conn.execute(
                    """
                    UPDATE jobs
                    SET status = ?, progress = ?, current_action = ?,
                        detail_json = ?, logs_json = ?, error = ?,
                        updated_at = ?, finished_at = ?
                    WHERE job_id = ?
                    """,
                    (
                        new_status,
                        max(0.0, min(100.0, new_prog)),
                        new_action,
                        json.dumps(new_detail, ensure_ascii=False),
                        json.dumps(logs, ensure_ascii=False),
                        new_error,
                        now,
                        fin,
                        job_id,
                    ),
                )
                conn.execute("COMMIT")
                updated = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
                return self._hydrate_job(dict(updated))
            finally:
                conn.close()

    def list_jobs(self, project_id: str, limit: int = 15) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    "SELECT * FROM jobs WHERE project_id = ? ORDER BY created_at DESC LIMIT ?",
                    (project_id, limit),
                ).fetchall()
                return [self._hydrate_job(dict(r)) for r in rows]
            finally:
                conn.close()

    def get_latest_job(self, project_id: str) -> dict[str, Any] | None:
        jobs = self.list_jobs(project_id, limit=1)
        return jobs[0] if jobs else None

    @staticmethod
    def _hydrate_job(job: dict[str, Any]) -> dict[str, Any]:
        job["detail"] = json.loads(job.pop("detail_json", "{}") or "{}")
        job["logs"] = json.loads(job.pop("logs_json", "[]") or "[]")
        return job

    # ------------------------------------------------------------------
    # Q&A History
    # ------------------------------------------------------------------
    def save_qa(
        self,
        project_id: str,
        question: str,
        model: str,
        answer_text: str,
        claims: list[dict[str, Any]],
        limitations: list[str],
        grounding_check: dict[str, Any],
        query_results: list[dict[str, Any]],
        elapsed_seconds: float,
    ) -> dict[str, Any]:
        qa_id = uuid.uuid4().hex[:12]
        now = utc_now()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(
                    """
                    INSERT INTO qa_history (
                        qa_id, project_id, question, model, answer_text,
                        claims_json, limitations_json, grounding_check_json,
                        query_results_json, elapsed_seconds, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        qa_id,
                        project_id,
                        question,
                        model,
                        answer_text,
                        json.dumps(claims, ensure_ascii=False),
                        json.dumps(limitations, ensure_ascii=False),
                        json.dumps(grounding_check, ensure_ascii=False),
                        json.dumps(query_results, ensure_ascii=False, default=str),
                        round(float(elapsed_seconds), 2),
                        now,
                    ),
                )
                conn.execute("UPDATE projects SET updated_at = ? WHERE project_id = ?", (now, project_id))
                conn.execute("COMMIT")
                row = conn.execute("SELECT * FROM qa_history WHERE qa_id = ?", (qa_id,)).fetchone()
                return self._hydrate_qa(dict(row))
            finally:
                conn.close()

    def list_qa(self, project_id: str, limit: int = 30) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    "SELECT * FROM qa_history WHERE project_id = ? ORDER BY created_at DESC LIMIT ?",
                    (project_id, limit),
                ).fetchall()
                return [self._hydrate_qa(dict(r)) for r in rows]
            finally:
                conn.close()

    @staticmethod
    def _hydrate_qa(qa: dict[str, Any]) -> dict[str, Any]:
        qa["claims"] = json.loads(qa.pop("claims_json", "[]") or "[]")
        qa["limitations"] = json.loads(qa.pop("limitations_json", "[]") or "[]")
        qa["grounding_check"] = json.loads(qa.pop("grounding_check_json", "{}") or "{}")
        qa["query_results"] = json.loads(qa.pop("query_results_json", "[]") or "[]")
        return qa


storage = AppStorage()
