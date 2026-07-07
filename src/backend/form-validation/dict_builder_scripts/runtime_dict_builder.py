#!/usr/bin/env python3
"""
Parse IRS XML forms in a directory and produce user_values.json with keys of
the format "{form}_{instance}_{line}" -> value, DEFAULTING TO LINE CODES.

Usage:
    python runtime_dict_builder.py ./xml_form_dir

Behavior:
- Recognizes IRS form containers like <IRS1040>, <IRSW2>, <IRS1099INT>, etc.
- 'instance' is derived from documentId (e.g., "1040-001" -> instance 0) or
  fallback counter per form if not present/parseable.
- 'line' is taken from line mappings by default. If a tag has no mapping,
  it falls back to a normalized tag name (snake_case) to avoid losing data.
- Writes user_values.json in the given directory.

Customize:
- Put a 'line_mappings.json' in the directory to override/extend built-ins.
- Set RECURSIVE_SCAN to True to search subdirectories.

DISCLAIMER:
- Built-in mappings are illustrative and not exhaustive. Line numbers can
  change year to year. For production, supply a precise mapping per tax year.
"""

import sys
import json
import re
import os
from pathlib import Path
import xml.etree.ElementTree as ET
from typing import Dict, Any, Optional

import configparser

cfg = configparser.ConfigParser()
cfg.read("../../../config.ini")
<<<<<<< HEAD

=======
>>>>>>> f6e92fe4524d9b7ab6995ef4ff0262d63ce2fd2f

# ------- Configuration -------
RECURSIVE_SCAN = cfg.getboolean("dict_builder", "RECURSIVE_SCAN", fallback=False)
OUTPUT_FILENAME = cfg.get("dict_builder", "OUTPUT_FILENAME", fallback="")
MAPPING_FILENAME = cfg.get("dict_builder", "MAPPING_FILENAME", fallback="")
STRICT_LINES = cfg.getboolean("dict_builder", "STRICT_LINES", fallback=False)

# NEW: Forwarding configuration
FORWARD_ENABLED = cfg.getboolean("dict_builder", "FORWARD_ENABLED", fallback=True)
FORWARD_URL = cfg.get("dict_builder", "FORWARD_URL", fallback="http://127.0.0.1:7000/log")
FORWARD_TIMEOUT_SECONDS = cfg.getint("dict_builder", "FORWARD_TIMEOUT_SECONDS", fallback=10)
FORWARD_HEADERS_JSON = cfg.get("dict_builder", "FORWARD_HEADERS_JSON", fallback="")

# ----------------------------

