"""Part 1 (Pattern A Baseline) — Live Cloud Run 5-Hop Governance Gateway.

Integrates real Google Cloud services deployed by ../terraform/main.tf:
- Hop 1: Cryptographic Google OIDC Bearer verification + Cloud KMS EC-P256 JWT minting (RFC 7515 IEEE P1363 ES256)
- Hop 2: Tenant-scoped Agent Registry authorization
- Hop 3: Live Gemini inference via Vertex AI / Model Garden REST API
- Hop 4: Live Google Cloud Model Armor sanitizeUserPrompt API (BEFORE vs AFTER templates)
"""
from __future__ import annotations

import base64
import hashlib
import logging
import os
import time
from collections import defaultdict, deque
from typing import Any

import google.auth
import google.auth.transport.requests
from google.oauth2 import id_token as google_id_token
import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from google.cloud import kms
from pydantic import BaseModel, Field

from core import (
    build_unsigned_jwt_input,
    enforce_hop1_anti_spoofing,
    enforce_hop2_ard_visibility,
    enforce_hop4_semantic_nlc,
    hash_prompt_zero_pii,
    redact_egress_pii,
    validate_tenant_id,
)

logging.basicConfig(level=logging.INFO)
LOGGER = logging.getLogger("cymbal.blog01")

PROJECT_ID = os.environ.get("GCP_PROJECT_ID", "")
REGION = os.environ.get("GCP_REGION", "us-central1")
KMS_KEY_VERSION = os.environ.get("KMS_SIGNING_KEY_VERSION", "")
BEFORE_TEMPLATE = os.environ.get("MODEL_ARMOR_BEFORE_TEMPLATE", "")
AFTER_TEMPLATE = os.environ.get("MODEL_ARMOR_AFTER_TEMPLATE", "")
VERTEX_MODEL = os.environ.get("VERTEX_MODEL", "gemini-3.5-flash")
VERIFY_OIDC_IN_APP = os.environ.get("VERIFY_OIDC_IN_APP", "1").strip().lower() not in ("0", "false", "no")
OIDC_AUDIENCE = os.environ.get("OIDC_AUDIENCE", "").strip() or None
_AUTH_REQUEST = google.auth.transport.requests.Request()

app = FastAPI(title="Cymbal Pattern A — 5-Hop Governance Baseline", docs_url=None, redoc_url=None)

# Lightweight per-tenant sliding-window rate limiter (60 req/min per tenant)
_RATE_WINDOW: dict[str, deque[float]] = defaultdict(deque)
_RATE_LIMIT_PER_MIN = 60


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    resp: Response = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Content-Security-Policy"] = "default-src 'none'"
    resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return resp


class TurnRequest(BaseModel):
    tenant_id: str = Field(default="finvault", min_length=2, max_length=40)
    agent_uri: str = Field(default="agent://cymbal/shared-diagnostic-v2", max_length=160)
    prompt: str = Field(..., min_length=1, max_length=2000)
    mode: str = Field(default="after", pattern="^(before|after)$")


def _check_rate_limit(tenant_id: str) -> None:
    now = time.monotonic()
    bucket = _RATE_WINDOW[tenant_id]
    while bucket and now - bucket[0] > 60.0:
        bucket.popleft()
    if len(bucket) >= _RATE_LIMIT_PER_MIN:
        raise HTTPException(status_code=429, detail="Tenant rate limit exceeded.")
    bucket.append(now)


def _der_to_p1363_es256(der_sig: bytes) -> bytes:
    """Convert Cloud KMS EC_SIGN_P256_SHA256 ASN.1 DER (r, s) signature to 64-byte IEEE P1363 raw r||s for RFC 7515 ES256."""
    if len(der_sig) < 8 or der_sig[0] != 0x30:
        raise ValueError("Invalid ASN.1 DER ECDSA signature: missing SEQUENCE tag")
    idx = 2
    if der_sig[1] & 0x80:
        len_bytes = der_sig[1] & 0x7F
        idx = 2 + len_bytes

    def _read_int(pos: int) -> tuple[bytes, int]:
        if pos >= len(der_sig) or der_sig[pos] != 0x02:
            raise ValueError("Invalid ASN.1 DER ECDSA signature: missing INTEGER tag")
        length = der_sig[pos + 1]
        start = pos + 2
        end = start + length
        val = der_sig[start:end].lstrip(b"\x00")
        if len(val) > 32:
            raise ValueError("ECDSA P-256 integer component exceeds 32 bytes")
        return val.rjust(32, b"\x00"), end

    r_bytes, next_pos = _read_int(idx)
    s_bytes, _ = _read_int(next_pos)
    return r_bytes + s_bytes


