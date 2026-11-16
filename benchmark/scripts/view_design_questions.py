"""
view_design_questions.py
Quick summary of the 60 catalyst design questions.
"""
import json
from pathlib import Path

path = Path("benchmark/data/mse2_design_questions.json")
data = json.loads(path.read_text(encoding="utf-8"))

print(f"=== MSE2 Catalyst Design Benchmark ({len(data['design_questions'])} Questions across {data['metadata']['corpus_papers']} Papers) ===")

papers = {}
for q in data["design_questions"]:
    pid = q["paper_id"]
    if pid not in papers:
        papers[pid] = []
    papers[pid].append(q)

for pid in sorted(papers.keys()):
    p_qs = papers[pid]
    p_title = p_qs[0].get("source_paper_title", "Unknown")
    print(f"\n{'='*75}")
    print(f"Paper {pid:02d}: {p_title[:70]}...")
    print(f"Reaction: {p_qs[0]['target_reaction']} | System: {p_qs[0]['catalytic_system']}")
    for q in p_qs:
        print(f"\n  [{q['question_id']}] Axis: {q['design_axis']}")
        print(f"  Challenge: {q['design_question']}")
        print(f"  Key Knobs: {', '.join(q['key_design_parameters'][:2])}")
        print(f"  Target Metrics: {q['target_performance_metrics']}")
