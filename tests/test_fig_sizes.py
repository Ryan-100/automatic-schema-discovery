from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fitz
from pipeline.pdf_ingestion import process_single_page_layout

ROOT = Path(__file__).resolve().parents[1]
PAPERS = ROOT / "research" / "literature-review" / "source-papers"
FILES = [
    "AutoSchema.pdf",
    "schema-miner-pro- Agentic AI for Ontology Grounding Over LLM-Discovered Scientific Schemas in a Human-in-the-Loop Workflow.pdf",
]

for filename in FILES:
    pdf_path = PAPERS / filename
    doc = fitz.open(pdf_path)
    print(f"=== {filename} ===")
    total_figs = 0
    kept_figs = 0
    for page_num in range(1, len(doc) + 1):
        page_result = process_single_page_layout(doc, page_num, [])
        for figure in page_result["figures"]:
            total_figs += 1
            bbox = figure["bbox"]
            width = bbox[2] - bbox[0]
            height = bbox[3] - bbox[1]
            kept = width >= 100.0 and height >= 100.0
            kept_figs += int(kept)
            status = "KEPT" if kept else "SKIPPED (<100pt)"
            print(f"  Page {page_num:2d} {figure['fig_id']}: {width:6.1f} x {height:6.1f} pt -> {status}")
    print(f"Total: {total_figs} | Kept: {kept_figs} | Skipped: {total_figs - kept_figs}\n")
