# compliance-checker

This repo is organized around reproducible DAG traversal for tax rule validation.

## Core Inputs/Outputs

- Source form PDF: `reference/irs/2024/f1040--2024.pdf`
- Generated ruleset: `sample_1040_2024_relationship_graph.json`
- Traversal-ready graph JSON: `sample_1040_2024_traversal_graph.json`
- DAG visualization: `visualizations/1040_traversal_dag.html`

## Rebuild (end-to-end)

1. Generate deterministic relationships from form text:
   - `python scripts/generate_1040_relationship_graph.py`
2. Build traversal-ready DAG artifact:
   - `python scripts/generate_1040_traversal_json.py`
3. Render interactive DAG HTML:
   - `python scripts/visualize_traversal_dag.py`

## Run Validation on Any Year/Form

- Use generic Kahn traversal + root-cause tagging:
  - `python scripts/run_kahn_validation.py --ruleset <ruleset.json> --facts <facts.json> --output <result.json>`

## Notes

- Traversal/evaluation is generic; rule extraction is currently 1040-focused.
- Heuristic design lessons for extending to new years/forms:
  - `docs/relationship_graph_extraction_lessons.md`