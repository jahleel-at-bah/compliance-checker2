import json
import re
from pathlib import Path

from pypdf import PdfReader


def _form_id_from_filename(name: str) -> str:
    stem = name.replace(".pdf", "").lower()
    mapping = {
        "f1040s1--2024": "Schedule1",
        "f1040s2--2024": "Schedule2",
        "f1040s3--2024": "Schedule3",
        "f1040sa--2024": "ScheduleA",
        "f1040sb--2024": "ScheduleB",
        "f1040sc--2024": "ScheduleC",
        "f1040sd--2024": "ScheduleD",
        "f1040se--2024": "ScheduleE",
        "f1040sse--2024": "ScheduleSE",
        "f1040sei--2024": "ScheduleEIC",
        "f1040sh--2024": "ScheduleH",
        "f1040sr--2024": "1040-SR",
    }
    return mapping.get(stem, stem)


def _normalize(text: str) -> str:
    text = text.replace("\u2013", "-").replace("\u2014", "-").replace("\u00a0", " ")
    return re.sub(r"\s+", " ", text).strip()


def _extract_source_line_id(line: str) -> str | None:
    m_start = re.match(r"^(\d+[a-z]?)\b", line, re.IGNORECASE)
    if m_start:
        return m_start.group(1)
    m_end = re.search(r"(\d+[a-z]?)\s*$", line, re.IGNORECASE)
    if m_end:
        return m_end.group(1)
    return None


def _target_form_and_line(line: str) -> tuple[str, str] | None:
    patterns = [
        (r"Form 1040(?:, 1040-SR, or 1040-NR)?[, ]+line (\d+[a-z]?)", "1040"),
        (r"Form 1040-SR[, ]+line (\d+[a-z]?)", "1040-SR"),
        (r"Schedule (\d+)[, ]+line (\d+[a-z]?)", None),
        (r"Schedule ([A-Z]+)[, ]+line (\d+[a-z]?)", None),
        (r"Form (\d+[A-Z-]*)[, ]+line (\d+[a-z]?)", None),
    ]
    for pat, fixed in patterns:
        m = re.search(pat, line, re.IGNORECASE)
        if not m:
            continue
        if fixed:
            return fixed, m.group(1)
        if "Schedule" in pat:
            form_label = m.group(1)
            return f"Schedule{form_label}", m.group(2)
        return m.group(1), m.group(2)
    return None


def _expand_range(start: str, end: str) -> list[str]:
    m_start = re.match(r"^(\d+)([a-z]?)$", start, re.IGNORECASE)
    m_end = re.match(r"^(\d+)([a-z]?)$", end, re.IGNORECASE)
    if not m_start or not m_end:
        return [start, end]
    n1, s1 = int(m_start.group(1)), m_start.group(2).lower()
    n2, s2 = int(m_end.group(1)), m_end.group(2).lower()
    if n1 != n2:
        # Numeric spans: 7 through 16 -> 7..16
        if not s1 and not s2 and n2 > n1:
            return [str(n) for n in range(n1, n2 + 1)]
        # Mixed span: 1a through 6 -> 1a,1b,2,3,4,5,6 (common IRS layout pattern)
        if s1 and not s2 and n2 > n1:
            first_group = [f"{n1}{chr(c)}" for c in range(ord(s1), ord("z") + 1)]
            numeric_group = [str(n) for n in range(n1 + 1, n2 + 1)]
            return first_group + numeric_group
        return [start, end]
    if not s1 or not s2:
        if not s1 and not s2:
            return [str(n) for n in range(n1, n2 + 1)]
        return [start, end]
    return [f"{n1}{chr(c)}" for c in range(ord(s1), ord(s2) + 1)]


def _parse_line_list(expr: str) -> list[str]:
    cleaned = expr.lower().replace("and", ",").replace("through", "-")
    cleaned = re.sub(r"\bin column\s*\([a-z]\)", "", cleaned)
    cleaned = re.sub(r"\bcolumn\s*\([a-z]\)", "", cleaned)
    cleaned = re.sub(r"\bcolumns?\s*\([a-z]\)\s*and\s*\([a-z]\)", "", cleaned)
    parts = [p.strip() for p in cleaned.split(",") if p.strip()]
    out: list[str] = []
    for part in parts:
        m = re.match(r"^(\d+[a-z]?)\s*-\s*(\d+[a-z]?)$", part)
        if m:
            out.extend(_expand_range(m.group(1), m.group(2)))
            continue
        m2 = re.search(r"(\d+[a-z]?)", part)
        if m2:
            out.append(m2.group(1))
    return out


