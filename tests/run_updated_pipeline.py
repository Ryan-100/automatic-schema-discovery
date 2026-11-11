import json
import time
from pathlib import Path

from pipeline.pdf_ingestion import parse_pdf_document

ROOT = Path(__file__).resolve().parents[1]
PAPERS = ROOT / "research" / "literature-review" / "source-papers"
OUTPUT = ROOT / "artifacts" / "pdf-ingestion"


def run_both():
    papers = [
        ("AutoSchema.pdf", "AutoSchema_updated.json"),
        (
            "schema-miner-pro- Agentic AI for Ontology Grounding Over LLM-Discovered Scientific Schemas in a Human-in-the-Loop Workflow.pdf",
            "schema-miner-pro_updated.json",
        ),
    ]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for filename, output_name in papers:
        pdf_path = PAPERS / filename
        print(f"=== RUNNING UPDATED PIPELINE ON {filename} ===")
        started = time.time()
        result = parse_pdf_document(str(pdf_path))
        elapsed = time.time() - started
        output_path = OUTPUT / output_name
        output_path.write_text(
            json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(f"Saved: {output_path}")
        print(f"  Parser: {result['debug'].get('parser_used')}")
        print(f"  Classifier: {result['debug'].get('classifier_used')}")
        print(f"  Sections before LLM: {result['debug'].get('sections_before_llm')}")
        print(f"  Sections after LLM: {len(result['sections'])}")
        print(f"  Time: {elapsed:.2f}s")
        print(f"  Tables: {len(result['tables'])}")
        print(f"  Figures: {len(result['figures'])}")
        print(f"  Confidence: {result['metadata']['parse_confidence']}\n")


if __name__ == "__main__":
    run_both()
