"""Part 3 (Pattern C) — Pattern C Dynamic Hybrid Hub Router, Shared Pool & Enterprise PSC Spoke."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import time
from typing import Any

import google.auth.transport.requests
import google.oauth2.id_token
import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from google.cloud import firestore
from pydantic import BaseModel, Field

from core import build_atomic_promotion_plan, validate_tenant_id

logging.basicConfig(level=logging.INFO)
LOGGER = logging.getLogger("cymbal.pattern_c")

SERVICE_ROLE = os.environ.get("SERVICE_ROLE", "hub_router")
PROJECT_ID = os.environ.get("GCP_PROJECT_ID", "")
FIRESTORE_DB = os.environ.get("FIRESTORE_DB", "")
POOL_SERVICE_URL = os.environ.get("POOL_SERVICE_URL", "")
SPOKE_SERVICE_URL = os.environ.get("SPOKE_SERVICE_URL", "")
PSC_CONSUMER_IP = os.environ.get("PSC_CONSUMER_IP", "")
PSC_ATTACHMENT_URI = os.environ.get("PSC_ATTACHMENT_URI", "")
CTX_SIGNING_SECRET = os.environ.get("CTX_SIGNING_SECRET", "")
EXPECTED_OIDC_AUDIENCE = os.environ.get("EXPECTED_OIDC_AUDIENCE", "")

_AUTH_REQ = google.auth.transport.requests.Request()

# Strict allow-list of internal backend origins provisioned by Terraform (prevents SSRF)
_ALLOWED_BACKENDS = {u for u in (POOL_SERVICE_URL, SPOKE_SERVICE_URL) if u}

app = FastAPI(title=f"Cymbal Pattern C — ({SERVICE_ROLE})", docs_url=None, redoc_url=None)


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
    tenant_id: str = Field(..., min_length=2, max_length=40)
    prompt: str = Field(..., min_length=1, max_length=1000)


class PromoteRequest(BaseModel):
    tenant_id: str = Field(..., min_length=2, max_length=40)


def _fetch_oidc_id_token(audience: str) -> str:
    return google.oauth2.id_token.fetch_id_token(_AUTH_REQ, audience)


def _b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _mint_ctx_jwt(tenant_id: str, sub: str) -> str:
    if not CTX_SIGNING_SECRET:
        return ""
    hdr = _b64u(json.dumps({"alg": "HS256", "typ": "ctx+jwt"}, separators=(",", ":")).encode())
    pay = _b64u(json.dumps({"tenant_id": tenant_id, "sub": sub, "exp": int(time.time()) + 300}, separators=(",", ":")).encode())
    sig = _b64u(hmac.new(CTX_SIGNING_SECRET.encode(), f"{hdr}.{pay}".encode(), hashlib.sha256).digest())
    return f"{hdr}.{pay}.{sig}"


def _verify_ctx_jwt(token: str) -> dict[str, Any]:
    if not token or not CTX_SIGNING_SECRET or token.count(".") != 2:
        raise HTTPException(status_code=401, detail="Valid signed X-Tenant-Context ctx+jwt required.")
    hdr_b, pay_b, sig_b = token.split(".")
    exp_sig = _b64u(hmac.new(CTX_SIGNING_SECRET.encode(), f"{hdr_b}.{pay_b}".encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(sig_b, exp_sig):
        raise HTTPException(status_code=401, detail="Invalid X-Tenant-Context cryptographic signature.")
    pad = "=" * ((4 - len(pay_b) % 4) % 4)
    claims = json.loads(base64.urlsafe_b64decode(pay_b + pad).decode("utf-8"))
    if int(claims.get("exp", 0)) < int(time.time()):
        raise HTTPException(status_code=401, detail="Expired X-Tenant-Context token.")
    claims["tenant_id"] = validate_tenant_id(str(claims.get("tenant_id", "")))
    return claims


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


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "role": SERVICE_ROLE}


@app.post("/v1/backend/execute")
def backend_execute(
    req: HybridTurnRequest,
    request: Request,
) -> dict[str, Any]:
    _verify_authenticated_request(request)
    if CTX_SIGNING_SECRET:
        ctx_claims = _verify_ctx_jwt(request.headers.get("x-tenant-context") or "")
        tenant = ctx_claims["tenant_id"]
        if req.tenant_id and validate_tenant_id(req.tenant_id) != tenant:
            raise HTTPException(status_code=403, detail="Body tenant_id does not match verified ctx+jwt.")
    else:
        tenant = validate_tenant_id(req.tenant_id)
    return {
        "executed_by_role": SERVICE_ROLE,
        "project_id": PROJECT_ID,
        "tenant_id": tenant,
        "isolation_mode": "DEDICATED_ENTERPRISE_PSC_SPOKE" if SERVICE_ROLE == "enterprise_spoke" else "SHARED_MULTI_TENANT_POOL",
        "message": f"Handled turn for {tenant} on {SERVICE_ROLE}",
    }


@app.post("/v1/hybrid/turn")
def route_hybrid_turn(
    req: HybridTurnRequest,
    request: Request,
) -> dict[str, Any]:
    oidc_claims = _verify_authenticated_request(request)
    try:
        tenant = validate_tenant_id(req.tenant_id)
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

    id_token = _fetch_oidc_id_token(target_url)
    ctx_jwt = _mint_ctx_jwt(tenant, str(oidc_claims.get("email") or oidc_claims.get("sub")))
    out_headers = {
        "X-Serverless-Authorization": f"Bearer {id_token}",
        "Authorization": f"Bearer {id_token}",
        "X-App-Authorization": f"Bearer {id_token}",
        "Content-Type": "application/json",
    }
    if ctx_jwt:
        out_headers["X-Tenant-Context"] = ctx_jwt
    with httpx.Client(timeout=15.0) as http:
        upstream = http.post(
            f"{target_url}/v1/backend/execute",
            headers=out_headers,
            json={"tenant_id": tenant, "prompt": req.prompt},
        )
    if upstream.status_code != 200:
        LOGGER.error("Backend %s returned %s", target_url, upstream.status_code)
        raise HTTPException(status_code=502, detail="Downstream topology backend failed.")

    return {
        "status": "ALLOW",
        "hub_route": {
            "tenant_id": tenant,
            "tier": route.get("tier"),
            "topology": route.get("topology"),
            "route_version": route.get("route_version"),
            "psc_consumer_ip": route.get("psc_endpoint") or None,
            "psc_attachment_uri": PSC_ATTACHMENT_URI if route.get("psc_endpoint") else None,
        },
        "backend_response": upstream.json(),
    }


@app.post("/v1/admin/promote")
def promote_tenant_zero_downtime(
    req: PromoteRequest,
    request: Request,
) -> dict[str, Any]:
    """Execute 3-phase atomic Firestore CAS promotion (Standard Pool -> Enterprise PSC Spoke)."""
    _verify_authenticated_request(request)
    tenant = validate_tenant_id(req.tenant_id)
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
