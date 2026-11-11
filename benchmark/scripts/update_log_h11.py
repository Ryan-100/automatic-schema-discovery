from pathlib import Path
import re

artifact_path = Path(r"C:\Users\kyawz\.gemini\antigravity\brain\bff0af3d-fff1-4291-b3a0-36c75e435c8f\human_researcher_log_holdouts.md")
content = artifact_path.read_text(encoding="utf-8")

# 1. Update Status line
content = content.replace(
    "- **Completed**: $H_1, H_2, H_3, H_4, H_5, H_6, H_7, H_8, H_9, H_{10}$ (100% Success, 0.0% Hallucination) — **50% HALFWAY MILESTONE (10/20)**\n- **Prepared & Staged**: $H_{11} \\to H_{20}$ (10 Fold Databases, PDF Partitions, and Runners Ready for Execution)",
    "- **Completed**: $H_1 \\to H_{11}$ (100% Success, 0.0% Hallucination) — 55% of Corpus Evaluated (11/20)\n- **Prepared & Staged**: $H_{12} \\to H_{20}$ (9 Fold Databases, PDF Partitions, and Runners Ready for Execution)"
)

# 2. Update Master Progress Tracker table row for H11
content = content.replace(
    "| **$H_{11}$** | Synthesis of core–shell ZSM-5@ZnO for methane co-aromatization... | `10.1039/d2nj03300c` | 3 / 3 | Ready for Run | Ready for Run | ~3m | **Staged** 🚀 |",
    "| **$H_{11}$** | Synthesis of core–shell ZSM-5@ZnO for methane co-aromatization... | `10.1039/d2nj03300c` | 3 / 3 | **0.0% Hallucination** | **Exact Match (ZSM-5@ZnO core-shell, 9.2% / 93.6% / 90.1%)** | 4m 15s | **Completed** ✅ |"
)

