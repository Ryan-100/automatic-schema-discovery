"""Background job manager with real-time per-project Server-Sent Events (SSE) broadcasting."""
from __future__ import annotations

import asyncio
import json
import threading
from typing import Any, Callable

from app.storage import AppStorage


class JobManager:
    """Runs Stage 1, 2, and 3 tasks in background threads and pushes reactive SSE updates."""

    def __init__(self, storage: AppStorage) -> None:
        self.storage = storage
        self._lock = threading.Lock()
        self._active_build_jobs: dict[str, tuple[str, threading.Event]] = {}  # project_id -> (job_id, cancel_event)
        self._active_qa_jobs: dict[str, tuple[str, threading.Event]] = {}
        self._subscribers: dict[str, list[tuple[asyncio.AbstractEventLoop, asyncio.Queue[str]]]] = {}

    def subscribe(self, project_id: str, loop: asyncio.AbstractEventLoop) -> asyncio.Queue[str]:
        queue: asyncio.Queue[str] = asyncio.Queue(maxsize=100)
        with self._lock:
            self._subscribers.setdefault(project_id, []).append((loop, queue))
        return queue

    def unsubscribe(self, project_id: str, queue: asyncio.Queue[str]) -> None:
        with self._lock:
            subs = self._subscribers.get(project_id, [])
            self._subscribers[project_id] = [(lp, q) for lp, q in subs if q is not queue]

    def broadcast(self, project_id: str, event_type: str, data: dict[str, Any]) -> None:
        payload = f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"
        with self._lock:
            subs = list(self._subscribers.get(project_id, []))
        for loop, queue in subs:
            try:
                loop.call_soon_threadsafe(self._enqueue_drop_oldest, queue, payload)
            except RuntimeError:
                pass

    @staticmethod
    def _enqueue_drop_oldest(queue: asyncio.Queue[str], item: str) -> None:
        if queue.full():
            try:
                queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
        try:
            queue.put_nowait(item)
        except asyncio.QueueFull:
            pass

    def is_build_running(self, project_id: str) -> bool:
        with self._lock:
            return project_id in self._active_build_jobs

    def cancel_project_jobs(self, project_id: str) -> bool:
        cancelled = False
        with self._lock:
            if project_id in self._active_build_jobs:
                job_id, ev = self._active_build_jobs[project_id]
                ev.set()
                cancelled = True
                self.broadcast(project_id, "job_update", {"job_id": job_id, "current_action": "Cancelling..."})
            if project_id in self._active_qa_jobs:
                job_id, ev = self._active_qa_jobs[project_id]
                ev.set()
                cancelled = True
                self.broadcast(project_id, "job_update", {"job_id": job_id, "current_action": "Cancelling..."})
        return cancelled

    def start_job(
        self,
        *,
        project_id: str,
        stage: str,
        initial_action: str,
        worker_fn: Callable[[Callable[[float, str, str | None, dict[str, Any] | None], None], threading.Event], Any],
        is_qa: bool = False,
    ) -> dict[str, Any]:
        registry = self._active_qa_jobs if is_qa else self._active_build_jobs
        with self._lock:
            if project_id in registry:
                raise RuntimeError(
                    "A Q&A query is already running for this project."
                    if is_qa
                    else "A pipeline build job (Stage 1 or Stage 2) is already running for this project."
                )
            job = self.storage.create_job(project_id, stage, initial_action)
            cancel_event = threading.Event()
            registry[project_id] = (job["job_id"], cancel_event)

        self.broadcast(project_id, "job_update", job)

        def on_progress(
            progress: float,
            current_action: str,
            log_line: str | None = None,
            detail: dict[str, Any] | None = None,
        ) -> None:
            updated = self.storage.update_job(
                job["job_id"],
                progress=progress,
                current_action=current_action,
                append_log=log_line,
                detail=detail,
            )
            self.broadcast(project_id, "job_update", updated)

        def runner() -> None:
            try:
                result = worker_fn(on_progress, cancel_event)
                updated = self.storage.update_job(
                    job["job_id"],
                    status="completed",
                    progress=100.0,
                    finished=True,
                )
                self.broadcast(project_id, "job_completed", {"job": updated, "result": result})
            except InterruptedError as exc:
                updated = self.storage.update_job(
                    job["job_id"],
                    status="cancelled",
                    current_action=str(exc),
                    append_log=str(exc),
                    finished=True,
                )
                self.broadcast(project_id, "job_failed", {"job": updated, "error": str(exc)})
            except Exception as exc:
                err_text = str(exc)
                updated = self.storage.update_job(
                    job["job_id"],
                    status="failed",
                    current_action=f"Failed: {err_text[:200]}",
                    append_log=f"ERROR: {err_text}",
                    error=err_text,
                    finished=True,
                )
                self.broadcast(project_id, "job_failed", {"job": updated, "error": err_text})
            finally:
                with self._lock:
                    registry.pop(project_id, None)
                self.broadcast(
                    project_id,
                    "state_refresh",
                    {"project": self.storage.get_project(project_id), "quota": self.storage.get_quota_status()},
                )

        thread = threading.Thread(target=runner, name=f"job-{stage}-{job['job_id']}", daemon=True)
        thread.start()
        return job
