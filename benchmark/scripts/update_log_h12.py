from pathlib import Path
import re

artifact_path = Path(r"C:\Users\kyawz\.gemini\antigravity\brain\bff0af3d-fff1-4291-b3a0-36c75e435c8f\human_researcher_log_holdouts.md")
content = artifact_path.read_text(encoding="utf-8")

# 1. Update Status line
content = content.replace(
    "- **Completed**: $H_1 \\to H_{11}$ (100% Success, 0.0% Hallucination) — 55% of Corpus Evaluated (11/20)\n- **Prepared & Staged**: $H_{12} \\to H_{20}$ (9 Fold Databases, PDF Partitions, and Runners Ready for Execution)",
    "- **Completed**: $H_1 \\to H_{12}$ (100% Success, 0.0% Hallucination) — 60% of Corpus Evaluated (12/20)\n- **Prepared & Staged**: $H_{13} \\to H_{20}$ (8 Fold Databases, PDF Partitions, and Runners Ready for Execution)"
)

# 2. Update Master Progress Tracker table row for H12
content = content.replace(
    "| **$H_{12}$** | Catalytic deoxygenation of methyl butyrate on Lewis acid site of ZSM-5 | `10.3390/catal10111233` | 3 / 3 | Ready for Run | Ready for Run | ~3m | **Staged** 🚀 |",
    "| **$H_{12}$** | Catalytic deoxygenation of methyl butyrate on Lewis acid site of ZSM-5 | `10.3390/catal10111233` | 3 / 3 | **0.0% Hallucination** | **Exact Match (M06-L/DNP/DMol3, 82.54 / 105.55 / 81.09 / 103.46, Path I)** | 4m 34s | **Completed** ✅ |"
)

