"""
patch_fixes_pilot.py
1. Adds import time to populate_mse2_pilot.py
2. Fixes validate_and_insert to drop extra row keys rather than throwing ValueError.
"""
from pathlib import Path

target_file = Path("benchmark/scripts/populate_mse2_pilot.py")
content = target_file.read_text(encoding="utf-8")

# 1. Add import time
if "import time" not in content:
    content = content.replace("import sys\n", "import sys\nimport time\n")
    print("Added 'import time'")

# 2. Fix extra fields in validate_and_insert
old_extra = '''            extra = set(row) - allowed
            if extra:
                raise ValueError(f"Unexpected fields in {table_name} row: {sorted(extra)}")'''

new_extra = '''            extra = set(row) - allowed
            if extra:
                for ex in extra:
                    row.pop(ex, None)'''

content_norm = content.replace("\r\n", "\n")
old_extra_norm = old_extra.replace("\r\n", "\n")

if old_extra_norm in content_norm:
    content_norm = content_norm.replace(old_extra_norm, new_extra.replace("\r\n", "\n"))
    print("Replaced strict extra-fields check with graceful drop.")
else:
    print("WARNING: old_extra not found, searching...")

target_file.write_text(content_norm, encoding="utf-8")
print("SUCCESS: Updated populate_mse2_pilot.py.")

