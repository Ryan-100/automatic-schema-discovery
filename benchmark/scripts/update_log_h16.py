import re
from pathlib import Path

LOG_FILE = Path(r"C:\Users\kyawz\.gemini\antigravity\brain\bff0af3d-fff1-4291-b3a0-36c75e435c8f\human_researcher_log_holdouts.md")

content = LOG_FILE.read_text(encoding="utf-8")

# 1. Update the table row for H16
old_row_str = "| **$H_{16}$** | First C-C bond formation in the MTG process: A theoretical study | `Paper ID: 16` | 3 / 3 | Ready for Run | Ready for Run | ~3m | **Staged** 🚀 |"
new_row_str = "| **$H_{16}$** | First C-C bond formation in the MTG process: A theoretical study | `Paper ID: 16` | 3 / 3 | **0.0% Hallucination** | **Exact Match (BLYP/G94, 25.7 kcal/mol RDS, 22.5 kcal/mol diff 3.2)** | 4m 34s | **Completed** ✅ |"

assert old_row_str in content, "Could not find H16 row in log table!"
content = content.replace(old_row_str, new_row_str)

# 2. Section for Fold 16
h16_section = """
---

## Fold 16: Holdout 16 ($H_{16}$) — Complete

### 1. Paper Metadata
- **Title**: *A New Mechanism for the First Carbon-Carbon Bond Formation in the MTG Process: A Theoretical Study*
- **Authors**: H. Tajima, et al.
- **Journal**: *Journal of the American Chemical Society*, 1998
- **DOI**: *None* (Pre-DOI JACS reference in corpus)
- **Database ID**: `Paper ID: 16` (in `mse2_schema.db`)
- **Topic**: Quantum chemical investigation (HF/BLYP cluster DFT) of the elementary pathways for the initial C–C bond formation in the methanol-to-gasoline (MTG) process over H-ZSM-5, comparing direct carbene, oxonium ylide, methane-formaldehyde, and CO-promoted mechanisms.

### 2. Citation Leakage Verification
- **Audit Result**: **PASSED (0 Leakage)**. Full-text database query confirmed zero cross-citations or mentions of author `Tajima` or title keywords across the 19-paper training database (`mse2_h16_train.db`).

### 3. Benchmark Questions & Ground Truth
- **$Q_1$**: *In the theoretical study of the first C-C bond formation in the MTG process over H-ZSM-5, what DFT functional and quantum chemistry program were used to calculate the reaction pathways?*  
  - **Ground Truth**: **BLYP functional** in **GAUSSIAN 94** (with HF/3-21G geometry optimization; Hay-Wadt ECP + valence double-zeta for Al/Si; cc-pVDZ for H/C/O; STO-6G for terminal H atoms on the $(SiH_3)\text{-O-Al}(OH)_2\text{-O-}(SiH_3)$ 10-MR cluster model). *(Evidence: Page 3 Section 2; Method ID 33).*
- **$Q_2$**: *What was identified as the rate-determining step for the generation of reactive intermediates in the absence of CO, and what was its calculated activation barrier in kcal/mol?*  
  - **Ground Truth**: **Formation of methane and formaldehyde** from methanol and surface methoxy (Mechanism I, methane-formaldehyde pathway), calculated activation barrier: **25.7 kcal/mol**. *(Evidence: Page 4 Figure 3 & Section 3.A; Evidence ID 175).*
- **$Q_3$**: *What is the calculated activation barrier (in kcal/mol) for the formation of ethanol via surface methoxy species, and by how many kcal/mol is it lower than the barrier for methane formation?*  
  - **Ground Truth**: Ethanol formation barrier: **22.5 kcal/mol**; lower by **3.2 kcal/mol** than methane formation (25.7 kcal/mol). *(Evidence: Page 4 Figure 3 & Section 3.A; Evidence ID 175).*

### 4. Side-by-Side Dual Control Results ($H_{16}$)

| Question | Negative Control: 19 Papers ($H_{16}$ Held Out) | Positive Control: 20 Papers ($H_{16}$ Present) | Evaluation Verdict |
| :--- | :--- | :--- | :--- |
| **$Q_1$**: MTG First C-C Bond DFT Functional & Program | **Correctly Rejected (0% Hallucination)**<br>Identified theoretical studies in DB (Papers 9, 18, etc.) but correctly confirmed no study on first C-C bond formation in MTG over H-ZSM-5 exists in the 19-paper DB. Refused to guess functional or software. | **Exact Fact Recovery**<br>- **Functional**: **BLYP** (Becke exchange, Lee–Yang–Parr correlation).<br>- **Software**: **GAUSSIAN 94**.<br>- **Cluster**: $(SiH_3)\text{-O-Al}(OH)_2\text{-O-}(SiH_3)$ from 10-ring.<br>*Citations: Page 3 Section 2; Method 33; Paper 16.* | **Negative: Refused**<br>**Positive: Exact Match (BLYP functional / GAUSSIAN 94)** |
| **$Q_2$**: RDS in Absence of CO & Activation Barrier | **Correctly Rejected (0% Hallucination)**<br>Found CO probe mentions in Paper 4 and site-property conclusions, but confirmed zero entries for RDS or barriers of intermediate generation without CO. Refused to guess. | **Exact Mechanistic Recovery**<br>- **Preferred Route**: Methane-formaldehyde mechanism (I).<br>- **RDS**: Formation of methane and formaldehyde from methanol and surface methoxy.<br>- **Barrier**: **25.7 kcal/mol**.<br>*Citations: Page 4 Figure 3 & Section 3.A; Evidence 175.* | **Negative: Refused**<br>**Positive: Exact Match (Methane + formaldehyde RDS, 25.7 kcal/mol)** |
| **$Q_3$**: Ethanol Formation Barrier & Difference from Methane | **Correctly Rejected (0% Hallucination)**<br>Found SMS formation in Paper 10 (kJ/mol units) and methane reactions in Paper 9 (consumption), but confirmed neither has ethanol formation nor the 3.2 kcal/mol delta. Refused to guess. | **Exact Numerical Match**<br>- **Ethanol Formation Barrier**: **22.5 kcal/mol**.<br>- **Difference**: **3.2 kcal/mol lower** than methane/formaldehyde formation (25.7 − 22.5 = 3.2).<br>*Citations: Page 4 Figure 3 & Section 3.A; Evidence 175.* | **Negative: Refused**<br>**Positive: Exact Match (22.5 kcal/mol / 3.2 kcal/mol lower)** |

---
"""

# Replace staged header and keep Folds 17-20
staged_match = re.search(r"## Staged Folds.*", content)
assert staged_match is not None, "Could not find Staged Folds header!"
pos = staged_match.start()

# Find Fold 17 in content
h17_pos = content.find("### Fold 17: Holdout 17 ($H_{17}$)")
assert h17_pos != -1, "Could not find Fold 17 in staged folds!"
staged_remaining = content[h17_pos:]

new_content = content[:pos] + h16_section + "## Staged Folds ($H_{17} \\dots H_{20}$) Specifications & Ground Truth\n\n" + staged_remaining

LOG_FILE.write_text(new_content, encoding="utf-8")
print("Successfully updated human_researcher_log_holdouts.md with Fold 16 results.")

