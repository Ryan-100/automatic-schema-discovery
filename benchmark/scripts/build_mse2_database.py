"""Create an empty SQLite database from an Automatic Schema Discovery JSON schema."""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from typing import Any


SQL_TYPES = {
    "integer": "INTEGER",
    "real": "REAL",
    "text": "TEXT",
    "boolean": "INTEGER",
}


def quote(identifier: str) -> str:
    """Quote a SQLite identifier safely."""
    return '"' + identifier.replace('"', '""') + '"'


def load_tables(schema_doc: dict[str, Any]) -> dict[str, dict[str, Any]]:
    schema = schema_doc.get("schema", schema_doc)
    tables = schema.get("tables")
    if not isinstance(tables, dict) or not tables:
        raise ValueError("Expected schema.tables to be a non-empty object")
    return tables


def sql_type(column: dict[str, Any], table_name: str, tables: dict[str, dict[str, Any]]) -> str:
    kind = column.get("type", "text")
    if kind == "reference":
        target = column.get("references", "")
        target_table, separator, target_column = target.partition(".")
        if not separator or target_table not in tables:
            raise ValueError(f"Invalid reference in {table_name}: {target!r}")
        target_pk = tables[target_table].get("primary_key", {}).get("name")
        target_def = tables[target_table].get("columns", {}).get(target_column)
        if target_def is not None:
            target_type = target_def.get("type")
        elif target_column == target_pk:
            target_type = tables[target_table].get("primary_key", {}).get("type", "integer")
        else:
            target_type = "integer"
        return SQL_TYPES.get(target_type, "INTEGER")
    if kind not in SQL_TYPES:
        raise ValueError(f"Unsupported type {kind!r} in {table_name}")
    return SQL_TYPES[kind]


def build_database(schema_path: Path, output_path: Path) -> int:
    schema_doc = json.loads(schema_path.read_text(encoding="utf-8"))
    tables = load_tables(schema_doc)
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing database: {output_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(output_path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        with connection:
            for table_name, table in tables.items():
                columns = table.get("columns", {})
                primary_key = table.get("primary_key", {})
                pk_name = primary_key.get("name") or "table_id"
                primary_key["name"] = pk_name
                if pk_name not in columns:
                    # Auto-heal: Ensure primary key is defined in table columns
                    columns = {pk_name: {"type": "integer"}, **columns}
                    table["columns"] = columns

                definitions: list[str] = []
                references: set[tuple[str, str, str, str]] = set()
                for column_name, column in columns.items():
                    declaration = f"{quote(column_name)} {sql_type(column, table_name, tables)}"
                    if column_name == pk_name:
                        declaration += " PRIMARY KEY"
                    if column.get("type") == "boolean":
                        declaration += f" CHECK ({quote(column_name)} IN (0, 1) OR {quote(column_name)} IS NULL)"
                    if column.get("type") == "reference":
                        target_table, _, target_column = column["references"].partition(".")
                        references.add((column_name, target_table, target_column, "column"))
                    definitions.append(declaration)

                schema = schema_doc.get("schema", schema_doc)
                for relationship in schema.get("relationships", []):
                    source_table, _, source_column = relationship.get("from", "").partition(".")
                    target_table, _, target_column = relationship.get("to", "").partition(".")
                    if source_table == table_name and source_column in columns:
                        references.add((source_column, target_table, target_column, "relationship"))

                # Add each declared foreign key once, even when represented in both
                # the column definition and the relationships list.
                unique_refs = {(src, tgt, tgt_col) for src, tgt, tgt_col, _ in references}
                for source_column, target_table, target_column in sorted(unique_refs):
                    if target_table not in tables:
                        raise ValueError(f"Unknown foreign-key target table: {target_table}")
                    target_pk = tables[target_table].get("primary_key", {}).get("name")
                    if target_column != target_pk and target_column not in tables[target_table].get("columns", {}):
                        target_column = target_pk
                    definitions.append(
                        f"FOREIGN KEY ({quote(source_column)}) "
                        f"REFERENCES {quote(target_table)} ({quote(target_column)})"
                    )

                ddl = f"CREATE TABLE {quote(table_name)} (\n  " + ",\n  ".join(definitions) + "\n)"
                connection.execute(ddl)

        return len(tables)
    except Exception:
        connection.close()
        output_path.unlink(missing_ok=True)
        raise
    finally:
        try:
            connection.close()
        except sqlite3.Error:
            pass


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", required=True, type=Path, help="Path to the schema-discovery JSON")
    parser.add_argument("--output", required=True, type=Path, help="Path for the new SQLite database")
    args = parser.parse_args()

    count = build_database(args.schema, args.output)
    print(f"Created empty SQLite database with {count} tables: {args.output}")
    print("Foreign-key constraints are enabled when the database is opened with PRAGMA foreign_keys = ON.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
