"""End-to-end automated tests for security, 100-paper quota cap, persistence, and read-only SQL."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

import fitz
from fastapi.testclient import TestClient

from app.pipeline import (
    ReadOnlyDatabase,
    build_empty_sqlite_from_schema,
    run_stage1_schema_discovery,
    run_stage2_populate_database,
    run_stage3_grounded_qa,
    validate_and_insert_paper,
)
from app.security import QuotaExceededError, SecurityValidationError, validate_and_inspect_pdf
from app.server import create_app
from app.storage import AppStorage


def make_sample_pdf_bytes(title: str, body: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), f"{title}\n\n{body}")
    data = doc.tobytes()
    doc.close()
    return data


SAMPLE_SCHEMA_JSON = json.dumps({
    "tables": {
        "Paper": {
            "description": "Source paper",
            "primary_key": {"name": "paper_id", "type": "integer"},
            "columns": {
                "paper_id": {"type": "integer"},
                "title": {"type": "text"},
                "publication_year": {"type": "integer"},
            },
        },
        "Evidence": {
            "description": "Supporting quote",
            "primary_key": {"name": "evidence_id", "type": "integer"},
            "columns": {
                "evidence_id": {"type": "integer"},
                "paper_id": {"type": "reference", "references": "Paper.paper_id"},
                "pdf_page": {"type": "integer"},
                "quote": {"type": "text"},
            },
        },
        "Measurement": {
            "description": "Reported value",
            "primary_key": {"name": "measurement_id", "type": "integer"},
            "columns": {
                "measurement_id": {"type": "integer"},
                "paper_id": {"type": "reference", "references": "Paper.paper_id"},
                "evidence_id": {"type": "reference", "references": "Evidence.evidence_id"},
                "metric": {"type": "text"},
                "value": {"type": "real", "unit": "K"},
            },
        },
    },
    "relationships": [
        {"from": "Evidence.paper_id", "to": "Paper.paper_id", "cardinality": "many-to-one"},
        {"from": "Measurement.paper_id", "to": "Paper.paper_id", "cardinality": "many-to-one"},
        {"from": "Measurement.evidence_id", "to": "Evidence.evidence_id", "cardinality": "many-to-one"},
    ],
    "schema_notes": ["Normalized test schema."],
})


def test_pdf_validation_rejects_bad_files() -> None:
    try:
        validate_and_inspect_pdf(b"not a pdf at all", "evil.pdf")
        assert False, "Should have rejected non-PDF bytes"
    except SecurityValidationError:
        pass

    good = make_sample_pdf_bytes("Catalyst Study", "Temperature was 673 K with 92% selectivity.")
    info = validate_and_inspect_pdf(good, "../../etc/passwd/../../../my_paper.pdf")
    assert "/" not in info["safe_filename"] and "\\" not in info["safe_filename"]
    assert info["safe_filename"].endswith(".pdf")
    assert info["page_count"] == 1


def test_quota_hard_cap_and_no_bypass_on_delete_or_concurrency() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        # Hard cap cannot be raised above 100 even if caller passes 999
        capped = AppStorage(root / "cap.sqlite", root / "cap_proj", max_extracted_papers=999)
        assert capped.max_extracted_papers == 100

        # Use limit=3 for concurrency & bypass stress test
        store = AppStorage(root / "state.sqlite", root / "projects", max_extracted_papers=3)
        p1 = store.create_project("Proj A", "Q1")
        p2 = store.create_project("Proj B", "Q2")

        # Race 10 concurrent threads trying to reserve against a 3-paper cap
        def try_reserve(idx: int) -> bool:
            try:
                qid = store.reserve_extraction_slot(p1["project_id"], f"sha_{idx}", "schema_1", f"p{idx}.pdf")
                store.finalize_extraction_slot(qid, succeeded=True)
                return True
            except QuotaExceededError:
                return False

        with ThreadPoolExecutor(max_workers=10) as ex:
            results = list(ex.map(try_reserve, range(10)))

        assert results.count(True) == 3, f"Expected exactly 3 slots granted, got {results.count(True)}"
        assert store.get_quota_status()["remaining"] == 0

        # Deleting project A must NOT refund quota for project B
        store.delete_project(p1["project_id"])
        assert store.get_quota_status()["used"] == 3
        assert store.get_quota_status()["remaining"] == 0
        try:
            store.reserve_extraction_slot(p2["project_id"], "new_sha", "schema_2", "extra.pdf")
            assert False, "Quota bypass succeeded after deleting project!"
        except QuotaExceededError:
            pass


def test_persistence_across_restart_and_full_mocked_pipeline() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        db_file = root / "state.sqlite"
        proj_dir = root / "projects"

        store = AppStorage(db_file, proj_dir, max_extracted_papers=5)
        proj = store.create_project("Catalysis Demo", "Compare operating temperatures.")
        pid = proj["project_id"]

        pdf1 = make_sample_pdf_bytes("Paper One", "Operating temperature is 650 K with high yield.")
        pdf2 = make_sample_pdf_bytes("Paper Two", "Operating temperature is 720 K with stable conversion.")
        info1 = validate_and_inspect_pdf(pdf1, "paper1.pdf")
        info2 = validate_and_inspect_pdf(pdf2, "paper2.pdf")
        store.add_paper(pid, info1["safe_filename"], info1["sha256"], info1["size_bytes"], info1["page_count"], pdf1)
        store.add_paper(pid, info2["safe_filename"], info2["sha256"], info2["size_bytes"], info2["page_count"], pdf2)

        # Stage 1 mocked
        with patch("app.pipeline.stream_chat_completion", return_value={"content": SAMPLE_SCHEMA_JSON, "tool_calls": [], "finish_reason": "stop", "usage": {}}):
            s1 = run_stage1_schema_discovery(
                storage=store, project_id=pid, base_url="https://api.example.com/v1", api_key="test-key", model="test-model"
            )
            assert len(s1["schema"]["tables"]) == 3

        # Stage 2 mocked
        def fake_stage2(*args, **kwargs):
            user_prompt = kwargs["messages"][-1]["content"]
            val = 650.0 if "paper1.pdf" in user_prompt else 720.0
            payload = {
                "tables": {
                    "Paper": [{"local_id": "p1", "title": "Study", "publication_year": 2025}],
                    "Evidence": [{"local_id": "e1", "paper_id": "p1", "pdf_page": 1, "quote": f"Temperature is {val} K."}],
                    "Measurement": [{"local_id": "m1", "paper_id": "p1", "evidence_id": "e1", "metric": "temperature", "value": val}],
                }
            }
            return {"content": json.dumps(payload), "tool_calls": [], "finish_reason": "stop", "usage": {}}

        with patch("app.pipeline.stream_chat_completion", side_effect=fake_stage2):
            s2 = run_stage2_populate_database(
                storage=store, project_id=pid, base_url="https://api.example.com/v1", api_key="test-key", model="test-model", concurrency=2
            )
            assert s2["paper_count"] == 2
            assert s2["fk_errors"] == 0
            assert store.get_quota_status()["used"] == 2

        # Re-running Stage 2 on same papers uses disk cache and burns ZERO extra quota
        with patch("app.pipeline.stream_chat_completion", side_effect=AssertionError("LLM should not be called for cached papers")):
            s2_cached = run_stage2_populate_database(
                storage=store, project_id=pid, base_url="https://api.example.com/v1", api_key="test-key", model="test-model"
            )
            assert s2_cached["paper_count"] == 2
            assert store.get_quota_status()["used"] == 2

        # Read-only SQL blocks write attempts
        ro = ReadOnlyDatabase(store.sqlite_path(pid))
        try:
            assert "error" in ro.run_sql("DROP TABLE Paper")
            assert "error" in ro.run_sql("DELETE FROM Paper")
            ok = ro.run_sql("SELECT metric, value FROM Measurement ORDER BY value")
            assert len(ok["rows"]) == 2
        finally:
            ro.close()

        # Stage 3 mocked (tool call -> grounded claim ledger)
        calls = {"n": 0}

        def fake_stage3(*args, **kwargs):
            calls["n"] += 1
            if calls["n"] == 1:
                return {
                    "content": "",
                    "tool_calls": [
                        {
                            "id": "call_1",
                            "type": "function",
                            "function": {
                                "name": "run_sql",
                                "arguments": json.dumps({"sql": "SELECT metric, value FROM Measurement ORDER BY value"}),
                            },
                        }
                    ],
                    "finish_reason": "tool_calls",
                    "usage": {},
                }
            ledger = {
                "claims": [
                    {
                        "claim": "Reported temperatures are 650 K and 720 K.",
                        "support_type": "direct",
                        "evidence": [
                            {"query_id": "Q1", "row_index": 0, "column": "value"},
                            {"query_id": "Q1", "row_index": 1, "column": "value"},
                        ],
                        "reasoning": "Directly returned by Q1.",
                    }
                ],
                "limitations": [],
            }
            return {"content": json.dumps(ledger), "tool_calls": [], "finish_reason": "stop", "usage": {}}

        with patch("app.pipeline.stream_chat_completion", side_effect=fake_stage3):
            qa = run_stage3_grounded_qa(
                storage=store,
                project_id=pid,
                question="What operating temperatures are reported?",
                base_url="https://api.example.com/v1",
                api_key="test-key",
                model="test-model",
            )
            assert qa["grounding_check"]["checks_passed"] is True
            assert qa["grounding_check"]["claims_verified"] == 1

        # Simulate server restart (create brand new AppStorage pointing at same disk dir)
        store_after_restart = AppStorage(db_file, proj_dir, max_extracted_papers=5)
        reloaded = store_after_restart.get_project(pid)
        assert reloaded is not None
        assert reloaded["db_ready"] is True
        assert reloaded["db_paper_count"] == 2
        assert len(store_after_restart.list_papers(pid)) == 2
        assert len(store_after_restart.list_qa(pid)) == 1
        assert store_after_restart.get_quota_status()["used"] == 2

        # Verify API endpoints & key non-leakage via FastAPI TestClient
        client = TestClient(create_app(store_after_restart))
        cfg = client.get("/api/config").json()
        assert "api_key" not in cfg
        assert cfg["quota"]["used"] == 2
        tables_resp = client.get(f"/api/projects/{pid}/db/tables").json()
        assert tables_resp["db_ready"] is True
        assert len(tables_resp["tables"]) == 3
        bad_sql = client.post(f"/api/projects/{pid}/db/sql", json={"sql": "DELETE FROM Paper"})
        assert bad_sql.status_code == 400


if __name__ == "__main__":
    test_pdf_validation_rejects_bad_files()
    test_quota_hard_cap_and_no_bypass_on_delete_or_concurrency()
    test_persistence_across_restart_and_full_mocked_pipeline()
    print("ALL SECURITY, QUOTA, PERSISTENCE, AND PIPELINE TESTS PASSED!")
