"""
eval_schema_stability.py

Scientific Schema Stability & Semantic Alignment Evaluator.
Computes quantitative stability metrics between independent schema discovery runs
and benchmarks schemas against reference human catalysis schemas.

Metrics computed:
1. Table-level stability: Exact Jaccard, Normalized/Fuzzy Jaccard, Dice coefficient.
2. Column-level stability: Precision, Recall, F1, Datatype agreement.
3. Relationship graph stability: Foreign-Key Edge overlap (precision, recall, Jaccard).
4. Domain Concept Coverage: Coverage of core catalysis pillars against catalysis reference schema.
5. Pairwise Stability Matrix across N runs (mean, std, min, max).
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import re
from typing import Any, Dict, List, Set, Tuple


# Core catalysis scientific concepts expected in an expert schema
CORE_CATALYSIS_CONCEPTS = {
    "Provenance & Evidence": [
        "paper", "evidence", "source", "doi", "citation", "provenance"
    ],
    "Catalyst Identity & Support": [
        "catalyst", "catalystcomponent", "catalystsample", "support", "framework", "zeolite", "material"
    ],
    "Active Sites & Phases": [
        "activesite", "activephase", "acidsite", "metalparticle", "site", "phase", "coordination"
    ],
    "Preparation & Synthesis": [
        "preparation", "synthesis", "calcination", "impregnation", "exchange", "treatment", "catalystpreparation"
    ],
    "Reaction & Feedstock": [
        "reaction", "feed", "reactant", "feedstock", "feedcomponent", "chemicalspecies", "participant", "species"
    ],
    "Experimental Performance & Measurement": [
        "measurement", "experiment", "condition", "experimentcondition", "conversion", "selectivity", "yield", "activity", "kinetic"
    ],
}


def normalize_identifier(name: str) -> str:
    """Normalize table or column name (snake_case, pluralization, case-insensitive)."""
    s = name.strip().lower()
    s = re.sub(r"[_\-\s]+", "", s)
    # Simple stemming for singular/plural
    if s.endswith("ies"):
        s = s[:-3] + "y"
    elif s.endswith("es") and not s.endswith("ses") and not s.endswith("tes"):
        s = s[:-2]
    elif s.endswith("s") and not s.endswith("ss") and not s.endswith("us") and not s.endswith("is"):
        s = s[:-1]
    return s


def extract_schema_tables(schema_dict: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Extract tables dictionary from various schema JSON formats."""
    if "schema" in schema_dict and isinstance(schema_dict["schema"], dict):
        schema_dict = schema_dict["schema"]
    
    tables_obj = schema_dict.get("tables", {})
    if isinstance(tables_obj, dict):
        return tables_obj
    elif isinstance(tables_obj, list):
        # List of table dicts with table_name
        res = {}
        for item in tables_obj:
            tname = item.get("table_name") or item.get("name")
            if tname:
                res[tname] = item
        return res
    return {}


def extract_relationships(schema_dict: Dict[str, Any]) -> List[Tuple[str, str]]:
    """Extract directed relationships (from_table, to_table)."""
    if "schema" in schema_dict and isinstance(schema_dict["schema"], dict):
        schema_dict = schema_dict["schema"]

    rels = schema_dict.get("relationships", [])
    edges = []
    for r in rels:
        if isinstance(r, dict):
            # Check format: "from": "Child.fk", "to": "Parent.pk"
            from_str = r.get("from") or r.get("from_table") or ""
            to_str = r.get("to") or r.get("to_table") or ""
            from_t = from_str.split(".")[0].strip() if "." in from_str else from_str.strip()
            to_t = to_str.split(".")[0].strip() if "." in to_str else to_str.strip()
            if from_t and to_t:
                edges.append((from_t, to_t))
    
    # Also inspect columns for references
    tables = extract_schema_tables(schema_dict)
    for tname, tinfo in tables.items():
        cols = tinfo.get("columns", {})
        if isinstance(cols, dict):
            for col_name, cinfo in cols.items():
                if isinstance(cinfo, dict):
                    ref = cinfo.get("references")
                    if ref and "." in ref:
                        target_t = ref.split(".")[0].strip()
                        if target_t:
                            edges.append((tname, target_t))
    return sorted(list(set(edges)))


