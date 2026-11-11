# Project roadmap

## Current prototype

- PDF text/layout ingestion is implemented in `pipeline/pdf_ingestion.py`.
- Schema discovery has been run against the MSE2 catalysis corpus.
- A SQLite schema and population workflow exist for MSE2.
- A read-only tool-calling solver queries the populated database.

These are prototype results. The extracted records and solver answers still need domain review; successful execution alone does not establish scientific correctness.

## Evaluation work

1. **Schema stability:** repeat discovery runs and compare field, type, and relationship consistency.
2. **Functional checks:** verify extraction records, evidence links, types, and foreign-key integrity.
3. **End-to-end held-out-paper QA:** exclude a paper from the indexed corpus, create questions answerable from that paper, answer using only the remaining papers, then compare answers with reviewed ground truth. Check citations so the held-out source is not leaked through the other papers.
4. **Method comparison:** compare the naive baseline with PDF-only and task-only schema discovery, then evaluate later methods against the same protocol.

The current meeting plan prioritizes a small manually reviewed MSE2 holdout set before scaling question generation. Confirm the exact paper/question counts with the advisor before treating them as final.

## Longer-term direction

Use evaluation findings to identify limitations, then propose and compare an improved schema-discovery method. Multi-agent extraction is a possible direction, not a completed feature or a committed design.
