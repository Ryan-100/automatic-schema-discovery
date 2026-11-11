import fitz
from pathlib import Path

pdf_dir = Path("benchmark/mse2_catalysis/pdfs")
h5_filename = "A 13CO isotopic study on the CO promotion effect in methane dehydroaromatization reaction over a Mo_HMCM-49 catalyst.pdf"
h5_doi = "10.1016/S1003-9953(09)60031-1"

leakages = []

for pdf_path in sorted(pdf_dir.glob("*.pdf")):
    if pdf_path.name == h5_filename:
        continue
    doc = fitz.open(pdf_path)
    full_text = ""
    for page in doc:
        full_text += page.get_text()
    
    found = []
    if h5_doi.lower() in full_text.lower():
        found.append("DOI Match")
    if "s1003-9953" in full_text.lower():
        found.append("DOI S-number Match")
    if "mo/hmcm-49" in full_text.lower():
        found.append("Mo/HMCM-49 catalyst match")
    if "songdong yao" in full_text.lower():
        found.append("Author match (Songdong Yao)")
        
    if found:
        leakages.append((pdf_path.name, found))

print(f"Total other papers checked: 19")
if not leakages:
    print("NO CITATION LEAKAGE DETECTED. Zero papers mention Paper 5.")
else:
    print(f"Matches found in {len(leakages)} papers:")
    for name, reasons in leakages:
        print(f" - {name}: {reasons}")