def compute_table_overlap(tables_a: Dict[str, Any], tables_b: Dict[str, Any]) -> Dict[str, Any]:
    """Compute exact and normalized table overlap metrics."""
    set_a = set(tables_a.keys())
    set_b = set(tables_b.keys())
    
    # Exact matching
    exact_shared = set_a & set_b
    exact_union = set_a | set_b
    exact_jaccard = len(exact_shared) / len(exact_union) if exact_union else 1.0
    exact_dice = (2.0 * len(exact_shared)) / (len(set_a) + len(set_b)) if (len(set_a) + len(set_b)) else 1.0

    # Normalized matching
    norm_a = {normalize_identifier(k): k for k in set_a}
    norm_b = {normalize_identifier(k): k for k in set_b}
    
    norm_shared_keys = set(norm_a.keys()) & set(norm_b.keys())
    norm_union_keys = set(norm_a.keys()) | set(norm_b.keys())
    
    matched_pairs = [(norm_a[k], norm_b[k]) for k in norm_shared_keys]
    norm_jaccard = len(norm_shared_keys) / len(norm_union_keys) if norm_union_keys else 1.0
    norm_dice = (2.0 * len(norm_shared_keys)) / (len(norm_a) + len(norm_b)) if (len(norm_a) + len(norm_b)) else 1.0

    return {
        "count_a": len(set_a),
        "count_b": len(set_b),
        "exact_shared_count": len(exact_shared),
        "exact_shared_tables": sorted(list(exact_shared)),
        "exact_jaccard": round(exact_jaccard, 4),
        "exact_dice": round(exact_dice, 4),
        "normalized_shared_count": len(norm_shared_keys),
        "normalized_matched_pairs": matched_pairs,
        "normalized_jaccard": round(norm_jaccard, 4),
        "normalized_dice": round(norm_dice, 4),
        "only_in_a": sorted(list(set_a - set(p[0] for p in matched_pairs))),
        "only_in_b": sorted(list(set_b - set(p[1] for p in matched_pairs))),
    }


def compute_column_metrics(
    tables_a: Dict[str, Any], 
    tables_b: Dict[str, Any], 
    matched_table_pairs: List[Tuple[str, str]]
) -> Dict[str, Any]:
    """Compute column-level precision, recall, F1, and datatype agreement."""
    total_cols_a = 0
    total_cols_b = 0
    total_matched_cols = 0
    datatype_matches = 0
    per_table_stats = []

    for ta_name, tb_name in matched_table_pairs:
        ta_info = tables_a.get(ta_name, {})
        tb_info = tables_b.get(tb_name, {})

        cols_a = ta_info.get("columns", {}) if isinstance(ta_info.get("columns"), dict) else {}
        cols_b = tb_info.get("columns", {}) if isinstance(tb_info.get("columns"), dict) else {}

        total_cols_a += len(cols_a)
        total_cols_b += len(cols_b)

        norm_ca = {normalize_identifier(c): (c, cols_a[c]) for c in cols_a}
        norm_cb = {normalize_identifier(c): (c, cols_b[c]) for c in cols_b}

        common_norm_cols = set(norm_ca.keys()) & set(norm_cb.keys())
        total_matched_cols += len(common_norm_cols)

        t_dt_match = 0
        for ckey in common_norm_cols:
            type_a = str(norm_ca[ckey][1].get("type", "")).lower()
            type_b = str(norm_cb[ckey][1].get("type", "")).lower()
            if type_a == type_b and type_a != "":
                datatype_matches += 1
                t_dt_match += 1

        t_prec = len(common_norm_cols) / len(cols_b) if cols_b else 0.0
        t_rec = len(common_norm_cols) / len(cols_a) if cols_a else 0.0
        t_f1 = (2 * t_prec * t_rec) / (t_prec + t_rec) if (t_prec + t_rec) else 0.0

        per_table_stats.append({
            "table_pair": f"{ta_name} <-> {tb_name}",
            "cols_a": len(cols_a),
            "cols_b": len(cols_b),
            "matched_cols": len(common_norm_cols),
            "precision": round(t_prec, 4),
            "recall": round(t_rec, 4),
            "f1": round(t_f1, 4),
            "datatype_agreement": round(t_dt_match / len(common_norm_cols), 4) if common_norm_cols else 1.0,
        })

    precision = total_matched_cols / total_cols_b if total_cols_b else 0.0
    recall = total_matched_cols / total_cols_a if total_cols_a else 0.0
    f1 = (2 * precision * recall) / (precision + recall) if (precision + recall) else 0.0
    dt_rate = datatype_matches / total_matched_cols if total_matched_cols else 1.0

    return {
        "total_columns_a": total_cols_a,
        "total_columns_b": total_cols_b,
        "total_matched_columns": total_matched_cols,
        "column_precision": round(precision, 4),
        "column_recall": round(recall, 4),
        "column_f1": round(f1, 4),
        "datatype_agreement_rate": round(dt_rate, 4),
        "per_table_stats": per_table_stats,
    }


