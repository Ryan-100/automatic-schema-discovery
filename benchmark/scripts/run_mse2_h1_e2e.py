"""Run MSE2 Holdout 1 end to end with safe, resumable checkpoints."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
HOLDOUT = ROOT / "benchmark" / "results" / "holdout"
PDF_DIR = HOLDOUT / "mse2_h1_pdfs"
SCHEMA = HOLDOUT / "mse2_h1_schema.json"
DB = HOLDOUT / "mse2_h1_e2e.db"
POPULATION_WORK = HOLDOUT / "mse2_h1_population_schema_aligned"
ANSWERS = HOLDOUT / "mse2_h1_answers"
LOGS = HOLDOUT / "mse2_h1_logs"
STATE = HOLDOUT / "mse2_h1_e2e_state.json"
H1_DOI = "10.1016/j.jcat.2014.12.029"
H1_FILENAME = "1,2,4-Trimethylbenzene disproportionation over large-pore zeolites_ An experimental and theoretical study.pdf"

QUESTIONS = [
    (
        "MSE2_H1_Q1",
        "Which two families of intermediates did the authors identify as key to 1,2,4-TMB disproportionation?",
    ),
    (
        "MSE2_H1_Q2",
        "At 403 K after 10 hours on stream, how many 5mDPM isomers were observed for LaNa-Y, LaNa-beta, and LaNa-MOR, respectively?",
    ),
    (
        "MSE2_H1_Q3",
        "In the H-Y DFT model, which elementary step had the highest relative energy barrier, and what was its value?",
    ),
]


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_state() -> dict[str, Any]:
    if not STATE.exists():
        return {"pipeline": "mse2_h1_e2e", "created_at_utc": datetime.now(timezone.utc).isoformat(), "stages": {}}
    try:
        state = json.loads(STATE.read_text(encoding="utf-8"))
    except Exception as exc:
        raise RuntimeError(f"State file is unreadable; preserve and inspect it before continuing: {STATE}: {exc}") from None
    if state.get("pipeline") != "mse2_h1_e2e":
        raise RuntimeError(f"Unexpected state file contents: {STATE}")
    state.setdefault("stages", {})
    return state


def save_state(state: dict[str, Any]) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    temp = STATE.with_suffix(".tmp")
    temp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(STATE)


def run_child(stage: str, args: list[str], state: dict[str, Any]) -> None:
    LOGS.mkdir(parents=True, exist_ok=True)
    log_path = LOGS / f"{stage}.log"
    command = [sys.executable, "-u", *args]
    print(f"\n=== {stage} ===", flush=True)
    print("Command: " + subprocess.list2cmdline(command), flush=True)
    print(f"Live log: {rel(log_path)}", flush=True)
    stage_data = state["stages"].setdefault(stage, {})
    stage_data.update({"status": "running", "started_at_utc": datetime.now(timezone.utc).isoformat(), "log": rel(log_path)})
    save_state(state)

    with log_path.open("a", encoding="utf-8", errors="replace") as log:
        log.write("\n" + "=" * 80 + "\n")
        log.write(f"Started: {datetime.now(timezone.utc).isoformat()}\n")
        log.write("Command: " + subprocess.list2cmdline(command) + "\n\n")
        log.flush()
        process = subprocess.Popen(
            command,
            cwd=ROOT,
            stdin=None,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        assert process.stdout is not None
        # Read character-by-character so an input() prompt without a newline is
        # visible immediately instead of deadlocking while the child waits for input.
        while True:
            character = process.stdout.read(1)
            if character == "":
                break
            sys.stdout.write(character)
            sys.stdout.flush()
            log.write(character)
            if character == "\n":
                log.flush()
        log.flush()
        code = process.wait()
        log.write(f"\nExit code: {code}\n")

    stage_data.update({
        "status": "succeeded" if code == 0 else "failed",
        "exit_code": code,
        "finished_at_utc": datetime.now(timezone.utc).isoformat(),
    })
    save_state(state)
    if code != 0:
        raise RuntimeError(f"Stage {stage} exited with code {code}. See {rel(log_path)}")


def validate_schema() -> None:
    if not SCHEMA.is_file():
        raise RuntimeError(f"Schema file was not created: {SCHEMA}")
    try:
        document = json.loads(SCHEMA.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        raise RuntimeError(f"Schema JSON is invalid: {exc}") from None
    schema = document.get("schema", document)
    tables = schema.get("tables") if isinstance(schema, dict) else None
    if not isinstance(tables, dict) or not tables:
        raise RuntimeError("Schema JSON has no non-empty schema.tables object.")


def database_status() -> tuple[int, list[dict[str, Any]], list[tuple[Any, ...]]]:
    uri = DB.as_uri() + "?mode=ro"
    with sqlite3.connect(uri, uri=True) as con:
        papers = [
            {"paper_id": row[0], "title": row[1], "doi": row[2]}
            for row in con.execute('SELECT paper_id, title, doi FROM "Paper"')
        ]
        foreign_key_errors = con.execute("PRAGMA foreign_key_check").fetchall()
    return len(papers), papers, foreign_key_errors


def answer_is_saved(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return isinstance(value, dict) and isinstance(value.get("answer"), str) and bool(value["answer"].strip())
    except Exception:
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="Qwen 3.8-27B")
    parser.add_argument("--max-tool-rounds", type=int, default=8)
    args = parser.parse_args()
    if not (1 <= args.max_tool_rounds <= 20):
        parser.error("--max-tool-rounds must be between 1 and 20")
    if not os.environ.get("ORION_API_KEY"):
        parser.error("ORION_API_KEY is not set in this terminal. The key is never printed or saved.")
    if not PDF_DIR.is_dir():
        parser.error(f"Holdout PDF folder is missing: {PDF_DIR}")
    pdfs = sorted(PDF_DIR.glob("*.pdf"), key=lambda p: p.name.casefold())
    if len(pdfs) != 19:
        parser.error(f"Expected exactly 19 training PDFs in {PDF_DIR}; found {len(pdfs)}")
    if any(p.name == H1_FILENAME for p in pdfs):
        parser.error("The H1 paper is present in the training folder; refusing to continue.")
    required = [
        ROOT / "benchmark" / "scripts" / "schema_discovery.py",
        ROOT / "benchmark" / "scripts" / "build_mse2_database.py",
        ROOT / "benchmark" / "scripts" / "populate_mse2_batch.py",
        ROOT / "benchmark" / "scripts" / "solver_mse2.py",
    ]
    missing = [str(p) for p in required if not p.is_file()]
    if missing:
        parser.error("Required scripts are missing: " + ", ".join(missing))

    state = load_state()
    current_hash: str | None = None
    try:
        if SCHEMA.exists():
            validate_schema()
            current_hash = sha256(SCHEMA)
            saved_hash = state.get("schema_sha256")
            if saved_hash and saved_hash != current_hash:
                raise RuntimeError("Schema file changed since the saved database checkpoint. Preserve the current files and use a new holdout output set.")
            state["schema_sha256"] = current_hash
            state["stages"].setdefault("schema_discovery", {}).update({"status": "reused_valid_schema", "schema": rel(SCHEMA)})
            save_state(state)
            print(f"Using saved, valid schema: {rel(SCHEMA)}")
        else:
            run_child("schema_discovery", [
                str(ROOT / "benchmark" / "scripts" / "schema_discovery.py"),
                "--dataset", "mse2", "--run", "1", "--model", args.model,
                "--pdf-dir", rel(PDF_DIR), "--output", rel(SCHEMA), "--resume",
            ], state)
            validate_schema()
            current_hash = sha256(SCHEMA)
            state["schema_sha256"] = current_hash
            state["stages"]["schema_discovery"].update({"status": "succeeded", "schema": rel(SCHEMA), "schema_sha256": current_hash})
            save_state(state)

        if DB.exists():
            count, papers, fk_errors = database_status()
            if not state.get("db_initialized"):
                create_stage = state.get("stages", {}).get("create_database", {})
                if create_stage.get("status") != "succeeded" or state.get("schema_sha256") != current_hash:
                    raise RuntimeError(f"Database already exists without a matching orchestration checkpoint; refusing to reuse or overwrite it: {DB}")
                if count != 0 or fk_errors:
                    raise RuntimeError("Database-creation checkpoint exists, but the DB is not an empty valid schema database.")
                state["db_initialized"] = True
                state["database"] = rel(DB)
                save_state(state)
                print("Recovered the completed empty-database checkpoint.")
            if fk_errors:
                raise RuntimeError(f"Existing holdout DB has foreign-key errors: {fk_errors[:3]}")
            if count > 19:
                raise RuntimeError(f"Holdout database has {count} papers; expected no more than 19.")
            print(f"Resuming existing holdout database ({count}/19 papers).")
        else:
            run_child("create_database", [
                str(ROOT / "benchmark" / "scripts" / "build_mse2_database.py"),
                "--schema", rel(SCHEMA), "--output", rel(DB),
            ], state)
            count, papers, fk_errors = database_status()
            if count != 0 or fk_errors:
                raise RuntimeError("New database failed its empty-database/foreign-key check.")
            state["db_initialized"] = True
            state["database"] = rel(DB)
            save_state(state)

        if count < 19:
            run_child("populate_database", [
                str(ROOT / "benchmark" / "scripts" / "populate_mse2_batch.py"),
                "--schema", rel(SCHEMA), "--db", rel(DB), "--pdf-dir", rel(PDF_DIR),
                "--work-dir", rel(POPULATION_WORK), "--model", args.model,
            ], state)
            count, papers, fk_errors = database_status()
            if count != 19:
                state["stages"]["populate_database"].update({"status": "incomplete", "paper_count": count})
                save_state(state)
                raise RuntimeError(f"Population did not finish all 19 papers (database has {count}). The batch checkpoints are preserved; fix the reported paper issue and rerun this same command.")
            if fk_errors:
                raise RuntimeError(f"Population produced foreign-key errors: {fk_errors[:3]}")
            if any(H1_DOI.casefold() == str(paper.get("doi") or "").casefold() for paper in papers):
                raise RuntimeError("The held-out paper appears in the populated database; refusing to run solver.")
            state["stages"]["populate_database"].update({"status": "succeeded", "paper_count": count, "database": rel(DB)})
            save_state(state)
        else:
            if any(H1_DOI.casefold() == str(paper.get("doi") or "").casefold() for paper in papers):
                raise RuntimeError("The held-out paper appears in the database; refusing to run solver.")
            print("All 19 papers are present and foreign keys are valid.")

        ANSWERS.mkdir(parents=True, exist_ok=True)
        pending_questions = [
            (label, question) for label, question in QUESTIONS
            if not answer_is_saved(ANSWERS / f"{label}.json")
        ]
        if pending_questions:
            print("\nThe database is ready. The next stage will make up to "
                  f"{len(pending_questions)} solver request(s) with Orion. "
                  "The solver script has no reliable pre-run cost estimate.")
            proceed = input("Start the solver questions? [y/N] ").strip().casefold()
            if proceed not in {"y", "yes"}:
                state["status"] = "paused_before_solver"
                state["database"] = rel(DB)
                state["paper_count"] = 19
                save_state(state)
                print(f"Paused. Rerun this same command to continue; database kept at {rel(DB)}.")
                return 0
        for label, question in QUESTIONS:
            answer_path = ANSWERS / f"{label}.json"
            if answer_is_saved(answer_path):
                print(f"\nSkipping saved answer: {rel(answer_path)}")
                continue
            diagnostic = answer_path.with_name(answer_path.stem + "_diagnostic" + answer_path.suffix)
            if diagnostic.exists():
                stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                archived = diagnostic.with_name(f"{diagnostic.stem}_{stamp}{diagnostic.suffix}")
                diagnostic.replace(archived)
            run_child(label, [
                str(ROOT / "benchmark" / "scripts" / "solver_mse2.py"),
                "--db", rel(DB), "--task", question, "--output", rel(answer_path),
                "--model", args.model, "--max-tool-rounds", str(args.max_tool_rounds),
            ], state)
            if not answer_is_saved(answer_path):
                raise RuntimeError(f"Solver returned success but no answer JSON was saved: {answer_path}")

        state["status"] = "completed"
        state["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
        state["paper_count"] = 19
        state["database"] = rel(DB)
        state["answers_dir"] = rel(ANSWERS)
        save_state(state)
        print("\nHoldout 1 pipeline completed.")
        print(f"19-paper database: {rel(DB)}")
        print(f"Three solver answers: {rel(ANSWERS)}")
        print(f"Run state and stage statuses: {rel(STATE)}")
        print(f"Logs: {rel(LOGS)}")
        return 0
    except Exception as exc:
        state["status"] = "stopped_with_error"
        state["last_error"] = str(exc)
        state["updated_at_utc"] = datetime.now(timezone.utc).isoformat()
        save_state(state)
        print(f"\nStopped safely: {exc}", file=sys.stderr)
        print("Completed outputs and checkpoints were kept. Fix the reported issue, then rerun this same command to resume.", file=sys.stderr)
        print(f"State: {rel(STATE)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())




