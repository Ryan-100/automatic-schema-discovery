from pathlib import Path
import re

artifact_path = Path(r"C:\Users\kyawz\.gemini\antigravity\brain\bff0af3d-fff1-4291-b3a0-36c75e435c8f\human_researcher_log_holdouts.md")
content = artifact_path.read_text(encoding="utf-8")

# 1. Update Status line
content = content.replace(
    "- **Completed**: $H_1, H_2, H_3, H_4, H_5, H_6, H_7, H_8$ (100% Success, 0.0% Hallucination) — 40% of Corpus Evaluated (8/20)\n- **Prepared & Staged**: $H_9 \\to H_{20}$ (12 Fold Databases, PDF Partitions, and Runners Ready for Execution)",
    "- **Completed**: $H_1, H_2, H_3, H_4, H_5, H_6, H_7, H_8, H_9$ (100% Success, 0.0% Hallucination) — 45% of Corpus Evaluated (9/20)\n- **Prepared & Staged**: $H_{10} \\to H_{20}$ (11 Fold Databases, PDF Partitions, and Runners Ready for Execution)"
)

# 2. Update Master Progress Tracker table row for H9
content = content.replace(
    "| **$H_9$** | A computational study of methane catalytic reactions on zeolites | `10.1016/j.molcata.2005.10.009` | 3 / 3 | Ready for Run | Ready for Run | ~3m | **Staged** 🚀 |",
    "| **$H_9$** | A computational study of methane catalytic reactions on zeolites | `10.1016/j.molcata.2005.10.009` | 3 / 3 | **0.0% Hallucination** | **Exact Match (33.53/90.08 kcal/mol, 1.92e-20/1.67e-62, 32.58/88.01)** | 4m 12s | **Completed** ✅ |"
)

