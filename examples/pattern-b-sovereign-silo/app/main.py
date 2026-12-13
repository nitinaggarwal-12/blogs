"""Part 2 — Live Pattern B Dedicated Sovereign Silo Service.

Production-grade controls:
  - Cryptographic OIDC Bearer verification + opt-in STRICT_JWT_TENANT_BINDING locked to single sovereign tenant
  - Fail-closed Cloud KMS CMEK primary CryptoKeyVersion state check (HTTP 423 LOCKED on DISABLED/DESTROYED)
  - Dedicated CMEK-encrypted BigQuery vault + UBLA/PAP-enforced CMEK Cloud Storage vault
  - Opt-in regional Vertex AI Gemini inference (`ENABLE_LIVE_GEMINI=1`) pinned strictly to the sovereign region
"""
from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

import google.auth
import google.auth.transport.requests
import google.oauth2.id_token
import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from google.api_core import exceptions as gcp_exceptions
from google.cloud import bigquery, kms, storage
from pydantic import BaseModel, Field

from core import evaluate_cmek_key_state, evaluate_vpc_sc_egress_boundary

logging.basicConfig(level=logging.INFO)
LOGGER = logging.getLogger("cymbal.pattern_b")

PROJECT_ID = os.environ.get("GCP_PROJECT_ID", "")
REGION = os.environ.get("GCP_REGION", "us-central1")
BQ_DATASET = os.environ.get("BQ_DATASET", "")
BQ_TABLE = os.environ.get("BQ_TABLE", "sovereign_cmek_records")
GCS_BUCKET = os.environ.get("GCS_BUCKET", "")
CMEK_KEY_NAME = os.environ.get("CMEK_KEY_NAME", "")
CMEK_KEY_VERSION = os.environ.get("CMEK_KEY_VERSION", "")
SOVEREIGN_TENANT_ID = os.environ.get("SOVEREIGN_TENANT_ID", "finvault").strip().lower()
KMS_PROTECTION_LEVEL = os.environ.get("KMS_PROTECTION_LEVEL", "SOFTWARE")
VPC_SC_ENABLED = os.environ.get("VPC_SC_ENABLED", "0").strip().lower() in ("1", "true", "yes")
CLOUD_RUN_INGRESS = os.environ.get("CLOUD_RUN_INGRESS", "INGRESS_TRAFFIC_ALL")
STRICT_JWT_TENANT_BINDING = os.environ.get("STRICT_JWT_TENANT_BINDING", "0").strip().lower() in ("1", "true", "yes")
ENABLE_LIVE_GEMINI = os.environ.get("ENABLE_LIVE_GEMINI", "0").strip().lower() in ("1", "true", "yes")
VERTEX_MODEL = os.environ.get("VERTEX_MODEL", "gemini-3.5-flash")
EXPECTED_OIDC_AUDIENCE = os.environ.get("EXPECTED_OIDC_AUDIENCE", "")

try:
    IDP_ISSUER_TENANT_MAP: dict[str, str] = json.loads(os.environ.get("IDP_ISSUER_TENANT_MAP_JSON", "{}") or "{}")
except Exception:
    IDP_ISSUER_TENANT_MAP = {}

_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b")
_AUTH_REQ = google.auth.transport.requests.Request()

app = FastAPI(title="Cymbal Pattern B — Dedicated Sovereign Silo", docs_url=None, redoc_url=None)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    resp: Response = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Content-Security-Policy"] = "default-src 'none'"
    resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return resp


class SiloVaultRequest(BaseModel):
    egress_target_project: str | None = Field(default=None, max_length=60)
    prompt: str | None = Field(default=None, max_length=1200)


def _live_cmek_state() -> tuple[str, str]:
    """Inspect active primary CryptoKeyVersion via get_crypto_key so 90-day rotations never pin to /cryptoKeyVersions/1."""
    client = kms.KeyManagementServiceClient()
    if CMEK_KEY_NAME:
        crypto_key = client.get_crypto_key(request={"name": CMEK_KEY_NAME})
        if crypto_key.primary and crypto_key.primary.name:
            return (
                kms.CryptoKeyVersion.CryptoKeyVersionState(crypto_key.primary.state).name,
                crypto_key.primary.name,
            )
    ver = client.get_crypto_key_version(request={"name": CMEK_KEY_VERSION})
    return kms.CryptoKeyVersion.CryptoKeyVersionState(ver.state).name, ver.name


