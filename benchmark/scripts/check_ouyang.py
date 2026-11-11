import fitz

doc = fitz.open("benchmark/mse2_catalysis/pdfs/A convenient synthesis of core-shell ZSM-5@ZnO catalysts for methane co-aromatization with propane.pdf")
for i, page in enumerate(doc):
    text = page.get_text()
    if "ouyang" in text.lower():
        print(f"Page {i+1}:")
        lines = [line for line in text.splitlines() if "ouyang" in line.lower()]
        for l in lines:
            print("  ", l)

