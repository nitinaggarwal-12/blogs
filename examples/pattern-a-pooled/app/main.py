"""Part 1 (Pattern A) — Live Pattern A Pooled Runtime.

Production-grade controls:
  - Cryptographic Google OIDC Bearer verification + opt-in STRICT_JWT_TENANT_BINDING (BYO IdP claim lock)
  - Parameterized BigQuery SQL paired with native Row-Level Access Policies
  - Memorystore for Redis atomic INCR/EXPIRE bulkhead (production) with Firestore / in-memory fallback (sandbox)
  - Opt-in live Vertex AI Gemini inference (`ENABLE_LIVE_GEMINI=1`) grounded strictly on tenant-isolated rows
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import socket
import time
from typing import Any

import google.auth
import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from google.auth.transport import requests as google_auth_requests
from google.cloud import bigquery, firestore
from google.oauth2 import id_token as google_id_token
from pydantic import BaseModel, Field

from core import (
    TenantSlidingWindowBulkhead,
    clamp_output_tokens,
    validate_tenant_id,
    verify_zero_cross_tenant_leakage,
)

logging.basicConfig(level=logging.INFO)
LOGGER = logging.getLogger("cymbal.pattern_a")

PROJECT_ID = os.environ.get("GCP_PROJECT_ID", "")
REGION = os.environ.get("GCP_REGION", "us-central1")
BQ_DATASET = os.environ.get("BQ_DATASET", "")
BQ_TABLE = os.environ.get("BQ_TABLE", "pooled_rls_entities")
FIRESTORE_DB = os.environ.get("FIRESTORE_DB", "")
RPM_LIMIT = int(os.environ.get("RPM_LIMIT_PER_TENANT", "5"))
OIDC_AUDIENCE = os.environ.get("OIDC_AUDIENCE", "").strip() or None
# Starter-demo toggle: set VERIFY_OIDC_IN_APP=0 only for offline unit tests lacking Google JWKS reachability.
VERIFY_OIDC_IN_APP = os.environ.get("VERIFY_OIDC_IN_APP", "1").strip() != "0"
STRICT_JWT_TENANT_BINDING = os.environ.get("STRICT_JWT_TENANT_BINDING", "0").strip().lower() in ("1", "true", "yes")
ENABLE_LIVE_GEMINI = os.environ.get("ENABLE_LIVE_GEMINI", "0").strip().lower() in ("1", "true", "yes")
VERTEX_MODEL = os.environ.get("VERTEX_MODEL", "gemini-3.5-flash")
CLOUD_RUN_INGRESS = os.environ.get("CLOUD_RUN_INGRESS", "INGRESS_TRAFFIC_ALL")
REDIS_HOST = os.environ.get("REDIS_HOST", "").strip()
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))
REDIS_AUTH = os.environ.get("REDIS_AUTH", "").strip()

try:
    IDP_ISSUER_TENANT_MAP: dict[str, str] = json.loads(os.environ.get("IDP_ISSUER_TENANT_MAP_JSON", "{}") or "{}")
except Exception:
    IDP_ISSUER_TENANT_MAP = {}

_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b")

app = FastAPI(title="Cymbal Part 1 — Pattern A Pooled Runtime", docs_url=None, redoc_url=None)
_LOCAL_BULKHEAD = TenantSlidingWindowBulkhead(rpm_limit=RPM_LIMIT)
_AUTH_REQUEST = google_auth_requests.Request()
_FIRESTORE_CLIENT: firestore.Client | None = None
_BQ_CLIENT: bigquery.Client | None = None


def _get_firestore_client() -> firestore.Client:
    global _FIRESTORE_CLIENT
    if _FIRESTORE_CLIENT is None:
        _FIRESTORE_CLIENT = firestore.Client(project=PROJECT_ID, database=FIRESTORE_DB)
    return _FIRESTORE_CLIENT


def _get_bq_client() -> bigquery.Client:
    global _BQ_CLIENT
    if _BQ_CLIENT is None:
        _BQ_CLIENT = bigquery.Client(project=PROJECT_ID)
    return _BQ_CLIENT


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    resp: Response = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Content-Security-Policy"] = "default-src 'none'"
    resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return resp


class PooledQueryRequest(BaseModel):
    tenant_id: str | None = Field(default=None, min_length=2, max_length=40)
    tier: str = Field(default="STANDARD", pattern="^(STANDARD|ENTERPRISE)$")
    requested_max_output_tokens: int = Field(default=16000, ge=256, le=64000)
    prompt: str | None = Field(default=None, max_length=1200)


def _redis_incr_window(redis_key: str, ttl_sec: int = 65) -> int:
    """Zero-dependency RESP atomic INCR + EXPIRE for Memorystore for Redis bulkheads."""
    def _resp_cmd(*args: str) -> bytes:
        parts = [f"*{len(args)}\r\n".encode("ascii")]
        for a in args:
            b = a.encode("utf-8")
            parts.append(f"${len(b)}\r\n".encode("ascii") + b + b"\r\n")
        return b"".join(parts)

    with socket.create_connection((REDIS_HOST, REDIS_PORT), timeout=2.0) as sock:
        if REDIS_AUTH:
            sock.sendall(_resp_cmd("AUTH", REDIS_AUTH))
            auth_reply = sock.recv(256)
            if not auth_reply.startswith(b"+OK"):
                raise RuntimeError("Redis AUTH rejected")
        sock.sendall(_resp_cmd("INCR", redis_key))
        raw = sock.recv(256).decode("ascii", errors="replace").strip()
        if not raw.startswith(":"):
            raise RuntimeError(f"Unexpected Redis INCR reply: {raw}")
        count = int(raw[1:])
        if count == 1:
            sock.sendall(_resp_cmd("EXPIRE", redis_key, str(ttl_sec)))
            sock.recv(128)
        return count


def _enforce_distributed_rpm_bulkhead(caller_key: str, tenant_id: str) -> dict[str, Any]:
    """Per-(verified-caller, tenant) fixed-minute atomic bulkhead (Redis -> Firestore -> in-memory)."""
    scoped_bucket_key = f"{caller_key}_{tenant_id}"
    minute_bucket = int(time.time() // 60)

    if REDIS_HOST:
        redis_key = f"cymbal:rpm:{scoped_bucket_key}:{minute_bucket}"
        count = _redis_incr_window(redis_key, ttl_sec=65)
        if count > RPM_LIMIT:
            raise HTTPException(
                status_code=429,
                detail={"code": "HOP3_TENANT_RPM_BULKHEAD", "tenant_id": tenant_id, "rpm_limit": RPM_LIMIT},
                headers={"Retry-After": "15"},
            )
        return {"backend": "memorystore_redis", "count": count, "limit": RPM_LIMIT}

    if FIRESTORE_DB and PROJECT_ID:
        doc_id = f"{scoped_bucket_key}_{minute_bucket}"
        fs = _get_firestore_client()
        doc_ref = fs.collection("tenant_rpm_windows").document(doc_id)

        @firestore.transactional
        def _increment(txn):
            snap = doc_ref.get(transaction=txn)
            curr = int(snap.to_dict().get("count", 0)) if snap.exists else 0
            if curr >= RPM_LIMIT:
                return False, curr
            txn.set(doc_ref, {"tenant_id": tenant_id, "bucket": minute_bucket, "count": curr + 1})
            return True, curr + 1

        allowed, count = _increment(fs.transaction())
        if not allowed:
            raise HTTPException(
                status_code=429,
                detail={"code": "HOP3_TENANT_RPM_BULKHEAD", "tenant_id": tenant_id, "rpm_limit": RPM_LIMIT},
                headers={"Retry-After": "15"},
            )
        return {"backend": "firestore", "count": count, "limit": RPM_LIMIT}

    verdict = _LOCAL_BULKHEAD.check_and_record(scoped_bucket_key)
    if not verdict.allowed:
        raise HTTPException(
            status_code=429,
            detail={"code": "HOP3_TENANT_RPM_BULKHEAD", "tenant_id": tenant_id, "rpm_limit": verdict.limit},
            headers={"Retry-After": str(verdict.retry_after_sec)},
        )
    return {"backend": "in_memory", "count": verdict.current_count, "limit": verdict.limit}


def _verify_authenticated_request(request: Request) -> tuple[str, dict[str, Any]]:
    """Require and cryptographically verify a Google OIDC Bearer token; return (caller_key, claims)."""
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
            claims = dict(google_id_token.verify_oauth2_token(raw_token, _AUTH_REQUEST, audience=OIDC_AUDIENCE))
        except Exception as exc:
            LOGGER.warning("Rejected invalid OIDC Bearer token: %s", type(exc).__name__)
            raise HTTPException(status_code=401, detail="Invalid or expired Bearer OIDC token.") from exc
        principal = str(claims.get("sub") or claims.get("email") or "").strip()
        if not principal:
            raise HTTPException(status_code=401, detail="OIDC token missing subject claim.")
    else:
        claims = {"sub": raw_token}
        principal = raw_token
    return hashlib.sha256(principal.encode("utf-8")).hexdigest()[:16], claims


def _resolve_verified_tenant(req_tenant_id: str | None, claims: dict[str, Any]) -> tuple[str, str]:
    """Resolve tenant_id from verified OIDC/Identity Platform claims (strict in prod; sandbox fallback when off)."""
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
            raise HTTPException(
                status_code=403,
                detail={"code": "TENANT_CLAIM_MISMATCH", "message": "Request body tenant_id does not match verified JWT claim."},
            )
        return vt, "verified_jwt_claim"

    if STRICT_JWT_TENANT_BINDING:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "MISSING_VERIFIED_TENANT_CLAIM",
                "message": "STRICT_JWT_TENANT_BINDING=true requires a verified tenant_id/IdP issuer claim (raw body tenant_id rejected).",
            },
        )

    if not req_tenant_id:
        raise HTTPException(status_code=400, detail="tenant_id required when STRICT_JWT_TENANT_BINDING is disabled.")
    return validate_tenant_id(req_tenant_id), "sandbox_body_param"


def _call_vertex_gemini_grounded(tenant: str, prompt: str, rows: list[dict[str, Any]], max_tokens: int) -> dict[str, Any]:
    """Opt-in live Vertex AI Gemini completion grounded strictly on tenant-isolated rows."""
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    creds.refresh(_AUTH_REQUEST)
    context_lines = [
        f"- {r.get('entity_id')}: {r.get('domain')} | {r.get('record_summary')} ({r.get('classification')})"
        for r in rows[:10]
    ]
    full_prompt = (
        f"You are Cymbal CloudOps assistant for tenant '{tenant}'. Answer concisely in 1-2 sentences using ONLY "
        f"the authorized records below. Never reference any other tenant or output PII.\n"
        f"Authorized records:\n" + ("\n".join(context_lines) or "(none)") + f"\n\nUser query: {prompt}"
    )
    payload = {
        "contents": [{"role": "user", "parts": [{"text": full_prompt}]}],
        "generationConfig": {
            "maxOutputTokens": min(max_tokens, 512),
            "temperature": 0.1,
            "thinkingConfig": {"thinkingBudget": 0},
        },
    }
    headers = {"Authorization": f"Bearer {creds.token}", "Content-Type": "application/json"}
    residency_loc = "us" if REGION.startswith("us-") else ("eu" if REGION.startswith("europe-") else REGION)
    candidates = [(residency_loc, VERTEX_MODEL), ("global", VERTEX_MODEL), (REGION, VERTEX_MODEL)]
    seen: set[tuple[str, str]] = set()
    last_err = "unknown"
    with httpx.Client(timeout=20.0) as http:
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
    raise HTTPException(status_code=502, detail={"code": "HOP3_VERTEX_AI_UNAVAILABLE", "last_error": last_err})


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "pattern-a-pooled",
        "rpm_limit": RPM_LIMIT,
        "security_posture": {
            "strict_jwt_tenant_binding": STRICT_JWT_TENANT_BINDING,
            "bulkhead_backend": "memorystore_redis" if REDIS_HOST else ("firestore" if FIRESTORE_DB else "in_memory"),
            "ingress_mode": CLOUD_RUN_INGRESS,
            "live_gemini_enabled": ENABLE_LIVE_GEMINI,
        },
    }


@app.post("/v1/pooled/query")
def query_pooled_tenant_rows(
    req: PooledQueryRequest,
    request: Request,
) -> dict[str, Any]:
    caller_key, claims = _verify_authenticated_request(request)

    try:
        tenant, tenant_source = _resolve_verified_tenant(req.tenant_id, claims)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid tenant_id format.")

    bulkhead = _enforce_distributed_rpm_bulkhead(caller_key, tenant)
    clamped_tokens = clamp_output_tokens(req.tier, req.requested_max_output_tokens)

    bq = _get_bq_client()
    sql = f"""
        SELECT entity_id, tenant_id, domain, record_summary, classification
        FROM `{PROJECT_ID}.{BQ_DATASET}.{BQ_TABLE}`
        WHERE tenant_id = @tenant_id
        ORDER BY entity_id
    """
    job_cfg = bigquery.QueryJobConfig(
        query_parameters=[bigquery.ScalarQueryParameter("tenant_id", "STRING", tenant)]
    )
    rows = [dict(row.items()) for row in bq.query(sql, job_config=job_cfg).result()]

    if not verify_zero_cross_tenant_leakage(tenant, rows):
        LOGGER.error("Cross-tenant row detected for tenant=%s", tenant)
        raise HTTPException(status_code=500, detail="Tenant isolation invariant failed closed.")

    llm_inference: dict[str, Any] = {"mode": "deterministic_control_plane_proof"}
    if ENABLE_LIVE_GEMINI and req.prompt:
        llm_inference = _call_vertex_gemini_grounded(tenant, req.prompt, rows, clamped_tokens)

    return {
        "status": "ALLOW",
        "topology": "PATTERN_A_POOLED",
        "tenant_id": tenant,
        "tenant_binding_source": tenant_source,
        "clamped_max_output_tokens": clamped_tokens,
        "bulkhead": bulkhead,
        "row_count": len(rows),
        "rows": rows,
        "llm_inference": llm_inference,
    }
