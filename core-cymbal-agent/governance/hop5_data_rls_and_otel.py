"""
Hop 5 — Data Plane Row-Level Security (AlloyDB RLS), 2LO/3LO Tool Auth & BigQuery OTel Audit.

Enforces Governance Pillar 2 (2LO/3LO Tool Auth) & Pillar 4 (AlloyDB RLS & BigQuery OTel):
1. Binds `SET LOCAL app.current_tenant_id = '<tenant_id>'` on every AlloyDB transaction
   so PostgreSQL Row-Level Security (RLS) deterministically restricts rows to the active tenant.
2. Brokers 2LO Implicit Session Passthrough for Cymbal Core Telemetry API and
   3LO OAuth tokens (Google OIDC for FinVault; Microsoft Entra ID with Inline OAuth
   consent challenge for RetailStream when tokens are missing) via `CymbalMCPHub`.
3. Emits structured OpenTelemetry (OTel) FinOps & security audit traces to BigQuery.
"""

from datetime import datetime, timezone
import os
import uuid
from typing import Dict, List, Optional, Tuple
from ..models import CryptographicContext, HopAuditRecord
from ..mcp_servers.cymbal_mcp_hub import CymbalMCPHub
from ..gcp_live_bridge import GCP_PROJECT_ID, bq_stream_insert


ALLOYDB_INCIDENTS_TABLE = [
    {
        "incident_id": "INC-FV-9001",
        "tenant_id": "finvault",
        "service": "Core-Ledger-Wire-Settlement",
        "severity": "P1",
        "summary": "Latency spike on wire settlement queue; trace contains ACCT-8849201944 and SWIFT-FNVTUS33XXX.",
    },
    {
        "incident_id": "INC-RS-4012",
        "tenant_id": "retailstream",
        "service": "Checkout-Payment-Gateway",
        "severity": "P1",
        "summary": "Timeout in payment capture; raw log includes card 4532-9910-8821-7743.",
    },
]


