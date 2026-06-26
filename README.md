# compliance-checker

Starter artifacts for 2024 Form 1040 relationship extraction:

- Official IRS PDF: `reference/irs/2024/f1040--2024.pdf`
- Sample rule+dependency graph: `sample_1040_2024_relationship_graph.json`
- Visual graph + edge list: `visualizations/sample_1040_2024_rule_graph.md`
- Interactive HTML graph: `visualizations/sample_1040_2024_rule_graph.html`

Deterministic graph generation:

- Generate rules from explicit Form 1040 text patterns: `python scripts/generate_1040_relationship_graph.py`
- Regenerate visualization artifacts: `python visualizations/generate_rule_graph_viz.py`
- Generate line-by-line audit checklist: `python scripts/generate_1040_line_audit.py`
- Extraction lessons/checklist for future forms: `docs/relationship_graph_extraction_lessons.md`