def _is_parent_placement_line(line: str) -> bool:
    low = line.lower()
    return "enter here and on form 1040" in low or "enter here and on schedule 1" in low


def _candidate_exists(cands: list[dict], source_key: str, target_key: str, rule_type: str) -> bool:
    return any(
        c.get("source_key") == source_key
        and c.get("target_key") == target_key
        and c.get("suggested_rule_type") == rule_type
        for c in cands
    )


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    ref_dir = root / "reference" / "irs" / "2024"
    out_dir = root / "review"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "additional_schedule_connections_2024_review.json"

    schedule_files = sorted(ref_dir.glob("f1040s*--2024.pdf"))
    current_graph_path = root / "sample_1040_w2_2024_relationship_graph.json"
    current_graph = json.loads(current_graph_path.read_text(encoding="utf-8"))
    existing_rules = current_graph.get("rules", [])

    candidates: list[dict] = []
    excluded_directional_refs: list[dict] = []
    for pdf in schedule_files:
        source_form = _form_id_from_filename(pdf.name)
        reader = PdfReader(str(pdf))
        raw = "\n".join((p.extract_text() or "") for p in reader.pages)
        lines = [_normalize(l) for l in raw.splitlines() if _normalize(l)]

        for line in lines:
            source_line = _extract_source_line_id(line)
            if not source_line:
                continue

            source_key = f"{source_form}:0:{source_line}"

            # 1) Arithmetic detection first: Add/Combine lines ...
            add_m = re.search(r"\b(Add|Combine)\s+lines?\s+([^.]+)\.", line, re.IGNORECASE)
            if add_m:
                inputs = _parse_line_list(add_m.group(2))
                if inputs:
                    target_key = source_key
                    already_in_graph = any(
                        r.get("target") == target_key
                        and r.get("type") in {"SUM", "MAX", "DIFFERENCE"}
                        and set(r.get("inputs", [])) == {f"{source_form}:0:{x}" for x in inputs}
                        for r in existing_rules
                    )
                    candidates.append(
                        {
                            "source_pdf": str(pdf.relative_to(root)).replace("\\", "/"),
                            "source_form": source_form,
                            "source_line": source_line,
                            "source_key": source_key,
                            "target_form": source_form,
                            "target_line": source_line,
                            "target_key": target_key,
                            "suggested_rule_type": "SUM",
                            "suggested_inputs": [f"{source_form}:0:{x}" for x in inputs],
                            "already_in_current_graph": already_in_graph,
                            "source_text": line,
                            "note": "Arithmetic rule inferred from Add/Combine phrasing.",
                        }
                    )

            # 2) Cross-form source references ("from Form X, line Y")
            if " line " in line.lower():
                target = _target_form_and_line(line)
                if target:
                    target_form, target_line = target
                    target_key = f"{target_form}:0:{target_line}"
                    already_in_graph = any(
                        r.get("target") == source_key and target_key in r.get("inputs", [])
                        for r in existing_rules
                    )
                    # Directionality rule: skip parent-placement references.
                    if _is_parent_placement_line(line):
                        excluded_directional_refs.append(
                            {
                                "source_pdf": str(pdf.relative_to(root)).replace("\\", "/"),
                                "source_form": source_form,
                                "source_line": source_line,
                                "source_text": line,
                                "reason": "Parent-placement language (already represented from parent form side).",
                            }
                        )
                    else:
                        # Direction is target -> source (leaf receives value from upstream form).
                        candidates.append(
                            {
                                "source_pdf": str(pdf.relative_to(root)).replace("\\", "/"),
                                "source_form": source_form,
                                "source_line": source_line,
                                "source_key": source_key,
                                "target_form": _target_form_and_line(line)[0],
                                "target_line": _target_form_and_line(line)[1],
                                "target_key": target_key,
                                "suggested_rule_type": "EQUALS",
                                "suggested_inputs": [target_key],
                                "suggested_target": source_key,
                                "already_in_current_graph": already_in_graph,
                                "source_text": line,
                                "note": "Cross-form source reference inferred from 'from Form/Schedule ... line ...'.",
                            }
                        )

    # Heuristics from reviewer feedback.
    # Schedule E line 42: sum of multiple possible upstream sources (4835 + K-1 boxes).
    if not _candidate_exists(candidates, "ScheduleE:0:42", "ScheduleE:0:42", "SUM_OPTIONAL"):
        candidates.append(
            {
                "source_pdf": "reference/irs/2024/f1040se--2024.pdf",
                "source_form": "ScheduleE",
                "source_line": "42",
                "source_key": "ScheduleE:0:42",
                "target_form": "ScheduleE",
                "target_line": "42",
                "target_key": "ScheduleE:0:42",
                "suggested_rule_type": "SUM_OPTIONAL",
                "suggested_inputs": [
                    "4835:0:7",
                    "K1-1065:*:box14_code_B",
                    "K1-1120S:*:box17_code_AN",
                    "K1-1041:*:box14_code_F",
                ],
                "already_in_current_graph": False,
                "source_text": "farming and fishing income reported on Form 4835, line 7; Schedule K-1 ... box/code references ... line 42",
                "note": "Optional aggregation sources; missing inputs treated as 0 if absent.",
            }
        )

    # Schedule SE lines 1 and 2: optional multi-source additions (decision documented).
    candidates.append(
        {
            "source_pdf": "reference/irs/2024/f1040sse--2024.pdf",
            "source_form": "ScheduleSE",
            "source_line": "1",
            "source_key": "ScheduleSE:0:1",
            "target_form": "ScheduleSE",
            "target_line": "1",
            "target_key": "ScheduleSE:0:1",
            "suggested_rule_type": "SUM_OPTIONAL",
            "suggested_inputs": ["ScheduleF:0:34", "K1-1065:*:box14_code_B"],
            "already_in_current_graph": False,
            "source_text": "1 a Net farm profit or (loss) from Schedule F, line 34, and farm partnerships, Schedule K-1 (Form 1065), ...",
            "note": "Decision: optional inputs; absent forms contribute 0.",
        }
    )
    candidates.append(
        {
            "source_pdf": "reference/irs/2024/f1040sse--2024.pdf",
            "source_form": "ScheduleSE",
            "source_line": "2",
            "source_key": "ScheduleSE:0:2",
            "target_form": "ScheduleSE",
            "target_line": "2",
            "target_key": "ScheduleSE:0:2",
            "suggested_rule_type": "SUM_OPTIONAL",
            "suggested_inputs": ["ScheduleC:0:31", "K1-1065:*:box14_code_A"],
            "already_in_current_graph": False,
            "source_text": "2 Net profit or (loss) from Schedule C, line 31; and Schedule K-1 (Form 1065), box 14, code A ...",
            "note": "Decision: optional inputs; absent forms contribute 0.",
        }
    )

    # Deduplicate by source/target/rule type.
    deduped = []
    seen = set()
    for c in candidates:
        # Skip Schedule D line 22 question row.
        if c.get("source_form") == "ScheduleD" and c.get("source_line") == "22":
            continue
        # Skip specific backward parent placement rows flagged by reviewer.
        if c.get("source_form") == "Schedule2" and c.get("source_line") in {"3", "21"} and c.get("suggested_rule_type") == "EQUALS":
            continue
        if c.get("source_form") == "Schedule3" and c.get("source_line") in {"8", "15"} and c.get("suggested_rule_type") == "EQUALS":
            continue
        if c.get("source_form") == "ScheduleD" and c.get("source_line") in {"15", "21"} and c.get("suggested_rule_type") == "EQUALS":
            continue

        key = (c["source_key"], c["target_key"], c["suggested_rule_type"])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(c)

    # Remove now-covered/undesired directional leaves per review guidance.
    deduped = [
        c
        for c in deduped
        if not (
            c.get("suggested_rule_type") == "EQUALS"
            and (
                (c.get("source_form") == "ScheduleSE" and c.get("source_line") in {"1", "2"})
                or (c.get("source_form") == "ScheduleE" and c.get("source_line") == "1")
            )
        )
    ]

    payload = {
        "metadata": {
            "description": "Review-only candidate schedule connections extracted from 2024 1040 schedule PDFs.",
            "reference_folder": "reference/irs/2024",
            "generated_from_files": [str(p.name) for p in schedule_files],
            "compared_against_ruleset": "sample_1040_w2_2024_relationship_graph.json",
            "note": "Do not merge automatically; review and approve candidates first.",
            "directionality_rule": "Ignored parent-placement language (e.g., 'Enter here and on Form 1040...') and kept arithmetic rules.",
            "optionality_policy_decision": "For Schedule E line 42 and Schedule SE lines 1/2, this review uses SUM_OPTIONAL with missing inputs treated as 0.",
        },
        "counts": {
            "raw_candidates": len(candidates),
            "deduped_candidates": len(deduped),
            "new_candidates_not_in_graph": sum(1 for c in deduped if not c["already_in_current_graph"]),
            "excluded_directional_refs": len(excluded_directional_refs),
        },
        "excluded_directional_references": excluded_directional_refs,
        "candidates": deduped,
    }
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_path}")
    print(f"Candidates: {len(deduped)} (new: {payload['counts']['new_candidates_not_in_graph']})")


if __name__ == "__main__":
    main()
