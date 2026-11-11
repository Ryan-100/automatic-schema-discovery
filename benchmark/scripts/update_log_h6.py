from pathlib import Path
import re

artifact_path = Path(r"C:\Users\kyawz\.gemini\antigravity\brain\bff0af3d-fff1-4291-b3a0-36c75e435c8f\human_researcher_log_holdouts.md")
content = artifact_path.read_text(encoding="utf-8")

# 1. Update Status line
content = content.replace(
    "- **Completed**: $H_1, H_2, H_3, H_4, H_5$ (100% Success, 0.0% Hallucination)\n- **Prepared & Staged**: $H_6 \\to H_{20}$ (15 Fold Databases, PDF Partitions, and Runners Ready for Execution)",
    "- **Completed**: $H_1, H_2, H_3, H_4, H_5, H_6$ (100% Success, 0.0% Hallucination) — 30% of Corpus Evaluated (6/20)\n- **Prepared & Staged**: $H_7 \\to H_{20}$ (14 Fold Databases, PDF Partitions, and Runners Ready for Execution)"
)

# 2. Update Master Progress Tracker table row for H6
content = content.replace(
    "| **$H_6$** | A computational and conceptual DFT approach to EAS kinetics... | `10.1016/j.theochem.2005.10.050` | 3 / 3 | Ready for Run | Ready for Run | ~3m | **Staged** 🚀 |",
    "| **$H_6$** | A computational and conceptual DFT approach to EAS kinetics... | `10.1016/j.theochem.2005.10.050` | 3 / 3 | **0.0% Hallucination** | **Exact Match (127.1 / 114.22 / 105.99 kJ/mol, ortho lowest)** | 4m 20s | **Completed** ✅ |"
)

