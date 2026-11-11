import sqlite3
from pathlib import Path

conn = sqlite3.connect("benchmark/results/schema_discovery/mse2_schema.db")
cur = conn.cursor()

pdf_dir = Path("benchmark/mse2_catalysis/pdfs")
all_pdfs = list(pdf_dir.glob("*.pdf"))

papers = cur.execute("SELECT paper_id, title, doi FROM Paper ORDER BY paper_id").fetchall()

mapping = {}
for p_id, title, doi in papers:
    if p_id == 20:
        mapping[20] = ("Copper Nanoparticles Catalyst for 3-Methylindole Synthesis.pdf", title, doi)
        continue
    for pdf in all_pdfs:
        t_words = set(title.lower().replace("-", " ").replace(":", " ").replace(",", " ").split())
        p_words = set(pdf.name.lower().replace("-", " ").replace(":", " ").replace(",", " ").replace(".pdf", "").split())
        overlap = len(t_words & p_words) / max(len(t_words), 1)
        if overlap >= 0.5:
            mapping[p_id] = (pdf.name, title, doi)
            break

print(f"Mapped {len(mapping)}/20 papers.")
for i in range(1, 21):
    pdf, t, d = mapping[i]
    print(f"Paper {i:02d}: {pdf} (DOI: {d})")
