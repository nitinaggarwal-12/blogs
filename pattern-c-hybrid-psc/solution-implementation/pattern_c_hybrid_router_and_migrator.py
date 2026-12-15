"""
Part 3 (Pattern C) - In-Memory Illustrative Reference: Pattern C (Dynamic Hybrid)
Ingress Router & Tier Migration Coordinator.

IMPORTANT (Scope / Simulation Notice):
This module is a local, in-memory illustrative reference (not a live cloud
migrator). `execute_zero_downtime_tier_upgrade` copies `list(rls_rows)` in
memory and returns fixed simulated telemetry (`replication_lag_ms: 0`,
`dropped_sessions: 0`); it does NOT perform live AlloyDB dual-writes, CMEK
backfill, watermarked checksums, Memory Bank `ListMemories` -> `CreateMemory`
copies, Memorystore cache invalidation, or a `>300s` epoch drain/soak. For the
deployable Google Cloud starter that executes the live Phase 4 atomic Firestore
CAS route flip over Private Service Connect, see `examples/pattern-c-hybrid-psc/`.

Extends the reusable `CymbalMultiTenantRuntime` (`core-cymbal-agent/`) with:
1. Tenant-Aware Ingress Router (routes `STANDARD` tenants to the shared Pooled
   Runtime and `ENTERPRISE` tenants to their dedicated PSC Spoke entry).
2. In-memory routing-table and profile-promotion model (instance-scoped; never
   mutates global `TENANT_PROFILES`).
3. Illustrative 3-record migration state machine (`PHASE_1_SHADOW_SYNC` ->
   `PHASE_2_ATOMIC_CUTOVER` -> `PHASE_3_DRAIN_AND_VERIFY`) preserved for local
   unit tests; see `blogs/pattern-c-hybrid-psc.md` Figure 2 for the full
   6-phase production design blueprint.
"""

import hashlib
import json
import os
import sys
from dataclasses import asdict, is_dataclass, replace
from typing import Dict, List, Optional

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import importlib

core_pipeline = importlib.import_module("core-cymbal-agent.runtime_pipeline")
core_models = importlib.import_module("core-cymbal-agent.models")