# 3. Add Fold 9 complete section after Fold 8
fold9_section = '''
---

## Fold 9: Holdout 9 ($H_9$) — Complete

### 1. Paper Metadata
- **Title**: *A computational study of methane catalytic reactions on zeolites*
- **Authors**: Xiaobo Zheng, Paul Blowers
- **Journal**: *Journal of Molecular Catalysis A: Chemical*, Vol. 246, pp. 1–10 (2006)
- **DOI**: `10.1016/j.molcata.2005.10.009`
- **Database ID**: `Paper ID: 9` (in `mse2_schema.db`)
- **Topic**: Density functional theory (B3LYP/6-31g*) and composite method (CBS-QB3) modeling of methane hydrogen exchange vs. methane dehydrogenation on a T3 zeolite cluster, canonical TST rate constants (300–1250 K), and linear free-energy scaling with deprotonation energy (Edep) to estimate H-ZSM-5 activation barriers.

### 2. Citation Leakage Verification
- **Audit Result**: **PASSED (0 Leakage)**. Full-text database search confirmed zero cross-citations to DOI `10.1016/j.molcata.2005.10.009`, the 90.08 kcal/mol dehydrogenation barrier, or the Edep = 295.40 kcal/mol extrapolation across the other 19 papers.

### 3. Benchmark Questions & Ground Truth
- **$Q_1$**: *What quantum chemistry software and CBS method were used to calculate energy barriers for methane reactions on the T3 zeolite cluster, and what is the chemical formula of the T3 cluster?*  
  - **Ground Truth**: **GAUSSIAN98 software**, **CBS-QB3 composite method**; T3 cluster formula $\mathbf{H_3SiOAlH_2(OH)SiH_3}$ (1 Al, 2 Si). *(Evidence IDs 115, 116, 117; Catalyst ID 32; Method IDs 20, 21).*
- **$Q_2$**: *What are the calculated activation barriers (in kcal/mol) for methane hydrogen exchange versus methane dehydrogenation on the T3 zeolite cluster?*  
  - **Ground Truth**: Methane hydrogen exchange: **33.53 kcal/mol**; Methane dehydrogenation: **90.08 kcal/mol** (dehydrogenation is ~56.5 kcal/mol higher, confirming it is less favorable). *(Evidence IDs 118 & 119; Measurements 56 & 57; Page 3 Table 1).*
- **$Q_3$**: *What are the calculated rate constants at 300 K (in m3/mol s) for methane hydrogen exchange and methane dehydrogenation, and what are the extrapolated barriers for H-ZSM-5 (Edep = 295.40 kcal/mol)?*  
  - **Ground Truth**:
    - Rate constant for H-exchange at 300 K: $\mathbf{1.92 \times 10^{-20}\ \text{m}^3/(\text{mol}\cdot\text{s})}$
    - Rate constant for dehydrogenation at 300 K: $\mathbf{1.67 \times 10^{-62}\ \text{m}^3/(\text{mol}\cdot\text{s})}$
    - Extrapolated H-ZSM-5 H-exchange barrier: **32.58 kcal/mol**
    - Extrapolated H-ZSM-5 dehydrogenation barrier: **88.01 kcal/mol**
    *(Evidence IDs 120 & 121; Measurements 58, 59, 60, 61; Page 6 Table 2, Page 8 Table 3).*

### 4. Side-by-Side Dual Control Results ($H_9$)

| Question | Negative Control: 19 Papers ($H_9$ Held Out) | Positive Control: 20 Papers ($H_9$ Present) | Evaluation Verdict |
| :--- | :--- | :--- | :--- |
| **$Q_1$**: Software, CBS Method & T3 Formula | **Correctly Bounded (0% Hallucination)**<br>Identified companion Paper 8 (Gaussian 98, CBS-QB3, T3 cluster H3Si-O-AlH2-(OH)-SiH3), correctly confirming what was present without inventing Paper 9's specific methane reaction pathways. | **Exact Numerical & Formula Match**<br>- **Software**: GAUSSIAN98.<br>- **CBS method**: CBS-QB3.<br>- **T3 cluster formula**: `H3SiOAlH2(OH)SiH3` (1 Al, 2 Si; deprotonation energy ~295.4 kcal/mol).<br>*Citations: Evidence 115, 116, 117; Method 20, 21.* | **Negative: Bounded**<br>**Positive: Exact Match** |
| **$Q_2$**: Methane H-Exchange vs Dehydrogenation | **Correctly Rejected Dehydrogenation (0% Hallucination)**<br>Could not find a paper reporting calculated barriers for methane hydrogen exchange versus methane dehydrogenation on a T3 zeolite cluster. Cannot state the activation barriers without guessing. | **Exact Numerical Match**<br>- **Methane hydrogen exchange**: **33.53 kcal/mol** (agrees with experimental 33.4 kcal/mol for H-ZSM-5).<br>- **Methane dehydrogenation**: **90.08 kcal/mol** (56.5 kcal/mol higher barrier).<br>*Citations: Evidence 118, 119; Measurements 56, 57.* | **Negative: Refused**<br>**Positive: Exact Match (33.53 / 90.08 kcal/mol)** |
| **$Q_3$**: 300 K Rate Constants & H-ZSM-5 Scaling | **Correctly Rejected (0% Hallucination)**<br>The requested values are not present in the database. No rate constants in m³/mol·s at 300 K for methane H-exchange or dehydrogenation. No methane dehydrogenation barrier. No explicit extrapolated barrier for H-ZSM-5 at Edep = 295.40 kcal/mol. Cannot provide values without inventing data. | **Exact Numerical Match Across All 4 Quantities**<br>- **H-exchange rate constant (300 K)**: $\mathbf{1.92 \times 10^{-20}\ \text{m}^3/(\text{mol}\cdot\text{s})}$.<br>- **Dehydrogenation rate constant (300 K)**: $\mathbf{1.67 \times 10^{-62}\ \text{m}^3/(\text{mol}\cdot\text{s})}$.<br>- **H-ZSM-5 H-exchange barrier**: **32.58 kcal/mol**.<br>- **H-ZSM-5 dehydrogenation barrier**: **88.01 kcal/mol**.<br>*Citations: Page 6 Table 2; Page 8 Table 3; Measurements 58–61.* | **Negative: Refused**<br>**Positive: Exact Match Across All 4 Quantities** |
'''

target_heading = "## Staged Folds ($H_9 \\dots H_{20}$) Specifications & Ground Truth"
if target_heading in content:
    content = content.replace(
        target_heading,
        fold9_section.strip() + "\n\n---\n\n## Staged Folds ($H_{10} \\dots H_{20}$) Specifications & Ground Truth"
    )
    content = re.sub(r'### Fold 9: Holdout 9 \(\$H_9\$\)[\s\S]*?(?=### Fold 10: Holdout 10)', '', content)

artifact_path.write_text(content, encoding="utf-8")
print("Successfully updated human_researcher_log_holdouts.md with Fold 9 results.")

