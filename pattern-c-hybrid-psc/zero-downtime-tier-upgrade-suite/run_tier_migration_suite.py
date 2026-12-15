#!/usr/bin/env python3
"""
Part 3 (Pattern C) — Local In-Memory Tier Routing & Migration Reference Suite
(Pattern C: Hybrid Bridge Architecture).

Exercises the in-memory `PatternCHybridRouterAndMigrator` (does NOT execute live
AlloyDB dual-writes, concurrent load, or a real GCP PSC cutover; see
`examples/pattern-c-hybrid-psc/verify.sh` for the live Phase 4 Firestore CAS flip):
1. Initial Hybrid Routing:
   - `retailstream` (Standard Tier) routes to `PATTERN_C_HYBRID_POOL` (`https://pooled-mcp.internal.cymbal.example`)
     with a MEDIUM (4,000 maxOutputTokens) cap.
   - `finvault` (Enterprise Tier) routes to `PATTERN_C_HYBRID_PSC_SPOKE`
     (`cymbal-finvault-spoke-prod`) with a HIGH (8,000 maxOutputTokens) cap.
2. Simulated In-Memory Tier Promotion (`Standard Pool -> Enterprise PSC Spoke`):
   - Copies rows in Python and flips the instance-scoped routing map for `retailstream`
     to `https://retailstream-spoke.internal.cymbal.example/...` (fixed simulated metrics).
   - Verifies upgraded HIGH (8,000 maxOutputTokens) cap, CMEK binding, and fail-closed
     HTTP 403 on an unknown/missing tenant route.
"""

import os
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import importlib.util

_SERVICE_PATH = os.path.join(
    REPO_ROOT,
    "pattern-c-hybrid-psc",
    "solution-implementation",
    "pattern_c_hybrid_router_and_migrator.py",
)
_spec = importlib.util.spec_from_file_location("pattern_c_hybrid_router_and_migrator", _SERVICE_PATH)
hybrid_mod = importlib.util.module_from_spec(_spec)
assert _spec and _spec.loader
_spec.loader.exec_module(hybrid_mod)


