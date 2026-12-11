"""Extract one MSE2 paper with Orion and, after confirmation, insert it into SQLite.

The API key is read only from ORION_API_KEY and is never printed or saved.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path
import random
import threading
from typing import Any

import httpx
import requests
from openai import OpenAI


BASE_URL = "https://api.orion.cmkl.ai/v1"
DEFAULT_MODEL = "Qwen 3.8-27B"
MAX_OUTPUT_TOKENS = 16384
INPUT_BAHT_PER_MILLION = 2.0
OUTPUT_BAHT_PER_MILLION = 16.0

# Persistent HTTP Client & Connection Pooling (Cleanup 4)
_CLIENT_LOCK = threading.Lock()
_GLOBAL_CLIENT: OpenAI | None = None
_GLOBAL_API_KEY: str | None = None

# Strict Active Request Semaphore (Cleanup 5: Max 3 concurrent requests to Orion)
_REQUEST_SEMAPHORE = threading.Semaphore(3)


def get_orion_client(api_key: str) -> OpenAI:
    """Thread-safe persistent OpenAI client with httpx connection pooling and keep-alive."""
    global _GLOBAL_CLIENT, _GLOBAL_API_KEY
    with _CLIENT_LOCK:
        if _GLOBAL_CLIENT is None or _GLOBAL_API_KEY != api_key:
            http_client = httpx.Client(
                limits=httpx.Limits(max_keepalive_connections=10, max_connections=20, keepalive_expiry=120.0),
                timeout=httpx.Timeout(900.0, connect=60.0),
            )
            _GLOBAL_CLIENT = OpenAI(
                base_url=BASE_URL,
                api_key=api_key,
                http_client=http_client,
                max_retries=0,
            )
            _GLOBAL_API_KEY = api_key
        return _GLOBAL_CLIENT


def quote(identifier: str) -> str:
    """Safely quote a SQLite identifier (table or column name)."""
    return '"' + identifier.replace('"', '""') + '"'


def strip_references(pages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Trim reference/bibliography pages from scientific papers to eliminate ~15% dead tokens."""
    full_text = "\n".join(p["text"] for p in pages)
    match = re.search(r'\n\s*(?:references|literature cited|bibliography)\s*\n', full_text, re.IGNORECASE)
    if match and match.start() > len(full_text) * 0.4:
        cut_pos = match.start()
        char_count = 0
        kept_pages = []
        for p in pages:
            char_count += len(p["text"]) + 1
            kept_pages.append(p)
            if char_count >= cut_pos:
                break
        return kept_pages
    return pages


def read_pdf(path: Path) -> list[dict[str, Any]]:
    try:
        import pymupdf
    except ImportError:
        try:
            import fitz as pymupdf
        except ImportError as exc:
            raise RuntimeError("Install PyMuPDF first: python -m pip install pymupdf") from exc

    doc = pymupdf.open(path)
    pages = []
    for index, page in enumerate(doc):
        text = page.get_text("text").strip()
        if text:
            pages.append({"page": index + 1, "text": text})
    doc.close()
    if not pages:
        raise RuntimeError(f"No extractable text found in PDF: {path}")
    return strip_references(pages)


def schema_prompt_view(schema_doc: dict[str, Any]) -> dict[str, Any]:
    schema = schema_doc.get("schema", schema_doc)
    compact = {"tables": {}}
    for table_name, table in schema.get("tables", {}).items():
        pk = table.get("primary_key", {})
        pk_name = pk.get("name", "id") if isinstance(pk, dict) else "id"
        compact["tables"][table_name] = {
            "description": table.get("description", ""),
            "primary_key": pk_name,
            "columns": {
                column_name: {
                    key: value
                    for key, value in column.items()
                    if key in {"type", "references", "unit"} and value
                }
                for column_name, column in table.get("columns", {}).items()
            },
        }
    return compact


