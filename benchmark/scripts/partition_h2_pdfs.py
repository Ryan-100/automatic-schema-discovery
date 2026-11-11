import shutil
from pathlib import Path

source_dir = Path("benchmark/mse2_catalysis/pdfs")
dest_dir = Path("benchmark/results/holdout/mse2_h2_pdfs")
dest_dir.mkdir(parents=True, exist_ok=True)

h2_filename = "0.7 wt% Pt_beta-Al2O3 as a highly efficient catalyst for the hydrodeoxygenation of FAMEs to diesel-range alkanes.pdf"

copied = 0
for pdf in sorted(source_dir.glob("*.pdf")):
    if pdf.name == h2_filename:
        print(f"Holding out: {pdf.name}")
        continue
    target = dest_dir / pdf.name
    if not target.exists():
        shutil.copy2(pdf, target)
    copied += 1

print(f"Total training PDFs in {dest_dir}: {copied}")
assert copied == 19, f"Expected 19, got {copied}"
assert not (dest_dir / h2_filename).exists(), "Held-out paper found in training folder!"
print("Partition verification PASSED.")

