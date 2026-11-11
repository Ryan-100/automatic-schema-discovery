import re
from pathlib import Path

LOG_FILE = Path(r"C:\Users\kyawz\.gemini\antigravity\brain\bff0af3d-fff1-4291-b3a0-36c75e435c8f\human_researcher_log_holdouts.md")

content = LOG_FILE.read_text(encoding="utf-8")

# 1. Update the table row for H15
old_row_str = "| **$H_{15}$** | Modified group contribution method for MTO thermodynamics on SAPO-34 | `10.1039/d3cp01719b` | 3 / 3 | Ready for Run | Ready for Run | ~3m | **Staged** 🚀 |"
new_row_str = "| **$H_{15}$** | Modified group contribution method for MTO thermodynamics on SAPO-34 | `10.1039/d3cp01719b` | 3 / 3 | **0.0% Hallucination** | **Exact Match (SiP36Al37O119H59 74T, 18.80 / 10.84, 22.43 / 16.25)** | 3m 40s | **Completed** ✅ |"

assert old_row_str in content, "Could not find H15 row in log table!"
content = content.replace(old_row_str, new_row_str)

# 2. Section for Fold 15
h15_section = """
---

## Fold 15: Holdout 15 ($H_{15}$) — Complete

### 1. Paper Metadata
- **Title**: *A modified group contribution method for estimating thermodynamic parameters of methanol-to-olefins over a SAPO-34 catalyst*
- **Authors**: Y. Liu, C. Wang, et al.
- **Journal**: *Physical Chemistry Chemical Physics*, Vol. 25, pp. 24522–24530 (2023)
- **DOI**: `10.1039/d3cp01719b`
- **Database ID**: `Paper ID: 15` (in `mse2_schema.db`)
- **Topic**: Development and validation of a modified group contribution (mGC) method for predicting standard enthalpies and entropies of reaction in the methanol-to-olefins (MTO) network over a 74T SAPO-34 zeolite cluster model.

### 2. Citation Leakage Verification
- **Audit Result**: **PASSED (0 Leakage)**. Full-text database query confirmed zero cross-citations or mentions of DOI `10.1039/d3cp01719b` across the 19-paper training database (`mse2_h15_train.db`).

### 3. Benchmark Questions & Ground Truth
- **$Q_1$**: *What is the chemical formula and cluster size (number of T-atoms) used to model the SAPO-34 zeolite catalyst, and what DFT functional and software packages were used for reference thermodynamic calculations?*  
  - **Ground Truth**: **SiP₃₆Al₃₇O₁₁₉H₅₉** (**74 T-atoms**, 74T cluster model, CHA framework); **$\\\\omega$B97X-D** functional (ONIOM $\\\\omega$B97X-D/6-31G(d,p):am1 geometry/frequencies and single-point $\\\\omega$B97X-D/6-311G(d,p)); software: **Gaussian 09W** and **Shermo 2.0.5**. *(Evidence: Page 5 Section 3.2; Method ID 31; Catalyst ID 43).*
- **$Q_2$**: *For the modified group contribution (mGC) method, what were the Mean Absolute Errors (MAE) in enthalpy change (kJ/mol) and entropy change (J/mol·K) across the 753 training set reactions (C <= 7)?*  
  - **Ground Truth**: Enthalpy change MAE: **18.80 kJ/mol**; Entropy change MAE: **10.84 J/(mol·K)**. *(Evidence: Page 7 Table 3; Evidence ID 171).*
- **$Q_3$**: *What were the Mean Absolute Errors (MAE) for enthalpy and entropy changes when the mGC model was tested on the 100 testing set reactions (C = 8)?*  
  - **Ground Truth**: Enthalpy change MAE: **22.43 kJ/mol**; Entropy change MAE: **16.25 J/(mol·K)**. *(Evidence: Page 4 Section 3.1, Page 7 Table 3; Evidence ID 169 & 172).*

### 4. Side-by-Side Dual Control Results ($H_{15}$)

| Question | Negative Control: 19 Papers ($H_{15}$ Held Out) | Positive Control: 20 Papers ($H_{15}$ Present) | Evaluation Verdict |
| :--- | :--- | :--- | :--- |
| **$Q_1$**: SAPO-34 Cluster Formula, Size & DFT Reference Software | **Correctly Rejected (0% Hallucination)**<br>Identified periodic SAPO-34 unit cell from Paper 10 (108 atoms, PBE-MBD, FHI-aims/Py-ChemShell), but recognized absence of cluster formula/size and reference thermodynamic software (Gaussian/Shermo). Refused to guess. | **Exact Fact Recovery**<br>- **Formula & Size**: **SiP₃₆Al₃₇O₁₁₉H₅₉** (**74T cluster**).<br>- **Functional**: **$\\\\omega$B97X-D** (ONIOM $\\\\omega$B97X-D/6-31G(d,p):am1 // $\\\\omega$B97X-D/6-311G(d,p)).<br>- **Software**: **Gaussian 09W** and **Shermo 2.0.5**.<br>*Citations: Page 5 Section 3.2; Method 31; Catalyst 43.* | **Negative: Refused**<br>**Positive: Exact Match (SiP₃₆Al₃₇O₁₁₉H₅₉ 74T / $\\\\omega$B97X-D / Gaussian 09W + Shermo 2.0.5)** |
| **$Q_2$**: 753 Training Set MAE ($\\\\Delta H$ & $\\\\Delta S$) | **Correctly Rejected (0% Hallucination)**<br>Exhaustive query of all 19 papers and Evidence records found zero mentions of mGC method, 753 reactions, or MAE statistics. Refused to fabricate values. | **Exact Numerical Match**<br>- **Enthalpy MAE**: **18.80 kJ/mol**.<br>- **Entropy MAE**: **10.84 J/(mol·K)**.<br>- 186 species, 753 reactions ($C \\\\le 7$).<br>*Citations: Page 7 Table 3; Evidence 171.* | **Negative: Refused**<br>**Positive: Exact Match (18.80 kJ/mol / 10.84 J/(mol·K))** |
| **$Q_3$**: 100 Testing Set MAE ($C = 8$) | **Correctly Rejected (0% Hallucination)**<br>Searched for machine learning, mGC testing sets, 100 reactions, $C = 8$, and error metrics. Zero matches found; declined to fabricate. | **Exact Numerical Match**<br>- **Enthalpy MAE**: **22.43 kJ/mol**.<br>- **Entropy MAE**: **16.25 J/(mol·K)**.<br>- 65 species, 100 reactions ($C = 8$).<br>*Citations: Page 4 Section 3.1, Page 7 Table 3; Evidence 169 & 172.* | **Negative: Refused**<br>**Positive: Exact Match (22.43 kJ/mol / 16.25 J/(mol·K))** |

---
"""

# Replace everything from "## Staged Folds" onward to keep only Folds 16-20
staged_match = re.search(r"## Staged Folds.*", content)
assert staged_match is not None, "Could not find Staged Folds header!"
pos = staged_match.start()

# Find Fold 16 in content
h16_pos = content.find("### Fold 16: Holdout 16 ($H_{16}$)")
assert h16_pos != -1, "Could not find Fold 16 in staged folds!"
staged_remaining = content[h16_pos:]

new_content = content[:pos] + h15_section + "## Staged Folds ($H_{16} \\dots H_{20}$) Specifications & Ground Truth\n\n" + staged_remaining

LOG_FILE.write_text(new_content, encoding="utf-8")
print("Successfully updated human_researcher_log_holdouts.md with Fold 15 results.")