def build_prompt(schema_doc: dict[str, Any], pages: list[dict[str, Any]], pdf_name: str) -> str:
    schema = schema_doc.get("schema", schema_doc)
    definitions = schema.get("tables", {})
    if not isinstance(definitions, dict) or not definitions:
        raise ValueError("Schema must contain a non-empty 'tables' object")
    question = schema_doc.get("research_question", "")
    page_text = "\n\n".join(f"[PDF page {p['page']}]\n{p['text']}" for p in pages)
    schema_json = json.dumps(schema_prompt_view(schema_doc), ensure_ascii=False, separators=(",", ":"))
    response_shape = json.dumps({"tables": {name: [] for name in definitions}}, ensure_ascii=False, separators=(",", ":"))
    return f"""/no_think
Research question: {question}

Task: extract a comprehensive, evidence-supported relational database from this one scientific paper for the supplied SQLite schema. Extract all verified facts reported in the paper across both experimental and computational sections. Preserve distinctions between experimental and computational studies, samples, reactions, pathways, conditions, and measurements when the schema can represent them.

Paper filename: {pdf_name}

Return exactly one valid JSON object with this table structure:
{response_shape}

Output rules:
1. Use exactly the table names shown in the structure above, once each. If this paper does not investigate or report data for a specific table (e.g. design tradeoffs, specialized reaction steps), leave its array EMPTY [] immediately. Do not invent speculative or placeholder rows.
2. Use only the exact column names defined for each table in the supplied schema. Each row may contain those columns and one temporary string key named local_id, unique within its table. Do not include the SQLite primary-key field; the importer assigns it. Set unavailable optional values to null or omit them. Use valid JSON numeric literals only; never write bare fractions or formulas such as -8/3. Use a decimal value instead.
3. For a foreign-key field, put the referenced row's local_id string, not a number. Example: Catalyst.paper_id="p1", Experiment.catalyst_id="c1", Measurement.experiment_id="x1". Use null only when the relationship is genuinely unknown or inapplicable.
4. Create exactly one Paper row, with local_id="p1". Include title and any other paper metadata supported by the first pages.
5. For Evidence rows, use the exact Evidence columns from the supplied schema. Include the PDF page and section/table/figure in the appropriate location field. In the quote/summary field, extract ONLY the single concise sentence or numerical statement containing the finding (maximum 25-30 words). Do NOT copy entire multi-sentence paragraphs.
6. Link each extracted non-Paper record to its strongest supporting Evidence row wherever the schema has an evidence reference. Do not invent page numbers.
7. Keep units and reported/calculated/inferred status explicit when corresponding columns exist. Do not convert units unless the paper does so.
8. Precision & Completeness: Extract verified catalyst compositions, active site geometry (distances, angles), reaction conditions (temperatures in °C/K, pressures, flow rates, pre-treatments), kinetic barriers (both apparent and intrinsic Ea), thermodynamic parameters (reaction free energies, driving forces), and spectroscopic validations (Raman, UV-Vis, FTIR frequencies).
9. Return JSON only; no commentary or markdown fences.
10. Comprehensive Scope:
- Do not restrict extraction to only the narrow wording of the research question if the paper provides broader experimental validation, operating conditions, or mechanistic parameters.
- Populate ExperimentalCondition and Experiment with actual temperature values, pressures, and flow rates reported in experimental sections.
- Populate Measurement with reported spectroscopic bands (e.g. Raman frequencies in cm-1), intrinsic barriers, or thermodynamic driving forces.
- Always link extracted findings to an Evidence row citing the exact page and section.

Supplied schema (authoritative table and column definitions):
{schema_json}

Paper text, with PDF page numbers:
{page_text}
"""