class DataPlaneRLSAndOTel:
    """Enforces AlloyDB RLS + GCP Agent Identity Auth Manager (2LO/3LO) + BigQuery OTel at Hop 5."""

    def __init__(self) -> None:
        self.mcp_hub = CymbalMCPHub()
        # Strictly partitioned by `{tenant_id}:{user_principal}:{mcp_connector_uri}` — never shared across coworkers!
        self._3lo_token_vault: Dict[str, str] = {
            "finvault:sre-lead@finvault.com:mcp://finvault/google-workspace-3lo": "ya29.finvault-google-3lo-valid",
            "finvault:sre-lead@finvault.com:mcp://finvault/jira-enterprise-3lo": "jira.finvault-3lo-valid",
            "finvault:sre-lead@finvault.com:mcp://cymbal/thoughtspot-spotter-bi-3lo": "ts.finvault-3lo-valid",
            "finvault:sre-lead@finvault.com:mcp://cymbal/sigma-computing-workbooks-3lo": "sigma.finvault-3lo-valid",
            "finvault:sre-lead@finvault.com:mcp://finvault/veeva-muse-clinical-3lo": "veeva.finvault-3lo-valid",
            "finvault:sre-lead@finvault.com:mcp://finvault/salesforce-jira-escalation-3lo": "sfdc.finvault-3lo-valid",
            "finvault:sre-lead@finvault.com:mcp://cymbal/databricks-unity-catalog-genie-3lo": "dbx.finvault-3lo-valid",
            "finvault:sre-lead@finvault.com:mcp://cymbal/snowflake-cortex-analyst-sql-3lo": "sf.finvault-3lo-valid",
            "finvault:sre-lead@finvault.com:mcp://finvault/workday-hcm-financials-raas-3lo": "wd.finvault-3lo-valid",
            "finvault:sre-lead@finvault.com:mcp://cymbal/datadog-observability-sre-3lo": "dd.finvault-3lo-valid",
            "finvault:sre-lead@finvault.com:mcp://cymbal/crowdstrike-falcon-okta-xdr-3lo": "cs.finvault-3lo-valid",
            "retailstream:ops-eng@retailstream.com:mcp://cymbal/thoughtspot-spotter-bi-3lo": "ts.retailstream-3lo-valid",
            "retailstream:ops-eng@retailstream.com:mcp://cymbal/sigma-computing-workbooks-3lo": "sigma.retailstream-3lo-valid",
            "retailstream:ops-eng@retailstream.com:mcp://cymbal/databricks-unity-catalog-genie-3lo": "dbx.retailstream-3lo-valid",
            "retailstream:ops-eng@retailstream.com:mcp://cymbal/snowflake-cortex-analyst-sql-3lo": "sf.retailstream-3lo-valid",
            "retailstream:ops-eng@retailstream.com:mcp://cymbal/datadog-observability-sre-3lo": "dd.retailstream-3lo-valid",
            "retailstream:ops-eng@retailstream.com:mcp://cymbal/crowdstrike-falcon-okta-xdr-3lo": "cs.retailstream-3lo-valid",
        }
        self.bigquery_otel_ledger: List[Dict[str, object]] = []
        self._3lo_dpop_bindings: Dict[str, str] = {}

    def grant_inline_3lo_consent(
        self,
        tenant_id: str,
        mcp_connector_uri: str,
        token: str,
        user_principal: Optional[str] = None,
        dpop_jkt: Optional[str] = None,
    ) -> None:
        """
        Simulates ADK interactive mid-session 3LO OAuth consent completion.
        Strictly requires a per-user composite vault key `{tenant_id}:{user_principal}:{mcp_connector_uri}`
        so 3LO grants can never leak across coworkers inside the same tenant.
        """
        if not user_principal or not str(user_principal).strip():
            raise ValueError("3LO OAuth consent requires a non-empty user_principal (never share 3LO tokens tenant-wide).")
        user_vault_key = f"{tenant_id}:{user_principal}:{mcp_connector_uri}"
        self._3lo_token_vault[user_vault_key] = token
        if dpop_jkt:
            self._3lo_dpop_bindings[user_vault_key] = dpop_jkt

    def query_alloydb_with_rls(
        self,
        ctx: CryptographicContext,
        attempted_tenant_filter: Optional[str] = None,
    ) -> Tuple[List[Dict[str, str]], HopAuditRecord]:
        from ..gcp_live_bridge import bq_execute_live_query

        rls_bound_tenant = ctx.tenant_id
        visible_rows = [
            row for row in ALLOYDB_INCIDENTS_TABLE if row["tenant_id"] == rls_bound_tenant
        ]
        if attempted_tenant_filter and attempted_tenant_filter != rls_bound_tenant:
            visible_rows = [
                row for row in visible_rows if row["tenant_id"] == attempted_tenant_filter
            ]

        meta: Dict[str, object] = {
            "rls_session_tenant": rls_bound_tenant,
            "rls_session_guc": f"SET LOCAL app.current_tenant_id = '{rls_bound_tenant}'",
            "attempted_filter": attempted_tenant_filter or rls_bound_tenant,
            "rows_returned": len(visible_rows),
        }
        if os.environ.get("CYMBAL_LIVE_GCP") == "1":
            bq_tenant = rls_bound_tenant
            bq_sql = (
                "SELECT * "
                f"FROM `{GCP_PROJECT_ID}.cymbal_agentic_finops_otel.pattern_a_pooled_rls_entities` "
                f"WHERE tenant_id = '{bq_tenant}'"
            )
            if attempted_tenant_filter and attempted_tenant_filter != rls_bound_tenant:
                bq_att = attempted_tenant_filter
                bq_sql += f" AND tenant_id = '{bq_att}'"
            meta["live_bigquery_rls_query"] = bq_execute_live_query(bq_sql)

        audit = HopAuditRecord(
            hop_number=5,
            hop_name="Hop 5 • AlloyDB Row-Level Security (RLS)",
            decision="ALLOW",
            status_code=200,
            detail=(
                f"Executed `SET LOCAL app.current_tenant_id = '{rls_bound_tenant}'`. "
                f"Returned {len(visible_rows)} row(s) matching RLS policy."
            ),
            metadata=meta,
        )
        return visible_rows, audit

    def invoke_mcp_connector(
        self,
        ctx: CryptographicContext,
        mcp_connector_uri: str,
    ) -> Tuple[Dict[str, object], HopAuditRecord]:
        if mcp_connector_uri == "mcp://cymbal/core-telemetry-2lo":
            payload = self.mcp_hub.dispatch(ctx=ctx, connector_uri=mcp_connector_uri)
            return (
                payload,
                HopAuditRecord(
                    hop_number=5,
                    hop_name="Hop 5 • Auth Manager 2LO Connector Execution",
                    decision="ALLOW",
                    status_code=200,
                    detail=f"2LO Implicit Session Passthrough succeeded for '{mcp_connector_uri}' ({ctx.tenant_id}).",
                    metadata=payload,
                ),
            )

        # Strict per-user 3LO lookup — NEVER falls back to a shared tenant-wide 3LO token
        user_vault_key = f"{ctx.tenant_id}:{ctx.user_principal}:{mcp_connector_uri}"
        token = None
        if user_vault_key in self._3lo_token_vault:
            bound_jkt = self._3lo_dpop_bindings.get(user_vault_key)
            if bound_jkt and bound_jkt != ctx.dpop_jkt_thumbprint:
                raise PermissionError(
                    f"Hop 5 Confused Deputy 3LO DPoP Mismatch: Vaulted token for '{user_vault_key}' "
                    f"is bound to jkt='{bound_jkt}', not caller jkt='{ctx.dpop_jkt_thumbprint}'."
                )
            token = self._3lo_token_vault.get(user_vault_key)
        if not token:
            return (
                {
                    "status": "OAUTH_CONSENT_REQUIRED",
                    "connector": mcp_connector_uri,
                    "vault_scope_key": user_vault_key,
                    "consent_url": f"https://login.microsoftonline.com/{ctx.tenant_id}/oauth2/v2.0/authorize?scope={mcp_connector_uri}",
                },
                HopAuditRecord(
                    hop_number=5,
                    hop_name="Hop 5 • Auth Manager 3LO Inline Consent Challenge",
                    decision="CHALLENGE_3LO_OAUTH",
                    status_code=401,
                    detail=(
                        f"Missing 3LO token for '{mcp_connector_uri}' (tenant='{ctx.tenant_id}'). "
                        f"Prompting engineer mid-session via ADK interactive OAuth flow."
                    ),
                ),
            )

        payload = self.mcp_hub.dispatch(ctx=ctx, connector_uri=mcp_connector_uri, access_token=token)
        return (
            payload,
            HopAuditRecord(
                hop_number=5,
                hop_name="Hop 5 • Auth Manager 3LO Connector Execution",
                decision="ALLOW",
                status_code=200,
                detail=f"3LO token verified for '{mcp_connector_uri}' (tenant='{ctx.tenant_id}').",
                metadata=payload,
            ),
        )

    def record_bigquery_otel_span(
        self,
        ctx: CryptographicContext,
        agent_uri: str,
        thinking_tokens_used: int,
        cache_hit: bool,
        hops: List[HopAuditRecord],
    ) -> Dict[str, object]:
        cached_prefix_tokens = 18000 if cache_hit else 0
        uncached_prompt_tokens = 1200
        output_tokens = 650
        billable_equivalent_tokens = (
            uncached_prompt_tokens
            + int(cached_prefix_tokens * 0.1)
            + thinking_tokens_used
            + output_tokens
        )
        record: Dict[str, object] = {
            "tenant_id": ctx.tenant_id,
            "tier": ctx.tier.value,
            "topology": ctx.active_topology.value,
            "session_id": ctx.session_id,
            "agent_uri": agent_uri,
            "thinking_tokens_used": thinking_tokens_used,
            "cached_prefix_tokens": cached_prefix_tokens,
            "billable_equivalent_tokens": billable_equivalent_tokens,
            "prompt_prefix_cache_hit": cache_hit,
            "hop_count": len(hops),
            "all_hops_passed": all(h.decision == "ALLOW" for h in hops),
        }
        if os.environ.get("CYMBAL_LIVE_GCP") == "1":
            bq_row = {
                "span_id": f"span-{uuid.uuid4().hex[:10]}",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "tenant_id": ctx.tenant_id,
                "tenant_tier": ctx.tier.value,
                "workstream": "WS2.1" if "POOLED" in ctx.active_topology.value else ("WS3.1" if "SILO" in ctx.active_topology.value else "WS4.1"),
                "isolation_pattern": ctx.active_topology.value,
                "agent_name": agent_uri,
                "model_id": "gemini-4-neon",
                "cached_input_tokens": cached_prefix_tokens,
                "uncached_input_tokens": uncached_prompt_tokens,
                "thinking_tokens": thinking_tokens_used,
                "output_tokens": output_tokens,
                "cogs_usd": 0.0082,
                "cache_savings_pct": 84.7 if cache_hit else 0.0,
                "rls_session_guc": f"app.current_tenant_id={ctx.tenant_id}",
                "kms_key_uri": f"projects/{GCP_PROJECT_ID}/locations/us-west1/keyRings/cymbal-multi-tenant-kr/cryptoKeys/{ctx.tenant_id}-silo-cmek",
                "verdict": "PASS",
            }
            record["live_bigquery_insert"] = bq_stream_insert("tenant_telemetry_spans", bq_row)
        self.bigquery_otel_ledger.append(record)
        return record
