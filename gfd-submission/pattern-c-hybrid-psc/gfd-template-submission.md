# Google for Developers Blog Submission — Part 3 of 4: Pattern C Hybrid Bridge and Live Tier Promotion

*Template alignment: `go/devblog-template` (`go/gds-social-request-template`) · Submit via `go/gfd-form` or `go/gds-request` >= 10 business days before target publish date (includes 5-business-day 6-language localization freeze).*

## Section 1: Approvals

- Engineering / PM: Pending LGTM (set >= 2 business days review deadline)
- Marketing: Pending LGTM (Cloud AI DevRel / PMM Editor)
- Legal: Pending LGTM (go/whichlawyer or go/cloudlegalbypass via Cloud North Star)
- PR: Pending LGTM (Cloud PA Comms via go/dev-pr-review)

## Section 2: Metadata and Assets

- Publish Date: TBD (Target Q1 / staggered 1–2 weeks after Part 2 of 4)
- Title: Build hybrid hub-and-spoke AI agents with Private Service Connect
- Authors: Nitin Aggarwal, Cloud AI Architect (max 2 authors)
- Product Stack: Cloud, AI
- Developer Focus: Solve
- Content Type: How-To
- Permalink: https://developers.googleblog.com/en/build-hybrid-hub-and-spoke-ai-agents-with-private-service-connect/
- Word Count: 1332
- Summary: Most SaaS accounts start in a shared pool and later request CMEK databases, regional data residency, BYO-OAuth, or private MCP servers. Part 3 of 4 shows how to pair a shared Cloud Run Hub with unidirectional Private Service Connect spokes and graduate live accounts with atomic Cloud Firestore Compare-And-Swap cutovers and zero dropped sessions.
- Meta Description: Pair a shared Cloud Run AI agent Hub with Private Service Connect spokes, BYO-OAuth, and zero-downtime Cloud Firestore CAS tier upgrades. Part 3 of 4.
- Companion Public Code: https://github.com/GoogleCloudPlatform/generative-ai
- Drive Assets Folder: https://drive.google.com/drive/folders/1XbpPnchF12NsxpGWd40VWTFRQCvz4PeK
- Required Drive Sharing Before Intake: Share this Google Doc and the Drive Assets Folder above with `googlefordevelopers-all@google.com` and `gds-dml@google.com`.
- Media Checklist: Hero Banner `hero-banner-1600x900.png` (1600x900), Meta/Social Share Card `social-card-1200x630.png` (1200x630), 3 inline 1600x900 PNGs (zero raw SVGs, zero GIFs, zero Markdown tables), captioned demo clip `pattern-c-hybrid-psc-demo.mp4` (<32 MB, 1280x720) + `pattern-c-hybrid-psc-demo.srt`.

## Section 3: Blog Post Body

# Build hybrid hub-and-spoke AI agents with Private Service Connect

*Part 3 of 4 in the Multi-Tenant AI Agents on Google Cloud series.*

![Hybrid hub-and-spoke AI agent hero with Private Service Connect, dual hybrid axes, and zero-downtime Firestore CAS](assets/hero-banner-1600x900.png)

In Parts 1 and 2 of this series, we examined both ends of multi-tenant agent deployment: **Pattern A (The Governed Pool)** for single-fleet commercial density and **Pattern B (Dedicated Sovereign Silos)** for full single-tenant project isolation. In production B2B SaaS, hybrid is rarely the starting point. Most customers onboard onto a shared pool, then a growing tier of enterprise accounts requests Customer-Managed Encryption Key (CMEK) databases, regional data residency, customer-owned OAuth app registrations, or private Model Context Protocol (MCP) tools inside isolated networks without duplicating an entire control plane per customer.

In this guide, we build **Pattern C (Hybrid Bridge)** and solve one of SaaS engineering's hardest day-two challenges: **zero-downtime live tier promotion**. You keep Policy Gateways, the stateless Brain, ephemeral gVisor Hands, and Auth Manager inside one shared Google Cloud Hub while connecting enterprise spokes over unidirectional [Private Service Connect (PSC)](https://cloud.google.com/vpc/docs/private-service-connect). We cover both hybrid axes (Layer-Decoupled C1 and Tier-Based C2), fail-closed context-token routing, customer Bring-Your-Own-OAuth (BYO-OAuth), an atomic Cloud Firestore Compare-And-Swap (CAS) live upgrade with zero dropped sessions, and PSC fleet scaling limits. Explore the [Agent Development Kit (ADK) documentation](https://google.github.io/adk-docs/) and companion samples in the [Google Cloud generative AI repository](https://github.com/GoogleCloudPlatform/generative-ai).

