import fitz

doc = fitz.open("benchmark/mse2_catalysis/pdfs/13C MAS NMR mechanistic study of benzene alkylation with propane over Ga-modified H-ZSM-5 catalyst.pdf")
print("=== PAGE 2 ===")
print(doc[1].get_text())

print("=== PAGE 4 ===")
print(doc[3].get_text()[:1500])