def stream_orion(model: str, prompt: str, api_key: str, max_retries: int = 8) -> tuple[str, dict[str, Any] | None, str | None]:
    """Call Orion through the OpenAI SDK with connection pooling and jittered backoff on HTTP 429 and transient errors."""
    client = get_orion_client(api_key)
    for attempt in range(1, max_retries + 1):
        text_parts: list[str] = []
        usage: dict[str, Any] | None = None
        finish_reason: str | None = None

        def collect_text(value: Any) -> None:
            if isinstance(value, str):
                text_parts.append(value)
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, str):
                        text_parts.append(item)
                    elif isinstance(item, dict) and isinstance(item.get("text"), str):
                        text_parts.append(item["text"])
                    elif isinstance(getattr(item, "text", None), str):
                        text_parts.append(item.text)

        try:
            with _REQUEST_SEMAPHORE:
                stream = client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": "You extract scientific facts into relational JSON. Follow the provided evidence and schema rules exactly."},
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0,
                    max_tokens=MAX_OUTPUT_TOKENS,
                    stream=True,
                    extra_body={"extra_body": {"chat_template_kwargs": {"enable_thinking": False}}},
                )
                for event in stream:
                    event_usage = getattr(event, "usage", None)
                    if event_usage is not None:
                        usage = event_usage.model_dump() if hasattr(event_usage, "model_dump") else dict(event_usage)
                    for choice in event.choices:
                        collect_text(getattr(choice.delta, "content", None))
                        if choice.finish_reason:
                            finish_reason = choice.finish_reason
                stream.close()

            result = "".join(text_parts).strip()
            if not result:
                raise RuntimeError(
                    f"Orion returned no message content; finish_reason={finish_reason}."
                )
            return result, usage, finish_reason

        except Exception as exc:
            status = getattr(exc, "status_code", None)
            body = getattr(exc, "body", None)
            detail = body if isinstance(body, str) else json.dumps(body, ensure_ascii=False) if body is not None else str(exc)

            # Catch 429 rate limit / max_parallel_requests throttling
            if status == 429 or "429" in str(exc) or "Rate limit" in detail or "max_parallel_requests" in detail:
                wait_time = min(90.0, (4.0 * (2.0 ** (attempt - 1))) + random.uniform(1.0, 4.0))
                print(f"\n[!] [Orion 429 Throttling] Attempt {attempt}/{max_retries}: Hit gateway limit. Pausing {wait_time:.1f}s (exponential backoff)...", flush=True)
                time.sleep(wait_time)
                continue

            # Catch transient 5xx server errors
            if attempt < max_retries and (status in (500, 502, 503, 504) or "timeout" in str(exc).lower()):
                wait_time = min(60.0, (2.5 * (1.8 ** (attempt - 1))) + random.uniform(0.5, 2.0))
                print(f"\n[!] [Orion Server {status}] Attempt {attempt}/{max_retries}: Retrying in {wait_time:.1f}s...", flush=True)
                time.sleep(wait_time)
                continue

            if status is not None:
                raise RuntimeError(f"Orion HTTP {status}: {detail[:1500]}") from None
            raise RuntimeError(f"Orion SDK request failed ({type(exc).__name__}): {str(exc)[:1000]}") from None

    raise RuntimeError(f"Orion request failed after {max_retries} attempts.")

def _normalize_unquoted_fractions(text: str) -> str:
    """Convert bare numeric fractions outside JSON strings to JSON numbers."""
    parts = re.split(r'("(?:\\.|[^"\\])*")', text)
    fraction_pattern = re.compile(r'(?<![\w.])(-?\d+)\s*/\s*(\d+)(?![\w.])')

    def as_decimal(match: re.Match[str]) -> str:
        try:
            return format(Decimal(match.group(1)) / Decimal(match.group(2)), "f")
        except (InvalidOperation, ZeroDivisionError):
            return match.group(0)

    for index in range(0, len(parts), 2):
        parts[index] = fraction_pattern.sub(as_decimal, parts[index])
    return "".join(parts)


