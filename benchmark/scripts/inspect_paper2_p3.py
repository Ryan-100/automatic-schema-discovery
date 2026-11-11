import fitz

doc = fitz.open("benchmark/mse2_catalysis/pdfs/0.7 wt% Pt_beta-Al2O3 as a highly efficient catalyst for the hydrodeoxygenation of FAMEs to diesel-range alkanes.pdf")
print("=== PAGE 3 full text ===")
print(doc[2].get_text())

