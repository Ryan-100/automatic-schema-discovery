import fitz
from pathlib import Path

target_papers = [
    "13C MAS NMR mechanistic study of the initial stages of propane activation over H-ZSM-5 zeolite.pdf",
    "A computational and conceptual DFT approach to the kinetics of acid zeolite catalyzed electrophilic aromatic substitution reactions.pdf",
    "A DFT study on Zr-SBA-15 catalyzed ethanol to 1,3-butadiene.pdf",
    "A New Mechanism for the First Carbon-Carbon Bond Formation in the MTG Process_ A Theoretical Study.pdf"
]

pdf_dir = Path("benchmark/mse2_catalysis/pdfs")

for name in target_papers:
    doc = fitz.open(pdf_dir / name)
    full_text = ""
    for p in doc:
        full_text += p.get_text()
    
    # Check if 109 (1996) 157 or "alkylation with propane over ga" is in text
    cites = []
    if "109" in full_text and "157" in full_text:
        cites.append("Journal Vol/Page match (109, 157)")
    if "alkylation with propane" in full_text.lower():
        cites.append("Topic match ('alkylation with propane')")
    print(f"Paper: {name}")
    print(f"  Specific Paper 3 citations: {cites}")

