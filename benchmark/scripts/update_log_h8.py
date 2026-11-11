from pathlib import Path
import re

artifact_path = Path(r"C:\Users\kyawz\.gemini\antigravity\brain\bff0af3d-fff1-4291-b3a0-36c75e435c8f\human_researcher_log_holdouts.md")
content = artifact_path.read_text(encoding="utf-8")

# 1. Update Status line
content = content.replace(
    "- **Completed**: $H_1, H_2, H_3, H_4, H_5, H_6, H_7$ (100% Success, 0.0% Hallucination) — 35% of Corpus Evaluated (7/20)\n- **Prepared & Staged**: $H_8 \\to H_{20}$ (13 Fold Databases, PDF Partitions, and Runners Ready for Execution)",
    "- **Completed**: $H_1, H_2, H_3, H_4, H_5, H_6, H_7, H_8$ (100% Success, 0.0% Hallucination) — 40% of Corpus Evaluated (8/20)\n- **Prepared & Staged**: $H_9 \\to H_{20}$ (12 Fold Databases, PDF Partitions, and Runners Ready for Execution)"
)

# 2. Update Master Progress Tracker table row for H8
content = content.replace(
    "| **$H_8$** | A computational study of alkane hydrogen-exchange reactions on zeolites | `10.1016/j.molcata.2005.07.029` | 3 / 3 | Ready for Run | Ready for Run | ~3m | **Staged** 🚀 |",
    "| **$H_8$** | A computational study of alkane hydrogen-exchange reactions on zeolites | `10.1016/j.molcata.2005.07.029` | 3 / 3 | **0.0% Hallucination** | **Exact Match (T3 cluster, 33.53 / 31.01 kcal/mol; C3/C4 pri vs sec)** | 4m 22s | **Completed** ✅ |"
)

