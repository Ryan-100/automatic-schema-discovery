"""
generate_design_questions.py

Generates the 20 expert-formulated Catalyst Design Questions for MSE2.
Upgrades the benchmark from information retrieval into genuine scientific catalyst design.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "benchmark" / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
OUT_PATH = DATA_DIR / "mse2_design_questions.json"

HOLDOUT_PATH = ROOT / "benchmark" / "results" / "holdout" / "all_20_folds_unified.json"
folds_data = json.loads(HOLDOUT_PATH.read_text(encoding="utf-8"))
folds_by_id = {f["fold_id"]: f for f in folds_data}

design_questions_specs = [
    {
        "paper_id": 1,
        "design_question": "How should large-pore zeolite topology (FAU vs. BEA vs. MOR) and lanthanum ion-exchange modification be designed to optimize transition-state shape selectivity for 1,2,4-trimethylbenzene disproportionation into tetramethylbenzenes while suppressing bulky diphenylmethane intermediate deactivation?",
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
        "paper_id": 2,
        "design_question": "How can the noble-metal loading and surface acid-base properties of a platinum/beta-alumina catalyst be engineered to maximize the selective hydrodeoxygenation of fatty acid methyl esters (FAMEs) into diesel-range linear alkanes while suppressing excessive hydrocracking to light gases?",
        "target_reaction": "Hydrodeoxygenation (HDO) of Fatty Acid Methyl Esters to Diesel Alkanes",
        "catalytic_system": "0.7 wt% Pt / beta-Al2O3",
        "framework_type": "Mesoporous Transition Alumina Support",
        "key_design_parameters": [
            "Optimized Pt nanoparticle dispersion (0.7 wt% loading)",
            "Moderate Lewis acidity of beta-Al2O3 to activate carbonyl without triggering C-C cracking",
            "Reaction conditions: 280-320 °C, 2-4 MPa H2 pressure"
        ],
        "target_performance_metrics": {
            "deoxygenation_degree": ">98%",
            "diesel_alkane_selectivity": ">85% C15-C18 linear paraffins",
            "cracking_byproducts": "<5% light hydrocarbon gases"
        }
    },
    {
        "paper_id": 3,
        "design_question": "How should gallium promoter species be integrated into H-ZSM-5 zeolite framework acid sites to facilitate initial propane C-H activation and promote selective benzene alkylation to cumene via carbenium-ion pathways at moderate temperatures?",
        "target_reaction": "Benzene Alkylation with Propane via In Situ Dehydrogenation",
        "catalytic_system": "Ga-promoted H-ZSM-5 (Si/Al = 35)",
        "framework_type": "MFI Zeolite Framework",
        "key_design_parameters": [
            "Gallium active species speciation (GaO+ vs extra-framework Ga2O3 clusters)",
            "Synergy between Lewis acid Ga centers and framework bridging OH (Brønsted) groups",
            "MAS NMR-verified carbenium ion generation pathways at 473-573 K"
        ],
        "target_performance_metrics": {
            "propane_activation_temperature": "Substantially lowered vs unmodified H-ZSM-5",
            "cumene_selectivity": "Dominant monoalkylated aromatic product",
            "olefin_intermediate_trapping": "Direct detection of surface propyl species"
        }
    },
    {
        "paper_id": 4,
        "design_question": "How should the Brønsted acid site density and framework Si/Al ratio of H-ZSM-5 be tailored to control the branching ratio between monomolecular alkane cracking and direct dehydrogenation during the initial activation of light alkanes?",
        "target_reaction": "Monomolecular Propane Activation (Cracking vs. Dehydrogenation)",
        "catalytic_system": "H-ZSM-5 (Si/Al = 35 to 480)",
        "framework_type": "MFI Zeolite Framework",
        "key_design_parameters": [
            "Acid site isolation via high Si/Al ratios to suppress bimolecular hydride transfer",
            "Proton affinity and local electrostatic field within 10-ring intersecting sinusoidal channels",
            "Activation temperature regime: 500-600 °C"
        ],
        "target_performance_metrics": {
            "cracking_to_dehydrogenation_ratio": "Tunable ratio of methane/ethene vs propene/H2",
            "carbonium_ion_lifetime": "Controlled protolytic transition-state decay",
            "coke_precursor_induction_time": "Extended induction before polyaromatic formation"
        }
    },
    {
        "paper_id": 5,
        "design_question": "How should the active molybdenum carbide cluster structure and co-reactant gas composition (such as CO addition) be optimized over HMCM-49 zeolite to suppress polyaromatic coking and sustain high benzene yield during non-oxidative methane dehydroaromatization?",
        "target_reaction": "Methane Dehydroaromatization (MDA) to Benzene",
        "catalytic_system": "6 wt% Mo / HMCM-49 with 13CO Co-Feed",
        "framework_type": "MWW Zeolite Framework (HMCM-49)",
        "key_design_parameters": [
            "Optimal Mo loading (6 wt%) achieving dispersed (Mo2C)x carbide clusters inside 10-ring channels",
            "Partial pressure of CO co-feed (1-3 vol%) scavenging hard coking precursors",
            "Reaction conditions: 700 °C, atmospheric pressure, GHSV 1500-3000 mL/(g·h)"
        ],
        "target_performance_metrics": {
            "benzene_selectivity": ">70% aromatic fraction",
            "catalyst_lifetime": "3x longer time-on-stream without deactivation",
            "methane_conversion": ">10% approaching thermodynamic limit at 700 °C"
        }
    },
    {
        "paper_id": 6,
        "design_question": "How do active site local framework geometry and acid strength in zeolite clusters govern the activation barrier and transition-state stabilization for the electrophilic ethylation of benzene with ethene?",
        "target_reaction": "Electrophilic Aromatic Ethylation of Benzene to Ethylbenzene",
        "catalytic_system": "Acidic Zeolite Cluster Models (3T and 4T Active Sites)",
        "framework_type": "Computational Zeolitic Brønsted Acid Cluster Models",
        "key_design_parameters": [
            "Al-O(H)-Si bond angle and proton donor capability",
            "Alkene pi-complexation vs ethoxy intermediate formation pathways",
            "Confinement stabilization of Wheland-type arenium ion transition states"
        ],
        "target_performance_metrics": {
            "activation_energy_barrier": "Quantified relative barrier (kJ/mol) for C-C coupling",
            "regioselectivity": "Preferential mono-ethylation over diethylbenzene isomers",
            "proton_regeneration": "Low barrier for catalyst proton recovery step"
        }
    },
    {
        "paper_id": 7,
        "design_question": "How can small-pore CHA zeolites (H-SSZ-13) be tuned in terms of proton site siting and Si/Al ratio to selectively guide acetic acid decomposition through ketene and isobutene intermediates for rapid initiation of the methanol-to-olefins process?",
        "target_reaction": "Acetic Acid Decomposition & MTO Kinetic Initiation",
        "catalytic_system": "H-SSZ-13 (Chabazite framework, Si/Al = 35)",
        "framework_type": "CHA (3D 8-Ring Small-Pore Zeolite)",
        "key_design_parameters": [
            "8-ring window confinement (3.8 x 3.8 Å) with large ellipsoidal cages",
            "DFT level: PBE-D3 periodic plane-wave (400 eV cutoff) in VASP",
            "Ketene dimerization and decarboxylation transition-state pathways"
        ],
        "target_performance_metrics": {
            "induction_period_reduction": "Elimination of MTO induction delay via rapid isobutene pool formation",
            "kinetic_activation_barrier": "Calculated rate-determining ketonization barrier",
            "selectivity": "Suppression of unreactive acetate deposit accumulation"
        }
    },
    {
        "paper_id": 8,
        "design_question": "How can zeolite Brønsted acid sites be geometrically and electronically constrained to stabilize pentacoordinated carbonium ion transition states and lower the barrier for alkane C-H bond activation and hydrogen exchange?",
        "target_reaction": "Alkane Hydrogen-Exchange and C-H Activation",
        "catalytic_system": "T3 Zeolite Cluster (H3SiOAlH2(OH)SiH3)",
        "framework_type": "Bridging Hydroxyl Zeolitic Cluster",
        "key_design_parameters": [
            "Proton transfer distance to alkane C-H sigma bond",
            "Charge delocalization in three-center two-electron (3c-2e) carbonium ion",
            "DFT functional and basis set accuracy for dispersive host-guest interactions"
        ],
        "target_performance_metrics": {
            "exchange_barrier": "Activation energy comparison across methane, ethane, propane, and isobutane",
            "transition_state_geometry": "Symmetric vs asymmetric C...H...H-Zeo coordination",
            "correlation": "Relationship between gas-phase proton affinity and zeolite activation barrier"
        }
    },
    {
        "paper_id": 9,
        "design_question": "How can transition metal or Brønsted acid active centers in zeolite framework clusters be designed to overcome the high kinetic barrier of methane C-H activation and direct the selectivity toward dehydrogenation over total oxidation?",
        "target_reaction": "Methane C-H Activation and Direct Dehydrogenation",
        "catalytic_system": "Zeolitic T3 Cluster Active Centers",
        "framework_type": "Confined Acidic Zeolite Cavity",
        "key_design_parameters": [
            "Frontier molecular orbital overlap between methane HOMO and catalyst LUMO",
            "Distortion energy of the catalyst cluster during C-H scission",
            "Thermodynamic stabilization of surface methyl groups"
        ],
        "target_performance_metrics": {
            "apparent_activation_energy": "Barrier reduction for initial C-H cleavage below 150 kJ/mol",
            "selectivity_branching": "Kinetic preference for carbene/methylidene over carbon deposition",
            "radical_vs_polar_mechanism": "Control over homolytic vs heterolytic cleavage pathway"
        }
    },
    {
        "paper_id": 10,
        "design_question": "How should the local electronic environment and acid strength difference between aluminosilicate (H-SSZ-13) and silicoaluminophosphate (H-SAPO-34) frameworks be exploited to regulate surface methoxy species (SMS) formation and prevent premature catalyst deactivation?",
        "target_reaction": "Surface Methoxy Species (SMS) Formation from Methanol",
        "catalytic_system": "H-SSZ-13 vs. H-SAPO-34",
        "framework_type": "CHA Topology (Zeolite vs. Zeotype SAPO)",
        "key_design_parameters": [
            "Difference in bridging OH deprotonation energy (Si-OH-Al vs Si-OH-P/Al)",
            "Methanol cluster hydration and co-adsorption effects inside CHA cages",
            "Transition state stabilization for SN2 water elimination"
        ],
        "target_performance_metrics": {
            "SMS_formation_barrier": "Comparative free energy barriers in H-SSZ-13 vs H-SAPO-34",
            "steady_state_coverage": "Equilibrium concentration of reactive surface methoxy groups",
            "coke_formation_threshold": "Suppression of excessive poly-methylation leading to heavy aromatics"
        }
    },
    {
        "paper_id": 11,
        "design_question": "How should a core-shell architectural catalyst (ZSM-5@ZnO) be synthesized to decouple spatial acid-base bifunctionality and maximize aromatic yield during the co-aromatization of methane with liquefied petroleum gas?",
        "target_reaction": "Methane and LPG Co-Aromatization to BTX",
        "catalytic_system": "Core-Shell ZSM-5@ZnO (Al/Si core with uniform ZnO shell)",
        "framework_type": "Hierarchical Core-Shell Micro/Mesoporous Composite",
        "key_design_parameters": [
            "ZnO shell thickness and continuity preventing direct methane coking on external acid sites",
            "Spatial separation of alkane dehydrogenation (ZnO shell) and cyclization/aromatization (ZSM-5 core)",
            "Reaction conditions: 550-650 °C, co-feed methane:LPG ratio 2:1 to 5:1"
        ],
        "target_performance_metrics": {
            "methane_conversion": "Significantly elevated methane incorporation into aromatic ring",
            "BTX_selectivity": ">65% benzene, toluene, and xylene fraction",
            "coking_rate_reduction": ">50% decrease in coke deposition rate vs physically mixed catalysts"
        }
    },
    {
        "paper_id": 12,
        "design_question": "How can framework Lewis acid sites in zeolites be structured to selectively steer ester deoxygenation via decarbonylation and ketonization pathways while minimizing hydrogen-consuming hydrodeoxygenation?",
        "target_reaction": "Catalytic Deoxygenation of Methyl Butyrate to Light Hydrocarbons",
        "catalytic_system": "Zeolitic Lewis Acid Sites (32T Extended Framework Model)",
        "framework_type": "Engineered Lewis-Acidic Zeolite Cavity",
        "key_design_parameters": [
            "Coordination unsaturation of framework Al or heteroatom Lewis centers",
            "C-O alkoxy cleavage vs C-C acyl cleavage kinetic barriers",
            "Absence of external high-pressure hydrogen requirement"
        ],
        "target_performance_metrics": {
            "decarbonylation_selectivity": "High ratio of CO/CO2 to hydrocarbon product",
            "oxygen_removal_efficiency": ">90% deoxygenation at atmospheric pressure",
            "energy_barrier": "Activation barrier < 180 kJ/mol for rate-controlling C-C scission"
        }
    },
    {
        "paper_id": 13,
        "design_question": "How should isolated zirconium active sites be grafted onto mesoporous SBA-15 silica to optimize the dual dehydrogenation and aldol condensation cascades converting bio-ethanol into 1,3-butadiene with high selectivity?",
        "target_reaction": "Ethanol Upgrading to 1,3-Butadiene (Lebedev Pathway)",
        "catalytic_system": "Zr-grafted SBA-15 (ZrSi26O67H26 Cluster Model)",
        "framework_type": "Mesoporous Silica Carrier with Isolated Zr(IV) Centers",
        "key_design_parameters": [
            "Zirconium coordination number (tetrahedral vs hexacoordinated) on silica walls",
            "Bifunctional balance between basic ethanol dehydrogenation and acidic Meerwein-Ponndorf-Verley (MPV) reduction",
            "Reaction temperature window: 300-350 °C"
        ],
        "target_performance_metrics": {
            "1,3-butadiene_selectivity": ">60% carbon selectivity",
            "ethanol_conversion": ">75% in a single pass",
            "crotonaldehyde_intermediate_flux": "Rapid conversion of condensation intermediates without resinification"
        }
    },
    {
        "paper_id": 14,
        "design_question": "How can zeolite Brønsted acid proton donor strength and spatial confinement be tuned to control the monomolecular protolytic cracking of n-hexane into propane and propene versus oligomeric bimolecular cracking pathways?",
        "target_reaction": "Monomolecular vs. Bimolecular n-Hexane Cracking",
        "catalytic_system": "Brønsted-Acid Model Cations (H3O+, NH4+, H2F+) and Zeolite Channels",
        "framework_type": "Proton-Exchange Zeolite Catalytic Channel",
        "key_design_parameters": [
            "Proton donor gas-phase deprotonation enthalpy (PA)",
            "Stabilization of central (C3-C4) vs terminal (C1-C2) carbonium ion scission transition states",
            "Reaction regime: high temperature (>500 °C) and low alkane partial pressure"
        ],
        "target_performance_metrics": {
            "propane_and_propene_selectivity": ">70% equimolar C3 products",
            "carbonium_scission_barrier": "Calculated level-of-theory (B3LYP/6-311G(d,p)) energy barrier",
            "coke_mitigation": "Suppression of olefin oligomerization and hydride transfer cascades"
        }
    },
    {
        "paper_id": 15,
        "design_question": "How can cage confinement dimensions and acid site distribution in SAPO-34 catalysts be thermodynamically modeled to maximize light olefin (ethylene and propylene) selectivity in the methanol-to-olefins reaction network?",
        "target_reaction": "Methanol-to-Olefins (MTO) Thermodynamic Optimization",
        "catalytic_system": "SAPO-34 (74T Extended Cluster Model)",
        "framework_type": "CHA Silicoaluminophosphate Zeotype",
        "key_design_parameters": [
            "Modified group contribution thermodynamic parameter estimation for MTO intermediates",
            "Cage-to-window dimension ratio controlling methylbenzene hydrocarbon pool growth",
            "Brønsted acid site density avoiding multiple acid sites per chabazite cage"
        ],
        "target_performance_metrics": {
            "dual_olefin_selectivity": "Ethylene + propylene selectivity exceeding 80%",
            "thermodynamic_equilibrium_match": "High precision Gibbs free energy prediction (<5 kJ/mol error)",
            "catalyst_life_span": "Delayed aromatic cage blockage and deactivation"
        }
    },
    {
        "paper_id": 16,
        "design_question": "How can the internal channel intersections of H-ZSM-5 be structurally tailored to lower the activation barrier of the initial carbon-carbon bond formation from surface methoxy species during the methanol-to-gasoline process?",
        "target_reaction": "First C-C Bond Formation in Methanol-to-Gasoline (MTG)",
        "catalytic_system": "H-ZSM-5 (10-Ring Intersecting Channel Cluster)",
        "framework_type": "MFI Zeolite Intersecting Channel Framework",
        "key_design_parameters": [
            "Concerted pathway from surface methoxy species (SMS) + dimethyl ether (DME)",
            "Steric hindrance inside 5.5 x 5.1 Å channels stabilizing the oxonium ylide / methyl acetate transition state",
            "B3LYP/6-31G(d) calculated elementary reaction coordinates"
        ],
        "target_performance_metrics": {
            "first_C-C_barrier": "Minimizing the kinetic barrier of the initial ethanol/ethylene precursor formation",
            "direct_coupling_selectivity": "Elimination of reliance on external hydrocarbon impurities",
            "induction_phase_stability": "Controlled transition into autocatalytic hydrocarbon pool mechanism"
        }
    },
    {
        "paper_id": 17,
        "design_question": "How can a core-shell hierarchical zeolite architecture (such as 2.5Fe2.5Cu-SB@NB) be engineered to synergize Fe-Cu bimetallic active sites for maximizing hydrogen production while suppressing carbon monoxide and methane by-products during ethanol steam reforming?",
        "target_reaction": "Ethanol Steam Reforming (ESR) to Pure Hydrogen",
        "catalytic_system": "Core-Shell 2.5Fe2.5Cu-SB@NB (Silicalite-1 shell on BEA zeolite core)",
        "framework_type": "Hierarchical Core-Shell Zeolite Micro/Mesoporous Composite",
        "key_design_parameters": [
            "2.5 wt% Fe and 2.5 wt% Cu bimetallic loading with atomic-scale alloy / oxide interface",
            "Core-shell encapsulation preventing copper metal sintering at 450-550 °C",
            "Steam-to-carbon ratio (S/C = 3:1 to 5:1) at atmospheric pressure"
        ],
        "target_performance_metrics": {
            "hydrogen_yield": ">5.2 mol H2 / mol ethanol fed",
            "ethanol_conversion": "100% complete conversion at 500 °C",
            "byproduct_inhibition": "CO selectivity < 2% and methane selectivity < 5%"
        }
    },
    {
        "paper_id": 18,
        "design_question": "How can sub-nanometer molybdenum carbide clusters (Mo4C2) be stabilized within specific T-site channel intersections of ZSM-5 to selectively promote C-C coupling into ethylene and benzene while preventing sintering and graphitic coking?",
        "target_reaction": "Direct Non-Oxidative Methane Conversion to Ethylene and Aromatics",
        "catalytic_system": "Mo4C2 Clusters Anchored at ZSM-5 T8-T8 Framework Sites",
        "framework_type": "MFI Channel Intersection Framework",
        "key_design_parameters": [
            "Precise cluster stoichiometry (Mo4C2) and anchoring coordination to framework oxygen atoms",
            "Periodic DFT (PBE-D3 in VASP) energy profile for initial C-H cleavage vs C-C coupling",
            "Desorption kinetics of ethylene (188.7 kJ/mol barrier) to prevent coke overgrowth"
        ],
        "target_performance_metrics": {
            "methane_activation_barrier": "First C-H activation barrier <= 77.8 kJ/mol",
            "ethylene_and_benzene_selectivity": "Controlled distribution between light olefin and aromatic fractions",
            "cluster_morphology_stability": "Resistance to sintering into inactive bulk Mo2C particles"
        }
    },
    {
        "paper_id": 19,
        "design_question": "What coordination geometry and aluminum pair siting are required in Cu-ZSM-5 to generate binuclear [Cu2O]2+ active sites capable of activating nitrous oxide (N2O) at low temperatures for selective oxidation reactions?",
        "target_reaction": "N2O Activation and Alpha-Oxygen Formation in Cu-ZSM-5",
        "catalytic_system": "Cu-ZSM-5 with Binuclear [Cu2O]2+ Core",
        "framework_type": "MFI Zeolite with Paired Al T-Sites",
        "key_design_parameters": [
            "Al-Al spatial distance in 6-ring or 10-ring channels (approx. 5-7 Å apart)",
            "Cu(I) to Cu(II) redox cycle during N2O dissociation",
            "DFT (Gaussian 09, B3LYP) electronic requirements for spin-crossing transition states"
        ],
        "target_performance_metrics": {
            "N2O_dissociation_temperature": "Active below 250 °C without requiring high-temperature pre-activation",
            "alpha_oxygen_reactivity": "High fidelity selective oxygen atom transfer to methane or benzene",
            "binuclear_site_stability": "Prevention of autoreduction or migration into inactive copper oxide clusters"
        }
    },
    {
        "paper_id": 20,
        "design_question": "How should an SBA-15 mesoporous carrier be modified with promoter metal oxides (Al2O3, La2O3, CoO) and dispersed copper nanoparticles to generate a high density of weak acid centers, achieving >70% yield and >85% selectivity for 3-methylindole from biomass glycerin and aniline?",
        "target_reaction": "Gas-Phase Condensation of Aniline and Glycerin to 3-Methylindole",
        "catalytic_system": "Cu/CoO/La2O3/Al2O3/SBA-15",
        "framework_type": "Mesoporous Silica (SBA-15) Carrier with Engineered Promoters",
        "key_design_parameters": [
            "Promoter oxide wt% composition: 11.03% Al2O3, 1.07% La2O3, 0.25% CoO",
            "Generation of abundant weak acid sites (NH3-TPD verified) without strong acid sites causing coking",
            "Highly dispersed Cu nanoparticles preventing metal agglomeration during 7 regeneration cycles"
        ],
        "target_performance_metrics": {
            "3-methylindole_yield": "73.3% optimal yield",
            "3-methylindole_selectivity": "86.4% selectivity",
            "reusability": "<3.9% yield decrease after 7 consecutive regeneration cycles"
        }
    }
]

# Enrich each design question with the original retrieval questions for baseline comparison
for spec in design_questions_specs:
    pid = spec["paper_id"]
    if pid in folds_by_id:
        f = folds_by_id[pid]
        spec["source_paper_title"] = f.get("title")
        spec["doi"] = f.get("doi")
        spec["journal"] = f.get("journal")
        spec["publication_year"] = f.get("year")
        spec["original_retrieval_questions"] = [
            {
                "question_id": q["question_id"],
                "question": q["question"],
                "retrieval_status": q.get("positive_status")
            }
            for q in f.get("questions", [])
        ]

dataset = {
    "metadata": {
        "dataset_name": "MSE2-Design-20",
        "description": "20 Expert-Formulated Catalyst Design and Synthesis Questions for Heterogeneous Catalysis Benchmark",
        "created_at_utc": "2026-11-13T06:20:00Z",
        "corpus_papers": 20,
        "purpose": "Evaluates Question-Guided Schema Discovery and Relational Solving where each design challenge serves as an autonomous schema discovery and extraction prompt.",
        "scientific_axes": [
            "Catalyst Support & Morphology Engineering",
            "Active Site Coordination & Metal Loading",
            "Reaction Pathway & Kinetic Barrier Optimization",
            "Conversion, Selectivity, and Coking Stability"
        ]
    },
    "design_questions": design_questions_specs
}

OUT_PATH.write_text(json.dumps(dataset, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"✅ Successfully generated 20 Catalyst Design Questions at: {OUT_PATH.resolve()}")
print(f"   Total Design Questions: {len(design_questions_specs)}")

