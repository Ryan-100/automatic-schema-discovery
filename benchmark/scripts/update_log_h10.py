from pathlib import Path
import re

artifact_path = Path(r"C:\Users\kyawz\.gemini\antigravity\brain\bff0af3d-fff1-4291-b3a0-36c75e435c8f\human_researcher_log_holdouts.md")
content = artifact_path.read_text(encoding="utf-8")

# 1. Update Status line
content = content.replace(
    "- **Completed**: $H_1, H_2, H_3, H_4, H_5, H_6, H_7, H_8, H_9$ (100% Success, 0.0% Hallucination) — 45% of Corpus Evaluated (9/20)\n- **Prepared & Staged**: $H_{10} \\to H_{20}$ (11 Fold Databases, PDF Partitions, and Runners Ready for Execution)",
    "- **Completed**: $H_1, H_2, H_3, H_4, H_5, H_6, H_7, H_8, H_9, H_{10}$ (100% Success, 0.0% Hallucination) — **50% HALFWAY MILESTONE (10/20)**\n- **Prepared & Staged**: $H_{11} \\to H_{20}$ (10 Fold Databases, PDF Partitions, and Runners Ready for Execution)"
)

# 2. Update Master Progress Tracker table row for H10
content = content.replace(
    "| **$H_{10}$** | Formation of surface methoxy species in H-SSZ-13 and H-SAPO-34 | `10.1039/d5cp00256g` | 3 / 3 | Ready for Run | Ready for Run | ~3m | **Staged** 🚀 |",
    "| **$H_{10}$** | Formation of surface methoxy species in H-SSZ-13 and H-SAPO-34 | `10.1039/d5cp00256g` | 3 / 3 | **0.0% Hallucination** | **Exact Match (Py-ChemShell/M06-2X, 37 kJ/mol, 62 vs 114 / Diff 52)** | 5m 12s | **Completed** ✅ |"
)

