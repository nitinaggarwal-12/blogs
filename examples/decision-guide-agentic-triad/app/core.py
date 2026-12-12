"""Pure-Python Part 4 Multi-Agent A2A + MCP + Zero-PII Telemetry core logic.

Implements:
  - Spec-valid A2A v0.3/v1.0 AgentCard (`securitySchemes` + `security` + `capabilities.extendedAgentCard`)
    with zero tenant names exposed on unauthenticated discovery cards.
  - Authenticated extended AgentCard filtered strictly by verified `tenant_id`.
  - Signed `ctx+jwt` context envelope (`HS256` for this self-contained starter; production swaps to
    Cloud KMS asymmetric `ES256` where downstream services verify with public keys only).
  - Tenant-scoped MCP tool authorization & Zero-PII SHA-256 BigQuery telemetry (zero hardcoded
    token counts or fabricated USD pricing).
"""
from __future__ import annotations

import base64
import datetime
import hashlib
import hmac
import json
import re
import time
import uuid
from dataclasses import dataclass
from typing import Any

TENANT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,39}$")

# MCP Tool Entitlement Registry (in production, evaluated via Agent Registry + Egress Agent Gateway)
MCP_TOOL_ACL: dict[str, dict[str, Any]] = {
    "cymbal-shared-telemetry": {
        "allowed_tenants": {"finvault", "retailstream", "globex"},
        "scope": "telemetry:read",
        "skill_id": "shared-telemetry",
        "skill_name": "Shared Platform Telemetry",
        "skill_description": "Inspect shared service health and latency metrics for the authenticated tenant.",
    },
    "finvault-wire-ledger": {
        "allowed_tenants": {"finvault"},
        "scope": "compliance:wire:read",
        "skill_id": "regulatory-compliance-check",
        "skill_name": "Regulatory Settlement Compliance Check",
        "skill_description": "Evaluate settlement anomaly impact under tenant-entitled compliance rules.",
    },
    "retailstream-pos-inventory": {
        "allowed_tenants": {"retailstream"},
        "scope": "retail:pos:read",
        "skill_id": "retail-pos-diagnostics",
        "skill_name": "POS Inventory Diagnostics",
        "skill_description": "Diagnose point-of-sale checkout latency and inventory sync status.",
    },
}


@dataclass(frozen=True)
class McpAuthDecision:
    allowed: bool
    http_status: int
    code: str
    detail: str


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(val: str) -> bytes:
    pad = "=" * ((4 - len(val) % 4) % 4)
    return base64.urlsafe_b64decode(val + pad)


def validate_tenant_id(tenant_id: str) -> str:
    cleaned = str(tenant_id or "").strip().lower()
    if not TENANT_ID_RE.fullmatch(cleaned):
        raise ValueError("Invalid tenant_id format")
    return cleaned


def mint_signed_context_token(
    *,
    tenant_id: str,
    user_principal: str,
    agent_id: str,
    audience: str,
    signing_secret: str,
    ttl_seconds: int = 300,
) -> str:
    """Mint a short-lived signed `ctx+jwt` envelope binding Tenant ∩ User ∩ Agent.

    Note: This zero-KMS-fee starter signs with HMAC-SHA256 using a Terraform-generated
    secret; production deployments sign with Cloud KMS asymmetric `ES256` (`EC_SIGN_P256_SHA256`)
    so downstream A2A/MCP services verify with public keys only.
    """
    if not signing_secret or len(signing_secret) < 16:
        raise ValueError("CTX_SIGNING_SECRET must be >= 16 characters")
    vt = validate_tenant_id(tenant_id)
    now = int(time.time())
    header = {"alg": "HS256", "typ": "ctx+jwt"}
    payload = {
        "tenant_id": vt,
        "sub": str(user_principal).strip() or "unknown",
        "agent_id": str(agent_id).strip(),
        "aud": str(audience).strip(),
        "jti": f"ctx-{uuid.uuid4().hex[:16]}",
        "iat": now,
        "exp": now + int(ttl_seconds),
    }
    signing_input = f"{_b64url_encode(json.dumps(header, separators=(',', ':')).encode())}.{_b64url_encode(json.dumps(payload, separators=(',', ':')).encode())}"
    sig = hmac.new(signing_secret.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256).digest()
    return f"{signing_input}.{_b64url_encode(sig)}"


