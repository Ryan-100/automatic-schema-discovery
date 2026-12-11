"""FastAPI web server for the Literature-to-Database Scientific Research Prototype."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.config import DEFAULT_CONCURRENCY, MAX_CONCURRENCY, runtime_config
from app.jobs import JobManager
from app.pipeline import (
    ReadOnlyDatabase,
    quote_ident,
    run_stage1_schema_discovery,
    run_stage2_populate_database,
    run_stage3_grounded_qa,
)
from app.security import QuotaExceededError, SecurityValidationError, validate_and_inspect_pdf
from app.storage import AppStorage, storage as default_storage

STATIC_DIR = Path(__file__).resolve().parent / "static"


class ProjectCreateBody(BaseModel):
    name: str = Field(..., min_length=1, max_length=140)
    question: str = Field(default="", max_length=2000)


class ProjectUpdateBody(BaseModel):
    name: str | None = Field(default=None, max_length=140)
    question: str | None = Field(default=None, max_length=2000)


class ConfigUpdateBody(BaseModel):
    api_key: str | None = None
    base_url: str | None = None
    model: str | None = None


class Stage2Body(BaseModel):
    concurrency: int = Field(default=DEFAULT_CONCURRENCY, ge=1, le=MAX_CONCURRENCY)


class SqlQueryBody(BaseModel):
    sql: str = Field(..., min_length=1, max_length=12000)


class QaAskBody(BaseModel):
    question: str = Field(..., min_length=2, max_length=2000)


def create_app(app_storage: AppStorage | None = None) -> FastAPI:
    store = app_storage or default_storage
    jobs = JobManager(store)

    api = FastAPI(
        title="Lit2DB: Automatic Scientific Schema Discovery",
        version="0.3.0",
    )

    if STATIC_DIR.is_dir():
        api.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    # ------------------------------------------------------------------
    # UI & Health / Config
    # ------------------------------------------------------------------
    @api.get("/")
    async def serve_index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @api.get("/api/health")
    async def health() -> dict[str, Any]:
        return {"ok": True, "quota": store.get_quota_status()}

    @api.get("/api/config")
    async def get_config() -> dict[str, Any]:
        data = runtime_config.public_dict()
        data["quota"] = store.get_quota_status()
        return data

    @api.post("/api/config")
    async def update_config(body: ConfigUpdateBody) -> dict[str, Any]:
        runtime_config.update(api_key=body.api_key, base_url=body.base_url, model=body.model)
        data = runtime_config.public_dict()
        data["quota"] = store.get_quota_status()
        return data

    # ------------------------------------------------------------------
    # Projects
    # ------------------------------------------------------------------
    @api.get("/api/projects")
    async def list_projects() -> dict[str, Any]:
        return {
            "projects": store.list_projects(),
            "quota": store.get_quota_status(),
        }

    @api.post("/api/projects")
    async def create_project(body: ProjectCreateBody) -> dict[str, Any]:
        proj = store.create_project(body.name, body.question)
        return {"project": proj, "quota": store.get_quota_status()}

    @api.get("/api/projects/{project_id}")
    async def get_project_detail(project_id: str) -> dict[str, Any]:
        proj = store.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Project not found.")
        schema_doc = None
        s_path = store.schema_path(project_id)
        if s_path.is_file():
            try:
                schema_doc = json.loads(s_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                schema_doc = None
        return {
            "project": proj,
            "papers": store.list_papers(project_id),
            "schema": schema_doc,
            "jobs": store.list_jobs(project_id, limit=10),
            "qa_history": store.list_qa(project_id, limit=30),
            "quota": store.get_quota_status(),
        }

    @api.patch("/api/projects/{project_id}")
    async def update_project(project_id: str, body: ProjectUpdateBody) -> dict[str, Any]:
        try:
            proj = store.update_project(project_id, name=body.name, question=body.question)
        except KeyError:
            raise HTTPException(status_code=404, detail="Project not found.")
        return {"project": proj}

    @api.delete("/api/projects/{project_id}")
    async def delete_project(project_id: str) -> dict[str, Any]:
        if jobs.is_build_running(project_id):
            raise HTTPException(status_code=409, detail="Cancel the active job before deleting this project.")
        deleted = store.delete_project(project_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Project not found.")
        return {"deleted": True, "quota": store.get_quota_status()}

    # ------------------------------------------------------------------
    # Papers Upload, Preview, Delete
    # ------------------------------------------------------------------
    @api.post("/api/projects/{project_id}/papers")
    async def upload_papers(project_id: str, files: list[UploadFile] = File(...)) -> dict[str, Any]:
        proj = store.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Project not found.")
        if not files:
            raise HTTPException(status_code=400, detail="No files provided.")

        added: list[dict[str, Any]] = []
        duplicates: list[str] = []
        rejected: list[dict[str, str]] = []

        for upload in files:
            raw_name = upload.filename or "paper.pdf"
            try:
                raw_bytes = await upload.read()
                info = validate_and_inspect_pdf(raw_bytes, raw_name)
                paper, created = store.add_paper(
                    project_id=project_id,
                    filename=info["safe_filename"],
                    pdf_sha256=info["sha256"],
                    size_bytes=info["size_bytes"],
                    page_count=info["page_count"],
                    raw_bytes=raw_bytes,
                )
                if created:
                    added.append(paper)
                else:
                    duplicates.append(info["safe_filename"])
            except (SecurityValidationError, QuotaExceededError) as exc:
                rejected.append({"filename": raw_name, "reason": str(exc)})
            finally:
                await upload.close()

        jobs.broadcast(
            project_id,
            "state_refresh",
            {"project": store.get_project(project_id), "quota": store.get_quota_status()},
        )
        return {
            "added": added,
            "duplicates": duplicates,
            "rejected": rejected,
            "papers": store.list_papers(project_id),
            "quota": store.get_quota_status(),
        }

    @api.get("/api/projects/{project_id}/papers/{paper_id}/pdf")
    async def view_paper_pdf(project_id: str, paper_id: str) -> FileResponse:
        paper = store.get_paper(project_id, paper_id)
        if not paper:
            raise HTTPException(status_code=404, detail="Paper not found.")
        pdf_path = store.pdf_path(project_id, paper["pdf_sha256"])
        if not pdf_path.is_file():
            raise HTTPException(status_code=404, detail="Stored PDF file not found on disk.")
        return FileResponse(
            pdf_path,
            media_type="application/pdf",
            headers={"Content-Disposition": f'inline; filename="{paper["filename"]}"'},
        )

    @api.delete("/api/projects/{project_id}/papers/{paper_id}")
    async def delete_paper(project_id: str, paper_id: str) -> dict[str, Any]:
        if jobs.is_build_running(project_id):
            raise HTTPException(status_code=409, detail="Cancel the active job before removing papers.")
        ok = store.delete_paper(project_id, paper_id)
        if not ok:
            raise HTTPException(status_code=404, detail="Paper not found.")
        return {"deleted": True, "papers": store.list_papers(project_id), "quota": store.get_quota_status()}

    # ------------------------------------------------------------------
    # Pipeline Actions (Stage 1, Stage 2, Cancel, SSE)
    # ------------------------------------------------------------------
    @api.post("/api/projects/{project_id}/stage1")
    async def trigger_stage1(project_id: str) -> dict[str, Any]:
        proj = store.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Project not found.")
        if not store.list_papers(project_id):
            raise HTTPException(status_code=400, detail="Upload at least one PDF first.")
        if not runtime_config.api_key:
            raise HTTPException(status_code=400, detail="API key is not configured. Open API Settings or set .env.")

        api_key = runtime_config.api_key
        base_url = runtime_config.base_url
        model = runtime_config.model

        try:
            job = jobs.start_job(
                project_id=project_id,
                stage="stage1",
                initial_action="Stage 1: Preparing paper digests...",
                worker_fn=lambda on_prog, cancel_ev: run_stage1_schema_discovery(
                    storage=store,
                    project_id=project_id,
                    base_url=base_url,
                    api_key=api_key,
                    model=model,
                    on_progress=on_prog,
                    cancel_event=cancel_ev,
                ),
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=409, detail=str(exc))
        return {"job": job}

    @api.post("/api/projects/{project_id}/stage2")
    async def trigger_stage2(project_id: str, body: Stage2Body | None = None) -> dict[str, Any]:
        proj = store.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Project not found.")
        if not store.schema_path(project_id).is_file():
            raise HTTPException(status_code=400, detail="Discover a schema (Stage 1) first.")
        if not store.list_papers(project_id):
            raise HTTPException(status_code=400, detail="Upload at least one PDF first.")
        if not runtime_config.api_key:
            raise HTTPException(status_code=400, detail="API key is not configured. Open API Settings or set .env.")

        quota = store.get_quota_status()
        if quota["remaining"] <= 0:
            # Allow if ALL papers are already cached under this schema; otherwise block fast with 403.
            schema_sha = proj.get("schema_sha256") or ""
            extract_dir = store.cache_dir(project_id) / "extractions" / schema_sha[:12]
            uncached = [
                p for p in store.list_papers(project_id)
                if not (extract_dir / f"{p['pdf_sha256']}.json").is_file()
            ]
            if uncached:
                raise HTTPException(
                    status_code=403,
                    detail=(
                        f"Extraction limit reached ({quota['used']}/{quota['limit']} papers). "
                        "No further LLM extractions are permitted under this demo quota."
                    ),
                )

        concurrency = body.concurrency if body else DEFAULT_CONCURRENCY
        api_key = runtime_config.api_key
        base_url = runtime_config.base_url
        model = runtime_config.model

        try:
            job = jobs.start_job(
                project_id=project_id,
                stage="stage2",
                initial_action="Stage 2: Queuing papers for extraction...",
                worker_fn=lambda on_prog, cancel_ev: run_stage2_populate_database(
                    storage=store,
                    project_id=project_id,
                    base_url=base_url,
                    api_key=api_key,
                    model=model,
                    concurrency=concurrency,
                    on_progress=on_prog,
                    cancel_event=cancel_ev,
                ),
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=409, detail=str(exc))
        return {"job": job}

    @api.post("/api/projects/{project_id}/cancel")
    async def cancel_job(project_id: str) -> dict[str, Any]:
        cancelled = jobs.cancel_project_jobs(project_id)
        return {"cancelled": cancelled}

    @api.get("/api/projects/{project_id}/events")
    async def stream_project_events(project_id: str) -> StreamingResponse:
        if not store.get_project(project_id):
            raise HTTPException(status_code=404, detail="Project not found.")
        loop = asyncio.get_running_loop()
        queue = jobs.subscribe(project_id, loop)

        async def event_generator():
            try:
                latest = store.get_latest_job(project_id)
                init_payload = {
                    "project": store.get_project(project_id),
                    "latest_job": latest,
                    "quota": store.get_quota_status(),
                }
                yield f"event: connected\ndata: {json.dumps(init_payload, default=str)}\n\n"
                while True:
                    try:
                        msg = await asyncio.wait_for(queue.get(), timeout=15.0)
                        yield msg
                    except asyncio.TimeoutError:
                        yield ": keepalive\n\n"
            finally:
                jobs.unsubscribe(project_id, queue)

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    # ------------------------------------------------------------------
    # Schema & SQLite Inspection / Downloads / Read-Only SQL Console
    # ------------------------------------------------------------------
    @api.get("/api/projects/{project_id}/schema/download")
    async def download_schema(project_id: str) -> FileResponse:
        s_path = store.schema_path(project_id)
        if not s_path.is_file():
            raise HTTPException(status_code=404, detail="Schema not discovered yet.")
        return FileResponse(s_path, media_type="application/json", filename=f"{project_id}_schema.json")

    @api.get("/api/projects/{project_id}/db/download")
    async def download_sqlite(project_id: str) -> FileResponse:
        db_path = store.sqlite_path(project_id)
        if not db_path.is_file():
            raise HTTPException(status_code=404, detail="SQLite database not populated yet.")
        return FileResponse(db_path, media_type="application/x-sqlite3", filename=f"{project_id}_database.sqlite")

    @api.get("/api/projects/{project_id}/db/tables")
    async def list_db_tables(project_id: str) -> dict[str, Any]:
        db_path = store.sqlite_path(project_id)
        if not db_path.is_file():
            return {"db_ready": False, "tables": []}
        db = ReadOnlyDatabase(db_path)
        try:
            return {"db_ready": True, "tables": db.table_summaries()}
        finally:
            db.close()

    @api.get("/api/projects/{project_id}/db/table/{table_name}")
    async def preview_db_table(
        project_id: str,
        table_name: str,
        limit: int = Query(default=50, ge=1, le=200),
        offset: int = Query(default=0, ge=0),
    ) -> dict[str, Any]:
        db_path = store.sqlite_path(project_id)
        if not db_path.is_file():
            raise HTTPException(status_code=404, detail="Database not populated yet.")
        db = ReadOnlyDatabase(db_path)
        try:
            if table_name not in db._schema:
                raise HTTPException(status_code=404, detail=f"Table '{table_name}' not found.")
            res = db.run_sql(
                f"SELECT * FROM {quote_ident(table_name)} LIMIT {limit} OFFSET {offset}",
                record_history=False,
                max_rows=limit,
            )
            cnt_res = db.run_sql(f"SELECT COUNT(*) AS cnt FROM {quote_ident(table_name)}", record_history=False)
            total = int(cnt_res["rows"][0]["cnt"]) if cnt_res.get("rows") else 0
            return {
                "table": table_name,
                "total_rows": total,
                "columns": res.get("columns", []),
                "rows": res.get("rows", []),
                "offset": offset,
                "limit": limit,
            }
        finally:
            db.close()

    @api.post("/api/projects/{project_id}/db/sql")
    async def execute_readonly_sql(project_id: str, body: SqlQueryBody) -> dict[str, Any]:
        db_path = store.sqlite_path(project_id)
        if not db_path.is_file():
            raise HTTPException(status_code=404, detail="Database not populated yet.")
        db = ReadOnlyDatabase(db_path)
        try:
            res = db.run_sql(body.sql, record_history=False, max_rows=100)
            if "error" in res:
                return JSONResponse(status_code=400, content=res)
            return res
        finally:
            db.close()

    # ------------------------------------------------------------------
    # Stage 3 Grounded Q&A
    # ------------------------------------------------------------------
    @api.post("/api/projects/{project_id}/qa")
    async def ask_grounded_question(project_id: str, body: QaAskBody) -> dict[str, Any]:
        proj = store.get_project(project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Project not found.")
        if not store.sqlite_path(project_id).is_file():
            raise HTTPException(status_code=400, detail="Populate the SQLite database (Stage 2) first.")
        if not runtime_config.api_key:
            raise HTTPException(status_code=400, detail="API key is not configured. Open API Settings or set .env.")

        api_key = runtime_config.api_key
        base_url = runtime_config.base_url
        model = runtime_config.model

        try:
            job = jobs.start_job(
                project_id=project_id,
                stage="stage3",
                initial_action="Stage 3: Starting grounded SQL solver...",
                is_qa=True,
                worker_fn=lambda on_prog, cancel_ev: run_stage3_grounded_qa(
                    storage=store,
                    project_id=project_id,
                    question=body.question,
                    base_url=base_url,
                    api_key=api_key,
                    model=model,
                    on_progress=on_prog,
                    cancel_event=cancel_ev,
                ),
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=409, detail=str(exc))
        return {"job": job}

    @api.get("/api/projects/{project_id}/qa")
    async def get_qa_history(project_id: str) -> dict[str, Any]:
        if not store.get_project(project_id):
            raise HTTPException(status_code=404, detail="Project not found.")
        return {"qa_history": store.list_qa(project_id, limit=30)}

    return api


app = create_app()
