from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Any, Dict, List, Optional, Tuple
from decimal import Decimal, InvalidOperation
import uvicorn
import re
import json
import logging
from pathlib import Path

app = FastAPI(title="1040 Rules Compliance Service")

# ---- Logging setup: prints to console ----
logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("rules-evaluator")

RULESET_PATH = Path(__file__).resolve().parent / "ruleset.json"


# ---- Helpers ---------------------------------------------------------------

def to_decimal(val: Any, missing_is_zero: bool = True) -> Tuple[Decimal, bool]:
    """
    Convert val to Decimal. If val is None/missing and missing_is_zero=True, return Decimal(0) and warn flag True.
    Returns:
        (decimal_value, warned_missing_zero)
    """
    if val is None:
        return (Decimal(0), True) if missing_is_zero else (None, False)

    # Convert booleans to numeric 1/0 to avoid hard crashes in arithmetic, but warn upstream.
    if isinstance(val, bool):
        return (Decimal(1 if val else 0), True)

    try:
        # Use str() for Decimal to avoid binary float artifacts
        return (Decimal(str(val)), False)
    except (InvalidOperation, TypeError):
        raise ValueError(f"Non-numeric value encountered: {val!r}")


def parse_reference(ref: str) -> Dict[str, Any]:
    """
    Parse a reference like '1040:0:11', 'Schedule1:0:26', or 'W2:*:box1'
    Returns dict with keys: form, instance, line, wildcard(bool)
    """
    parts = ref.split(":")
    if len(parts) != 3:
        raise ValueError(f"Bad reference format: {ref}")
    form, instance, line = parts
    wildcard = instance == "*"
    return {"form": form, "instance": instance, "line": line, "wildcard": wildcard}


def ref_to_key(form: str, instance: str, line: str) -> str:
    """
    Map ('1040','0','11') -> '1040_0_11', ('W2','0','box1') -> 'W2_0_box1'
    """
    return f"{form}_{instance}_{line}"


def get_value_from_values(values: Dict[str, Any], ref: str, missing_is_zero: bool = True) -> Tuple[Decimal, List[str]]:
    """
    Resolve a single reference or wildcard aggregate from 'values'.
    Returns (Decimal value, warnings list)
    """
    info = parse_reference(ref)
    warnings = []

    if info["wildcard"]:
        # Aggregate all instances: pattern like ^W2_\d+_box1$
        pattern = re.compile(rf"^{re.escape(info['form'])}_(\d+|[A-Za-z0-9]+)_{re.escape(info['line'])}$")
        agg = Decimal(0)
        matched_any = False
        for k, v in values.items():
            if pattern.match(k):
                matched_any = True
                d, warned = to_decimal(v, missing_is_zero=True)
                agg += d
                if warned:
                    warnings.append(f"Input {k} treated as {int(bool(v)) if isinstance(v, bool) else '0'} for wildcard aggregate.")
        if not matched_any:
            # No matching keys — treat as 0 with a warning
            warnings.append(f"No instances found for wildcard {info['form']}:*:{info['line']}; using 0.")
        return agg, warnings

    # Non-wildcard single key
    key = ref_to_key(info["form"], info["instance"], info["line"])
    if key not in values:
        d, warned = to_decimal(None, missing_is_zero=True)
        if warned:
            warnings.append(f"Missing key {key}; treated as 0.")
        return d, warnings

    d, warned = to_decimal(values[key], missing_is_zero=True)
    if warned and isinstance(values[key], bool):
        warnings.append(f"Key {key} boolean {values[key]} treated as {1 if values[key] else 0}.")
    elif warned:
        warnings.append(f"Key {key} was None; treated as 0.")
    return d, warnings


def compute_expected(rule: Dict[str, Any], values: Dict[str, Any]) -> Tuple[Optional[Decimal], List[str]]:
    """
    Compute expected value given rule type and inputs.
    Supports: EQUALS, DIFFERENCE, SUM, MAX (specific formula).
    Returns (expected_value or None, warnings list)
    """
    rtype = rule.get("type")
    inputs = rule.get("inputs", [])
    warnings: List[str] = []

    if rtype == "EQUALS":
        if not inputs:
            raise ValueError(f"Rule {rule.get('rule_id')} missing 'inputs' for EQUALS.")
        val, w = get_value_from_values(values, inputs[0])
        warnings.extend(w)
        return val, warnings

    elif rtype == "DIFFERENCE":
        if len(inputs) < 2:
            raise ValueError(f"Rule {rule.get('rule_id')} needs 2 inputs for DIFFERENCE.")
        a, w1 = get_value_from_values(values, inputs[0])
        b, w2 = get_value_from_values(values, inputs[1])
        warnings.extend(w1)
        warnings.extend(w2)
        return a - b, warnings

    elif rtype == "SUM":
        total = Decimal(0)
        for inp in inputs:
            val, w = get_value_from_values(values, inp)
            total += val
            warnings.extend(w)
        return total, warnings

    elif rtype == "MAX":
        # Current rules use 'max(input_0 - input_1, 0)'
        if len(inputs) < 2:
            raise ValueError(f"Rule {rule.get('rule_id')} needs 2 inputs for MAX.")
        a, w1 = get_value_from_values(values, inputs[0])
        b, w2 = get_value_from_values(values, inputs[1])
        warnings.extend(w1)
        warnings.extend(w2)
        diff = a - b
        return (diff if diff > 0 else Decimal(0)), warnings

    else:
        raise ValueError(f"Unsupported rule type: {rtype}")


