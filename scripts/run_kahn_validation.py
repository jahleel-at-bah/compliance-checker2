import argparse
import json
from collections import defaultdict, deque
from pathlib import Path
from typing import Any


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


def _num(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    raise ValueError(f"Non-numeric value: {value}")


def _resolve_inputs(inputs: list[str], facts: dict[str, Any]) -> list[str]:
    resolved: list[str] = []
    for key in inputs:
        if isinstance(key, str) and "*" in key:
            prefix, suffix = key.split("*", 1)
            matched = sorted([f for f in facts if f.startswith(prefix) and f.endswith(suffix)])
            resolved.extend(matched)
        else:
            resolved.append(key)
    return resolved


def _evaluate_rule(rule: dict, facts: dict[str, Any]) -> tuple[str, str]:
    rtype = rule.get("type")
    inputs = _resolve_inputs(rule.get("inputs", []), facts)
    target = rule.get("target")
    tol = float(rule.get("tolerance", 0))

    if rtype == "ANY_OF":
        if target not in facts:
            return "missing_data", f"Missing target {target}"
        present = [k for k in inputs if k in facts]
        if not present:
            return "missing_data", "No alternative input present"
        target_value = _num(facts[target])
        passed = any(abs(_num(facts[k]) - target_value) <= tol for k in present)
        return ("ok" if passed else "fail", f"ANY_OF checked {present}")

    if target and target not in facts:
        return "missing_data", f"Missing target {target}"
    missing_inputs = [k for k in inputs if k not in facts]
    if missing_inputs:
        return "missing_data", f"Missing inputs: {missing_inputs}"

    if rtype == "SUM":
        expected = sum(_num(facts[k]) for k in inputs)
        target_value = _num(facts[target])
        passed = abs(expected - target_value) <= tol
        return ("ok" if passed else "fail", f"sum={expected} target={target_value} tol={tol}")
    if rtype == "DIFFERENCE":
        expected = _num(facts[inputs[0]]) - _num(facts[inputs[1]])
        target_value = _num(facts[target])
        passed = abs(expected - target_value) <= tol
        return ("ok" if passed else "fail", f"diff={expected} target={target_value} tol={tol}")
    if rtype == "MAX":
        expected = max(_num(facts[inputs[0]]) - _num(facts[inputs[1]]), 0)
        target_value = _num(facts[target])
        passed = abs(expected - target_value) <= tol
        return ("ok" if passed else "fail", f"maxdiff={expected} target={target_value} tol={tol}")
    if rtype == "EQUALS":
        expected = _num(facts[inputs[0]])
        target_value = _num(facts[target])
        passed = abs(expected - target_value) <= tol
        return ("ok" if passed else "fail", f"equals={expected} target={target_value} tol={tol}")

    return "skipped", f"Unsupported rule type {rtype}"


def run_validation(rules: list[dict], facts: dict[str, Any]) -> dict:
    rule_by_id = {r["rule_id"]: r for r in rules}
    producer_of, graph, in_degree = _build_graph(rules)
    order, cyclic_rules = _kahn_order(graph, in_degree)

    results: dict[str, dict[str, Any]] = {}
    for rid in order:
        rule = rule_by_id[rid]
        status, detail = _evaluate_rule(rule, facts)
        upstream_failed = any(
            results.get(producer_of.get(line), {}).get("status") == "fail"
            for line in rule.get("inputs", [])
            if line in producer_of
        )
        results[rid] = {
            "status": status,
            "root_cause": status == "fail" and not upstream_failed,
            "upstream_failed": upstream_failed,
            "detail": detail,
        }

    failed = [rid for rid, val in results.items() if val["status"] == "fail"]
    root_causes = [rid for rid, val in results.items() if val["root_cause"]]

    propagation: dict[str, list[str]] = {}
    for root_rid in root_causes:
        seen = set()
        queue = deque([root_rid])
        descendants: list[str] = []
        while queue:
            cur = queue.popleft()
            for dep in graph.get(cur, []):
                if dep in seen:
                    continue
                seen.add(dep)
                queue.append(dep)
                if results.get(dep, {}).get("status") == "fail":
                    descendants.append(dep)
        propagation[root_rid] = descendants

    return {
        "topological_order": order,
        "cyclic_rules": cyclic_rules,
        "results": results,
        "summary": {
            "failed_rules": failed,
            "root_causes": root_causes,
            "propagation": propagation,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generic Kahn-based validation + root-cause tracing.")
    parser.add_argument("--ruleset", required=True, help="Path to ruleset JSON with a top-level 'rules' list.")
    parser.add_argument("--facts", required=True, help="Path to facts JSON object.")
    parser.add_argument("--output", required=True, help="Path to write result JSON.")
    args = parser.parse_args()

    ruleset_path = Path(args.ruleset)
    facts_path = Path(args.facts)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    ruleset_payload = json.loads(ruleset_path.read_text(encoding="utf-8"))
    facts_payload = json.loads(facts_path.read_text(encoding="utf-8"))
    rules = ruleset_payload.get("rules", [])
    if not isinstance(rules, list):
        raise ValueError("Ruleset must contain a top-level 'rules' list.")
    if not isinstance(facts_payload, dict):
        raise ValueError("Facts JSON must be a top-level object/map.")

    result = run_validation(rules, facts_payload)
    result["metadata"] = {
        "ruleset_path": str(ruleset_path),
        "facts_path": str(facts_path),
        "rule_count": len(rules),
    }
    output_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {output_path}")
    print(f"Rules: {len(rules)} | Failed: {len(result['summary']['failed_rules'])}")


if __name__ == "__main__":
    main()
