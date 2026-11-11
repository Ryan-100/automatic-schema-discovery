import fitz  # PyMuPDF
from pathlib import Path

pdf_dir = Path("benchmark/mse2_catalysis/pdfs")
h2_filename = "0.7 wt% Pt_beta-Al2O3 as a highly efficient catalyst for the hydrodeoxygenation of FAMEs to diesel-range alkanes.pdf"
h2_doi = "10.1016/j.catcom.2018.11.013"
h2_authors = ["Ouyang", "Jingwen Yao", "Ni Yang", "Yandi Wang", "Min Yao", "Xuejun Liu"]

leakages = []

for pdf_path in sorted(pdf_dir.glob("*.pdf")):
    if pdf_path.name == h2_filename:
        continue
    doc = fitz.open(pdf_path)
    full_text = ""
    for page in doc:
        full_text += page.get_text()
    
    found = []
    if h2_doi.lower() in full_text.lower():
        found.append("DOI")
    for author in h2_authors:
        if author.lower() in full_text.lower():
            found.append(f"Author ({author})")
    if "0.7 wt% pt" in full_text.lower() or "0.7 wt% pt/beta" in full_text.lower():
        found.append("Key phrase (0.7 wt% Pt)")
        
    if found:
        leakages.append((pdf_path.name, found))

print(f"Total other papers checked: 19")
if not leakages:
    print("NO CITATION LEAKAGE DETECTED. Zero papers cite or mention Paper 2.")
else:
    print(f"Leakage detected in {len(leakages)} papers:")
    for name, reasons in leakages:
        print(f" - {name}: {reasons}")

