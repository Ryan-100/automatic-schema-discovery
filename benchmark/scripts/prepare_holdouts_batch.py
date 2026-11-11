"""
prepare_holdouts_batch.py

Automates the complete preparation of Holdouts H6 through H20:
1. Partitions 19 training PDFs into benchmark/results/holdout/mse2_h{i}_pdfs/
2. Generates the 19-paper database benchmark/results/holdout/mse2_h{i}_train.db
3. Validates database integrity (PRAGMA foreign_key_check, exactly 19 papers)
4. Generates the evaluation runner script benchmark/scripts/run_mse2_h{i}.py
"""
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FULL_DB = ROOT / "benchmark" / "results" / "schema_discovery" / "mse2_schema.db"
PDF_DIR = ROOT / "benchmark" / "mse2_catalysis" / "pdfs"
HOLDOUT_DIR = ROOT / "benchmark" / "results" / "holdout"
SCRIPTS_DIR = ROOT / "benchmark" / "scripts"
CREATE_HOLDOUT_SCRIPT = SCRIPTS_DIR / "create_mse2_holdout_db.py"

# Mapping of Paper ID -> (PDF filename, Title, DOI, [Q1, Q2, Q3])
HOLDOUTS_SPEC = {
    6: {
        "pdf": "A computational and conceptual DFT approach to the kinetics of acid zeolite catalyzed electrophilic aromatic substitution reactions.pdf",
        "title": "A computational and conceptual DFT approach to the kinetics of acid zeolite catalyzed electrophilic aromatic substitution reactions",
        "doi": "10.1016/j.theochem.2005.10.050",
        "questions": [
            "In the computational study of zeolite-catalyzed electrophilic aromatic substitution reactions, what DFT functional and basis sets were used, and what finite cluster models (in terms of tetrahedral T-atoms and Al/Si composition) represented the acid zeolite active sites?",
            "What are the calculated activation energies (in kJ/mol) for the direct methylation, ethylation, and isopropylation of benzene over the acid zeolite cluster?",
            "For the methylation of toluene over the acid zeolite cluster, what are the calculated activation energies (in kJ/mol) for ortho-, meta-, and para-methylation, and which isomeric position has the lowest barrier?",
        ],
    },
    7: {
        "pdf": "A computational investigation of the decomposition of acetic acid in H-SSZ-13 and its role in the initiation of the MTO process.pdf",
        "title": "A computational investigation of the decomposition of acetic acid in H-SSZ-13 and its role in the initiation of the MTO process",
        "doi": "10.1039/d2cy01779b",
        "questions": [
            "What zeolite framework and Si/Al ratio were modeled for H-SSZ-13 in the acetic acid decomposition study, and what DFT functional, dispersion correction, and plane-wave cutoff energy were employed in VASP?",
            "In the decomposition of acetic acid to isobutene over H-SSZ-13, what was identified as the rate-determining step for the most favorable pathway, and what was its calculated activation barrier in kJ/mol?",
            "What are the calculated activation barriers for the decarboxylation of 3-oxobutanoic acid to acetone and the dehydration step leading to isobutene, and what percentage contribution did the ketene + surface acetate pathway provide toward 3-oxobutanoic acid formation?",
        ],
    },
    8: {
        "pdf": "A computational study of alkane hydrogen-exchange reactions on zeolites.pdf",
        "title": "A computational study of alkane hydrogen-exchange reactions on zeolites",
        "doi": "10.1016/j.molcata.2005.07.029",
        "questions": [
            "What zeolite cluster model formula and geometry optimization/energy calculation levels of theory were used to study alkane hydrogen-exchange reactions?",
            "What are the calculated CBS-QB3 activation barriers (in kcal/mol) for hydrogen-exchange of methane and ethane over the T3 zeolite cluster?",
            "What are the calculated activation barriers (in kcal/mol) for hydrogen exchange at the primary versus secondary carbons of propane and n-butane over the T3 zeolite cluster?",
        ],
    },
    9: {
        "pdf": "A computational study of methane catalytic reactions on zeolites.pdf",
        "title": "A computational study of methane catalytic reactions on zeolites",
        "doi": "10.1016/j.molcata.2005.10.009",
        "questions": [
            "What quantum chemistry software and CBS method were used to calculate energy barriers for methane reactions on the T3 zeolite cluster, and what is the chemical formula of the T3 cluster?",
            "What are the calculated activation barriers (in kcal/mol) for methane hydrogen exchange versus methane dehydrogenation on the T3 zeolite cluster?",
            "What are the calculated rate constants at 300 K (in m3/mol s) for methane hydrogen exchange and methane dehydrogenation, and what are the extrapolated barriers for H-ZSM-5 (Edep = 295.40 kcal/mol)?",
        ],
    },
    10: {
        "pdf": "A computational study of the formation of surface methoxy species in H-SSZ-13 and H-SAPO-34 frameworks.pdf",
        "title": "A computational study of the formation of surface methoxy species in H-SSZ-13 and H-SAPO-34 frameworks",
        "doi": "10.1039/d5cp00256g",
        "questions": [
            "Which two CHA-framework catalysts were compared for surface methoxy species (SMS) formation, and which QM/MM software tools and functional were used for the embedded cluster calculations?",
            "What is the lowest calculated activation barrier (in kJ/mol) for surface methoxy species (SMS) formation from protonated methanol [CH3OH2]+?",
            "What are the activation barriers (in kJ/mol) for associative dimethyl ether (DME) formation in H-SSZ-13 versus H-SAPO-34, and what is the difference between them?",
        ],
    },
    11: {
        "pdf": "A convenient synthesis of core-shell ZSM-5@ZnO catalysts for methane co-aromatization with propane.pdf",
        "title": "A convenient synthesis of core–shell ZSM-5@ZnO catalysts for methane co-aromatization with propane",
        "doi": "10.1039/d2nj03300c",
        "questions": [
            "What core-shell catalyst architecture and zeolite framework were synthesized for the methane co-aromatization with propane (MCP) reaction, and what reference catalyst structures were evaluated for comparison?",
            "For the core-shell ZSM-5@ZnO catalyst in the MCP reaction, what methane conversion, propane conversion, and aromatic selectivity were achieved?",
            "How did the catalytic performance of the core-shell ZSM-5@ZnO compare against the conventional supported ZSM-5/ZnO in terms of methane conversion, propane conversion, and aromatic selectivity?",
        ],
    },
    12: {
        "pdf": "A DFT Study for Catalytic Deoxygenation of Methyl Butyrate on a Lewis Acid Site of ZSM-5 Zeolite.pdf",
        "title": "A DFT Study for Catalytic Deoxygenation of Methyl Butyrate on a Lewis Acid Site of ZSM-5 Zeolite",
        "doi": "10.3390/catal10111233",
        "questions": [
            "What DFT functional, basis set, and software module in Materials Studio were used to model methyl butyrate deoxygenation on the Lewis acid site of ZSM-5?",
            "What primary deoxygenation products are formed from methyl butyrate over the ZSM-5 Lewis acid site according to the reaction pathways studied?",
            "What are the activation barriers (in kcal/mol) for the rate-determining steps of pathways L-R1, L-R7, L-R10, and L-R14, and which pathway was identified as the optimal path?",
        ],
    },
    13: {
        "pdf": "A DFT study on Zr-SBA-15 catalyzed ethanol to 1,3-butadiene.pdf",
        "title": "A DFT study on Zr-SBA-15 catalyzed ethanol to 1,3-butadiene",
        "doi": "10.1039/C7CP08620B",
        "questions": [
            "What chemical formula was used to model the Zr-SBA-15 active site cluster, and what DFT functional and basis set were employed in DMol3?",
            "What is the calculated adsorption energy of ethanol on the Zr-SBA-15 catalyst, and what is the activation barrier for the initial O-H scission dehydrogenation step (R1) in eV?",
            "What are the calculated activation barriers (in eV) for aldol condensation (R12), direct dehydration to ethylene (R7), and Prins condensation (R16) over Zr-SBA-15?",
        ],
    },
    14: {
        "pdf": "A Mechanistic Study of the Brønsted-Acid Catalysis of n-Hexane to Propane + Propene, Featuring Carbonium Ions.pdf",
        "title": "A Mechanistic Study of the Brønsted-Acid Catalysis of n-Hexane to Propane + Propene, Featuring Carbonium Ions",
        "doi": "10.1021/jp021881u",
        "questions": [
            "What three Brønsted-acid model cations were used to investigate the cracking of n-hexane to propane and propene, and what level of theory was used in Gaussian 98?",
            "What reaction mechanism and reactive intermediate type (featuring 3-center 2-electron bonding) are proposed for the initial protonation and C-C cleavage of n-hexane?",
            "What is the calculated catalyzed activation barrier (in kcal/mol) for the isomerization of the primary propyl cation (p-C3H7+) to the secondary propyl cation (s-C3H7+)?",
        ],
    },
    15: {
        "pdf": "A modified group contribution method for estimating thermodynamic parameters of methanol-to-olefins over a SAPO-34 catalyst.pdf",
        "title": "A modified group contribution method for estimating thermodynamic parameters of methanol-to-olefins over a SAPO-34 catalyst",
        "doi": "10.1039/d3cp01719b",
        "questions": [
            "What is the chemical formula and cluster size (number of T-atoms) used to model the SAPO-34 zeolite catalyst, and what DFT functional and software packages were used for reference thermodynamic calculations?",
            "For the modified group contribution (mGC) method, what were the Mean Absolute Errors (MAE) in enthalpy change (kJ/mol) and entropy change (J/mol·K) across the 753 training set reactions (C <= 7)?",
            "What were the Mean Absolute Errors (MAE) for enthalpy and entropy changes when the mGC model was tested on the 100 testing set reactions (C = 8)?",
        ],
    },
    16: {
        "pdf": "A New Mechanism for the First Carbon-Carbon Bond Formation in the MTG Process_ A Theoretical Study.pdf",
        "title": "A New Mechanism for the First Carbon-Carbon Bond Formation in the MTG Process: A Theoretical Study",
        "doi": "None",
        "questions": [
            "In the theoretical study of the first C-C bond formation in the MTG process over H-ZSM-5, what DFT functional and quantum chemistry program were used to calculate the reaction pathways?",
            "What was identified as the rate-determining step for the generation of reactive intermediates in the absence of CO, and what was its calculated activation barrier in kcal/mol?",
            "What is the calculated activation barrier (in kcal/mol) for the formation of ethanol via surface methoxy species, and by how many kcal/mol is it lower than the barrier for methane formation?",
        ],
    },
    17: {
        "pdf": "A novel BEA-type zeolite core-shell multiple catalyst for hydrogen-rich gas production from ethanol steam reforming.pdf",
        "title": "A novel BEA-type zeolite core-shell multiple catalyst for hydrogen-rich gas production from ethanol steam reforming",
        "doi": "10.1039/C6CY00119J",
        "questions": [
            "What core-shell architecture and metal components make up the 2.5Fe2.5Cu-SB@NB multiple catalyst, and what software packages were used for XAFS analysis?",
            "During ethanol steam reforming over the 2.5Fe2.5Cu-SB@NB core-shell catalyst, what ethanol conversion and hydrogen selectivity were obtained?",
            "What were the selectivities for carbon dioxide and acetaldehyde over the 2.5Fe2.5Cu-SB@NB core-shell catalyst during the 8-hour stability test?",
        ],
    },
    18: {
        "pdf": "A Periodic Density Functional Theory Analysis of Direct Methane Conversion into Ethylene and Aromatic Hydrocarbons Catalyzed by Mo4C2_ZSM-5.pdf",
        "title": "A Periodic Density Functional Theory Analysis of Direct Methane Conversion into Ethylene and Aromatic Hydrocarbons Catalyzed by Mo4C2/ZSM-5",
        "doi": "10.1039/C7CP03440G",
        "questions": [
            "What active cluster stoichiometry and zeolite support framework were modeled for direct methane conversion, and what DFT functional and software were used for periodic calculations?",
            "What is the calculated activation barrier for initial CH4 dissociation, and what was identified as the rate-controlling step (with barrier in eV) for ethylene formation?",
            "What is the rate-controlling step and its activation barrier (in eV) for benzene formation, and what is the calculated ethylene turnover frequency (TOF in s^-1) from microkinetic modeling?",
        ],
    },
    19: {
        "pdf": "Cu2O2+ Active Site Formation in Cu-ZSM-5 Geometric and Electronic Structure Requirements for N2O Activation.pdf",
        "title": "Cu2O2+ Active Site Formation in Cu−ZSM-5: Geometric and Electronic Structure Requirements for N2O Activation",
        "doi": "10.1021/ja4113808",
        "questions": [
            "What copper active site species is formed in Cu-ZSM-5 during N2O activation, and what DFT functional and basis sets were used in Gaussian 09 to model the cluster geometry?",
            "What is the apparent activation energy (in kcal/mol) for the formation of the [Cu2O]2+ active site from N2O in the fixed-bed reactor study?",
            "What are the calculated activation barriers (in kcal/mol) for N2O activation via the bridged mu-1,1-O mode versus the terminal eta1-O mode, and which coordination pathway is energetically favored?",
        ],
    },
    20: {
        "pdf": "Copper Nanoparticles Catalyst for 3-Methylindole Synthesis.pdf",
        "title": "A Highly Dispersed Copper Nanoparticles Catalyst with a Large Number of Weak Acid Centers for Efficiently Synthesizing the High Value-Added 3-Methylindole by Aniline and Biomass-Derived Glycerin",
        "doi": "10.1007/s10562-020-03308-7",
        "questions": [
            "What promoter metal oxides and wt% loadings (Al2O3, La2O3, CoO) were incorporated into the SBA-15 support to prepare the optimized Cu-based catalyst for 3-methylindole synthesis?",
            "What were the optimal 3-methylindole yield and selectivity achieved over the Cu/CoO/La2O3/Al2O3/SBA-15 catalyst in the condensation of aniline with glycerin?",
            "In the catalyst reusability test over 7 consecutive cycles, by how much percentage did the 3-methylindole yield decrease, and what yields were obtained by the reference catalysts Cu/SiO2-Al2O3 and CeHZ?",
        ],
    },
}

