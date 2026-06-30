# compliance-checker

`compliance-checker` builds and validates a deterministic rule graph for U.S. tax form consistency checks.
It extracts line relationships from IRS PDFs, converts them into a dependency DAG, and runs rule validation
with root-cause tracing.

## Repository Purpose

This repository is designed to support:

- deterministic extraction of rule relationships from tax forms (currently focused on 2024 Form 1040 and related forms)
- graph-based dependency modeling using Kahn-style traversal
- validation of filer facts against extracted rules
- investigation workflows for adding schedule/personal-form coverage through review artifacts
- visual inspection of traversal DAGs via generated HTML visualizations

## Current Repository Structure

```text
.
├─ docs/
│  └─ relationship_graph_extraction_lessons.md
├─ src/
│  ├─ backend/
│  │  ├─ graphs/
│  │  │  ├─ current/
│  │  │  │  ├─ relationships_graph.json
│  │  │  │  └─ traversal_graph.json
│  │  │  └─ archive/
│  │  │     ├─ sample_1040_2024_relationship_graph.json
│  │  │     ├─ sample_1040_2024_traversal_graph.json
│  │  │     └─ sample_1040_w2_2024_relationship_graph.pre_schedule_merge.json
│  │  ├─ reference/
│  │  │  └─ irs/2024/*.pdf
│  │  ├─ review/
│  │  │  ├─ additional_schedule_connections_2024_review.json
│  │  │  ├─ additional_personal_forms_connections_2024_review.json
│  │  │  ├─ sample_1040_w2_2024_relationship_graph.json
│  │  │  └─ sample_1040_w2_2024_traversal_graph.json
│  │  └─ scripts/
│  │     ├─ generate_1040_relationship_graph.py
│  │     ├─ generate_1040_traversal_json.py
│  │     ├─ generate_traversal_json.py
│  │     ├─ extract_schedule_connections_review.py
│  │     ├─ extract_personal_forms_connections_review.py
│  │     ├─ run_kahn_validation.py
│  │     └─ visualize_traversal_dag.py
│  └─ frontend/
│     └─ visualizations/
│        ├─ current_traversal_dag.html
│        ├─ 1040_traversal_dag.html
│        └─ 1040_w2_2024_traversal_dag.html
└─ README.md
```

## Key Artifacts and What They Mean

- `src/backend/graphs/current/relationships_graph.json`
  - canonical ruleset currently used as the latest approved relationship graph.
- `src/backend/graphs/current/traversal_graph.json`
  - canonical traversal-ready graph (includes adjacency, in-degree, topological order, cyclic markers).
- `src/backend/graphs/archive/`
  - historical snapshots and intermediate baselines.
- `src/backend/review/*.json`
  - review-only candidate/working artifacts; these are not automatically promoted to canonical graphs.

## Functionalities by Script

- `src/backend/scripts/generate_1040_relationship_graph.py`
  - parses 2024 Form 1040 PDF text (`pypdf`) and builds deterministic rules (`SUM`, `DIFFERENCE`, `MAX`, `EQUALS`, `ANY_OF`) plus rule dependencies.
- `src/backend/scripts/generate_1040_traversal_json.py`
  - converts the 1040 sample relationship graph into traversal-ready JSON via Kahn ordering.
- `src/backend/scripts/generate_traversal_json.py`
  - generic version of traversal generation for any ruleset JSON (`--ruleset`, `--output`).
- `src/backend/scripts/extract_schedule_connections_review.py`
  - extracts review-only candidate schedule connections and arithmetic from schedule PDFs.
- `src/backend/scripts/extract_personal_forms_connections_review.py`
  - extracts review-only candidate connections from additional personal-return forms.
- `src/backend/scripts/run_kahn_validation.py`
  - validates facts against a ruleset in topological order, annotating failures and root-cause propagation.
- `src/backend/scripts/visualize_traversal_dag.py`
  - renders an interactive HTML DAG view from traversal JSON.

## Core Workflows

### 1) Build 1040 Relationship + Traversal + Visualization

```bash
python src/backend/scripts/generate_1040_relationship_graph.py
python src/backend/scripts/generate_1040_traversal_json.py
python src/backend/scripts/visualize_traversal_dag.py
```

### 2) Build Traversal for Any Existing Ruleset

```bash
python src/backend/scripts/generate_traversal_json.py --ruleset <path/to/ruleset.json> --output <path/to/traversal.json>
python src/backend/scripts/visualize_traversal_dag.py --traversal <path/to/traversal.json> --output <path/to/output.html>
```

### 3) Generate Review Candidates for Expansion

```bash
python src/backend/scripts/extract_schedule_connections_review.py
python src/backend/scripts/extract_personal_forms_connections_review.py
```

Outputs:

- `src/backend/review/additional_schedule_connections_2024_review.json`
- `src/backend/review/additional_personal_forms_connections_2024_review.json`

### 4) Run Validation and Root-Cause Analysis

```bash
python src/backend/scripts/run_kahn_validation.py --ruleset <ruleset.json> --facts <facts.json> --output <result.json>
```

## Notes and Conventions

- The extraction path is deterministic and pattern/heuristic-driven (not LLM-driven).
- Traversal/evaluation logic is generic; extraction heuristics are currently centered on 2024 1040 ecosystems.
- Wildcard keys use `*` to represent all instances of a form in a return.
  - Example: `W2:*:box2` aggregates withholding across all W-2s.
- Design and QA guidance for extending extraction coverage is documented in:
  - `docs/relationship_graph_extraction_lessons.md`