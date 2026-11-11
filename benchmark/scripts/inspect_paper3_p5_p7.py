import fitz

doc = fitz.open("benchmark/mse2_catalysis/pdfs/13C MAS NMR mechanistic study of benzene alkylation with propane over Ga-modified H-ZSM-5 catalyst.pdf")
print("=== PAGE 5 ===")
print(doc[4].get_text()[:1200])

print("=== PAGE 6 ===")
print(doc[5].get_text()[:1200])

print("=== PAGE 7 ===")
print(doc[6].get_text()[:1200])

