"""Audit schema variation and direct source overlap for the MSE2 LOO run.

Schema comparisons are between different question-specific schemas. They are
descriptive overlap, not repeated-run stability under identical inputs.
Citation and exact-text checks are conservative automatic screens, not proof
that an answer did or did not leak information.
"""
from __future__ import annotations

import itertools
import json
import re
import statistics
import sys
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

import fitz

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_schema_stability as schema_eval  # noqa: E402

MANIFEST = ROOT / "benchmark/data/mse2_loo_manifest.json"
LOO_DIR = ROOT / "benchmark/results/mse2_loo"
PDF_DIR = ROOT / "benchmark/mse2_catalysis/pdfs"
OUT_JSON = LOO_DIR / "schema_overlap_and_leakage_audit.json"
OUT_MD = LOO_DIR / "schema_overlap_and_leakage_audit.md"


def mean(values: list[float]) -> float:
    return round(statistics.mean(values), 4) if values else 0.0


def normalized(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return "".join(ch for ch in text if ch.isalnum())


def pdf_text(path: Path) -> str:
    with fitz.open(path) as doc:
        return "\n".join(page.get_text("text") for page in doc)


def cleaned_body_tokens(path: Path, text: str) -> list[str]:
    # Remove back matter to reduce matches caused only by shared bibliographies.
    matches = list(re.finditer(r"(?im)^\s*(references|bibliography|literature cited)\s*$", text))
    if matches:
        text = text[: matches[-1].start()]
    # Remove repeated page furniture and publisher boilerplate before exact-text screening.
    with fitz.open(path) as doc:
        line_counts = Counter(" ".join(line.split()).casefold()
                              for page in doc for line in page.get_text("text").splitlines()
                              if len(" ".join(line.split())) >= 15)
    boilerplate = re.compile(
        r"view article online|view journal|accepted manuscript|proof.?reading|"
        r"this article can be cited|article can be cited|royal society of chemistry|"
        r"downloaded on|creative commons|see front matter|all rights reserved|"
        r"electronic supplementary information|issn\b|published online shortly|"
        r"accepted for publication using this free service|authors can make their results|"
        r"advance article as soon as it is available|author guidelines|standard terms and conditions|"
        r"data associated with this article can be found in the online version|"
        r"online version of the journal",
        re.IGNORECASE,
    )
    lines = []
    for line in text.splitlines():
        compact = " ".join(line.split())
        if len(compact) >= 15 and line_counts[compact.casefold()] >= 3:
            continue
        if boilerplate.search(compact) or re.search(r"\b\S+@\S+\.\S+\b", compact):
            continue
        lines.append(line)
    return tokens("\n".join(lines))


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower())


def shared_shingles(a: list[str], b: list[str], n: int = 12) -> set[tuple[str, ...]]:
    if len(a) < n or len(b) < n:
        return set()
    sa = {tuple(a[i:i+n]) for i in range(len(a)-n+1)}
    sb = {tuple(b[i:i+n]) for i in range(len(b)-n+1)}
    return sa & sb


