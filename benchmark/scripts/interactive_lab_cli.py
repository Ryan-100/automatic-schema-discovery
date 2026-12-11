"""
interactive_lab_cli.py

Terminal-based interactive lab REPL for querying the discovered catalysis SQLite database.
Allows testing direct SQL queries, inspecting table schemas, and running the autonomous agent.

Usage:
    python benchmark/scripts/interactive_lab_cli.py
    python benchmark/scripts/interactive_lab_cli.py --db benchmark/results/design_eval/P02_Q1/mse2_P02_Q1.db
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

# Ensure UTF-8 output
if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str((ROOT / "benchmark" / "scripts").resolve()))

import solver_mse2
from solver_mse2 import ReadOnlyDatabase, run_agent, DEFAULT_MODEL


def print_table(columns: list[str], rows: list[dict], max_col_width: int = 35):
    """Format and print an ASCII table in the terminal."""
    if not rows:
        print("  (0 rows returned)")
        return
    
    col_names = columns or list(rows[0].keys())
    widths = {}
    for c in col_names:
        w = len(str(c))
        for r in rows:
            val_str = str(r.get(c, ""))
            if len(val_str) > w:
                w = min(len(val_str), max_col_width)
        widths[c] = max(w, 4)

    # Header
    sep = "+-" + "-+-".join("-" * widths[c] for c in col_names) + "-+"
    header = "| " + " | ".join(f"{c:<{widths[c]}}"[:widths[c]] for c in col_names) + " |"
    print(sep)
    print(header)
    print(sep)

    # Rows
    for r in rows:
        line = []
        for c in col_names:
            v = r.get(c)
            s = "NULL" if v is None else str(v)
            if len(s) > widths[c]:
                s = s[:widths[c] - 3] + "..."
            line.append(f"{s:<{widths[c]}}")
        print("| " + " | ".join(line) + " |")
    print(sep)
    print(f"  ({len(rows)} rows shown)\n")


def main():
    parser = argparse.ArgumentParser(description="MSE2 Catalysis Interactive Terminal Lab")
    default_db = ROOT / "benchmark" / "results" / "design_eval" / "P02_Q1" / "mse2_P02_Q1.db"
    if not default_db.exists():
        default_db = ROOT / "benchmark" / "results" / "schema_discovery" / "mse2_schema.db"
    parser.add_argument("--db", type=str, default=str(default_db), help="Path to SQLite database")
    args = parser.parse_args()

    db_path = Path(args.db).resolve()
    if not db_path.exists():
        print(f"❌ Error: Database not found at {db_path}")
        return 1

    db = ReadOnlyDatabase(db_path)
    tables = list(db._schema.keys())

    print("=" * 80)
    print("🔬 MSE2 SCIENTIFIC INTELLIGENCE — INTERACTIVE TERMINAL LAB")
    print(f"   Database:  {db_path.name}")
    print(f"   Tables:    {len(tables)} relational tables")
    print("=" * 80)
    print("Commands:")
    print("  .tables              List all discovered tables")
    print("  .schema <table_name> Describe table columns and foreign keys")
    print("  .agent <question>    Ask autonomous AI solver with glassbox SQL")
    print("  SELECT ...           Run any read-only SQL query against the database")
    print("  exit / quit          Exit the interactive lab")
    print("=" * 80 + "\n")

    while True:
        try:
            cmd = input("mse2-lab> ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nExiting.")
            break

        if not cmd:
            continue
        if cmd.lower() in ("exit", "quit", "q"):
            print("Exiting.")
            break

        if cmd.lower() == ".tables":
            print(f"\nDiscovered Tables ({len(tables)} total):")
            for i, t in enumerate(sorted(tables), 1):
                cnt_res = db.run_sql(f"SELECT COUNT(*) as cnt FROM {t}")
                cnt = cnt_res.get("rows", [{}])[0].get("cnt", 0)
                print(f"  {i:2d}. {t:<35} ({cnt} rows)")
            print()
            continue

        if cmd.lower().startswith(".schema "):
            tname = cmd[8:].strip()
            if tname not in db._schema:
                print(f"❌ Table '{tname}' not found. Use .tables to list all.\n")
                continue
            tinfo = db._schema[tname]
            print(f"\nTable: {tname}")
            print("Columns:")
            for col in tinfo.get("columns", []):
                pk = " [PK]" if col.get("primary_key") else ""
                nullable = "" if col.get("nullable") else " NOT NULL"
                print(f"  - {col.get('name'):<25} {col.get('type')}{nullable}{pk}")
            fks = tinfo.get("foreign_keys", [])
            if fks:
                print("Foreign Keys:")
                for fk in fks:
                    print(f"  - {fk.get('from')} -> {fk.get('table')}({fk.get('to')})")
            print()
            continue

        if cmd.lower().startswith(".agent "):
            question = cmd[7:].strip()
            api_key = os.environ.get("ORION_API_KEY", "").strip()
            if not api_key:
                print("❌ $env:ORION_API_KEY is not set. Please set your Orion API key to run the live agent.\n")
                continue
            print(f"\n🚀 Autonomous Agent exploring {db_path.name}...")
            t0 = time.time()
            try:
                ans, usage = run_agent(task=question, db=db, model=DEFAULT_MODEL, api_key=api_key)
                elapsed = time.time() - t0
                print(f"\n✅ Solved in {elapsed:.2f}s ({usage.get('total_tokens', 0)} tokens):")
                print("-" * 60)
                print(ans)
                print("-" * 60 + "\n")
            except Exception as e:
                print(f"❌ Agent error: {e}\n")
            continue

        # Otherwise execute as SQL
        t0 = time.time()
        res = db.run_sql(cmd)
        elapsed = time.time() - t0
        if "error" in res:
            print(f"❌ SQL Error ({elapsed:.4f}s): {res['error']}\n")
        else:
            cols = res.get("columns", [])
            rows = res.get("rows", [])
            print(f"\nQuery completed in {elapsed:.4f}s:")
            print_table(cols, rows)

    db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