class PatternCHybridRouterAndMigrator:
    """In-Memory Inline Tier Router & Illustrative Tier Migration Reference."""

    def __init__(self) -> None:
        self.runtime = core_pipeline.CymbalMultiTenantRuntime()
        self.routing_table: Dict[str, Dict[str, object]] = {
            "finvault": {
                "tier": core_models.TenantTier.ENTERPRISE,
                "topology": core_models.IsolationTopology.PATTERN_C_HYBRID_PSC_SPOKE,
                "target_endpoint": "https://finvault-spoke.internal.cymbal.example/projects/cymbal-finvault-spoke-prod/regions/us-central1/serviceAttachments/finvault-agent-spoke-psc",
                "thinking_level": "HIGH",
                "max_output_tokens": 8000,
                "cmek_key_uri": self.runtime.tenant_profiles["finvault"].cmek_key_uri,
                "migration_state": "STEADY_STATE_SPOKE",
                "route_epoch": 1,
            },
            "retailstream": {
                "tier": core_models.TenantTier.STANDARD,
                "topology": core_models.IsolationTopology.PATTERN_C_HYBRID_POOL,
                "target_endpoint": "https://pooled-mcp.internal.cymbal.example",
                "thinking_level": "MEDIUM",
                "max_output_tokens": 4000,
                "cmek_key_uri": None,
                "migration_state": "STEADY_STATE_POOL",
                "route_epoch": 1,
            },
        }
        self.migration_audit_log: List[Dict[str, object]] = []

    def route_and_invoke(
        self,
        raw_headers: Dict[str, str],
        jwt_claims: Dict[str, str],
        dpop_proof_jkt: str,
        session_id: str,
        requested_agent_uri: str,
        user_prompt: str,
        requested_output_tokens: int = 8000,
        requested_thinking_level: Optional[str] = None,
        simulated_current_rpm: int = 10,
        requested_mcp_connector: str = "mcp://cymbal/core-telemetry-2lo",
    ) -> Dict[str, object]:
        try:
            ctx, _ = self.runtime.hop1.authenticate_and_mint_context(
                raw_headers=raw_headers,
                jwt_claims=jwt_claims,
                dpop_proof_jkt=dpop_proof_jkt,
                session_id=session_id,
            )
        except PermissionError as exc:
            return {
                "status_code": 401,
                "decision": "DENY",
                "violation_type": "HOP1_AUTHENTICATION_FAILED",
                "reason": str(exc),
                "hops": [],
            }
        route_entry = self.routing_table.get(ctx.tenant_id)
        if route_entry is None:
            return {
                "status_code": 403,
                "decision": "DENY",
                "violation_type": "HYBRID_ROUTER_UNKNOWN_TENANT_DENIED",
                "reason": (
                    f"Fail-closed topology deny: tenant '{ctx.tenant_id}' has no verified "
                    "routing entry (never falls back to shared pool)."
                ),
                "hops": [],
            }
        active_topology = route_entry["topology"]

        result = self.runtime.handle_agent_turn(
            raw_headers=raw_headers,
            jwt_claims=jwt_claims,
            dpop_proof_jkt=dpop_proof_jkt,
            session_id=session_id,
            requested_agent_uri=requested_agent_uri,
            user_prompt=user_prompt,
            requested_output_tokens=requested_output_tokens,
            requested_thinking_level=requested_thinking_level,
            simulated_current_rpm=simulated_current_rpm,
            requested_mcp_connector=requested_mcp_connector,
            topology=active_topology,
        )

        result["hybrid_route"] = {
            "tenant_id": ctx.tenant_id,
            "tier": route_entry["tier"].value,
            "topology": active_topology.value,
            "target_endpoint": route_entry["target_endpoint"],
            "migration_state": route_entry["migration_state"],
        }
        return result

    def execute_zero_downtime_tier_upgrade(
        self,
        tenant_id: str,
        new_spoke_project_id: str,
        new_psc_attachment_uri: str,
        new_cmek_key_uri: str,
        new_private_agent_uri: Optional[str] = None,
    ) -> Dict[str, object]:
        """
        In-memory illustrative simulation of the tenant tier promotion protocol
        (`Standard Pool -> Enterprise PSC Spoke`) on the instance-scoped
        `self.runtime.tenant_profiles` dictionary. Does NOT execute live
        dual-writes, CMEK re-encryption, Memory Bank migration, Memorystore
        cache invalidation, or a live `>= max(turn timeout, ctx+jwt TTL)` drain.
        """
        old_profile = self.runtime.tenant_profiles[tenant_id]

        # Phase 1: Shadow Sync + Canonical SHA-256 Parity Gate (fail-closed)
        rls_rows = [
            r for r in self.runtime.hop5.query_alloydb_with_rls(
                core_models.CryptographicContext(
                    tenant_id=tenant_id,
                    user_principal=f"migrator@{tenant_id}.example.com",
                    tier=old_profile.tier,
                    idp=old_profile.idp,
                    obo_access_token_hash="migrator_obo",
                    dpop_jkt_thumbprint="migrator_dpop_jkt",
                    session_id="mig-sync",
                )
            )[0]
        ]

        def _canonical_rows_sha256(rows: List[object]) -> str:
            normalized = [asdict(r) if is_dataclass(r) else r for r in rows]
            payload = json.dumps(normalized, sort_keys=True, default=str).encode("utf-8")
            return hashlib.sha256(payload).hexdigest()

        # Illustrative in-memory copy (not a live PSC/CMEK backfill or watermarked checksum).
        pool_sha256 = _canonical_rows_sha256(rls_rows)
        spoke_replicated_rows = list(rls_rows)
        spoke_sha256 = _canonical_rows_sha256(spoke_replicated_rows)
        if pool_sha256 != spoke_sha256:
            raise RuntimeError(
                f"SHA-256 parity gate failed for tenant '{tenant_id}': "
                f"pool={pool_sha256} spoke={spoke_sha256}"
            )

        prior_epoch = int(self.routing_table[tenant_id].get("route_epoch", 1))
        next_epoch = prior_epoch + 1
        phase1_record = {
            "phase": "PHASE_1_SHADOW_SYNC",
            "tenant_id": tenant_id,
            "replicated_rls_rows": len(rls_rows),
            "replication_lag_ms": 0,
            "pool_sha256": pool_sha256,
            "spoke_sha256": spoke_sha256,
            "sha256_parity_verified": True,
            "route_epoch": prior_epoch,
            "psc_health_check": "PSC_CONNECTION_ACCEPTED",
        }
        self.migration_audit_log.append(phase1_record)

        # Phase 2: Atomic Cutover in instance-scoped Profile & Routing Table
        updated_agents = list(old_profile.allowed_agents)
        if new_private_agent_uri and new_private_agent_uri not in updated_agents:
            updated_agents.append(new_private_agent_uri)

        upgraded_profile = replace(
            old_profile,
            tier=core_models.TenantTier.ENTERPRISE,
            thinking_level="HIGH",
            max_output_tokens=8000,
            redis_rpm_limit=600,
            allowed_agents=updated_agents,
            cmek_key_uri=new_cmek_key_uri,
            dedicated_project_id=new_spoke_project_id,
            psc_service_attachment=new_psc_attachment_uri,
        )
        # Update instance-scoped tenant_profiles (never mutates global TENANT_PROFILES)
        self.runtime.tenant_profiles[tenant_id] = upgraded_profile

        self.routing_table[tenant_id] = {
            "tier": core_models.TenantTier.ENTERPRISE,
            "topology": core_models.IsolationTopology.PATTERN_C_HYBRID_PSC_SPOKE,
            "target_endpoint": f"https://{tenant_id}-spoke.internal.cymbal.example/{new_psc_attachment_uri}",
            "thinking_level": "HIGH",
            "max_output_tokens": 8000,
            "cmek_key_uri": new_cmek_key_uri,
            "migration_state": "UPGRADED_ZERO_DOWNTIME_SPOKE",
            "route_epoch": next_epoch,
        }
        phase2_record = {
            "phase": "PHASE_2_ATOMIC_CUTOVER",
            "tenant_id": tenant_id,
            "new_tier": "ENTERPRISE",
            "new_thinking_level": "HIGH",
            "new_max_output_tokens": 8000,
            "new_psc_endpoint": self.routing_table[tenant_id]["target_endpoint"],
            "route_epoch": next_epoch,
        }
        self.migration_audit_log.append(phase2_record)

        # Phase 3: Drain & Verify
        phase3_record = {
            "phase": "PHASE_3_DRAIN_AND_VERIFY",
            "tenant_id": tenant_id,
            "drained_epoch": prior_epoch,
            "active_epoch": next_epoch,
            "dropped_sessions": 0,
            "status": "MIGRATION_COMPLETE",
        }
        self.migration_audit_log.append(phase3_record)

        return {
            "tenant_id": tenant_id,
            "phases": [phase1_record, phase2_record, phase3_record],
            "active_route": self.routing_table[tenant_id],
        }