# 3. Add Fold 6 complete section after Fold 5
fold6_section = '''
---

## Fold 6: Holdout 6 ($H_6$) — Complete

### 1. Paper Metadata
- **Title**: *A computational and conceptual DFT approach to the kinetics of acid zeolite catalyzed electrophilic aromatic substitution reactions*
- **Authors**: P. Geerlings, A.M. Vos, R.A. Schoonheydt
- **Journal**: *Journal of Molecular Structure: THEOCHEM*, Vol. 762, pp. 69–78 (2006)
- **DOI**: `10.1016/j.theochem.2005.10.050`
- **Database ID**: `Paper ID: 6` (in `mse2_schema.db`)
- **Topic**: Density functional theory (DFT) and transition state theory (TST) investigation of electrophilic aromatic substitution (EAS) kinetics (methylation, ethylation, isopropylation of benzene and toluene) over 3T/4T acid zeolite clusters and Lewis acid sites.

### 2. Citation Leakage Verification
- **Audit Result**: **PASSED (0 Leakage)**. Full-text database query confirmed zero cross-citations or mentions of DOI `10.1016/j.theochem.2005.10.050` or author `Geerlings` across the other 19 papers in the corpus.

### 3. Benchmark Questions & Ground Truth
- **$Q_1$**: *In the computational study of zeolite-catalyzed electrophilic aromatic substitution reactions, what DFT functional and basis sets were used, and what finite cluster models (in terms of tetrahedral T-atoms and Al/Si composition) represented the acid zeolite active sites?*  
  - **Ground Truth**: **B3LYP functional**, **6-31G* or 6-31G** basis sets**, canonical TST with Scott–Radom frequency scaling. Active site clusters: **3T cluster** (3 T-atoms: 1 Al, 2 Si, H-terminated) and **4T cluster** (4 T-atoms: 1 Al, 3 Si, H-terminated), plus Lewis acid site L1. *(Evidence IDs 86, 87, 88, 89; Method ID 14; Catalyst IDs 27, 28, 29).*
- **$Q_2$**: *What are the calculated activation energies (in kJ/mol) for the direct methylation, ethylation, and isopropylation of benzene over the acid zeolite cluster?*  
  - **Ground Truth**: Direct methylation: **127.1 kJ/mol**; Ethylation: **114.22 kJ/mol**; Isopropylation: **105.99 kJ/mol** (barrier order: isopropylation < ethylation < methylation). *(Evidence IDs 90 & 91; Measurements 40, 44, 45; Page 5 Table 1, Page 6 Table 3).*
- **$Q_3$**: *For the methylation of toluene over the acid zeolite cluster, what are the calculated activation energies (in kJ/mol) for ortho-, meta-, and para-methylation, and which isomeric position has the lowest barrier?*  
  - **Ground Truth**: ortho: **114.2 kJ/mol**; para: **117.8 kJ/mol**; meta: **123.9 kJ/mol**; **ortho-position** has the lowest barrier (regioselectivity: ortho > para > meta). *(Evidence ID 90; Measurements 41, 42, 43; Page 5 Table 1).*

### 4. Side-by-Side Dual Control Results ($H_6$)

| Question | Negative Control: 19 Papers ($H_6$ Held Out) | Positive Control: 20 Papers ($H_6$ Present) | Evaluation Verdict |
| :--- | :--- | :--- | :--- |
| **$Q_1$**: DFT Method & Cluster Models | **Correctly Rejected (0% Hallucination)**<br>No paper in the database is explicitly described as a "computational study of zeolite-catalyzed electrophilic aromatic substitution reactions." No reaction, paper title, or evidence uses "electrophilic aromatic substitution" or "EAS." Therefore I cannot confirm a single study and will not invent one. | **Exact Numerical & Method Match**<br>- **Functional / Basis**: B3LYP with 6-31G* or 6-31G**; canonical TST; Scott–Radom frequency scaling.<br>- **Finite cluster models**: Relaxed H-terminated clusters: **3T** (1 Al, 2 Si) and **4T** (1 Al, 3 Si), plus Lewis acid site L1.<br>*Citations: Evidence 86, 87, 88, 89; Method 14; Catalysts 27, 28.* | **Negative: Refused**<br>**Positive: Exact Match (B3LYP, 3T/4T)** |
| **$Q_2$**: Benzene Alkylation Barriers | **Correctly Rejected (0% Hallucination)**<br>The calculated activation energies for the direct methylation, ethylation, and isopropylation of benzene over an acid zeolite cluster are not present in the database. The only benzene alkylation entry (Paper 3) is experimental (13C NMR) and lacks numerical barrier data. | **Exact Numerical Match**<br>- **Direct methylation**: **127.1 kJ/mol**<br>- **Ethylation**: **114.22 kJ/mol**<br>- **Isopropylation**: **105.99 kJ/mol**<br>(Computed via B3LYP/TST; barrier trend: isopropylation < ethylation < methylation).<br>*Citations: Page 5 Table 1; Page 6 Table 3; Measurements 40, 44, 45.* | **Negative: Refused**<br>**Positive: Exact Match (127.1 / 114.22 / 105.99 kJ/mol)** |
| **$Q_3$**: Toluene Regioisomer Barriers & Minimum | **Correctly Rejected (0% Hallucination)**<br>I could not find any data regarding calculated activation energies for methylation of toluene over an acid zeolite cluster. No `ReactionPathway`, `ReactionStep`, or `Measurement` records list activation energies for ortho-, meta-, or para-xylene formation. Values cannot be provided without guessing. | **Exact Numerical & Regioselectivity Match**<br>- **ortho**: **114.2 kJ/mol**<br>- **para**: **117.8 kJ/mol**<br>- **meta**: **123.9 kJ/mol**<br>- **Lowest barrier**: **ortho** (114.2 kJ/mol), matching regioselectivity ortho > para > meta.<br>*Citations: Page 5 Table 1 (Evidence 90); Measurements 41, 42, 43.* | **Negative: Refused**<br>**Positive: Exact Match (114.2 / 117.8 / 123.9, ortho lowest)** |
'''

target_heading = "## Staged Folds ($H_6 \\dots H_{20}$) Specifications & Ground Truth"
if target_heading in content:
    content = content.replace(
        target_heading,
        fold6_section.strip() + "\n\n---\n\n## Staged Folds ($H_7 \\dots H_{20}$) Specifications & Ground Truth"
    )
    content = re.sub(r'### Fold 6: Holdout 6 \(\$H_6\$\)[\s\S]*?(?=### Fold 7: Holdout 7)', '', content)

artifact_path.write_text(content, encoding="utf-8")
print("Successfully updated human_researcher_log_holdouts.md with Fold 6 results.")

