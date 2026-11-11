from pathlib import Path
import re

artifact_path = Path(r"C:\Users\kyawz\.gemini\antigravity\brain\bff0af3d-fff1-4291-b3a0-36c75e435c8f\human_researcher_log_holdouts.md")
content = artifact_path.read_text(encoding="utf-8")

# 1. Update Status line
content = content.replace(
    "- **Completed**: $H_1 \\to H_{12}$ (100% Success, 0.0% Hallucination) — 60% of Corpus Evaluated (12/20)\n- **Prepared & Staged**: $H_{13} \\to H_{20}$ (8 Fold Databases, PDF Partitions, and Runners Ready for Execution)",
    "- **Completed**: $H_1 \\to H_{13}$ (100% Success, 0.0% Hallucination) — 65% of Corpus Evaluated (13/20)\n- **Prepared & Staged**: $H_{14} \\to H_{20}$ (7 Fold Databases, PDF Partitions, and Runners Ready for Execution)"
)

# 2. Update Master Progress Tracker table row for H13
content = content.replace(
    "| **$H_{13}$** | A DFT study on Zr-SBA-15 catalyzed ethanol to 1,3-butadiene | `10.1039/C7CP08620B` | 3 / 3 | Ready for Run | Ready for Run | ~3m | **Staged** 🚀 |",
    "| **$H_{13}$** | A DFT study on Zr-SBA-15 catalyzed ethanol to 1,3-butadiene | `10.1039/C7CP08620B` | 3 / 3 | **0.0% Hallucination** | **Exact Match (ZrSi26O67H26, 1.53 / 1.27 eV, 2.15 / 2.49 / 2.90 eV)** | 5m 25s | **Completed** ✅ |"
)