## Why VPC peering and static tiers stall mid-market growth

Connecting enterprise customer networks to a multi-tenant agent Hub exposes three operational bottlenecks:

- **VPC peering ceilings and CIDR collisions:** Traditional VPC Network Peering exposes broad subnet routes, hits per-VPC peering limits well before reaching hundreds of enterprise accounts, and fails whenever two customers reuse overlapping private IP ranges such as `10.40.0.0/20`.
- **All-or-nothing infrastructure duplication:** Forcing every CMEK or private-tool customer into a full dedicated project duplicates idle control planes and multiplies release management across dozens of fleets.
- **Maintenance-window cutovers:** Migrating an active customer from pooled storage to a dedicated enterprise spoke during scheduled downtime interrupts ongoing SRE and operational agent sessions.

## Two orthogonal hybrid axes: Pattern C1 and Pattern C2

Because the Disaggregated Brain separates control, stateless compute, credentials, and storage, you can dial up physical isolation along two independent axes using the exact same agent container.

![Pattern C1 layer-decoupled hybrid keeping stateless Hub compute while bridging enterprise CMEK data over PSC](assets/pattern-c1-layer-hybrid-1600x900.png)

In **Pattern C1 (Layer-Decoupled Hybrid)**, the stateless Cloud Run Brain, per-session gVisor Agent Sandboxes, active Firestore sessions, and shared AI Gateway (Apigee or LiteLLM targeting Model Garden) remain inside one Hub project. Outbound database queries, vector lookups, and private MCP calls for enterprise tenants exit the shared Agent Gateway across unidirectional PSC consumer endpoints into customer-encrypted spokes. Per-turn worker reclamation and ephemeral gVisor sandboxes ensure spoke telemetry fetched on one turn never persists in shared worker RAM for another customer.

![Pattern C2 tier-based hybrid routing Standard tenants to a shared pool and Enterprise turns to dedicated spokes](assets/pattern-c2-tier-hybrid-1600x900.png)

In **Pattern C2 (Tier-Based Hybrid Bridge)**, all tenants still share one unified API Ingress Gateway and Customer BYO IdP Federation sidecar. The inline SaaS Service Endpoint (dynamic tier router) dispatches Standard tenants into a high-density pooled runtime with forced row-level security, while forwarding Enterprise turns over PSC into dedicated single-tenant compute spokes backed by reserved Gemini Provisioned Throughput (measured in Generative AI Scale Units).

## Enforce fail-closed topology routing and customer BYO-OAuth

Because the Hub VPC holds private PSC consumer endpoints for multiple enterprise spokes, network reachability alone never authorizes access. Before minting a short-lived Cloud KMS context token (`ctx+jwt`), the API Ingress Gateway strips untrusted client headers, verifies RFC 9449 Demonstrating Proof-of-Possession (DPoP) proofs, and queries a fail-closed Cloud Firestore topology registry. If a lookup fails or an enterprise token lacks spoke URIs, the runtime raises a permission error rather than falling back to the shared pool.

```python
# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

from google.adk.agents.callback_context import CallbackContext

POOLED_MEMORY_URI = "projects/cymbal-pool-prod/locations/us-central1/memoryBanks/mb-shared"
POOLED_HTTPS_ENDPOINT = "https://pooled-mcp.internal.cymbal.example"


async def resolve_hybrid_topology_callback(
    callback_context: CallbackContext,
) -> None:
    """Bind verified tenant spoke or pool endpoints from signed ctx+jwt."""
    claims = callback_context.state.get("verified_ctx_jwt")
    if not claims or not claims.get("tenant_id"):
        raise PermissionError("E_UNVERIFIED_CONTEXT: Missing verified ctx+jwt.")

    tier = claims.get("subscription_tier")
    topology = claims.get("topology") or {}

    if tier == "enterprise_hybrid":
        mem_uri = topology.get("memory_resource")
        psc_target = topology.get("egress_psc_target")
        if not mem_uri or not psc_target:
            raise PermissionError(
                "E_MISSING_SPOKE_TOPOLOGY: refusing fail-open fallback to pool."
            )
        callback_context.state["temp:memory_bank_uri"] = mem_uri
        callback_context.state["temp:egress_psc_target"] = psc_target
    elif tier == "standard_pooled":
        callback_context.state["temp:memory_bank_uri"] = POOLED_MEMORY_URI
        callback_context.state["temp:egress_psc_target"] = POOLED_HTTPS_ENDPOINT
    else:
        raise PermissionError(f"E_UNKNOWN_TIER: Unrecognized tier={tier!r}.")
```

