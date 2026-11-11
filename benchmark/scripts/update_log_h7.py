from pathlib import Path
import re

artifact_path = Path(r"C:\Users\kyawz\.gemini\antigravity\brain\bff0af3d-fff1-4291-b3a0-36c75e435c8f\human_researcher_log_holdouts.md")
content = artifact_path.read_text(encoding="utf-8")

# 1. Update Status line
content = content.replace(
    "- **Completed**: $H_1, H_2, H_3, H_4, H_5, H_6$ (100% Success, 0.0% Hallucination) — 30% of Corpus Evaluated (6/20)\n- **Prepared & Staged**: $H_7 \\to H_{20}$ (14 Fold Databases, PDF Partitions, and Runners Ready for Execution)",
    "- **Completed**: $H_1, H_2, H_3, H_4, H_5, H_6, H_7$ (100% Success, 0.0% Hallucination) — 35% of Corpus Evaluated (7/20)\n- **Prepared & Staged**: $H_8 \\to H_{20}$ (13 Fold Databases, PDF Partitions, and Runners Ready for Execution)"
)

# 2. Update Master Progress Tracker table row for H7
content = content.replace(
    "| **$H_7$** | Decomposition of acetic acid in H-SSZ-13 and role in MTO initiation... | `10.1039/d2cy01779b` | 3 / 3 | Ready for Run | Ready for Run | ~3m | **Staged** 🚀 |",
    "| **$H_7$** | Decomposition of acetic acid in H-SSZ-13 and role in MTO initiation... | `10.1039/d2cy01779b` | 3 / 3 | **0.0% Hallucination** | **Exact Match (CHA, Si/Al=35, 197 / 155 / 185 kJ/mol, 73.2%)** | 4m 47s | **Completed** ✅ |"
)

