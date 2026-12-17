"""Companion Guide (Decision Guide) — Authenticated Multi-Agent A2A + MCP + Zero-PII BigQuery Telemetry.

Starter controls (see README.md for sandbox simplifications vs. production design):
  1. Cryptographic Google-signed OIDC Bearer verification (`google.oauth2.id_token.verify_oauth2_token`) + opt-in STRICT_JWT_TENANT_BINDING and EXPECTED_OIDC_AUDIENCE.
  2. Asymmetric Cloud KMS ES256 (`EC_SIGN_P256_SHA256`) `ctx+jwt` propagation: Orchestrator and Specialist share one KMS signing key in this starter;
     MCP Tool Gateway holds ONLY `roles/cloudkms.publicKeyViewer` (zero shared secrets).
  3. Spec-valid A2A v0.3.0 discovery (`/.well-known/agent-card.json`) with zero tenant leakage + authenticated `GET /v1/card` (and custom starter alias `/v1/a2a/extended-card`).
  4. Opt-in live Gemini inference (`ENABLE_LIVE_GEMINI=1`) logging `input_tokens` & `cached_tokens` to BigQuery via `insert_rows_json` (char/4 estimate when disabled or on non-200 turns).
"""
from __future__ import annotations

import base64
import hashlib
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
from google.cloud import bigquery, kms
from pydantic import BaseModel, Field

from core import (
    authorize_mcp_tool_call,
    build_a2a_agent_card,
    build_es256_context_signing_input,
    build_extended_agent_card,
    build_zero_pii_telemetry_row,
    der_to_p1363_es256,
    validate_tenant_id,
    verify_es256_context_token,
)

logging.basicConfig(level=logging.INFO)
LOGGER = logging.getLogger("cymbal.part4.a2a")

TRIAD_ROLE = os.environ.get("TRIAD_ROLE", "a2a_orchestrator")
PROJECT_ID = os.environ.get("GCP_PROJECT_ID", "")
REGION = os.environ.get("GCP_REGION", "us-central1")
A2A_SPECIALIST_URL = os.environ.get("A2A_SPECIALIST_URL", "")
MCP_GATEWAY_URL = os.environ.get("MCP_GATEWAY_URL", "")
BQ_DATASET = os.environ.get("BQ_DATASET", "")
BQ_TABLE = os.environ.get("BQ_TABLE", "otel_finops_chargeback")
KMS_SIGNING_KEY_VERSION = os.environ.get("KMS_SIGNING_KEY_VERSION", "")
KMS_PROTECTION_LEVEL = os.environ.get("KMS_PROTECTION_LEVEL", "SOFTWARE")
CLOUD_RUN_INGRESS = os.environ.get("CLOUD_RUN_INGRESS", "INGRESS_TRAFFIC_ALL")
STRICT_JWT_TENANT_BINDING = os.environ.get("STRICT_JWT_TENANT_BINDING", "0").strip().lower() in ("1", "true", "yes")
ENABLE_LIVE_GEMINI = os.environ.get("ENABLE_LIVE_GEMINI", "0").strip().lower() in ("1", "true", "yes")
VERTEX_MODEL = os.environ.get("VERTEX_MODEL", "gemini-3.5-flash")
EXPECTED_OIDC_AUDIENCE = os.environ.get("EXPECTED_OIDC_AUDIENCE", "")
ALLOW_GLOBAL_GEMINI_FALLBACK = os.environ.get("ALLOW_GLOBAL_GEMINI_FALLBACK", "0").strip().lower() in ("1", "true", "yes")

try:
    IDP_ISSUER_TENANT_MAP: dict[str, str] = json.loads(os.environ.get("IDP_ISSUER_TENANT_MAP_JSON", "{}") or "{}")
except Exception:
    IDP_ISSUER_TENANT_MAP = {}

_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b")
_AUTH_REQ = google.auth.transport.requests.Request()
_KMS_CLIENT: kms.KeyManagementServiceClient | None = None
_BQ_CLIENT: bigquery.Client | None = None
_CACHED_PUBLIC_KEY_PEM: str | None = None

app = FastAPI(title=f"Cymbal Part 4 — Multi-Agent A2A & MCP ({TRIAD_ROLE})", docs_url=None, redoc_url=None)


def _get_kms_client() -> kms.KeyManagementServiceClient:
    global _KMS_CLIENT
    if _KMS_CLIENT is None:
        _KMS_CLIENT = kms.KeyManagementServiceClient()
    return _KMS_CLIENT


