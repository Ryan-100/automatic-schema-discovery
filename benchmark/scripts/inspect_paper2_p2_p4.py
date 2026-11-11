import fitz

doc = fitz.open("benchmark/mse2_catalysis/pdfs/0.7 wt% Pt_beta-Al2O3 as a highly efficient catalyst for the hydrodeoxygenation of FAMEs to diesel-range alkanes.pdf")
print("=== PAGE 2 full text ===")
print(doc[1].get_text())

print("=== PAGE 4 full text ===")
print(doc[3].get_text())