def get_target_actual(rule: Dict[str, Any], values: Dict[str, Any]) -> Tuple[Optional[Decimal], List[str], str]:
    """
    Retrieve the actual target value from the values dict.
    Returns (actual_value, warnings, target_key_str)
    """
    target = rule.get("target")
    if not target:
        raise ValueError(f"Rule {rule.get('rule_id')} missing 'target'.")

    info = parse_reference(target)
    key = ref_to_key(info["form"], info["instance"], info["line"])

    warnings: List[str] = []
    if key not in values:
        d, warned = to_decimal(None, missing_is_zero=True)
        if warned:
            warnings.append(f"Target {key} missing; treated as 0.")
        return d, warnings, key

    d, warned = to_decimal(values[key], missing_is_zero=True)
    if warned and isinstance(values[key], bool):
        warnings.append(f"Target {key} boolean {values[key]} treated as {1 if values[key] else 0}.")
    elif warned:
        warnings.append(f"Target {key} was None; treated as 0.")
    return d, warnings, key


def within_tolerance(actual: Decimal, expected: Decimal, tolerance: Optional[Decimal]) -> bool:
    if tolerance is None:
        tolerance = Decimal(0)
    try:
        tol = Decimal(str(tolerance))
    except InvalidOperation:
        tol = Decimal(0)
    return abs(actual - expected) <= tol


# ---- Pydantic models for response -----------------------------------------

class RuleResult(BaseModel):
    rule_id: str
    status: str  # "pass" | "fail"
    type: str
    target_key: str
    expected: Optional[str]
    actual: Optional[str]
    tolerance: Optional[str]
    delta: Optional[str]
    severity: Optional[str]
    citation: Optional[str]
    notes: Optional[str]
    warnings: List[str]


class EvaluateResponse(BaseModel):
    compliant: bool
    summary: Dict[str, int]
    failures: List[RuleResult]
    passes: List[RuleResult]


# ---- Ruleset loading -------------------------------------------------------

def load_ruleset() -> Dict[str, Any]:
    if not RULESET_PATH.exists():
        raise FileNotFoundError(f"Ruleset file not found at {RULESET_PATH}")
    with RULESET_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


# ---- Core evaluation -------------------------------------------------------

def evaluate(values: Dict[str, Any], ruleset: Dict[str, Any]) -> EvaluateResponse:
    rule_items: List[Dict[str, Any]] = ruleset.get("rules", [])
    passes: List[RuleResult] = []
    fails: List[RuleResult] = []

    for rule in rule_items:
        rid = rule.get("rule_id", "unknown_rule")
        rtype = rule.get("type", "UNKNOWN")
        severity = rule.get("severity")
        citation = rule.get("citation")
        notes = rule.get("notes")

        try:
            expected, w_inputs = compute_expected(rule, values)
            actual, w_target, target_key = get_target_actual(rule, values)
            tolerance = rule.get("tolerance", 0)

            passed = within_tolerance(actual, expected, tolerance)
            delta = actual - expected

            result = RuleResult(
                rule_id=rid,
                status="pass" if passed else "fail",
                type=rtype,
                target_key=target_key,
                expected=str(expected),
                actual=str(actual),
                tolerance=str(tolerance),
                delta=str(delta),
                severity=severity,
                citation=citation,
                notes=notes,
                warnings=[*w_inputs, *w_target],
            )

            if passed:
                passes.append(result)
                logger.info(f"PASS [{rid}] target={target_key} expected={expected} actual={actual} tol={tolerance}")
                if result.warnings:
                    logger.info(f"  warnings: {result.warnings}")
            else:
                fails.append(result)
                logger.info(f"FAIL [{rid}] target={target_key} expected={expected} actual={actual} "
                            f"delta={delta} tol={tolerance} severity={severity}")
                if result.warnings:
                    logger.info(f"  warnings: {result.warnings}")

        except Exception as e:
            # Treat unexpected exceptions as hard fails with reason
            err_result = RuleResult(
                rule_id=rid,
                status="fail",
                type=rtype,
                target_key=rule.get("target", ""),
                expected=None,
                actual=None,
                tolerance=str(rule.get("tolerance", 0)),
                delta=None,
                severity=rule.get("severity"),
                citation=rule.get("citation"),
                notes=f"Rule evaluation error: {e}",
                warnings=[],
            )
            fails.append(err_result)
            logger.info(f"ERROR [{rid}] {e}")

    compliant = len(fails) == 0
    summary = {"passes": len(passes), "fails": len(fails), "total": len(rule_items)}

    # Print summary to console
    logger.info(f"Compliance: {'COMPLIANT' if compliant else 'NON-COMPLIANT'} | "
                f"passes={summary['passes']} fails={summary['fails']} total={summary['total']}")

    return EvaluateResponse(
        compliant=compliant,
        summary=summary,
        failures=fails,
        passes=passes,
    )


# ---- FastAPI endpoint ------------------------------------------------------

@app.post("/log", response_model=EvaluateResponse)
async def log_and_evaluate(values: Dict[str, Any], request: Request):
    """
    POST /log

    Body: A flat JSON object of values (exactly like the sample you provided), e.g.:
    {
      "1040_0_1a": 72000,
      "1040_0_9": 72000,
      "1040_0_11": 72000,
      ...
    }

    The ruleset is loaded from 'ruleset.json' in the same directory.
    """
    try:
        ruleset = load_ruleset()
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Failed to load ruleset.json: {e}"}
        )

    result = evaluate(values, ruleset)
    return result


# ---- Run locally: uvicorn main:app --reload --port 7000 --------------------

if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=7000, reload=True)