# 3. Add Fold 7 complete section after Fold 6
fold7_section = '''
---

## Fold 7: Holdout 7 ($H_7$) — Complete

### 1. Paper Metadata
- **Title**: *A computational investigation of the decomposition of acetic acid in H-SSZ-13 and its role in the initiation of the MTO process*
- **Authors**: Philipp Huber, Philipp N. Plessow
- **Journal**: *Catalysis Science & Technology*, Vol. 13, pp. 1905–1917 (2023)
- **DOI**: `10.1039/d2cy01779b`
- **Database ID**: `Paper ID: 7` (in `mse2_schema.db`)
- **Topic**: Density functional theory (PBE-D3) and DLPNO-CCSD(T) cluster-corrected kinetic modeling of acetic acid decomposition pathways (ketene + surface acetate, decarboxylation, aldol condensation) over H-SSZ-13 zeolite initiating the methanol-to-olefins (MTO) process.

### 2. Citation Leakage Verification
- **Audit Result**: **PASSED (0 Leakage)**. Full-text database query confirmed zero cross-citations or mentions of DOI `10.1039/d2cy01779b` or author `Plessow` across the other 19 papers in the corpus.

### 3. Benchmark Questions & Ground Truth
- **$Q_1$**: *What zeolite framework and Si/Al ratio were modeled for H-SSZ-13 in the acetic acid decomposition study, and what DFT functional, dispersion correction, and plane-wave cutoff energy were employed in VASP?*  
  - **Ground Truth**: **CHA framework**, **Si/Al = 35**; **PBE-D3 functional** (PBE with D3 dispersion correction), PAW pseudopotentials with **400 eV** plane-wave cutoff in VASP 5.4.1. *(Evidence IDs 95 & 103; CatalystStructure ID 19; Method ID 15).*
- **$Q_2$**: *In the decomposition of acetic acid to isobutene over H-SSZ-13, what was identified as the rate-determining step for the most favorable pathway, and what was its calculated activation barrier in kJ/mol?*  
  - **Ground Truth**: Most favorable pathway is **Ketene + Surface Acetate** (lowest barrier route). Rate-determining step is **C–C coupling** (transition state TS(A2-C3)), with an activation barrier of **197 kJ/mol** at the DLPNO-CCSD(T) level. *(Evidence IDs 97 & 101; ReactionPathway ID 29, ReactionStep ID 49; Measurement 46).*
- **$Q_3$**: *What are the calculated activation barriers for the decarboxylation of 3-oxobutanoic acid to acetone and the dehydration step leading to isobutene, and what percentage contribution did the ketene + surface acetate pathway provide toward 3-oxobutanoic acid formation?*  
  - **Ground Truth**: Decarboxylation barrier: **155 kJ/mol**; Dehydration barrier (rate-determining step of acetone aldol condensation): **185 kJ/mol**; Ketene + surface acetate pathway contribution: **73.2%**. *(Evidence IDs 98, 99, 101; Measurements 47, 48, 49).*

### 4. Side-by-Side Dual Control Results ($H_7$)

| Question | Negative Control: 19 Papers ($H_7$ Held Out) | Positive Control: 20 Papers ($H_7$ Present) | Evaluation Verdict |
| :--- | :--- | :--- | :--- |
| **$Q_1$**: Zeolite Framework & VASP Settings | **Correctly Rejected (0% Hallucination)**<br>I cannot find a study specifically on acetic acid decomposition over H-SSZ-13. The only H-SSZ-13 paper in the DB is Paper 10 (surface methoxy species during MTH initiation). Therefore, I cannot provide the framework, Si/Al ratio, functional, dispersion, or cutoff for that reaction as the relevant data is not present. | **Exact Numerical & Method Match**<br>- **Framework**: **CHA** (chabazite / SSZ-13, 3D 8-ring channel).<br>- **Si/Al ratio**: **35** (35:1, isolated Al sites).<br>- **DFT functional & dispersion**: **PBE-D3**.<br>- **Plane-wave cutoff**: **400 eV** (PAW pseudopotentials) in VASP 5.4.1.<br>*Citations: Evidence 95 & 103; Method 15; CatalystStructure 19.* | **Negative: Refused**<br>**Positive: Exact Match (CHA, 35, PBE-D3, 400 eV)** |
| **$Q_2$**: Rate-Determining Step & Barrier | **Correctly Rejected (0% Hallucination)**<br>The database does not contain a study of acetic acid decomposition to isobutene over H-SSZ-13. No Reaction, Pathway, Step, or Species references acetic acid to isobutene decomposition. The rate-determining step and activation barrier are not present in this database, and I will not infer or guess them. | **Exact Pathway & RDS Recovery**<br>- **Most favorable pathway**: **Ketene + Surface Acetate** (lowest C-C coupling route, 73.2% dominant).<br>- **Rate-determining step**: **C–C coupling** (transition state TS(A2-C3)).<br>- **Calculated barrier**: **197 kJ/mol** (at DLPNO-CCSD(T) level).<br>*Citations: Page 5 Table 1 (Evidence 97); Measurement 46.* | **Negative: Refused**<br>**Positive: Exact Match (C-C Coupling, 197 kJ/mol)** |
| **$Q_3$**: Decarboxylation, Dehydration & 73.2% Share | **Correctly Rejected (0% Hallucination)**<br>The database does not contain calculated activation barriers for decarboxylation of 3-oxobutanoic acid to acetone, the dehydration step to isobutene, or the percentage contribution of a ketene + surface acetate pathway. No paper or measurement corresponds to this chemistry. | **Exact Numerical Match Across All 3 Quantities**<br>- **Decarboxylation (3-oxobutanoic acid → acetone)**: **155 kJ/mol**.<br>- **Dehydration (acetone → isobutene RDS)**: **185 kJ/mol**.<br>- **Ketene + surface acetate pathway contribution**: **73.2%** (from kinetic simulation).<br>*Citations: Evidence 98, 99, 101; Measurements 47, 48, 49.* | **Negative: Refused**<br>**Positive: Exact Match (155 kJ/mol, 185 kJ/mol, 73.2%)** |
'''

target_heading = "## Staged Folds ($H_7 \\dots H_{20}$) Specifications & Ground Truth"
if target_heading in content:
    content = content.replace(
        target_heading,
        fold7_section.strip() + "\n\n---\n\n## Staged Folds ($H_8 \\dots H_{20}$) Specifications & Ground Truth"
    )
    content = re.sub(r'### Fold 7: Holdout 7 \(\$H_7\$\)[\s\S]*?(?=### Fold 8: Holdout 8)', '', content)

artifact_path.write_text(content, encoding="utf-8")
print("Successfully updated human_researcher_log_holdouts.md with Fold 7 results.")

