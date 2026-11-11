# Data and provenance notes

## Local-only material

The following content is intentionally excluded from Git by default:

- `benchmark/mse1_cof/pdfs/` and `benchmark/mse2_catalysis/pdfs/`: paper PDFs.
- `benchmark/mse2_catalysis/reference/`: per-paper AgentCAT extraction JSON files.
- `benchmark/results/`: generated schemas, audit reports, SQLite databases, model responses, and logs.
- `research/literature-review/source-papers/`: reviewed papers and the literature-review workbook.
- `research/literature-review/extracted-text/`: extracted paper text.
- `data/external/`: external source archives.
- `archive/`: retained legacy outputs, including unrelated material that was mixed into the old output folder.
- `research/literature-review/notes/` and `legacy-workflows/`: working notes and historical scripts, not yet curated for public release.

Do not assume the right to redistribute a paper or a third-party dataset just because a local copy exists. Record each source and its license or terms before sharing. The project README and code can be published separately from the private/local corpus.

## Source references

- MSE1/COF reference schema was manually structured from AutoSchema's `CHEM_EXTRACT_TEMPLATE`; it is a domain-level reference, not per-paper ground truth.
- MSE2/catalysis schema and per-paper extraction files originate from the AgentCAT project. Keep provenance and version information alongside any future published evaluation.
- Model outputs and generated schemas are experimental artifacts. Preserve prompts, model identifiers, run configuration, and usage metadata when they are used as reported results.

## Secrets

`.env` and environment-specific configuration are ignored. Never commit API keys, tokens, or credential-bearing logs.