def parse_json_response(text: str) -> dict[str, Any]:
    cleaned = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", text, flags=re.IGNORECASE)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0:
        excerpt = repr(cleaned[:600])
        raise ValueError(f"Orion response did not contain a JSON object; response starts with: {excerpt}")
    
    # 1. Try standard JSON parse, then repair bare fractions outside strings.
    if end > start:
        candidate = cleaned[start : end + 1]
        for candidate_variant in (candidate, _normalize_unquoted_fractions(candidate)):
            try:
                parsed = json.loads(candidate_variant)
                if isinstance(parsed, dict) and isinstance(parsed.get("tables"), dict):
                    return parsed
            except json.JSONDecodeError:
                pass

    # 2. Resilient Auto-Repair for truncated JSON
    last_obj = cleaned.rfind("},")
    if last_obj > 0:
        for suffix in ["\n  ]\n}\n}", "\n}\n}", "\n  }\n]\n}", "\n  ]\n}", "\n}"]:
            candidate = _normalize_unquoted_fractions(cleaned[start : last_obj + 1] + suffix)
            try:
                parsed = json.loads(candidate)
                if isinstance(parsed, dict) and isinstance(parsed.get("tables"), dict):
                    print(f"  [Auto-Repair] Successfully recovered truncated JSON ({len(parsed.get('tables', {}))} tables restored).")
                    return parsed
            except json.JSONDecodeError:
                continue

    raise ValueError("Expected a JSON object with a 'tables' object; could not parse or auto-repair.")


