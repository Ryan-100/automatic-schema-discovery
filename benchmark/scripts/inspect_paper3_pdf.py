import fitz

doc = fitz.open("benchmark/mse2_catalysis/pdfs/13C MAS NMR mechanistic study of benzene alkylation with propane over Ga-modified H-ZSM-5 catalyst.pdf")
print("Page count:", len(doc))
for i in range(min(3, len(doc))):
    print(f"\n--- PAGE {i+1} ---")
    print(doc[i].get_text()[:1500])