def compute_relationship_metrics(
    rels_a: List[Tuple[str, str]], 
    rels_b: List[Tuple[str, str]]
) -> Dict[str, Any]:
    """Compute FK relationship edge overlap metrics."""
    set_a = set(rels_a)
    set_b = set(rels_b)

    exact_shared = set_a & set_b
    exact_union = set_a | set_b
    exact_jaccard = len(exact_shared) / len(exact_union) if exact_union else 1.0

    norm_a = {(normalize_identifier(u), normalize_identifier(v)) for u, v in set_a}
    norm_b = {(normalize_identifier(u), normalize_identifier(v)) for u, v in set_b}

    norm_shared = norm_a & norm_b
    norm_union = norm_a | norm_b
    norm_jaccard = len(norm_shared) / len(norm_union) if norm_union else 1.0

    prec = len(norm_shared) / len(norm_b) if norm_b else 0.0
    rec = len(norm_shared) / len(norm_a) if norm_a else 0.0
    f1 = (2 * prec * rec) / (prec + rec) if (prec + rec) else 0.0

    return {
        "edge_count_a": len(set_a),
        "edge_count_b": len(set_b),
        "shared_edges_count": len(norm_shared),
        "relationship_precision": round(prec, 4),
        "relationship_recall": round(rec, 4),
        "relationship_f1": round(f1, 4),
        "relationship_jaccard": round(norm_jaccard, 4),
        "normalized_shared_edges": [f"{u} -> {v}" for u, v in norm_shared],
    }


def compute_concept_coverage(tables: Dict[str, Any]) -> Dict[str, Any]:
    """Check how many core catalysis domain concepts are represented in the schema."""
    t_names_norm = [normalize_identifier(t) for t in tables.keys()]
    
    # Also collect column names for deeper coverage
    col_names_norm = []
    for tinfo in tables.values():
        cols = tinfo.get("columns", {})
        if isinstance(cols, dict):
            col_names_norm.extend([normalize_identifier(c) for c in cols.keys()])

    all_tokens = set(t_names_norm + col_names_norm)

    concept_results = {}
    covered_count = 0

    for concept_name, keywords in CORE_CATALYSIS_CONCEPTS.items():
        found = False
        matching_terms = []
        for kw in keywords:
            for token in all_tokens:
                if kw in token:
                    found = True
                    matching_terms.append(token)
        if found:
            covered_count += 1
            concept_results[concept_name] = {
                "covered": True,
                "matches": sorted(list(set(matching_terms)))[:5]
            }
        else:
            concept_results[concept_name] = {
                "covered": False,
                "matches": []
            }

    coverage_score = covered_count / len(CORE_CATALYSIS_CONCEPTS)
    return {
        "total_concepts": len(CORE_CATALYSIS_CONCEPTS),
        "covered_concepts": covered_count,
        "coverage_score": round(coverage_score, 4),
        "concept_details": concept_results,
    }


