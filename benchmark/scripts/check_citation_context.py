import fitz
import re

doc = fitz.open("benchmark/mse2_catalysis/pdfs/13C MAS NMR mechanistic study of the initial stages of propane activation over H-ZSM-5 zeolite.pdf")
for i, page in enumerate(doc):
    if i >= 10: break
    text = page.get_text()
    matches = re.findall(r"\[[0-9,\-\s]+\]", text)
    for m in matches:
        if "25" in m:
            print(f"Page {i+1}: citation {m}")
            # print surrounding paragraph
            for para in text.split("\n\n"):
                if m in para:
                    print(" Context:", para[:300].strip())

