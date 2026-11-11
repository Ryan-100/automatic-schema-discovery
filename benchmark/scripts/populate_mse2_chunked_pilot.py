"""Extract one MSE2 paper in small page chunks, save each JSON part, then merge.

The script calls Orion only after an explicit cost confirmation. It uses the
existing pilot's schema validation and SQLite importer. Chunk outputs are
saved separately so a failed request does not discard completed work.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

import populate_mse2_pilot as pilot


MODEL_RATES = {
    "Mango 1.5-9B": (1.0, 8.0),
    "Qwen 3.8-27B": (2.0, 16.0),
    "Qwen 3.8-Flash-Next": (3.0, 16.0),
    "Qwen 3.8-27B-NVFP4": (3.0, 18.0),
}
DEFAULT_CHUNK_OUTPUT_TOKENS = 4096


def make_chunks(pages: list[dict[str, Any]], pages_per_chunk: int) -> list[list[dict[str, Any]]]:
    return [pages[i : i + pages_per_chunk] for i in range(0, len(pages), pages_per_chunk)]


def chunk_prompt(
    schema_doc: dict[str, Any],
    pages: list[dict[str, Any]],
    pdf_name: str,
    chunk_index: int,
    chunk_count: int,
) -> str:
    prompt = pilot.build_prompt(schema_doc, pages, pdf_name)
    prompt += "\n\nCompact-output requirement: Return minified JSON (no indentation or markdown). Omit optional keys whose value would be null; the importer fills omitted columns as NULL. Do not repeat the same fact in Evidence, notes, and Measurement. Preserve each distinct numeric result and link it to evidence. Keep only supported, schema-relevant records. Finish the complete JSON object."
    prompt = prompt.replace(
        '4. Create exactly one Paper row, with local_id="p1". Include title and any other paper metadata supported by the first pages.',
        '4. This is chunk ' + str(chunk_index + 1) + ' of ' + str(chunk_count) + '. '
        + ('Create exactly one Paper row with local_id="paper1".' if chunk_index == 0
           else 'Return an empty Paper array; the first chunk already creates the one Paper row. '
                'Use paper_id="paper1" for this paper in foreign keys.')
        + ' Include paper metadata only when supported by this chunk.',
    )
    prompt = prompt.replace(
        '3. For a foreign-key field, put the referenced row\'s local_id string, not a number. Example: Catalyst.paper_id="p1", Experiment.catalyst_id="c1", Measurement.experiment_id="x1". Use null only when the relationship is genuinely unknown or inapplicable.',
        '3. This is an independent page chunk. Link records only to rows included in this same chunk, '
        'except paper_id fields, which must be "paper1". Use each target row local_id string. '
        'Do not create cross-chunk references; use null when the target is not in this chunk.',
    )
    prompt = prompt.replace(
        'Paper text, with PDF page numbers:',
        f'Page-limited input: this request contains only chunk {chunk_index + 1} of {chunk_count}. '
        'Extract only facts supported by these pages. Do not assume this is the entire paper.\n\n'
        'Paper text, with PDF page numbers:',
    )
    return prompt


def remap_chunk(
    parsed: dict[str, Any], schema_doc: dict[str, Any], chunk_index: int
) -> dict[str, list[dict[str, Any]]]:
    schema = schema_doc.get("schema", schema_doc)
    definitions = schema["tables"]
    tables = parsed.get("tables")
    if not isinstance(tables, dict):
        raise ValueError("Chunk response must contain a 'tables' object")

    rows_by_table: dict[str, list[dict[str, Any]]] = {}
    id_maps: dict[str, dict[str, str]] = {}
    for table_name in definitions:
        rows = tables.get(table_name, [])
        if not isinstance(rows, list):
            raise ValueError(f"Expected an array for {table_name} in chunk {chunk_index + 1}")
        if table_name == "Paper" and chunk_index > 0:
            rows = []
        rows_by_table[table_name] = rows
        mapping: dict[str, str] = {}
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError(f"Expected object rows in {table_name}")
            local_id = row.get("local_id")
            if not isinstance(local_id, str) or not local_id:
                raise ValueError(f"Missing local_id in {table_name}, chunk {chunk_index + 1}")
            if local_id in mapping:
                raise ValueError(f"Duplicate local_id {local_id!r} in {table_name}, chunk {chunk_index + 1}")
            mapping[local_id] = "paper1" if table_name == "Paper" else f"c{chunk_index + 1:02d}_{local_id}"
        id_maps[table_name] = mapping

    remapped: dict[str, list[dict[str, Any]]] = {}
    for table_name, rows in rows_by_table.items():
        columns = definitions[table_name].get("columns", {})
        remapped[table_name] = []
        for original in rows:
            row = dict(original)
            old_id = row["local_id"]
            row["local_id"] = id_maps[table_name][old_id]
            for column_name, column in columns.items():
                if column.get("type") != "reference":
                    continue
                value = row.get(column_name)
                if value is None:
                    continue
                target_table = str(column.get("references", "")).partition(".")[0]
                if target_table == "Paper":
                    row[column_name] = "paper1"
                elif isinstance(value, str) and value in id_maps.get(target_table, {}):
                    row[column_name] = id_maps[target_table][value]
                else:
                    raise ValueError(
                        f"Unresolved reference in chunk {chunk_index + 1}: "
                        f"{table_name}.{column_name}={value!r}; target row is not in this chunk"
                    )
            remapped[table_name].append(row)
    return remapped


def load_part(path: Path, schema_doc: dict[str, Any], chunk_index: int) -> dict[str, list[dict[str, Any]]]:
    parsed = json.loads(path.read_text(encoding="utf-8"))
    return remap_chunk(parsed, schema_doc, chunk_index)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", required=True, type=Path)
    parser.add_argument("--pdf", required=True, type=Path)
    parser.add_argument("--db", required=True, type=Path)
    parser.add_argument("--model", default="Qwen 3.8-27B")
    parser.add_argument("--pages-per-chunk", type=int, default=2)
    parser.add_argument("--max-chunks", type=int, default=1,
                        help="Maximum new requests this run; defaults to one small diagnostic chunk")
    parser.add_argument("--resume", action="store_true",
                        help="Reuse saved chunk JSON files and request only missing chunks")
    parser.add_argument("--parts-dir", type=Path,
                        help="Folder for per-chunk JSON (default: <db-name>_parts)")
    parser.add_argument("--output-json", type=Path,
                        help="Combined JSON path, written only when every chunk is available")
    parser.add_argument("--max-output-tokens", type=int, default=DEFAULT_CHUNK_OUTPUT_TOKENS)
    args = parser.parse_args()

    if args.pages_per_chunk < 1 or args.max_chunks < 1 or args.max_output_tokens < 256:
        parser.error("pages-per-chunk/max-chunks must be positive and max-output-tokens at least 256")
    for path in (args.schema, args.pdf, args.db):
        if not path.is_file():
            raise FileNotFoundError(path)
    if args.model not in MODEL_RATES:
        raise ValueError(f"No cost estimate is configured for {args.model!r}; choose a listed Orion model")

    schema_doc = json.loads(args.schema.read_text(encoding="utf-8"))
    pages = pilot.read_pdf(args.pdf)
    chunks = make_chunks(pages, args.pages_per_chunk)
    parts_dir = args.parts_dir or args.db.with_name(args.db.stem + "_parts")
    output_path = args.output_json or args.db.with_name(args.pdf.stem + "_chunked_relational.json")
    parts_dir.mkdir(parents=True, exist_ok=True)

    if not args.resume and any(parts_dir.glob("chunk_*.json")):
        raise RuntimeError(f"Chunk files already exist in {parts_dir}; use --resume to reuse them or choose another --parts-dir")

    api_key = os.environ.get("ORION_API_KEY")
    saved: dict[int, dict[str, list[dict[str, Any]]]] = {}
    prompts: dict[int, str] = {}
    new_indices: list[int] = []
    for index, page_chunk in enumerate(chunks):
        part_path = parts_dir / f"chunk_{index + 1:02d}.json"
        if args.resume and part_path.is_file():
            saved[index] = load_part(part_path, schema_doc, index)
            continue
        prompts[index] = chunk_prompt(schema_doc, page_chunk, args.pdf.name, index, len(chunks))
        new_indices.append(index)

    run_indices = new_indices[:args.max_chunks]
    if run_indices and not api_key:
        raise RuntimeError("ORION_API_KEY is not set. Set it in your terminal; do not paste it into this script or chat.")

    input_rate, output_rate = MODEL_RATES[args.model]
    estimated_input = sum(int(len(prompts[i]) / 4 * 1.2) for i in run_indices)
    estimated_cost = (estimated_input * input_rate + len(run_indices) * args.max_output_tokens * output_rate) / 1_000_000
    print(f"Paper: {args.pdf.name}")
    print(f"Model: {args.model}; pages per chunk: {args.pages_per_chunk}")
    print(f"PDF pages with text: {len(pages)}; total chunks: {len(chunks)}")
    print(f"New chunks to send this run: {len(run_indices)} (maximum {args.max_chunks})")
    print(f"Maximum output per request: {args.max_output_tokens:,} tokens")
    print(f"Estimated upper-bound charge for these requests: about THB {estimated_cost:.3f}")
    print(f"Chunk JSON folder: {parts_dir}")
    print("This is a planning estimate; actual usage appears in the Orion portal.")

    if run_indices and input("Send these small page chunk(s) to Orion? [y/N] ").strip().lower() != "y":
        print("Stopped before sending any request.")
        return 0

    pilot.MAX_OUTPUT_TOKENS = args.max_output_tokens
    for index in run_indices:
        part_path = parts_dir / f"chunk_{index + 1:02d}.json"
        print(f"\nRequesting chunk {index + 1}/{len(chunks)} ({len(chunks[index])} pages)...")
        response_text, usage, finish_reason = pilot.stream_orion(args.model, prompts[index], api_key or "")
        raw_path = parts_dir / f"chunk_{index + 1:02d}.raw.txt"
        raw_path.write_text(response_text, encoding="utf-8")
        print(f"Saved raw model response for diagnostics: {raw_path}")
        if finish_reason == "length":
            raise RuntimeError(f"Orion stopped at the output limit before a complete answer; raw response saved to {raw_path}")
        parsed = pilot.parse_json_response(response_text)
        # Validate before saving; use a temporary in-memory validation pass for IDs/columns.
        remap_chunk(parsed, schema_doc, index)
        part_path.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
        saved[index] = remap_chunk(parsed, schema_doc, index)
        print(f"Saved chunk JSON: {part_path}")
        if usage:
            print(f"Usage: {json.dumps(usage, ensure_ascii=False)}")

    missing = [i for i in range(len(chunks)) if i not in saved]
    if missing:
        print(f"\nDiagnostic/partial run only: {len(saved)} of {len(chunks)} chunks are saved.")
        print("No combined JSON was created and the database was not changed.")
        print("If the JSON output looked good, run again with --resume and a larger --max-chunks value.")
        return 0

    merged = {table_name: [] for table_name in schema_doc.get("schema", schema_doc)["tables"]}
    for index in range(len(chunks)):
        for table_name, rows in saved[index].items():
            merged[table_name].extend(rows)
    combined = {"tables": merged}
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(combined, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved combined JSON: {output_path}")
    pilot.print_preview(combined)
    if input("Insert these combined rows into SQLite? [y/N] ").strip().lower() != "y":
        print("Combined extraction saved for review; the database was not changed.")
        return 0
    inserted = pilot.validate_and_insert(args.db, schema_doc, combined)
    print("Inserted rows:")
    for table_name, count in inserted.items():
        if count:
            print(f"  {table_name}: {count}")
    print(f"Database updated: {args.db}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (pilot.requests.RequestException, ValueError, RuntimeError, FileNotFoundError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)