def verify_signed_context_token(
    token: str,
    *,
    signing_secret: str,
    expected_audience: str = "",
) -> dict[str, Any]:
    """Fail-closed verification of `ctx+jwt` signature, expiry, tenant format, and audience."""
    if not token or not signing_secret:
        raise PermissionError("Missing signed ctx+jwt or verifier secret")
    parts = token.strip().split(".")
    if len(parts) != 3:
        raise PermissionError("Malformed ctx+jwt structure")
    signing_input = f"{parts[0]}.{parts[1]}".encode("ascii")
    expected_sig = hmac.new(signing_secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    try:
        actual_sig = _b64url_decode(parts[2])
        header = json.loads(_b64url_decode(parts[0]).decode("utf-8"))
        payload = json.loads(_b64url_decode(parts[1]).decode("utf-8"))
    except Exception as exc:
        raise PermissionError(f"Unparseable ctx+jwt: {exc}") from exc
    if not hmac.compare_digest(actual_sig, expected_sig):
        raise PermissionError("Invalid ctx+jwt cryptographic signature")
    if header.get("typ") != "ctx+jwt":
        raise PermissionError("Unexpected JWT typ (expected ctx+jwt)")
    now = int(time.time())
    if int(payload.get("exp", 0)) < now:
        raise PermissionError("Expired ctx+jwt token")
    if expected_audience and payload.get("aud") != expected_audience:
        raise PermissionError("ctx+jwt audience mismatch")
    payload["tenant_id"] = validate_tenant_id(str(payload.get("tenant_id", "")))
    return payload


def authorize_mcp_tool_call(verified_tenant_id: str, tool_name: str) -> McpAuthDecision:
    """Enforce per-tenant tool entitlement using ONLY the verified tenant claim."""
    vt = validate_tenant_id(verified_tenant_id)
    meta = MCP_TOOL_ACL.get(tool_name)
    if meta is None:
        return McpAuthDecision(False, 404, "MCP_TOOL_NOT_FOUND", "Requested MCP tool is not registered.")
    if vt not in meta["allowed_tenants"]:
        return McpAuthDecision(
            allowed=False,
            http_status=403,
            code="MCP_TENANT_SCOPE_DENIED",
            detail="Verified caller tenant is not entitled to invoke this downstream MCP tool.",
        )
    return McpAuthDecision(True, 200, "MCP_ALLOW", f"Authorized scope {meta['scope']}.")


def build_a2a_agent_card(service_url: str) -> dict[str, Any]:
    """Build spec-valid A2A v0.3/v1.0 /.well-known/agent-card.json discovery card.

    Intentionally exposes ONLY generic public metadata and OpenAPI-style `securitySchemes`
    plus `capabilities.extendedAgentCard = true`. Zero tenant names or private allowlists
    appear in the discovery card; tenant-entitled skills are returned strictly after
    authenticated `GetExtendedAgentCard` (`GET /v1/a2a/extended-card`).
    """
    return {
        "protocolVersion": "0.3.0",
        "name": "cymbal-enterprise-specialist",
        "description": "Multi-tenant specialist agent enforcing verified OIDC + ctx+jwt delegation to MCP tools.",
        "url": service_url,
        "version": "1.0.0",
        "capabilities": {
            "streaming": False,
            "pushNotifications": False,
            "extendedAgentCard": True,
        },
        "securitySchemes": {
            "googleOidc": {
                "type": "http",
                "scheme": "bearer",
                "bearerFormat": "JWT",
                "description": "Google Cloud Run OIDC workload identity token.",
            },
            "tenantContextJwt": {
                "type": "apiKey",
                "in": "header",
                "name": "X-Tenant-Context",
                "description": "Signed short-lived ctx+jwt binding verified Tenant, User, and Agent claims.",
            },
        },
        "security": [
            {"googleOidc": [], "tenantContextJwt": []},
        ],
        "defaultInputModes": ["application/json", "text/plain"],
        "defaultOutputModes": ["application/json", "text/plain"],
        "skills": [
            {
                "id": "shared-telemetry",
                "name": "Shared Platform Telemetry",
                "description": "Inspect shared service health and latency metrics for the authenticated tenant.",
                "tags": ["sre", "telemetry", "shared"],
            }
        ],
    }


def build_extended_agent_card(service_url: str, verified_tenant_id: str) -> dict[str, Any]:
    """Build authenticated extended A2A AgentCard listing ONLY skills entitled to verified_tenant_id."""
    vt = validate_tenant_id(verified_tenant_id)
    card = build_a2a_agent_card(service_url)
    entitled_skills = []
    for tool_name, meta in MCP_TOOL_ACL.items():
        if vt in meta["allowed_tenants"]:
            entitled_skills.append(
                {
                    "id": meta["skill_id"],
                    "name": meta["skill_name"],
                    "description": meta["skill_description"],
                    "tags": [meta["scope"].split(":")[0], "entitled"],
                }
            )
    card["skills"] = entitled_skills
    return card


def der_to_p1363_es256(der_sig: bytes) -> bytes:
    """Convert Cloud KMS EC_SIGN_P256_SHA256 ASN.1 DER (r, s) signature to 64-byte IEEE P1363 r||s."""
    if len(der_sig) < 8 or der_sig[0] != 0x30:
        raise ValueError("Invalid ASN.1 DER ECDSA signature: missing SEQUENCE tag")
    idx = 2 + (der_sig[1] & 0x7F) if (der_sig[1] & 0x80) else 2

    def _read_int(pos: int) -> tuple[bytes, int]:
        if pos >= len(der_sig) or der_sig[pos] != 0x02:
            raise ValueError("Invalid ASN.1 DER ECDSA signature: missing INTEGER tag")
        length = der_sig[pos + 1]
        start = pos + 2
        end = start + length
        val = der_sig[start:end].lstrip(b"\x00")
        if len(val) > 32:
            raise ValueError("ECDSA P-256 integer exceeds 32 bytes")
        return val.rjust(32, b"\x00"), end

    r_bytes, next_pos = _read_int(idx)
    s_bytes, _ = _read_int(next_pos)
    return r_bytes + s_bytes


def p1363_to_der_es256(raw_sig: bytes) -> bytes:
    """Convert 64-byte IEEE P1363 r||s signature to ASN.1 DER for standard ECDSA P-256 verification."""
    if len(raw_sig) != 64:
        raise ValueError("ES256 raw signature must be exactly 64 bytes")

    def _enc_int(b: bytes) -> bytes:
        trimmed = b.lstrip(b"\x00") or b"\x00"
        if trimmed[0] & 0x80:
            trimmed = b"\x00" + trimmed
        return bytes([0x02, len(trimmed)]) + trimmed

    body = _enc_int(raw_sig[:32]) + _enc_int(raw_sig[32:])
    return bytes([0x30, len(body)]) + body


def build_es256_context_signing_input(
    *,
    tenant_id: str,
    user_principal: str,
    agent_id: str,
    audience: str,
    kid: str,
    ttl_seconds: int = 300,
) -> tuple[str, dict[str, Any]]:
    vt = validate_tenant_id(tenant_id)
    now = int(time.time())
    header = {"alg": "ES256", "typ": "ctx+jwt", "kid": kid}
    payload = {
        "tenant_id": vt,
        "sub": str(user_principal).strip() or "unknown",
        "agent_id": str(agent_id).strip(),
        "aud": str(audience).strip(),
        "jti": f"ctx-{uuid.uuid4().hex[:16]}",
        "iat": now,
        "exp": now + int(ttl_seconds),
    }
    signing_input = f"{_b64url_encode(json.dumps(header, separators=(',', ':')).encode())}.{_b64url_encode(json.dumps(payload, separators=(',', ':')).encode())}"
    return signing_input, payload


def verify_es256_context_token(
    token: str,
    *,
    public_key_pem: bytes | str,
    expected_audience: str = "",
) -> dict[str, Any]:
    """Fail-closed asymmetric ES256 verification using ONLY the Cloud KMS public key PEM."""
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    if not token or token.count(".") != 2:
        raise PermissionError("Malformed ES256 ctx+jwt")
    hdr_b, pay_b, sig_b = token.strip().split(".")
    try:
        header = json.loads(_b64url_decode(hdr_b).decode("utf-8"))
        payload = json.loads(_b64url_decode(pay_b).decode("utf-8"))
        der_sig = p1363_to_der_es256(_b64url_decode(sig_b))
    except Exception as exc:
        raise PermissionError(f"Unparseable ES256 ctx+jwt: {exc}") from exc

    if header.get("alg") != "ES256" or header.get("typ") != "ctx+jwt":
        raise PermissionError("Unexpected JWT alg/typ (expected ES256 + ctx+jwt)")
    pem_bytes = public_key_pem.encode("utf-8") if isinstance(public_key_pem, str) else public_key_pem
    pub_key = serialization.load_pem_public_key(pem_bytes)
    try:
        pub_key.verify(der_sig, f"{hdr_b}.{pay_b}".encode("ascii"), ec.ECDSA(hashes.SHA256()))
    except Exception as exc:
        raise PermissionError("Invalid ES256 ctx+jwt cryptographic signature") from exc

    if int(payload.get("exp", 0)) < int(time.time()):
        raise PermissionError("Expired ES256 ctx+jwt token")
    if expected_audience and payload.get("aud") != expected_audience:
        raise PermissionError("ES256 ctx+jwt audience mismatch")
    payload["tenant_id"] = validate_tenant_id(str(payload.get("tenant_id", "")))
    return payload


def build_zero_pii_telemetry_row(
    tenant_id: str,
    prompt: str,
    mcp_tool: str,
    http_status: int,
    agent_id: str = "cymbal-enterprise-specialist",
    cached_tokens: int = 0,
    actual_input_tokens: int | None = None,
) -> dict[str, Any]:
    """Construct zero-PII BigQuery OpenTelemetry record (SHA-256 prompt hash, actual or estimated tokens, zero raw PII)."""
    vt = validate_tenant_id(tenant_id)
    input_tokens = int(actual_input_tokens) if (actual_input_tokens is not None and actual_input_tokens > 0) else max(1, (len((prompt or "").strip()) + 3) // 4)
    return {
        "trace_id": f"tr-{uuid.uuid4().hex[:12]}",
        "tenant_id": vt,
        "agent_id": str(agent_id)[:80],
        "prompt_sha256": hashlib.sha256((prompt or "").encode("utf-8")).hexdigest(),
        "input_tokens": int(input_tokens),
        "cached_tokens": int(max(0, cached_tokens)),
        "mcp_tool": str(mcp_tool)[:80],
        "http_status": int(http_status),
        "recorded_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
