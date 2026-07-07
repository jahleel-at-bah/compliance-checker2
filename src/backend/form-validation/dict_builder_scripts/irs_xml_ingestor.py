#!/usr/bin/env python3
"""
FastAPI service to parse IRS XML forms and forward a JSON dictionary:

- Accepts XML via POST /ingest (multipart file or raw XML text).
- Emits keys in the format "{form}_{instance}_{line}" -> value.
- Uses default or custom line mappings (configurable).
- Forwards the dictionary to a target endpoint (configurable).

Configuration (env or config.ini [dict_builder] section):
- FORWARD_URL: URL to forward the JSON payload to (required unless passed via query).
- MAPPING_FILENAME: Optional path to a JSON file with custom mappings.
- STRICT_LINES: If "true", skip values without a known line code.

Example run:
    uvicorn irs_xml_ingestor:app --host 0.0.0.0 --port 8000
"""

import os
import re
import json
import configparser
from typing import Dict, Any, Optional, Union

import xml.etree.ElementTree as ET
import httpx
from fastapi import FastAPI, File, UploadFile, Body, Query, HTTPException
from fastapi.responses import JSONResponse

# ----------------------------
# Configuration
# ----------------------------
cfg = configparser.ConfigParser()
cfg.read("../../../config.ini")

STRICT_LINES = (
    cfg.getboolean("dict_builder", "STRICT_LINES", fallback=False)
)

MAPPING_FILENAME = cfg.get(
    "dict_builder", "MAPPING_FILENAME", fallback=""
)

DEFAULT_FORWARD_URL = cfg.get(
    "dict_builder", "FORWARD_URL", fallback=""
)

# ----------------------------
# Default Line Mappings (starter set)
# ----------------------------
DEFAULT_LINE_MAPPINGS: Dict[str, Dict[str, str]] = {
    "1040": {
        # Income
        "WagesSalariesAndTipsAmt": "1a",
        "TaxExemptInterestAmt": "2a",
        "OrdinaryDividendsAmt": "3b",
        "QualifiedDividendsAmt": "3a",
        "IRAAndPensionsTaxableAmt": "4b",
        "IRAAndPensionsAmt": "4a",
        "SocialSecurityBenefitsAmt": "6a",
        "SocialSecurityBenefitsTaxableAmt": "6b",
        "TotalIncomeAmt": "9",
        # Adjusted gross income
        "AdjustedGrossIncomeAmt": "11",
        # Deductions / Taxable income
        "TotalItemizedOrStandardDedAmt": "12",
        "QualifiedBusinessIncomeDedAmt": "13",
        "TotalDeductionsAmt": "14",
        "TaxableIncomeAmt": "15",
        # Tax
        "TaxAmt": "16",
        "TotalTaxAmt": "24",
        # Payments
        "WithholdingTaxAmt": "25",
        "FormW2WithheldTaxAmt": "25a",
        "RefundableCreditsAmt": "27",
        "TotalPaymentsAmt": "33",
        # Refund / Amount owed
        "OverpaidAmt": "34",
        "RefundAmt": "35a",
        "OwedAmt": "37",
    },
    "W2": {
        "WagesAmt": "Box1",
        "FederalIncomeTaxWithheldAmt": "Box2",
        "SocialSecurityWagesAmt": "Box3",
        "SocialSecurityTaxWithheldAmt": "Box4",
        "MedicareWagesAndTipsAmt": "Box5",
        "MedicareTaxWithheldAmt": "Box6",
    },
    "1099INT": {
        "InterestIncomeAmt": "Box1",
        "EarlyWithdrawalPenaltyAmt": "Box2",
        "InterestOnUSSavingsBondsAndTreasuryObligationsAmt": "Box3",
        "FederalIncomeTaxWithheldAmt": "Box4",
    },
    "1099DIV": {
        "OrdinaryDividendsAmt": "Box1a",
        "QualifiedDividendsAmt": "Box1b",
        "TotalCapitalGainDistrAmt": "Box2a",
        "Section1250GainAmt": "Box2b",
        "UnrecapturedSection1250GainAmt": "Box2c",
        "Section1202GainAmt": "Box2d",
        "CollectiblesGainAmt": "Box2e",
        "FederalIncomeTaxWithheldAmt": "Box4",
    },
    "1099R": {
        "GrossDistributionAmt": "Box1",
        "TaxableAmountAmt": "Box2a",
        "FederalIncomeTaxWithheldAmt": "Box4",
        "EmployeeContributionsAmt": "Box5",
        "DistributionCodeTxt": "Box7",
    },
}

# ----------------------------
# Mapping loader
# ----------------------------
def load_line_mappings(mapping_path: Optional[str]) -> Dict[str, Dict[str, str]]:
    """
    Load optional line mappings from a JSON file. Overrides built-ins.
    """
    if mapping_path:
        path = os.path.abspath(mapping_path)
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if not isinstance(data, dict):
                    raise ValueError("Mapping file root must be a dict {form: {TagName: LineCode}}")
                merged = {**DEFAULT_LINE_MAPPINGS}
                for form, form_map in data.items():
                    merged.setdefault(form, {})
                    merged[form].update(form_map or {})
                return merged
            except Exception as e:
                print(f"[WARN] Failed to load custom mappings '{path}': {e}")
                return DEFAULT_LINE_MAPPINGS
    return DEFAULT_LINE_MAPPINGS


MAPPINGS = load_line_mappings(MAPPING_FILENAME)


