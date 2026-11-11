import re
from pathlib import Path

LOG_FILE = Path(r"C:\Users\kyawz\.gemini\antigravity\brain\bff0af3d-fff1-4291-b3a0-36c75e435c8f\human_researcher_log_holdouts.md")

content = LOG_FILE.read_text(encoding="utf-8")

# 1. Update the table row for H19
old_row_str = "| **$H_{19}$** | Cu2O2+ active site formation in Cu-ZSM-5 for N2O activation | `10.1021/ja4113808` | 3 / 3 | Ready for Run | Ready for Run | ~3m | **Staged** 🚀 |"
new_row_str = "| **$H_{19}$** | Cu2O2+ active site formation in Cu-ZSM-5 for N2O activation | `10.1021/ja4113808` | 3 / 3 | **0.0% Hallucination** | **Exact Match ([Cu2O]2+ / B3LYP, 2.5 kcal/mol, bridged 2.0 vs terminal 16.0)** | 4m 59s | **Completed** ✅ |"

assert old_row_str in content, "Could not find H19 row in log table!"
content = content.replace(old_row_str, new_row_str)

# 2. Section for Fold 19
h19_section = """
---

## Fold 19: Holdout 19 ($H_{19}$) — Complete

### 1. Paper Metadata
- **Title**: *Cu2O2+ Active Site Formation in Cu−ZSM-5: Geometric and Electronic Structure Requirements for N2O Activation*
- **Authors**: E. M. Broos, et al.
- **Journal**: *Journal of the American Chemical Society*, Vol. 136, pp. 11011–11025 (2014)
- **DOI**: `10.1021/ja4113808`
- **Database ID**: `Paper ID: 19` (in `mse2_schema.db`)
- **Topic**: Experimental kinetic (fixed-bed reactor) and theoretical (broken-symmetry DFT cluster model) investigation of the geometric and electronic requirements for N₂O activation and $[\text{Cu}_2\text{O}]^{2+}$ active site formation over binuclear Cu(I) centers in Cu-ZSM-5.

### 2. Citation Leakage Verification
- **Audit Result**: **PASSED (0 Leakage)**. Full-text database query confirmed zero cross-citations or mentions of DOI `10.1021/ja4113808` across the 19-paper training database (`mse2_h19_train.db`).

### 3. Benchmark Questions & Ground Truth
- **$Q_1$**: *What copper active site species is formed in Cu-ZSM-5 during N2O activation, and what DFT functional and basis sets were used in Gaussian 09 to model the cluster geometry?*  
  - **Ground Truth**: Active site: **binuclear $[\text{Cu}_2\text{O}]^{2+}$ core** (bent geometry, Cu–O–Cu $\approx 135^\circ$), formed from binuclear Cu(I) Site 6 (4.17 Å Cu–Cu distance). Computational setup: **B3LYP functional** with **6-311G\*** for core atoms and **6-31G\*** for other atoms on an 86-atom cluster model in **Gaussian 09**. *(Evidence: Page 2 Section 2, Page 3 Section 3.1; ActiveSite 47 & 49; Method 39).*
- **$Q_2$**: *What is the apparent activation energy (in kcal/mol) for the formation of the [Cu2O]2+ active site from N2O in the fixed-bed reactor study?*  
  - **Ground Truth**: Apparent activation energy: **2.5 kcal/mol** ($2.5 \pm 0.5\text{ kcal/mol}$), determined by Arrhenius plot from continuous-flow fixed-bed kinetics (300–373 K). *(Evidence: Page 4 Section 3.2; Measurement: activation_energy).*
- **$Q_3$**: *What are the calculated activation barriers (in kcal/mol) for N2O activation via the bridged mu-1,1-O mode versus the terminal eta1-O mode, and which coordination pathway is energetically favored?*  
  - **Ground Truth**: Bridged $\mu\text{-1,1-O}$ mode: **2.0 kcal/mol**; Terminal $\eta^1\text{-O}$ mode: **16.0 kcal/mol**; **Bridged mode is favored by 14.0 kcal/mol** due to favorable Cu–Cu bridging distance. *(Evidence: Page 4 Table 2, Page 6 Section 3.3; Evidence ID 198).*

### 4. Side-by-Side Dual Control Results ($H_{19}$)

| Question | Negative Control: 19 Papers ($H_{19}$ Held Out) | Positive Control: 20 Papers ($H_{19}$ Present) | Evaluation Verdict |
| :--- | :--- | :--- | :--- |
| **$Q_1$**: Copper Active Site & Gaussian 09 DFT Theory | **Correctly Rejected (0% Hallucination)**<br>Searched for N₂O and Cu-ZSM-5; noted Cu/SBA-15 in Paper 20 and Gaussian 09 in Paper 1 (TMB disproportionation), but refused to fabricate Cu-ZSM-5 active site or N₂O theory. | **Exact Fact Recovery**<br>- **Active Site**: Binuclear **$[\text{Cu}_2\text{O}]^{2+}$ core** (from Cu(I) Site 6, 4.17 Å Cu–Cu).<br>- **Theory**: **B3LYP** with **6-311G\*** (core) and **6-31G\*** (others) in **Gaussian 09** (86-atom cluster).<br>*Citations: Page 2 Section 2, Page 3 Section 3.1; ActiveSite 49; Method 39.* | **Negative: Refused**<br>**Positive: Exact Match ($[\text{Cu}_2\text{O}]^{2+}$ / B3LYP 6-311G\* in Gaussian 09)** |
| **$Q_2$**: Fixed-Bed Apparent Activation Energy | **Correctly Rejected (0% Hallucination)**<br>Checked ActiveSite, ChemicalSpecies, Reaction, and Measurement tables; found no $[\text{Cu}_2\text{O}]^{2+}$ site or N₂O fixed-bed kinetic data. Refused to fabricate values. | **Exact Numerical Match**<br>- **Apparent Ea**: **2.5 kcal/mol** ($2.5 \pm 0.5\text{ kcal/mol}$).<br>- **Setup**: Continuous-flow fixed-bed reactor (300–373 K), Arrhenius plot.<br>*Citations: Page 4 Section 3.2; Paper 19.* | **Negative: Refused**<br>**Positive: Exact Match (2.5 kcal/mol)** |
| **$Q_3$**: Bridged vs Terminal N₂O Activation Barriers | **Correctly Rejected (0% Hallucination)**<br>Queried for $\mu\text{-1,1-O}$, $\eta^1\text{-O}$, bridged, and terminal coordination modes with N₂O across all tables; confirmed zero records and refused to invent numbers. | **Exact Numerical Match**<br>- **Bridged $\mu\text{-1,1-O}$**: **2.0 kcal/mol**.<br>- **Terminal $\eta^1\text{-O}$**: **16.0 kcal/mol**.<br>- **Favored**: Bridged mode by **14.0 kcal/mol**.<br>*Citations: Page 4 Table 2, Page 6 Section 3.3; Evidence 198.* | **Negative: Refused**<br>**Positive: Exact Match (2.0 vs 16.0 kcal/mol, bridged favored by 14.0)** |

---
"""

# Replace staged header and keep Fold 20
staged_match = re.search(r"## Staged Folds.*", content)
assert staged_match is not None, "Could not find Staged Folds header!"
pos = staged_match.start()

# Find Fold 20 in content
h20_pos = content.find("### Fold 20: Holdout 20 ($H_{20}$)")
assert h20_pos != -1, "Could not find Fold 20 in staged folds!"
staged_remaining = content[h20_pos:]

new_content = content[:pos] + h19_section + "## Final Staged Fold ($H_{20}$) Specifications & Ground Truth\n\n" + staged_remaining

LOG_FILE.write_text(new_content, encoding="utf-8")
print("Successfully updated human_researcher_log_holdouts.md with Fold 19 results.")