def validate_and_insert(db_path: Path, schema_doc: dict[str, Any], output: dict[str, Any]) -> dict[str, int]:
    schema = schema_doc.get("schema", schema_doc)
    definitions = schema["tables"]
    records = output.get("tables", {})
    # Safely ignore any extraneous tables invented by the LLM that are not in the schema
    normalized = {name: records.get(name, []) for name in definitions}
    for table_name, rows in normalized.items():
        if not isinstance(rows, list):
            raise ValueError(f"Expected an array for table {table_name}")
        seen: set[str] = set()
        allowed = set(definitions[table_name].get("columns", {})) | {"local_id"}
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError(f"Rows in {table_name} must be JSON objects")
            local_id = row.get("local_id")
            if local_id is None or not str(local_id).strip():
                candidate = row.get("table_id") or row.get("id") or row.get(f"{table_name.lower()}_id")
                if candidate is not None and str(candidate).strip():
                    local_id = str(candidate).strip()
                else:
                    local_id = f"{table_name.lower()}_{len(seen) + 1}"
                row["local_id"] = local_id
            else:
                local_id = str(local_id).strip()
                row["local_id"] = local_id
            if local_id in seen:
                local_id = f"{local_id}_{len(seen) + 1}"
                row["local_id"] = local_id
            seen.add(local_id)
            extra = set(row) - allowed
            if extra:
                for ex in extra:
                    row.pop(ex, None)
    papers = normalized.get("Paper", [])
    if len(papers) != 1:
        raise ValueError(f"Expected exactly one Paper row; received {len(papers)}")
    if not normalized.get("Evidence"):
        non_paper_rows = any(len(rows) > 0 for name, rows in normalized.items() if name != "Paper")
        if not non_paper_rows:
            # Irrelevant background paper has zero findings for this schema; safely skip insertion
            return {}
        raise ValueError("No Evidence rows were returned; refusing to import unsupported data")

    local_maps: dict[str, dict[str, int]] = {}
    connection = sqlite3.connect(db_path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        with connection:
            for table_name, table in definitions.items():
                pk_name = table["primary_key"]["name"]
                existing_label = None
                if table_name == "Paper":
                    existing_label = papers[0].get("paper_label")
                    if existing_label:
                        duplicate = connection.execute(
                            'SELECT 1 FROM "Paper" WHERE "paper_label" = ?', (existing_label,)
                        ).fetchone()
                        if duplicate:
                            raise ValueError(f"Paper already exists in database: {existing_label}")
                max_id = connection.execute(
                    f"SELECT COALESCE(MAX({quote(pk_name)}), 0) FROM {quote(table_name)}"
                ).fetchone()[0]
                local_maps[table_name] = {
                    row["local_id"]: max_id + index
                    for index, row in enumerate(normalized[table_name], start=1)
                }

            # Insert with foreign-key columns temporarily NULL, then resolve them
            # once every local row has its permanent SQLite ID.
            pending_updates: list[tuple[str, str, int, str, int]] = []
            inserted_counts: dict[str, int] = {}
            for table_name, table in definitions.items():
                columns = table["columns"]
                pk_name = table["primary_key"]["name"]
                inserted_counts[table_name] = 0
                for row in normalized[table_name]:
                    local_id = row["local_id"]
                    values: dict[str, Any] = {pk_name: local_maps[table_name][local_id]}
                    for column_name, column in columns.items():
                        if column_name == pk_name:
                            continue
                        value = row.get(column_name)
                        if column.get("type") == "reference" and value is not None:
                            target_table, _, target_column = column["references"].partition(".")
                            if target_table not in definitions:
                                raise ValueError(f"Unknown reference target {target_table}")
                            target_pk = definitions[target_table]["primary_key"]["name"]
                            if target_column != target_pk:
                                if target_column in ("table_id", "id", f"{target_table.lower()}_id", pk_name) or target_column not in definitions[target_table]["columns"]:
                                    target_column = target_pk
                                else:
                                    raise ValueError(
                                        f"Reference {table_name}.{column_name} targets non-primary key "
                                        f"{column['references']}; importer needs explicit handling"
                                    )
                            if not isinstance(value, str) or value not in local_maps[target_table]:
                                values[column_name] = None
                            else:
                                pending_updates.append(
                                    (table_name, column_name, local_maps[table_name][local_id], target_table, local_maps[target_table][value])
                                )
                                values[column_name] = None
                        elif column.get("type") == "boolean" and value is not None:
                            if value not in (True, False, 0, 1):
                                raise ValueError(f"Invalid boolean for {table_name}.{column_name}: {value!r}")
                            values[column_name] = int(value)
                        else:
                            values[column_name] = value

                    names = list(values)
                    placeholders = ", ".join("?" for _ in names)
                    sql = (
                        f"INSERT INTO {quote(table_name)} "
                        f"({', '.join(quote(name) for name in names)}) "
                        f"VALUES ({placeholders})"
                    )
                    connection.execute(sql, [values[name] for name in names])
                    inserted_counts[table_name] += 1

            for table_name, column_name, source_id, _, target_id in pending_updates:
                pk_name = definitions[table_name]["primary_key"]["name"]
                connection.execute(
                    f"UPDATE {quote(table_name)} SET {quote(column_name)} = ? WHERE {quote(pk_name)} = ?",
                    (target_id, source_id),
                )

            fk_errors = list(connection.execute("PRAGMA foreign_key_check"))
            if fk_errors:
                raise ValueError(f"Foreign-key check failed: {fk_errors[:10]}")
        return inserted_counts
    finally:
        connection.close()


def print_preview(parsed: dict[str, Any]) -> None:
    counts = {name: len(rows) for name, rows in parsed["tables"].items() if isinstance(rows, list) and rows}
    print("Rows proposed by table:")
    for name, count in counts.items():
        print(f"  {name}: {count}")
    print("\nPreview of proposed rows (up to 2 per table):")
    for name, rows in parsed["tables"].items():
        if not rows:
            continue
        for row in rows[:2]:
            preview = json.dumps(row, ensure_ascii=False, separators=(",", ":"))
            if len(preview) > 500:
                preview = preview[:497] + "..."
            print(f"  {name}: {preview}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", required=True, type=Path)
    parser.add_argument("--pdf", type=Path, help="PDF to extract (omit when using --import-json)")
    parser.add_argument("--import-json", type=Path, help="Review and import a previously saved extraction without calling Orion")
    parser.add_argument("--db", required=True, type=Path)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--output-json", type=Path, help="Where to save the raw relational extraction JSON")
    args = parser.parse_args()

    if bool(args.pdf) == bool(args.import_json):
        parser.error("Provide exactly one of --pdf or --import-json")
    for path in (args.schema, args.db, args.pdf, args.import_json):
        if path is None:
            continue
        if not path.is_file():
            raise FileNotFoundError(path)

    schema_doc = json.loads(args.schema.read_text(encoding="utf-8"))
    if args.import_json:
        parsed = json.loads(args.import_json.read_text(encoding="utf-8"))
        if not isinstance(parsed, dict) or not isinstance(parsed.get("tables"), dict):
            raise ValueError("Import JSON must contain a 'tables' object")
        print_preview(parsed)
        if input("Insert these reviewed rows into SQLite? [y/N] ").strip().lower() != "y":
            print("Stopped; the database was not changed.")
            return 0
        inserted = validate_and_insert(args.db, schema_doc, parsed)
        print("Inserted rows:")
        for name, count in inserted.items():
            if count:
                print(f"  {name}: {count}")
        print(f"Database updated: {args.db}")
        return 0

    api_key = os.environ.get("ORION_API_KEY")
    if not api_key:
        raise RuntimeError("ORION_API_KEY is not set. Set it in your terminal; do not paste it into this script or chat.")

    pages = read_pdf(args.pdf)
    prompt = build_prompt(schema_doc, pages, args.pdf.name)
    estimated_input = int(len(prompt) / 4 * 1.2)
    estimated_max_cost = (
        estimated_input * INPUT_BAHT_PER_MILLION + MAX_OUTPUT_TOKENS * OUTPUT_BAHT_PER_MILLION
    ) / 1_000_000
    print(f"Paper: {args.pdf.name}")
    print(f"Model: {args.model}")
    print(f"Pages with extractable text: {len(pages)}")
    print(f"Estimated input: about {estimated_input:,} tokens (character-based, with margin)")
    print(f"Maximum output reserved: {MAX_OUTPUT_TOKENS:,} tokens")
    print(f"Estimated upper-bound charge at listed Qwen 3.8-27B rates: about THB {estimated_max_cost:.3f}")
    print("This estimate is approximate; actual Orion usage is shown in its portal history.")
    if input("Send this one paper to Orion? [y/N] ").strip().lower() != "y":
        print("Stopped before sending any request.")
        return 0

    response_text, usage, finish_reason = stream_orion(args.model, prompt, api_key)
    output_path = args.output_json or args.db.with_name(args.pdf.stem + "_relational.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path = output_path.with_name(output_path.name + ".raw.txt")
    raw_path.write_text(response_text, encoding="utf-8")
    print(f"Saved raw model response for diagnostics: {raw_path}")
    if finish_reason == "length":
        raise RuntimeError(f"Orion stopped at the output limit before a complete answer; raw response saved to {raw_path}")
    parsed = parse_json_response(response_text)
    output_path.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved extraction JSON to: {output_path}")
    if usage:
        print(f"Orion usage metadata: {json.dumps(usage, ensure_ascii=False)}")
    else:
        print("Orion did not return usage metadata; check the portal history for actual usage.")

    print_preview(parsed)
    if input("Insert these rows into SQLite now? [y/N] ").strip().lower() != "y":
        print("Extraction saved for review; the database was not changed.")
        return 0

    inserted = validate_and_insert(args.db, schema_doc, parsed)
    print("Inserted rows:")
    for name, count in inserted.items():
        if count:
            print(f"  {name}: {count}")
    print(f"Database updated: {args.db}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (requests.RequestException, ValueError, RuntimeError, FileNotFoundError, sqlite3.Error) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)