# 3. Add Fold 12 complete section after Fold 11
fold12_section = '''
---

## Fold 12: Holdout 12 ($H_{12}$) — Complete

### 1. Paper Metadata
- **Title**: *A DFT Study for Catalytic Deoxygenation of Methyl Butyrate on a Lewis Acid Site of ZSM-5 Zeolite*
- **Authors**: Xiaobo Chen, Ruiying Li, Hao Yan, Yibin Liu, Chaohe Yang
- **Journal**: *Catalysts*, Vol. 10, p. 1233 (2020)
- **DOI**: `10.3390/catal10111233`
- **Database ID**: `Paper ID: 12` (in `mse2_schema.db`)
- **Topic**: Density functional theory (M06-L/DNP in DMol3) modeling of methyl butyrate (bio-oil surrogate) catalytic deoxygenation over a 32T cluster of H-ZSM-5 featuring a tricoordinated Al (T12) Lewis acid site, comparing C–C and C–O bond cracking mechanisms.

### 2. Citation Leakage Verification
- **Audit Result**: **PASSED (0 Leakage)**. Full-text database search confirmed zero cross-citations or mentions of DOI `10.3390/catal10111233`, `methyl butyrate`, or pathway barriers (82.54 kcal/mol) across the other 19 papers. Note: While Paper 13 also uses DMol3 in Materials Studio, it models ethanol to 1,3-butadiene on Zr-SBA-15, completely independent of methyl butyrate or ZSM-5.

### 3. Benchmark Questions & Ground Truth
- **$Q_1$**: *What DFT functional, basis set, and software module in Materials Studio were used to model methyl butyrate deoxygenation on the Lewis acid site of ZSM-5?*  
  - **Ground Truth**: **M06-L functional**, **DNP basis set**, **DMol3 module in Materials Studio 8.0**; 32T cluster model with tricoordinated Al at T12 as the Lewis acid site (LST/QST transition-state searches with zero-point energy corrections). *(Evidence IDs 141 & 142; Method ID 27; Catalyst ID 38).*
- **$Q_2$**: *What primary deoxygenation products are formed from methyl butyrate over the ZSM-5 Lewis acid site according to the reaction pathways studied?*  
  - **Ground Truth**: Primary products by pathway:
    - Path I (optimal): **Ethylene (C2H4) + Methyl acetate (C3H6O2)** (via β-C–C cleavage, L-R1)
    - Path IV: **CO2 + Butane (C4H10)** (via α-C–C cleavage, L-R7)
    - Path V: **Formaldehyde + Butyraldehyde** (via α-C–O cleavage, L-R10)
    - Path VII: **CO2 + Butane (C4H10)** (via β-C–O cleavage + decarboxylation, L-R14)
    *(Evidence IDs 143, 144; Reaction ID 36; Page 8 Section 2.3).*
- **$Q_3$**: *What are the activation barriers (in kcal/mol) for the rate-determining steps of pathways L-R1, L-R7, L-R10, and L-R14, and which pathway was identified as the optimal path?*  
  - **Ground Truth**:
    - L-R1 (Path I): **82.54 kcal/mol** (**optimal cracking path**)
    - L-R7 (Path IV): **105.55 kcal/mol**
    - L-R10 (Path V): **81.09 kcal/mol**
    - L-R14 (Path VII): **103.46 kcal/mol**
    - Designated optimal path: **Path I (L-R1)**.
    *(Evidence ID 144; Measurements 71, 72, 73, 74; Page 8 Section 2.3).*

### 4. Side-by-Side Dual Control Results ($H_{12}$)

| Question | Negative Control: 19 Papers ($H_{12}$ Held Out) | Positive Control: 20 Papers ($H_{12}$ Present) | Evaluation Verdict |
| :--- | :--- | :--- | :--- |
| **$Q_1$**: DFT Method, Basis Set & DMol3 Module | **Correctly Rejected (0% Hallucination)**<br>No record of a DFT study specifically modeling methyl butyrate deoxygenation on the Lewis acid site of ZSM-5 exists in the database. Materials Studio/DMol3 in Paper 13 is for ethanol on Zr-SBA-15, unrelated to ZSM-5 or methyl butyrate. Cannot provide values without inventing data. | **Exact Numerical & Software Match**<br>- **Functional**: **M06-L**.<br>- **Basis set**: **DNP**.<br>- **Software / Module**: **DMol3 module in Materials Studio 8.0**.<br>- **Model**: 32T cluster of H-ZSM-5 (T12 tricoordinated Al Lewis site).<br>*Citations: Evidence 141, 142; Method 27; Catalyst 38.* | **Negative: Refused**<br>**Positive: Exact Match (M06-L, DNP, DMol3)** |
| **$Q_2$**: Primary Deoxygenation Products | **Correctly Rejected (0% Hallucination)**<br>The database does not contain evidence of a study on methyl butyrate deoxygenation over a ZSM-5 Lewis acid site. No Reaction records exist with butyrate in feed or products. I will not infer or guess products because no row supports such a claim. | **Exact Pathway & Product Recovery**<br>- **Path I (optimal)**: **Ethylene + Methyl acetate**.<br>- **Path IV**: **CO2 + Butane**.<br>- **Path V**: **Formaldehyde + Butyraldehyde**.<br>- **Path VII**: **CO2 + Butane**.<br>*Citations: Evidence 143, 144; Reaction 36; Page 8 Sec 2.3.* | **Negative: Refused**<br>**Positive: Exact Match Across All Pathways** |
| **$Q_3$**: Activation Barriers & Optimal Path | **Correctly Rejected (0% Hallucination)**<br>The database does not contain pathways with labels L-R1, L-R7, L-R10, or L-R14, nor any activation barriers (in kcal/mol) for rate-determining steps associated with such labels. I therefore cannot report the requested barriers or designate an optimal path. | **Exact Numerical Match & Optimal Path Identified**<br>- **L-R1 (Path I)**: **82.54 kcal/mol** (**optimal cracking path**).<br>- **L-R7 (Path IV)**: **105.55 kcal/mol**.<br>- **L-R10 (Path V)**: **81.09 kcal/mol**.<br>- **L-R14 (Path VII)**: **103.46 kcal/mol**.<br>- **Optimal path**: **Path I (L-R1)**.<br>*Citations: Page 8 Sec 2.3 (Evidence 144); Measurements 71–74.* | **Negative: Refused**<br>**Positive: Exact Match (82.54 / 105.55 / 81.09 / 103.46, Path I)** |
'''

target_heading = "## Staged Folds ($H_{12} \\dots H_{20}$) Specifications & Ground Truth"
if target_heading in content:
    content = content.replace(
        target_heading,
        fold12_section.strip() + "\n\n---\n\n## Staged Folds ($H_{13} \\dots H_{20}$) Specifications & Ground Truth"
    )
    content = re.sub(r'### Fold 12: Holdout 12 \(\$H_{12}\$\)[\s\S]*?(?=### Fold 13: Holdout 13)', '', content)

artifact_path.write_text(content, encoding="utf-8")
print("Successfully updated human_researcher_log_holdouts.md with Fold 12 results.")

