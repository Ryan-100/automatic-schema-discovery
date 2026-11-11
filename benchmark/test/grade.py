"""Grade naive_llm Gemini runs for stability and dataset-level schema alignment.

Run from any directory with:
    python benchmark/test/grade.py

The script expects the project layout used by the benchmark and exactly three
Gemini output folders per dataset: mse1_run1..3 and mse2_run1..3.
"""

import json
import re
import statistics
from collections import Counter
from itertools import combinations
from pathlib import Path


SCRIPT_PATH = Path(__file__).resolve()
PROJECT_ROOT = next(
    (parent for parent in SCRIPT_PATH.parents if (parent / "benchmark").is_dir()),
    SCRIPT_PATH.parent,
)
RUNS = (1, 2, 3)

DATASETS = {
    "mse1": {
        "runs_dir": Path("benchmark/results/naive_llm"),
        "schema_path": Path("benchmark/reference_schemas/cof.json"),
        "pdf_dir": Path("benchmark/mse1_cof/pdfs"),
    },
    "mse2": {
        "runs_dir": Path("benchmark/results/naive_llm"),
        "schema_path": Path("benchmark/reference_schemas/catalysis.json"),
        "pdf_dir": Path("benchmark/mse2_catalysis/pdfs"),
    },
}

# Canonicalize only clear, predeclared synonyms. Add mappings only after review.
# Keys are Gemini's normalized field names; values are reference-schema names.
FIELD_ALIASES = {
    "conversion": "conversion_percent",
    "selectivity": "selectivity_percent",
}


def normalize_field(name: str) -> str:
    """Normalize capitalization, spaces, punctuation, and camelCase."""
    name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name.strip())
    name = name.lower()
    return re.sub(r"[^a-z0-9]+", "_", name).strip("_")


def canonical_prediction(name: str) -> str:
    normalized = normalize_field(name)
    return FIELD_ALIASES.get(normalized, normalized)


def jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def has_nested_fields(node) -> bool:
    """Whether a schema node is a container whose child fields should be visited."""
    if not isinstance(node, dict):
        return False
    if isinstance(node.get("properties"), dict) and node["properties"]:
        return True
    return has_nested_fields(node.get("items"))


def load_reference_fields(schema_path: Path) -> set[str]:
    """Load flat fields or unique leaf property names from a nested schema.

    Object/array containers are omitted. Deprecated schema fields are omitted.
    Repeated leaf labels are represented once because naive_llm emits flat names.
    """
    with schema_path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if isinstance(data, dict) and isinstance(data.get("fields"), list):
        return {normalize_field(field) for field in data["fields"] if isinstance(field, str)}

    fields: set[str] = set()

    def visit(node) -> None:
        if not isinstance(node, dict):
            return

        properties = node.get("properties")
        if isinstance(properties, dict):
            for field_name, child in properties.items():
                if not isinstance(child, dict):
                    fields.add(normalize_field(field_name))
                    continue
                if child.get("deprecated") is True:
                    continue
                if has_nested_fields(child):
                    visit(child)
                else:
                    fields.add(normalize_field(field_name))

        items = node.get("items")
        if isinstance(items, dict):
            visit(items)

    # Top-level keys are schema sections; their property names are containers.
    for section in data.values() if isinstance(data, dict) else []:
        visit(section)

    return fields


def load_run_fields(runs_dir: Path, dataset: str, run: int) -> tuple[dict[str, set[str]], set[str]]:
    """Return paper_id -> predicted fields and model names for one run."""
    run_dir = runs_dir / f"{dataset}_run{run}"
    if not run_dir.is_dir():
        raise FileNotFoundError(f"Run directory not found: {run_dir}")

    results: dict[str, set[str]] = {}
    models: set[str] = set()
    failures = sorted(run_dir.glob("*.failed.json"))
    if failures:
        names = ", ".join(path.name for path in failures)
        raise ValueError(f"Unresolved failed-paper files in {run_dir}: {names}")

    for path in sorted(run_dir.glob("*.json")):
        if path.name.endswith(".failed.json"):
            continue
        with path.open("r", encoding="utf-8") as file:
            record = json.load(file)

        if not isinstance(record.get("paper_id"), str):
            raise ValueError(f"Missing paper_id in {path}")
        if not isinstance(record.get("fields"), list):
            raise ValueError(f"Missing fields list in {path}")
        paper_id = record["paper_id"]
        if paper_id in results:
            raise ValueError(f"Duplicate paper_id {paper_id!r} in {run_dir}")

        results[paper_id] = {
            canonical_prediction(field)
            for field in record["fields"]
            if isinstance(field, str) and canonical_prediction(field)
        }
        if isinstance(record.get("model"), str):
            models.add(record["model"])

    if not results:
        raise ValueError(f"No successful paper outputs found in {run_dir}")
    return results, models


def mean(values: list[float]) -> float:
    return statistics.mean(values) if values else 0.0


def population_std(values: list[float]) -> float:
    return statistics.pstdev(values) if len(values) > 1 else 0.0


