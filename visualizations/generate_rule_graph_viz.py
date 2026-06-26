import json
from collections import defaultdict, deque
from pathlib import Path


def _form_id(line_key: str) -> str:
    return line_key.split(":", 1)[0]


def _normalize_rules(rules: list[dict]) -> list[dict]:
    normalized = []
    for rule in rules:
        current = dict(rule)
        if current.get("type") == "EQUALS" and current.get("target"):
            target_form = _form_id(current["target"])
            input_forms = {_form_id(v) for v in current.get("inputs", [])}
            scope = "cross_form" if any(f != target_form for f in input_forms) else "intra_form"
            current["relationship_scope"] = scope
        normalized.append(current)
    return normalized


def _build_producer_and_edges(rules: list[dict]) -> tuple[dict[str, str], list[list[str]]]:
    producer_of = {}
    for rule in rules:
        target = rule.get("target")
        if target:
            producer_of[target] = rule["rule_id"]

    edges: list[list[str]] = []
    seen = set()
    for rule in rules:
        current_id = rule["rule_id"]
        for line in rule.get("inputs", []):
            producer = producer_of.get(line)
            if producer and producer != current_id:
                edge = (producer, current_id)
                if edge not in seen:
                    edges.append([producer, current_id])
                    seen.add(edge)
    return producer_of, edges


def _build_layout(rules: list[dict], edges: list[list[str]]) -> list[dict]:
    rule_ids = [r["rule_id"] for r in rules]
    graph = defaultdict(list)
    in_degree = {rid: 0 for rid in rule_ids}

    for source, target in edges:
        graph[source].append(target)
        in_degree[target] += 1

    queue = deque([rid for rid, degree in in_degree.items() if degree == 0])
    layer_by_rule: dict[str, int] = {}

    while queue:
        current = queue.popleft()
        current_layer = layer_by_rule.get(current, 0)
        for dependent in graph[current]:
            layer_by_rule[dependent] = max(
                layer_by_rule.get(dependent, 0), current_layer + 1
            )
            in_degree[dependent] -= 1
            if in_degree[dependent] == 0:
                queue.append(dependent)

    max_layer = max(layer_by_rule.values(), default=0)
    for rid in rule_ids:
        layer_by_rule.setdefault(rid, max_layer + 1)

    by_layer = defaultdict(list)
    for rid in rule_ids:
        by_layer[layer_by_rule[rid]].append(rid)

    x_gap = 300
    y_gap = 110
    nodes = []
    for layer in sorted(by_layer):
        row = sorted(by_layer[layer])
        for idx, rid in enumerate(row):
            nodes.append(
                {
                    "id": rid,
                    "x": 80 + (layer * x_gap),
                    "y": 80 + (idx * y_gap),
                }
            )
    return nodes


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    graph_json = root / "sample_1040_2024_relationship_graph.json"
    out_dir = root / "visualizations"
    out_dir.mkdir(parents=True, exist_ok=True)

    data = json.loads(graph_json.read_text(encoding="utf-8"))
    rules = _normalize_rules(data["rules"])
    producer_of, edges = _build_producer_and_edges(rules)
    rule_type = {r["rule_id"]: r["type"] for r in rules}
    rule_scope = {r["rule_id"]: r.get("relationship_scope", "") for r in rules}
    positioned_nodes = _build_layout(rules, edges)

    md_lines = [
        "# 2024 Form 1040 Rule Graph",
        "",
        "Generated from `sample_1040_2024_relationship_graph.json`.",
        "",
        "## Mermaid (rule dependency graph)",
        "```mermaid",
        "flowchart LR",
    ]

    for rule in rules:
        rid = rule["rule_id"]
        typ = rule_type[rid]
        scope = rule_scope.get(rid)
        suffix = f" ({scope})" if scope else ""
        md_lines.append(f'    {rid}["{rid}\\\\n{typ}{suffix}"]')

    for source, target in edges:
        md_lines.append(f"    {source} --> {target}")

    md_lines.extend(["```", "", "## Edge List"])

    for i, (source, target) in enumerate(edges, start=1):
        md_lines.append(f"{i}. `{source}` -> `{target}`")

    md_lines.extend(
        [
            "",
            "## Auto-Detected Cross-Form Relationship Rules",
        ]
    )
    cross_form_rules = [r for r in rules if r.get("relationship_scope") == "cross_form"]
    if cross_form_rules:
        for r in cross_form_rules:
            inputs = ", ".join(f"`{i}`" for i in r.get("inputs", []))
            md_lines.append(
                f"- `{r['rule_id']}` ({r['type']}): inputs [{inputs}] -> target `{r['target']}`"
            )
    else:
        md_lines.append("- None")

    (out_dir / "sample_1040_2024_rule_graph.md").write_text(
        "\n".join(md_lines) + "\n", encoding="utf-8"
    )
    (out_dir / "sample_1040_2024_rule_edges.txt").write_text(
        "\n".join(f"{source} -> {target}" for source, target in edges) + "\n",
        encoding="utf-8",
    )

    html_payload = {
        "nodes": [
            {
                "id": n["id"],
                "type": rule_type[n["id"]],
                "relationship_scope": rule_scope[n["id"]],
                "x": n["x"],
                "y": n["y"],
            }
            for n in positioned_nodes
        ],
        "edges": [{"source": s, "target": t} for s, t in edges],
        "producer_of": producer_of,
    }

    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>2024 Form 1040 Rule Graph</title>
  <style>
    body {{
      margin: 0;
      font-family: Arial, sans-serif;
      background: #0b1020;
      color: #dbe2ff;
      display: grid;
      grid-template-columns: minmax(880px, 1fr) 360px;
      height: 100vh;
    }}
    #canvasWrap {{
      overflow: auto;
      border-right: 1px solid #26314f;
      background: #070b16;
    }}
    #graphSvg {{
      width: 100%;
      min-width: 1800px;
      min-height: 1200px;
      height: 100%;
    }}
    #side {{
      padding: 14px 16px;
      overflow: auto;
    }}
    .meta {{
      font-size: 12px;
      color: #9db0ff;
      margin-bottom: 14px;
      line-height: 1.4;
    }}
    .edge {{
      font-family: Consolas, monospace;
      font-size: 12px;
      padding: 6px 8px;
      border-radius: 6px;
      margin-bottom: 4px;
      cursor: pointer;
      border: 1px solid transparent;
      color: #c6d3ff;
    }}
    .edge:hover {{
      background: #1a2340;
      border-color: #445ea8;
    }}
    .edge.active {{
      background: #2d3b66;
      border-color: #8fb2ff;
      color: #ffffff;
    }}
    .node-label {{
      font-size: 11px;
      fill: #ffffff;
      pointer-events: none;
    }}
  </style>
