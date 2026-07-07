import logging
from typing import Optional, Dict, Any
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
import httpx
from lxml import etree

# -----------------------------
# Configuration & Logging
# -----------------------------

BASE_DIR = Path(__file__).resolve().parent  # ...\ingestion_server

import configparser

cfg = configparser.ConfigParser()
cfg.read("../../../config.ini")

logger = logging.getLogger("xml-validator")
logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s %(message)s"
)

XSD_PATH =  cfg.get("ingestion_server", "XSD_PATH", fallback = "")  # optional default XSD
FORWARD_URL = cfg.get("ingestion_server", "FORWARD_URL", fallback = "")  # optional downstream endpoint
FORWARD_FORMAT = cfg.get("ingestion_server", "FORWARD_FORMAT", fallback = "").lower()  # 'json' or 'xml'
FORWARD_TIMEOUT = float(cfg.get("ingestion_server", "FORWARD_TIMEOUT", fallback = "10"))
FORWARD_RETRIES = cfg.getint("ingestion_server", "FORWARD_RETRIES", fallback = "")


app = FastAPI(title="XML Schema Validator Service", version="1.0.0")


def resolve_xsd_path(path_str: str) -> Path:
    """
    Make an XSD path absolute. If it's already absolute, use it.
    If it's relative, interpret it relative to the module directory (BASE_DIR).
    """
    p = Path(path_str)
    if not p.is_absolute():
        p = (BASE_DIR / p).resolve()
    return p

def compile_schema_from_path(path: str) -> etree.XMLSchema:
    p = resolve_xsd_path(path)
    try:
        if not p.exists():
            raise FileNotFoundError(f"XSD file not found at: {p}")
        parser = etree.XMLParser(load_dtd=True)  # helps includes/imports
        doc = etree.parse(str(p), parser=parser)
        return etree.XMLSchema(doc)
    except Exception as e:
        logger.exception("Failed to compile XSD from path: %s", p)
        raise HTTPException(
            status_code=400,
            detail=f"Failed to load/compile XSD at '{p}': {str(e)}"
        )

def compile_schema_from_string(xsd_str: str) -> etree.XMLSchema:
    try:
        doc = etree.XML(xsd_str.encode("utf-8"))
        return etree.XMLSchema(doc)
    except Exception as e:
        logger.exception("Failed to compile XSD from provided string")
        raise HTTPException(status_code=400, detail=f"Failed to compile XSD from string: {str(e)}")

def get_schema(req: XmlValidationRequest) -> etree.XMLSchema:
    if req.xsd:
        return compile_schema_from_string(req.xsd)
    if req.xsd_path:
        return compile_schema_from_path(req.xsd_path)
    if XSD_PATH:
        return compile_schema_from_path(XSD_PATH)
    raise HTTPException(
        status_code=400,
        detail="No XSD provided. Provide 'xsd' or 'xsd_path', or configure XSD_PATH."
    )

# -----------------------------
# Startup
# -----------------------------
@app.on_event("startup")
def on_startup():
    if XSD_PATH:
        try:
            resolved = resolve_xsd_path(XSD_PATH)
            _ = compile_schema_from_path(XSD_PATH)  # validates parsing
            logger.info("Default XSD loaded from %s", resolved)
        except HTTPException as e:
            logger.error("Failed to load default XSD at startup: %s", e.detail)



# -----------------------------
# Models
# -----------------------------
class XmlValidationRequest(BaseModel):
    """
    The server receives XML as a Python string.

    You can optionally supply the XSD to validate against either:
      - xsd: as a string containing the XSD content
      - xsd_path: a filesystem path to the XSD
    If neither is provided, the server will use the default XSD from XSD_PATH (if configured).
    """
    xml: str = Field(..., description="XML content as a string")
    xsd: Optional[str] = Field(None, description="XSD content as a string")
    xsd_path: Optional[str] = Field(None, description="Filesystem path to XSD")
    meta: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional metadata you want echoed/forwarded (e.g., correlation IDs)"
    )


class XmlValidationResponse(BaseModel):
    valid: bool
    message: str
    errors: Optional[list] = None
    forwarded: bool = False
    forward_status_code: Optional[int] = None
    forward_error: Optional[str] = None


# -----------------------------
# XSD Utilities
# -----------------------------
def compile_schema_from_path(path: str) -> etree.XMLSchema:
    try:
        doc = etree.parse(path)
        schema = etree.XMLSchema(doc)
        return schema
    except Exception as e:
        logger.exception("Failed to compile XSD from path: %s", path)
        raise HTTPException(
            status_code=400,
            detail=f"Failed to load/compile XSD at '{path}': {str(e)}"
        )


