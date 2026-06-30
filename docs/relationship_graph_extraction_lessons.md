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

## 9) Directionality matters for schedule language

- Do not blindly convert "Enter here and on Form 1040 line X" into a schedule->1040 rule.
- Treat that as placement language; the parent form relationship usually already captures the dependency.
- Keep these in an `excluded_directional_references` audit section so reviewers can confirm intentional exclusion.

## 10) Capture arithmetic from both "Add" and "Combine"

- Schedules often use `Combine lines ...` for arithmetic, especially in Schedule D and Schedule E.
- Arithmetic extraction must parse both verbs and support ranges:
  - numeric ranges (`7 through 16`)
  - alpha ranges (`8a through 8z`)
  - mixed spans (`1a through 6`)

## 11) Exclude question/predicate rows from numeric rule generation

- Example: Schedule D line 22 asks a yes/no question and should not become an arithmetic or equality rule.
- Add explicit guards for known predicate-style lines to prevent false rules.

## 12) Optional multi-source aggregation policy should be explicit

- Some lines are additive but source forms are optional (Schedule E line 42, Schedule SE lines 1/2).
- Use a distinct policy marker (e.g., `missing_input_policy: treat_as_zero`) and document it in metadata.
- Keep this policy consistent across years so evaluation behavior is predictable.
