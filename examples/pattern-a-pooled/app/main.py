"""Blog 2 (WS2) — Live Pattern A Pooled Runtime (BigQuery Parameterized RLS + Firestore RPM Bulkhead)."""
from __future__ import annotations

import hashlib
import logging
import os
import time
from typing import Any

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
LOGGER = logging.getLogger("cymbal.blog02")

PROJECT_ID = os.environ.get("GCP_PROJECT_ID", "")
BQ_DATASET = os.environ.get("BQ_DATASET", "")
BQ_TABLE = os.environ.get("BQ_TABLE", "pooled_rls_entities")
FIRESTORE_DB = os.environ.get("FIRESTORE_DB", "")
RPM_LIMIT = int(os.environ.get("RPM_LIMIT_PER_TENANT", "5"))
OIDC_AUDIENCE = os.environ.get("OIDC_AUDIENCE", "").strip() or None
# Starter-demo toggle: set VERIFY_OIDC_IN_APP=0 only for offline unit tests lacking Google JWKS reachability.
VERIFY_OIDC_IN_APP = os.environ.get("VERIFY_OIDC_IN_APP", "1").strip() != "0"

app = FastAPI(title="Cymbal WS2 — Pattern A Pooled Runtime", docs_url=None, redoc_url=None)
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
    tenant_id: str = Field(..., min_length=2, max_length=40)
    tier: str = Field(default="STANDARD", pattern="^(STANDARD|ENTERPRISE)$")
    requested_max_output_tokens: int = Field(default=16000, ge=256, le=64000)


def _enforce_distributed_rpm_bulkhead(caller_key: str, tenant_id: str) -> dict[str, Any]:
    """Per-(verified-caller, tenant) fixed-minute atomic bulkhead in Firestore.

    Scoping the key by verified caller principal prevents one authenticated caller from
    spoofing another tenant's ID in this minimal starter demo to exhaust their quota.
    NOTE: Single-document Firestore transactions fit low-RPM demos; high-RPS production
    workloads should use Memorystore for Redis atomic Lua token buckets (or sharded counters).
    """
    scoped_bucket_key = f"{caller_key}_{tenant_id}"
    if FIRESTORE_DB and PROJECT_ID:
        minute_bucket = int(time.time() // 60)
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


def _verify_authenticated_request(request: Request) -> str:
    """Require and cryptographically verify a Google OIDC Bearer token; return stable hashed caller key.

    Cloud Run's IAM front-end strips/redacts transport auth headers (`X-Serverless-Authorization` /
    `Authorization`) after verifying `roles/run.invoker`, so callers pass the intact signed OIDC
    token for app-layer cryptographic verification in `X-App-Authorization` (falling back to
    `Authorization` / `X-Serverless-Authorization` for local or gateway-fronted deployments).
    In multi-tenant production, bind tenant_id strictly from a signed ctx+jwt claim minted by the
    API Ingress / SaaS Service Endpoint PDP rather than accepting req.tenant_id.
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
    else:
        principal = raw_token
    return hashlib.sha256(principal.encode("utf-8")).hexdigest()[:16]


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "service": "pattern-a-pooled", "rpm_limit": RPM_LIMIT}


@app.post("/v1/pooled/query")
def query_pooled_tenant_rows(
    req: PooledQueryRequest,
    request: Request,
) -> dict[str, Any]:
    caller_key = _verify_authenticated_request(request)

    try:
        tenant = validate_tenant_id(req.tenant_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid tenant_id format.")

    bulkhead = _enforce_distributed_rpm_bulkhead(caller_key, tenant)
    clamped_tokens = clamp_output_tokens(req.tier, req.requested_max_output_tokens)

    # Parameterized BigQuery SQL paired with native BigQuery Row Access Policy on pooled_sa.
    # Note: BigQuery RAP FILTER USING identifies callers via SESSION_USER() (IAM principal),
    # so single-SA 1,000+-tenant pools isolate via per-tenant datasets or gateway-enforced
    # parameterized queries, while per-tenant SA cells/silos can use lookup-table RAPs.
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

    # Fail-closed defense-in-depth verification
    if not verify_zero_cross_tenant_leakage(tenant, rows):
        LOGGER.error("Cross-tenant row detected for tenant=%s", tenant)
        raise HTTPException(status_code=500, detail="Tenant isolation invariant failed closed.")

    return {
        "status": "ALLOW",
        "topology": "PATTERN_A_POOLED",
        "tenant_id": tenant,
        "clamped_max_output_tokens": clamped_tokens,
        "bulkhead": bulkhead,
        "row_count": len(rows),
        "rows": rows,
    }
