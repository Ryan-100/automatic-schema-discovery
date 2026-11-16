"""
patch_parallel_db_init.py
Ensures build_database is called to initialize tables before insertion in populate_mse2_parallel.py.
"""
from pathlib import Path

target_file = Path("benchmark/scripts/populate_mse2_parallel.py")
content = target_file.read_text(encoding="utf-8")

# Add import
if "from build_mse2_database import build_database" not in content:
    content = content.replace("from populate_mse2_pilot import", "from build_mse2_database import build_database\nfrom populate_mse2_pilot import")
    print("Added import build_database")

# Add database initialization
old_insert = '''    # Backup if db already exists
    if db_path.exists():
        backup_path = work_dir / f"{db_path.stem}_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        shutil.copy2(db_path, backup_path)
        print(f"  -> Saved backup to: {backup_path.name}")

    total_inserted = {}'''

new_insert = '''    # Backup if db already exists, or initialize tables if fresh
    if db_path.exists():
        backup_path = work_dir / f"{db_path.stem}_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        shutil.copy2(db_path, backup_path)
        print(f"  -> Saved backup to: {backup_path.name}")
    else:
        print(f"  -> Initializing fresh SQLite schema at: {db_path.name}")
        build_database(schema_path, db_path)

    total_inserted = {}'''

content_norm = content.replace("\r\n", "\n")
old_insert_norm = old_insert.replace("\r\n", "\n")

if old_insert_norm in content_norm:
    content_norm = content_norm.replace(old_insert_norm, new_insert.replace("\r\n", "\n"))
    target_file.write_text(content_norm, encoding="utf-8")
    print("SUCCESS: Patched populate_mse2_parallel.py with database table initialization.")
else:
    print("ERROR: old_insert not found.")