def schema_record(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    tables = schema_eval.extract_schema_tables(data)
    if len(tables) < 3:
        raise ValueError(f"Expected >=3 schema tables in {path}")
    return {"qid": path.parent.name, "path": path, "data": data, "tables": tables,
            "rels": schema_eval.extract_relationships(data)}


def compare(a: dict[str, Any], b: dict[str, Any]) -> dict[str, float]:
    tm = schema_eval.compute_table_overlap(a["tables"], b["tables"])
    cm = schema_eval.compute_column_metrics(a["tables"], b["tables"], tm["normalized_matched_pairs"])
    rm = schema_eval.compute_relationship_metrics(a["rels"], b["rels"])
    return {"table_jaccard": tm["normalized_jaccard"], "column_f1": cm["column_f1"],
            "relationship_jaccard": rm["relationship_jaccard"],
            "composite": round(0.4*tm["normalized_jaccard"] + 0.35*cm["column_f1"] + 0.25*rm["relationship_jaccard"], 4)}


def stats(pairs: list[dict[str, Any]]) -> dict[str, Any]:
    return {key: mean([p[key] for p in pairs]) for key in
            ("table_jaccard", "column_f1", "relationship_jaccard", "composite")}


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    questions = {q["question_id"]: q for q in manifest["question_splits"]}
    records = [schema_record(LOO_DIR / qid / "stage1_schema.json") for qid in sorted(questions)]

    all_pairs: list[dict[str, Any]] = []
    same_template: dict[int, list[dict[str, Any]]] = {1: [], 2: [], 3: []}
    for a, b in itertools.combinations(records, 2):
        qna, qnb = questions[a["qid"]]["question_number"], questions[b["qid"]]["question_number"]
        row = {"schema_a": a["qid"], "schema_b": b["qid"], **compare(a, b)}
        all_pairs.append(row)
        if qna == qnb:
            same_template[qna].append(row)

    sizes = {}
    for qn in (1, 2, 3):
        sub = [r for r in records if questions[r["qid"]]["question_number"] == qn]
        sizes[f"Q{qn}"] = {"schemas": len(sub), "mean_tables": mean([len(r["tables"]) for r in sub]),
                            "mean_columns": mean([sum(len(t.get("columns", {})) for t in r["tables"].values()) for r in sub]),
                            "mean_relationships": mean([len(r["rels"]) for r in sub]),
                            "within_template_pairs": len(same_template[qn]),
                            "within_template_overlap": stats(same_template[qn])}

    # Stage 1's recorded training-paper map gives the exact local PDF filename.
    pdf_by_id: dict[int, str] = {}
    for rec in records:
        for item in rec["data"].get("training_papers", []):
            pdf_by_id[int(item["paper_id"])] = item["pdf_filename"]
    paper_texts: dict[int, dict[str, Any]] = {}
    unmatched = []
    for paper in manifest["corpus_papers"]:
        filename = pdf_by_id.get(paper["paper_id"])
        path = PDF_DIR / filename if filename else None
        if path is None or not path.exists():
            unmatched.append({"paper_id": paper["paper_id"], "title": paper["title"]})
            continue
        text = pdf_text(path)
        paper_texts[paper["paper_id"]] = {"path": path.name, "text": text,
                                           "body_tokens": cleaned_body_tokens(path, text)}

    citation_flags = []
    phrase_candidates = []
    cross_pair_checks = 0
    for held in manifest["corpus_papers"]:
        hid = held["paper_id"]
        if hid not in paper_texts:
            continue
        htext = paper_texts[hid]["text"]
        htitle = normalized(held["title"])
        source_title = normalized(Path(paper_texts[hid]["path"]).stem)
        hdoi = normalized(held.get("doi") or "")
        htokens = paper_texts[hid]["body_tokens"]
        for train in manifest["corpus_papers"]:
            tid = train["paper_id"]
            if tid == hid or tid not in paper_texts:
                continue
            cross_pair_checks += 1
            ttext = paper_texts[tid]["text"]
            normalized_train_text = normalized(ttext)
            ref_title_hit = bool((htitle and htitle in normalized_train_text) or
                                 (source_title and source_title in normalized_train_text))
            ref_doi_hit = bool(hdoi and hdoi in normalized(ttext))
            if ref_title_hit or ref_doi_hit:
                citation_flags.append({"held_out_paper_id": hid, "training_paper_id": tid,
                                       "title_match": ref_title_hit, "doi_match": ref_doi_hit,
                                       "training_pdf": paper_texts[tid]["path"]})
            common = shared_shingles(htokens, paper_texts[tid]["body_tokens"])
            if common:
                phrase_candidates.append({"held_out_paper_id": hid, "training_paper_id": tid,
                                          "shared_exact_12_token_shingles": len(common),
                                          "examples": [" ".join(s) for s in sorted(common)[:5]],
                                          "held_out_pdf": paper_texts[hid]["path"],
                                          "training_pdf": paper_texts[tid]["path"]})

    result = {
        "audit_version": 1,
        "schema_interpretation": "Between-question overlap across 60 question-specific Stage 1 schemas; this is not repeated-run stability under identical inputs.",
        "schema_count": len(records), "schema_pair_count": len(all_pairs),
        "all_question_pairs_mean_overlap": stats(all_pairs),
        "within_question_template": sizes,
        "schema_sizes": {"mean_tables": mean([len(r["tables"]) for r in records]),
                         "mean_columns": mean([sum(len(t.get("columns", {})) for t in r["tables"].values()) for r in records]),
                         "mean_relationships": mean([len(r["rels"]) for r in records])},
        "leakage_screen": {
            "available_papers": len(paper_texts), "expected_papers": 20,
            "unmatched_papers": unmatched, "heldout_training_pdf_pair_checks": cross_pair_checks,
            "exact_title_or_doi_matches": citation_flags,
            "exact_12_token_overlap_candidates": sorted(phrase_candidates,
                key=lambda x: x["shared_exact_12_token_shingles"], reverse=True),
            "limitation": "Exact title/DOI and exact 12-token overlap are screening signals only. They miss paraphrases/OCR errors and can flag boilerplate; flagged pairs require source-context inspection before calling them leakage or citation."
        }
    }

    lines = ["# MSE2 LOO schema overlap and held-out-paper overlap audit", "",
             "## 1. Schema comparison", "",
             f"Compared {len(records)} Stage 1 schemas across {len(all_pairs)} question pairs.",
             "These are schemas from different question-specific inputs. Their overlap describes cross-question variation; it is not run-to-run stability under identical inputs.", "",
             "| Pair set | Pairs | Mean normalized table Jaccard | Mean column F1 | Mean relation Jaccard | Mean composite* |",
             "|---|---:|---:|---:|---:|---:|",
             f"| All questions | {len(all_pairs)} | {stats(all_pairs)['table_jaccard']:.3f} | {stats(all_pairs)['column_f1']:.3f} | {stats(all_pairs)['relationship_jaccard']:.3f} | {stats(all_pairs)['composite']:.3f} |"]
    for qn in (1, 2, 3):
        ov = sizes[f"Q{qn}"]["within_template_overlap"]
        lines.append(f"| Question {qn} template only | {sizes[f'Q{qn}']['within_template_pairs']} | {ov['table_jaccard']:.3f} | {ov['column_f1']:.3f} | {ov['relationship_jaccard']:.3f} | {ov['composite']:.3f} |")
    lines += ["", "*Composite uses the evaluator's 0.40 table Jaccard + 0.35 column F1 + 0.25 relationship Jaccard weighting. Treat as descriptive only.", "",
              "### Average schema size by question template", "", "| Template | Schemas | Mean tables | Mean columns | Mean relationships |", "|---|---:|---:|---:|---:|"]
    for qn in (1, 2, 3):
        z = sizes[f"Q{qn}"]
        lines.append(f"| Q{qn} | {z['schemas']} | {z['mean_tables']:.1f} | {z['mean_columns']:.1f} | {z['mean_relationships']:.1f} |")
    leak = result["leakage_screen"]
    lines += ["", "## 2. Held-out-paper overlap screen", "",
              f"Checked {leak['heldout_training_pdf_pair_checks']} held-out/training PDF pairs from {leak['available_papers']} matched papers.",
              f"Exact title/DOI matches: {len(citation_flags)}. Exact 12-token overlap candidates: {len(phrase_candidates)}.",
              "These are automatic screening results, not final claims about citation leakage or copied content. Inspect the flagged source passages and reference context before deciding.", ""]
    for c in citation_flags:
        lines.append(f"- Possible citation/mention: held-out P{c['held_out_paper_id']:02d} appears in training P{c['training_paper_id']:02d} (title={c['title_match']}, DOI={c['doi_match']}).")
    if not citation_flags:
        lines.append("- No exact full-title or DOI matches were found in the other PDFs.")
    for c in sorted(phrase_candidates, key=lambda x: x["shared_exact_12_token_shingles"], reverse=True)[:30]:
        sample = " / ".join(c["examples"][:2])
        lines.append(f"- Text-overlap candidate: held-out P{c['held_out_paper_id']:02d} vs training P{c['training_paper_id']:02d}: {c['shared_exact_12_token_shingles']} shared exact 12-token sequences. Examples: `{sample}`")
    if not phrase_candidates:
        lines.append("- No exact 12-token body-text overlaps were found.")
    lines += ["", f"Unmatched paper PDFs: {len(unmatched)}.", "", leak["limitation"], ""]

    OUT_JSON.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print("Wrote:", OUT_MD)
    print("Wrote:", OUT_JSON)
    print("Schema pairs:", len(all_pairs), "Paper-pair checks:", cross_pair_checks)
    print("Mean overlap:", json.dumps(result["all_question_pairs_mean_overlap"]))
    print("Exact title/DOI matches:", len(citation_flags), "text-overlap candidates:", len(phrase_candidates), "unmatched PDFs:", len(unmatched))


if __name__ == "__main__":
    main()