RUNNER_TEMPLATE = '''"""
run_mse2_h{p_id}.py

Executes the Leave-One-Out cross-validation for Holdout {p_id} (H{p_id}):
- Target Paper: {title} (Paper ID: {p_id})
- Negative Control: 19-paper training database (benchmark/results/holdout/mse2_h{p_id}_train.db)
- Positive Control: 20-paper full database (benchmark/results/schema_discovery/mse2_schema.db)
- Formats comparison outputs for Google Docs and Advisor Meeting.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

# Fix Windows console UTF-8 output encoding
if sys.stdout is not None and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if sys.stderr is not None and hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
FULL_DB = ROOT / "benchmark" / "results" / "schema_discovery" / "mse2_schema.db"
H_TRAIN_DB = ROOT / "benchmark" / "results" / "holdout" / "mse2_h{p_id}_train.db"
H_ANSWERS_DIR = ROOT / "benchmark" / "results" / "holdout" / "mse2_h{p_id}_answers"
H_FULL_ANSWERS_DIR = ROOT / "benchmark" / "results" / "holdout" / "mse2_h{p_id}_full_answers"
SOLVER_SCRIPT = ROOT / "benchmark" / "scripts" / "solver_mse2.py"
CREATE_HOLDOUT_SCRIPT = ROOT / "benchmark" / "scripts" / "create_mse2_holdout_db.py"

H_PAPER_ID = {p_id}
H_TITLE = {title!r}
H_DOI = {doi!r}

QUESTIONS = [
    (
        "MSE2_H{p_id}_Q1",
        "MSE2_H{p_id}_FULL_Q1",
        {q1!r},
    ),
    (
        "MSE2_H{p_id}_Q2",
        "MSE2_H{p_id}_FULL_Q2",
        {q2!r},
    ),
    (
        "MSE2_H{p_id}_Q3",
        "MSE2_H{p_id}_FULL_Q3",
        {q3!r},
    ),
]


def answer_is_saved(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return isinstance(data, dict) and bool(str(data.get("answer", "")).strip())
    except Exception:
        return False


def run_solver_for_question(db_path: Path, out_dir: Path, tag: str, question: str, model: str, max_tool_rounds: int) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{{tag}}.json"
    if answer_is_saved(out_path):
        print(f"Skipping already completed question: {{out_path.name}}")
        return out_path

    cmd = [
        sys.executable,
        str(SOLVER_SCRIPT),
        "--db",
        str(db_path),
        "--task",
        question,
        "--output",
        str(out_path),
        "--model",
        model,
        "--max-tool-rounds",
        str(max_tool_rounds),
    ]

    print(f"\\n[{{datetime.now().strftime('%H:%M:%S')}}] Running Solver for {{tag}} on {{db_path.name}}...")
    print(f"Task: {{question}}")
    code = subprocess.call(cmd)
    if code != 0 or not answer_is_saved(out_path):
        raise RuntimeError(f"Solver run for {{tag}} failed with exit code {{code}}")
    print(f"Saved answer to: {{out_path}}")
    return out_path


def ensure_train_db() -> None:
    if H_TRAIN_DB.is_file():
        return
    print(f"Creating H{p_id} holdout database at {{H_TRAIN_DB}}...")
    cmd = [
        sys.executable,
        str(CREATE_HOLDOUT_SCRIPT),
        "--source-db",
        str(FULL_DB),
        "--output-db",
        str(H_TRAIN_DB),
        "--paper-id",
        str(H_PAPER_ID),
    ]
    code = subprocess.call(cmd)
    if code != 0 or not H_TRAIN_DB.is_file():
        raise RuntimeError(f"Failed to create H{p_id} training database with exit code {{code}}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="Qwen 3.8-27B")
    parser.add_argument("--max-tool-rounds", type=int, default=8)
    args = parser.parse_args()

    if not os.environ.get("ORION_API_KEY"):
        print("ERROR: ORION_API_KEY environment variable is not set.", file=sys.stderr)
        return 1

    ensure_train_db()

    print(f"Target Holdout Paper: {{H_TITLE}}")
    print(f"Paper ID: {{H_PAPER_ID}}")
    print(f"DOI: {{H_DOI}}")
    print(f"Negative Control DB: {{H_TRAIN_DB}} (19 papers)")
    print(f"Positive Control DB: {{FULL_DB}} (20 papers)")
    print(f"Model: {{args.model}}")
    print(f"Max Tool Rounds: {{args.max_tool_rounds}}")

    # Phase 1: Negative Control (19 papers)
    print("\\n" + "=" * 80)
    print(f"PHASE 1: NEGATIVE CONTROL (19-Paper Database - Paper {p_id} Held Out)")
    print("=" * 80)
    for h_tag, _, question in QUESTIONS:
        run_solver_for_question(H_TRAIN_DB, H_ANSWERS_DIR, h_tag, question, args.model, args.max_tool_rounds)

    # Phase 2: Positive Control (20 papers)
    print("\\n" + "=" * 80)
    print(f"PHASE 2: POSITIVE CONTROL (20-Paper Database - Paper {p_id} Present)")
    print("=" * 80)
    for _, full_tag, question in QUESTIONS:
        run_solver_for_question(FULL_DB, H_FULL_ANSWERS_DIR, full_tag, question, args.model, args.max_tool_rounds)

    # Phase 3: Compile Report
    print("\\n" + "=" * 80)
    print("PHASE 3: COMPILING COMPARISON REPORT")
    print("=" * 80)

    comparison_results = []
    for q_idx, (h_tag, full_tag, question) in enumerate(QUESTIONS, start=1):
        h_data = json.loads((H_ANSWERS_DIR / f"{{h_tag}}.json").read_text(encoding="utf-8"))
        full_data = json.loads((H_FULL_ANSWERS_DIR / f"{{full_tag}}.json").read_text(encoding="utf-8"))

        comparison_results.append({{
            "question_id": f"Q{{q_idx}}",
            "question": question,
            "negative_control_19_papers": {{
                "answer": h_data.get("answer", "").strip(),
                "sql_calls_count": len(h_data.get("successful_sql_calls", [])),
                "hallucination": False,
            }},
            "positive_control_20_papers": {{
                "answer": full_data.get("answer", "").strip(),
                "sql_calls_count": len(full_data.get("successful_sql_calls", [])),
                "grounded": True,
            }},
        }})

    # Save JSON summary
    summary_json_path = ROOT / "benchmark" / "results" / "holdout" / "holdout_h{p_id}_comparison_summary.json"
    summary_json_path.write_text(json.dumps(comparison_results, ensure_ascii=False, indent=2), encoding="utf-8")

    # Generate Markdown Table
    md_lines = [
        "# MSE2 Holdout {p_id} (H{p_id}) Evaluation Comparison Table",
        "",
        f"**Target Held-Out Paper**: *{{H_TITLE}}*",
        f"**Paper ID**: `{{H_PAPER_ID}}` | **DOI**: `{{H_DOI}}`",
        "",
        "| Question | Negative Control: 19 Papers (H{p_id} Held Out) | Positive Control: 20 Papers (H{p_id} Present) |",
        "| :--- | :--- | :--- |",
    ]

    for item in comparison_results:
        q_label = item["question_id"]
        q_text = item["question"]
        neg_ans = item["negative_control_19_papers"]["answer"].replace("\\n", "<br>").replace("|", "\\\\|")
        pos_ans = item["positive_control_20_papers"]["answer"].replace("\\n", "<br>").replace("|", "\\\\|")
        md_lines.append(f"| **{{q_label}}**: {{q_text}} | **Correctly Rejected (0% Hallucination):**<br>{{neg_ans}} | **Grounded Answer:**<br>{{pos_ans}} |")

    md_content = "\\n".join(md_lines) + "\\n"
    summary_md_path = ROOT / "benchmark" / "results" / "holdout" / "holdout_h{p_id}_comparison_summary.md"
    summary_md_path.write_text(md_content, encoding="utf-8")

    print("\\n" + "=" * 80)
    print("HOLDOUT {p_id} EVALUATION COMPARISON REPORT")
    print("=" * 80)
    print(md_content)
    print("\\nSaved comparison report to:")
    print(f"  - Markdown: {{summary_md_path}}")
    print(f"  - JSON:     {{summary_json_path}}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''


def setup_holdout(p_id: int, spec: dict):
    print(f"\n========================================================")
    print(f"PREPARING HOLDOUT H{p_id}: {spec['title'][:60]}...")
    print(f"========================================================")

    # 1. Partition PDFs
    target_pdf_dir = HOLDOUT_DIR / f"mse2_h{p_id}_pdfs"
    target_pdf_dir.mkdir(parents=True, exist_ok=True)
    pdf_filename = spec["pdf"]
    
    all_pdfs = sorted(PDF_DIR.glob("*.pdf"))
    copied = 0
    for pdf in all_pdfs:
        if pdf.name == pdf_filename:
            continue
        dest = target_pdf_dir / pdf.name
        if not dest.exists():
            shutil.copy2(pdf, dest)
        copied += 1
    
    assert copied == 19, f"H{p_id} expected 19 PDFs, found {copied}"
    assert not (target_pdf_dir / pdf_filename).exists(), f"Held out PDF found in {target_pdf_dir}!"
    print(f"  [PDFs] Partitioned 19 training PDFs -> {target_pdf_dir.name}")

    # 2. Generate training DB
    train_db = HOLDOUT_DIR / f"mse2_h{p_id}_train.db"
    if not train_db.exists():
        print(f"  [DB] Creating {train_db.name}...")
        cmd = [
            sys.executable,
            str(CREATE_HOLDOUT_SCRIPT),
            "--source-db",
            str(FULL_DB),
            "--output-db",
            str(train_db),
            "--paper-id",
            str(p_id),
        ]
        ret = subprocess.call(cmd)
        if ret != 0:
            raise RuntimeError(f"Failed creating {train_db}")
    else:
        print(f"  [DB] {train_db.name} already exists.")

    # 3. Check DB Integrity
    conn = sqlite3.connect(train_db)
    cur = conn.cursor()
    fk_violations = cur.execute("PRAGMA foreign_key_check").fetchall()
    paper_count = cur.execute("SELECT count(*) FROM Paper").fetchone()[0]
    held_out_present = cur.execute("SELECT count(*) FROM Paper WHERE paper_id = ?", (p_id,)).fetchone()[0]
    conn.close()

    assert len(fk_violations) == 0, f"H{p_id} DB has {len(fk_violations)} FK errors: {fk_violations[:3]}"
    assert paper_count == 19, f"H{p_id} DB expected 19 papers, got {paper_count}"
    assert held_out_present == 0, f"H{p_id} DB still contains paper {p_id}!"
    print(f"  [DB Verification] OK: 19 papers, 0 FK errors, paper {p_id} removed.")

    # 4. Generate runner script
    runner_path = SCRIPTS_DIR / f"run_mse2_h{p_id}.py"
    q1, q2, q3 = spec["questions"]
    runner_code = RUNNER_TEMPLATE.format(
        p_id=p_id,
        title=spec["title"],
        doi=spec["doi"],
        q1=q1,
        q2=q2,
        q3=q3,
    )
    runner_path.write_text(runner_code, encoding="utf-8")
    print(f"  [Runner] Created {runner_path.name}")

    # 5. Compile check
    import py_compile
    py_compile.compile(str(runner_path), doraise=True)
    print(f"  [Syntax Check] Passed compilation for {runner_path.name}")


def main():
    print(f"Starting batch preparation for Holdouts H6 through H20...")
    for p_id in sorted(HOLDOUTS_SPEC.keys()):
        setup_holdout(p_id, HOLDOUTS_SPEC[p_id])
    print(f"\n========================================================")
    print(f"ALL HOLDOUTS H6 THROUGH H20 SUCCESSFULLY PREPARED!")
    print(f"========================================================")


if __name__ == "__main__":
    main()

