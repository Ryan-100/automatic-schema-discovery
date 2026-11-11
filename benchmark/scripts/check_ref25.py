import fitz

doc = fitz.open("benchmark/mse2_catalysis/pdfs/13C MAS NMR mechanistic study of the initial stages of propane activation over H-ZSM-5 zeolite.pdf")
for i, page in enumerate(doc):
    text = page.get_text()
    if "[25]" in text and i < 10:  # before bibliography
        print(f"Page {i+1}:")
        for line in text.splitlines():
            if "25" in line:
                print("  ", line)

