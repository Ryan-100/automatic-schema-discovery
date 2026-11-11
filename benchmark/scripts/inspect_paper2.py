import fitz

doc = fitz.open("benchmark/mse2_catalysis/pdfs/0.7 wt% Pt_beta-Al2O3 as a highly efficient catalyst for the hydrodeoxygenation of FAMEs to diesel-range alkanes.pdf")
print("Page count:", len(doc))
for i in range(len(doc)):
    print(f"\n--- PAGE {i+1} ---")
    text = doc[i].get_text()
    print(text[:1200])

