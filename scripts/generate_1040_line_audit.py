import json
import re
from pathlib import Path

from pypdf import PdfReader


def _extract_1040_rows(pdf_path: Path) -> list[dict]:
    raw = "\n".join((page.extract_text() or "") for page in PdfReader(str(pdf_path)).pages)
    raw = raw.replace("\u2013", "-").replace("\u2014", "-").replace("\u00a0", " ")
    lines = [re.sub(r"\s+", " ", line).strip() for line in raw.splitlines() if line.strip()]

    rows = []
    for line in lines:
        m = re.search(r"(\d+[a-z]?)\s*$", line)
        if not m:
            continue
        line_id = m.group(1)
        if not re.match(r"^\d+[a-z]?$", line_id):
            continue
        rows.append({"line_id": line_id, "text": line})

    # Preserve first appearance order, dedupe repeated OCR-like rows.
    seen = set()
    deduped = []
    for row in rows:
        if row["line_id"] in seen:
            continue
        deduped.append(row)
        seen.add(row["line_id"])
    return deduped


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    pdf_path = root / "reference" / "irs" / "2024" / "f1040--2024.pdf"
    graph_path = root / "sample_1040_2024_relationship_graph.json"
    out_path = root / "visualizations" / "1040_line_relationship_audit.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    rows = _extract_1040_rows(pdf_path)
    graph = json.loads(graph_path.read_text(encoding="utf-8"))
    rules = graph.get("rules", [])

    relevant_line_ids = set()
    for rule in rules:
        target = rule.get("target", "")
        if target.startswith("1040:0:"):
            relevant_line_ids.add(target.split(":")[-1])
        for line in rule.get("inputs", []):
            if isinstance(line, str) and line.startswith("1040:0:"):
                relevant_line_ids.add(line.split(":")[-1])

    by_target = {}
    for rule in rules:
        target = rule.get("target", "")
        if not target.startswith("1040:0:"):
            continue
        target_line = target.split(":")[-1]
        by_target.setdefault(target_line, []).append(rule)

    def sort_key(line_id: str) -> tuple[int, str]:
        m = re.match(r"^(\d+)([a-z]?)$", line_id)
        if not m:
            return (9999, line_id)
        return (int(m.group(1)), m.group(2))

    row_by_line = {row["line_id"]: row["text"] for row in rows if row["line_id"] in relevant_line_ids}
    ordered_line_ids = sorted(relevant_line_ids, key=sort_key)

    md = [
        "# Form 1040 (2024) Line-by-Line Relationship Audit",
        "",
        "Generated from `reference/irs/2024/f1040--2024.pdf` and `sample_1040_2024_relationship_graph.json`.",
        "",
        "Use this to review each 1040 line in order and verify derived relationships.",
        "",
    ]

    for line_id in ordered_line_ids:
        row_text = row_by_line.get(line_id, f"(No direct PDF row text captured for line {line_id})")
        rules_for_line = by_target.get(line_id, [])
        md.append(f"## Line {line_id}")
        md.append(f"- Form text: `{row_text}`")
        if rules_for_line:
            md.append("- Derived relationship rule(s):")
            for r in sorted(rules_for_line, key=lambda x: x["rule_id"]):
                inputs = ", ".join(f"`{i}`" for i in r.get("inputs", []))
                scope = r.get("relationship_scope")
                scope_text = f", scope: `{scope}`" if scope else ""
                md.append(
                    f"  - `{r['rule_id']}` | type: `{r.get('type')}` | inputs: [{inputs}] | target: `{r.get('target')}`{scope_text}"
                )
        else:
            md.append("- Derived relationship rule(s): **None found**")
        md.append("")

    out_path.write_text("\n".join(md), encoding="utf-8")
    print(f"Wrote {out_path}")
    print(f"Audited lines: {len(ordered_line_ids)}")


if __name__ == "__main__":
    main()
