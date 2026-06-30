import json
import argparse
from collections import defaultdict
from pathlib import Path


def _compute_layers(graph: dict[str, list[str]], order: list[str]) -> dict[str, int]:
    layer = {rid: 0 for rid in order}
    for rid in order:
        for dep in graph.get(rid, []):
            layer[dep] = max(layer.get(dep, 0), layer[rid] + 1)
    return layer


def _form_from_key(key: str | None) -> str:
    if not key or ":" not in key:
        return "UNKNOWN"
    return key.split(":", 1)[0]


def _form_origin(rule: dict) -> str:
    # Default to target form. For explicit cross-form mapping rules, color by
    # upstream source form so external dependencies stand out in the DAG.
    target_form = _form_from_key(rule.get("target"))
    inputs = rule.get("inputs", [])
    if rule.get("relationship_scope") == "cross_form" and inputs:
        upstream_form = _form_from_key(inputs[0])
        if upstream_form != "UNKNOWN":
            return upstream_form
    return target_form


def main() -> None:
    parser = argparse.ArgumentParser(description="Render interactive HTML visualization for traversal DAG JSON.")
    parser.add_argument("--traversal", help="Path to traversal graph JSON.")
    parser.add_argument("--output", help="Path to output HTML.")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    traversal_path = Path(args.traversal) if args.traversal else root / "sample_1040_2024_traversal_graph.json"
    html_out = Path(args.output) if args.output else root / "visualizations" / "1040_traversal_dag.html"
    html_out.parent.mkdir(parents=True, exist_ok=True)

    data = json.loads(traversal_path.read_text(encoding="utf-8"))
    graph = data["rule_graph"]
    order = data["topological_order"]
    rules = data["rule_by_id"]
    layers = _compute_layers(graph, order)

    by_layer = defaultdict(list)
    for rid in order:
        by_layer[layers[rid]].append(rid)

    nodes = []
    x_gap = 340
    y_gap = 110
    for layer_idx in sorted(by_layer):
        row = by_layer[layer_idx]
        for i, rid in enumerate(row):
            rule = rules[rid]
            inputs = [str(v) for v in rule.get("inputs", [])]
            form_origin = _form_origin(rules[rid])
            nodes.append(
                {
                    "id": rid,
                    "x": 60 + layer_idx * x_gap,
                    "y": 60 + i * y_gap,
                    "type": rule.get("type", "UNKNOWN"),
                    "form_origin": form_origin,
                    "inputs": inputs,
                    "target": str(rule.get("target", "")),
                }
            )

    edges = []
    for src, targets in graph.items():
        for dst in targets:
            edges.append({"source": src, "target": dst})

    payload = {"nodes": nodes, "edges": edges}

    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Traversal DAG</title>
  <style>
    body {{
      margin: 0;
      font-family: Arial, sans-serif;
      background: #0b1020;
      color: #dbe2ff;
      display: grid;
      grid-template-columns: minmax(900px, 1fr) 360px;
      height: 100vh;
    }}
    #left {{ overflow: auto; border-right: 1px solid #2a3657; }}
    #svg {{ width: 100%; min-width: 2600px; min-height: 1800px; height: 100%; }}
    #right {{ overflow: auto; padding: 12px; }}
    .item {{
      font-family: Consolas, monospace;
      font-size: 12px;
      margin-bottom: 4px;
      padding: 6px 8px;
      border-radius: 6px;
      cursor: pointer;
      border: 1px solid transparent;
      color: #cdd9ff;
    }}
    .item:hover {{ background: #1a2544; border-color: #4963ab; }}
    .item.active {{ background: #2f4475; border-color: #9fb7ff; color: #fff; }}
    .label {{ fill: #fff; font-size: 11px; pointer-events: none; }}
  </style>
</head>
<body>
  <div id="left">
    <svg id="svg" viewBox="0 0 3000 1900">
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M 0 0 L 10 5 L 0 10 z" fill="#7f94ca"></path>
        </marker>
      </defs>
      <g id="edges"></g>
      <g id="nodes"></g>
    </svg>
  </div>
  <div id="right">
    <h3 style="margin-top:4px;">Traversal DAG</h3>
    <div style="font-size:12px; color:#9fb1ee; margin-bottom:10px;">
      Built from `{traversal_path.name}`.<br/>
      Column = dependency layer from Kahn-style traversal order.<br/>
      Click an edge to highlight it.
    </div>
    <div id="legend" style="font-size:12px; color:#b6c6ff; margin-bottom:10px;"></div>
    <div id="edgeList"></div>
  </div>
  <script>
    const data = {json.dumps(payload)};
    const byId = new Map(data.nodes.map(n => [n.id, n]));
    const formPalette = {{
      "1040": "#2f6fed",
      "W2": "#1f9d6e",
      "Schedule1": "#d87b1f",
      "Schedule2": "#a75aff",
      "Schedule3": "#2fb8a8",
      "Schedule8812": "#e06f8b",
      "8863": "#c24aa2",
      "8995": "#8a7a2f",
      "8995-A": "#6f8f2a",
      "8839": "#2a8f6f",
      "8919": "#8f5a2a",
      "2441": "#2a6f8f",
      "1099": "#7a4ae0",
      "UNKNOWN": "#3d4e77",
      "DEFAULT": "#3d4e77"
    }};

    const edgeLayer = document.getElementById("edges");
    const nodeLayer = document.getElementById("nodes");
    const edgeList = document.getElementById("edgeList");
    const legend = document.getElementById("legend");

    function drawLegend() {{
      const forms = [...new Set(data.nodes.map(n => n.form_origin))].sort();
      legend.innerHTML = forms.map(f => {{
        const color = formPalette[f] || formPalette.DEFAULT;
        return `<span style="display:inline-flex; align-items:center; margin-right:10px; margin-bottom:6px;">
          <span style="display:inline-block; width:10px; height:10px; background:${{color}}; border-radius:2px; margin-right:5px;"></span>${{f}}
        </span>`;
      }}).join("");
    }}

    function drawNode(node) {{
      const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
      const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
      rect.setAttribute("x", node.x);
      rect.setAttribute("y", node.y);
      rect.setAttribute("width", 250);
      rect.setAttribute("height", 52);
      rect.setAttribute("rx", 8);
      rect.setAttribute("fill", formPalette[node.form_origin] || formPalette.DEFAULT);
      rect.setAttribute("stroke", "#ffffff33");

      const tip = document.createElementNS("http://www.w3.org/2000/svg", "title");
      const inputsText = node.inputs.length ? node.inputs.join(", ") : "(none)";
      tip.textContent = `Rule: ${{node.id}}\nType: ${{node.type}}\nTarget: ${{node.target || "(none)"}}\nInputs: ${{inputsText}}`;
      rect.appendChild(tip);

      const t1 = document.createElementNS("http://www.w3.org/2000/svg", "text");
      t1.setAttribute("x", node.x + 10);
      t1.setAttribute("y", node.y + 22);
      t1.setAttribute("class", "label");
      t1.textContent = node.id;

      const t2 = document.createElementNS("http://www.w3.org/2000/svg", "text");
      t2.setAttribute("x", node.x + 10);
      t2.setAttribute("y", node.y + 39);
      t2.setAttribute("class", "label");
      t2.textContent = `${{node.form_origin}} | ${{node.type}}`;

      g.appendChild(rect);
      g.appendChild(t1);
      g.appendChild(t2);
      nodeLayer.appendChild(g);
    }}

    function drawEdge(edge, i) {{
      const s = byId.get(edge.source);
      const t = byId.get(edge.target);
      const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
      const sx = s.x + 250, sy = s.y + 26, tx = t.x, ty = t.y + 26;
      const c1 = sx + 70, c2 = tx - 70;
      p.setAttribute("d", `M ${{sx}} ${{sy}} C ${{c1}} ${{sy}}, ${{c2}} ${{ty}}, ${{tx}} ${{ty}}`);
      p.setAttribute("stroke", "#7f94ca");
      p.setAttribute("stroke-width", "2");
      p.setAttribute("fill", "none");
      p.setAttribute("marker-end", "url(#arrow)");
      p.dataset.id = String(i);
      edgeLayer.appendChild(p);

      const item = document.createElement("div");
      item.className = "item";
      item.textContent = `${{i+1}}. ${{edge.source}} -> ${{edge.target}}`;
      item.dataset.id = String(i);
      item.onclick = () => activate(i);
      edgeList.appendChild(item);
    }}

    function activate(i) {{
      document.querySelectorAll(".item").forEach(x => x.classList.remove("active"));
      document.querySelectorAll("path[data-id]").forEach(p => {{
        p.setAttribute("stroke", "#7f94ca");
        p.setAttribute("stroke-width", "2");
      }});
      const li = document.querySelector(`.item[data-id='${{i}}']`);
      const path = document.querySelector(`path[data-id='${{i}}']`);
      if (li) li.classList.add("active");
      if (path) {{
        path.setAttribute("stroke", "#ffd166");
        path.setAttribute("stroke-width", "4");
      }}
    }}

    data.nodes.forEach(drawNode);
    data.edges.forEach(drawEdge);
    drawLegend();
  </script>
</body>
</html>
"""

    html_out.write_text(html, encoding="utf-8")
    print(f"Wrote {html_out}")
    print(f"Nodes: {len(nodes)} | Edges: {len(edges)}")


if __name__ == "__main__":
    main()