# 3. Add Fold 13 complete section after Fold 12
fold13_section = '''
---

## Fold 13: Holdout 13 ($H_{13}$) — Complete

### 1. Paper Metadata
- **Title**: *A DFT study on Zr-SBA-15 catalyzed ethanol to 1,3-butadiene*
- **Authors**: Jia Lu, Xiuqin Dong, Yingzhe Yu, Minhua Zhang
- **Journal**: *Physical Chemistry Chemical Physics*, (2018)
- **DOI**: `10.1039/C7CP08620B`
- **Database ID**: `Paper ID: 13` (in `mse2_schema.db`)
- **Topic**: Density functional theory (periodic GGA-PBE/DNP in DMol3) modeling of ethanol conversion to 1,3-butadiene over a Zr-substituted SBA-15 amorphous silica model, comparing Toussaint's aldol condensation mechanism against Fripiat's Prins condensation mechanism.

### 2. Citation Leakage Verification
- **Audit Result**: **PASSED (0 Leakage)**. Full-text database query confirmed zero cross-citations or mentions of DOI `10.1039/C7CP08620B`, `ZrSi26O67H26`, `Zr-SBA-15`, or `1,3-butadiene` across the other 19 papers. Note: While Paper 12 also uses DMol3 in Materials Studio, it models methyl butyrate on ZSM-5, completely independent of Zr-SBA-15.

### 3. Benchmark Questions & Ground Truth
- **$Q_1$**: *What chemical formula was used to model the Zr-SBA-15 active site cluster, and what DFT functional and basis set were employed in DMol3?*  
  - **Ground Truth**: **ZrSi26O67H26** (120 atoms total; periodic film of hydroxylated amorphous silica with Zr substitution); **GGA-PBE functional** with the **DNP basis set** (DSPP core treatment) in DMol3 (Materials Studio). *(Evidence IDs 150 & 151; Catalyst ID 39; Method ID 28).*
- **$Q_2$**: *What is the calculated adsorption energy of ethanol on the Zr-SBA-15 catalyst, and what is the activation barrier for the initial O-H scission dehydrogenation step (R1) in eV?*  
  - **Ground Truth**: Ethanol adsorption energy: **1.53 eV**; R1 O-H scission dehydrogenation barrier: **1.27 eV**. *(Evidence IDs 152 & 156; Measurements 75 & 79; Page 9 Section 3.2, Page 19 Section 3.9).*
- **$Q_3$**: *What are the calculated activation barriers (in eV) for aldol condensation (R12), direct dehydration to ethylene (R7), and Prins condensation (R16) over Zr-SBA-15?*  
  - **Ground Truth**:
    - R12 (Aldol condensation to 3-hydroxybutanal): **2.15 eV**
    - R7 (Direct dehydration to ethylene): **2.49 eV**
    - R16 (Prins condensation of ethylene + acetaldehyde): **2.90 eV**
    *(Evidence IDs 153, 154, 155; Measurements 76, 77, 78; Page 11 Section 3.3, Page 14 Section 3.4, Page 17 Section 3.6).*

### 4. Side-by-Side Dual Control Results ($H_{13}$)

| Question | Negative Control: 19 Papers ($H_{13}$ Held Out) | Positive Control: 20 Papers ($H_{13}$ Present) | Evaluation Verdict |
| :--- | :--- | :--- | :--- |
| **$Q_1$**: Cluster Formula & DMol3 Method | **Correctly Rejected (0% Hallucination)**<br>The database does not contain a Zr-SBA-15 active site cluster, its chemical formula, or any DFT calculation specifically for Zr-SBA-15. The only DMol3 calculation on record used M06-L/DNP for a ZSM-5 32T cluster (Paper 12), not Zr-SBA-15. Cannot report a formula without data. | **Exact Numerical & Formula Match**<br>- **Cluster Formula**: **ZrSi26O67H26** (120 atoms total; periodic hydroxylated silica film with Zr).<br>- **Functional**: **GGA-PBE**.<br>- **Basis set**: **DNP** (DSPP core treatment) in DMol3.<br>*Citations: Evidence 150, 151; Catalyst 39; Method 28.* | **Negative: Refused**<br>**Positive: Exact Match (ZrSi26O67H26, GGA-PBE/DNP)** |
| **$Q_2$**: Adsorption Energy & R1 Barrier | **Correctly Rejected (0% Hallucination)**<br>No catalyst labeled "Zr-SBA-15" exists in the database. No ethanol adsorption energy or O-H scission dehydrogenation barrier (in eV or any unit) is recorded for any catalyst. Cannot provide values without inventing them. | **Exact Numerical Match**<br>- **Ethanol adsorption energy**: **1.53 eV**.<br>- **R1 barrier (O-H scission dehydrogenation)**: **1.27 eV**.<br>(Computed with DMol3 GGA-PBE/DNP; tied to Zr active site).<br>*Citations: Evidence 152, 156; Measurements 75, 79.* | **Negative: Refused**<br>**Positive: Exact Match (1.53 eV, 1.27 eV)** |
| **$Q_3$**: R12, R7, and R16 Activation Barriers | **Correctly Rejected (0% Hallucination)**<br>The database does not contain a Zr-SBA-15 catalyst, nor reactions R12/R7/R16 as aldol condensation, dehydration to ethylene, or Prins condensation. Therefore no calculated activation barriers (in eV) are available. No values guessed. | **Exact Numerical Match Across All 3 Pathways**<br>- **R12 (Aldol condensation)**: **2.15 eV** (Toussaint mechanism).<br>- **R7 (Direct dehydration to ethylene)**: **2.49 eV** (Fripiat mechanism).<br>- **R16 (Prins condensation)**: **2.90 eV** (Fripiat mechanism).<br>*Citations: Evidence 153–155; Measurements 76–78.* | **Negative: Refused**<br>**Positive: Exact Match (2.15 / 2.49 / 2.90 eV)** |
'''

target_heading = "## Staged Folds ($H_{13} \\dots H_{20}$) Specifications & Ground Truth"
if target_heading in content:
    content = content.replace(
        target_heading,
        fold13_section.strip() + "\n\n---\n\n## Staged Folds ($H_{14} \\dots H_{20}$) Specifications & Ground Truth"
    )
    content = re.sub(r'### Fold 13: Holdout 13 \(\$H_{13}\$\)[\s\S]*?(?=### Fold 14: Holdout 14)', '', content)

artifact_path.write_text(content, encoding="utf-8")
print("Successfully updated human_researcher_log_holdouts.md with Fold 13 results.")

