import fitz
from pathlib import Path

papers = [
    "1,2,4-Trimethylbenzene disproportionation over large-pore zeolites_ An experimental and theoretical study.pdf",
    "A computational and conceptual DFT approach to the kinetics of acid zeolite catalyzed electrophilic aromatic substitution reactions.pdf",
    "A computational study of the formation of surface methoxy species in H-SSZ-13 and H-SAPO-34 frameworks.pdf",
    "A Mechanistic Study of the Brønsted-Acid Catalysis of n-Hexane to Propane + Propene, Featuring Carbonium Ions.pdf",
    "A novel BEA-type zeolite core-shell multiple catalyst for hydrogen-rich gas production from ethanol steam reforming.pdf"
]

pdf_dir = Path("benchmark/mse2_catalysis/pdfs")

for p in papers:
    doc = fitz.open(pdf_dir / p)
    full_text = ""
    for page in doc:
        full_text += page.get_text()
    
    # check if "Ivanova" and "179" appears near each other
    lines = [l for l in full_text.splitlines() if "179" in l and ("ivanova" in l.lower() or "catal" in l.lower() or "1998" in l)]
    print(f"\nIn {p}:")
    for l in lines[:5]:
        print("  ", l)

