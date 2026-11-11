import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOLDOUT_DIR = ROOT / "benchmark" / "results" / "holdout"

for pid in range(1, 21):
    fname = "holdout_comparison_summary.json" if pid == 1 else f"holdout_h{pid}_comparison_summary.json"
    p = HOLDOUT_DIR / fname
    data = json.loads(p.read_text(encoding="utf-8"))
    first_q = data[0]
    keys = list(first_q.keys())
    print(f"H{pid}: {keys}")

