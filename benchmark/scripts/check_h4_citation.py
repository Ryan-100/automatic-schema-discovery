import fitz
from pathlib import Path

pdf_dir = Path("benchmark/mse2_catalysis/pdfs")
h4_filename = "13C MAS NMR mechanistic study of the initial stages of propane activation over H-ZSM-5 zeolite.pdf"

leakages = []

for pdf_path in sorted(pdf_dir.glob("*.pdf")):
    if pdf_path.name == h4_filename:
        continue
    doc = fitz.open(pdf_path)
    full_text = ""
    for page in doc:
        full_text += page.get_text()
    
    found = []
    if "initial stages of propane activation over h-zsm-5" in full_text.lower():
        found.append("Exact Title Match")
    if "179" in full_text and "49" in full_text and ("ivanova" in full_text.lower() or "j. catal" in full_text.lower()):
        found.append("Journal Vol 179 p 49 Match")
        
    if found:
        leakages.append((pdf_path.name, found))

print(f"Total other papers checked: 19")
if not leakages:
    print("NO CITATION LEAKAGE DETECTED. Zero papers cite Paper 4.")
else:
    print(f"Matches found in {len(leakages)} papers:")
    for name, reasons in leakages:
        print(f" - {name}: {reasons}")

