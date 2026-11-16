"""
patch_schema_resume.py
Adds instant resume when out_file already exists.
"""
from pathlib import Path

target_file = Path("benchmark/scripts/schema_discovery_parallel.py")
content = target_file.read_text(encoding="utf-8")

old_code = '''    out_file = output_path or root_dir / "benchmark" / "results" / "schema_discovery" / f"{dataset}_parallel_schema.json"

    print("=" * 80)'''

new_code = '''    out_file = output_path or root_dir / "benchmark" / "results" / "schema_discovery" / f"{dataset}_parallel_schema.json"

    if resume and out_file.exists():
        try:
            cached_schema = json.loads(out_file.read_text(encoding="utf-8"))
            if cached_schema.get("schema", {}).get("tables"):
                print(f"[*] Reusing already completed schema: {out_file.name} ({len(cached_schema['schema']['tables'])} tables)")
                return cached_schema
        except Exception:
            pass

    print("=" * 80)'''

content_norm = content.replace("\r\n", "\n")
old_code_norm = old_code.replace("\r\n", "\n")

if old_code_norm in content_norm:
    content_norm = content_norm.replace(old_code_norm, new_code.replace("\r\n", "\n"))
    target_file.write_text(content_norm, encoding="utf-8")
    print("SUCCESS: Patched schema_discovery_parallel.py with instant resume.")
else:
    print("ERROR: old_code not found.")