def compare_two_schemas(schema_a_path: Path, schema_b_path: Path) -> Dict[str, Any]:
    """Run comprehensive pairwise stability comparison between two schema files."""
    data_a = json.loads(schema_a_path.read_text(encoding="utf-8"))
    data_b = json.loads(schema_b_path.read_text(encoding="utf-8"))

    tables_a = extract_schema_tables(data_a)
    tables_b = extract_schema_tables(data_b)

    rels_a = extract_relationships(data_a)
    rels_b = extract_relationships(data_b)

    table_metrics = compute_table_overlap(tables_a, tables_b)
    col_metrics = compute_column_metrics(tables_a, tables_b, table_metrics["normalized_matched_pairs"])
    rel_metrics = compute_relationship_metrics(rels_a, rels_b)

    cov_a = compute_concept_coverage(tables_a)
    cov_b = compute_concept_coverage(tables_b)

    # Composite stability index: 40% Table Jaccard + 35% Column F1 + 25% Rel Jaccard
    composite_stability = (
        0.40 * table_metrics["normalized_jaccard"] +
        0.35 * col_metrics["column_f1"] +
        0.25 * rel_metrics["relationship_jaccard"]
    )

    return {
        "comparison_pair": {
            "schema_a": schema_a_path.name,
            "schema_b": schema_b_path.name,
        },
        "composite_stability_score": round(composite_stability, 4),
        "table_metrics": table_metrics,
        "column_metrics": col_metrics,
        "relationship_metrics": rel_metrics,
        "domain_coverage_a": cov_a,
        "domain_coverage_b": cov_b,
    }


def run_multi_run_matrix(schema_files: List[Path]) -> Dict[str, Any]:
    """Compute complete N x N pairwise stability matrix across multiple schema runs."""
    n = len(schema_files)
    if n < 2:
        raise ValueError("Must provide at least 2 schema files for stability matrix.")

    names = [f.name for f in schema_files]
    matrix_jaccard = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    matrix_col_f1 = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    matrix_rel_jaccard = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    matrix_composite = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]

    pair_details = []
    composite_scores = []
    table_jaccards = []
    column_f1s = []

    for i in range(n):
        for j in range(i + 1, n):
            cmp = compare_two_schemas(schema_files[i], schema_files[j])
            t_j = cmp["table_metrics"]["normalized_jaccard"]
            c_f = cmp["column_metrics"]["column_f1"]
            r_j = cmp["relationship_metrics"]["relationship_jaccard"]
            comp = cmp["composite_stability_score"]

            matrix_jaccard[i][j] = matrix_jaccard[j][i] = t_j
            matrix_col_f1[i][j] = matrix_col_f1[j][i] = c_f
            matrix_rel_jaccard[i][j] = matrix_rel_jaccard[j][i] = r_j
            matrix_composite[i][j] = matrix_composite[j][i] = comp

            composite_scores.append(comp)
            table_jaccards.append(t_j)
            column_f1s.append(c_f)

            pair_details.append({
                "pair": f"{schema_files[i].stem} vs {schema_files[j].stem}",
                "composite_stability": comp,
                "table_jaccard": t_j,
                "column_f1": c_f,
                "rel_jaccard": r_j,
            })

    def calc_stats(arr):
        if not arr:
            return {"mean": 0.0, "std": 0.0, "min": 0.0, "max": 0.0}
        m = sum(arr) / len(arr)
        variance = sum((x - m) ** 2 for x in arr) / len(arr)
        return {
            "mean": round(m, 4),
            "std": round(math.sqrt(variance), 4),
            "min": round(min(arr), 4),
            "max": round(max(arr), 4),
        }

    return {
        "file_names": names,
        "pair_count": len(composite_scores),
        "overall_stability_stats": calc_stats(composite_scores),
        "table_jaccard_stats": calc_stats(table_jaccards),
        "column_f1_stats": calc_stats(column_f1s),
        "matrix_composite": matrix_composite,
        "matrix_table_jaccard": matrix_jaccard,
        "pairwise_comparisons": pair_details,
    }


