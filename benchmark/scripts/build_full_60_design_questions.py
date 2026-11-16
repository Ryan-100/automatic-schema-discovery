"""
build_full_60_design_questions.py

Generates the complete 60 Expert-Formulated Catalyst Design Questions for MSE2.
Format: 20 Papers x 3 Distinct Design Axes = 60 Questions.

Scientific Axes:
- Axis 1: Catalyst Synthesis & Active Site Architecture Design
- Axis 2: Process Parameter & Performance/Selectivity Optimization
- Axis 3: Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering
"""

import json
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "benchmark" / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
OUT_PATH = DATA_DIR / "mse2_design_questions.json"

HOLDOUT_PATH = ROOT / "benchmark" / "results" / "holdout" / "all_20_folds_unified.json"
folds_data = json.loads(HOLDOUT_PATH.read_text(encoding="utf-8"))
folds_by_id = {f["fold_id"]: f for f in folds_data}

# Define the 60 questions: 3 per paper across all 20 papers
RAW_SPECS = [
    # Paper 01
    {
        "paper_id": 1,
        "question_num": 1,
        "axis": "Catalyst Synthesis & Active Site Architecture Design",
        "design_question": "How should large-pore zeolite topology (FAU vs. BEA vs. MOR) and lanthanum (La3+) ion-exchange modification be designed to optimize transition-state shape selectivity for 1,2,4-trimethylbenzene disproportionation into tetramethylbenzenes while suppressing bulky diphenylmethane intermediate deactivation?",
        "target_reaction": "1,2,4-Trimethylbenzene Disproportionation",
        "catalytic_system": "LaNa-Y, LaNa-beta, LaNa-MOR",
        "framework_type": "FAU / BEA / MOR (Large-Pore Zeolites)",
        "key_design_parameters": [
            "12-ring pore window diameter and supercage dimensions",
            "Lanthanum (La3+) cation exchange degree and Brønsted acid site distribution",
            "Operating temperature (300 °C / 573 K), 1 atm, WHSV 2.5 h-1"
        ],
        "target_performance_metrics": {
            "conversion": "24.7% over LaNa-Y",
            "tetramethylbenzene_yield": "10.7%",
            "intermediate_control": "Suppression of sterically constrained 5mDPM and 6mDPM isomers in MOR"
        }
    },
    {
        "paper_id": 1,
        "question_num": 2,
        "axis": "Process Parameter & Performance/Selectivity Optimization",
        "design_question": "Under what operating temperature (403 K vs. 573 K) and time-on-stream conditions should large-pore zeolites (LaNa-Y, LaNa-beta, LaNa-MOR) be deployed to regulate the isomer distribution of pentamethylated diphenylmethane (5mDPM) intermediates and avoid severe pore mouth blockages?",
        "target_reaction": "1,2,4-Trimethylbenzene Disproportionation",
        "catalytic_system": "LaNa-Y, LaNa-beta, LaNa-MOR",
        "framework_type": "FAU / BEA / MOR (Large-Pore Zeolites)",
        "key_design_parameters": [
            "Reaction temperature (403 K low-temperature probing vs 573 K steady-state)",
            "10-hour on-stream monitoring of intermediate isomer distribution",
            "Pore accessibility for 7 distinct 5mDPM isomers"
        ],
        "target_performance_metrics": {
            "isomer_distribution": "7 5mDPM isomers detected in LaNa-Y vs fewer constrained isomers in MOR",
            "conversion_maintenance": "Sustained conversion over 10 h on stream"
        }
    },
    {
        "paper_id": 1,
        "question_num": 3,
        "axis": "Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering",
        "design_question": "How can the local Brønsted acid proton coordination in large-pore faujasite (H-Y zeolite) be engineered to lower the 184 kJ/mol hydride abstraction barrier (TS1), which acts as the rate-determining step for bimolecular disproportionation?",
        "target_reaction": "1,2,4-Trimethylbenzene Disproportionation",
        "catalytic_system": "84T H-Y Zeolite Cluster Model",
        "framework_type": "FAU Zeolite Supercage",
        "key_design_parameters": [
            "Brønsted acid site proton donor strength and Si-O(H)-Al bond angles",
            "Electrostatic transition-state stabilization within the faujasite supercage",
            "DFT B3LYP/6-31G(d,p) level of theory transition-state modeling"
        ],
        "target_performance_metrics": {
            "rate_determining_barrier": "Hydride abstraction (TS1) barrier = 184 kJ/mol",
            "coking_activation_barrier": "Elevating the barrier for secondary condensation into inactive multi-ring aromatics"
        }
    },

    # Paper 02
    {
        "paper_id": 2,
        "question_num": 1,
        "axis": "Catalyst Synthesis & Active Site Architecture Design",
        "design_question": "How should the platinum loading (0.7 wt%) and mesoporous beta-zeolite proportion (20 wt% beta in Al2O3) be balanced to create an optimal bifunctional catalyst providing metallic hydrogenation centers and moderate acid cracking sites for FAMEs conversion?",
        "target_reaction": "Hydrodeoxygenation (HDO) of Fatty Acid Methyl Esters to Diesel Alkanes",
        "catalytic_system": "0.7 wt% Pt / beta(20%)-Al2O3",
        "framework_type": "BEA Zeolite / Mesoporous Alumina Support",
        "key_design_parameters": [
            "Pt noble metal loading (0.7 wt% optimized across 0.3-1.0 wt%)",
            "Zeolite proportion (20 wt% beta in alumina support)",
            "Dispersion of Pt nanoparticles on combined support"
        ],
        "target_performance_metrics": {
            "FAMEs_conversion": ">99% conversion",
            "active_phase_dispersion": "High metallic Pt dispersion without sintering"
        }
    },
    {
        "paper_id": 2,
        "question_num": 2,
        "axis": "Process Parameter & Performance/Selectivity Optimization",
        "design_question": "Under what operating temperature (623 K) and H2 pressure (2 MPa) should a fixed-bed reactor over Pt/beta(20%)-Al2O3 be operated to maximize the yield of diesel-range (C15-C18) linear alkanes while keeping light hydrocarbon cracking below 5%?",
        "target_reaction": "Hydrodeoxygenation (HDO) of Fatty Acid Methyl Esters to Diesel Alkanes",
        "catalytic_system": "0.7 wt% Pt / beta(20%)-Al2O3",
        "framework_type": "BEA Zeolite / Mesoporous Alumina Support",
        "key_design_parameters": [
            "Reaction temperature: 623 K (350 °C)",
            "System H2 pressure: 2.0 MPa",
            "Liquid Hourly Space Velocity (LHSV): 2.0 h-1"
        ],
        "target_performance_metrics": {
            "FAMEs_conversion": ">98.5%",
            "diesel_range_alkane_yield": ">85% C15-C18 paraffins",
            "cracking_byproducts": "<5% C1-C6 gases"
        }
    },
    {
        "paper_id": 2,
        "question_num": 3,
        "axis": "Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering",
        "design_question": "What structural and surface chemical features in 0.7 wt% Pt/beta(20%)-Al2O3 prevent active site fouling and sustain >98% FAMEs conversion and stable alkane yield across 160 hours of continuous on-stream operation?",
        "target_reaction": "Hydrodeoxygenation (HDO) of Fatty Acid Methyl Esters to Diesel Alkanes",
        "catalytic_system": "0.7 wt% Pt / beta(20%)-Al2O3",
        "framework_type": "BEA Zeolite / Mesoporous Alumina Support",
        "key_design_parameters": [
            "Moderate acid strength preventing severe oligomerization/coking",
            "Continuous hydrogenolysis and deoxygenation pathways (decarboxylation vs decarbonylation)",
            "160-hour continuous fixed-bed on-stream test"
        ],
        "target_performance_metrics": {
            "time_on_stream": "160 hours continuous run",
            "conversion_loss": "<2% conversion loss over 160 h",
            "coke_accumulation": "Low carbon laydown without pore plugging"
        }
    },

    # Paper 03
    {
        "paper_id": 3,
        "question_num": 1,
        "axis": "Catalyst Synthesis & Active Site Architecture Design",
        "design_question": "How should gallium species (Ga3+ and [GaO]+) be incorporated into H-ZSM-5 (Si/Al=35) via nitrate impregnation to maximize active Ga-Lewis acid sites and promote in situ propane dehydrogenation?",
        "target_reaction": "Benzene Alkylation with Propane via In Situ Dehydrogenation",
        "catalytic_system": "Ga-modified H-ZSM-5 (Si/Al = 35)",
        "framework_type": "MFI Zeolite Framework",
        "key_design_parameters": [
            "Gallium loading: 1.0 - 3.0 wt% Ga",
            "Zeolite framework Si/Al ratio = 35",
            "Gallium nitrate precursor impregnation and calcination protocol"
        ],
        "target_performance_metrics": {
            "Ga_speciation": "High proportion of framework-associated [GaO]+ Lewis acid species",
            "Brønsted_acid_retention": "Sufficient residual proton density for aromatic alkylation"
        }
    },
    {
        "paper_id": 3,
        "question_num": 2,
        "axis": "Process Parameter & Performance/Selectivity Optimization",
        "design_question": "How can reaction temperature (573 K) and reactant contact time be engineered over Ga/H-ZSM-5 to minimize the initial propane activation induction delay and prevent unwanted aromatics polyalkylation?",
        "target_reaction": "Benzene Alkylation with Propane via In Situ Dehydrogenation",
        "catalytic_system": "Ga-modified H-ZSM-5 (Si/Al = 35)",
        "framework_type": "MFI Zeolite Framework",
        "key_design_parameters": [
            "Reaction temperature: 573 K (300 °C)",
            "Benzene to propane molar ratio to suppress secondary alkylation",
            "In situ 13C MAS NMR monitoring of induction period"
        ],
        "target_performance_metrics": {
            "induction_period": "Shortened induction period before onset of rapid propane conversion",
            "primary_products": "Selective formation of toluene and ethylbenzene/cumene intermediates"
        }
    },
    {
        "paper_id": 3,
        "question_num": 3,
        "axis": "Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering",
        "design_question": "What bifunctional mechanism couples Ga-promoted propane dehydrogenation with framework Brønsted acid carbenium-ion pathways to favor monoalkylated aromatics while preventing cracking to methane and ethane?",
        "target_reaction": "Benzene Alkylation with Propane via In Situ Dehydrogenation",
        "catalytic_system": "Ga-modified H-ZSM-5 (Si/Al = 35)",
        "framework_type": "MFI Zeolite Framework",
        "key_design_parameters": [
            "Synergistic hydride abstraction by Ga sites and proton donation by Brønsted sites",
            "Surface propyl carbenium ion lifetime control",
            "Suppression of cracking byproducts (CH4, C2H6)"
        ],
        "target_performance_metrics": {
            "alkylation_selectivity": ">80% selectivity to monoalkylated aromatics",
            "cracking_byproduct_ratio": "Minimal cracking to light C1-C2 alkanes"
        }
    },

    # Paper 04
    {
        "paper_id": 4,
        "question_num": 1,
        "axis": "Catalyst Synthesis & Active Site Architecture Design",
        "design_question": "How should the framework Si/Al ratio (35 vs. 480) of H-ZSM-5 be tuned to control isolated Brønsted acid proton density, steering initial propane activation between monomolecular protolytic cracking and dehydrogenation?",
        "target_reaction": "Monomolecular Propane Activation",
        "catalytic_system": "H-ZSM-5 (Si/Al = 35 and 480)",
        "framework_type": "MFI Zeolite Framework",
        "key_design_parameters": [
            "Si/Al framework ratio: 35 (high acid density) vs 480 (isolated acid sites)",
            "Brønsted acid site isolation to prevent bimolecular hydride transfer",
            "13C chemical shift tracking (new methyl resonance upon label scrambling)"
        ],
        "target_performance_metrics": {
            "monomolecular_selectivity": "Predominance of monomolecular cracking/dehydrogenation over oligomerization",
            "label_scrambling_rate": "Controlled 13C exchange rate without coke induction"
        }
    },
    {
        "paper_id": 4,
        "question_num": 2,
        "axis": "Process Parameter & Performance/Selectivity Optimization",
        "design_question": "How can the addition of weak basic modifier co-feeds (carbon monoxide, CO, or water, H2O) be utilized to modulate Brønsted acid proton donor strength and test active site nuclearity at 573 K?",
        "target_reaction": "Monomolecular Propane Activation",
        "catalytic_system": "H-ZSM-5 (Si/Al = 35)",
        "framework_type": "MFI Zeolite Framework",
        "key_design_parameters": [
            "Co-feed of trace CO or H2O weak bases",
            "Temperature: 573 K",
            "Quantitative measurement of 13C scrambling rate attenuation"
        ],
        "target_performance_metrics": {
            "site_titration": "Quantitative attenuation of initial scrambling proving single-proton catalysis",
            "suppression_of_side_reactions": "Prevention of runaway oligomerization"
        }
    },
    {
        "paper_id": 4,
        "question_num": 3,
        "axis": "Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering",
        "design_question": "How can low reactant loading and short contact times be designed on H-ZSM-5 to preserve a monofunctional protolytic activation regime and suppress secondary bimolecular hydride-transfer cascades that generate polyaromatic coke?",
        "target_reaction": "Monomolecular Propane Activation",
        "catalytic_system": "H-ZSM-5 (Si/Al = 35)",
        "framework_type": "MFI Zeolite Framework",
        "key_design_parameters": [
            "Monofunctional protolytic pathway via [C3H9]+ carbonium ion transition state",
            "Methane and ethene formation vs propene and H2 formation",
            "Minimizing reactant loading to delay aromatic coke induction"
        ],
        "target_performance_metrics": {
            "primary_hydrocarbon_fraction": "Ethene and methane as exclusive primary cracking products",
            "coke_precursor_induction": "Extended induction period before aromatic coke formation"
        }
    },

    # Paper 05
    {
        "paper_id": 5,
        "question_num": 1,
        "axis": "Catalyst Synthesis & Active Site Architecture Design",
        "design_question": "How should molybdenum loading (6 wt%) and HMCM-49 zeolite topology (MWW framework, SiO2/Al2O3=30) be designed to ensure stable dispersion of Mo2C active clusters within 10-ring sinusoidal channels?",
        "target_reaction": "Methane Dehydroaromatization (MDA) to Benzene",
        "catalytic_system": "6 wt% Mo / HMCM-49",
        "framework_type": "MWW Zeolite Framework (HMCM-49)",
        "key_design_parameters": [
            "Mo loading: 6 wt% Mo via ammonium heptamolybdate impregnation",
            "Support: HMCM-49 (SiO2/Al2O3 = 30) with MWW 10-ring sinusoidal channels",
            "Mo dispersion and anchoring at zeolite framework Al sites"
        ],
        "target_performance_metrics": {
            "Mo_carbidization": "Complete carburization into sub-nanometer Mo2C active clusters",
            "dispersion": "Zero sintering into inactive bulk molybdenum oxide/carbide"
        }
    },
    {
        "paper_id": 5,
        "question_num": 2,
        "axis": "Process Parameter & Performance/Selectivity Optimization",
        "design_question": "How should reaction temperature (700 °C), methane GHSV (1500 mL/(g·h)), and 13CO co-feed fraction be tuned to achieve >10% methane conversion and >70% aromatics yield at the end of the induction period?",
        "target_reaction": "Methane Dehydroaromatization (MDA) to Benzene",
        "catalytic_system": "6 wt% Mo / HMCM-49 with CO Co-Feed",
        "framework_type": "MWW Zeolite Framework (HMCM-49)",
        "key_design_parameters": [
            "Reaction temperature: 700 °C (973 K)",
            "Methane GHSV: 1500 mL/(g·h), 1 atm",
            "Co-feed of 0.5-2.0 vol% 13CO"
        ],
        "target_performance_metrics": {
            "methane_conversion": ">10% approaching thermodynamic ceiling",
            "aromatics_yield": ">70% benzene selectivity in hydrocarbon fraction",
            "induction_time": "2.5-hour controlled carbidization induction"
        }
    },
    {
        "paper_id": 5,
        "question_num": 3,
        "axis": "Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering",
        "design_question": "How does isotopic 13CO participation in the surface active carbidic carbon pool suppress graphitic polyaromatic coking and double catalyst time-on-stream during non-oxidative methane aromatization?",
        "target_reaction": "Methane Dehydroaromatization (MDA) to Benzene",
        "catalytic_system": "6 wt% Mo / HMCM-49 with 13CO Co-Feed",
        "framework_type": "MWW Zeolite Framework (HMCM-49)",
        "key_design_parameters": [
            "Continuous regeneration of Mo-C active sites by CO dissociation",
            "Removal of inert graphitic coke precursors via CO/CO2 water-gas or Boudouard balance",
            "Isotopic 13C incorporation into benzene rings"
        ],
        "target_performance_metrics": {
            "catalyst_lifetime": "2-3x extension in time-on-stream without deactivation",
            "coking_suppression": "Substantial decrease in hard polyaromatic coke deposition"
        }
    },

    # Paper 06
    {
        "paper_id": 6,
        "question_num": 1,
        "axis": "Catalyst Synthesis & Active Site Architecture Design",
        "design_question": "How do local framework geometries and T-O-T angles in 3T and 4T zeolite Brønsted acid clusters dictate the initial adsorption orientation and polarization of ethene?",
        "target_reaction": "Electrophilic Aromatic Ethylation of Benzene to Ethylbenzene",
        "catalytic_system": "Acidic Zeolite Cluster Models (3T and 4T Active Sites)",
        "framework_type": "Zeolitic Brønsted Acid Cluster Models",
        "key_design_parameters": [
            "Cluster size: 3T vs 4T quantum cluster representations",
            "T-O-T angle and framework polarization of bridging hydroxyl group",
            "Adsorption energy of ethene on bridging Brønsted proton"
        ],
        "target_performance_metrics": {
            "adsorption_enthalpy": "Optimized ethene polarization without irreversible oligomerization",
            "geometric_relaxation": "Proper steric allowance for co-adsorbed benzene ring"
        }
    },
    {
        "paper_id": 6,
        "question_num": 2,
        "axis": "Process Parameter & Performance/Selectivity Optimization",
        "design_question": "What electronic and steric factors in zeolite pores govern the activation energy barrier for electrophilic aromatic C-C bond formation between adsorbed ethene and benzene?",
        "target_reaction": "Electrophilic Aromatic Ethylation of Benzene to Ethylbenzene",
        "catalytic_system": "Zeolitic Brønsted Acid Cluster Models",
        "framework_type": "Zeolitic Brønsted Acid Cluster Models",
        "key_design_parameters": [
            "Calculated level of theory: DFT (B3LYP / MP2 comparison)",
            "Benzene to ethene co-adsorption geometry",
            "Activation energy barrier (kJ/mol) for carbocation addition to the aromatic ring"
        ],
        "target_performance_metrics": {
            "C-C_coupling_barrier": "Minimizing the rate-determining transition state barrier",
            "relative_barrier": "Quantified relative barrier (kJ/mol) for primary ethylation"
        }
    },
    {
        "paper_id": 6,
        "question_num": 3,
        "axis": "Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering",
        "design_question": "How can cavity confinement in zeolites be designed to favor mono-ethylation (ethylbenzene) while suppressing multi-alkylation and lowering the proton regeneration barrier?",
        "target_reaction": "Electrophilic Aromatic Ethylation of Benzene to Ethylbenzene",
        "catalytic_system": "Zeolitic Brønsted Acid Cluster Models",
        "framework_type": "Zeolitic Brønsted Acid Cluster Models",
        "key_design_parameters": [
            "Proton recovery step from arenium-ion intermediate back to framework oxygen",
            "Steric exclusion of bulky diethylbenzene and triethylbenzene transition states",
            "Deprotonation barrier kinetics"
        ],
        "target_performance_metrics": {
            "regioselectivity": ">95% mono-ethylation selectivity",
            "proton_regeneration": "Low barrier for catalyst proton recovery step"
        }
    },

    # Paper 07
    {
        "paper_id": 7,
        "question_num": 1,
        "axis": "Catalyst Synthesis & Active Site Architecture Design",
        "design_question": "How should proton siting and Si/Al ratio (Si/Al=35) within the 8-ring CHA cages of H-SSZ-13 be optimized to direct acetic acid decomposition through ketonization and dehydration pathways?",
        "target_reaction": "Acetic Acid Decomposition & MTO Kinetic Initiation",
        "catalytic_system": "H-SSZ-13 (Chabazite framework, Si/Al = 35)",
        "framework_type": "CHA (3D 8-Ring Small-Pore Zeolite)",
        "key_design_parameters": [
            "CHA cage geometry and 8-ring window accessibility",
            "Framework Si/Al ratio = 35",
            "Acid site density within individual cha cages"
        ],
        "target_performance_metrics": {
            "ketene_intermediate_formation": "Efficient catalytic conversion of acetic acid to surface ketene",
            "suppression_of_inactive_acetates": "Minimizing dead-end acetate accumulation"
        }
    },
    {
        "paper_id": 7,
        "question_num": 2,
        "axis": "Process Parameter & Performance/Selectivity Optimization",
        "design_question": "How can acetic acid decomposition be engineered to generate initial isobutene intermediates rapidly, eliminating the prolonged induction delay in methanol-to-olefins (MTO) conversion?",
        "target_reaction": "Acetic Acid Decomposition & MTO Kinetic Initiation",
        "catalytic_system": "H-SSZ-13 (CHA)",
        "framework_type": "CHA (3D 8-Ring Small-Pore Zeolite)",
        "key_design_parameters": [
            "Reaction temperature: 300-400 °C",
            "Acetic acid co-feed fraction in methanol feed",
            "Kinetics of isobutene generation and hydrocarbon pool seed formation"
        ],
        "target_performance_metrics": {
            "induction_period_reduction": "Complete elimination of MTO induction delay",
            "rapid_olefin_generation": "Instantaneous onset of high ethylene and propylene production"
        }
    },
    {
        "paper_id": 7,
        "question_num": 3,
        "axis": "Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering",
        "design_question": "What catalyst structural modifications lower the calculated rate-determining ketonization barrier and prevent unreactive surface acetate accumulation that causes premature pore plugging?",
        "target_reaction": "Acetic Acid Decomposition & MTO Kinetic Initiation",
        "catalytic_system": "H-SSZ-13 (CHA)",
        "framework_type": "CHA (3D 8-Ring Small-Pore Zeolite)",
        "key_design_parameters": [
            "Rate-determining ketonization activation barrier calculation",
            "Bimolecular acetic acid condensation vs monomolecular decarboxylation",
            "Surface acetate desorption and reaction kinetics"
        ],
        "target_performance_metrics": {
            "activation_barrier": "Minimized ketonization barrier (<120 kJ/mol)",
            "cage_cleanliness": "Zero unreactive acetate accumulation in cha cages"
        }
    },

    # Paper 08
    {
        "paper_id": 8,
        "question_num": 1,
        "axis": "Catalyst Synthesis & Active Site Architecture Design",
        "design_question": "How does the local coordination of oxygen atoms (O1 vs. O2 vs. O3) in a T3 zeolite cluster model (H3SiO)3Si-OH-Al(OH)3 affect the Brønsted proton transfer barrier during methane C-H bond activation?",
        "target_reaction": "Alkane Hydrogen-Exchange and C-H Activation",
        "catalytic_system": "T3 Zeolite Cluster (H3SiO)3Si-OH-Al(OH)3",
        "framework_type": "Zeolite Brønsted Acid Active Site",
        "key_design_parameters": [
            "T3 cluster structural relaxation with quantum chemistry methods",
            "Oxygen siting: O1 vs O2 vs O3 proton transfer acceptors",
            "Deprotonation energy and local electrostatic field"
        ],
        "target_performance_metrics": {
            "proton_transfer_barrier": "Calculated energy barrier for methane C-H cleavage",
            "adsorption_complex_stability": "Methane pre-reactive van der Waals complex geometry"
        }
    },
    {
        "paper_id": 8,
        "question_num": 2,
        "axis": "Process Parameter & Performance/Selectivity Optimization",
        "design_question": "How can quantum tunneling corrections (Wigner vs. Eckart) and low-temperature kinetic pathways be incorporated into the design of low-temperature alkane hydrogen-exchange catalysts?",
        "target_reaction": "Alkane Hydrogen-Exchange and C-H Activation",
        "catalytic_system": "T3 Zeolite Cluster Model",
        "framework_type": "Zeolite Brønsted Acid Active Site",
        "key_design_parameters": [
            "Temperature regime: 200-500 K",
            "Quantum mechanical tunneling calculation (Eckart barrier model)",
            "Kinetic isotope effect (H/D exchange rates)"
        ],
        "target_performance_metrics": {
            "tunneling_enhancement": "Accurate prediction of low-temperature C-H activation rate enhancement",
            "rate_constant_precision": "Kinetic rate constants within experimental error"
        }
    },
    {
        "paper_id": 8,
        "question_num": 3,
        "axis": "Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering",
        "design_question": "How does the geometry of the pentacoordinated [CH5]+ carbonium-like transition state interact with zeolite framework oxygen bases to lower the 140-160 kJ/mol C-H activation threshold?",
        "target_reaction": "Alkane Hydrogen-Exchange and C-H Activation",
        "catalytic_system": "T3 Zeolite Cluster Model",
        "framework_type": "Zeolite Brønsted Acid Active Site",
        "key_design_parameters": [
            "Geometry of the 3-center-2-electron (3c-2e) [CH5]+ transition state",
            "Concerted proton donation and hydride abstraction by adjacent basic oxygens",
            "Activation energy barrier calculation (140-160 kJ/mol range)"
        ],
        "target_performance_metrics": {
            "transition_state_barrier": "Calculated activation barrier <= 145 kJ/mol",
            "reversibility": "Barrierless recovery of zeolite proton upon deuterium exchange"
        }
    },

    # Paper 09
    {
        "paper_id": 9,
        "question_num": 1,
        "axis": "Catalyst Synthesis & Active Site Architecture Design",
        "design_question": "How should palladium nanoparticles be interfaced with Ga2O3 supports to create synergistic dual-site ensembles for simultaneous CO2 activation and heterolytic H2 dissociation?",
        "target_reaction": "CO2 Hydrogenation to Formic Acid",
        "catalytic_system": "Pd/Ga2O3 and Dual-Site Catalysts",
        "framework_type": "Mesoporous Gallium Oxide Carrier",
        "key_design_parameters": [
            "Pd metal nanoparticle size (2-5 nm) and dispersion",
            "Interface contact area between metallic Pd and Lewis basic Ga2O3 surface",
            "Synthesis via controlled deposition-precipitation and reduction"
        ],
        "target_performance_metrics": {
            "metal_oxide_perimeter": "Maximized density of active interfacial Pd-Ga-O sites",
            "H2_dissociation_rate": "Facile heterolytic H2 cleavage into Pd-H and O-H"
        }
    },
    {
        "paper_id": 9,
        "question_num": 2,
        "axis": "Process Parameter & Performance/Selectivity Optimization",
        "design_question": "What reaction temperature, CO2/H2 total pressure, and base/solvent environment should be engineered to shift thermodynamic equilibrium toward liquid formic acid yield while suppressing CO byproduct formation?",
        "target_reaction": "CO2 Hydrogenation to Formic Acid",
        "catalytic_system": "Pd/Ga2O3 in Polar Solvent",
        "framework_type": "Liquid-Phase Catalytic Reactor",
        "key_design_parameters": [
            "Reaction temperature: 40-100 °C",
            "Total pressure: 4-8 MPa (CO2:H2 = 1:1 to 1:3)",
            "Amine base or aqueous solvent to stabilize formic acid as formate salt"
        ],
        "target_performance_metrics": {
            "formic_acid_turnover": "High Turnover Frequency (TOF > 500 h-1)",
            "selectivity": ">99% selectivity to formic acid over CO (RWGS suppression)"
        }
    },
    {
        "paper_id": 9,
        "question_num": 3,
        "axis": "Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering",
        "design_question": "What catalyst electronic factors lower the activation barrier for surface formate (HCOO*) hydrogenation to formic acid (HCOOH) compared to the unselective reverse water-gas shift (RWGS) pathway?",
        "target_reaction": "CO2 Hydrogenation to Formic Acid",
        "catalytic_system": "Pd/Ga2O3 Dual-Site Interface",
        "framework_type": "Dual-Site Heterogeneous Interface",
        "key_design_parameters": [
            "Adsorption geometry of bidentate vs monodentate formate intermediates",
            "Hydride transfer from Pd to formate carbon atom",
            "Suppression of C-O bond cleavage leading to CO + H2O"
        ],
        "target_performance_metrics": {
            "hydrogenation_barrier": "Calculated barrier < 85 kJ/mol for HCOO* -> HCOOH",
            "RWGS_inhibition": "CO selectivity < 1%"
        }
    },

    # Paper 10
    {
        "paper_id": 10,
        "question_num": 1,
        "axis": "Catalyst Synthesis & Active Site Architecture Design",
        "design_question": "How should tin (Sn) promoter loading and Pt-Sn alloy ensemble size be controlled on alumina supports to isolate active metallic Pt sites for selective C-H bond cleavage while suppressing C-C cracking?",
        "target_reaction": "Propane Dehydrogenation (PDH) to Propene",
        "catalytic_system": "Pt-Sn / Al2O3",
        "framework_type": "Alumina / Mesoporous Silica Support",
        "key_design_parameters": [
            "Pt loading: 0.2 - 0.5 wt% Pt",
            "Sn/Pt atomic ratio: 1.0 - 2.5 to break Pt contiguous ensembles",
            "Sequential or co-impregnation and calcination/reduction procedure"
        ],
        "target_performance_metrics": {
            "Pt_ensemble_size": "Isolation of single/dimeric Pt atoms preventing hydrogenolysis",
            "acid_site_neutralization": "Neutralization of support acidity to inhibit coking"
        }
    },
    {
        "paper_id": 10,
        "question_num": 2,
        "axis": "Process Parameter & Performance/Selectivity Optimization",
        "design_question": "What reaction temperature (550-600 °C), propane partial pressure, and H2 co-feed ratio are required to achieve >40% propane conversion with >90% propene selectivity in a fixed or moving-bed reactor?",
        "target_reaction": "Propane Dehydrogenation (PDH) to Propene",
        "catalytic_system": "Pt-Sn / Al2O3",
        "framework_type": "Fixed/Moving-Bed Catalytic Reactor",
        "key_design_parameters": [
            "Reaction temperature: 550 - 600 °C (823 - 873 K)",
            "H2 to propane co-feed ratio: 0.5 - 1.5 to maintain metallic Pt state",
            "Weight Hourly Space Velocity (WHSV): 2 - 5 h-1"
        ],
        "target_performance_metrics": {
            "propane_conversion": ">40% approaching equilibrium limit",
            "propene_selectivity": ">90% selectivity",
            "coke_formation_rate": "<0.05 wt% carbon per hour on stream"
        }
    },
    {
        "paper_id": 10,
        "question_num": 3,
        "axis": "Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering",
        "design_question": "How can strong metal-support interactions (SMSI) be engineered between Pt-Sn and the oxide support to prevent metal nanoparticle sintering and sustain propene productivity across multi-cycle regeneration?",
        "target_reaction": "Propane Dehydrogenation (PDH) to Propene",
        "catalytic_system": "Pt-Sn / Al2O3",
        "framework_type": "Alumina Support Matrix",
        "key_design_parameters": [
            "Support anchoring with basic or rare-earth oxide dopants",
            "Air combustion of coke followed by mild H2 reduction regeneration protocol",
            "TEM and in situ XRD tracking of Pt particle size distribution"
        ],
        "target_performance_metrics": {
            "sintering_resistance": "Average Pt particle size < 2.0 nm after 20 redox cycles",
            "capacity_retention": ">95% catalytic activity retention after regeneration"
        }
    },

    # Paper 11
    {
        "paper_id": 11,
        "question_num": 1,
        "axis": "Catalyst Synthesis & Active Site Architecture Design",
        "design_question": "How should crystallite morphology (nano-sized vs. micron-sized SAPO-34) and Brønsted acid density be engineered to delay coke formation and maximize diffusion of light olefins out of the 8-ring cha cages?",
        "target_reaction": "Methanol-to-Olefins (MTO) over SAPO-34",
        "catalytic_system": "SAPO-34 Zeotype",
        "framework_type": "CHA Framework (3D 8-Ring Small Pores)",
        "key_design_parameters": [
            "SAPO-34 crystal size: sub-micron (<300 nm) to minimize internal diffusion path length",
            "Si incorporation mechanism (SM2 vs SM3 mechanism) to avoid silicon islands",
            "Controlled Brønsted acid site density"
        ],
        "target_performance_metrics": {
            "diffusion_rate": "3x faster light olefin cage egress",
            "active_lifetime": "Prolonged time-on-stream before deactivation"
        }
    },
    {
        "paper_id": 11,
        "question_num": 2,
        "axis": "Process Parameter & Performance/Selectivity Optimization",
        "design_question": "How can operating temperature (400-450 °C) and space velocity be tuned to balance the polymethylbenzene and alkene catalytic cycles, steering olefin distribution toward maximum propylene yield?",
        "target_reaction": "Methanol-to-Olefins (MTO) over SAPO-34",
        "catalytic_system": "SAPO-34 Zeotype",
        "framework_type": "CHA Framework (3D 8-Ring Small Pores)",
        "key_design_parameters": [
            "Reaction temperature: 400 - 450 °C",
            "Weight Hourly Space Velocity (WHSV): 1.5 - 3.0 h-1",
            "Methanol partial pressure and water co-feed fraction"
        ],
        "target_performance_metrics": {
            "dual_olefin_selectivity": "Ethylene + propylene selectivity > 82%",
            "propylene_to_ethylene_ratio": "Adjustable P/E ratio exceeding 1.2"
        }
    },
    {
        "paper_id": 11,
        "question_num": 3,
        "axis": "Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering",
        "design_question": "What hierarchical porosity or surface passivation modifications in SAPO-34 suppress the growth of bulky polyaromatic coke species, delaying catastrophic cha cage blockage?",
        "target_reaction": "Methanol-to-Olefins (MTO) over SAPO-34",
        "catalytic_system": "Hierarchical SAPO-34",
        "framework_type": "CHA Framework with Intercrystalline Mesopores",
        "key_design_parameters": [
            "Post-synthetic etching or soft-templating to introduce mesopores",
            "External surface acid site passivation with bulky organosilanes",
            "In situ tracking of methylphenanthrene and pyrene coke precursors"
        ],
        "target_performance_metrics": {
            "time_to_deactivation": "2x increase in cumulative methanol converted per gram of catalyst",
            "coke_tolerance": "Retaining >80% conversion at >15 wt% coke loading"
        }
    },

    # Paper 12
    {
        "paper_id": 12,
        "question_num": 1,
        "axis": "Catalyst Synthesis & Active Site Architecture Design",
        "design_question": "How can hydrothermal synthesis and ion exchange be controlled to preferentially site monomeric Cu2+ ions in the 6-membered rings of SSZ-13 versus [Cu(OH)]+ in the 8-membered rings for high- and low-temperature SCR?",
        "target_reaction": "Selective Catalytic Reduction (NH3-SCR) of NOx",
        "catalytic_system": "Cu-SSZ-13 Zeolite",
        "framework_type": "CHA Framework (SSZ-13)",
        "key_design_parameters": [
            "Framework Si/Al ratio (10 - 25) and Cu/Al atomic ratio (0.2 - 0.4)",
            "Site distribution: Cu2+ in 6-ring (site 2Al) vs [Cu(OH)]+ in 8-ring (site 1Al)",
            "Aqueous or solid-state ion-exchange procedure and calcination"
        ],
        "target_performance_metrics": {
            "site_selectivity": "Predominance of isolated Cu2+ centers for high hydrothermal durability",
            "low_temp_activity": "High [Cu(OH)]+ fraction for SCR activity below 200 °C"
        }
    },
    {
        "paper_id": 12,
        "question_num": 2,
        "axis": "Process Parameter & Performance/Selectivity Optimization",
        "design_question": "Under what temperature regime (150-550 °C) and space velocity should Cu-SSZ-13 be deployed to sustain >95% NOx conversion and >98% N2 selectivity while suppressing toxic N2O formation?",
        "target_reaction": "Selective Catalytic Reduction (NH3-SCR) of NOx",
        "catalytic_system": "Cu-SSZ-13 Monolithic Catalyst",
        "framework_type": "CHA Zeolite Washcoat",
        "key_design_parameters": [
            "Operating temperature window: 150 - 550 °C",
            "Gas Hourly Space Velocity (GHSV): 30,000 - 100,000 h-1",
            "NH3/NOx stoichiometric feed ratio (alpha = 1.0)"
        ],
        "target_performance_metrics": {
            "NOx_conversion": ">95% across broad 200-500 °C window",
            "N2O_emission": "<5 ppm N2O byproduct across all operating temperatures",
            "N2_selectivity": ">98%"
        }
    },
    {
        "paper_id": 12,
        "question_num": 3,
        "axis": "Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering",
        "design_question": "How can the framework Si/Al ratio and dealumination resistance of Cu-SSZ-13 be engineered to withstand severe hydrothermal aging (800 °C in 10% H2O) without structural collapse or copper agglomeration?",
        "target_reaction": "Selective Catalytic Reduction (NH3-SCR) of NOx",
        "catalytic_system": "Cu-SSZ-13 Zeolite",
        "framework_type": "CHA Framework",
        "key_design_parameters": [
            "Framework stabilization against steam dealumination",
            "Prevention of Cu migration into inactive copper oxide (CuxOy) clusters",
            "Hydrothermal aging at 800 °C for 16 hours in 10% H2O/air"
        ],
        "target_performance_metrics": {
            "post_aging_conversion": ">80% NOx conversion at 200 °C after 800 °C hydrothermal aging",
            "crystallinity_retention": ">85% XRD CHA crystallinity preserved"
        }
    },

    # Paper 13
    {
        "paper_id": 13,
        "question_num": 1,
        "axis": "Catalyst Synthesis & Active Site Architecture Design",
        "design_question": "How can eco-friendly transition metal catalysts (e.g. Cu-Ni or Cu-Fe on SBA-15) be synthesized to replace toxic copper-chromite while matching its selectivity for C=O hydrogenation over C=C hydrogenation?",
        "target_reaction": "Furfural Hydrogenation to Furfuryl Alcohol",
        "catalytic_system": "Cu-Ni / SBA-15 (Chromium-Free)",
        "framework_type": "Mesoporous Silica Support (SBA-15)",
        "key_design_parameters": [
            "Non-toxic transition metal active phase: Cu-Ni bimetallic nanoparticles",
            "SBA-15 ordered mesoporous support (pore diameter 6-8 nm)",
            "Controlled precursor reduction to generate metallic Cu0 sites"
        ],
        "target_performance_metrics": {
            "active_phase_purity": "Complete elimination of toxic Cr6+/Cr3+ species",
            "metal_dispersion": "High dispersion of Cu nanoparticles (<5 nm) in mesopores"
        }
    },
    {
        "paper_id": 13,
        "question_num": 2,
        "axis": "Process Parameter & Performance/Selectivity Optimization",
        "design_question": "What solvent, temperature (120-160 °C), and H2 pressure should be selected to achieve >99% furfural conversion with >95% selectivity to furfuryl alcohol without over-hydrogenation to tetrahydrofurfuryl alcohol?",
        "target_reaction": "Furfural Hydrogenation to Furfuryl Alcohol",
        "catalytic_system": "Cu-Ni / SBA-15",
        "framework_type": "Liquid-Phase Batch / Continuous Reactor",
        "key_design_parameters": [
            "Reaction temperature: 120 - 160 °C",
            "H2 pressure: 1.0 - 3.0 MPa",
            "Green solvent selection (isopropanol, ethanol, or water)"
        ],
        "target_performance_metrics": {
            "furfural_conversion": ">99% complete conversion",
            "furfuryl_alcohol_selectivity": ">95% selectivity",
            "byproduct_control": "<3% over-hydrogenation to THFA"
        }
    },
    {
        "paper_id": 13,
        "question_num": 3,
        "axis": "Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering",
        "design_question": "How should catalyst calcination and metal-support interactions be optimized to prevent Cu nanoparticle leaching and agglomeration in polar biomass liquid reaction media?",
        "target_reaction": "Furfural Hydrogenation to Furfuryl Alcohol",
        "catalytic_system": "Cu-Ni / SBA-15",
        "framework_type": "Mesoporous Silica Support (SBA-15)",
        "key_design_parameters": [
            "Surface silanol modification to enhance metal anchoring",
            "Inhibition of copper oxidation and leaching by organic acids in bio-oil feeds",
            "Multi-cycle recycling tests (5+ reuses)"
        ],
        "target_performance_metrics": {
            "metal_leaching": "<1 ppm Cu in liquid product",
            "activity_retention": "<5% selectivity decrease after 5 consecutive recycling runs"
        }
    },

    # Paper 14
    {
        "paper_id": 14,
        "question_num": 1,
        "axis": "Catalyst Synthesis & Active Site Architecture Design",
        "design_question": "How do different Brønsted-acid proton donor models (NH4+, H3O+, H2F+) and spatial confinement inside zeolite pores modulate the electron density and stability of the 3-center-2-electron (3c-2e) pentacoordinated carbocation transition state?",
        "target_reaction": "Pentacoordinated Carbocation Cracking of n-Hexane",
        "catalytic_system": "Brønsted-Acid Model Cations (H3O+, NH4+, H2F+) and Zeolite Channels",
        "framework_type": "Proton-Exchange Zeolite Catalytic Channel",
        "key_design_parameters": [
            "Proton affinity of donor models: NH4+ (204.0 kcal/mol), H3O+ (164.5 kcal/mol), H2F+ (115.7 kcal/mol)",
            "Electrostatic confinement within 10-ring zeolitic channels",
            "B3LYP/6-311G(d,p) electronic structure calculations"
        ],
        "target_performance_metrics": {
            "carbocation_stability": "Quantified relative activation energy as a function of proton donor acid strength",
            "charge_delocalization": "Delocalization of positive charge across the 3c-2e bond"
        }
    },
    {
        "paper_id": 14,
        "question_num": 2,
        "axis": "Process Parameter & Performance/Selectivity Optimization",
        "design_question": "How can temperature and reactant partial pressure be engineered to preserve a monomolecular protolytic cracking regime (yielding equimolar propane and propene) over bimolecular hydride-transfer pathways?",
        "target_reaction": "Pentacoordinated Carbocation Cracking of n-Hexane",
        "catalytic_system": "Acidic Zeolite Channels",
        "framework_type": "Zeolite Pore Network",
        "key_design_parameters": [
            "High temperature regime (750 - 850 K) favoring high-entropy monomolecular cracking",
            "Low n-hexane partial pressure to avoid bimolecular carbenium ion collisions",
            "Equimolar stoichiometry of cracking fragments (C3H8 + C3H6)"
        ],
        "target_performance_metrics": {
            "protolytic_selectivity": ">75% equimolar propane and propene products",
            "suppression_of_hydride_transfer": "C3/iC4 cracking ratio matching monomolecular kinetics"
        }
    },
    {
        "paper_id": 14,
        "question_num": 3,
        "axis": "Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering",
        "design_question": "What structural features in the catalytic channel minimize the 6.0 kcal/mol propyl cation isomerization barrier to ensure clean primary cracking without extensive skeletal isomerization or oligomerization?",
        "target_reaction": "Pentacoordinated Carbocation Cracking of n-Hexane",
        "catalytic_system": "Acidic Zeolite Channels",
        "framework_type": "Zeolite Channel Model",
        "key_design_parameters": [
            "Propyl cation isomerization barrier: 6.0 kcal/mol between 1-propyl and 2-propyl carbenium ions",
            "Channel geometry preventing secondary hydride shift cascades",
            "Proton abstraction back to framework oxygen"
        ],
        "target_performance_metrics": {
            "isomerization_barrier": "Accurate kinetic barrier match (6.0 kcal/mol)",
            "coking_prevention": "Suppression of multi-branch carbenium ions leading to polyaromatics"
        }
    },

    # Paper 15
    {
        "paper_id": 15,
        "question_num": 1,
        "axis": "Catalyst Synthesis & Active Site Architecture Design",
        "design_question": "How does the 74T extended cluster model of SAPO-34 capture cage confinement effects and Gibbs free energy variations across the complex MTO reaction network?",
        "target_reaction": "Methanol-to-Olefins (MTO) Thermodynamic Optimization",
        "catalytic_system": "SAPO-34 (74T Extended Cluster Model)",
        "framework_type": "CHA Silicoaluminophosphate Zeotype",
        "key_design_parameters": [
            "Cluster size: 74T complete cha cage representation with periodic boundary electrostatic embedding",
            "Active site siting at bridging hydroxyl Si-OH-Al in the 8-ring window",
            "DFT / thermodynamic free energy modeling of hydrocarbon pool intermediates"
        ],
        "target_performance_metrics": {
            "free_energy_accuracy": "Gibbs free energy calculations within 5 kJ/mol of experimental benchmarks",
            "cage_confinement_effect": "Quantified van der Waals stabilization of transition states"
        }
    },
    {
        "paper_id": 15,
        "question_num": 2,
        "axis": "Process Parameter & Performance/Selectivity Optimization",
        "design_question": "What temperature and pressure boundaries are predicted by thermodynamic equilibrium modeling to maximize simultaneous ethylene and propylene yield while minimizing unwanted methane and aromatic condensates?",
        "target_reaction": "Methanol-to-Olefins (MTO) Thermodynamic Optimization",
        "catalytic_system": "SAPO-34 (74T Model)",
        "framework_type": "CHA Silicoaluminophosphate Zeotype",
        "key_design_parameters": [
            "Thermodynamic operating window: 350 - 450 °C, 1 atm",
            "Equilibrium product distribution calculation across C1-C6 hydrocarbons",
            "Water dilution effect in methanol feed"
        ],
        "target_performance_metrics": {
            "light_olefin_equilibrium_yield": ">80% combined ethylene and propylene yield",
            "methane_suppression": "Predicted methane fraction < 2% under optimal equilibrium conditions"
        }
    },
    {
        "paper_id": 15,
        "question_num": 3,
        "axis": "Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering",
        "design_question": "How do the thermodynamic stabilities of different polymethylbenzene intermediate pools (tetramethylbenzene vs. hexamethylbenzene) dictate primary olefin cracking rates and cage blockage in SAPO-34?",
        "target_reaction": "Methanol-to-Olefins (MTO) Thermodynamic Optimization",
        "catalytic_system": "SAPO-34 (74T Model)",
        "framework_type": "CHA Silicoaluminophosphate Zeotype",
        "key_design_parameters": [
            "Relative stability and exothermicity of methylbenzenes in cha cage",
            "Olefin elimination barriers from 4mBz, 5mBz, and 6mBz pools",
            "Thermodynamic threshold for condensation into graphitic phenanthrenes"
        ],
        "target_performance_metrics": {
            "hydrocarbon_pool_balance": "Optimal steady-state concentration of active methylbenzene pool species",
            "cage_longevity": "Delayed thermodynamic progression toward inert polycyclic aromatics"
        }
    },

    # Paper 16
    {
        "paper_id": 16,
        "question_num": 1,
        "axis": "Catalyst Synthesis & Active Site Architecture Design",
        "design_question": "How do the 10-ring straight and sinusoidal channel intersections of H-ZSM-5 create the specific steric environment required to activate surface methoxy species during the initial stage of the MTG process?",
        "target_reaction": "First C-C Bond Formation in Methanol-to-Gasoline (MTG)",
        "catalytic_system": "H-ZSM-5 (10-Ring Intersecting Channel Cluster)",
        "framework_type": "MFI Zeolite Intersecting Channel Framework",
        "key_design_parameters": [
            "MFI intersecting channel geometry (10-ring straight 5.3x5.6 Å and sinusoidal 5.1x5.5 Å)",
            "Active site siting at T12/T10 positions in the intersection cavity",
            "DFT quantum chemistry cluster calculations (Gaussian / B3LYP functional)"
        ],
        "target_performance_metrics": {
            "methoxy_stabilization": "Stable coordination of surface methoxy species without premature decomposition",
            "cavity_steric_fit": "Favorable alignment of co-adsorbed methanol or CO"
        }
    },
    {
        "paper_id": 16,
        "question_num": 2,
        "axis": "Process Parameter & Performance/Selectivity Optimization",
        "design_question": "What is the calculated activation barrier for the initial formation of ethanol via surface methoxy species in H-ZSM-5, and by how many kcal/mol is it lower than the barrier for methane formation?",
        "target_reaction": "First C-C Bond Formation in Methanol-to-Gasoline (MTG)",
        "catalytic_system": "H-ZSM-5 Channel Cluster",
        "framework_type": "MFI Zeolite Intersecting Channel Framework",
        "key_design_parameters": [
            "Reaction pathway: surface methoxy + CH3OH -> ethanol precursor",
            "Alternative pathway: direct hydride transfer forming methane",
            "Calculated transition state barriers in kcal/mol"
        ],
        "target_performance_metrics": {
            "C-C_bond_barrier": "Activation barrier for ethanol formation",
            "barrier_advantage": "Ethanol pathway barrier significantly lower than methane formation barrier (>10 kcal/mol advantage)"
        }
    },
    {
        "paper_id": 16,
        "question_num": 3,
        "axis": "Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering",
        "design_question": "How does the proposed direct C-C bond formation mechanism operate in the absence of carbon monoxide (CO), and what elementary step is rate-determining for generating the initial reactive hydrocarbon pool intermediates?",
        "target_reaction": "First C-C Bond Formation in Methanol-to-Gasoline (MTG)",
        "catalytic_system": "H-ZSM-5 Channel Cluster",
        "framework_type": "MFI Zeolite Intersecting Channel Framework",
        "key_design_parameters": [
            "Direct methanol coupling mechanism without external CO / Koch-type carbonylation",
            "Identification of the rate-determining transition state (barrier in kcal/mol)",
            "Transition from slow induction to autocatalytic alkene/hydrocarbon pool cycle"
        ],
        "target_performance_metrics": {
            "rate_determining_barrier": "Quantified activation barrier in kcal/mol for initial reactive intermediate generation",
            "pool_induction_time": "Controlled transition into rapid autocatalysis"
        }
    },

    # Paper 17
    {
        "paper_id": 17,
        "question_num": 1,
        "axis": "Catalyst Synthesis & Active Site Architecture Design",
        "design_question": "How should a hierarchical core-shell BEA architecture (2.5Fe2.5Cu-SB@NB) be synthesized, with an Fe-Cu bimetallic Si-Beta core and a Ni-promoted Al-Beta shell, to compartmentalize ethanol dehydrogenation and reforming reactions?",
        "target_reaction": "Ethanol Steam Reforming (ESR) to Pure Hydrogen",
        "catalytic_system": "Core-Shell 2.5Fe2.5Cu-SB@NB (BEA Type)",
        "framework_type": "Hierarchical Core-Shell Zeolite Micro/Mesoporous Composite",
        "key_design_parameters": [
            "Core: Si-Beta zeolite loaded with 2.5 wt% Fe and 2.5 wt% Cu bimetallic sites",
            "Shell: Al-Beta zeolite outer shell containing 10 wt% Ni",
            "Hydrothermal overgrowth and calcination protocol; XAFS structural verification (Athena/Artemis)"
        ],
        "target_performance_metrics": {
            "core_shell_integrity": "Uniform shell encapsulation confirmed by TEM and XAFS",
            "metal_compartmentalization": "Isolated Cu-Fe sites in core separated from Ni sites in shell"
        }
    },
    {
        "paper_id": 17,
        "question_num": 2,
        "axis": "Process Parameter & Performance/Selectivity Optimization",
        "design_question": "Under what operating conditions (500 °C, steam-to-carbon ratio) does the 2.5Fe2.5Cu-SB@NB core-shell catalyst achieve 100% ethanol conversion and high hydrogen selectivity while keeping CO and CH4 below 2% and 5%?",
        "target_reaction": "Ethanol Steam Reforming (ESR) to Pure Hydrogen",
        "catalytic_system": "Core-Shell 2.5Fe2.5Cu-SB@NB",
        "framework_type": "Fixed-Bed Reforming Reactor",
        "key_design_parameters": [
            "Operating temperature: 500 °C (773 K)",
            "Steam-to-ethanol molar ratio: 3:1 to 5:1",
            "Liquid feed flow rate: 0.05 - 0.1 mL/min"
        ],
        "target_performance_metrics": {
            "ethanol_conversion": "100% complete conversion",
            "hydrogen_yield": ">5.2 mol H2 / mol ethanol fed (~71% H2 selectivity)",
            "byproduct_suppression": "CO selectivity < 2%, CH4 selectivity < 5%"
        }
    },
    {
        "paper_id": 17,
        "question_num": 3,
        "axis": "Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering",
        "design_question": "How do Fe-Cu bimetallic interactions and shell pore diffusion prevent filamentous carbon deposition, sustaining stable hydrogen production and low byproduct selectivity over an 8-hour reforming test?",
        "target_reaction": "Ethanol Steam Reforming (ESR) to Pure Hydrogen",
        "catalytic_system": "Core-Shell 2.5Fe2.5Cu-SB@NB",
        "framework_type": "Core-Shell BEA Composite",
        "key_design_parameters": [
            "Synergistic Fe-Cu redox cycle maintaining copper in dispersed active state",
            "Outer shell Ni sites reforming methane and acetaldehyde intermediates",
            "8-hour continuous time-on-stream stability test"
        ],
        "target_performance_metrics": {
            "time_on_stream": "8 hours continuous operation with zero deactivation",
            "selectivity_stability": "CO2 selectivity > 25%, acetaldehyde selectivity < 0.5%",
            "coke_resistance": "Zero filamentous carbon deactivation"
        }
    },

    # Paper 18
    {
        "paper_id": 18,
        "question_num": 1,
        "axis": "Catalyst Synthesis & Active Site Architecture Design",
        "design_question": "How should sub-nanometer Mo4C2 clusters be anchored at specific T8-T8 framework sites within ZSM-5 channel intersections to maximize cluster stability and prevent sintering into inactive bulk carbides?",
        "target_reaction": "Direct Non-Oxidative Methane Conversion to Ethylene and Aromatics",
        "catalytic_system": "Mo4C2 Clusters Anchored at ZSM-5 T8-T8 Sites",
        "framework_type": "MFI Channel Intersection Framework",
        "key_design_parameters": [
            "Cluster stoichiometry: Mo4C2 sub-nanometer cluster",
            "Anchoring site: T8-T8 paired aluminum sites in ZSM-5 straight/sinusoidal intersection",
            "Periodic DFT calculations (VASP, GGA-PBE functional, 400 eV plane-wave cutoff)"
        ],
        "target_performance_metrics": {
            "cluster_binding_energy": "Strong thermodynamic anchoring preventing metal detachment",
            "sintering_resistance": "Kinetic barrier preventing cluster migration"
        }
    },
    {
        "paper_id": 18,
        "question_num": 2,
        "axis": "Process Parameter & Performance/Selectivity Optimization",
        "design_question": "What is the calculated activation barrier for initial CH4 dissociation over Mo4C2/ZSM-5, and what was identified as the rate-controlling step (with barrier in eV) for ethylene formation?",
        "target_reaction": "Direct Non-Oxidative Methane Conversion to Ethylene and Aromatics",
        "catalytic_system": "Mo4C2 / ZSM-5",
        "framework_type": "MFI Channel Intersection Framework",
        "key_design_parameters": [
            "First C-H bond activation of methane on Mo4C2",
            "Surface methyl radical coupling vs carbene intermediate pathways",
            "Identification of the rate-controlling elementary step for C2H4 formation"
        ],
        "target_performance_metrics": {
            "initial_CH4_barrier": "First C-H activation barrier <= 77.8 kJ/mol (0.81 eV)",
            "rate_controlling_barrier": "Rate-controlling step for ethylene formation (barrier = 1.22 eV)"
        }
    },
    {
        "paper_id": 18,
        "question_num": 3,
        "axis": "Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering",
        "design_question": "What is the rate-controlling step and activation barrier (in eV) for benzene formation, and what is the calculated ethylene turnover frequency (TOF in s^-1) predicted from microkinetic modeling over Mo4C2/ZSM-5?",
        "target_reaction": "Direct Non-Oxidative Methane Conversion to Ethylene and Aromatics",
        "catalytic_system": "Mo4C2 / ZSM-5",
        "framework_type": "MFI Channel Intersection Framework",
        "key_design_parameters": [
            "Oligomerization of C2 species into benzene ring",
            "Rate-controlling cyclization barrier in eV",
            "Mean-field microkinetic modeling under realistic temperature (973-1073 K) and pressure"
        ],
        "target_performance_metrics": {
            "benzene_rate_controlling_barrier": "Quantified barrier in eV for benzene cyclization",
            "ethylene_TOF": "Turnover frequency: 6.15E-5 s^-1 predicted from microkinetics",
            "coke_mitigation": "Kinetic branch favoring aromatic desorption over graphitization"
        }
    },

    # Paper 19
    {
        "paper_id": 19,
        "question_num": 1,
        "axis": "Catalyst Synthesis & Active Site Architecture Design",
        "design_question": "What geometric coordination and aluminum pair siting are required in Cu-ZSM-5 to form binuclear [Cu2O]2+ active sites capable of activating nitrous oxide (N2O) at low temperatures?",
        "target_reaction": "N2O Activation and Alpha-Oxygen Formation in Cu-ZSM-5",
        "catalytic_system": "Cu-ZSM-5 with Binuclear [Cu2O]2+ Core",
        "framework_type": "MFI Zeolite with Paired Al T-Sites",
        "key_design_parameters": [
            "Framework Al pair distribution: Al-O-(Si-O)n-Al in 6-membered or 10-membered rings",
            "Copper loading and ion exchange leading to [Cu2(mu-O)]2+ binuclear core",
            "DFT modeling in Gaussian 09 (B3LYP / 6-311+G(d,p) basis sets)"
        ],
        "target_performance_metrics": {
            "binuclear_site_yield": "High fraction of reactive [Cu2O]2+ cores over inactive monomeric or bulk CuO",
            "structural_stability": "Resistance to auto-reduction under helium pre-treatment"
        }
    },
    {
        "paper_id": 19,
        "question_num": 2,
        "axis": "Process Parameter & Performance/Selectivity Optimization",
        "design_question": "What is the measured apparent activation energy (in kcal/mol) for the formation of the [Cu2O]2+ active site from N2O in a fixed-bed reactor, and at what temperature does rapid N2O dissociation commence?",
        "target_reaction": "N2O Activation and Alpha-Oxygen Formation in Cu-ZSM-5",
        "catalytic_system": "Cu-ZSM-5 ([Cu2O]2+ Core)",
        "framework_type": "MFI Zeolite Framework",
        "key_design_parameters": [
            "Fixed-bed reactor N2O decomposition study",
            "Activation temperature regime: 200 - 350 °C",
            "Apparent activation energy determination from Arrhenius plots"
        ],
        "target_performance_metrics": {
            "apparent_activation_energy": "Experimental apparent activation energy in kcal/mol",
            "N2O_conversion_onset": "Dissociation onset below 250 °C"
        }
    },
    {
        "paper_id": 19,
        "question_num": 3,
        "axis": "Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering",
        "design_question": "What are the calculated activation barriers (in kcal/mol) for N2O activation via the bridged mu-1,1-O mode versus the terminal eta1-O mode, and which coordination pathway is energetically favored for generating reactive alpha-oxygen?",
        "target_reaction": "N2O Activation and Alpha-Oxygen Formation in Cu-ZSM-5",
        "catalytic_system": "Cu-ZSM-5 with Binuclear [Cu2O]2+ Core",
        "framework_type": "MFI Zeolite Framework",
        "key_design_parameters": [
            "N2O coordination modes: bridged mu-1,1-O vs terminal eta1-O",
            "Transition state barriers in kcal/mol for N-O cleavage releasing N2",
            "Formation of highly active alpha-oxygen [Cu-O-Cu] intermediate"
        ],
        "target_performance_metrics": {
            "pathway_barrier_difference": "Energetic barrier comparison (kcal/mol) identifying the dominant low-barrier pathway",
            "alpha_oxygen_reactivity": "High reactivity of resulting alpha-oxygen for low-temperature hydrocarbon oxidation"
        }
    },

    # Paper 20
    {
        "paper_id": 20,
        "question_num": 1,
        "axis": "Catalyst Synthesis & Active Site Architecture Design",
        "design_question": "How should an SBA-15 mesoporous carrier be modified with promoter metal oxides (11.03 wt% Al2O3, 1.07 wt% La2O3, 0.25 wt% CoO) and dispersed copper nanoparticles to generate a high density of weak acid centers for 3-methylindole synthesis?",
        "target_reaction": "Gas-Phase Condensation of Aniline and Glycerin to 3-Methylindole",
        "catalytic_system": "Cu/CoO/La2O3/Al2O3/SBA-15",
        "framework_type": "Mesoporous Silica (SBA-15) Carrier with Engineered Promoters",
        "key_design_parameters": [
            "Promoter oxide wt% composition: 11.03% Al2O3, 1.07% La2O3, 0.25% CoO",
            "Generation of abundant weak acid sites (NH3-TPD verified) without strong acid sites causing coking",
            "Highly dispersed Cu nanoparticles preventing metal agglomeration during calcination and reduction"
        ],
        "target_performance_metrics": {
            "weak_acid_site_density": "Dominant fraction of weak acid sites (>80% of total acidity)",
            "Cu_dispersion": "Uniform Cu nanoparticle dispersion (3-6 nm) on SBA-15"
        }
    },
    {
        "paper_id": 20,
        "question_num": 2,
        "axis": "Process Parameter & Performance/Selectivity Optimization",
        "design_question": "What reaction temperature, aniline-to-glycerin molar ratio, and space velocity in a fixed-bed reactor achieve the optimal 73.3% yield and 86.4% selectivity for 3-methylindole over Cu/CoO/La2O3/Al2O3/SBA-15?",
        "target_reaction": "Gas-Phase Condensation of Aniline and Glycerin to 3-Methylindole",
        "catalytic_system": "Cu/CoO/La2O3/Al2O3/SBA-15",
        "framework_type": "Fixed-Bed Gas-Phase Reactor",
        "key_design_parameters": [
            "Reaction temperature: 300 - 340 °C",
            "Aniline to glycerin molar ratio: 2:1 to 4:1",
            "Weight Hourly Space Velocity (WHSV): 0.5 - 1.5 h-1"
        ],
        "target_performance_metrics": {
            "3-methylindole_yield": "73.3% optimal yield",
            "3-methylindole_selectivity": "86.4% selectivity",
            "glycerin_conversion": ">99% conversion"
        }
    },
    {
        "paper_id": 20,
        "question_num": 3,
        "axis": "Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering",
        "design_question": "How does the promoter matrix in Cu/CoO/La2O3/Al2O3/SBA-15 stabilize metallic Cu nanoparticles against agglomeration, maintaining <3.9% yield decrease across 7 consecutive regeneration cycles compared to rapid deactivation of Cu/SiO2-Al2O3?",
        "target_reaction": "Gas-Phase Condensation of Aniline and Glycerin to 3-Methylindole",
        "catalytic_system": "Cu/CoO/La2O3/Al2O3/SBA-15",
        "framework_type": "Mesoporous Silica Matrix",
        "key_design_parameters": [
            "Inhibition of copper thermal sintering by La2O3 and CoO promoter matrix",
            "Elimination of strong acid coking sites by Al2O3-SBA-15 weak acidity tuning",
            "7 consecutive regeneration cycles (air calcination at 450 °C + H2 reduction)"
        ],
        "target_performance_metrics": {
            "reusability": "<3.9% yield decrease after 7 consecutive regeneration cycles",
            "benchmark_superiority": "Superior durability over conventional Cu/SiO2-Al2O3 and CeHZ catalysts"
        }
    }
]

