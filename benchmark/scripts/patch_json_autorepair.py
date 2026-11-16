"""
patch_json_autorepair.py
Adds robust truncation auto-repair to parse_json_response in populate_mse2_pilot.py.
"""
from pathlib import Path

target_file = Path("benchmark/scripts/populate_mse2_pilot.py")
content = target_file.read_text(encoding="utf-8")

old_code = '''def parse_json_response(text: str) -> dict[str, Any]:
    cleaned = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", text, flags=re.IGNORECASE)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end < start:
        excerpt = repr(cleaned[:600])
        raise ValueError(f"Orion response did not contain a JSON object; response starts with: {excerpt}")
    parsed = json.loads(cleaned[start : end + 1])
    if not isinstance(parsed, dict) or not isinstance(parsed.get("tables"), dict):
        raise ValueError("Expected a JSON object with a 'tables' object")
    return parsed'''

new_code = '''def parse_json_response(text: str) -> dict[str, Any]:
    cleaned = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", text, flags=re.IGNORECASE)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0:
        excerpt = repr(cleaned[:600])
        raise ValueError(f"Orion response did not contain a JSON object; response starts with: {excerpt}")
    
    # 1. Try standard JSON parse
    if end > start:
        try:
            parsed = json.loads(cleaned[start : end + 1])
            if isinstance(parsed, dict) and isinstance(parsed.get("tables"), dict):
                return parsed
        except json.JSONDecodeError:
            pass

    # 2. Resilient Auto-Repair for truncated JSON
    last_obj = cleaned.rfind("},")
    if last_obj > 0:
        for suffix in ["\\n  ]\\n}\\n}", "\\n}\\n}", "\\n  }\\n]\\n}", "\\n  ]\\n}", "\\n}"]:
            candidate = cleaned[start : last_obj + 1] + suffix
            try:
                parsed = json.loads(candidate)
                if isinstance(parsed, dict) and isinstance(parsed.get("tables"), dict):
                    print(f"  [Auto-Repair] Successfully recovered truncated JSON ({len(parsed.get('tables', {}))} tables restored).")
                    return parsed
            except json.JSONDecodeError:
                continue

    raise ValueError("Expected a JSON object with a 'tables' object; could not parse or auto-repair.")'''

content_norm = content.replace("\r\n", "\n")
old_code_norm = old_code.replace("\r\n", "\n")

if old_code_norm in content_norm:
    content_norm = content_norm.replace(old_code_norm, new_code.replace("\r\n", "\n"))
    target_file.write_text(content_norm, encoding="utf-8")
    print("SUCCESS: Patched parse_json_response with auto-repair.")
else:
    print("ERROR: old_code not found in content.")