def _sign_tenant_jwt_kms(tenant_id: str, actor_sub: str) -> dict[str, Any]:
    signing_input, payload = build_unsigned_jwt_input(tenant_id, actor_sub)
    if not KMS_KEY_VERSION:
        raise RuntimeError("KMS_SIGNING_KEY_VERSION is not configured")
    client = kms.KeyManagementServiceClient()
    digest = hashlib.sha256(signing_input.encode("utf-8")).digest()
    resp = client.asymmetric_sign(
        request={"name": KMS_KEY_VERSION, "digest": {"sha256": digest}}
    )
    raw_sig = _der_to_p1363_es256(resp.signature)
    sig_b64 = base64.urlsafe_b64encode(raw_sig).rstrip(b"=").decode("ascii")
    return {
        "alg": "ES256",
        "sig_format": "IEEE_P1363_64B",
        "kms_key_version": KMS_KEY_VERSION,
        "exp": payload["exp"],
        "jwt_preview": f"{signing_input[:24]}...{sig_b64[-12:]}",
    }


def _call_model_armor(template_name: str, prompt: str) -> dict[str, Any]:
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    auth_req = google.auth.transport.requests.Request()
    creds.refresh(auth_req)
    endpoint = f"https://modelarmor.{REGION}.rep.googleapis.com/v1/{template_name}:sanitizeUserPrompt"
    with httpx.Client(timeout=15.0) as http:
        res = http.post(
            endpoint,
            headers={"Authorization": f"Bearer {creds.token}", "Content-Type": "application/json"},
            json={"userPromptData": {"text": prompt}},
        )
    if res.status_code != 200:
        LOGGER.error("Model Armor API failed with status %s", res.status_code)
        raise HTTPException(status_code=502, detail="Model Armor guardrail evaluation failed.")
    body = res.json()
    sanit = body.get("sanitizationResult", {})
    return {
        "template": template_name,
        "filter_match_state": sanit.get("filterMatchState", "UNKNOWN"),
        "invocation_result": sanit.get("invocationResult", "UNKNOWN"),
    }


def _call_vertex_gemini(prompt: str) -> tuple[str, str]:
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    auth_req = google.auth.transport.requests.Request()
    creds.refresh(auth_req)

    residency_loc = "us" if REGION.startswith("us-") else ("eu" if REGION.startswith("europe-") else REGION)
    candidates = [
        (residency_loc, VERTEX_MODEL),
        ("global", VERTEX_MODEL),
        (REGION, VERTEX_MODEL),
        ("global", "gemini-3.1-pro-preview"),
    ]
    seen: set[tuple[str, str]] = set()
    last_err = "unknown"
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {
                        "text": f"Respond concisely in one sentence to this enterprise SRE diagnostic query: {prompt}"
                    }
                ],
            }
        ],
        "generationConfig": {"maxOutputTokens": 512, "thinkingConfig": {"thinkingBudget": 0}},
    }
    headers = {"Authorization": f"Bearer {creds.token}", "Content-Type": "application/json"}

    with httpx.Client(timeout=25.0) as http:
        for loc, model in candidates:
            if not model or (loc, model) in seen:
                continue
            seen.add((loc, model))
            host = "aiplatform.googleapis.com" if loc in ("global", "us", "eu") else f"{loc}-aiplatform.googleapis.com"
            url = f"https://{host}/v1/projects/{PROJECT_ID}/locations/{loc}/publishers/google/models/{model}:generateContent"
            res = http.post(url, headers=headers, json=payload)
            if res.status_code == 200:
                body = res.json()
                cands = body.get("candidates") or []
                parts = (cands[0].get("content") or {}).get("parts") or [] if cands else []
                text = " ".join(str(p.get("text", "")) for p in parts if isinstance(p, dict)).strip()
                if not text:
                    finish = cands[0].get("finishReason", "SAFETY_OR_EMPTY") if cands else "EMPTY"
                    text = f"[Model returned no text candidate; finishReason={finish}]"
                return redact_egress_pii(text), f"{loc}/{model}"
            last_err = f"{loc}/{model}:HTTP_{res.status_code}"
            LOGGER.warning("Vertex AI candidate %s/%s failed: %s %s", loc, model, res.status_code, res.text[:200])

    raise HTTPException(
        status_code=502,
        detail={"code": "HOP3_VERTEX_AI_UNAVAILABLE", "last_error": last_err},
    )