def _verify_authenticated_request(request: Request) -> dict[str, Any]:
    """Cryptographically verify incoming Google Cloud OIDC Bearer token via verify_oauth2_token."""
    auth = (
        request.headers.get("x-app-authorization")
        or request.headers.get("authorization")
        or request.headers.get("x-serverless-authorization")
        or ""
    )
    if not auth.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authenticated Bearer OIDC token required.")
    raw_token = auth[len("Bearer ") :].strip()
    if not raw_token:
        raise HTTPException(status_code=401, detail="Empty Bearer OIDC token.")
    try:
        claims = google.oauth2.id_token.verify_oauth2_token(
            raw_token,
            _AUTH_REQ,
            audience=EXPECTED_OIDC_AUDIENCE or None,
        )
    except Exception as exc:
        raise HTTPException(status_code=401, detail=f"Invalid OIDC token signature or expiry: {exc}") from exc
    if not claims.get("sub"):
        raise HTTPException(status_code=401, detail="OIDC token missing subject claim.")
    return dict(claims)


def _enforce_sovereign_tenant_claim(claims: dict[str, Any]) -> str:
    """When STRICT_JWT_TENANT_BINDING=true, require verified IdP claim matching SOVEREIGN_TENANT_ID."""
    email_claim = str(claims.get("email") or "").strip().lower()
    email_allowed = bool(email_claim) and claims.get("email_verified") is not False
    sub_claim = str(claims.get("sub") or "").strip()
    claim_tenant = str(
        claims.get("tenant_id")
        or (claims.get("firebase") or {}).get("tenant", "")
        or (IDP_ISSUER_TENANT_MAP.get(email_claim, "") if email_allowed else "")
        or IDP_ISSUER_TENANT_MAP.get(sub_claim, "")
        or IDP_ISSUER_TENANT_MAP.get(str(claims.get("iss", "")), "")
        or IDP_ISSUER_TENANT_MAP.get(str(claims.get("hd", "")), "")
        or ""
    ).strip().lower()
    if claim_tenant:
        if claim_tenant != SOVEREIGN_TENANT_ID:
            raise HTTPException(
                status_code=403,
                detail={"code": "SOVEREIGN_SILO_TENANT_MISMATCH", "message": "Verified caller tenant does not match this dedicated silo."},
            )
        return "verified_jwt_claim"
    if STRICT_JWT_TENANT_BINDING:
        raise HTTPException(
            status_code=403,
            detail={"code": "MISSING_VERIFIED_TENANT_CLAIM", "message": "STRICT_JWT_TENANT_BINDING=true requires verified IdP tenant claim."},
        )
    return "sandbox_dedicated_project"