# ------- Built-in default line mappings (starter set; expand per year) -------
DEFAULT_LINE_MAPPINGS: Dict[str, Dict[str, str]] = {
    "1040": {
        "WagesSalariesAndTipsAmt": "1a",
        "TaxExemptInterestAmt": "2a",
        "OrdinaryDividendsAmt": "3b",
        "QualifiedDividendsAmt": "3a",
        "IRAAndPensionsTaxableAmt": "4b",
        "IRAAndPensionsAmt": "4a",
        "SocialSecurityBenefitsAmt": "6a",
        "SocialSecurityBenefitsTaxableAmt": "6b",
        "TotalIncomeAmt": "9",
        "AdjustedGrossIncomeAmt": "11",
        "TotalItemizedOrStandardDedAmt": "12",
        "QualifiedBusinessIncomeDedAmt": "13",
        "TotalDeductionsAmt": "14",
        "TaxableIncomeAmt": "15",
        "TaxAmt": "16",
        "TotalTaxAmt": "24",
        "WithholdingTaxAmt": "25",
        "FormW2WithheldTaxAmt": "25a",
        "RefundableCreditsAmt": "27",
        "TotalPaymentsAmt": "33",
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

def load_line_mappings(dir_path: Path) -> Dict[str, Dict[str, str]]:
    mapping_path = dir_path / MAPPING_FILENAME
    if mapping_path.exists():
        try:
            with open(mapping_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if not isinstance(data, dict):
                    raise ValueError("Mapping file root must be a dict")
                merged = {**DEFAULT_LINE_MAPPINGS}
                for form, form_map in data.items():
                    merged.setdefault(form, {})
                    merged[form].update(form_map or {})
                return merged
        except Exception as e:
            print(f"[WARN] Failed to load {MAPPING_FILENAME}: {e}")
            return DEFAULT_LINE_MAPPINGS
    return DEFAULT_LINE_MAPPINGS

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

def parse_xml_file(
    xml_path: Path,
    form_instance_counters: Dict[str, int],
    mappings: Dict[str, Dict[str, str]],
) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()
    except Exception as e:
        print(f"[WARN] Skipping '{xml_path.name}' (parse error): {e}")
        return out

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

def parse_xml_bytes(
    xml_bytes: bytes,
    form_instance_counters: Dict[str, int],
    mappings: Dict[str, Dict[str, str]],
) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    try:
        root = ET.fromstring(xml_bytes)
    except Exception as e:
        print(f"[WARN] Skipping uploaded XML (parse error): {e}")
        return out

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

# ------- NEW: FastAPI server to receive XML over HTTP -------
from fastapi import FastAPI, UploadFile, File
from typing import List

# NEW: httpx for outbound forwarding
import httpx

app = FastAPI()

def _load_forward_headers() -> Dict[str, str]:
    """Parse optional JSON string of headers from config; return {} if invalid/missing."""
    if not FORWARD_HEADERS_JSON:
        return {}
    try:
        parsed = json.loads(FORWARD_HEADERS_JSON)
        if isinstance(parsed, dict):
            # ensure headers are str->str
            return {str(k): str(v) for k, v in parsed.items()}
    except Exception as e:
        print(f"[WARN] Invalid FORWARD_HEADERS_JSON: {e}")
    return {}

@app.post("/parse")
async def parse_endpoint(files: List[UploadFile] = File(...)):
    """
    Accept one or more XML files via multipart/form-data and return the aggregated user_values.
    Also writes the output JSON to OUTPUT_FILENAME in the current directory (if configured).
    Optionally forwards the aggregated dictionary to FORWARD_URL if FORWARD_ENABLED=True.
    """
    dir_path = Path(".").resolve()
    mappings = load_line_mappings(dir_path)
    form_instance_counters: Dict[str, int] = {}

    aggregate: Dict[str, Any] = {}
    for f in files:
        try:
            contents = await f.read()
        except Exception as e:
            print(f"[WARN] Failed to read uploaded file '{f.filename}': {e}")
            continue
        extracted = parse_xml_bytes(contents, form_instance_counters, mappings)
        aggregate.update(extracted)

    # Preserve original behavior of writing to OUTPUT_FILENAME if provided
    written_to = None
    if OUTPUT_FILENAME:
        out_path = dir_path / OUTPUT_FILENAME
        try:
            with open(out_path, "w", encoding="utf-8") as out_f:
                json.dump(aggregate, out_f, indent=2, ensure_ascii=False)
            written_to = str(out_path)
            print(f"Wrote {out_path} with {len(aggregate)} entries.")
        except Exception as e:
            print(f"Error writing {OUTPUT_FILENAME}: {e}")

    # NEW: Forward the aggregate dict to configured endpoint
    forward_result: Dict[str, Any] = {
        "enabled": FORWARD_ENABLED,
        "url": FORWARD_URL or None,
        "status_code": None,
        "ok": None,
        "error": None,
    }
    if FORWARD_ENABLED and FORWARD_URL:
        headers = _load_forward_headers()
        try:
            async with httpx.AsyncClient(timeout=FORWARD_TIMEOUT_SECONDS) as client:
                resp = await client.post(FORWARD_URL, json=aggregate, headers=headers)
            forward_result["status_code"] = resp.status_code
            forward_result["ok"] = resp.is_success
        except Exception as e:
            forward_result["error"] = str(e)

    return {
        "entries": len(aggregate),
        "written_to": written_to,
        "forward": forward_result,
        "data": aggregate,
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("runtime_dict_builder:app", host="0.0.0.0", port=8000, reload=True)