def _verify_authenticated_request(request: Request) -> str:
    """Require and cryptographically verify a Google OIDC Bearer token; return verified subject.

    In multi-tenant production, derive tenant_id strictly from the verified BYO IdP issuer binding
    (never from req.tenant_id in the request body; req.tenant_id is accepted here solely to drive
    the single-project BEFORE/AFTER demo simulator after OIDC verification succeeds).
    """
    auth = (
        request.headers.get("x-app-authorization")
        or request.headers.get("authorization")
        or request.headers.get("x-serverless-authorization")
        or ""
    )
    if not (auth.startswith("Bearer ") and len(auth) > 16):
        raise HTTPException(status_code=401, detail="Authenticated Bearer OIDC token required.")
    raw_token = auth[len("Bearer "):].strip()
    if VERIFY_OIDC_IN_APP:
        try:
            claims = google_id_token.verify_oauth2_token(raw_token, _AUTH_REQUEST, audience=OIDC_AUDIENCE)
        except Exception as exc:
            LOGGER.warning("Rejected invalid OIDC Bearer token: %s", type(exc).__name__)
            raise HTTPException(status_code=401, detail="Invalid or expired Bearer OIDC token.") from exc
        principal = str(claims.get("sub") or claims.get("email") or "").strip()
        if not principal:
            raise HTTPException(status_code=401, detail="OIDC token missing subject claim.")
        return principal
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()[:16]


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "service": "pattern-a-pooled/baseline-5hop", "region": REGION}


@app.post("/v1/turn")
def execute_turn(
    req: TurnRequest,
    request: Request,
) -> dict[str, Any]:
    # Fail closed if caller arrived without a cryptographically verified Bearer OIDC token
    verified_sub = _verify_authenticated_request(request)

    try:
        tenant = validate_tenant_id(req.tenant_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid tenant_id format.")

    _check_rate_limit(tenant)

    # Hop 1: Anti-spoofing PEP + Cloud KMS EC-P256 TenantContext JWT signing (RFC 7515 P1363 ES256)
    h1 = enforce_hop1_anti_spoofing(tenant, request.headers.get("x-tenant-id"))
    if not h1.allowed:
        raise HTTPException(status_code=h1.http_status, detail={"code": h1.code, "message": h1.detail})

    kms_jwt = _sign_tenant_jwt_kms(tenant, actor_sub=verified_sub)

    # Hop 2: Agent Registry Discovery (ARD) visibility gate
    h2 = enforce_hop2_ard_visibility(tenant, req.agent_uri)
    if not h2.allowed:
        raise HTTPException(status_code=h2.http_status, detail={"code": h2.code, "message": h2.detail})

    # Hop 4: Live Google Cloud Model Armor evaluation (BEFORE unprotected vs AFTER firewall)
    template_name = BEFORE_TEMPLATE if req.mode == "before" else AFTER_TEMPLATE
    armor = _call_model_armor(template_name, req.prompt)

    if req.mode == "after":
        if armor["filter_match_state"] == "MATCH_FOUND":
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "HOP4_MODEL_ARMOR_BLOCKED",
                    "filter_match_state": armor["filter_match_state"],
                    "template": template_name,
                },
            )
        nlc = enforce_hop4_semantic_nlc(tenant, req.prompt)
        if not nlc.allowed:
            raise HTTPException(status_code=nlc.http_status, detail={"code": nlc.code, "message": nlc.detail})

    # Hop 3: Live Vertex AI Gemini inference (with automatic regional -> global Gemini 3 Flash fallback)
    answer, model_used = _call_vertex_gemini(req.prompt)

    return {
        "status": "ALLOW",
        "mode": req.mode,
        "tenant_id": tenant,
        "agent_uri": req.agent_uri,
        "prompt_sha256": hash_prompt_zero_pii(req.prompt),
        "hop1_kms_jwt": kms_jwt,
        "hop4_model_armor": armor,
        "hop3_model": model_used,
        "hop3_answer": answer,
    }