def _get_kms_public_key_pem() -> str:
    global _CACHED_PUBLIC_KEY_PEM
    if _CACHED_PUBLIC_KEY_PEM is None:
        if not KMS_SIGNING_KEY_VERSION:
            raise RuntimeError("KMS_SIGNING_KEY_VERSION not configured")
        pub = _get_kms_client().get_public_key(request={"name": KMS_SIGNING_KEY_VERSION})
        _CACHED_PUBLIC_KEY_PEM = str(pub.pem)
    return _CACHED_PUBLIC_KEY_PEM


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    resp: Response = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Content-Security-Policy"] = "default-src 'none'"
    resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return resp


class TriadTaskRequest(BaseModel):
    tenant_id: str | None = Field(default=None, min_length=2, max_length=40)
    mcp_tool: str = Field(..., min_length=2, max_length=80)
    prompt: str = Field(..., min_length=1, max_length=1500)


def _fetch_oidc_id_token(audience: str) -> str:
    return google.oauth2.id_token.fetch_id_token(_AUTH_REQ, audience)


def _clean_tenant_or_400(raw: str) -> str:
    try:
        return validate_tenant_id(raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _record_telemetry_row(row: dict[str, Any]) -> bool:
    global _BQ_CLIENT
    if not (PROJECT_ID and BQ_DATASET and BQ_TABLE):
        return False
    if _BQ_CLIENT is None:
        _BQ_CLIENT = bigquery.Client(project=PROJECT_ID)
    table_ref = f"{PROJECT_ID}.{BQ_DATASET}.{BQ_TABLE}"
    errors = _BQ_CLIENT.insert_rows_json(table_ref, [row])
    if errors:
        LOGGER.error("BigQuery telemetry insert errors: %s", errors)
        return False
    return True


def _mint_ctx_jwt_kms_es256(tenant_id: str, user_principal: str, agent_id: str, audience: str) -> str:
    if not KMS_SIGNING_KEY_VERSION:
        raise HTTPException(status_code=500, detail="KMS_SIGNING_KEY_VERSION not configured on signer.")
    signing_input, _ = build_es256_context_signing_input(
        tenant_id=tenant_id,
        user_principal=user_principal,
        agent_id=agent_id,
        audience=audience,
        kid=KMS_SIGNING_KEY_VERSION.rsplit("/", 1)[-1],
    )
    digest = hashlib.sha256(signing_input.encode("ascii")).digest()
    resp = _get_kms_client().asymmetric_sign(
        request={"name": KMS_SIGNING_KEY_VERSION, "digest": {"sha256": digest}}
    )
    raw_sig = der_to_p1363_es256(resp.signature)
    sig_b64 = base64.urlsafe_b64encode(raw_sig).rstrip(b"=").decode("ascii")
    return f"{signing_input}.{sig_b64}"


def _verify_authenticated_request(request: Request) -> dict[str, Any]:
    """Cryptographically verify incoming Google Cloud OIDC Bearer token."""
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


def _verify_signed_ctx(request: Request, expected_audience: str) -> dict[str, Any]:
    """Fail-closed asymmetric ES256 verification of X-Tenant-Context using KMS public key PEM only."""
    raw_ctx = request.headers.get("x-tenant-context") or ""
    try:
        return verify_es256_context_token(
            raw_ctx,
            public_key_pem=_get_kms_public_key_pem(),
            expected_audience=expected_audience,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


def _call_vertex_gemini_specialist(tenant: str, mcp_tool: str, prompt: str, tool_result: str) -> dict[str, Any]:
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    creds.refresh(_AUTH_REQ)
    safe_prompt = _IBAN_RE.sub("[REDACTED_IBAN]", _SSN_RE.sub("[REDACTED_SSN]", prompt))
    full_prompt = (
        f"You are Cymbal Enterprise A2A Specialist executing for tenant '{tenant}' using MCP tool '{mcp_tool}'. "
        f"Summarize the authorized result below in 1 concise sentence with zero PII.\n"
        f"Authorized MCP output: {tool_result}\nUser request: {safe_prompt}"
    )
    payload = {
        "contents": [{"role": "user", "parts": [{"text": full_prompt}]}],
        "generationConfig": {
            "maxOutputTokens": 512,
            "thinkingConfig": {"thinkingLevel": "LOW"},
        },
    }
    headers = {"Authorization": f"Bearer {creds.token}", "Content-Type": "application/json"}
    residency_loc = "us" if REGION.startswith("us-") else ("eu" if REGION.startswith("europe-") else REGION)
    candidates = [(residency_loc, VERTEX_MODEL)]
    if REGION != residency_loc:
        candidates.append((REGION, VERTEX_MODEL))
    if ALLOW_GLOBAL_GEMINI_FALLBACK:
        candidates.append(("global", VERTEX_MODEL))
    last_err = "unknown"
    with httpx.Client(timeout=20.0) as http:
        for loc, model in candidates:
            if loc in ("us", "eu"):
                host = f"aiplatform.{loc}.rep.googleapis.com"
            elif loc == "global":
                host = "aiplatform.googleapis.com"
            else:
                host = f"{loc}-aiplatform.googleapis.com"
            url = f"https://{host}/v1/projects/{PROJECT_ID}/locations/{loc}/publishers/google/models/{model}:generateContent"
            res = http.post(url, headers=headers, json=payload)
            if res.status_code == 200:
                body = res.json()
                cands = body.get("candidates") or []
                parts = (cands[0].get("content") or {}).get("parts") or [] if cands else []
                text = " ".join(str(p.get("text", "")) for p in parts if isinstance(p, dict) and not p.get("thought")).strip()
                text = _IBAN_RE.sub("[REDACTED_IBAN]", _SSN_RE.sub("[REDACTED_SSN]", text))
                usage = body.get("usageMetadata") or {}
                return {
                    "mode": "live_vertex_gemini",
                    "model_used": f"{loc}/{model}",
                    "answer": text or "[Empty candidate]",
                    "input_tokens": int(usage.get("promptTokenCount", 0)),
                    "cached_tokens": int(usage.get("cachedContentTokenCount", 0)),
                    "output_tokens": int(usage.get("candidatesTokenCount", 0)),
                }
            last_err = f"{loc}/{model}:HTTP_{res.status_code}"
    raise HTTPException(status_code=502, detail={"code": "TRIAD_VERTEX_AI_UNAVAILABLE", "last_error": last_err})


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "role": TRIAD_ROLE,
        "security_posture": {
            "strict_jwt_tenant_binding": STRICT_JWT_TENANT_BINDING,
            "ctx_signing_alg": "ES256_CLOUD_KMS",
            "kms_protection_level": KMS_PROTECTION_LEVEL,
            "ingress_mode": CLOUD_RUN_INGRESS,
            "live_gemini_enabled": ENABLE_LIVE_GEMINI,
        },
    }


@app.get("/.well-known/agent-card.json")
def agent_card(request: Request) -> dict[str, Any]:
    """Spec-valid public A2A discovery card (zero tenant names or private allowlists)."""
    return build_a2a_agent_card(str(request.base_url).rstrip("/"))


@app.get("/v1/card")
@app.get("/v1/a2a/extended-card")
def extended_agent_card(request: Request) -> dict[str, Any]:
    """Authenticated A2A v0.3 extended AgentCard (GET /v1/card + custom alias /v1/a2a/extended-card), filtered by verified KMS ES256 ctx+jwt."""
    _verify_authenticated_request(request)
    ctx_claims = _verify_signed_ctx(request, expected_audience="agent://cymbal/enterprise-specialist")
    return build_extended_agent_card(str(request.base_url).rstrip("/"), ctx_claims["tenant_id"])


@app.post("/v1/mcp/invoke")
def mcp_invoke(
    req: TriadTaskRequest,
    request: Request,
) -> dict[str, Any]:
    _verify_authenticated_request(request)
    ctx_claims = _verify_signed_ctx(request, expected_audience="mcp://cymbal/tool-gateway")
    verified_tenant = ctx_claims["tenant_id"]
    if req.tenant_id and _clean_tenant_or_400(req.tenant_id) != verified_tenant:
        raise HTTPException(
            status_code=403,
            detail={"code": "TENANT_CLAIM_MISMATCH", "message": "Request body tenant_id does not match verified ES256 ctx+jwt."},
        )
    decision = authorize_mcp_tool_call(verified_tenant, req.mcp_tool)
    if not decision.allowed:
        raise HTTPException(status_code=decision.http_status, detail={"code": decision.code, "message": decision.detail})
    return {
        "status": "ALLOW",
        "ctx_verified_alg": "ES256_CLOUD_KMS",
        "mcp_tool": req.mcp_tool,
        "tenant_id": verified_tenant,
        "scope": decision.detail,
        "tool_result": f"Authorized execution of {req.mcp_tool} under verified tenant claim '{verified_tenant}'.",
    }


@app.post("/v1/a2a/task")
def a2a_specialist_task(
    req: TriadTaskRequest,
    request: Request,
) -> dict[str, Any]:
    _verify_authenticated_request(request)
    ctx_claims = _verify_signed_ctx(request, expected_audience="agent://cymbal/enterprise-specialist")
    verified_tenant = ctx_claims["tenant_id"]
    if req.tenant_id and _clean_tenant_or_400(req.tenant_id) != verified_tenant:
        raise HTTPException(
            status_code=403,
            detail={"code": "TENANT_CLAIM_MISMATCH", "message": "Request body tenant_id does not match verified ES256 ctx+jwt."},
        )
    id_token = _fetch_oidc_id_token(MCP_GATEWAY_URL)
    mcp_ctx_jwt = _mint_ctx_jwt_kms_es256(
        tenant_id=verified_tenant,
        user_principal=str(ctx_claims.get("sub", "")),
        agent_id="cymbal-enterprise-specialist",
        audience="mcp://cymbal/tool-gateway",
    )
    with httpx.Client(timeout=15.0) as http:
        mcp_res = http.post(
            f"{MCP_GATEWAY_URL}/v1/mcp/invoke",
            headers={
                "X-Serverless-Authorization": f"Bearer {id_token}",
                "Authorization": f"Bearer {id_token}",
                "X-App-Authorization": f"Bearer {id_token}",
                "X-Tenant-Context": mcp_ctx_jwt,
                "Content-Type": "application/json",
            },
            json={"mcp_tool": req.mcp_tool, "prompt": req.prompt},
        )
    if mcp_res.status_code != 200:
        try:
            detail = mcp_res.json().get("detail", "MCP tool call denied.")
        except Exception:
            detail = (mcp_res.text or "MCP tool call denied.")[:300]
        raise HTTPException(status_code=mcp_res.status_code, detail=detail)

    mcp_body = mcp_res.json()
    llm_inference: dict[str, Any] = {"mode": "deterministic_control_plane_proof"}
    if ENABLE_LIVE_GEMINI:
        llm_inference = _call_vertex_gemini_specialist(
            verified_tenant, req.mcp_tool, req.prompt, str(mcp_body.get("tool_result", ""))
        )

    return {
        "status": "COMPLETED",
        "specialist": "cymbal-enterprise-specialist",
        "ctx_verified_alg": "ES256_CLOUD_KMS",
        "verified_tenant_id": verified_tenant,
        "mcp_response": mcp_body,
        "llm_inference": llm_inference,
    }


@app.post("/v1/triad/execute")
def orchestrator_execute(
    req: TriadTaskRequest,
    request: Request,
) -> dict[str, Any]:
    oidc_claims = _verify_authenticated_request(request)
    user_principal = str(oidc_claims.get("email") or oidc_claims.get("sub"))
    if request.headers.get("x-tenant-context"):
        verified_ctx = _verify_signed_ctx(request, expected_audience="agent://cymbal/root-orchestrator")
        tenant = verified_ctx["tenant_id"]
        tenant_source = "verified_es256_ctx_jwt"
        if verified_ctx.get("sub"):
            user_principal = str(verified_ctx["sub"])
        if req.tenant_id and _clean_tenant_or_400(req.tenant_id) != tenant:
            raise HTTPException(status_code=403, detail="Request body tenant_id does not match verified ctx+jwt.")
    else:
        email_claim = str(oidc_claims.get("email") or "").strip().lower()
        email_allowed = bool(email_claim) and oidc_claims.get("email_verified") is True
        sub_claim = str(oidc_claims.get("sub") or "").strip()
        claim_tenant = str(
            oidc_claims.get("tenant_id")
            or (oidc_claims.get("firebase") or {}).get("tenant", "")
            or (IDP_ISSUER_TENANT_MAP.get(email_claim, "") if email_allowed else "")
            or IDP_ISSUER_TENANT_MAP.get(sub_claim, "")
            or IDP_ISSUER_TENANT_MAP.get(str(oidc_claims.get("iss", "")), "")
            or IDP_ISSUER_TENANT_MAP.get(str(oidc_claims.get("hd", "")), "")
            or ""
        ).strip()
        if claim_tenant:
            tenant = _clean_tenant_or_400(claim_tenant)
            tenant_source = "verified_jwt_claim"
            if req.tenant_id and _clean_tenant_or_400(req.tenant_id) != tenant:
                raise HTTPException(status_code=403, detail="Request body tenant_id does not match verified JWT claim.")
        elif STRICT_JWT_TENANT_BINDING:
            raise HTTPException(
                status_code=403,
                detail="STRICT_JWT_TENANT_BINDING=true requires verified X-Tenant-Context ES256 or BYO IdP tenant claim.",
            )
        elif req.tenant_id:
            tenant = _clean_tenant_or_400(req.tenant_id)
            tenant_source = "sandbox_body_param"
        else:
            raise HTTPException(status_code=400, detail="Missing verified X-Tenant-Context or tenant_id.")

    specialist_ctx_jwt = _mint_ctx_jwt_kms_es256(
        tenant_id=tenant,
        user_principal=user_principal,
        agent_id="cymbal-root-orchestrator",
        audience="agent://cymbal/enterprise-specialist",
    )
    id_token = _fetch_oidc_id_token(A2A_SPECIALIST_URL)
    with httpx.Client(timeout=25.0) as http:
        card_res = http.get(
            f"{A2A_SPECIALIST_URL}/.well-known/agent-card.json",
            headers={"X-Serverless-Authorization": f"Bearer {id_token}", "Authorization": f"Bearer {id_token}"},
        )
        ext_card_res = http.get(
            f"{A2A_SPECIALIST_URL}/v1/a2a/extended-card",
            headers={
                "X-Serverless-Authorization": f"Bearer {id_token}",
                "Authorization": f"Bearer {id_token}",
                "X-App-Authorization": f"Bearer {id_token}",
                "X-Tenant-Context": specialist_ctx_jwt,
            },
        )
        task_res = http.post(
            f"{A2A_SPECIALIST_URL}/v1/a2a/task",
            headers={
                "X-Serverless-Authorization": f"Bearer {id_token}",
                "Authorization": f"Bearer {id_token}",
                "X-App-Authorization": f"Bearer {id_token}",
                "X-Tenant-Context": specialist_ctx_jwt,
                "Content-Type": "application/json",
            },
            json={"mcp_tool": req.mcp_tool, "prompt": req.prompt},
        )

    actual_in = None
    actual_cached = 0
    task_body: dict[str, Any] = {}
    if task_res.status_code == 200:
        task_body = task_res.json()
        llm_meta = task_body.get("llm_inference") or {}
        if isinstance(llm_meta, dict) and llm_meta.get("input_tokens"):
            actual_in = int(llm_meta.get("input_tokens", 0))
            actual_cached = int(llm_meta.get("cached_tokens", 0))

    telemetry_row = build_zero_pii_telemetry_row(
        tenant_id=tenant,
        prompt=req.prompt,
        mcp_tool=req.mcp_tool,
        http_status=task_res.status_code,
        cached_tokens=actual_cached,
        actual_input_tokens=actual_in,
    )
    bq_written = _record_telemetry_row(telemetry_row)

    if task_res.status_code != 200:
        try:
            upstream_detail = task_res.json().get("detail", "Specialist/MCP rejected turn.")
        except Exception:
            upstream_detail = (task_res.text or "Specialist/MCP rejected turn.")[:300]
        raise HTTPException(
            status_code=task_res.status_code,
            detail={
                "upstream_error": upstream_detail,
                "telemetry_recorded": bq_written,
                "prompt_sha256": telemetry_row["prompt_sha256"],
            },
        )

    return {
        "status": "ALLOW",
        "tenant_binding_source": tenant_source,
        "ctx_signing_alg": "ES256_CLOUD_KMS",
        "discovered_agent_card": card_res.json().get("name") if card_res.status_code == 200 else "unknown",
        "extended_card_skills": [s["id"] for s in (ext_card_res.json().get("skills", []) if ext_card_res.status_code == 200 else [])],
        "a2a_result": task_body,
        "zero_pii_telemetry": {
            "bq_recorded": bq_written,
            "trace_id": telemetry_row["trace_id"],
            "prompt_sha256": telemetry_row["prompt_sha256"],
            "input_tokens": telemetry_row["input_tokens"],
            "cached_tokens": telemetry_row["cached_tokens"],
        },
    }