def compile_schema_from_string(xsd_str: str) -> etree.XMLSchema:
    try:
        doc = etree.XML(xsd_str.encode("utf-8"))
        schema = etree.XMLSchema(doc)
        return schema
    except Exception as e:
        logger.exception("Failed to compile XSD from provided string")
        raise HTTPException(
            status_code=400,
            detail=f"Failed to compile XSD from string: {str(e)}"
        )


def get_schema(req: XmlValidationRequest) -> etree.XMLSchema:
    if req.xsd:
        return compile_schema_from_string(req.xsd)
    if req.xsd_path:
        return compile_schema_from_path(req.xsd_path)
    if XSD_PATH:
        return compile_schema_from_path(XSD_PATH)
    raise HTTPException(
        status_code=400,
        detail="No XSD provided. Provide 'xsd' or 'xsd_path', or configure XSD_PATH."
    )


# -----------------------------
# Forwarding Utilities
# -----------------------------
async def forward_payload(
    xml_str: str,
    valid: bool,
    meta: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Forward the payload to FORWARD_URL if configured.
    Format can be JSON or XML, controlled by FORWARD_FORMAT.
    """
    if not FORWARD_URL:
        logger.info("FORWARD_URL not configured; skipping forwarding.")
        return {"forwarded": False, "status_code": None, "error": None}

    attempt = 0
    last_error = None

    async with httpx.AsyncClient(timeout=FORWARD_TIMEOUT) as client:
        while attempt <= FORWARD_RETRIES:
            try:
                if FORWARD_FORMAT == "xml":
                    # Send raw XML with appropriate content type
                    resp = await client.post(
                        FORWARD_URL,
                        data=xml_str.encode("utf-8"),
                        headers={"Content-Type": "application/xml"}
                    )
                else:
                    # Default: JSON envelope
                    payload = {"xml": xml_str, "valid": valid, "meta": meta or {}}
                    resp = await client.post(
                        FORWARD_URL,
                        json=payload,
                        headers={"Content-Type": "application/json"}
                    )

                logger.info("Forwarded to %s with status %s", FORWARD_URL, resp.status_code)
                return {"forwarded": True, "status_code": resp.status_code, "error": None}
            except httpx.HTTPError as e:
                last_error = str(e)
                logger.warning("Forward attempt %d failed: %s", attempt + 1, last_error)
                attempt += 1

    return {"forwarded": False, "status_code": None, "error": last_error}


# -----------------------------
# Startup: Precompile default schema (optional)
# -----------------------------
@app.on_event("startup")
def on_startup():
    if XSD_PATH:
        try:
            # We don't store the schema globally to allow per-request overrides,
            # but we validate XSD_PATH early to fail fast if it's bad.
            _ = compile_schema_from_path(XSD_PATH)
            logger.info("Default XSD loaded from %s", XSD_PATH)
        except HTTPException as e:
            logger.error("Failed to load default XSD at startup: %s", e.detail)


# -----------------------------
# Routes
# -----------------------------
@app.get("/health")
def health():
    return {"status": "ok", "xsd_configured": bool(XSD_PATH), "forward_configured": bool(FORWARD_URL)}

@app.post("/validate", response_model=XmlValidationResponse)
async def validate_xml(req: XmlValidationRequest):
    # 1) Load/compile schema (fallback to env-configured XSD if not provided)
    schema = get_schema(req)

    # 2) Parse XML string
    try:
        xml_doc = etree.fromstring(req.xml.encode("utf-8"))
    except etree.XMLSyntaxError as e:
        # Not even well-formed, return parsing error
        message = f"XML is not well-formed: {str(e)}"
        logger.info(message)
        resp = XmlValidationResponse(
            valid=False,
            message=message,
            errors=[{"type": "XMLSyntaxError", "detail": str(e)}],
            forwarded=False
        )
        return JSONResponse(status_code=422, content=resp.model_dump())

    # 3) Validate against schema
    is_valid = schema.validate(xml_doc)
    error_list = []
    if not is_valid:
        # Collect detailed schema errors
        for log_entry in schema.error_log:
            error_list.append({
                "domain": log_entry.domain_name,
                "type": log_entry.type_name,
                "level": log_entry.level_name,
                "line": log_entry.line,
                "column": log_entry.column,
                "message": log_entry.message
            })
        message = "XML does not conform to the schema."
        logger.info("Validation failed: %d error(s)", len(error_list))
    else:
        message = "XML is valid against the schema."
        logger.info("Validation succeeded")

    # 4) Forward (optional)
    fwd = await forward_payload(req.xml, valid=is_valid, meta=req.meta)

    # 5) Response
    status_code = 200 if is_valid else 422
    resp = XmlValidationResponse(
        valid=is_valid,
        message=message,
        errors=error_list or None,
        forwarded=fwd["forwarded"],
        forward_status_code=fwd["status_code"],
        forward_error=fwd["error"]
    )
    return JSONResponse(status_code=status_code, content=resp.model_dump())