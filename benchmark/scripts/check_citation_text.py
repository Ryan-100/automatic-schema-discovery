import fitz

for name in [
    "13C MAS NMR mechanistic study of the initial stages of propane activation over H-ZSM-5 zeolite.pdf",
    "A computational and conceptual DFT approach to the kinetics of acid zeolite catalyzed electrophilic aromatic substitution reactions.pdf"
]:
    doc = fitz.open(f"benchmark/mse2_catalysis/pdfs/{name}")
    print(f"\n=== In {name} ===")
    for i, page in enumerate(doc):
        text = page.get_text()
        if "157" in text and "109" in text:
            print(f"Page {i+1}:")
            for line in text.splitlines():
                if any(x in line for x in ["157", "109", "Ivanova", "Derouane"]):
                    print("  ", line)

