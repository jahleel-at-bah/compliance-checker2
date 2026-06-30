import json
import re
from pathlib import Path

from pypdf import PdfReader


PERSONAL_FORM_FILES = [
    "f1040x--2024.pdf",
    "f1116--2024.pdf",
    "f2106--2024.pdf",
    "f2210--2024.pdf",
    "f2441--2024.pdf",
    "f2555--2024.pdf",
    "f3903--2024.pdf",
    "f4137--2024.pdf",
    "f4684--2024.pdf",
    "f5329--2024.pdf",
    "f5695--2024.pdf",
    "f6251--2024.pdf",
    "f8396--2024.pdf",
    "f8606--2024.pdf",
    "f8853--2024.pdf",
    "f8863--2024.pdf",
    "f8880--2024.pdf",
    "f8889--2024.pdf",
    "f8949--2024.pdf",
    "f8959--2024.pdf",
    "f8960--2024.pdf",
    "f8962--2024.pdf",
    "f8995--2024.pdf",
    "f8995a--2024.pdf",
    "fw2--2024.pdf",
]


def _form_id_from_filename(name: str) -> str:
    stem = name.replace(".pdf", "").lower()
    mapping = {
        "fw2--2024": "W2",
    }
    if stem in mapping:
        return mapping[stem]
    m = re.match(r"^f([0-9]+[a-z]?)--2024$", stem)
    if m:
        return m.group(1).upper()
    return stem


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


def _expand_range(start: str, end: str) -> list[str]:
    m_start = re.match(r"^(\d+)([a-z]?)$", start, re.IGNORECASE)
    m_end = re.match(r"^(\d+)([a-z]?)$", end, re.IGNORECASE)
    if not m_start or not m_end:
        return [start, end]
    n1, s1 = int(m_start.group(1)), m_start.group(2).lower()
    n2, s2 = int(m_end.group(1)), m_end.group(2).lower()
    if n1 != n2:
        if not s1 and not s2 and n2 > n1:
            return [str(n) for n in range(n1, n2 + 1)]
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
            return f"Schedule{m.group(1)}", m.group(2)
        return m.group(1), m.group(2)
    return None


def _is_parent_placement_line(line: str) -> bool:
    low = line.lower()
    return "enter here and on form 1040" in low or "enter this amount on form 1040" in low


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    ref_dir = root / "reference" / "irs" / "2024"
    out_dir = root / "review"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "additional_personal_forms_connections_2024_review.json"

    existing_graph_path = root / "graphs" / "current" / "relationships_graph.json"
    existing_graph = json.loads(existing_graph_path.read_text(encoding="utf-8"))
    existing_rules = existing_graph.get("rules", [])

    candidates: list[dict] = []
    excluded_directional_refs: list[dict] = []

    for fn in PERSONAL_FORM_FILES:
        pdf = ref_dir / fn
        if not pdf.exists():
            continue
        source_form = _form_id_from_filename(pdf.name)
        text = "\n".join((p.extract_text() or "") for p in PdfReader(str(pdf)).pages)
        lines = [_normalize(l) for l in text.splitlines() if _normalize(l)]

        for line in lines:
            source_line = _extract_source_line_id(line)
            if not source_line:
                continue
            source_key = f"{source_form}:0:{source_line}"

            add_m = re.search(r"\b(Add|Combine)\s+lines?\s+([^.]+)\.", line, re.IGNORECASE)
            if add_m:
                inputs = _parse_line_list(add_m.group(2))
                if inputs:
                    target_key = source_key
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
                            "source_text": line,
                            "note": "Arithmetic rule inferred from Add/Combine phrasing.",
                        }
                    )

            target = _target_form_and_line(line)
            if target:
                target_form, target_line = target
                target_key = f"{target_form}:0:{target_line}"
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
                    candidates.append(
                        {
                            "source_pdf": str(pdf.relative_to(root)).replace("\\", "/"),
                            "source_form": source_form,
                            "source_line": source_line,
                            "source_key": source_key,
                            "target_form": target_form,
                            "target_line": target_line,
                            "target_key": target_key,
                            "suggested_rule_type": "EQUALS",
                            "suggested_inputs": [target_key],
                            "suggested_target": source_key,
                            "source_text": line,
                            "note": "Cross-form source reference inferred from 'from Form/Schedule ... line ...'.",
                        }
                    )

    # Deduplicate and mark existing matches.
    deduped = []
    seen = set()
    for c in candidates:
        key = (c["source_key"], c["target_key"], c["suggested_rule_type"], tuple(c.get("suggested_inputs", [])))
        if key in seen:
            continue
        seen.add(key)
        already_in_graph = any(
            r.get("target") == c.get("suggested_target", c["target_key"])
            and r.get("type") == c["suggested_rule_type"]
            and r.get("inputs", []) == c.get("suggested_inputs", [])
            for r in existing_rules
        )
        c["already_in_current_graph"] = already_in_graph
        deduped.append(c)

    payload = {
        "metadata": {
            "description": "Review-only candidate connections extracted from additional 2024 personal-return forms.",
            "reference_folder": "reference/irs/2024",
            "generated_from_files": PERSONAL_FORM_FILES,
            "compared_against_ruleset": "graphs/current/relationships_graph.json",
            "directionality_rule": "Ignored parent-placement language and kept arithmetic rules.",
            "note": "Do not merge automatically; review and approve candidates first.",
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
