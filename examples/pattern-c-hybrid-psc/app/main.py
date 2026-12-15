"""Part 3 (Pattern C) — Pattern C Dynamic Hybrid Hub Router, Shared Pool & Private PSC Spoke.

Production-grade controls:
  - Asymmetric Cloud KMS ES256 (EC_SIGN_P256_SHA256) ctx+jwt signing on Hub Router;
    downstream Pool & Spoke verify with Cloud KMS public key PEM only (zero shared secrets).
  - Real private data-plane routing over Direct VPC Egress -> Hub PSC Endpoint -> Spoke Regional ILB
    -> Serverless NEG -> Private Enterprise Spoke Cloud Run (when ROUTE_SPOKE_VIA_PSC=1).
  - Opt-in STRICT_JWT_TENANT_BINDING and opt-in live Vertex AI Gemini inference (ENABLE_LIVE_GEMINI=1).
  - Atomic Firestore CAS promotion (/v1/admin/promote) + idempotent pool reset (/v1/admin/reset).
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
from google.cloud import firestore, kms
from pydantic import BaseModel, Field

from core import (
    build_atomic_promotion_plan,
    build_es256_ctx_signing_input,
    build_pool_reset_plan,
    der_to_p1363_es256,
    validate_tenant_id,
    verify_es256_ctx_jwt_with_pem,
)

logging.basicConfig(level=logging.INFO)
LOGGER = logging.getLogger("cymbal.pattern_c")

SERVICE_ROLE = os.environ.get("SERVICE_ROLE", "hub_router")
PROJECT_ID = os.environ.get("GCP_PROJECT_ID", "")
REGION = os.environ.get("GCP_REGION", "us-central1")
FIRESTORE_DB = os.environ.get("FIRESTORE_DB", "")
POOL_SERVICE_URL = os.environ.get("POOL_SERVICE_URL", "")
SPOKE_SERVICE_URL = os.environ.get("SPOKE_SERVICE_URL", "")
PSC_CONSUMER_IP = os.environ.get("PSC_CONSUMER_IP", "")
PSC_ATTACHMENT_URI = os.environ.get("PSC_ATTACHMENT_URI", "")
ROUTE_SPOKE_VIA_PSC = os.environ.get("ROUTE_SPOKE_VIA_PSC", "1").strip().lower() in ("1", "true", "yes")
KMS_SIGNING_KEY_VERSION = os.environ.get("KMS_SIGNING_KEY_VERSION", "")
KMS_PROTECTION_LEVEL = os.environ.get("KMS_PROTECTION_LEVEL", "SOFTWARE")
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
_KMS_CLIENT: kms.KeyManagementServiceClient | None = None
_CACHED_PUBLIC_KEY_PEM: str | None = None

# Strict allow-list of internal backend origins provisioned by Terraform (prevents SSRF)
_ALLOWED_BACKENDS = {u for u in (POOL_SERVICE_URL, SPOKE_SERVICE_URL) if u}
_CTX_AUDIENCE = "pattern-c://cymbal/backend"

app = FastAPI(title=f"Cymbal Pattern C — ({SERVICE_ROLE})", docs_url=None, redoc_url=None)


def _get_kms_client() -> kms.KeyManagementServiceClient:
    global _KMS_CLIENT
    if _KMS_CLIENT is None:
        _KMS_CLIENT = kms.KeyManagementServiceClient()
    return _KMS_CLIENT


def _get_kms_public_key_pem() -> str:
    global _CACHED_PUBLIC_KEY_PEM
    if _CACHED_PUBLIC_KEY_PEM is None:
        if not KMS_SIGNING_KEY_VERSION:
            raise RuntimeError("KMS_SIGNING_KEY_VERSION is not configured")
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


class HybridTurnRequest(BaseModel):
    tenant_id: str | None = Field(default=None, min_length=2, max_length=40)
    prompt: str = Field(..., min_length=1, max_length=1000)


class PromoteRequest(BaseModel):
    tenant_id: str = Field(..., min_length=2, max_length=40)


def _fetch_oidc_id_token(audience: str) -> str:
    return google.oauth2.id_token.fetch_id_token(_AUTH_REQ, audience)


def _mint_ctx_jwt_kms_es256(tenant_id: str, sub: str) -> str:
    """Sign short-lived ctx+jwt via Cloud KMS EC_SIGN_P256_SHA256 (zero shared secret on downstream services)."""
    if not KMS_SIGNING_KEY_VERSION:
        raise HTTPException(status_code=500, detail="KMS_SIGNING_KEY_VERSION not configured on Hub Router.")
    signing_input, _ = build_es256_ctx_signing_input(
        tenant_id=tenant_id,
        sub=sub,
        kid=KMS_SIGNING_KEY_VERSION.rsplit("/", 1)[-1],
        audience=_CTX_AUDIENCE,
    )
    digest = hashlib.sha256(signing_input.encode("ascii")).digest()
    resp = _get_kms_client().asymmetric_sign(
        request={"name": KMS_SIGNING_KEY_VERSION, "digest": {"sha256": digest}}
    )
    raw_sig = der_to_p1363_es256(resp.signature)
    sig_b64 = base64.urlsafe_b64encode(raw_sig).rstrip(b"=").decode("ascii")
    return f"{signing_input}.{sig_b64}"


def _verify_ctx_jwt_es256(token: str) -> dict[str, Any]:
    if not KMS_SIGNING_KEY_VERSION:
        raise HTTPException(status_code=500, detail="KMS_SIGNING_KEY_VERSION not configured on backend verifier.")
    try:
        return verify_es256_ctx_jwt_with_pem(
            token,
            _get_kms_public_key_pem(),
            expected_audience=_CTX_AUDIENCE,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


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


def _resolve_verified_tenant(req_tenant_id: str | None, claims: dict[str, Any]) -> tuple[str, str]:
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
    ).strip()
    if claim_tenant:
        vt = validate_tenant_id(claim_tenant)
        if req_tenant_id and validate_tenant_id(req_tenant_id) != vt:
            raise HTTPException(status_code=403, detail="Body tenant_id does not match verified JWT claim.")
        return vt, "verified_jwt_claim"
    if STRICT_JWT_TENANT_BINDING:
        raise HTTPException(
            status_code=403,
            detail="STRICT_JWT_TENANT_BINDING=true requires a verified IdP tenant_id claim.",
        )
    if not req_tenant_id:
        raise HTTPException(status_code=400, detail="tenant_id required.")
    return validate_tenant_id(req_tenant_id), "sandbox_body_param"


def _call_vertex_gemini_backend(tenant: str, role: str, prompt: str) -> dict[str, Any]:
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    creds.refresh(_AUTH_REQ)
    full_prompt = (
        f"You are Cymbal CloudOps {role} backend serving tenant '{tenant}'. "
        f"Respond concisely in 1 sentence with zero PII to: {prompt}"
    )
    payload = {
        "contents": [{"role": "user", "parts": [{"text": full_prompt}]}],
        "generationConfig": {
            "maxOutputTokens": 512,
            "temperature": 0.1,
            "thinkingConfig": {"thinkingLevel": "LOW"},
        },
    }
    headers = {"Authorization": f"Bearer {creds.token}", "Content-Type": "application/json"}
    residency_loc = "us" if REGION.startswith("us-") else ("eu" if REGION.startswith("europe-") else REGION)
    candidates = [(residency_loc, VERTEX_MODEL), ("global", VERTEX_MODEL), (REGION, VERTEX_MODEL)]
    last_err = "unknown"
    with httpx.Client(timeout=20.0) as http:
        for loc, model in candidates:
            host = "aiplatform.googleapis.com" if loc in ("global", "us", "eu") else f"{loc}-aiplatform.googleapis.com"
            url = f"https://{host}/v1/projects/{PROJECT_ID}/locations/{loc}/publishers/google/models/{model}:generateContent"
            res = http.post(url, headers=headers, json=payload)
            if res.status_code == 200:
                body = res.json()
                cands = body.get("candidates") or []
                parts = (cands[0].get("content") or {}).get("parts") or [] if cands else []
                text = " ".join(str(p.get("text", "")) for p in parts if isinstance(p, dict)).strip()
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
    raise HTTPException(status_code=502, detail={"code": "HYBRID_VERTEX_AI_UNAVAILABLE", "last_error": last_err})


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "role": SERVICE_ROLE,
        "security_posture": {
            "strict_jwt_tenant_binding": STRICT_JWT_TENANT_BINDING,
            "ctx_signing_alg": "ES256_CLOUD_KMS",
            "kms_protection_level": KMS_PROTECTION_LEVEL,
            "route_spoke_via_psc": ROUTE_SPOKE_VIA_PSC,
            "ingress_mode": CLOUD_RUN_INGRESS,
            "live_gemini_enabled": ENABLE_LIVE_GEMINI,
        },
    }


@app.post("/v1/backend/execute")
def backend_execute(
    req: HybridTurnRequest,
    request: Request,
) -> dict[str, Any]:
    _verify_authenticated_request(request)
    ctx_claims = _verify_ctx_jwt_es256(request.headers.get("x-tenant-context") or "")
    tenant = ctx_claims["tenant_id"]
    if req.tenant_id:
        try:
            req_tenant = validate_tenant_id(req.tenant_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid tenant_id format.") from exc
        if req_tenant != tenant:
            raise HTTPException(status_code=403, detail="Body tenant_id does not match verified ES256 ctx+jwt.")

    llm_inference: dict[str, Any] = {"mode": "deterministic_control_plane_proof"}
    if ENABLE_LIVE_GEMINI and req.prompt:
        llm_inference = _call_vertex_gemini_backend(tenant, SERVICE_ROLE, req.prompt)

    return {
        "executed_by_role": SERVICE_ROLE,
        "project_id": PROJECT_ID,
        "tenant_id": tenant,
        "ctx_verified_alg": "ES256_CLOUD_KMS",
        "isolation_mode": "DEDICATED_ENTERPRISE_PSC_SPOKE" if SERVICE_ROLE == "enterprise_spoke" else "SHARED_MULTI_TENANT_POOL",
        "message": f"Handled turn for {tenant} on {SERVICE_ROLE}",
        "llm_inference": llm_inference,
    }


@app.post("/v1/hybrid/turn")
def route_hybrid_turn(
    req: HybridTurnRequest,
    request: Request,
) -> dict[str, Any]:
    oidc_claims = _verify_authenticated_request(request)
    try:
        tenant, tenant_source = _resolve_verified_tenant(req.tenant_id, oidc_claims)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid tenant_id format.")

    fs = firestore.Client(project=PROJECT_ID, database=FIRESTORE_DB)
    snap = fs.collection("tenant_routes").document(tenant).get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Tenant routing record not found.")

    route = snap.to_dict() or {}
    target_url = str(route.get("target_url", ""))
    if target_url not in _ALLOWED_BACKENDS:
        raise HTTPException(status_code=403, detail="Target backend URL failed allow-list verification.")

    psc_ip = str(route.get("psc_endpoint") or "").strip()
    if ROUTE_SPOKE_VIA_PSC and psc_ip and target_url == SPOKE_SERVICE_URL:
        if not PSC_CONSUMER_IP or psc_ip != PSC_CONSUMER_IP:
            raise HTTPException(status_code=403, detail="PSC consumer endpoint failed allow-list verification.")
        use_psc_tunnel = True
    else:
        use_psc_tunnel = False
    dispatch_url = f"http://{psc_ip}/v1/backend/execute" if use_psc_tunnel else f"{target_url}/v1/backend/execute"
    transport_mode = "PRIVATE_SERVICE_CONNECT_L7_ILB" if use_psc_tunnel else "AUTHENTICATED_CLOUD_RUN_HTTPS"

    id_token = _fetch_oidc_id_token(target_url)
    ctx_jwt = _mint_ctx_jwt_kms_es256(tenant, str(oidc_claims.get("email") or oidc_claims.get("sub")))
    out_headers = {
        "X-Serverless-Authorization": f"Bearer {id_token}",
        "Authorization": f"Bearer {id_token}",
        "X-App-Authorization": f"Bearer {id_token}",
        "X-Tenant-Context": ctx_jwt,
        "Content-Type": "application/json",
    }

    with httpx.Client(timeout=20.0) as http:
        upstream = http.post(
            dispatch_url,
            headers=out_headers,
            json={"tenant_id": tenant, "prompt": req.prompt},
        )
    if upstream.status_code != 200:
        LOGGER.error("Backend %s (transport=%s) returned %s: %s", dispatch_url, transport_mode, upstream.status_code, upstream.text[:250])
        raise HTTPException(status_code=502, detail="Downstream topology backend failed.")

    return {
        "status": "ALLOW",
        "tenant_binding_source": tenant_source,
        "hub_route": {
            "tenant_id": tenant,
            "tier": route.get("tier"),
            "topology": route.get("topology"),
            "route_version": route.get("route_version"),
            "data_plane_transport": transport_mode,
            "psc_consumer_ip": psc_ip or None,
            "psc_attachment_uri": PSC_ATTACHMENT_URI if psc_ip else None,
        },
        "backend_response": upstream.json(),
    }


@app.post("/v1/admin/promote")
def promote_tenant_zero_downtime(
    req: PromoteRequest,
    request: Request,
) -> dict[str, Any]:
    """Atomically flip one tenant's Firestore route (Standard Pool -> Enterprise PSC Spoke).

    One transactional read-modify-write of `tenant_routes/<tenant>`. This is the only
    migration phase the starter runs, so `phases_completed` reports ATOMIC_CUTOVER alone.
    """
    _verify_authenticated_request(request)
    try:
        tenant = validate_tenant_id(req.tenant_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid tenant_id format.") from exc
    fs = firestore.Client(project=PROJECT_ID, database=FIRESTORE_DB)
    doc_ref = fs.collection("tenant_routes").document(tenant)

    @firestore.transactional
    def _atomic_cas_promote(txn):
        snap = doc_ref.get(transaction=txn)
        if not snap.exists:
            raise HTTPException(status_code=404, detail="Tenant routing record not found.")
        plan = build_atomic_promotion_plan(snap.to_dict() or {}, SPOKE_SERVICE_URL, PSC_CONSUMER_IP)
        txn.set(doc_ref, plan.next_route)
        return plan

    plan = _atomic_cas_promote(fs.transaction())
    return {
        "status": "PROMOTED",
        "tenant_id": plan.tenant_id,
        "phases_completed": plan.phases,
        "previous_version": plan.previous_version,
        "route_version": plan.next_version,
        "new_route": plan.next_route,
    }


@app.post("/v1/admin/reset")
def reset_tenant_to_pool(
    req: PromoteRequest,
    request: Request,
) -> dict[str, Any]:
    """Atomically reset a tenant route back to Standard Shared Pool so verification runs are 100% idempotent."""
    _verify_authenticated_request(request)
    try:
        tenant = validate_tenant_id(req.tenant_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid tenant_id format.") from exc
    fs = firestore.Client(project=PROJECT_ID, database=FIRESTORE_DB)
    doc_ref = fs.collection("tenant_routes").document(tenant)

    @firestore.transactional
    def _atomic_reset(txn):
        snap = doc_ref.get(transaction=txn)
        if not snap.exists:
            raise HTTPException(status_code=404, detail="Tenant routing record not found.")
        plan = build_pool_reset_plan(snap.to_dict() or {}, POOL_SERVICE_URL)
        txn.set(doc_ref, plan.next_route)
        return plan

    plan = _atomic_reset(fs.transaction())
    return {
        "status": "RESET_TO_POOL",
        "tenant_id": plan.tenant_id,
        "previous_version": plan.previous_version,
        "route_version": plan.next_version,
        "new_route": plan.next_route,
    }
