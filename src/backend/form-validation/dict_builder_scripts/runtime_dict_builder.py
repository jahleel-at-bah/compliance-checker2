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


# ------- Configuration -------
RECURSIVE_SCAN = cfg.getboolean("dict_builder", "RECURSIVE_SCAN", fallback = False)  # Set True to scan subdirectories
OUTPUT_FILENAME = cfg.get("dict_builder", "OUTPUT_FILENAME", fallback = "")
MAPPING_FILENAME = cfg.get("dict_builder", "MAPPING_FILENAME", fallback = "")
STRICT_LINES = cfg.getboolean("dict_builder", "STRICT_LINES", fallback = False)  # If True, skip values without a known line code
# ----------------------------

# ------- Built-in default line mappings (starter set; expand per year) -------
# Format: { "<FORM>": { "<TagName>": "<LineCode>" } }
DEFAULT_LINE_MAPPINGS: Dict[str, Dict[str, str]] = {
    "1040": {
        # Filing status & checkboxes typically aren't numbered lines; keep as tags or map to your own codes
        # Income
        "WagesSalariesAndTipsAmt": "1a",
        "TaxExemptInterestAmt": "2a",
        "OrdinaryDividendsAmt": "3b",  # often 3b for ordinary dividends (check year)
        "QualifiedDividendsAmt": "3a",
        "IRAAndPensionsTaxableAmt": "4b",
        "IRAAndPensionsAmt": "4a",
        "SocialSecurityBenefitsAmt": "6a",
        "SocialSecurityBenefitsTaxableAmt": "6b",
        "TotalIncomeAmt": "9",              # varies by year; supply exact mapping for your year
        # Adjustments / AGI
        "AdjustedGrossIncomeAmt": "11",
        # Deductions / Taxable income
        "TotalItemizedOrStandardDedAmt": "12",  # standard/itemized deduction
        "QualifiedBusinessIncomeDedAmt": "13",
        "TotalDeductionsAmt": "14",
        "TaxableIncomeAmt": "15",
        # Tax
        "TaxAmt": "16",                        # can differ; often calculated from schedules
        "TotalTaxAmt": "24",
        # Payments
        "WithholdingTaxAmt": "25",             # may be split (25a, 25b, 25c) for W-2/1099 withholding
        "FormW2WithheldTaxAmt": "25a",
        "RefundableCreditsAmt": "27",          # depends on year and credit specifics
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


def load_line_mappings(dir_path: Path) -> Dict[str, Dict[str, str]]:
    """
    Load optional line mappings from dir_path / MAPPING_FILENAME.
    Your file overrides built-ins for any overlapping keys.
    """
    mapping_path = dir_path / MAPPING_FILENAME
    if mapping_path.exists():
        try:
            with open(mapping_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if not isinstance(data, dict):
                    raise ValueError("Mapping file root must be a dict")
                # Merge: file overrides defaults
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
    """Identify tags that look like IRS form containers, e.g., 'IRS1040', 'IRSW2', 'IRS1099R'."""
    return bool(re.fullmatch(r"IRS[A-Za-z0-9]+", tag))


def extract_form_code_from_tag(tag: str) -> str:
    """From 'IRS1040' -> '1040', 'IRSW2' -> 'W2', 'IRS1099R' -> '1099R'."""
    return tag[3:] if tag.startswith("IRS") else tag


def instance_index_from_document_id(doc_id: Optional[str]) -> Optional[int]:
    """
    Convert '1040-001' -> 0, 'W2-006' -> 5, etc.
    Returns None if not parseable.
    """
    if not doc_id:
        return None
    m = re.search(r"-([0-9]+)$", doc_id.strip())
    if m:
        try:
            return int(m.group(1)) - 1  # 001 -> index 0
        except ValueError:
            return None
    return None


def strip_namespace(tag: str) -> str:
    """Remove XML namespace from tag if present: '{ns}TagName' -> 'TagName'."""
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def normalize_tag(tag: str) -> str:
    """Fallback line derivation when no mapping: 'WagesSalariesAndTipsAmt' -> 'wages_salaries_and_tips_amt'."""
    s = re.sub(r'(?<!^)([A-Z])', r'_\1', tag).lower()
    s = re.sub(r'__+', '_', s)
    return s


def convert_text_value(text: Optional[str]) -> Any:
    """Convert string text to int/float/bool where appropriate, else keep as string."""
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
    """Consider an element a leaf if it has text and no child elements."""
    return len(list(elem)) == 0


def get_line_code(form_code: str, tag: str, mappings: Dict[str, Dict[str, str]]) -> Optional[str]:
    """
    Return the line code for a given tag under a form, if known.
    If unknown:
      - If STRICT_LINES=True, return None (skip).
      - Else return normalized tag name to preserve the value.
    """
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
    """Walk the form element and collect leaf values into the output dictionary."""
    out: Dict[str, Any] = {}
    stack = [form_elem]
    while stack:
        elem = stack.pop()
        for child in list(elem):
            if is_leaf_element(child):
                tag = strip_namespace(child.tag)
                line_code = get_line_code(form_code, tag, mappings)
                if not line_code:
                    # STRICT_LINES=True and unmapped -> skip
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
    """Parse a single XML file and extract values for any IRS form elements found."""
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


def main():
    if len(sys.argv) < 2:
        print("Usage: python parse_irs_xml.py /path/to/xml_dir")
        sys.exit(1)

    dir_path = Path(sys.argv[1]).resolve()
    if not dir_path.exists() or not dir_path.is_dir():
        print(f"Error: '{dir_path}' is not a directory.")
        sys.exit(1)

    mappings = load_line_mappings(dir_path)
    form_instance_counters: Dict[str, int] = {}

    xml_files = list(dir_path.rglob("*.xml")) if RECURSIVE_SCAN else list(dir_path.glob("*.xml"))
    if not xml_files:
        print(f"No XML files found in {dir_path}.")
        sys.exit(0)

    aggregate: Dict[str, Any] = {}
    for xml_path in xml_files:
        extracted = parse_xml_file(xml_path, form_instance_counters, mappings)
        aggregate.update(extracted)

    out_path = dir_path / OUTPUT_FILENAME
    try:
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(aggregate, f, indent=2, ensure_ascii=False)
        print(f"Wrote {out_path} with {len(aggregate)} entries.")
    except Exception as e:
        print(f"Error writing {OUTPUT_FILENAME}: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()