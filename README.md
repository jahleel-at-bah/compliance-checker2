# compliance-checker

`compliance-checker` is a tax-form rule graph project. It extracts deterministic relationships from IRS form PDFs, builds a dependency DAG, and validates facts using topological (Kahn-style) traversal with root-cause tracing.

## Purpose

The repository currently supports:

- building relationship graphs from 2024 form text (currently 1040-focused)
- transforming relationships into traversal-ready graph artifacts
- validating numeric form facts against graph rules
- generating review-only candidate connections for schedule and personal forms
- visualizing rule dependency DAGs in browser-friendly HTML

## Actual Directory Structure (Current)

```text
.
├─ README.md
├─ .gitignore
├─ docs/
│  ├─ components.md
│  └─ relationship_graph_extraction_lessons.md
└─ src/
   ├─ backend/
   │  ├─ scripts/
   │  ├─ graphs/
   │  │  ├─ current/
   │  │  └─ archive/
   │  ├─ review/
   │  ├─ reference/
   │  │  └─ irs/2024/
   │  ├─ graph-creation/        (legacy/mirrored copy of graph assets + scripts)
   │  ├─ data/                  (scaffold: form-pdfs, instructions, sql, xsds)
   │  ├─ rulesets/              (scaffold: champion + archive)
   │  ├─ compliance-scripts/    (scaffold)
   │  ├─ form-validation/       (scaffold)
   │  └─ updater/               (scaffold)
   ├─ frontend/
   │  └─ visualizations/
   └─ tests/
      ├─ unit/
      └─ integration/
```

## Folder/File Functions

- `docs/components.md`
  - high-level component planning notes and ownership references.
- `docs/relationship_graph_extraction_lessons.md`
  - extraction heuristics and QA lessons for expanding form coverage.

- `src/backend/scripts/`
  - active Python scripts for graph generation, traversal generation, validation, review extraction, and visualization.
- `src/backend/graphs/current/`
  - current canonical graph artifacts used as latest baseline (`relationships_graph.json`, `traversal_graph.json`).
- `src/backend/graphs/archive/`
  - historical snapshots/intermediate graph versions.
- `src/backend/review/`
  - review-only candidate and working graph outputs; not automatically promoted to canonical.
- `src/backend/reference/irs/2024/`
  - downloaded IRS PDFs used as deterministic extraction sources.

- `src/backend/graph-creation/`
  - mirrored/legacy workspace containing parallel copies of scripts, graphs, review files, and IRS references.
  - kept for continuity with older paths; primary active paths are under `src/backend/` root folders listed above.

- `src/backend/data/`
  - scaffold placeholders for persisted data inputs/outputs (`form-pdfs`, `instructions`, `sql`, `xsds`).
- `src/backend/rulesets/`
  - scaffold placeholders for future promoted rulesets (`champion`, `archive`).
- `src/backend/compliance-scripts/`
  - scaffold placeholder for future compliance execution scripts.
- `src/backend/form-validation/`
  - scaffold placeholder for XML/schema and validation logic.
- `src/backend/updater/`
  - scaffold placeholder for form retrieval/update tooling.

- `src/frontend/visualizations/`
  - generated HTML DAG visualizations (`current_traversal_dag.html` and scenario snapshots).
- `src/tests/unit/`, `src/tests/integration/`
  - placeholders for unit and integration tests (currently scaffolded with `.gitkeep`).

## Script Functions (Active)

- `src/backend/scripts/generate_1040_relationship_graph.py`
  - parse 1040 PDF text and emit deterministic rule relationships + rule dependency edges.
- `src/backend/scripts/generate_1040_traversal_json.py`
  - build traversal-ready graph from the 1040 sample relationship graph.
- `src/backend/scripts/generate_traversal_json.py`
  - generic traversal builder for any ruleset JSON (`--ruleset`, `--output`).
- `src/backend/scripts/extract_schedule_connections_review.py`
  - produce review candidates from schedule PDFs.
- `src/backend/scripts/extract_personal_forms_connections_review.py`
  - produce review candidates from personal-return form PDFs.
- `src/backend/scripts/run_kahn_validation.py`
  - evaluate rules against fact values and report failures, root causes, and propagation.
- `src/backend/scripts/visualize_traversal_dag.py`
  - render interactive DAG HTML from traversal JSON.

## Typical Workflows

1) Build canonical relationship/traversal artifacts:

```bash
python src/backend/scripts/generate_1040_relationship_graph.py
python src/backend/scripts/generate_1040_traversal_json.py
```

2) Build traversal for any ruleset and render DAG:

```bash
python src/backend/scripts/generate_traversal_json.py --ruleset <ruleset.json> --output <traversal.json>
python src/backend/scripts/visualize_traversal_dag.py --traversal <traversal.json> --output <dag.html>
```

3) Run validation:

```bash
python src/backend/scripts/run_kahn_validation.py --ruleset <ruleset.json> --facts <facts.json> --output <result.json>
```

4) Generate review artifacts for expansion:

```bash
python src/backend/scripts/extract_schedule_connections_review.py
python src/backend/scripts/extract_personal_forms_connections_review.py
```

## Conventions

- extraction is deterministic and rule/pattern-driven
- wildcard keys use `*` for multi-instance form aggregation (example: `W2:*:box2`)
- `current` graph artifacts represent the latest canonical baseline
- `review` outputs are for human approval before graph promotion