"""Pure-Python Pattern C Dynamic Hybrid Router, Atomic Route Cutover & RFC 7515 / RFC 7518 §3.4 ES256 ctx+jwt.

Scope: this starter executes ONE migration phase, the atomic Firestore route flip
(ATOMIC_CUTOVER). The data shadow-sync and drain/verify phases described in the Part 3
blog are design guidance for production migrations and are not implemented here.
"""
from __future__ import annotations

import base64
import copy
import json
import re
import time
import uuid
from dataclasses import dataclass
from typing import Any

TENANT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,39}$")


@dataclass(frozen=True)
class CutoverPlan:
    tenant_id: str
    previous_version: int
    next_version: int
    phases: list[str]
    next_route: dict[str, Any]


def validate_tenant_id(tenant_id: str) -> str:
    cleaned = str(tenant_id or "").strip().lower()
    if not TENANT_ID_RE.fullmatch(cleaned):
        raise ValueError("Invalid tenant_id format")
    return cleaned


def _b64u_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64u_decode(val: str) -> bytes:
    pad = "=" * ((4 - len(val) % 4) % 4)
    return base64.urlsafe_b64decode(val + pad)


def der_to_p1363_es256(der_sig: bytes) -> bytes:
    """Convert ASN.1 DER ECDSA P-256 (r, s) signature to 64-byte IEEE P1363 raw r||s per RFC 7515 / RFC 7518 §3.4 ES256."""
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
    """Convert 64-byte IEEE P1363 r||s ES256 signature to ASN.1 DER for standard ECDSA verification."""
    if len(raw_sig) != 64:
        raise ValueError("ES256 raw signature must be exactly 64 bytes")

    def _enc_int(b: bytes) -> bytes:
        trimmed = b.lstrip(b"\x00") or b"\x00"
        if trimmed[0] & 0x80:
            trimmed = b"\x00" + trimmed
        return bytes([0x02, len(trimmed)]) + trimmed

    body = _enc_int(raw_sig[:32]) + _enc_int(raw_sig[32:])
    return bytes([0x30, len(body)]) + body


def build_es256_ctx_signing_input(
    *,
    tenant_id: str,
    sub: str,
    kid: str,
    audience: str = "pattern-c://cymbal/backend",
    ttl_seconds: int = 300,
) -> tuple[str, dict[str, Any]]:
    vt = validate_tenant_id(tenant_id)
    now = int(time.time())
    hdr = {"alg": "ES256", "typ": "ctx+jwt", "kid": kid}
    pay = {
        "tenant_id": vt,
        "sub": str(sub).strip() or "unknown",
        "aud": audience,
        "jti": f"ctx-{uuid.uuid4().hex[:16]}",
        "iat": now,
        "exp": now + int(ttl_seconds),
    }
    signing_input = f"{_b64u_encode(json.dumps(hdr, separators=(',', ':')).encode())}.{_b64u_encode(json.dumps(pay, separators=(',', ':')).encode())}"
    return signing_input, pay


def verify_es256_ctx_jwt_with_pem(
    token: str,
    public_key_pem: bytes | str,
    *,
    expected_audience: str = "",
) -> dict[str, Any]:
    """Cryptographically verify a Cloud KMS ES256 ctx+jwt using ONLY the public key PEM."""
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    if not token or token.count(".") != 2:
        raise PermissionError("Malformed ES256 ctx+jwt")
    hdr_b, pay_b, sig_b = token.strip().split(".")
    try:
        hdr = json.loads(_b64u_decode(hdr_b).decode("utf-8"))
        pay = json.loads(_b64u_decode(pay_b).decode("utf-8"))
        raw_sig = _b64u_decode(sig_b)
        der_sig = p1363_to_der_es256(raw_sig)
    except Exception as exc:
        raise PermissionError(f"Unparseable ES256 ctx+jwt: {exc}") from exc

    if hdr.get("alg") != "ES256" or hdr.get("typ") != "ctx+jwt":
        raise PermissionError("Unexpected JWT alg/typ (expected ES256 + ctx+jwt)")

    pem_bytes = public_key_pem.encode("utf-8") if isinstance(public_key_pem, str) else public_key_pem
    pub_key = serialization.load_pem_public_key(pem_bytes)
    try:
        pub_key.verify(der_sig, f"{hdr_b}.{pay_b}".encode("ascii"), ec.ECDSA(hashes.SHA256()))
    except Exception as exc:
        raise PermissionError("Invalid ES256 ctx+jwt cryptographic signature") from exc

    if int(pay.get("exp", 0)) < int(time.time()):
        raise PermissionError("Expired ES256 ctx+jwt token")
    if expected_audience and pay.get("aud") != expected_audience:
        raise PermissionError("ES256 ctx+jwt audience mismatch")
    pay["tenant_id"] = validate_tenant_id(str(pay.get("tenant_id", "")))
    return pay


def build_atomic_promotion_plan(
    current_route: dict[str, Any],
    spoke_target_url: str,
    psc_consumer_ip: str,
) -> CutoverPlan:
    """Compute the immutable next route for an atomic Standard -> Enterprise promotion.

    `phases` lists only what the caller actually executes: the single transactional
    route flip. It must never name phases this starter does not run.
    """
    route_copy = copy.deepcopy(current_route)
    tenant = validate_tenant_id(str(route_copy.get("tenant_id", "")))
    prev_ver = int(route_copy.get("route_version", 1))
    next_ver = prev_ver + 1
    next_route = {
        "tenant_id": tenant,
        "tier": "ENTERPRISE",
        "topology": "PATTERN_C_HYBRID_PSC_SPOKE",
        "target_url": spoke_target_url,
        "psc_endpoint": psc_consumer_ip,
        "route_version": next_ver,
        "cutover_status": "ACTIVE_SPOKE",
    }
    return CutoverPlan(
        tenant_id=tenant,
        previous_version=prev_ver,
        next_version=next_ver,
        phases=["ATOMIC_CUTOVER"],
        next_route=next_route,
    )


def build_pool_reset_plan(
    current_route: dict[str, Any],
    pool_target_url: str,
) -> CutoverPlan:
    """Reset a tenant's route atomically back to Standard Shared Pool (makes verify.sh 100% idempotent)."""
    route_copy = copy.deepcopy(current_route)
    tenant = validate_tenant_id(str(route_copy.get("tenant_id", "")))
    prev_ver = int(route_copy.get("route_version", 1))
    next_ver = prev_ver + 1
    next_route = {
        "tenant_id": tenant,
        "tier": "STANDARD",
        "topology": "PATTERN_A_POOLED",
        "target_url": pool_target_url,
        "psc_endpoint": "",
        "route_version": next_ver,
        "cutover_status": "ACTIVE_POOL",
    }
    return CutoverPlan(
        tenant_id=tenant,
        previous_version=prev_ver,
        next_version=next_ver,
        phases=["ATOMIC_CUTOVER"],
        next_route=next_route,
    )
