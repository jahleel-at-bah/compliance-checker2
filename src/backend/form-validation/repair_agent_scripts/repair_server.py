# ╔══════════════════════════════════════════════════════════════════════════════╗
# ║  SAVE THIS CELL AS  repair_server.py  IN YOUR LOCAL REPOSITORY             ║
# ║                                                                              ║
# ║  Install deps:  pip install fastapi uvicorn requests                        ║
# ║  Run locally:   DATABRICKS_TOKEN=<your-pat> uvicorn repair_server:app \     ║
# ║                     --reload --port 8000                                    ║
# ║                                                                              ║
# ║  POST /repair                                                                ║
# ║    Body : { "xml_input": "<IRS1040>...</IRS1040>" }                          ║
# ║    Returns:                                                                  ║
# ║      {                                                                       ║
# ║        "repaired_xml"  : "<IRS1040>...</IRS1040>",                           ║
# ║        "repair_report" : { ... },   # full structured repair JSON           ║
# ║        "summary"       : { ... }    # top-level summary block               ║
# ║      }                                                                       ║
# ╚══════════════════════════════════════════════════════════════════════════════╝

import os
import json
import xml.dom.minidom
import requests
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

# ─── Configuration ────────────────────────────────────────────────────────────
import configparser

cfg = configparser.ConfigParser()
cfg.read("../../../config.ini")

DATABRICKS_HOST  = cfg.get("repair_agent", "DATABRICKS_HOST" , fallback = "")
ENDPOINT_NAME    =  cfg.get("repair_agent", "ENDPOINT_NAME" , fallback = "")

from dotenv import load_dotenv
# Load variables from .env file into environment
load_dotenv()
# Export your Databricks PAT before starting the server:
#   export DATABRICKS_TOKEN=dapiXXXXXXXXXXXXXXXX
DATABRICKS_TOKEN = os.environ.get("DATABRICKS_TOKEN", "")

app = FastAPI(title="Repair Agent API", version="1.0.0")


class RepairRequest(BaseModel):
    xml_input: str


# ─── Helpers ──────────────────────────────────────────────────────────────────
def _strip_fences(text: str) -> str:
    """Remove leading/trailing markdown code fences."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1].strip()
    if text.endswith("```"):
        text = text.rsplit("```", 1)[0].strip()
    return text


def _call_agent(message: str) -> str:
    """POST a message to the Databricks serving endpoint and return the response text."""
    if not DATABRICKS_TOKEN:
        raise RuntimeError("DATABRICKS_TOKEN environment variable is not set.")
    headers = {
        "Authorization": f"Bearer {DATABRICKS_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {"input": [{"role": "user", "content": message}]}
    resp = requests.post(
        f"{DATABRICKS_HOST}/serving-endpoints/{ENDPOINT_NAME}/invocations",
        headers=headers,
        json=payload,
        timeout=120,
    )
    resp.raise_for_status()
    result = resp.json()

    # Normalise across the response shapes the endpoint may return
    if (
        isinstance(result, list)
        and result
        and isinstance(result[0], dict)
        and result[0].get("type") == "message"
    ):
        for block in result[0].get("content", []):
            if isinstance(block, dict) and block.get("type") == "output_text" and "text" in block:
                return _strip_fences(block["text"])

    if isinstance(result.get("predictions"), list) and result["predictions"]:
        pred = result["predictions"][0]
        if isinstance(pred, dict):
            return pred.get("result", pred.get("content", pred.get("output", json.dumps(pred))))
        return str(pred)

    if isinstance(result.get("choices"), list) and result["choices"]:
        return result["choices"][0]["message"]["content"]

    return str(result.get("output", result.get("content", json.dumps(result))))


def _parse_json(raw: str) -> dict:
    return json.loads(_strip_fences(raw))


def _format_xml(raw: str) -> str:
    raw = _strip_fences(raw)
    try:
        dom = xml.dom.minidom.parseString(raw.encode("utf-8"))
        pretty = dom.toprettyxml(indent="    ", encoding=None)
        lines = [
            line for line in pretty.split("\n")
            if line.strip() and not line.strip().startswith("<?xml")
        ]
        return "\n".join(lines)
    except Exception:
        return raw


# ─── Route ────────────────────────────────────────────────────────────────────
@app.post("/repair")
def repair(req: RepairRequest) -> JSONResponse:
    """
    Accepts a raw IRS XML return, calls the repair agent twice
    (once for the repair report, once for the corrected XML), and
    returns both in a single JSON response.
    """
    xml_input = req.xml_input.strip()
    if not xml_input:
        raise HTTPException(status_code=400, detail="xml_input must not be empty.")

    # ── Step 1: repair report (JSON) ─────────────────────────────────────────
    try:
        raw_json = _call_agent(
            "Here is the XML tax return file. Please analyze it and return ONLY "
            "the repair JSON output. Do not include the repaired XML in this response."
            f"\n\n{xml_input}"
        )
        repair_report = _parse_json(raw_json)
    except requests.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Agent call failed (report step): {exc}") from exc
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Agent returned non-JSON repair report. Raw response: {raw_json[:500]}"
        ) from exc

    # ── Step 2: repaired XML ─────────────────────────────────────────────────
    try:
        raw_xml = _call_agent(
            "Here is the original XML and the repair JSON you produced. "
            "Return ONLY the complete repaired XML file. No JSON, no explanation — just the XML."
            f"\n\nOriginal XML:\n{xml_input}"
            f"\n\nRepair JSON:\n{json.dumps(repair_report, indent=2)}"
        )
        repaired_xml = _format_xml(raw_xml)
    except requests.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Agent call failed (XML step): {exc}") from exc

    summary = repair_report.get("summary", {}) if isinstance(repair_report, dict) else {}

    return JSONResponse(content={
        "repaired_xml":  repaired_xml,
        "repair_report": repair_report,
        "summary":       summary,
    })


# ─── Dev entrypoint ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("repair_server:app", host="0.0.0.0", port=8000, reload=True)