# ----------------------------
# Helpers (same behavior as your script)
# ----------------------------
def is_irs_form_element(tag: str) -> bool:
    return bool(re.fullmatch(r"IRS[A-Za-z0-9]+", tag))


def extract_form_code_from_tag(tag: str) -> str:
    return tag[3:] if tag.startswith("IRS") else tag


def instance_index_from_document_id(doc_id: Optional[str]) -> Optional[int]:
    if not doc_id:
        return None
    m = re.search(r"-([0-9]+)$", doc_id.strip())
    if m:
        try:
            return int(m.group(1)) - 1
        except ValueError:
            return None
    return None


def strip_namespace(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def normalize_tag(tag: str) -> str:
    s = re.sub(r'(?<!^)([A-Z])', r'_\1', tag).lower()
    s = re.sub(r'__+', '_', s)
    return s


def convert_text_value(text: Optional[str]) -> Any:
    if text is None:
        return None
    t = text.strip()
    if t == "":
        return None
    if t.lower() in ("true", "false"):
        return t.lower() == "true"
    if re.fullmatch(r"-?\d+", t):
        try:
            return int(t)
        except Exception:
            pass
    if re.fullmatch(r"-?\d+\.\d+", t):
        try:
            return float(t)
        except Exception:
            pass
    return t


def is_leaf_element(elem: ET.Element) -> bool:
    return len(list(elem)) == 0


def get_line_code(form_code: str, tag: str, mappings: Dict[str, Dict[str, str]]) -> Optional[str]:
    form_map = mappings.get(form_code, {})
    line_code = form_map.get(tag)
    if line_code:
        return line_code
    if STRICT_LINES:
        return None
    return normalize_tag(tag)


def collect_form_values(
    form_elem: ET.Element,
    form_code: str,
    form_instance: int,
    mappings: Dict[str, Dict[str, str]],
) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    stack = [form_elem]
    while stack:
        elem = stack.pop()
        for child in list(elem):
            if is_leaf_element(child):
                tag = strip_namespace(child.tag)
                line_code = get_line_code(form_code, tag, mappings)
                if not line_code:
                    continue
                val = convert_text_value(child.text)
                if val is not None:
                    key = f"{form_code}_{form_instance}_{line_code}"
                    out[key] = val
            else:
                stack.append(child)
    return out


def parse_xml_text(
    xml_text: str,
    mappings: Dict[str, Dict[str, str]],
) -> Dict[str, Any]:
    """
    Parse one XML document (string) and return aggregated values.
    Fallback instance counters are maintained per request.
    """
    out: Dict[str, Any] = {}
    form_instance_counters: Dict[str, int] = {}

    try:
        root = ET.fromstring(xml_text)
    except Exception as e:
        raise ValueError(f"XML parse error: {e}")

    candidates = []
    root_tag = strip_namespace(root.tag)
    if is_irs_form_element(root_tag):
        candidates.append(root)
    else:
        for elem in root.iter():
            tag = strip_namespace(elem.tag)
            if is_irs_form_element(tag):
                candidates.append(elem)

    for form_elem in candidates:
        tag = strip_namespace(form_elem.tag)
        form_code = extract_form_code_from_tag(tag)
        doc_id = form_elem.attrib.get("documentId")
        inst = instance_index_from_document_id(doc_id)
        if inst is None:
            inst = form_instance_counters.get(form_code, 0)
            form_instance_counters[form_code] = inst + 1

        values = collect_form_values(form_elem, form_code, inst, mappings)
        out.update(values)

    return out


# ----------------------------
# FastAPI App
# ----------------------------
app = FastAPI(title="IRS XML Ingestion Service", version="1.0.0")


@app.get("/healthz")
async def healthz():
    return {"status": "ok", "strict_lines": STRICT_LINES, "has_custom_mappings": bool(MAPPING_FILENAME)}


@app.post("/ingest")
async def ingest(
    xml_file: UploadFile | None = File(None, description="Upload an XML file"),
    xml_body: str | None = Body(default=None, media_type="application/xml", description="Raw XML text"),
    forward_url: Optional[str] = Query(default=None, description="Override forwarding URL"),
    return_payload: bool = Query(default=True, description="Return the parsed dictionary in the response"),
):
    """
    Accept IRS XML via file upload OR raw XML body. Parse and forward JSON.
    """

    # Acquire XML text
    if xml_file is not None:
        try:
            xml_bytes = await xml_file.read()
            xml_text = xml_bytes.decode("utf-8", errors="replace")
        except Exception:
            raise HTTPException(status_code=400, detail="Failed to read uploaded file")
    elif xml_body is not None:
        xml_text = xml_body
    else:
        raise HTTPException(status_code=400, detail="Provide XML via file upload or request body")

    # Parse
    try:
        parsed = parse_xml_text(xml_text, MAPPINGS)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Forward
    target = (forward_url or DEFAULT_FORWARD_URL or "").strip()
    forward_result: Dict[str, Union[bool, int, str]] = {"forwarded": False}

    if not target:
        # Not a hard error—return parsed object without forwarding
        forward_result.update({"error": "No FORWARD_URL configured or provided"})
    else:
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
                resp = await client.post(target, json=parsed, headers={"Content-Type": "application/json"})
            forward_result.update({
                "forwarded": resp.is_success,
                "status_code": resp.status_code,
                "response_text": resp.text[:1000]  # truncate for safety
            })
        except Exception as e:
            forward_result.update({"forwarded": False, "error": f"Forwarding failed: {e}"})

    # Response
    payload = {"parsed_count": len(parsed), "forward": forward_result}
    if return_payload:
        payload["payload"] = parsed

    return JSONResponse(payload)
