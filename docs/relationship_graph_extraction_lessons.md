# Relationship Graph Extraction Lessons

This checklist captures the extraction rules that prevented misses in Form 1040 (2024) and should be reused for future years/forms.

## 1) Do not rely on one regex class

- Use layered deterministic passes:
  - arithmetic pass (`Add lines`, `Subtract line`)
  - cross-form pass with explicit line (`from Form X, line Y`)
  - cross-form pass without explicit line (`from Schedule 8812`)
  - domain heuristics pass (withholding, optional forms, subfield variants)

## 2) Optional-form references need explicit modeling

- Example: line 13 can come from Form `8995` **or** `8995-A`.
- Represent with a rule type like `ANY_OF` and include both alternatives.
- Add a `required_if` predicate so the engine can distinguish "not applicable" vs "missing".

## 3) Subfield-aware arithmetic must be first-class

- Some datasets expose line detail as subfields (`12e`, `13a`, `13b`).
- Keep base-form arithmetic (`14 = 12 + 13`) and add a conditional subfield variant.
- Prefer metadata like `required_if` to choose the applicable rule at runtime.

## 4) Schedule references without printed line numbers are still relationships

- Example: line 19 references `Schedule 8812` but may not print a specific line.
- Create a deterministic placeholder input like `Schedule8812:0:line_for_1040_19`.
- Mark `line_resolution_required: true` so schedule-specific mapping must fill it later.

## 5) Withholding phrases require semantic mapping

- `25a` ("withheld from Form(s) W-2") maps to `W2:*:box2`.
- `25b` ("from Form(s) 1099") maps to `1099:*:federal_income_tax_withheld`.
- This should be a deterministic phrase-to-field mapping table, not freeform NLP.

## 6) Multi-step operations should preserve intent

- Example: line 22 is subtraction with floor at zero.
- Encode as `MAX` with formula `max(input_0 - input_1, 0)` and note that it is a two-step operation.

## 7) Always emit line-by-line QA artifacts

- Produce a reviewer file showing:
  - every relevant form line
  - source row text
  - derived rule(s) or explicit "None found"
- This is mandatory for catching misses before adding more forms.

## 8) Keep extraction deterministic and auditable

- No LLM inference in the extraction path.
- Rule creation must depend only on:
  - extracted form text
  - deterministic pattern/heuristic tables
- Include generator metadata and notes in output JSON.
