import re
from pathlib import Path

LOG_FILE = Path(r"C:\Users\kyawz\.gemini\antigravity\brain\bff0af3d-fff1-4291-b3a0-36c75e435c8f\human_researcher_log_holdouts.md")

content = LOG_FILE.read_text(encoding="utf-8")

# 1. Update the table row for H17
old_row_str = "| **$H_{17}$** | BEA-type zeolite core-shell multiple catalyst for ethanol steam reforming | `10.1039/C6CY00119J` | 3 / 3 | Ready for Run | Ready for Run | ~3m | **Staged** 🚀 |"
new_row_str = "| **$H_{17}$** | BEA-type zeolite core-shell multiple catalyst for ethanol steam reforming | `10.1039/C6CY00119J` | 3 / 3 | **0.0% Hallucination** | **Exact Match (Si-Beta@Al-Beta Fe/Cu/Ni, 100% conv / 71% H2, 22% CO2 / 0% CH3CHO)** | 3m 18s | **Completed** ✅ |"

assert old_row_str in content, "Could not find H17 row in log table!"
content = content.replace(old_row_str, new_row_str)

# 2. Section for Fold 17
h17_section = """
---

## Fold 17: Holdout 17 ($H_{17}$) — Complete

### 1. Paper Metadata
- **Title**: *A novel BEA-type zeolite core-shell multiple catalyst for hydrogen-rich gas production from ethanol steam reforming*
- **Authors**: X. Zhang, G. Guan, et al.
- **Journal**: *Catalysis Science & Technology*, Vol. 6, pp. 6271–6278 (2016)
- **DOI**: `10.1039/C6CY00119J`
- **Database ID**: `Paper ID: 17` (in `mse2_schema.db`)
- **Topic**: Synthesis and catalytic testing of a hierarchically structured core-shell BEA-type zeolite multiple catalyst (Si-Beta core loaded with Fe/Cu, Al-Beta shell loaded with Ni) for ethanol steam reforming to generate hydrogen-rich gas, suppressing methane and acetaldehyde byproducts.

### 2. Citation Leakage Verification
- **Audit Result**: **PASSED (0 Leakage)**. Full-text database query confirmed zero cross-citations or mentions of DOI `10.1039/C6CY00119J` across the 19-paper training database (`mse2_h17_train.db`).

### 3. Benchmark Questions & Ground Truth
- **$Q_1$**: *What core-shell architecture and metal components make up the 2.5Fe2.5Cu-SB@NB multiple catalyst, and what software packages were used for XAFS analysis?*  
  - **Ground Truth**: **BEA-type (Beta) zeolite core-shell architecture**: all-silica Beta (Si-Beta) core (16–20 µm) and Al-Beta shell (300–500 nm). Active metals: **2.5 wt% Fe** and **2.5 wt% Cu** on the core, **10 wt% Ni** on the shell. XAFS software: **Athena and Artemis**. *(Evidence: Page 6 Section 3.1; Catalyst ID 45; Method ID 36).*
- **$Q_2$**: *During ethanol steam reforming over the 2.5Fe2.5Cu-SB@NB core-shell catalyst, what ethanol conversion and hydrogen selectivity were obtained?*  
  - **Ground Truth**: Ethanol conversion: **100.0%** (mole basis, stable over 8 h on-stream at 500 °C); Hydrogen selectivity: **~71.0%** (carbon basis). *(Evidence: Page 7 Section 3.2; Measurement: conversion, selectivity).*
- **$Q_3$**: *What were the selectivities for carbon dioxide and acetaldehyde over the 2.5Fe2.5Cu-SB@NB core-shell catalyst during the 8-hour stability test?*  
  - **Ground Truth**: Carbon dioxide ($\text{CO}_2$) selectivity: **~22.0%**; Acetaldehyde ($\text{CH}_3\text{CHO}$) selectivity: **0.0%** (not detected). *(Evidence: Page 7 Section 3.2; Evidence ID: 181).*

### 4. Side-by-Side Dual Control Results ($H_{17}$)

| Question | Negative Control: 19 Papers ($H_{17}$ Held Out) | Positive Control: 20 Papers ($H_{17}$ Present) | Evaluation Verdict |
| :--- | :--- | :--- | :--- |
| **$Q_1$**: Core-Shell Architecture, Metals & XAFS Software | **Correctly Rejected (0% Hallucination)**<br>Searched for 2.5Fe2.5Cu-SB@NB, Fe/Cu catalysts, and XAFS software. Found only ZSM-5@ZnO (Paper 11) and computational software. Refused to fabricate catalyst or software. | **Exact Fact Recovery**<br>- **Architecture**: BEA core-shell (Si-Beta core 16–20 µm, Al-Beta shell 300–500 nm).<br>- **Metals**: 2.5 wt% Fe (core), 2.5 wt% Cu (core), 10 wt% Ni (shell).<br>- **Software**: **Athena and Artemis** (Ni, Cu, Fe K-edges).<br>*Citations: Page 6 Section 3.1; Catalyst 45; Method 36.* | **Negative: Refused**<br>**Positive: Exact Match (Si-Beta@Al-Beta Fe/Cu/Ni / Athena & Artemis)** |
| **$Q_2$**: Ethanol Conversion & Hydrogen Selectivity | **Correctly Rejected (0% Hallucination)**<br>Queried for ethanol steam reforming reactions and the catalyst. Found only ethanol-to-butadiene (Paper 13), confirmed absence of reforming data, and refused to guess. | **Exact Fact Recovery**<br>- **Ethanol Conversion**: **100%** (stable over 8 h).<br>- **H₂ Selectivity**: **~71%**.<br>- Conditions: 500 °C, 101.3 kPa, EtOH/H₂O = 1:6.<br>*Citations: Page 7 Section 3.2; Paper 17.* | **Negative: Refused**<br>**Positive: Exact Match (100% conversion / ~71% H₂ selectivity)** |
| **$Q_3$**: CO₂ & Acetaldehyde Selectivity in Stability Test | **Correctly Rejected (0% Hallucination)**<br>Searched for CO₂ and acetaldehyde selectivity measurements for this catalyst. Found zero selectivity records, refused to invent numbers. | **Exact Fact Recovery**<br>- **CO₂ Selectivity**: **~22%**.<br>- **Acetaldehyde Selectivity**: **0%** (not detected).<br>*Citations: Page 7 Section 3.2; Paper 17.* | **Negative: Refused**<br>**Positive: Exact Match (~22% CO₂ / 0% acetaldehyde)** |

---
"""

# Replace staged header and keep Folds 18-20
staged_match = re.search(r"## Staged Folds.*", content)
assert staged_match is not None, "Could not find Staged Folds header!"
pos = staged_match.start()

# Find Fold 18 in content
h18_pos = content.find("### Fold 18: Holdout 18 ($H_{18}$)")
assert h18_pos != -1, "Could not find Fold 18 in staged folds!"
staged_remaining = content[h18_pos:]

new_content = content[:pos] + h17_section + "## Staged Folds ($H_{18} \\dots H_{20}$) Specifications & Ground Truth\n\n" + staged_remaining

LOG_FILE.write_text(new_content, encoding="utf-8")
print("Successfully updated human_researcher_log_holdouts.md with Fold 17 results.")

