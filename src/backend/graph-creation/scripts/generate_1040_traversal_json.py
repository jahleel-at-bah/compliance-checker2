import json
from collections import defaultdict, deque
from pathlib import Path


def _build_graph(rules: list[dict]) -> tuple[dict[str, str], dict[str, list[str]], dict[str, int]]:
    producer_of: dict[str, str] = {}
    for rule in rules:
        target = rule.get("target")
        if target:
            producer_of[target] = rule["rule_id"]

    graph: dict[str, list[str]] = defaultdict(list)
    in_degree = {r["rule_id"]: 0 for r in rules}
    seen_edges: set[tuple[str, str]] = set()

    for rule in rules:
        rid = rule["rule_id"]
        for line in rule.get("inputs", []):
            producer = producer_of.get(line)
            if producer and producer != rid and (producer, rid) not in seen_edges:
                graph[producer].append(rid)
                in_degree[rid] += 1
                seen_edges.add((producer, rid))

    for rid in in_degree:
        graph.setdefault(rid, [])
    return producer_of, graph, in_degree


def _kahn_order(graph: dict[str, list[str]], in_degree: dict[str, int]) -> tuple[list[str], list[str]]:
    degrees = dict(in_degree)
    queue = deque(sorted([rid for rid, d in degrees.items() if d == 0]))
    order: list[str] = []

    while queue:
        rid = queue.popleft()
        order.append(rid)
        for dep in graph[rid]:
            degrees[dep] -= 1
            if degrees[dep] == 0:
                queue.append(dep)

    cyclic = sorted([rid for rid, d in degrees.items() if d > 0])
    if cyclic:
        order.extend(cyclic)
    return order, cyclic


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    source = root / "sample_1040_2024_relationship_graph.json"
    out = root / "sample_1040_2024_traversal_graph.json"

    payload = json.loads(source.read_text(encoding="utf-8"))
    rules = payload.get("rules", [])
    rule_by_id = {r["rule_id"]: r for r in rules}

    producer_of, graph, in_degree = _build_graph(rules)
    order, cyclic_rules = _kahn_order(graph, in_degree)

    traversable = {
        "metadata": {
            **payload.get("metadata", {}),
            "derived_from": "sample_1040_2024_relationship_graph.json",
            "purpose": "Traversal-ready rule graph for validation and root-cause analysis.",
        },
        "rules": rules,
        "rule_by_id": rule_by_id,
        "producer_of": producer_of,
        "rule_graph": graph,
        "in_degree": in_degree,
        "topological_order": order,
        "cyclic_rules": cyclic_rules,
    }
    out.write_text(json.dumps(traversable, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out}")
    print(f"Rules: {len(rules)} | Cyclic: {len(cyclic_rules)}")


if __name__ == "__main__":
    main()