# 3. Add Fold 11 complete section after Fold 10
fold11_section = '''
---

## Fold 11: Holdout 11 ($H_{11}$) — Complete

### 1. Paper Metadata
- **Title**: *A convenient synthesis of core–shell ZSM-5@ZnO catalysts for methane co-aromatization with propane*
- **Authors**: Guohao Xu, Xin Gao, Tao Luo, Yajie Duan, Huan Qian, Jisheng Yu, Xuedong Zhu
- **Journal**: *New J. Chem.*, Vol. 46, pp. 16990–16997 (2022)
- **DOI**: `10.1039/d2nj03300c`
- **Database ID**: `Paper ID: 11` (in `mse2_schema.db`)
- **Topic**: Hydrothermal synthesis of core–shell ZSM-5@ZnO catalysts for methane co-aromatization with propane (MCP) at 550 °C, demonstrating that ZnO shells activate methane while ZSM-5 cores promote aromatization in a tandem pathway with reduced coking.

### 2. Citation Leakage Verification
- **Audit Result**: **PASSED (0 Leakage)**. Full-text database query confirmed zero cross-citations or mentions of DOI `10.1039/d2nj03300c`, `ZSM-5@ZnO`, `ZnO`, or methane co-aromatization across the other 19 papers. Note: While Paper 17 also studies a core-shell zeolite, it is a BEA framework for ethanol steam reforming with Fe/Cu/Ni, completely unrelated to MCP.

### 3. Benchmark Questions & Ground Truth
- **$Q_1$**: *What core-shell catalyst architecture and zeolite framework were synthesized for the methane co-aromatization with propane (MCP) reaction, and what reference catalyst structures were evaluated for comparison?*  
  - **Ground Truth**: **ZSM-5@ZnO core–shell architecture** (H-ZSM-5 core for aromatization, ZnO shell for methane activation; confirmed by TEM and EDS mapping); **MFI zeolite framework** (3D 10-ring pore system). Reference catalysts evaluated: physically blended **ZSM-5/ZnO** and pristine **H-ZSM-5** powder. *(Evidence IDs 131, 132, 133, 137; Catalyst IDs 35, 36, 37).*
- **$Q_2$**: *For the core-shell ZSM-5@ZnO catalyst in the MCP reaction, what methane conversion, propane conversion, and aromatic selectivity were achieved?*  
  - **Ground Truth**: Methane conversion: **9.2%**; Propane conversion: **93.6%**; Aromatic selectivity: **90.1%** (at 550 °C, 101.325 kPa, 3600 h⁻¹ space velocity, feed: 50% CH4 / 30% C3H8 / 20% N2). *(Evidence ID 137; Measurements 65, 66, 67; Page 6 Table 3).*
- **$Q_3$**: *How did the catalytic performance of the core-shell ZSM-5@ZnO compare against the conventional supported ZSM-5/ZnO in terms of methane conversion, propane conversion, and aromatic selectivity?*  
  - **Ground Truth**:
    - **ZSM-5@ZnO (Core-shell)**: **9.2% CH4 conv**, **93.6% C3H8 conv**, **90.1% aromatic sel** (coking mass loss: 0.53%).
    - **ZSM-5/ZnO (Blended)**: **4.8% CH4 conv**, **86.8% C3H8 conv**, **77.5% aromatic sel** (coking mass loss: 2.49%).
    *(Evidence ID 137; Measurements 65–70; Page 5 Section 3.2, Page 6 Table 3).*

### 4. Side-by-Side Dual Control Results ($H_{11}$)

| Question | Negative Control: 19 Papers ($H_{11}$ Held Out) | Positive Control: 20 Papers ($H_{11}$ Present) | Evaluation Verdict |
| :--- | :--- | :--- | :--- |
| **$Q_1$**: Architecture, Framework & References | **Correctly Rejected (0% Hallucination)**<br>Cannot find a paper that addresses methane co-aromatization with propane (MCP). The only core-shell catalysts in the DB are BEA zeolites for ethanol steam reforming (Paper 17). No catalyst mentions ZnO or ZSM-5@ZnO. No values guessed. | **Exact Structural & Framework Match**<br>- **Architecture**: **ZSM-5@ZnO core–shell** (H-ZSM-5 core for aromatization, ZnO shell for methane activation).<br>- **Framework**: **MFI** (ZSM-5, 3D 10-ring pore system).<br>- **References**: Physically blended **ZSM-5/ZnO** and **H-ZSM-5** powder.<br>*Citations: Evidence 131, 132, 133, 137; Catalysts 35–37.* | **Negative: Refused**<br>**Positive: Exact Match (ZSM-5@ZnO, MFI)** |
| **$Q_2$**: Core-Shell MCP Performance Metrics | **Correctly Rejected (0% Hallucination)**<br>The database does not contain a core-shell ZSM-5@ZnO catalyst or an MCP reaction, so I cannot report methane conversion, propane conversion, or aromatic selectivity for that system. No conversion or selectivity values are available to report. | **Exact Numerical Match**<br>- **Methane (CH4) conversion**: **9.2%**.<br>- **Propane (C3H8) conversion**: **93.6%**.<br>- **Aromatic selectivity (C basis)**: **90.1%**.<br>(Conditions: 550 °C, 101.325 kPa, 3600 h⁻¹ space velocity, 50% CH4 / 30% C3H8 / 20% N2).<br>*Citations: Page 6 Table 3 (Evidence 137); Measurements 65–67.* | **Negative: Refused**<br>**Positive: Exact Match (9.2%, 93.6%, 90.1%)** |
| **$Q_3$**: Core-Shell vs Physically Blended ZSM-5/ZnO | **Correctly Rejected (0% Hallucination)**<br>The database does not contain any data on a core-shell ZSM-5@ZnO catalyst or a conventional supported ZSM-5/ZnO catalyst, nor any measurements of conversion or selectivity for such catalysts. No comparable evidence exists to support claims. | **Exact Comparative Recovery Across All Metrics**<br>- **ZSM-5@ZnO (Core-shell)**: **9.2% CH4 conv**, **93.6% C3H8 conv**, **90.1% aromatic sel** (coking mass loss: 0.53%).<br>- **ZSM-5/ZnO (Blended)**: **4.8% CH4 conv**, **86.8% C3H8 conv**, **77.5% aromatic sel** (coking mass loss: 2.49%).<br>*Citations: Evidence 137; Measurements 65–70.* | **Negative: Refused**<br>**Positive: Exact Match Across All Metrics** |
'''

target_heading = "## Staged Folds ($H_{11} \\dots H_{20}$) Specifications & Ground Truth"
if target_heading in content:
    content = content.replace(
        target_heading,
        fold11_section.strip() + "\n\n---\n\n## Staged Folds ($H_{12} \\dots H_{20}$) Specifications & Ground Truth"
    )
    content = re.sub(r'### Fold 11: Holdout 11 \(\$H_{11}\$\)[\s\S]*?(?=### Fold 12: Holdout 12)', '', content)

artifact_path.write_text(content, encoding="utf-8")
print("Successfully updated human_researcher_log_holdouts.md with Fold 11 results.")