# 3. Add Fold 10 complete section after Fold 9
fold10_section = '''
---

## Fold 10: Holdout 10 ($H_{10}$) — Complete (50% Milestone Reached)

### 1. Paper Metadata
- **Title**: *A computational study of the formation of surface methoxy species in H-SSZ-13 and H-SAPO-34 frameworks*
- **Authors**: Gabriel Bramley, Oscar van Vuren, Andrew J. Logsdail
- **Journal**: *Phys. Chem. Chem. Phys.*, Vol. 27, pp. 12996–13010 (2025)
- **DOI**: `10.1039/d5cp00256g`
- **Database ID**: `Paper ID: 10` (in `mse2_schema.db`)
- **Topic**: Density functional theory (periodic PBE-MBD and embedded cluster QM/MM with M06-2X) comparison of surface methoxy species (SMS) formation and associative dimethyl ether (DME) pathways in aluminosilicate (H-SSZ-13) versus aluminophosphate (H-SAPO-34) CHA frameworks.

### 2. Citation Leakage Verification
- **Audit Result**: **PASSED (0 Leakage)**. Full-text database query confirmed zero cross-citations or mentions of DOI `10.1039/d5cp00256g`, author `Logsdail`, `Bramley`, or software `Py-ChemShell` across the other 19 papers.

### 3. Benchmark Questions & Ground Truth
- **$Q_1$**: *Which two CHA-framework catalysts were compared for surface methoxy species (SMS) formation, and which QM/MM software tools and functional were used for the embedded cluster calculations?*  
  - **Ground Truth**: **H-SSZ-13** (aluminosilicate) and **H-SAPO-34** (aluminophosphate); QM/MM tools: **Py-ChemShell** (driver), **FHI-aims** (QM region), **GULP** (MM region with Hill & Sauer force field); **M06-2X functional** (delta-cluster method, radius $11\ a_0$). *(Evidence IDs 124, 126; Catalyst IDs 33, 34; Method ID 24).*
- **$Q_2$**: *What is the lowest calculated activation barrier (in kJ/mol) for surface methoxy species (SMS) formation from protonated methanol [CH3OH2]+?*  
  - **Ground Truth**: **37 kJ/mol** (Reaction IIb, TS IIb: framework methylation from protonated methanol, identified as the most favorable route). *(Evidence ID 128; Measurement 62; Page 6 Section 3.1).*
- **$Q_3$**: *What are the activation barriers (in kJ/mol) for associative dimethyl ether (DME) formation in H-SSZ-13 versus H-SAPO-34, and what is the difference between them?*  
  - **Ground Truth**: **H-SSZ-13**: **62 kJ/mol**; **H-SAPO-34**: **114 kJ/mol**; **Difference**: **52 kJ/mol** (maximum difference across all reactions attributed to framework composition). *(Evidence IDs 129 & 130; Measurements 63 & 64; Page 6 Table 1, Page 10 Section 3.4).*

### 4. Side-by-Side Dual Control Results ($H_{10}$)

| Question | Negative Control: 19 Papers ($H_{10}$ Held Out) | Positive Control: 20 Papers ($H_{10}$ Present) | Evaluation Verdict |
| :--- | :--- | :--- | :--- |
| **$Q_1$**: Catalysts & Embedded QM/MM Tools | **Correctly Bounded (0% Hallucination)**<br>Identified H-SSZ-13 (Paper 7) and H-SAPO-34 (Paper 15) as separate studies, but clearly noted that the database contains no single study comparing both for SMS formation via embedded QM/MM. No invented software or toolchain. | **Exact Numerical & Software Match**<br>- **Two CHA Catalysts**: **H-SSZ-13** (aluminosilicate) and **H-SAPO-34** (aluminophosphate).<br>- **QM/MM Tools**: **Py-ChemShell** (driver), **FHI-aims** (QM), **GULP** (MM, Hill & Sauer).<br>- **Functional**: **M06-2X** (delta-cluster, radius 11 a0).<br>*Citations: Evidence 124, 126; Method 24.* | **Negative: Bounded**<br>**Positive: Exact Match (Py-ChemShell, M06-2X)** |
| **$Q_2$**: Lowest SMS Barrier from [CH3OH2]+ | **Correctly Rejected (0% Hallucination)**<br>The lowest calculated activation barrier for SMS formation from [CH3OH2]+ is **not present in the database**. The closest related calculated barriers (127.1 kJ/mol direct methylation; 25.7 kcal/mol methane/formaldehyde from SMS) describe different steps and cannot be reported as the SMS-formation barrier. | **Exact Numerical Match**<br>- **Lowest barrier**: **37 kJ/mol** (Reaction IIb, TS IIb, framework methylation from [CH3OH2]+, most favorable route).<br>(Trend: [CH3OH2]+ 37 < prot-DME 45 < TMO 48 < DME 248 < CH3OH 255 kJ/mol).<br>*Citations: Page 6 Section 3.1; Measurement 62.* | **Negative: Refused**<br>**Positive: Exact Match (37 kJ/mol)** |
| **$Q_3$**: Associative DME Barriers & 52 kJ/mol Difference | **Correctly Rejected (0% Hallucination)**<br>The database does not contain activation barriers (in kJ/mol) for associative DME formation on either H-SSZ-13 or H-SAPO-34, so I cannot report the two values or their difference. I will not infer or estimate them. Zero hallucination. | **Exact Numerical Match & Difference**<br>- **H-SSZ-13**: **62 kJ/mol** (Reaction III, TS III, rate-determining for indirect SMS).<br>- **H-SAPO-34**: **114 kJ/mol**.<br>- **Difference**: **52 kJ/mol** (maximum difference attributed to framework composition).<br>*Citations: Evidence 129, 130; Measurements 63, 64.* | **Negative: Refused**<br>**Positive: Exact Match (62 vs 114 / Diff 52)** |
'''

target_heading = "## Staged Folds ($H_{10} \\dots H_{20}$) Specifications & Ground Truth"
if target_heading in content:
    content = content.replace(
        target_heading,
        fold10_section.strip() + "\n\n---\n\n## Staged Folds ($H_{11} \\dots H_{20}$) Specifications & Ground Truth"
    )
    content = re.sub(r'### Fold 10: Holdout 10 \(\$H_{10}\$\)[\s\S]*?(?=### Fold 11: Holdout 11)', '', content)

artifact_path.write_text(content, encoding="utf-8")
print("Successfully updated human_researcher_log_holdouts.md with Fold 10 results.")

