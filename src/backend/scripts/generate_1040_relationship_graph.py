import json
import re
from pathlib import Path

from pypdf import PdfReader


def _normalize_text(text: str) -> str:
    text = text.replace("\u2013", "-").replace("\u2014", "-").replace("\u00a0", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _extract_lines(pdf_path: Path) -> list[str]:
    raw = "\n".join((page.extract_text() or "") for page in PdfReader(str(pdf_path)).pages)
    raw = raw.replace("\u2013", "-").replace("\u2014", "-").replace("\u00a0", " ")
    return [re.sub(r"\s+", " ", line).strip() for line in raw.splitlines() if line.strip()]


def _line_key(line_id: str) -> str:
    return f"1040:0:{line_id}"


def _row_target(row: str) -> str | None:
    end_match = re.search(r"(\d+[a-z]?)\s*$", row)
    if end_match:
        return end_match.group(1)
    start_match = re.match(r"^(\d+[a-z]?)\b", row)
    if start_match:
        return start_match.group(1)
    return None


def _expand_range(start: str, end: str) -> list[str]:
    m_start = re.match(r"^(\d+)([a-z]?)$", start)
    m_end = re.match(r"^(\d+)([a-z]?)$", end)
    if not m_start or not m_end:
        return [start, end]
    n1, s1 = int(m_start.group(1)), m_start.group(2)
    n2, s2 = int(m_end.group(1)), m_end.group(2)
    if n1 != n2:
        return [start, end]
    if not s1 or not s2:
        return [start, end]
    letters = [chr(i) for i in range(ord(s1), ord(s2) + 1)]
    return [f"{n1}{letter}" for letter in letters]


def _parse_add_inputs(raw: str) -> list[str]:
    normalized = raw.replace(", and ", ", ").replace(" and ", ", ")
    normalized = normalized.replace("through", "-")
    parts = [p.strip() for p in normalized.split(",") if p.strip()]
    out: list[str] = []
    for part in parts:
        if "-" in part:
            left, right = [p.strip() for p in part.split("-", 1)]
            out.extend(_expand_range(left, right))
        else:
            out.append(part)
    return out


def _normalize_form(form_text: str) -> str:
    value = form_text.strip().replace(" ", "")
    value = value.replace("(s)", "s")
    if "W-2" in form_text or "W2" in form_text:
        return "W2"
    if value.lower().startswith("schedule"):
        suffix = re.sub(r"^schedule", "", value, flags=re.IGNORECASE)
        return f"Schedule{suffix}"
    if value.lower().startswith("form"):
        suffix = re.sub(r"^form", "", value, flags=re.IGNORECASE)
        return suffix
    return value


def _rule_id(*parts: str) -> str:
    clean = [re.sub(r"[^a-zA-Z0-9]+", "_", p).strip("_").lower() for p in parts]
    return "_".join(p for p in clean if p)


def _build_rules_from_text(text: str) -> list[dict]:
    rows = [s.strip() for s in text.split(" || ") if s.strip()]
    rules: list[dict] = []
    seen = set()

    # Cross-form line references ("from Form X, line Y")
    cross_form_pattern = re.compile(
        r"\bfrom\s+(?P<form>Form\(s\)\s*W-2|Form\s*\d+[A-Z-]*|Schedule\s*\d+)\s*,?\s*(?:(?:line\s*(?P<line>\d+[a-z]?))|(?:box\s*(?P<box>\d+)))",
        re.IGNORECASE,
    )
    for row in rows:
        target = _row_target(row)
        if not target:
            continue
        m = cross_form_pattern.search(row)
        if not m:
            continue
        form = _normalize_form(m.group("form"))
        line = m.group("line")
        box = m.group("box")
        if form == "W2" and box:
            rule = {
                "rule_id": _rule_id("1040", target, "sum", "w2", f"box{box}"),
                "type": "SUM",
                "inputs": [f"W2:*:box{box}"],
                "target": _line_key(target),
                "tolerance": 1,
                "relationship_scope": "cross_form",
                "aggregation_scope": "all_instances",
            }
        elif line:
            rule = {
                "rule_id": _rule_id("1040", target, "matches", form, line),
                "type": "EQUALS",
                "inputs": [f"{form}:0:{line}"],
                "target": _line_key(target),
                "tolerance": 0,
                "relationship_scope": "cross_form",
            }
        else:
            continue
        key = rule["rule_id"]
        if key not in seen:
            rules.append(rule)
            seen.add(key)

    # Add lines X, Y, Z
    add_pattern = re.compile(
        r"\bAdd lines (?P<inputs>[^.]+)\.",
        re.IGNORECASE,
    )
    for row in rows:
        target = _row_target(row)
        if not target:
            continue
        m = add_pattern.search(row)
        if not m:
            continue
        line_ids = _parse_add_inputs(m.group("inputs"))
        if not line_ids:
            continue
        rule = {
            "rule_id": _rule_id("1040", target, "sum"),
            "type": "SUM",
            "inputs": [_line_key(v) for v in line_ids],
            "target": _line_key(target),
            "tolerance": 1,
        }
        key = rule["rule_id"]
        if key not in seen:
            rules.append(rule)
            seen.add(key)

    # Subtract line X from line Y
    sub_pattern = re.compile(
        r"\bSubtract line (?P<sub>\d+[a-z]?) from line (?P<base>\d+[a-z]?)\.(?P<tail>[^.]*)",
        re.IGNORECASE,
    )
    for row in rows:
        target = _row_target(row)
        if not target:
            continue
        m = sub_pattern.search(row)
        if not m:
            continue
        sub = m.group("sub")
        base = m.group("base")
        tail = (m.group("tail") or "").lower()
        non_negative = "if zero or less, enter -0-" in tail
        rule = {
            "rule_id": _rule_id("1040", target, "difference"),
            "type": "MAX" if non_negative else "DIFFERENCE",
            "inputs": [_line_key(base), _line_key(sub)],
            "target": _line_key(target),
            "tolerance": 1,
            "formula": "max(input_0 - input_1, 0)" if non_negative else "input_0 - input_1",
        }
        key = rule["rule_id"]
        if key not in seen:
            rules.append(rule)
            seen.add(key)

    return rules


def _upsert_rule(rules: list[dict], rule: dict) -> None:
    for idx, existing in enumerate(rules):
        if existing["rule_id"] == rule["rule_id"]:
            rules[idx] = rule
            return
    rules.append(rule)


def _apply_1040_heuristics(rules: list[dict], rows: list[str]) -> list[dict]:
    row_by_target = {}
    for row in rows:
        target = _row_target(row)
        if target:
            row_by_target[target] = row

    # Line 13: "from Form 8995 or Form 8995-A" (optionality across forms)
    if "13" in row_by_target and "Form 8995" in row_by_target["13"]:
        _upsert_rule(
            rules,
            {
                "rule_id": "1040_13_from_8995_or_8995a",
                "type": "ANY_OF",
                "alternatives": [
                    {"form": "8995", "line_hint": "line_for_1040_13"},
                    {"form": "8995-A", "line_hint": "line_for_1040_13"},
                ],
                "inputs": ["8995:0:line_for_1040_13", "8995-A:0:line_for_1040_13"],
                "target": _line_key("13"),
                "tolerance": 0,
                "relationship_scope": "cross_form",
                "required_if": "Form8995Present OR Form8995APresent",
                "notes": "Line 13 can come from Form 8995 or Form 8995-A depending on filer profile.",
            },
        )

    # Line 14: support subfield-aware add, while retaining direct line add.
    if "14" in row_by_target and "Add lines 12 and 13" in row_by_target["14"]:
        rules = [r for r in rules if r.get("rule_id") != "1040_14_sum"]
        _upsert_rule(
            rules,
            {
                "rule_id": "1040_14_sum_subfields",
                "type": "SUM",
                "inputs": ["1040:0:12e", "1040:0:13a", "1040:0:13b"],
                "target": _line_key("14"),
                "tolerance": 1,
                "required_if": "Line12ePresent OR Line13aPresent OR Line13bPresent",
                "notes": "Subfield-aware version for XML/XSD datasets exposing 12e/13a/13b.",
            },
        )

    # Lines 19/28: explicit Schedule 8812 references even without printed line numbers.
    if "19" in row_by_target and "Schedule 8812" in row_by_target["19"]:
        _upsert_rule(
            rules,
            {
                "rule_id": "1040_19_from_schedule8812",
                "type": "EQUALS",
                "inputs": ["Schedule8812:0:line_for_1040_19"],
                "target": _line_key("19"),
                "tolerance": 0,
                "relationship_scope": "cross_form",
                "line_resolution_required": True,
                "notes": "Schedule 8812 line mapping is required from schedule-specific definitions.",
            },
        )
    if "28" in row_by_target and "Schedule 8812" in row_by_target["28"]:
        _upsert_rule(
            rules,
            {
                "rule_id": "1040_28_from_schedule8812",
                "type": "EQUALS",
                "inputs": ["Schedule8812:0:line_for_1040_28"],
                "target": _line_key("28"),
                "tolerance": 0,
                "relationship_scope": "cross_form",
                "line_resolution_required": True,
                "notes": "Schedule 8812 line mapping is required from schedule-specific definitions.",
            },
        )

    # Line 25a/25b: withholding sources.
    if "25a" in row_by_target and "W-2" in row_by_target["25a"]:
        _upsert_rule(
            rules,
            {
                "rule_id": "1040_25a_sum_w2_withholding",
                "type": "SUM",
                "inputs": ["W2:*:box2"],
                "target": _line_key("25a"),
                "tolerance": 1,
                "relationship_scope": "cross_form",
                "aggregation_scope": "all_instances",
                "notes": "Federal income tax withheld from Form W-2 box 2.",
            },
        )
    if "25b" in row_by_target and "1099" in row_by_target["25b"]:
        _upsert_rule(
            rules,
            {
                "rule_id": "1040_25b_sum_1099_withholding",
                "type": "SUM",
                "inputs": ["1099:*:federal_income_tax_withheld"],
                "target": _line_key("25b"),
                "tolerance": 1,
                "relationship_scope": "cross_form",
                "aggregation_scope": "all_instances",
                "notes": "Withholding aggregated across applicable 1099 series forms.",
            },
        )

    # Ensure line 22 remains explicitly modeled as non-negative subtraction.
    for idx, r in enumerate(rules):
        if r.get("target") == _line_key("22"):
            if r.get("type") in {"DIFFERENCE", "MAX"}:
                rules[idx] = {
                    **r,
                    "type": "MAX",
                    "formula": "max(input_0 - input_1, 0)",
                    "notes": "Two-step operation: subtraction with non-negative floor.",
                }
    return rules


def _build_graph(rules: list[dict]) -> tuple[dict[str, str], list[list[str]]]:
    producer_of: dict[str, str] = {}
    for rule in rules:
        target = rule.get("target")
        if target:
            producer_of[target] = rule["rule_id"]

    edges: list[list[str]] = []
    seen = set()
    for rule in rules:
        rid = rule["rule_id"]
        for line in rule.get("inputs", []):
            producer = producer_of.get(line)
            if producer and producer != rid:
                edge = (producer, rid)
                if edge not in seen:
                    edges.append([producer, rid])
                    seen.add(edge)
    return producer_of, edges


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    pdf_path = root / "reference" / "irs" / "2024" / "f1040--2024.pdf"
    out_path = root / "sample_1040_2024_relationship_graph.json"
    rows = _extract_lines(pdf_path)
    text = _normalize_text(" || ".join(rows))

    rules = _build_rules_from_text(text)
    rules = _apply_1040_heuristics(rules, rows)
    rules = sorted(rules, key=lambda r: r["rule_id"])
    producer_of, edges = _build_graph(rules)

    payload = {
        "metadata": {
            "source_form_pdf": "https://www.irs.gov/pub/irs-prior/f1040--2024.pdf",
            "downloaded_pdf_path": "reference/irs/2024/f1040--2024.pdf",
            "tax_year": 2024,
            "form": "1040",
            "notes": "Auto-generated deterministically from explicit Form 1040 (2024) text patterns (from Form/Schedule line references, Add lines, Subtract line).",
            "generator": "scripts/generate_1040_relationship_graph.py",
        },
        "rules": rules,
        "producer_of": producer_of,
        "rule_graph_edges": edges,
    }
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Generated {out_path}")
    print(f"Rules: {len(rules)} | Edges: {len(edges)}")


if __name__ == "__main__":
    main()
