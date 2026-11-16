"""
patch_unresolved_fk.py
Gracefully sets unresolved local FK references to None (NULL in SQLite) instead of throwing ValueError.
"""
from pathlib import Path

target_file = Path("benchmark/scripts/populate_mse2_pilot.py")
content = target_file.read_text(encoding="utf-8")

old_code = '''                            if not isinstance(value, str) or value not in local_maps[target_table]:
                                raise ValueError(
                                    f"Unresolved local reference {table_name}.{column_name}={value!r}"
                                )
                            pending_updates.append(
                                (table_name, column_name, local_maps[table_name][local_id], target_table, local_maps[target_table][value])
                            )
                            values[column_name] = None'''

new_code = '''                            if not isinstance(value, str) or value not in local_maps[target_table]:
                                values[column_name] = None
                            else:
                                pending_updates.append(
                                    (table_name, column_name, local_maps[table_name][local_id], target_table, local_maps[target_table][value])
                                )
                                values[column_name] = None'''

content_norm = content.replace("\r\n", "\n")
old_code_norm = old_code.replace("\r\n", "\n")

if old_code_norm in content_norm:
    content_norm = content_norm.replace(old_code_norm, new_code.replace("\r\n", "\n"))
    target_file.write_text(content_norm, encoding="utf-8")
    print("SUCCESS: Patched unresolved FK handling in populate_mse2_pilot.py.")
else:
    print("ERROR: old_code not found.")