def _call_regional_vertex_gemini(prompt: str, rows: list[dict[str, Any]], gcs_text: str) -> dict[str, Any]:
    """Call Vertex AI Gemini strictly inside the sovereign jurisdiction (regional or us/eu residency — never global)."""
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    creds.refresh(_AUTH_REQ)
    lines = [f"- {r.get('record_id')}: {r.get('regulatory_scope')} | {r.get('payload_summary')}" for r in rows[:10]]
    full_prompt = (
        f"You are the dedicated sovereign silo assistant for tenant '{SOVEREIGN_TENANT_ID}'. "
        f"Answer concisely in 1-2 sentences grounded ONLY in these CMEK-decrypted vault records.\n"
        f"Vault records:\n" + ("\n".join(lines) or "(none)") + f"\nAttestation: {gcs_text[:160]}\n\nQuery: {prompt}"
    )
    payload = {
        "contents": [{"role": "user", "parts": [{"text": full_prompt}]}],
        "generationConfig": {
            "maxOutputTokens": 512,
            "temperature": 0.1,
            "thinkingConfig": {"thinkingBudget": 0},
        },
    }
    residency_loc = "us" if REGION.startswith("us-") else ("eu" if REGION.startswith("europe-") else REGION)
    # Sovereign residency rule: try single region first, then jurisdiction multi-region (us/eu) — NEVER global
    candidates = [REGION] + ([residency_loc] if residency_loc != REGION else [])
    headers = {"Authorization": f"Bearer {creds.token}", "Content-Type": "application/json"}
    last_code = 0
    with httpx.Client(timeout=20.0) as http:
        for loc in candidates:
            host = "aiplatform.googleapis.com" if loc in ("us", "eu") else f"{loc}-aiplatform.googleapis.com"
            url = f"https://{host}/v1/projects/{PROJECT_ID}/locations/{loc}/publishers/google/models/{VERTEX_MODEL}:generateContent"
            res = http.post(url, headers=headers, json=payload)
            if res.status_code == 200:
                body = res.json()
                cands = body.get("candidates") or []
                parts = (cands[0].get("content") or {}).get("parts") or [] if cands else []
                text = " ".join(str(p.get("text", "")) for p in parts if isinstance(p, dict)).strip()
                text = _IBAN_RE.sub("[REDACTED_IBAN]", _SSN_RE.sub("[REDACTED_SSN]", text))
                usage = body.get("usageMetadata") or {}
                return {
                    "mode": "live_regional_vertex_gemini",
                    "model_used": f"{loc}/{VERTEX_MODEL}",
                    "residency_pinned_region": loc,
                    "answer": text or "[Empty candidate]",
                    "input_tokens": int(usage.get("promptTokenCount", 0)),
                    "cached_tokens": int(usage.get("cachedContentTokenCount", 0)),
                    "output_tokens": int(usage.get("candidatesTokenCount", 0)),
                }
            last_code = res.status_code
    raise HTTPException(status_code=502, detail={"code": "SOVEREIGN_VERTEX_AI_UNAVAILABLE", "http_status": last_code})


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "pattern-b-sovereign-silo",
        "sovereign_tenant_id": SOVEREIGN_TENANT_ID,
        "security_posture": {
            "strict_jwt_tenant_binding": STRICT_JWT_TENANT_BINDING,
            "kms_protection_level": KMS_PROTECTION_LEVEL,
            "vpc_sc_enabled": VPC_SC_ENABLED,
            "ingress_mode": CLOUD_RUN_INGRESS,
            "live_gemini_enabled": ENABLE_LIVE_GEMINI,
        },
    }


@app.post("/v1/silo/vault")
def read_sovereign_vault(
    req: SiloVaultRequest,
    request: Request,
) -> dict[str, Any]:
    claims = _verify_authenticated_request(request)
    tenant_source = _enforce_sovereign_tenant_claim(claims)

    egress = evaluate_vpc_sc_egress_boundary(PROJECT_ID, req.egress_target_project)
    if not egress.allowed:
        raise HTTPException(status_code=egress.http_status, detail={"code": egress.code, "message": egress.detail})

    state_name, resolved_ver = _live_cmek_state()
    cmek_verdict = evaluate_cmek_key_state(state_name)
    if not cmek_verdict.allowed:
        raise HTTPException(
            status_code=cmek_verdict.http_status,
            detail={
                "code": cmek_verdict.code,
                "kms_key_version": resolved_ver,
                "kms_state": state_name,
                "message": cmek_verdict.detail,
            },
        )

    try:
        bq = bigquery.Client(project=PROJECT_ID)
        sql = f"""
            SELECT record_id, tenant_id, regulatory_scope, payload_summary
            FROM `{PROJECT_ID}.{BQ_DATASET}.{BQ_TABLE}`
            ORDER BY record_id
        """
        rows = [dict(r.items()) for r in bq.query(sql, location=REGION).result()]

        gcs_client = storage.Client(project=PROJECT_ID)
        blob = gcs_client.bucket(GCS_BUCKET).blob("vault_attestation.txt")
        gcs_payload = blob.download_as_text() if blob.exists() else ""
    except gcp_exceptions.GoogleAPICallError:
        LOGGER.warning("CMEK-protected GCP storage/BigQuery call denied")
        raise HTTPException(
            status_code=423,
            detail={"code": "CMEK_CRYPTOGRAPHIC_DENY", "message": "CMEK-encrypted data plane denied decryption."},
        )

    llm_inference: dict[str, Any] = {"mode": "deterministic_control_plane_proof"}
    if ENABLE_LIVE_GEMINI and req.prompt:
        llm_inference = _call_regional_vertex_gemini(req.prompt, rows, gcs_payload)

    return {
        "status": "ALLOW",
        "topology": "PATTERN_B_SOVEREIGN_SILO",
        "tenant_binding_source": tenant_source,
        "kms_protection_level": KMS_PROTECTION_LEVEL,
        "kms_key_version": resolved_ver,
        "kms_state": state_name,
        "bq_row_count": len(rows),
        "bq_rows": rows,
        "gcs_object_preview": gcs_payload[:160],
        "llm_inference": llm_inference,
    }
