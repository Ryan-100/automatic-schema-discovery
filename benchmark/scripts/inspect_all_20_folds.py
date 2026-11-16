"""
inspect_all_20_folds.py
Dumps details of all 20 papers and their 3 existing questions.
"""
import json
from pathlib import Path

data = json.loads(Path("benchmark/results/holdout/all_20_folds_unified.json").read_text(encoding="utf-8"))

for f in data:
    print(f"\n{'='*70}")
    print(f"Paper {f['fold_id']:02d}: {f['title']}")
    print(f"Catalyst: {f.get('catalyst')} | Framework: {f.get('framework')} | Topic: {f.get('research_topic')}")
    print("Existing 3 Questions:")
    for q in f.get("questions", []):
        print(f"  [{q['question_id']}] {q['question']}")

