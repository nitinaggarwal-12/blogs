"""Part 4 (Decision Guide) — Authenticated Multi-Agent A2A + MCP + Zero-PII BigQuery Telemetry Starter.

Demonstrates fail-closed multi-hop delegation:
  1. Cryptographic OIDC Bearer verification via `google.oauth2.id_token.verify_oauth2_token()`.
  2. Signed `ctx+jwt` propagation (`X-Tenant-Context`) so downstream A2A specialist and MCP tool
     gateway derive `tenant_id` strictly from verified token claims — never trusting raw body fields.
  3. Spec-valid A2A discovery (`/.well-known/agent-card.json`) with zero tenant leakage +
     authenticated extended AgentCard (`/v1/a2a/extended-card`).
"""
from __future__ import annotations

import logging
import os
from typing import Any

import google.auth.transport.requests
import google.oauth2.id_token
import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from google.cloud import bigquery
from pydantic import BaseModel, Field

from core import (
    authorize_mcp_tool_call,
    build_a2a_agent_card,
    build_extended_agent_card,
    build_zero_pii_telemetry_row,
    mint_signed_context_token,
    validate_tenant_id,
    verify_signed_context_token,
)

logging.basicConfig(level=logging.INFO)
LOGGER = logging.getLogger("cymbal.part4.a2a")

TRIAD_ROLE = os.environ.get("TRIAD_ROLE", "a2a_orchestrator")
PROJECT_ID = os.environ.get("GCP_PROJECT_ID", "")
A2A_SPECIALIST_URL = os.environ.get("A2A_SPECIALIST_URL", "")
MCP_GATEWAY_URL = os.environ.get("MCP_GATEWAY_URL", "")
BQ_DATASET = os.environ.get("BQ_DATASET", "")
BQ_TABLE = os.environ.get("BQ_TABLE", "otel_finops_chargeback")
CTX_SIGNING_SECRET = os.environ.get("CTX_SIGNING_SECRET", "")
EXPECTED_OIDC_AUDIENCE = os.environ.get("EXPECTED_OIDC_AUDIENCE", "")

_AUTH_REQ = google.auth.transport.requests.Request()

app = FastAPI(title=f"Cymbal Part 4 — Multi-Agent A2A & MCP ({TRIAD_ROLE})", docs_url=None, redoc_url=None)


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


def _record_telemetry_row(row: dict[str, Any]) -> bool:
    if not (PROJECT_ID and BQ_DATASET and BQ_TABLE):
        return False
    bq = bigquery.Client(project=PROJECT_ID)
    table_ref = f"{PROJECT_ID}.{BQ_DATASET}.{BQ_TABLE}"
    errors = bq.insert_rows_json(table_ref, [row])
    if errors:
        LOGGER.error("BigQuery telemetry insert errors: %s", errors)
        return False
    return True


def _verify_authenticated_request(request: Request) -> dict[str, Any]:
    """Cryptographically verify incoming Google Cloud OIDC Bearer token.

    Reads X-App-Authorization first because Cloud Run GFE strips transport Authorization
    after IAM checks; falls back to Authorization / X-Serverless-Authorization.
    """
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
    """Fail-closed verification of propagated X-Tenant-Context signed ctx+jwt."""
    raw_ctx = request.headers.get("x-tenant-context") or ""
    try:
        return verify_signed_context_token(
            raw_ctx,
            signing_secret=CTX_SIGNING_SECRET,
            expected_audience=expected_audience,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "role": TRIAD_ROLE}


@app.get("/.well-known/agent-card.json")
def agent_card(request: Request) -> dict[str, Any]:
    """Spec-valid public A2A discovery card (zero tenant names or private allowlists)."""
    return build_a2a_agent_card(str(request.base_url).rstrip("/"))


