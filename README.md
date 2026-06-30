<<<<<<< HEAD
=======
# compliance-checker

This repo is organized around reproducible DAG traversal for tax rule validation.

## Core Inputs/Outputs

- Source form PDF: `reference/irs/2024/f1040--2024.pdf`
- Current canonical ruleset: `graphs/current/relationships_graph.json`
- Current canonical traversal graph: `graphs/current/traversal_graph.json`
- Current canonical DAG visualization: `visualizations/current_traversal_dag.html`

## Rebuild (end-to-end)

1. Generate deterministic relationships from form text:
   - `python scripts/generate_1040_relationship_graph.py`
2. Build traversal-ready DAG artifact:
   - `python scripts/generate_1040_traversal_json.py`
3. Render interactive DAG HTML:
   - `python scripts/visualize_traversal_dag.py`

## 1040 + W-2 Variant (separate copy)

- Working ruleset copy (latest merge): `sample_1040_w2_2024_relationship_graph.json`
- Working traversal copy (latest merge): `sample_1040_w2_2024_traversal_graph.json`
- DAG HTML copy: `visualizations/1040_w2_2024_traversal_dag.html`
- Build traversal copy:
  - `python scripts/generate_traversal_json.py --ruleset sample_1040_w2_2024_relationship_graph.json --output sample_1040_w2_2024_traversal_graph.json`
- Render DAG copy:
  - `python scripts/visualize_traversal_dag.py --traversal sample_1040_w2_2024_traversal_graph.json --output visualizations/1040_w2_2024_traversal_dag.html`

## Schedule Expansion Review (source for latest merge)

- Downloaded 2024 schedules are stored in `reference/irs/2024/`.
- Generate review-only candidate connections from schedules:
  - `python scripts/extract_schedule_connections_review.py`
- Review file:
  - `review/additional_schedule_connections_2024_review.json`

## Graph Versioning

- Canonical "current" graph files live in:
  - `graphs/current/relationships_graph.json`
  - `graphs/current/traversal_graph.json`
- Historical graph snapshots are preserved in:
  - `graphs/archive/`

## Run Validation on Any Year/Form

- Use generic Kahn traversal + root-cause tagging:
  - `python scripts/run_kahn_validation.py --ruleset <ruleset.json> --facts <facts.json> --output <result.json>`

## Notes

- Traversal/evaluation is generic; rule extraction is currently 1040-focused.
- Wildcard design decision: `*` means "all instances of that form within one return."
  - Example: `W2:*:box1` aggregates box 1 across every W-2 in the filing.
- Heuristic design lessons for extending to new years/forms:
  - `docs/relationship_graph_extraction_lessons.md`
>>>>>>> b06b74cd7ae35dca95991bfc3ffe2b839ba896cb
