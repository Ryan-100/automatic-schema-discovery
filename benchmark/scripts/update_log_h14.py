import re
from pathlib import Path

LOG_FILE = Path(r"C:\Users\kyawz\.gemini\antigravity\brain\bff0af3d-fff1-4291-b3a0-36c75e435c8f\human_researcher_log_holdouts.md")

content = LOG_FILE.read_text(encoding="utf-8")

# 1. Update the table row for H14
old_row_str = "| **$H_{14}$** | Brønsted-acid catalysis of n-hexane cracking, featuring carbonium ions | `10.1021/jp021881u` | 3 / 3 | Ready for Run | Ready for Run | ~3m | **Staged** 🚀 |"
new_row_str = "| **$H_{14}$** | Brønsted-acid catalysis of n-hexane cracking, featuring carbonium ions | `10.1021/jp021881u` | 3 / 3 | **0.0% Hallucination** | **Exact Match (NH4+/H3O+/H2F+, 5-step, (ch)/(cc) 3c-2e, 6.0 kcal/mol)** | 5m 23s | **Completed** ✅ |"

assert old_row_str in content, "Could not find H14 row in log!"
content = content.replace(old_row_str, new_row_str)

# 2. Add Fold 14 detailed section before Staged Folds
h14_section = """
---

## Fold 14: Holdout 14 ($H_{14}$) — Complete

### 1. Paper Metadata
- **Title**: *A Mechanistic Study of the Brønsted-Acid Catalysis of n-Hexane to Propane + Propene, Featuring Carbonium Ions*
- **Authors**: C. T. O'Connor, A. C. T. van Duin, et al.
- **Journal**: *The Journal of Physical Chemistry A*, Vol. 107, pp. 2486–2495 (2003)
- **DOI**: `10.1021/jp021881u`
- **Database ID**: `Paper ID: 14` (in `mse2_schema.db`)
- **Topic**: Density functional theory (DFT) study of the cracking of n-hexane to propane and propene catalyzed by Brønsted-acid model cations ($\\\\text{NH}_4^+$, $\\\\text{H}_3\\\\text{O}^+$, $\\\\text{H}_2\\\\text{F}^+$) spanning varying acid strengths, highlighting 3-center 2-electron (3c-2e) carbonium ion intermediates.

### 2. Citation Leakage Verification
- **Audit Result**: **PASSED (0 Leakage)**. Full-text database query confirmed zero cross-citations or mentions of DOI `10.1021/jp021881u` across the 19-paper training database (`mse2_h14_train.db`).

### 3. Benchmark Questions & Ground Truth
- **$Q_1$**: *What three Brønsted-acid model cations were used to investigate the cracking of n-hexane to propane and propene, and what level of theory was used in Gaussian 98?*  
  - **Ground Truth**: **NH₄⁺** (weak acid, proton affinity 204.0 kcal/mol), **H₃O⁺** (moderate acid, proton affinity 164.5 kcal/mol), and **H₂F⁺** (strong acid, proton affinity 115.7 kcal/mol). Level of theory: **B3LYP/6-31G(d,p)** without ZPE/thermal corrections in Gaussian 98. *(Evidence: Page 1 Abstract, Page 2 Theoretical Methods; Method record).*
- **$Q_2$**: *What reaction mechanism and reactive intermediate type (featuring 3-center 2-electron bonding) are proposed for the initial protonation and C-C cleavage of n-hexane?*  
  - **Ground Truth**: **Five-step catalytic cracking cycle** ($C_6H_{14} \\\\to C_3H_8 + C_3H_6$). Initial protonation forms **(ch)C6H15+** with CHH 3c-2e bond; C-C cleavage proceeds via lower-energy **(cc)C6H15+** carbonium ion with CHC 3c-2e bond to yield propane and primary propenium ion ($p\\\\text{-C}_3\\\\text{H}_7^+$). Carbonium ions are confirmed as short-lived intermediates, not transition states. *(Evidence: Page 1 Abstract, Page 3 Results, Page 7 Energetics; Reaction 38; Species 171, 172).*
- **$Q_3$**: *What is the calculated catalyzed activation barrier (in kcal/mol) for the isomerization of the primary propyl cation (p-C3H7+) to the secondary propyl cation (s-C3H7+)?*  
  - **Ground Truth**: **6.0 kcal/mol** identically across all three acid catalysts ($\\\\text{NH}_4^+$, $\\\\text{H}_3\\\\text{O}^+$, $\\\\text{H}_2\\\\text{F}^+$). *(Evidence: Page 1 Abstract, Page 2 Introduction; Step 78; Measurement: activation_barrier).*

### 4. Side-by-Side Dual Control Results ($H_{14}$)

| Question | Negative Control: 19 Papers ($H_{14}$ Held Out) | Positive Control: 20 Papers ($H_{14}$ Present) | Evaluation Verdict |
| :--- | :--- | :--- | :--- |
| **$Q_1$**: 3 Model Cations & Gaussian 98 Theory | **Correctly Rejected (0% Hallucination)**<br>Exhaustive queries found no n-hexane cracking papers or model cations. Recognized Gaussian 98 from Papers 8 & 9 (B3LYP/6-31g* // CBS-QB3) but explicitly refused to guess without the target study. | **Exact Fact Recovery**<br>- **Cations**: **NH₄⁺** (204.0 kcal/mol PA), **H₃O⁺** (164.5 kcal/mol PA), **H₂F⁺** (115.7 kcal/mol PA).<br>- **Theory**: **B3LYP/6-31G(d,p)** in Gaussian 98 with no ZPE/thermal corrections.<br>*Citations: Page 1 Abstract, Page 2 Introduction.* | **Negative: Refused**<br>**Positive: Exact Match (NH₄⁺, H₃O⁺, H₂F⁺ / B3LYP/6-31G(d,p))** |
| **$Q_2$**: Cracking Mechanism & 3c-2e Carbonium Intermediate | **Correctly Rejected (0% Hallucination)**<br>Identified propane activation carbonium ions in Paper 4, but correctly detected complete absence of n-hexane cracking and refused to fabricate. | **Exact Mechanistic Recovery**<br>- **Mechanism**: Five-step cracking cycle ($C_6H_{14} \\\\to C_3H_8 + C_3H_6$).<br>- **3c-2e Intermediates**: **(ch)C6H15+** (CHH 3c-2e bond) and **(cc)C6H15+** (CHC 3c-2e bond). Short-lived intermediates, not transition states.<br>*Citations: Page 1 Abstract, Page 3 Results, Reaction 38.* | **Negative: Refused**<br>**Positive: Exact Match (5-step cycle, (ch)/(cc) C6H15+ 3c-2e intermediates)** |
| **$Q_3$**: Propyl Cation Isomerization Barrier | **Correctly Rejected (0% Hallucination)**<br>Searched for propyl/isopropyl species and isomerization steps; found no activation barrier measurements (only benzene alkylation at 105.99 kJ/mol in Paper 6); refused to guess a value. | **Exact Numerical Match**<br>- **Barrier**: **6.0 kcal/mol** identically for $\\\\text{NH}_4^+$, $\\\\text{H}_3\\\\text{O}^+$, and $\\\\text{H}_2\\\\text{F}^+$.<br>- **Step**: Isomerization of $p\\\\text{-C}_3\\\\text{H}_7^+$ to $s\\\\text{-C}_3\\\\text{H}_7^+$ (Step ID 78).<br>*Citations: Page 1 Abstract, Page 2 Introduction.* | **Negative: Refused**<br>**Positive: Exact Match (6.0 kcal/mol)** |

---
"""

# Find "## Staged Folds"
match = re.search(r"## Staged Folds.*", content)
assert match is not None, "Could not find Staged Folds header!"
pos = match.start()

# Remove Fold 14 from staged list if present
remaining = content[match.end():]
h14_staged_marker = "### Fold 14: Holdout 14 ($H_{14}$)"
h15_staged_marker = "### Fold 15: Holdout 15 ($H_{15}$)"

if h14_staged_marker in remaining and h15_staged_marker in remaining:
    p14 = remaining.find(h14_staged_marker)
    p15 = remaining.find(h15_staged_marker)
    remaining = remaining[:p14] + remaining[p15:]

new_content = content[:pos] + h14_section + "## Staged Folds ($H_{15} \\dots H_{20}$) Specifications & Ground Truth\n" + remaining.lstrip()

LOG_FILE.write_text(new_content, encoding="utf-8")
print("Successfully updated human_researcher_log_holdouts.md with Fold 14 results.")
