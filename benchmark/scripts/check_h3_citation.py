import fitz
from pathlib import Path

pdf_dir = Path("benchmark/mse2_catalysis/pdfs")
h3_filename = "13C MAS NMR mechanistic study of benzene alkylation with propane over Ga-modified H-ZSM-5 catalyst.pdf"
h3_authors = ["Ivanova", "Derouane", "Niels Blom"]

leakages = []

for pdf_path in sorted(pdf_dir.glob("*.pdf")):
    if pdf_path.name == h3_filename:
        continue
    doc = fitz.open(pdf_path)
    full_text = ""
    for page in doc:
        full_text += page.get_text()
    
    found = []
    if "benzene alkylation with propane over ga" in full_text.lower():
        found.append("Exact Paper Title Match")
    for author in h3_authors:
        if author.lower() in full_text.lower():
            found.append(f"Author ({author})")
    if "ga-modified h-zsm-5" in full_text.lower() or "ga/h-zsm-5" in full_text.lower():
        found.append("Catalyst term (Ga/H-ZSM-5)")
        
    if found:
        leakages.append((pdf_path.name, found))

print(f"Total other papers checked: 19")
if not leakages:
    print("NO CITATION LEAKAGE DETECTED. Zero papers mention Paper 3.")
else:
    print(f"Matches found in {len(leakages)} papers:")
    for name, reasons in leakages:
        print(f" - {name}: {reasons}")