</head>
<body>
  <div id="canvasWrap">
    <svg id="graphSvg" viewBox="0 0 2200 1400">
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M 0 0 L 10 5 L 0 10 z" fill="#7d93cf"></path>
        </marker>
      </defs>
      <g id="edges"></g>
      <g id="nodes"></g>
    </svg>
  </div>
  <aside id="side">
    <h2 style="margin: 4px 0 8px;">2024 Form 1040 Rule Graph</h2>
    <div class="meta">
      Click an edge in the list to highlight it in the graph.<br/>
      Nodes are rules; edges represent producer-rule -> dependent-rule.
    </div>
    <div id="edgeList"></div>
  </aside>
  <script>
    const data = {json.dumps(html_payload)};
    const byId = new Map(data.nodes.map(n => [n.id, n]));

    const nodeColors = {{
      SUM: "#2f6fed",
      DIFFERENCE: "#d87b1f",
      EQUALS: "#1f9d6e",
      MAX: "#a75aff",
      MIN: "#a75aff",
      CONDITIONAL: "#8f2ca8",
      LOOKUP: "#8a4f1d",
      DEFAULT: "#3f4f76"
    }};

    const edgesGroup = document.getElementById("edges");
    const nodesGroup = document.getElementById("nodes");
    const edgeList = document.getElementById("edgeList");

    function createNode(node) {{
      const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
      const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
      rect.setAttribute("x", node.x);
      rect.setAttribute("y", node.y);
      rect.setAttribute("width", 230);
      rect.setAttribute("height", 52);
      rect.setAttribute("rx", 8);
      rect.setAttribute("fill", nodeColors[node.type] || nodeColors.DEFAULT);
      rect.setAttribute("stroke", "#dce6ff");
      rect.setAttribute("stroke-opacity", "0.2");

      const title = document.createElementNS("http://www.w3.org/2000/svg", "text");
      title.setAttribute("x", node.x + 10);
      title.setAttribute("y", node.y + 22);
      title.setAttribute("class", "node-label");
      title.textContent = node.id;

      const subtype = document.createElementNS("http://www.w3.org/2000/svg", "text");
      subtype.setAttribute("x", node.x + 10);
      subtype.setAttribute("y", node.y + 40);
      subtype.setAttribute("class", "node-label");
      subtype.setAttribute("fill", "#d7e4ff");
      subtype.textContent = node.relationship_scope ? `${{node.type}} (${{node.relationship_scope}})` : node.type;

      g.appendChild(rect);
      g.appendChild(title);
      g.appendChild(subtype);
      nodesGroup.appendChild(g);
    }}

    function createEdge(edge, index) {{
      const source = byId.get(edge.source);
      const target = byId.get(edge.target);
      const line = document.createElementNS("http://www.w3.org/2000/svg", "path");

      const sx = source.x + 230;
      const sy = source.y + 26;
      const tx = target.x;
      const ty = target.y + 26;
      const c1x = sx + 60;
      const c2x = tx - 60;
      line.setAttribute("d", `M ${{sx}} ${{sy}} C ${{c1x}} ${{sy}}, ${{c2x}} ${{ty}}, ${{tx}} ${{ty}}`);
      line.setAttribute("stroke", "#7d93cf");
      line.setAttribute("stroke-width", "2");
      line.setAttribute("fill", "none");
      line.setAttribute("marker-end", "url(#arrow)");
      line.dataset.edgeId = String(index);
      edgesGroup.appendChild(line);

      const item = document.createElement("div");
      item.className = "edge";
      item.textContent = `${{index + 1}}. ${{edge.source}} -> ${{edge.target}}`;
      item.dataset.edgeId = String(index);
      item.addEventListener("click", () => activateEdge(index));
      edgeList.appendChild(item);
    }}

    function activateEdge(index) {{
      document.querySelectorAll(".edge").forEach(el => el.classList.remove("active"));
      document.querySelectorAll("path[data-edge-id]").forEach(path => {{
        path.setAttribute("stroke", "#7d93cf");
        path.setAttribute("stroke-width", "2");
      }});

      const edgeItem = document.querySelector(`.edge[data-edge-id='${{index}}']`);
      const edgePath = document.querySelector(`path[data-edge-id='${{index}}']`);
      if (edgeItem) edgeItem.classList.add("active");
      if (edgePath) {{
        edgePath.setAttribute("stroke", "#ffd166");
        edgePath.setAttribute("stroke-width", "4");
      }}
    }}

    data.nodes.forEach(createNode);
    data.edges.forEach(createEdge);
  </script>
</body>
</html>
"""

    (out_dir / "sample_1040_2024_rule_graph.html").write_text(
        html, encoding="utf-8"
    )


if __name__ == "__main__":
    main()