def run_tier_migration_suite() -> None:
    engine = hybrid_mod.PatternCHybridRouterAndMigrator()

    finvault_jwt = {
        "iss": "https://accounts.google.com/finvault.com",
        "sub": "sre-lead@finvault.com",
    }
    retailstream_jwt = {
        "iss": "https://login.microsoftonline.com/retailstream-tenant-guid/v2.0",
        "sub": "ops-eng@retailstream.com",
    }

    print("=" * 80)
    print("PATTERN C (HYBRID PSC) ZERO-DOWNTIME TIER UPGRADE TEST SUITE")
    print("=" * 80)

    # -------------------------------------------------------------------------
    # STEP 1: Verify Pre-Upgrade Hybrid Routing (RetailStream=Pool, FinVault=PSC Spoke)
    # -------------------------------------------------------------------------
    pre_rs = engine.route_and_invoke(
        raw_headers={},
        jwt_claims=retailstream_jwt,
        dpop_proof_jkt="dpop_jkt_rs_401",
        session_id="sess-rs-live-upgrade-01",
        requested_agent_uri="agent://cymbal/shared-incident-diagnostic-v2",
        user_prompt="Pre-upgrade diagnostic turn in shared pool.",
        requested_output_tokens=8000,  # Clamped to MEDIUM / 4,000 in Standard Pool
        requested_thinking_level="HIGH",
    )
    assert pre_rs["status_code"] == 200
    assert pre_rs["hybrid_route"]["topology"] == "PATTERN_C_HYBRID_POOL"
    assert pre_rs["runtime_config"]["effective_thinking_level"] == "MEDIUM"
    assert pre_rs["runtime_config"]["effective_output_token_cap"] == 4000
    print("[PASS] TEST 1A (Pre-Upgrade Standard Tier): RetailStream routed to Shared Pool (clamped to 4,000 reasoning output tokens).")

    pre_fv = engine.route_and_invoke(
        raw_headers={},
        jwt_claims=finvault_jwt,
        dpop_proof_jkt="dpop_jkt_fv_401",
        session_id="sess-fv-hybrid-01",
        requested_agent_uri="agent://finvault/regulatory-compliance-agent",
        user_prompt="Enterprise spoke regulatory check.",
        requested_output_tokens=8000,
        requested_thinking_level="HIGH",
    )
    assert pre_fv["status_code"] == 200
    assert pre_fv["hybrid_route"]["topology"] == "PATTERN_C_HYBRID_PSC_SPOKE"
    assert pre_fv["hybrid_route"]["target_endpoint"].startswith("https://finvault-spoke.internal.cymbal.example")
    assert pre_fv["runtime_config"]["effective_thinking_level"] == "HIGH"
    assert pre_fv["runtime_config"]["effective_output_token_cap"] == 8000
    print("[PASS] TEST 1B (Enterprise PSC Spoke): FinVault routed over Private Service Connect with HIGH thinkingLevel (8,000 token cap).")

    # -------------------------------------------------------------------------
    # STEP 2: Execute Live Zero-Downtime Tier Upgrade for RetailStream
    #         (Standard Pool -> Dedicated Enterprise PSC Spoke)
    # -------------------------------------------------------------------------
    mig_receipt = engine.execute_zero_downtime_tier_upgrade(
        tenant_id="retailstream",
        new_spoke_project_id="cymbal-retailstream-spoke-prod",
        new_psc_attachment_uri="projects/cymbal-retailstream-spoke-prod/regions/us-central1/serviceAttachments/retailstream-agent-spoke-psc",
        new_cmek_key_uri="projects/cymbal-retailstream-spoke-prod/locations/us-central1/keyRings/rs-kr/cryptoKeys/rs-agent-cmek",
    )
    assert len(mig_receipt["phases"]) == 3
    assert mig_receipt["phases"][0]["replication_lag_ms"] == 0
    assert mig_receipt["phases"][0]["sha256_parity_verified"] is True
    assert mig_receipt["phases"][0]["pool_sha256"] == mig_receipt["phases"][0]["spoke_sha256"]
    assert mig_receipt["phases"][1]["route_epoch"] == mig_receipt["phases"][0]["route_epoch"] + 1
    assert mig_receipt["phases"][2]["dropped_sessions"] == 0
    print("[PASS] TEST 2 (3-Phase Silent Migration): Shadow Sync + SHA-256 parity -> Atomic Cutover -> Drain completed with 0 dropped sessions.")

    # -------------------------------------------------------------------------
    # STEP 3: Verify Post-Upgrade Routing on the Same Session ID
    # -------------------------------------------------------------------------
    post_rs = engine.route_and_invoke(
        raw_headers={},
        jwt_claims=retailstream_jwt,
        dpop_proof_jkt="dpop_jkt_rs_401",
        session_id="sess-rs-live-upgrade-01",  # Exact same active session!
        requested_agent_uri="agent://cymbal/shared-incident-diagnostic-v2",
        user_prompt="Post-upgrade diagnostic turn on dedicated PSC spoke.",
        requested_output_tokens=8000,  # Now allowed full HIGH thinkingLevel / 8,000 Enterprise cap!
        requested_thinking_level="HIGH",
    )
    assert post_rs["status_code"] == 200
    assert post_rs["hybrid_route"]["tier"] == "ENTERPRISE"
    assert post_rs["hybrid_route"]["topology"] == "PATTERN_C_HYBRID_PSC_SPOKE"
    assert post_rs["hybrid_route"]["target_endpoint"].startswith("https://retailstream-spoke.internal.cymbal.example")
    assert post_rs["runtime_config"]["effective_thinking_level"] == "HIGH"
    assert post_rs["runtime_config"]["effective_output_token_cap"] == 8000
    assert post_rs["runtime_config"]["hop3_finops_clamped"] is False
    assert "rs-agent-cmek" in str(post_rs["runtime_config"]["cmek_key_uri"])
    print("[PASS] TEST 3 (Post-Upgrade Verification): RetailStream seamlessly routed via PSC Spoke with 8,000 reasoning output tokens & CMEK.")

    # Fail-closed routing registry check: removing an authenticated tenant's route denies (403) instead of KeyError/pool fallback
    saved_entry = engine.routing_table.pop("finvault")
    try:
        missing_route = engine.route_and_invoke(
            raw_headers={},
            jwt_claims=finvault_jwt,
            dpop_proof_jkt="dpop_jkt_fv_403",
            session_id="sess-fv-missing-route",
            requested_agent_uri="agent://cymbal/shared-incident-diagnostic-v2",
            user_prompt="Should fail closed with HTTP 403.",
        )
        assert missing_route["status_code"] == 403
        assert missing_route["violation_type"] == "HYBRID_ROUTER_UNKNOWN_TENANT_DENIED"
        print("[PASS] TEST 4 (Fail-Closed Topology Registry): Missing tenant route returns HTTP 403 (zero pool fallback).")
    finally:
        engine.routing_table["finvault"] = saved_entry

    print("=" * 80)
    print("ALL 4 PATTERN C (DYNAMIC HYBRID & LIVE TIER UPGRADE) TESTS PASSED (100% VERIFIED)")
    print("=" * 80)


if __name__ == "__main__":
    run_tier_migration_suite()