@app.get("/v1/a2a/extended-card")
def extended_agent_card(request: Request) -> dict[str, Any]:
    """Authenticated A2A GetExtendedAgentCard filtered strictly by verified ctx+jwt tenant_id."""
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
    if req.tenant_id and validate_tenant_id(req.tenant_id) != verified_tenant:
        raise HTTPException(
            status_code=403,
            detail={"code": "TENANT_CLAIM_MISMATCH", "message": "Request body tenant_id does not match verified ctx+jwt."},
        )
    decision = authorize_mcp_tool_call(verified_tenant, req.mcp_tool)
    if not decision.allowed:
        raise HTTPException(status_code=decision.http_status, detail={"code": decision.code, "message": decision.detail})
    return {
        "status": "ALLOW",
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
    if req.tenant_id and validate_tenant_id(req.tenant_id) != verified_tenant:
        raise HTTPException(
            status_code=403,
            detail={"code": "TENANT_CLAIM_MISMATCH", "message": "Request body tenant_id does not match verified ctx+jwt."},
        )
    id_token = _fetch_oidc_id_token(MCP_GATEWAY_URL)
    mcp_ctx_jwt = mint_signed_context_token(
        tenant_id=verified_tenant,
        user_principal=str(ctx_claims.get("sub", "")),
        agent_id="cymbal-enterprise-specialist",
        audience="mcp://cymbal/tool-gateway",
        signing_secret=CTX_SIGNING_SECRET,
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
        raise HTTPException(status_code=mcp_res.status_code, detail=mcp_res.json().get("detail", "MCP tool call denied."))
    return {
        "status": "COMPLETED",
        "specialist": "cymbal-enterprise-specialist",
        "verified_tenant_id": verified_tenant,
        "mcp_response": mcp_res.json(),
    }


@app.post("/v1/triad/execute")
def orchestrator_execute(
    req: TriadTaskRequest,
    request: Request,
) -> dict[str, Any]:
    oidc_claims = _verify_authenticated_request(request)
    # In production, tenant_id derives exclusively from the customer's BYO IdP issuer/claim binding.
    # For single-project CLI verification (`verify.sh`), if X-Tenant-Context is absent, bind the
    # verified OIDC principal to a freshly minted ctx+jwt before crossing any downstream A2A hop.
    if request.headers.get("x-tenant-context"):
        verified_ctx = _verify_signed_ctx(request, expected_audience="agent://cymbal/root-orchestrator")
        tenant = verified_ctx["tenant_id"]
    elif req.tenant_id:
        tenant = validate_tenant_id(req.tenant_id)
    else:
        raise HTTPException(status_code=400, detail="Missing verified X-Tenant-Context or tenant_id.")

    user_principal = str(oidc_claims.get("email") or oidc_claims.get("sub"))
    specialist_ctx_jwt = mint_signed_context_token(
        tenant_id=tenant,
        user_principal=user_principal,
        agent_id="cymbal-root-orchestrator",
        audience="agent://cymbal/enterprise-specialist",
        signing_secret=CTX_SIGNING_SECRET,
    )
    id_token = _fetch_oidc_id_token(A2A_SPECIALIST_URL)
    with httpx.Client(timeout=20.0) as http:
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

    telemetry_row = build_zero_pii_telemetry_row(
        tenant_id=tenant,
        prompt=req.prompt,
        mcp_tool=req.mcp_tool,
        http_status=task_res.status_code,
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
        "discovered_agent_card": card_res.json().get("name") if card_res.status_code == 200 else "unknown",
        "extended_card_skills": [s["id"] for s in (ext_card_res.json().get("skills", []) if ext_card_res.status_code == 200 else [])],
        "a2a_result": task_res.json(),
        "zero_pii_telemetry": {
            "bq_recorded": bq_written,
            "trace_id": telemetry_row["trace_id"],
            "prompt_sha256": telemetry_row["prompt_sha256"],
            "input_tokens": telemetry_row["input_tokens"],
            "cached_tokens": telemetry_row["cached_tokens"],
        },
    }
