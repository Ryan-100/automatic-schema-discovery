import fitz

doc = fitz.open("benchmark/mse2_catalysis/pdfs/13C MAS NMR mechanistic study of benzene alkylation with propane over Ga-modified H-ZSM-5 catalyst.pdf")
print("=== PAGE 8 ===")
print(doc[7].get_text()[:1500])