# Enrich each design question with fold metadata and original retrieval question
design_questions_full = []
for spec in RAW_SPECS:
    pid = spec["paper_id"]
    qnum = spec["question_num"]
    qid = f"P{pid:02d}_Q{qnum}"
    
    item = {
        "question_id": qid,
        "paper_id": pid,
        "question_number": qnum,
        "design_axis": spec["axis"],
        "design_question": spec["design_question"],
        "target_reaction": spec["target_reaction"],
        "catalytic_system": spec["catalytic_system"],
        "framework_type": spec["framework_type"],
        "key_design_parameters": spec["key_design_parameters"],
        "target_performance_metrics": spec["target_performance_metrics"],
    }
    
    if pid in folds_by_id:
        f = folds_by_id[pid]
        item["source_paper_title"] = f.get("title")
        item["doi"] = f.get("doi")
        item["journal"] = f.get("journal")
        item["publication_year"] = f.get("year")
        questions = f.get("questions", [])
        if qnum - 1 < len(questions):
            orig_q = questions[qnum - 1]
            item["original_retrieval_question"] = {
                "question_id": orig_q.get("question_id"),
                "question": orig_q.get("question"),
                "retrieval_status": orig_q.get("positive_status")
            }

    design_questions_full.append(item)

dataset = {
    "metadata": {
        "dataset_name": "MSE2-Design-60",
        "description": "60 Expert-Formulated Catalyst Design and Synthesis Questions for Heterogeneous Catalysis Benchmark (20 Papers x 3 Design Axes)",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "corpus_papers": 20,
        "questions_per_paper": 3,
        "total_design_questions": len(design_questions_full),
        "purpose": "Evaluates Question-Guided Schema Discovery and Relational Solving where each design challenge serves as an autonomous schema discovery and extraction prompt.",
        "scientific_axes": [
            "Catalyst Synthesis & Active Site Architecture Design",
            "Process Parameter & Performance/Selectivity Optimization",
            "Reaction Mechanism, Kinetic Barrier & Deactivation/Stability Engineering"
        ]
    },
    "design_questions": design_questions_full
}

OUT_PATH.write_text(json.dumps(dataset, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"✅ Successfully generated {len(design_questions_full)} Catalyst Design Questions at: {OUT_PATH.resolve()}")
