"""
patch_parallel_resilience.py
Prevents one bad paper from aborting all other workers in populate_mse2_parallel.py.
"""
from pathlib import Path

target_file = Path("benchmark/scripts/populate_mse2_parallel.py")
content = target_file.read_text(encoding="utf-8")

old_code = '''        for future in as_completed(futures):
            pdf_path = futures[future]
            try:
                p_path, parsed, dur = future.result()
                extracted_results.append(parsed)
            except Exception as e:
                print(f"[!] Extraction failed for {pdf_path.name}: {e}", file=sys.stderr)
                raise e'''

new_code = '''        for future in as_completed(futures):
            pdf_path = futures[future]
            try:
                p_path, parsed, dur = future.result()
                extracted_results.append(parsed)
            except Exception as e:
                print(f"[!] Warning: Extraction failed for {pdf_path.name}: {e}. Continuing with remaining papers...", file=sys.stderr)'''

content_norm = content.replace("\r\n", "\n")
old_code_norm = old_code.replace("\r\n", "\n")

if old_code_norm in content_norm:
    content_norm = content_norm.replace(old_code_norm, new_code.replace("\r\n", "\n"))
    target_file.write_text(content_norm, encoding="utf-8")
    print("SUCCESS: Patched populate_mse2_parallel.py with fault-tolerant worker handling.")
else:
    print("ERROR: old_code not found.")