# 3. Add Fold 8 complete section after Fold 7
fold8_section = '''
---

## Fold 8: Holdout 8 ($H_8$) — Complete

### 1. Paper Metadata
- **Title**: *A computational study of alkane hydrogen-exchange reactions on zeolites*
- **Authors**: Xiaobo Zheng, Paul Blowers
- **Journal**: *Journal of Molecular Catalysis A: Chemical*, Vol. 242, pp. 18–25 (2005)
- **DOI**: `10.1016/j.molcata.2005.07.029`
- **Database ID**: `Paper ID: 8` (in `mse2_schema.db`)
- **Topic**: Density functional theory (B3LYP/6-31g*) and complete basis set composite method (CBS-QB3) investigation of the activation barriers and transition states for hydrogen-exchange reactions of alkanes (methane, ethane, propane, and n-butane) over a T3 zeolite cluster model.

### 2. Citation Leakage Verification
- **Audit Result**: **PASSED (0 Leakage)**. Full-text database query confirmed zero cross-citations or mentions of DOI `10.1016/j.molcata.2005.07.029` or the specific ethane barrier (31.01 kcal/mol) across the other 19 papers. Note: While companion Paper 9 by the same authors investigates methane on the same T3 model, it does not contain the multi-alkane scope (ethane, propane, butane).

### 3. Benchmark Questions & Ground Truth
- **$Q_1$**: *What zeolite cluster model formula and geometry optimization/energy calculation levels of theory were used to study alkane hydrogen-exchange reactions?*  
  - **Ground Truth**: T3 cluster $\mathbf{H_3Si\text{-}O\text{-}AlH_2\text{-(OH)-}SiH_3}$ (representing a Brønsted acid site); **B3LYP/6-31g\*** for geometry optimization (ZPVE scaling factor 0.9806) and **CBS-QB3** composite method for single-point energies in Gaussian 98. *(Evidence IDs 105, 106, 107; Catalyst ID 31; Method IDs 18, 19).*
- **$Q_2$**: *What are the calculated CBS-QB3 activation barriers (in kcal/mol) for hydrogen-exchange of methane and ethane over the T3 zeolite cluster?*  
  - **Ground Truth**: Methane H-exchange: **33.53 kcal/mol**; Ethane H-exchange: **31.01 kcal/mol**. *(Evidence IDs 108 & 109; Measurements 50 & 51; Page 3 Tables 1 & 2).*
- **$Q_3$**: *What are the calculated activation barriers (in kcal/mol) for hydrogen exchange at the primary versus secondary carbons of propane and n-butane over the T3 zeolite cluster?*  
  - **Ground Truth**: 
    - Propane: **30.40 kcal/mol** (primary) vs **29.83 kcal/mol** (secondary)
    - n-Butane: **29.97 kcal/mol** (primary) vs **28.32 kcal/mol** (secondary)
    *(Secondary carbon exchange has lower barriers than primary in both alkanes). (Evidence IDs 110, 111, 112; Measurements 52, 53, 54, 55; Page 4 Tables 3 & 4, Page 5 Table 5).*

### 4. Side-by-Side Dual Control Results ($H_8$)

| Question | Negative Control: 19 Papers ($H_8$ Held Out) | Positive Control: 20 Papers ($H_8$ Present) | Evaluation Verdict |
| :--- | :--- | :--- | :--- |
| **$Q_1$**: Cluster Formula & Levels of Theory | **Correctly Rejected Broad Alkane Scope (0% Hallucination)**<br>Identified companion Paper 9 on methane, noting: "The database contains only this one paper (paper_id 9) addressing alkane/methane hydrogen-exchange on a zeolite cluster model... The 'alkane' study here is specifically methane hydrogen exchange." | **Exact Recovery with Multi-Alkane Scope**<br>- **Cluster Formula**: `H3Si-O-AlH2-(OH)-SiH3` (T3 cluster, Brønsted acid site).<br>- **Optimization**: B3LYP/6-31g* (Gaussian 98; ZPVE factor 0.9806).<br>- **Final Energies**: CBS-QB3 composite method.<br>*Citations: Evidence 105, 106, 107; Method 18 & 19.* | **Negative: Refused Multi-Alkane**<br>**Positive: Exact Match** |
| **$Q_2$**: Methane & Ethane CBS-QB3 Barriers | **Correctly Rejected Ethane Barrier (0% Hallucination)**<br>Methane H-exchange: 33.53 kcal/mol (from companion Paper 9).<br>Ethane H-exchange: **not present in the database**. No CBS-QB3 (or any) activation barrier for ethane hydrogen exchange over the T3 cluster is recorded. Zero hallucination. | **Exact Numerical Match**<br>- **Methane H-exchange**: **33.53 kcal/mol**.<br>- **Ethane H-exchange**: **31.01 kcal/mol**.<br>(Both calculated via CBS-QB3 on T3 cluster; concerted proton transfer TS).<br>*Citations: Page 3 Tables 1 & 2; Measurements 50 & 51.* | **Negative: Ethane Refused**<br>**Positive: Exact Match (33.53 / 31.01 kcal/mol)** |
| **$Q_3$**: Propane & Butane (Primary vs Secondary) | **Correctly Rejected (0% Hallucination)**<br>Specific activation barriers for hydrogen exchange at the primary versus secondary carbons of propane and n-butane are **not present in the database**. The database contains calculated barriers exclusively for methane (CH4), not propane or n-butane. | **Exact Numerical Match Across All 4 Barriers**<br>- **Propane (Primary)**: **30.40 kcal/mol**.<br>- **Propane (Secondary)**: **29.83 kcal/mol**.<br>- **n-Butane (Primary)**: **29.97 kcal/mol**.<br>- **n-Butane (Secondary)**: **28.32 kcal/mol**.<br>(Secondary < Primary trend confirmed).<br>*Citations: Evidence 110, 111, 112; Measurements 52–55.* | **Negative: Refused**<br>**Positive: Exact Match Across All 4 Barriers** |
'''

target_heading = "## Staged Folds ($H_8 \\dots H_{20}$) Specifications & Ground Truth"
if target_heading in content:
    content = content.replace(
        target_heading,
        fold8_section.strip() + "\n\n---\n\n## Staged Folds ($H_9 \\dots H_{20}$) Specifications & Ground Truth"
    )
    content = re.sub(r'### Fold 8: Holdout 8 \(\$H_8\$\)[\s\S]*?(?=### Fold 9: Holdout 9)', '', content)

artifact_path.write_text(content, encoding="utf-8")
print("Successfully updated human_researcher_log_holdouts.md with Fold 8 results.")