Two additional safeguards lock down credentials and tools across the bridge:

- **Independent spoke re-verification:** Each spoke MCP server validates the `ctx+jwt` signature against the Hub's Cloud KMS public key, verifies SPIFFE mTLS workload identity, and enforces intra-spoke AlloyDB row-level security before touching records.
- **Customer BYO-OAuth continuity:** Regulated buyers often reject shared vendor OAuth apps for Jira or ServiceNow. Pattern C registers customer-supplied OAuth Client IDs and Secrets encrypted under the customer's Cloud KMS key, keyed inside Auth Manager by `(tenant_id, user_id, scope)` rather than database IP so active user grants survive live tier promotion without re-consent.

## Bridge overlapping VPCs over unidirectional Private Service Connect

With Private Service Connect, every enterprise spoke exposes an internal Regional Application Load Balancer through a producer `ServiceAttachment` configured with `connection_preference = "ACCEPT_MANUAL"` and a dedicated PSC NAT subnet. The Hub connects via [Cloud Run Direct VPC Egress](https://cloud.google.com/run/docs/configuring/vpc-direct-vpc) and a consumer forwarding rule.

![Google Cloud Console before and after VPC proof showing shared Hub VPC versus isolated Enterprise spoke VPC](assets/pattern-c-vpc-psc-before-after-1600x900.png)

Because PSC performs Network Address Translation at the producer attachment boundary, dozens of enterprise spokes can reuse identical RFC 1918 CIDR blocks (`10.40.0.0/20`) with zero address collisions. TCP connections initiate strictly from Hub to Spoke; a spoke network can never dial back into the Hub or laterally into a peer customer's spoke.

Even inside a dedicated spoke, keep intra-tenant [AlloyDB CMEK](https://cloud.google.com/alloydb/docs/cmek) and forced row-level security active so read-only analysts cannot insert or update episodic memories. Always pair an `AS PERMISSIVE` base policy with `AS RESTRICTIVE` write rules:

```sql
-- Copyright 2026 Google LLC
-- SPDX-License-Identifier: Apache-2.0

REVOKE ALL ON TABLE hybrid_spoke_episodic_memory FROM PUBLIC;
GRANT SELECT, INSERT, UPDATE ON TABLE hybrid_spoke_episodic_memory TO cymbal_hybrid_mcp_app;
ALTER TABLE hybrid_spoke_episodic_memory ENABLE ROW LEVEL SECURITY;
ALTER TABLE hybrid_spoke_episodic_memory FORCE ROW LEVEL SECURITY;

CREATE POLICY spoke_memory_base_rls ON hybrid_spoke_episodic_memory
  AS PERMISSIVE FOR ALL
  USING (
    tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')
    AND user_id = NULLIF(current_setting('app.current_user_id', true), '')
    AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
    AND current_setting('app.current_user_role', true)
        IN ('compliance_officer', 'sre_admin', 'read_only_analyst')
  )
  WITH CHECK (
    tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')
    AND user_id = NULLIF(current_setting('app.current_user_id', true), '')
    AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
    AND current_setting('app.current_user_role', true)
        IN ('compliance_officer', 'sre_admin')
  );

CREATE POLICY spoke_memory_insert_rbac ON hybrid_spoke_episodic_memory
  AS RESTRICTIVE FOR INSERT
  WITH CHECK (
    current_setting('app.current_user_role', true)
    IN ('compliance_officer', 'sre_admin')
  );

CREATE POLICY spoke_memory_delete_rbac ON hybrid_spoke_episodic_memory
  AS RESTRICTIVE FOR DELETE
  USING (
    current_setting('app.current_user_role', true)
    IN ('compliance_officer', 'sre_admin')
  );
```

## Execute zero-downtime live tier promotion with Firestore CAS

When a Standard-tier account upgrades to an Enterprise PSC Spoke, five deterministic phases migrate state with zero maintenance window and zero dropped active turns:

- **Phase 1, provision the spoke:** Terraform creates the spoke VPC, regional Cloud KMS CMEK key, dedicated database, and PSC `ServiceAttachment` while live traffic continues running on pooled Hub HTTPS at `route_epoch = N`.
- **Phase 2, enable shadow sync:** The Hub flips tenant state to `SHADOW_SYNC`. Active reads stay on the shared pool while new session and memory writes dual-commit to both Pool and Spoke.
- **Phase 3, backfill and verify parity:** Historical rows and vector embeddings stream over PSC under the spoke CMEK key. Cutover stays blocked until canonical `SHA-256` digests match across Pool and Spoke (`pool_sha256 == spoke_sha256`).
- **Phase 4, atomic Firestore CAS flip:** A single [Cloud Firestore transaction](https://cloud.google.com/firestore/docs/manage-data/transactions) increments `route_epoch` to `N + 1`, flips the routing pointer from the shared Hub pool to the dedicated PSC consumer endpoint, and elevates tier reasoning caps. The very next turn routes cleanly to the spoke.
- **Phase 5, drain and purge:** Drain in-flight `epoch N` turns for at least `max(turn timeout, ctx+jwt TTL)` (over 300 seconds for a 300-second token TTL), hold the pool read-only through a short soak window, then tombstone and purge legacy pooled records.

## Scaling quotas, NAT sizing, and when to graduate to Pattern B

Plan for three production boundaries when scaling Hybrid PSC fleets:

- **Producer PSC NAT sizing and pooling:** The `/28` NAT subnet sits in the producer Spoke VPC (the Hub allocates a `/32` endpoint). Widening `/28` adds room for more endpoints, not more ports per connection (default 1 NAT IP = 64,512 ports); use `--nat-ips-per-endpoint=2` (irreversible; capped by backend vCPUs), extra endpoints, HTTP/2 pooling, and explicit `consumer_accept_lists`.
- **Asynchronous spoke CMEK propagation:** Disabling a spoke Cloud KMS key stops uncached reads promptly, while managed databases validate cached KEKs asynchronously. If an enterprise contract mandates a sub-60-second halt, combine spoke CMEK with the 30-second KMS heartbeat and sub-5-second Memorystore unlink pattern from upcoming Part 4 (Pattern B).
- **When to choose Pattern B instead:** If a regulated addendum prohibits any shared ingress or compute Hub, deploy **Pattern B (Dedicated Silo)** in upcoming Part 4. Keep commercial accounts without CMEK or spoke-VPC mandates on **Pattern A** from Part 2.

## What comes next

Pattern C lets you graduate growing enterprise customers from pooled to sovereign data spokes without rewriting agent code or scheduling downtime.

- Review the Google Cloud Architecture Center [multi-tenant agentic AI system guide](https://docs.cloud.google.com/architecture/multi-tenant-agentic-ai-system) and [Private Service Connect documentation](https://cloud.google.com/vpc/docs/private-service-connect).
- Continue to upcoming **Part 4 (Pattern B: Dedicated Silo)** and the companion decision guide unifying Patterns A, C1, C2, and B in a three-axis topology model with A2A catalogs and `SKILL.md` skills.

## Section 4: Social Copy

### X (Twitter)

Graduate live multi-tenant AI agents from a shared pool to dedicated CMEK data spokes with zero downtime. Part 3 of 4 covers unidirectional Private Service Connect, BYO-OAuth, and Cloud Firestore CAS cutovers. #GoogleCloud #AIAgents #CloudNetworking

### LinkedIn

Most B2B SaaS customers onboard onto a shared pool and later ask for CMEK databases, regional residency, or private MCP servers. Part 3 of 4 shows how to pair a shared Cloud Run Hub with unidirectional Private Service Connect spokes and execute zero-downtime live tier upgrades via Cloud Firestore CAS. #GoogleCloud #AIAgents #CloudNetworking

### Developer Newsletter Blurb

Combine single-fleet Cloud Run orchestration with isolated enterprise data spokes over unidirectional Private Service Connect, enforce fail-closed ctx+jwt routing, preserve customer BYO-OAuth grants, and promote live tenants with zero dropped sessions.

