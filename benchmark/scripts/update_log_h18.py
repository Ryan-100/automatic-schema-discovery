import re
from pathlib import Path

LOG_FILE = Path(r"C:\Users\kyawz\.gemini\antigravity\brain\bff0af3d-fff1-4291-b3a0-36c75e435c8f\human_researcher_log_holdouts.md")

content = LOG_FILE.read_text(encoding="utf-8")

# 1. Update the table row for H18
old_row_str = "| **$H_{18}$** | Direct methane conversion to ethylene and aromatics over Mo4C2/ZSM-5 | `10.1039/C7CP03440G` | 3 / 3 | Ready for Run | Ready for Run | ~3m | **Staged** 🚀 |"
new_row_str = "| **$H_{18}$** | Direct methane conversion to ethylene and aromatics over Mo4C2/ZSM-5 | `10.1039/C7CP03440G` | 3 / 3 | **0.0% Hallucination** | **Exact Match (Mo4C2/ZSM-5, PBE/VASP, 1.01/1.22 eV, 1.21 eV / 6.15e-5 s^-1)** | 5m 09s | **Completed** ✅ |"

assert old_row_str in content, "Could not find H18 row in log table!"
content = content.replace(old_row_str, new_row_str)

# 2. Section for Fold 18
h18_section = """
---

## Fold 18: Holdout 18 ($H_{18}$) — Complete

### 1. Paper Metadata
- **Title**: *A Periodic Density Functional Theory Analysis of Direct Methane Conversion into Ethylene and Aromatic Hydrocarbons Catalyzed by Mo4C2/ZSM-5*
- **Authors**: C. Yin, et al.
- **Journal**: *Physical Chemistry Chemical Physics*, Vol. 19, pp. 16587–16597 (2017)
- **DOI**: `10.1039/C7CP03440G`
- **Database ID**: `Paper ID: 18` (in `mse2_schema.db`)
- **Topic**: Periodic spin-polarized DFT and microkinetic study of direct, non-oxidative methane conversion (DMC) into ethylene and benzene over a sub-nanometer $\\text{Mo}_4\\text{C}_2$ cluster anchored at the T8–T8 paired Al site of ZSM-5 (MFI).

### 2. Citation Leakage Verification
- **Audit Result**: **PASSED (0 Leakage)**. Full-text database query confirmed zero cross-citations or mentions of DOI `10.1039/C7CP03440G` across the 19-paper training database (`mse2_h18_train.db`).

### 3. Benchmark Questions & Ground Truth
- **$Q_1$**: *What active cluster stoichiometry and zeolite support framework were modeled for direct methane conversion, and what DFT functional and software were used for periodic calculations?*  
  - **Ground Truth**: Active cluster: **Mo₄C₂** nanoparticle anchored at the **T8–T8 double Al-atom site** (active site: $\\text{Mo}_1\\text{-C}_1\\text{-Mo}_2\\text{-C}_2$ moiety). Support framework: **ZSM-5, MFI framework** (periodic unit cell $\\text{Si}_{96}\\text{O}_{192}$, Si/Al = 47). Periodic DFT functional & software: **GGA-PBE** with PAW pseudopotentials (400 eV cutoff, DFT-D2) in **VASP**. *(Evidence: Page 4 Section 2, Page 5 Section 2, Page 6 Section 3.1; Catalyst 48; CatalystStructure 30; Method 37).*
- **$Q_2$**: *What is the calculated activation barrier for initial CH4 dissociation, and what was identified as the rate-controlling step (with barrier in eV) for ethylene formation?*  
  - **Ground Truth**: Initial $\\text{CH}_4$ dissociation barrier: **1.01 eV**; Rate-controlling step for ethylene formation: **Methyl coupling ($2\\text{CH}_3 \\to \\text{C}_2\\text{H}_6/\\text{C}_2\\text{H}_4$)**, barrier = **1.22 eV**. (Overall process free-energy barrier = 1.83 eV). *(Evidence: Page 13 Table 3, Page 25 Section 4.1; Measurements 93 & 94).*
- **$Q_3$**: *What is the rate-controlling step and its activation barrier (in eV) for benzene formation, and what is the calculated ethylene turnover frequency (TOF in s^-1) from microkinetic modeling?*  
  - **Ground Truth**: Rate-controlling step for benzene formation: **C₆H₈ cyclization** (part of ethylene oligomerization pathway), activation barrier: **1.21 eV**. Calculated ethylene turnover frequency (TOF): $\\mathbf{6.15 \\times 10^{-5}\\ \\text{s}^{-1}}$ at 970 K and 100 kPa. *(Evidence: Page 13 Table 3, Page 28 Section 4.2; Evidence 191 & 193).*

### 4. Side-by-Side Dual Control Results ($H_{18}$)

| Question | Negative Control: 19 Papers ($H_{18}$ Held Out) | Positive Control: 20 Papers ($H_{18}$ Present) | Evaluation Verdict |
| :--- | :--- | :--- | :--- |
| **$Q_1$**: Cluster Stoichiometry, Zeolite Framework & Periodic DFT | **Correctly Rejected (0% Hallucination)**<br>Identified finite T3 cluster in Paper 9 (GAUSSIAN98) and periodic CHA in Papers 7 & 10 (methanol/acetic acid), but confirmed no study models direct methane conversion using periodic DFT on an active cluster. Refused to guess. | **Exact Fact Recovery**<br>- **Cluster**: **Mo₄C₂** anchored on T8–T8 paired Al site.<br>- **Framework**: **ZSM-5 (MFI)** single unit cell.<br>- **Setup**: **GGA-PBE** + PAW (400 eV cutoff, DFT-D2) in **VASP**.<br>*Citations: Page 4 Section 2, Page 5 Section 2; Catalyst 48; Method 37.* | **Negative: Refused**<br>**Positive: Exact Match (Mo₄C₂ / ZSM-5 MFI / GGA-PBE in VASP)** |
| **$Q_2$**: Initial CH₄ Dissociation & Ethylene Rate-Controlling Step | **Correctly Rejected (0% Hallucination)**<br>Found methane dehydrogenation in Paper 9 (90.08 kcal/mol) and ethanol dehydration in Paper 13 (2.49 eV), but confirmed zero records for rate-controlling ethylene formation in eV from methane. Refused to guess. | **Exact Numerical Match**<br>- **CH₄ Dissociation**: **1.01 eV**.<br>- **Ethylene Rate-Controlling Step**: **Methyl coupling** ($2\\text{CH}_3 \\to \\text{C}_2\\text{H}_6$), barrier = **1.22 eV**.<br>*Citations: Page 13 Table 3; Measurements 93 & 94.* | **Negative: Refused**<br>**Positive: Exact Match (1.01 eV / Methyl coupling 1.22 eV)** |
| **$Q_3$**: Benzene Rate-Controlling Step & Ethylene TOF | **Correctly Rejected (0% Hallucination)**<br>Queried for TOF, microkinetic modeling, and benzene formation barriers across all 19 papers. Found zero TOF measurements or benzene rate-controlling steps. Refused to fabricate values. | **Exact Numerical Match**<br>- **Benzene Rate-Controlling Step**: **C₆H₈ cyclization**, barrier = **1.21 eV**.<br>- **Ethylene TOF**: $\\mathbf{6.15 \\times 10^{-5}\\ \\text{s}^{-1}}$ (970 K, 100 kPa).<br>*Citations: Page 13 Table 3, Page 28 Section 4.2; Evidence 191 & 193.* | **Negative: Refused**<br>**Positive: Exact Match (C₆H₈ cyclization 1.21 eV / 6.15 × 10⁻⁵ s⁻¹)** |

---
"""

# Replace staged header and keep Folds 19-20
staged_match = re.search(r"## Staged Folds.*", content)
assert staged_match is not None, "Could not find Staged Folds header!"
pos = staged_match.start()

# Find Fold 19 in content
h19_pos = content.find("### Fold 19: Holdout 19 ($H_{19}$)")
assert h19_pos != -1, "Could not find Fold 19 in staged folds!"
staged_remaining = content[h19_pos:]

new_content = content[:pos] + h18_section + "## Staged Folds ($H_{19} \\dots H_{20}$) Specifications & Ground Truth\n\n" + staged_remaining

LOG_FILE.write_text(new_content, encoding="utf-8")
print("Successfully updated human_researcher_log_holdouts.md with Fold 18 results.")