def schema_scores(predicted: set[str], reference: set[str]) -> dict[str, float]:
    true_positive = len(predicted & reference)
    precision = true_positive / len(predicted) if predicted else 0.0
    recall = true_positive / len(reference) if reference else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "jaccard": jaccard(predicted, reference),
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def verify_complete_runs(dataset: str, runs: list[dict[str, set[str]]], pdf_dir: Path) -> list[str]:
    """Ensure each run covers the same complete PDF set before grading."""
    pdf_ids = {path.stem for path in pdf_dir.glob("*.pdf")}
    if not pdf_ids:
        raise FileNotFoundError(f"No PDFs found in {pdf_dir}")

    reference_ids = set(runs[0])
    if reference_ids != pdf_ids:
        missing = sorted(pdf_ids - reference_ids)
        extra = sorted(reference_ids - pdf_ids)
        raise ValueError(f"{dataset} run 1 does not match PDFs; missing={missing}, extra={extra}")

    for run_number, run in zip(RUNS[1:], runs[1:]):
        if set(run) != pdf_ids:
            missing = sorted(pdf_ids - set(run))
            extra = sorted(set(run) - pdf_ids)
            raise ValueError(
                f"{dataset} run {run_number} does not match PDFs; missing={missing}, extra={extra}"
            )
    return sorted(pdf_ids)


def evaluate_stability(runs: list[dict[str, set[str]]], paper_ids: list[str]) -> dict[str, float]:
    st1_values = []
    fo1_values = []
    fo2_values = []
    st2_values = []
    st3_values = []

    for paper_id in paper_ids:
        run_sets = [run[paper_id] for run in runs]
        pairwise = [jaccard(a, b) for a, b in combinations(run_sets, 2)]
        st1_values.append(mean(pairwise))

        all_fields = set().union(*run_sets)
        if all_fields:
            occurrences = [sum(field in fields for fields in run_sets) for field in all_fields]
            fo1_values.append(mean([count / len(run_sets) for count in occurrences]))
            fo2_values.append(sum(count == len(run_sets) for count in occurrences) / len(all_fields))
        else:
            fo1_values.append(0.0)
            fo2_values.append(0.0)

        counts = [len(fields) for fields in run_sets]
        st2_values.append(population_std(counts))
        most_common_count = max(Counter(counts).values())
        st3_values.append(most_common_count / len(counts))

    return {
        "ST1": mean(st1_values),
        "FO1": mean(fo1_values),
        "FO2": mean(fo2_values),
        "ST2": mean(st2_values),
        "ST3": mean(st3_values),
    }


def evaluate(dataset: str, config: dict) -> None:
    runs_dir = PROJECT_ROOT / config["runs_dir"]
    schema_path = PROJECT_ROOT / config["schema_path"]
    pdf_dir = PROJECT_ROOT / config["pdf_dir"]
    reference = load_reference_fields(schema_path)

    run_records = [load_run_fields(runs_dir, dataset, run) for run in RUNS]
    runs = [record[0] for record in run_records]
    models = set().union(*(record[1] for record in run_records))
    if len(models) > 1:
        raise ValueError(f"Mixed models found across {dataset} runs: {sorted(models)}")
    paper_ids = verify_complete_runs(dataset, runs, pdf_dir)

    print(f"\n=== {dataset.upper()} | {next(iter(models), 'model not recorded')} ===")
    print(f"Papers per run: {len(paper_ids)}")
    print(f"Reference schema fields: {len(reference)} unique normalized leaf names")
    print("Dataset-level schema alignment (union of that run's paper fields):")

    run_scores: dict[str, list[float]] = {key: [] for key in ("jaccard", "precision", "recall", "f1")}
    for run_number, run in zip(RUNS, runs):
        discovered = set().union(*(run[paper_id] for paper_id in paper_ids))
        scores = schema_scores(discovered, reference)
        for key, value in scores.items():
            run_scores[key].append(value)
        print(
            f"  Run {run_number}: {len(discovered)} fields | "
            f"Jaccard {scores['jaccard']:.4f}, Precision {scores['precision']:.4f}, "
            f"Recall {scores['recall']:.4f}, F1 {scores['f1']:.4f}"
        )

    print("  Across runs (mean ± population SD):")
    for key in ("jaccard", "precision", "recall", "f1"):
        print(f"    {key.title():<10} {mean(run_scores[key]):.4f} ± {population_std(run_scores[key]):.4f}")

    stability = evaluate_stability(runs, paper_ids)
    print("Gemini-only per-paper stability (mean across papers; three runs):")
    print(f"  ST1 mean pairwise Jaccard:       {stability['ST1']:.4f} (higher is more stable)")
    print(f"  FO1 mean field coverage:         {stability['FO1']:.4f} (higher is more stable)")
    print(f"  FO2 core-field fraction:         {stability['FO2']:.4f} (higher is more stable)")
    print(f"  ST2 population SD of field count:{stability['ST2']: .4f} (lower is more stable)")
    print(f"  ST3 modal-count fraction:        {stability['ST3']:.4f} (higher is more stable)")
    print("Note: schema scores measure alignment with the supplied domain schema, not per-paper gold accuracy.")
    if FIELD_ALIASES:
        print(f"Applied field aliases: {FIELD_ALIASES}")


if __name__ == "__main__":
    for dataset_name, dataset_config in DATASETS.items():
        evaluate(dataset_name, dataset_config)