def render_markdown_report(res: Dict[str, Any]) -> str:
    """Generate professional scientific markdown summary for papers/reports."""
    lines = []
    lines.append("# Empirical Evaluation of Relational Schema Stability\n")

    if "overall_stability_stats" in res:
        # Multi-run report
        stats = res["overall_stability_stats"]
        t_stats = res["table_jaccard_stats"]
        c_stats = res["column_f1_stats"]
        lines.append("## Multi-Run Pairwise Stability Summary\n")
        lines.append(f"- **Evaluated Runs:** {len(res['file_names'])} independent discovery outputs")
        lines.append(f"- **Total Pairwise Comparisons:** {res['pair_count']}")
        lines.append(f"- **Mean Composite Stability:** **{stats['mean']:.4f}** (±{stats['std']:.4f}) [Min: {stats['min']:.4f}, Max: {stats['max']:.4f}]")
        lines.append(f"- **Mean Table Jaccard:** **{t_stats['mean']:.4f}** (±{t_stats['std']:.4f})")
        lines.append(f"- **Mean Column F1:** **{c_stats['mean']:.4f}** (±{c_stats['std']:.4f})\n")

        lines.append("### Pairwise Stability Breakdown\n")
        lines.append("| Run Pair | Composite Score | Table Jaccard | Column F1 | Relationship Jaccard |")
        lines.append("| :--- | :---: | :---: | :---: | :---: |")
        for p in res["pairwise_comparisons"]:
            lines.append(f"| `{p['pair']}` | **{p['composite_stability']:.4f}** | {p['table_jaccard']:.4f} | {p['column_f1']:.4f} | {p['rel_jaccard']:.4f} |")
        lines.append("")

    else:
        # Single pair report
        p = res["comparison_pair"]
        tm = res["table_metrics"]
        cm = res["column_metrics"]
        rm = res["relationship_metrics"]
        lines.append(f"## Pairwise Comparison: `{p['schema_a']}` vs `{p['schema_b']}`\n")
        lines.append(f"- **Composite Stability Index:** **{res['composite_stability_score']:.4f}**")
        lines.append(f"- **Table Jaccard (Normalized):** **{tm['normalized_jaccard']:.4f}** (Shared: {tm['normalized_shared_count']}/{tm['count_a']}+{tm['count_b']})")
        lines.append(f"- **Column F1:** **{cm['column_f1']:.4f}** (Precision: {cm['column_precision']:.4f}, Recall: {cm['column_recall']:.4f})")
        lines.append(f"- **Datatype Agreement:** **{cm['datatype_agreement_rate'] * 100:.1f}%**")
        lines.append(f"- **Relationship Graph Jaccard:** **{rm['relationship_jaccard']:.4f}** (Shared FK Edges: {rm['shared_edges_count']})\n")

        lines.append("### Domain Concept Coverage\n")
        ca = res["domain_coverage_a"]
        cb = res["domain_coverage_b"]
        lines.append(f"- Schema A Coverage: **{ca['coverage_score']*100:.1f}%** ({ca['covered_concepts']}/{ca['total_concepts']} concepts)")
        lines.append(f"- Schema B Coverage: **{cb['coverage_score']*100:.1f}%** ({cb['covered_concepts']}/{cb['total_concepts']} concepts)\n")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Evaluate Schema Stability across discovery runs.")
    parser.add_argument("--schema-a", type=Path, help="Path to first schema JSON")
    parser.add_argument("--schema-b", type=Path, help="Path to second schema JSON")
    parser.add_argument("--runs-dir", type=Path, help="Directory containing multiple schema JSONs for N x N matrix")
    parser.add_argument("--pattern", type=str, default="*.json", help="Glob pattern for runs-dir")
    parser.add_argument("--out", type=Path, help="Output JSON path for evaluation results")
    parser.add_argument("--report", type=Path, help="Output Markdown report path")

    args = parser.parse_args()

    if args.runs_dir:
        files = sorted(list(args.runs_dir.glob(args.pattern)))
        # Filter out non-schema JSONs if needed
        valid_files = []
        for f in files:
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
                tables = extract_schema_tables(d)
                if len(tables) >= 3:
                    valid_files.append(f)
            except Exception:
                continue

        if len(valid_files) < 2:
            print(f"Error: Found fewer than 2 valid schema files in {args.runs_dir}")
            sys.exit(1)

        print(f"Evaluating multi-run schema stability across {len(valid_files)} schemas...")
        results = run_multi_run_matrix(valid_files)

    elif args.schema_a and args.schema_b:
        print(f"Comparing schemas: {args.schema_a.name} vs {args.schema_b.name}...")
        results = compare_two_schemas(args.schema_a, args.schema_b)

    else:
        print("Error: Specify either (--schema-a and --schema-b) or --runs-dir.")
        sys.exit(1)

    # Print summary to console
    md_report = render_markdown_report(results)
    print("\n" + md_report)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"✅ Saved results JSON: {args.out}")

    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(md_report, encoding="utf-8")
        print(f"✅ Saved report Markdown: {args.report}")


if __name__ == "__main__":
    main()

