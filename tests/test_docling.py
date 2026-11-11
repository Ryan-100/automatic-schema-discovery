"""
tests/test_docling.py
Run Docling on a target PDF, export to Markdown and JSON, and count detected sections, tables, and figures.
"""

import sys
import json
from pathlib import Path

def main():
    if len(sys.argv) < 2:
        print("Usage: python tests/test_docling.py <path_to_pdf>")
        sys.exit(1)

    pdf_path = Path(sys.argv[1]).resolve()
    if not pdf_path.exists():
        print(f"Error: File not found: {pdf_path}")
        sys.exit(1)

    paper_stem = pdf_path.stem
    out_dir = Path("artifacts/docling_test").resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"Running Docling on: {pdf_path.name}")
    from docling.document_converter import DocumentConverter

    converter = DocumentConverter()
    result = converter.convert(str(pdf_path))
    doc = result.document

    # 1. Export Markdown
    md_content = doc.export_to_markdown()
    md_path = out_dir / f"{paper_stem}.md"
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md_content)

    # 2. Export JSON / Dict
    json_path = out_dir / f"{paper_stem}.json"
    if hasattr(doc, "export_to_dict"):
        doc_dict = doc.export_to_dict()
    elif hasattr(doc, "model_dump"):
        doc_dict = doc.model_dump()
    else:
        doc_dict = json.loads(doc.model_dump_json())

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(doc_dict, f, indent=2, ensure_ascii=False)

    # 3. Count sections, tables, and figures
    # Table count
    table_count = len(doc.tables) if hasattr(doc, "tables") else len(doc_dict.get("tables", []))

    # Figure count
    if hasattr(doc, "pictures"):
        figure_count = len(doc.pictures)
    elif hasattr(doc, "figures"):
        figure_count = len(doc.figures)
    else:
        figure_count = len(doc_dict.get("pictures", doc_dict.get("figures", [])))

    # Section count
    section_count = 0
    # Check iterate_items or doc_dict texts
    if hasattr(doc, "iterate_items"):
        for item, _ in doc.iterate_items():
            label = getattr(item, "label", None)
            label_str = str(label).lower()
            if "section_header" in label_str or "heading" in label_str:
                section_count += 1
    else:
        # Fallback to inspecting serialized dict
        texts = doc_dict.get("texts", [])
        for t in texts:
            lbl = str(t.get("label", "")).lower()
            if "section_header" in lbl or "heading" in lbl:
                section_count += 1

    print("\n--- Docling Detection Results ---")
    print(f"Paper:   {pdf_path.name}")
    print(f"Sections: {section_count}")
    print(f"Tables:   {table_count}")
    print(f"Figures:  {figure_count}")
    print(f"Saved to: {md_path}")
    print(f"          {json_path}")

if __name__ == "__main__":
    main()

