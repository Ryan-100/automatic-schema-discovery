"""Create a separate MSE2 training database with one paper held out."""
from __future__ import annotations

import argparse
import os
import sqlite3
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE = ROOT / "benchmark" / "results" / "schema_discovery" / "mse2_schema.db"
DEFAULT_OUTPUT = ROOT / "benchmark" / "results" / "holdout" / "mse2_h1_train.db"


def quote(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-db", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output-db", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--paper-doi", default=None, help="DOI of the paper to hold out")
    parser.add_argument("--paper-id", type=int, default=None, help="Database paper_id of the paper to hold out")
    parser.add_argument("--paper-title", default=None, help="Substring of the paper title to hold out")
    args = parser.parse_args()

    if args.paper_doi is None and args.paper_id is None and args.paper_title is None:
        args.paper_doi = "10.1016/j.jcat.2014.12.029"

    source = args.source_db.resolve()
    output = args.output_db.resolve()
    if not source.is_file():
        parser.error(f"Source database does not exist: {source}")
    if source == output:
        parser.error("Output must be a separate database file; source will not be modified.")
    if output.exists():
        parser.error(f"Output already exists; refusing to overwrite it: {output}")

    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix="mse2_holdout_", suffix=".sqlite-tmp", dir=output.parent)
    os.close(fd)
    temp = Path(temp_name)
    try:
        source_uri = source.as_uri() + "?mode=ro"
        src = sqlite3.connect(source_uri, uri=True)
        dest = sqlite3.connect(temp)
        try:
            src.backup(dest)
        finally:
            dest.close()
            src.close()

        con = sqlite3.connect(temp)
        try:
            con.execute("PRAGMA foreign_keys = OFF")
            tables = [row[0] for row in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )]
            if "Paper" not in tables or "Evidence" not in tables:
                raise RuntimeError("Expected Paper and Evidence tables were not found.")
            
            if args.paper_id is not None:
                paper = con.execute('SELECT paper_id, title FROM "Paper" WHERE paper_id = ?', (args.paper_id,)).fetchall()
                ident = f"ID {args.paper_id}"
            elif args.paper_doi is not None:
                paper = con.execute('SELECT paper_id, title FROM "Paper" WHERE doi = ?', (args.paper_doi,)).fetchall()
                ident = f"DOI {args.paper_doi}"
            else:
                paper = con.execute('SELECT paper_id, title FROM "Paper" WHERE title LIKE ?', (f"%{args.paper_title}%",)).fetchall()
                ident = f"Title '%{args.paper_title}%'"

            if len(paper) != 1:
                raise RuntimeError(f"Expected exactly one paper matching {ident}; found {len(paper)}: {paper}")
            paper_id, title = paper[0]
            before_count = con.execute('SELECT COUNT(*) FROM "Paper"').fetchone()[0]
            if before_count <= 1:
                raise RuntimeError("Source database must contain other papers besides the holdout.")

            con.execute("BEGIN")
            for table in tables:
                if table in {"Paper", "Evidence"}:
                    continue
                columns = {row[1] for row in con.execute(f"PRAGMA table_info({quote(table)})")}
                clauses = []
                params: list[object] = []
                if "evidence_id" in columns:
                    clauses.append(f"{quote('evidence_id')} IN (SELECT {quote('evidence_id')} FROM {quote('Evidence')} WHERE {quote('paper_id')} = ?)")
                    params.append(paper_id)
                if "paper_id" in columns:
                    clauses.append(f"{quote('paper_id')} = ?")
                    params.append(paper_id)
                if clauses:
                    con.execute(f"DELETE FROM {quote(table)} WHERE " + " OR ".join(clauses), params)
            con.execute('DELETE FROM "Evidence" WHERE "paper_id" = ?', (paper_id,))
            con.execute('DELETE FROM "Paper" WHERE "paper_id" = ?', (paper_id,))
            con.commit()
            con.execute("PRAGMA foreign_keys = ON")
            problems = con.execute("PRAGMA foreign_key_check").fetchall()
            if problems:
                raise RuntimeError(f"Foreign-key check failed after holdout removal; first issue: {problems[0]}")
            after_count = con.execute('SELECT COUNT(*) FROM "Paper"').fetchone()[0]
            if after_count != before_count - 1:
                raise RuntimeError(f"Expected {before_count - 1} remaining papers, found {after_count}.")
        finally:
            con.close()

        temp.replace(output)
        print(f"Created holdout training DB: {output}")
        print(f"Held out: {title} ({ident})")
        print(f"Paper rows: {before_count} -> {after_count}")
        print("Foreign-key check: passed")
        print("Source DB was opened read-only and left unchanged.")
        return 0
    except Exception:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


if __name__ == "__main__":
    raise SystemExit(main())
