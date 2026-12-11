---
title: "Building Multi-Tenant AI Agents on Google Cloud, Part 3: Pattern C, The Hybrid Bridge Architecture"
status: "PUBLISH_READY"
subtitle: "How B2B SaaS providers pair a shared agent control and compute hub with Private Service Connect enterprise spokes, BYO-OAuth, and zero-downtime live tier upgrades."
series: "Part 3 of 4: Building Multi-Tenant Agentic AI Systems on Google Cloud"
workstream: "Part 3: Pattern C (Hybrid Bridge & Live Tier Promotion)"
authors: "Google Cloud Forward Deployed Engineering & AI Architecture Team"
target_audience: "Enterprise SaaS Architects, Cloud Networking & Security Engineers, and Platform SRE Leads"
reading_time: "15 min read"
tags: ["Gemini", "B2B SaaS", "Pattern C Hybrid", "Private Service Connect", "BYO-OAuth", "Zero-Downtime Migration", "ADK", "Agent Sandboxes", "Memory Bank", "Auth Manager", "AlloyDB", "Cloud Architecture Center"]
canonical_architecture: "https://docs.cloud.google.com/architecture/multi-tenant-agentic-ai-system"
diagrams: ["pattern-c-hybrid-psc", "pattern-c1-layer-hybrid-v7-topology", "pattern-c2-tier-hybrid-v7-topology", "pattern-c-live-tier-promotion-swimlane"]
editable_slides: "slides/pattern-c-hybrid-psc-12slide-master-deck.pptx"
---

# Building Multi-Tenant AI Agents on Google Cloud, Part 3: Pattern C, The Hybrid Bridge Architecture

*How B2B SaaS providers pair a shared agent control and compute hub with Private Service Connect enterprise spokes, BYO-OAuth, and zero-downtime live tier upgrades.*

**Series:** Part 3 of 4: Building Multi-Tenant Agentic AI Systems on Google Cloud

**Contributors:** Google Cloud Forward Deployed Engineering & AI Architecture Team

In [Part 1](pattern-a-pooled.md) and [Part 2](pattern-b-sovereign-silo.md), we examined the two ends of the multi-tenant spectrum: **Pattern A (The Governed Pool)** for shared infrastructure density and **Pattern B (Dedicated Silo)** for full single-tenant project isolation. In practice, hybrid is rarely step one for a B2B SaaS provider; most customers onboard onto **Pattern A**, and a growing cohort of mid-market and enterprise accounts subsequently require dedicated Customer-Managed Encryption Key (`CMEK`) databases, regional data residency, customer-owned OAuth app registrations, or private Model Context Protocol (`MCP`) servers inside their own or dedicated spoke VPCs without duplicating an entire single-tenant control plane per customer.

This post goes deep on **Pattern C (Hybrid Bridge)** and solves one of B2B SaaS's hardest day-two challenges: **zero-downtime live tier promotion**. You will learn how to keep **Policy Gateways**, **The Brain**, **The Hands**, and **The Vault** inside one shared Hub while routing Enterprise data, memory, and tool traffic over unidirectional **Private Service Connect (`PSC`)** spokes, and how to graduate a live pooled customer to an Enterprise PSC Spoke via an atomic Compare-And-Swap (`CAS`) cutover with zero downtime and `0` dropped active sessions. Every hop enforces our core invariant outside the model so **Tenant A's users can never read Tenant B's data, User B can never retrieve Coworker A's private sessions or OAuth grants, and Agent A can never invoke Agent B's restricted tools.**

## Use Case

On **Cymbal CloudOps**, **FinVault Bank** (`finvault`, Enterprise tier) already operates with a dedicated **Private Service Connect** spoke (`cymbal-finvault-spoke-prod`) where on-call SRE **Priya** (`priya@finvault.example.com`) runs both the **SRE Diagnostic Agent** and **Regulatory Compliance Agent** against FinVault's dedicated CMEK database and private Jira MCP workflows. Meanwhile, **RetailStream** (`retailstream`) started as a Standard-tier customer inside the shared **Pattern A** pool.

Mid-quarter, **RetailStream** expands into regulated production workflows and signs an Enterprise compliance addendum setting three hard conditions:

- **Sovereign Data & Memory Custody:** Operational telemetry, custom runbooks, and long-term incident memories must move into a dedicated VPC Service Controls (`VPC-SC`) spoke (`cymbal-retailstream-spoke-prod`) encrypted with a customer-held **Cloud KMS CMEK** key.
- **Private Tool Execution & Bring-Your-Own-OAuth (`BYO-OAuth`):** Internal MCP tools touching RetailStream's ticketing and ledger APIs must stay unreachable from the public internet behind a unidirectional PSC endpoint, authenticated using RetailStream's own enterprise OAuth app registration rather than a shared vendor secret.
- **Noisy-Neighbor SLA Immunity & Zero Maintenance Window:** During P0 outages, Enterprise turns can optionally bind reserved **Gemini Provisioned Throughput** (measured in Generative AI Scale Units, `GSU`), and the live upgrade from Shared Pool to Enterprise PSC Spoke must complete while SREs are running active diagnostic sessions with zero dropped turns.

*Scope note:* Enterprise agents can also be triggered asynchronously by alerts, chat integrations, or background schedules under a delegated workload identity model (covered in an upcoming installment on long-running asynchronous workflows); this guide focuses on interactive, user-initiated turns and live tier promotion.

## Disaggregated Brain

Pattern C demonstrates why the **Disaggregated Brain** pays off operationally. Rather than duplicating the entire SaaS control plane, Hybrid decouples multi-tenancy along **two orthogonal axes** so platform teams can dial physical isolation up per layer with zero agent code forks:

- **Axis 1: Layer Decoupling (`Pattern C1` - Shared Hub Compute + Sovereign Data/MCP Spokes):** **The Brain** and **The Hands** stay stateless inside Cymbal's shared Hub (preserving single-fleet CI/CD and shared Gemini prompt-prefix caching), while memory, database queries, and MCP tool executions bridge privately over unidirectional **Private Service Connect (`PSC`)** into dedicated customer spokes.
- **Axis 2: Tier Bifurcation (`Pattern C2` - Dynamic Compute & Capacity Routing):** When an Enterprise contract also mandates VPC-exclusive compute or strict latency SLAs, the Hub's Tier Dispatcher routes Standard turns to the shared Pooled Runtime while dispatching Enterprise turns over PSC to an optional dedicated spoke runtime backed by reserved **Gemini Provisioned Throughput (`GSU`)**.

Across both axes, the four conceptual roles stay cleanly separated:

- **Policy Gateways (Shared Hub Ingress Gateway & Spoke-Aware Egress Agent Gateway):** Authenticate all Standard and Enterprise callers uniformly at ingress, then route outbound data and MCP calls either to the shared pool or over unidirectional `/28` **Private Service Connect** consumer endpoints based strictly on signed context-token claims.
- **The Brain (Shared Hub Stateless Turn Orchestrator):** Stateless **Cloud Run** orchestrators (**ADK**, **LangGraph**, or **BYO**) serve both pooled and hybrid tenants at high concurrency with zero stored session state (or dispatch `Pattern C2` turns to a dedicated spoke runtime).
- **The Hands (Shared Hub Per-Session Sandboxes):** Ephemeral per-session **Agent Sandboxes in Gemini** execute untrusted parsers out-of-process behind a hardened **gVisor** boundary and discard state on session close so spoke data fetched during Turn 1 never lingers in shared worker memory for Turn 2.
- **The Vault (Shared Hub Auth Manager & Credential Broker):** Mints deterministic tenant- and spoke-scoped `2LO` STS tokens and checks out user-partitioned `3LO` or `BYO-OAuth` SaaS tokens seamlessly before, during, and after tier promotion.

### System Architecture & Core Subsystems (Cymbal on Google Cloud)

Figure 1 maps the **six core subsystems** across the shared Hub Control and Compute planes and the dual Data Plane (Shared Pool for Standard accounts alongside isolated `/28` PSC Enterprise Spokes), while Figures 1B and 1C contrast **Pattern C1 (Layer-Decoupled Hybrid)** and **Pattern C2 (Tier-Based Hybrid Bridge)** side by side:

![Figure 1: Pattern C Governed Hub-and-Spoke Hybrid Agent Platform Architecture](../diagrams/pattern-c-hybrid-psc.svg)

*Figure 1: Governed Hub-and-Spoke architecture placing the Front End upstream of the Shared Hub API Ingress Gateway (which invokes Customer BYO IdP Federation as a sidecar), keeping stateless Cloud Run orchestrators, Agent Sandboxes, AI Gateway to Model Garden, and Auth Manager inside one shared Hub while routing Enterprise tenants over unidirectional Private Service Connect spokes to dedicated CMEK databases and MCP servers.*

![Figure 1B: Pattern C1 Layer-Decoupled Hybrid Topology](../diagrams/pattern-c1-layer-hybrid-v7-topology.svg)

*Figure 1B: Pattern C1 Layer-Decoupled Hybrid keeping stateless Cloud Run Brain, Hands, sessions, and AI Gateway in a single shared Hub while routing customer-specific vectors, AlloyDB CMEK databases, and MCP servers over unidirectional Private Service Connect endpoints.*

![Figure 1C: Pattern C2 Tier-Based Hybrid Bridge Topology](../diagrams/pattern-c2-tier-hybrid-v7-topology.svg)

*Figure 1C: Pattern C2 Tier-Based Hybrid Bridge dispatching Standard tenants into a high-density pooled project while routing Enterprise tenants through an inline dynamic tier router into dedicated single-tenant spokes backed by reserved Gemini Provisioned Throughput (GSU).*

| **Core Subsystem** | **Standard Tier (Pooled Path)** | **Enterprise Tier (Hybrid Bridge Path)** |
| --- | --- | --- |
| **1. Ingress & Tier Dispatcher** | Shared ALB, Cloud Armor, Customer BYO IdP Federation (Cloud Identity Platform `1:1` issuer lock), Cloud KMS `ctx+jwt` | Same unified front door; enriches `ctx+jwt` with verified `subscription_tier` and spoke URIs (Section 1) |
| **2. Agent Registry & Governance** | Shared entitlement catalog & Egress PEP policies | Same centralized Agent Registry; adds per-tenant Natural Language Constraints (`NLCs`) and PSC route allowlists (Sections 1 and 4) |
| **3. Compute & Sandboxes** | Shared stateless Brain (`Cloud Run`) + ephemeral `gVisor` Agent Sandboxes | Shared stateless Brain (`Pattern C1`) or optional dedicated spoke runtime + reserved `GSU` (`Pattern C2`, Section 2) |
| **4. Session & Memory** | Shared **Cloud Firestore** + pooled **Memory Bank in Gemini** (server-side Control 1 proxy + IAM key-presence guard) | Dedicated spoke **Cloud Firestore** & regional CMEK **Memory Bank** (`Control 3B`, Section 3) |
| **5. Model Inference & Quotas** | Shared Gemini immutable prefix cache + **Memorystore** token-bucket bulkheads | Regional CMEK Gemini routing (`C1`) or reserved **Provisioned Throughput (`GSU`)** (`C2`, Section 4) |
| **6. Data & MCP Tool Fabric** | Shared MCP servers + **AlloyDB** forced row-level security (`RLS`) | Unidirectional `/28` **PSC** bridge to Spoke MCP servers + single-tenant CMEK databases with intra-tenant RBAC (Section 4) |

## 1. Identity, Authorization & Credential Brokerage (Ingress Gateway & The Vault)

In Pattern C, every tenant enters through the same **Customer BYO IdP Federation** (**Cloud Identity Platform** `1:1` issuer lock, with dedicated per-agent spoke `2LO` service accounts and workload federation provisioned with deterministic `sha256()` identifiers in [wif_and_memory_cel.tf](../pattern-c-hybrid-psc/terraform-hybrid-psc-blueprint/wif_and_memory_cel.tf)) and **Application / API Ingress Gateway** as Pattern A, receiving a **short-lived, configurable** DPoP token and a Cloud KMS-signed `ctx+jwt` token.

### Fail-Closed Topology Registry & Signed `ctx+jwt` Claims

Because Enterprise spokes expose private internal PSC consumer endpoints inside the Hub VPC, network reachability alone is never sufficient: a confused or prompt-injected Standard-tier turn must never dial FinVault's PSC endpoint. Before minting `ctx+jwt`, the Ingress Gateway strips untrusted client headers, verifies the caller's DPoP proof, and queries a fail-closed **Cloud Firestore** topology registry (cached in **Memorystore**). If the lookup fails or returns an unrecognized tier, the gateway returns `HTTP 403` (`HYBRID_ROUTER_UNKNOWN_TENANT_DENIED`) rather than falling back to the shared pool:

```json
{
  "typ": "ctx+jwt",
  "iss": "cymbal-ingress-gateway",
  "aud": "cymbal-agent-runtime",
  "sub": "priya@finvault.example.com",
  "tenant_id": "finvault",
  "subscription_tier": "enterprise_hybrid",
  "user_role": "sre_admin",
  "agent_id": "cymbal_regulatory_compliance_agent",
  "route_epoch": 2,
  "topology": {
    "compute_mode": "shared_hub_c1",
    "memory_resource": "projects/cymbal-finvault-spoke-prod/locations/us-central1/memoryBanks/mb-finvault",
    "egress_psc_host": "https://finvault-spoke.internal.cymbal.example",
    "psc_consumer_ip": "10.10.0.50",
    "psc_service_attachment": "projects/cymbal-finvault-spoke-prod/regions/us-central1/serviceAttachments/finvault-agent-spoke-psc"
  },
  "scope": ["2lo:finvault.spoke.telemetry.read", "3lo:finvault.jira.write"],
  "exp": 1801440000
}
```

### Preventing Cross-Spoke Impersonation & Bring-Your-Own-OAuth (`BYO-OAuth`)

**The Vault (Auth Manager & Out-of-Process Credential Broker)** and the Hub Tier Router enforce three linked protections outside the model:

- **Signed Route Binding (`Tenant ∩ User ∩ Agent`):** The router resolves the target internal HTTPS endpoint (shared Hub pool vs. the tenant's PSC consumer IP `10.10.0.50` / Private Cloud DNS hostname `https://finvault-spoke.internal.cymbal.example` backed by `ServiceAttachment` `projects/cymbal-finvault-spoke-prod/regions/us-central1/serviceAttachments/finvault-agent-spoke-psc`) strictly from the verified `tenant_id` inside `ctx+jwt` alongside the calling runtime's SPIFFE X.509 mTLS identity, rejecting any mismatched spoke request fail-closed (`HTTP 403 HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED`).
- **Bring-Your-Own-OAuth (`BYO-OAuth` / BYO-Credentials):** Standard pooled deployments typically register a single shared multi-tenant OAuth client inside Auth Manager for Jira or ServiceNow. Regulated enterprise customers often reject shared vendor OAuth apps during security audits. In Pattern C, FinVault supplies its own enterprise-managed OAuth Client ID and Client Secret, registered as a dedicated Auth Provider bound exclusively to `finvault` and encrypted under FinVault's **Cloud KMS** key.
- **Continuity of `2LO` & `3LO` Grants Across Promotion:** Because user `3LO` OAuth handles (`Jira`, `ServiceNow`) are partitioned in **The Vault** by `(tenant_id, user_id, required_scope)` rather than database IP, promoting a tenant from Pool to PSC Spoke requires zero user re-authentication or OAuth re-consent.

## 2. Compute & Execution: Stateless Hub Orchestrator, Agent Sandboxes & Dynamic Skills

Keeping **The Brain** (stateless **Cloud Run** orchestrator across **ADK**, **LangGraph**, or **BYO**) and **The Hands** ([Agent Sandboxes in Gemini](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox)) inside the shared Hub avoids duplicating idle compute clusters across dozens of mid-market enterprise accounts (`Pattern C1`). When an Enterprise tier mandates physical compute isolation or guaranteed burst throughput (`Pattern C2`), the Tier Dispatcher forwards verified `ctx+jwt` turns over PSC to a dedicated spoke runtime backed by reserved **Gemini Provisioned Throughput (`GSU`)** (note: Google Cloud measures Provisioned Throughput in Generative AI Scale Units).

- **Per-Turn Memory Reclamation Protects Spoke Data:** Stateless per-turn worker reclamation and ephemeral **gVisor** **Agent Sandboxes** ensure that telemetry fetched from FinVault's dedicated PSC spoke during Priya's turn is never left in shared container RAM for a subsequent RetailStream turn.
- **Spoke-Scoped Dynamic Runtime Skills:** While baseline `SKILL.md` playbooks remain warm in the shared prompt prefix, Enterprise custom skills load per turn from each tenant's dedicated spoke CMEK **Cloud Storage** bucket using its brokered `2LO` identity.

### Fail-Closed Topology Resolution in ADK

The same agent codebase serves both Standard and Enterprise tenants by resolving verified `ctx+jwt` topology claims in an ingress callback. Crucially, the callback **must fail closed** for hybrid/enterprise tenants (never defaulting an `enterprise_hybrid` turn back to the shared pool if a claim is missing or `None`):

```python
"""Fail-closed Hybrid Topology Resolver for ADK."""

from google.adk.agents.callback_context import CallbackContext

POOLED_MEMORY_URI = "projects/cymbal-pool-prod/locations/us-central1/memoryBanks/mb-shared"
POOLED_EGRESS_HOST = "https://shared-pool.internal.cymbal.example"


async def resolve_hybrid_topology_callback(
    callback_context: CallbackContext,
) -> None:
    """Binds verified tenant spoke or pool endpoints from signed ctx+jwt (fail-closed)."""
    claims = callback_context.state.get("verified_ctx_jwt")
    if not claims or not claims.get("tenant_id"):
        raise PermissionError("E_UNVERIFIED_CONTEXT: Missing verified ctx+jwt.")

    tier = claims.get("subscription_tier")
    topology = claims.get("topology") or {}

    if tier == "enterprise_hybrid":
        mem_uri = topology.get("memory_resource")
        psc_host = topology.get("egress_psc_host")
        if not mem_uri or not psc_host:
            raise PermissionError(
                "E_MISSING_SPOKE_TOPOLOGY: Enterprise hybrid token missing spoke URI; "
                "refusing fail-open fallback to shared pool."
            )
        callback_context.state["temp:memory_bank_uri"] = mem_uri
        callback_context.state["temp:egress_psc_host"] = psc_host
    elif tier == "standard_pooled":
        callback_context.state["temp:memory_bank_uri"] = POOLED_MEMORY_URI
        callback_context.state["temp:egress_psc_host"] = POOLED_EGRESS_HOST
    else:
        raise PermissionError(f"E_UNKNOWN_TIER: Unrecognized subscription_tier={tier!r}.")
```

## 3. Session & Memory Layer: Firestore Checkpoints, Memory Bank Graduation & Live State Sync

Active sessions persist in **Cloud Firestore** (`{tenant_id}:{user_id}:{session_id}`), while **Memory Bank in Gemini** enforces **Control 1** (exact-match `tenant_id`, `lob`, `user_id`, `agent_id` scopes via the server-side proxy in 1,000-tenant pools) and **Control 2** (`roles/aiplatform.memoryUser` + `aiplatform.googleapis.com/memoryScope` IAM CEL on dedicated per-agent spoke service accounts, provisioned in [wif_and_memory_cel.tf](../pattern-c-hybrid-psc/terraform-hybrid-psc-blueprint/wif_and_memory_cel.tf)).

### Control 3A & 3B: Shared Pool vs. Dedicated CMEK Spoke Custody

Because **Cloud KMS CMEK** attaches at the project and regional resource boundary, graduating an upgraded tenant to true per-tenant key custody splits state storage cleanly by tier without rewriting retrieval code:

| **State & Memory Dimension** | **Standard Tier (RetailStream - Pooled)** | **Enterprise Tier (FinVault - Hybrid Spoke)** |
| --- | --- | --- |
| **Active Session Checkpoints** | Shared **Cloud Firestore** partitioned by `{tenant_id}:{user_id}:{session_id}` | Dedicated **Cloud Firestore** database inside `cymbal-finvault-spoke-prod` |
| **Long-Term Memory Bank** | Shared **Memory Bank in Gemini** (server-side Control 1 proxy + IAM key-presence guard; optional per-cell IAM CEL) | Dedicated regional **Memory Bank** inside the spoke's `VPC-SC` perimeter with per-agent SA IAM `memoryScope` CEL (`Control 3B`) |
| **Encryption Custody** | Shared platform KMS key + per-tenant AEAD envelope encryption | Customer-owned regional **Cloud KMS CMEK** key |
| **Residency & Revocation** | Logical tenant deletion in shared region | Hard regional pinning (`Control 3A`); revoke IAM key-user bindings (seconds) + disable CMEK (eventually consistent `~1 min` to hours across KMS endpoints), paired with the `<= 30s` KMS heartbeat for `<60s` runtime lockout ahead of async native storage KEK caches (per [Part 2](pattern-b-sovereign-silo.md)) |

When **RetailStream** upgrades from Standard Pool to Enterprise Hybrid, **Control 3A** pins extraction and storage endpoints to its contracted region (`us-central1` or `europe-west1`), and **Control 3B** graduates RetailStream to a dedicated regional CMEK **Memory Bank** instance by updating its tenant topology routing metadata in **Cloud Firestore** (`route_epoch`) with zero changes to agent application code. Note that disabling a Cloud KMS key version is reversible, eventually consistent across KMS endpoints, and does not immediately evict warm database Key Encryption Key (`KEK`) caches; workloads requiring a sub-60-second halt pair IAM key revocation + spoke CMEK disablement with the active `<= 30s` KMS heartbeat and `<5s` **Memorystore** cache-unlink pattern detailed in [Part 2](pattern-b-sovereign-silo.md).

## 4. Governed Egress, Private Service Connect, Data Layer & Zero-Downtime Promotion

### Why Unidirectional `/28` Private Service Connect Beats VPC Peering

Traditional VPC Network Peering hits operational walls quickly in multi-tenant B2B SaaS: it exposes broad subnet routing, hits per-VPC peering quota ceilings well before reaching hundreds of enterprise tenants, and fails whenever two enterprise customers use overlapping internal RFC 1918 address spaces (such as `10.40.0.0/20`). Pattern C replaces VPC Peering with **Private Service Connect (`PSC`)** paired with **Agent-to-Anywhere Egress Agent Gateway** screening (**Model Armor**, **Cloud DLP**, and **Memorystore** token-bucket bulkheads) and **context caching in Gemini** (minimum immutable prefix thresholds vary by model generation, `2,048` / `4,096` / `6,144` tokens, delivering **up to 90%–95% discounts on cached input tokens** on supported Gemini models per Google Cloud documentation):

- **Zero CIDR Collisions Across Enterprise Spokes:** Every spoke VPC can reuse the exact same internal subnet range (`10.40.0.0/20`) behind a producer `ServiceAttachment` (`connection_preference = "ACCEPT_MANUAL"`) backed by a `/28` PSC NAT subnet.
- **Strictly Unidirectional Zero-Trust Initiation:** Connections initiate solely outbound from the Hub's PSC consumer endpoint into the target `ServiceAttachment`; a spoke network can never initiate reverse connections into the Hub or laterally into another customer's spoke.
- **Scale, Quota & NAT Port Planning:** For large fleets (thousands of concurrent agent sessions across dozens of spokes), size producer PSC NAT subnets for peak concurrent TCP flows (expanding beyond `/28` or attaching additional NAT subnets to avoid SNAT port exhaustion), enforce HTTP/2 or gRPC connection pooling at the Egress Agent Gateway, set explicit `consumer_accept_lists` connection limits, shard Hub consumer VPCs per region when approaching consumer endpoint quotas, and monitor per-tenant **Agent Sandbox** and gateway concurrency limits.
- **Independent Spoke MCP Re-Verification (Never Implicit Network Trust):** Private PSC transport does not grant implicit authorization. Each Spoke MCP Server independently verifies the `ctx+jwt` signature against the Hub's **Cloud KMS** public key, checks the caller's DPoP thumbprint and downscoped `2LO`/`3LO` (`BYO-OAuth`) token, and enforces intra-tenant RBAC before touching data.

Whether a tenant currently routes to the shared Hub pool or a dedicated PSC spoke consumer endpoint, the exact same 4-engine data-lock contract applies:

| **Database Engine** | **How Pooled RLS & Dedicated PSC Spoke Isolation Are Enforced** |
| --- | --- |
| **AlloyDB for PostgreSQL & Cloud SQL** | Pooled Standard tier uses transaction-scoped session claims under forced row-level security; graduated Enterprise spokes run dedicated CMEK clusters behind PSC `ServiceAttachment` endpoints with intra-tenant role/agent RBAC. |
| **Spanner** | Pooled multi-tenant tables use **FGAC** and definer-rights views; Enterprise spokes route to dedicated regional CMEK instances or isolated databases without SQL rewrites. |
| **Cloud Firestore** | Atomic Compare-And-Swap (`CAS`) transactions govern `route_epoch` cutover pointers alongside CMEK-encrypted per-tenant session collections. |
| **BigQuery** | Pooled single-SA datasets use per-tenant datasets or gateway-enforced parameterized queries (since BigQuery RAPs filter by `SESSION_USER()`); Enterprise spokes bind dedicated regional CMEK datasets with `SESSION_USER()` RAPs and policy tags for sovereign analytics and Zero-PII OpenTelemetry attribution. |

Even inside a single-tenant Enterprise PSC Spoke, keep **intra-tenant** `Tenant ∩ User ∩ Agent` row-level security enabled on **AlloyDB for PostgreSQL** under a non-bypass LOGIN / IAM database role (defined in [hybrid_spoke_rbac_rls.sql](../pattern-c-hybrid-psc/solution-implementation/hybrid_spoke_rbac_rls.sql)) so a `read_only_analyst` can neither `INSERT`, `UPDATE`, nor `DELETE` episodic memories (*always pair a `PERMISSIVE` base policy with `AS RESTRICTIVE` policies covering `INSERT`, `UPDATE`, and `DELETE` alongside `REVOKE`/`GRANT`; `RESTRICTIVE`-only tables return `0` rows in PostgreSQL*):

```sql
CREATE EXTENSION IF NOT EXISTS vector;
REVOKE ALL ON TABLE hybrid_spoke_episodic_memory FROM PUBLIC;
GRANT SELECT, INSERT, UPDATE ON TABLE hybrid_spoke_episodic_memory TO cymbal_hybrid_mcp_app;
ALTER TABLE hybrid_spoke_episodic_memory ENABLE ROW LEVEL SECURITY;
ALTER TABLE hybrid_spoke_episodic_memory FORCE ROW LEVEL SECURITY;

-- 1. PERMISSIVE base policy: locks reads to verified tenant + agent_id inside the spoke
CREATE POLICY spoke_memory_base_rls_policy ON hybrid_spoke_episodic_memory
  AS PERMISSIVE
  FOR ALL
  USING (
    tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
    AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
    AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin', 'read_only_analyst')
  )
  WITH CHECK (
    tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
    AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
    AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
  );

-- 2. RESTRICTIVE INSERT, UPDATE & DELETE RBAC policies: block read_only_analyst mutations
CREATE POLICY spoke_memory_insert_rbac_policy ON hybrid_spoke_episodic_memory
  AS RESTRICTIVE
  FOR INSERT
  WITH CHECK (
    tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
    AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
    AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
  );

CREATE POLICY spoke_memory_update_rbac_policy ON hybrid_spoke_episodic_memory
  AS RESTRICTIVE
  FOR UPDATE
  USING (
    tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
    AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
    AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
  )
  WITH CHECK (
    tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
    AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
    AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
  );

CREATE POLICY spoke_memory_delete_rbac_policy ON hybrid_spoke_episodic_memory
  AS RESTRICTIVE
  FOR DELETE
  USING (
    tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
    AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
    AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
  );
```

### Putting It All Together: Zero-Downtime Live Tier Promotion Trace (`execute_zero_downtime_tier_upgrade`)

Figure 2 traces how **RetailStream** promotes live from Shared Pool to a dedicated `/28` PSC Spoke with zero cutover downtime and `0` dropped sessions (implemented in [pattern_c_hybrid_router_and_migrator.py](../pattern-c-hybrid-psc/solution-implementation/pattern_c_hybrid_router_and_migrator.py)):

![Figure 2: Pattern C Private Service Connect and Zero-Downtime Live Tier Promotion Sequence](../diagrams/pattern-c-live-tier-promotion-swimlane.svg)

*Figure 2: Sequence swimlane tracing RetailStream's live promotion from Pattern A Shared Pool to an Enterprise Private Service Connect Spoke across `SHADOW_SYNC` dual-writes, CMEK backfill and `SHA-256` parity verification, atomic Cloud Firestore Compare-And-Swap pointer flip, and 30-second epoch drain.*

| **Migration Phase** | **Platform Action** | **Live Traffic Impact** |
| --- | --- | --- |
| **1. Provision Spoke & Wire PSC** | Apply Terraform ([terraform-hybrid-psc-blueprint](../pattern-c-hybrid-psc/terraform-hybrid-psc-blueprint/README.md)) to stamp `cymbal-retailstream-spoke-prod`, Cloud KMS CMEK, `/28` PSC `ServiceAttachment`, and optional `BYO-OAuth` provider | Zero impact; tenant continues running on shared pool (`route_epoch = N`) |
| **2. Enable `SHADOW_SYNC` Dual-Writes** | Switch routing state to `SHADOW_SYNC`; active reads stay on Shared Pool while new session and memory writes dual-commit to both Pool and Spoke | Zero read pause; active sessions stay connected |
| **3. CMEK Backfill & `SHA-256` Parity Gate** | Stream historical rows and embeddings over PSC under the spoke CMEK key, then compare canonical `SHA-256` digests (`pool_sha256 == spoke_sha256`), aborting fail-closed on any drift | Zero cutover until `100%` checksum parity passes |
| **4. Atomic Firestore CAS Flip** | Run a single **Cloud Firestore** CAS transaction flipping the tenant routing pointer from the shared Hub pool to the dedicated PSC consumer endpoint (`route_epoch = N + 1`) and raising tier limits (`8,000` output token cap, regional CMEK Gemini) | Next turn's `ctx+jwt` routes immediately to the Spoke |
| **5. Drain `epoch N` (`30s`) & Purge Pool** | Wait for in-flight `epoch N` turns to complete (`0` dropped sessions), then asynchronously tombstone and unlink residual pooled rows | Zero lost in-flight writes; tenant is 100% isolated in its Spoke |

1. **Trigger Tier Upgrade & Serve Baseline Pool (`Step 1`):** RetailStream SREs sign in via Microsoft Entra ID (**Customer BYO IdP Federation** via Cloud Identity Platform), verify `ctx+jwt`, and continue running turns against the shared pool while Terraform stamps `cymbal-retailstream-spoke-prod` and its `/28` PSC `ServiceAttachment`.
2. **Start `SHADOW_SYNC` Dual-Writes (`Step 2`, `route_epoch = N`):** Calling `execute_zero_downtime_tier_upgrade` switches RetailStream's routing state to `SHADOW_SYNC`: active reads stay on Shared Pool while new session and memory writes dual-commit to both Pool and Spoke.
3. **Backfill & Verify `100%` `SHA-256` Parity Gate (`Step 3`):** Historical rows and embeddings backfill over PSC under RetailStream's dedicated **Cloud KMS CMEK** key; canonical `SHA-256` digests are verified across Pool and Spoke, aborting fail-closed on any mismatch.
4. **Keep In-Flight Turns Unpaused (`Step 4`):** Concurrent `epoch N` sessions keep executing cleanly while preflight PSC health and `HTTP 403` cross-spoke canary checks pass.
5. **Execute Atomic Firestore CAS Flip (`Step 5`, `route_epoch = N + 1`):** A single **Cloud Firestore** CAS transaction flips RetailStream's target pointer from the shared pool to its PSC consumer endpoint (`https://retailstream-spoke.internal.cymbal.example` -> `ServiceAttachment` `retailstream-agent-spoke-psc`) with zero cutover downtime.
6. **Serve via `/28` PSC, Drain `epoch N` (`30s`) & Purge Pool (`Step 6`):** New turns route over RetailStream's PSC consumer IP while in-flight `epoch N` turns finish (`0` dropped sessions), then residual pooled rows are asynchronously tombstoned and unlinked.

<!-- GENUINE_3P_BEFORE_AFTER_START -->

### Verified Live Before-vs-After Cloud Console & Commercial SaaS Proofs

> [!IMPORTANT]
> **Two Live Before-to-After Proof Pairs (`PC-BA-01` Atlassian Jira Cloud `3LO` Scoping & `PC-BA-02` Shared Hub VPC to Dedicated FinVault PSC Spoke VPC):** All `4` live `2880x1620` Retina captures below verify the scoping and network boundary behavior traced in Figure 2 (see the [Verification Atlas](saas-10-visual-verification-and-redteam-atlas.md) and [Part 3 Internal Implementation Guide](../docs/internal-guides/pattern-c-hybrid-psc-internal-guide.md) for the complete cross-pattern proof ledger).

#### Before: Unfiltered Atlassian Jira Cloud Board (`PC-BA-01`)
**Provider:** Atlassian Jira Cloud (enterprise sandbox board)

![Pattern C BEFORE: Unfiltered live Atlassian Jira Cloud Scrum board on gcp-team-sbiarllr.atlassian.net exposing all 6 mixed tickets SCRUM-5 through SCRUM-10 across 4 columns.](../screenshots/verified-cloud-console/saas_06_atlassian_jira_confluence.png)
*PC-BA-01 BEFORE: Without per-user `3LO` OAuth and scope filtering, all 6 mixed issues (`SCRUM-5` through `SCRUM-10`) appear simultaneously across all 4 board columns.*

#### After: Scoped `3LO` Jira Board View Isolating Authorized OAuth Issues (`PC-BA-01`)
**Provider:** Atlassian Jira Cloud (enterprise sandbox board) · **Filter:** `textfields ~ "3LO*"` (`SCRUM-5` and `SCRUM-6`)

![Pattern C AFTER: Live Atlassian Jira Cloud board on gcp-team-sbiarllr.atlassian.net after applying 3LO scope filtering, showing strictly SCRUM-5 and SCRUM-6 while To Do, In Review, and Done show 0 issues.](../screenshots/verified-cloud-console/pattern_c_after_jira_3lo_scoped_issue.png)
*PC-BA-01 AFTER: Scoped `3LO` filtering isolates `SCRUM-5` and `SCRUM-6` (`In Progress 2`, `0` issues in other columns), paired with server-side `3LO` (`BYO-OAuth`) and cross-spoke `HTTP 403` enforcement at the egress gateway.*

#### Before: Shared Commercial Hub VPC & `/28` PSC NAT Subnet (`PC-BA-02`, `<HUB_PROJECT_ID>`)
**Provider:** Google Cloud Console (`VPC Network`, `cymbal-pattern-c-hub-vpc`)

![Pattern C BEFORE: Live Google Cloud VPC Subnets tab for cymbal-pattern-c-hub-vpc in cymbal-ge-hub-2026 showing cymbal-hub-app-us-west1 10.240.0.0/24 and cymbal-psc-nat-us-west1 10.240.10.0/28.](../screenshots/verified-cloud-console/pattern_c_before_shared_hub_vpc.png)
*PC-BA-02 BEFORE: Standard accounts start in the shared Hub VPC (`cymbal-hub-app-us-west1` `10.240.0.0/24`; sandbox screenshot also displays `10.240.10.0/28`; in production PSC, the `/28` NAT subnet resides strictly in the Producer Spoke VPC alongside the `ServiceAttachment`).*

#### After: Dedicated FinVault PSC Spoke VPC (`PC-BA-02`, `<SPOKE_PROJECT_ID>`)
**Provider:** Google Cloud Console (`VPC Network`, `cymbal-pattern-c-finvault-spoke-vpc`)

![Pattern C AFTER: Live Google Cloud VPC Subnets tab for cymbal-pattern-c-finvault-spoke-vpc in the dedicated enterprise spoke project showing isolated subnet cymbal-finvault-spoke-us-west1 10.140.0.0/24.](../screenshots/verified-cloud-console/pattern_c_after_dedicated_finvault_spoke_vpc.png)
*PC-BA-02 AFTER: Enterprise accounts route over unidirectional `/28` Private Service Connect into their isolated Spoke VPC (`10.140.0.0/24` in separate `<SPOKE_PROJECT_ID>`) with zero VPC peering.*

<!-- GENUINE_3P_BEFORE_AFTER_END -->

## 5. Key Takeaways, Upcoming Posts & Conclusion

**Pattern C (Hybrid Bridge)** gives B2B SaaS providers a practical middle path between shared pooling and full project-per-tenant silos. Keeping **Policy Gateways**, **The Brain**, **The Hands**, and **The Vault** in one shared Hub while bridging dedicated CMEK databases, `BYO-OAuth` credentials, and private MCP servers over unidirectional **Private Service Connect** spokes lets customers start in **Pattern A** and graduate live with zero downtime as compliance requirements grow:

| **Packaging Pattern** | **Primary Fit** | **Infrastructure & Data Boundary** |
| --- | --- | --- |
| **Pattern A: Governed Pool** | Default for Standard & commercial SaaS tiers | Shared compute pool + ephemeral `gVisor` sandboxes, per-tenant IAM, shared platform KMS key + AEAD envelope encryption, and forced database row-level security |
| **Pattern B: Dedicated Silo** | Strict sovereign cloud or defense isolation mandates | Dedicated Google Cloud project, `VPC-SC` perimeter, IAM Principal Access Boundary, dedicated agent runtime, and sub-60s Cloud HSM kill-switch |
| **Pattern C: Hybrid Bridge** | Multi-tier SaaS serving regulated Enterprise accounts | Shared Hub + unidirectional `/28` Private Service Connect spokes to dedicated CMEK databases, `BYO-OAuth`, and MCP servers (`C1`), with optional dedicated spoke runtime + `GSU` Provisioned Throughput (`C2`) and zero-downtime live tier promotion |

### What Comes Next in This Series

- **[Part 4: Topology Decision Guide & Multi-Agent Catalog](decision-guide-agentic-triad.md):** Bringing **Patterns A, B, and C** together into a 3-axis topology decision model, orchestrating shared and private catalog agents (`A2A`) with **Agent Registry Standalone Skills (`SKILL.md`)**, and federating cleanly across multi-cloud SaaS estates.

### Conclusion: Deploy and Test the Hybrid Bridge Architecture

By encoding tenant topology inside Cloud KMS-signed `ctx+jwt` claims and bridging over unidirectional **Private Service Connect**, SaaS providers graduate accounts from shared pooling to sovereign data spokes under a **shared responsibility model** (where Google Cloud secures the underlying managed services and PSC transport, while the SaaS provider and enterprise customers govern corporate IdPs, `BYO-OAuth` app credentials, spoke CMEK key lifecycles, `ACCEPT_MANUAL` producer approvals, IAM/RLS policies, and compliance sign-offs). For the companion runnable Pattern A pooled starter (`examples/pattern-a-pooled`) that extends cleanly across the Hybrid Bridge with zero application forks, see [Part 1](pattern-a-pooled.md).

Explore Google Cloud's public reference samples at [GoogleCloudPlatform/generative-ai](https://github.com/GoogleCloudPlatform/generative-ai), or deploy two isolated VPCs, a Regional Internal Application Load Balancer + `/28` **Private Service Connect** `ServiceAttachment`, and live atomic **Cloud Firestore** CAS tier promotion from this repository's companion starter ([examples/pattern-c-hybrid-psc/README.md](../examples/pattern-c-hybrid-psc/README.md)):

```bash
cd examples/pattern-c-hybrid-psc
./deploy.sh    # Provisions Hub + Spoke VPCs, /28 PSC ServiceAttachment, Firestore router, and 3 Cloud Run services
./verify.sh    # Verifies live BEFORE (shared_pool) -> atomic Firestore CAS promotion -> AFTER (enterprise_spoke, 0 drops)
./destroy.sh   # Tears down all billable resources cleanly
```

![Pattern C Runnable Deployment Proof: Live Google Cloud Private Service Connect service details for cymbal-patc-spoke-psc-686975 showing Connected forwarding rules 1 and NAT IP addresses in use 1.](../screenshots/verified-cloud-console/exec_pattern_c_psc_service_attachment.png)
*Pattern C Runnable Deployment Proof: Live Network Services Console view after running `examples/pattern-c-hybrid-psc`, confirming active `/28` PSC `ServiceAttachment` `cymbal-patc-spoke-psc-686975` (`Connected forwarding rules: 1`).*

## References

- [Private Service Connect Overview](https://cloud.google.com/vpc/docs/private-service-connect)
- [Cloud Run Direct VPC Egress](https://cloud.google.com/run/docs/configuring/vpc-direct-vpc)
- [Cloud Firestore Transactions & Atomic Compare-And-Swap](https://cloud.google.com/firestore/docs/manage-data/transactions)
- [AlloyDB Customer-Managed Encryption Keys (CMEK)](https://cloud.google.com/alloydb/docs/cmek)
- [Agent Sandboxes in Gemini Documentation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox)
- [Google Cloud Architecture Center: Multi-tenant agentic AI system](https://docs.cloud.google.com/architecture/multi-tenant-agentic-ai-system)
- [Context Caching in Gemini Overview](https://docs.cloud.google.com/gemini/platform/models/capabilities/context-caching)

## What's next

- **Companion Presentations & Editable Diagrams:**
  - [Open Part 3 (12-Slide Unified Master Deck) in Google Slides ↗](https://docs.google.com/presentation/d/1pMbcBaIa3XajlphcWjif_4ylrmGoNBiCOqqUEJhz46c/edit?resourcekey=0-nfE6x8lGqVjWoF7MRHA2IQ) · [Download `.pptx`](../slides/pattern-c-hybrid-psc-12slide-master-deck.pptx)
  - [Figure 1 Pattern C Hybrid PSC (`.drawio`)](../diagrams/pattern-c-hybrid-psc.drawio) · [Figure 1B Pattern C1 Layer Hybrid (`.drawio`)](../diagrams/pattern-c1-layer-hybrid-v7-topology.drawio) · [Figure 1C Pattern C2 Tier Hybrid (`.drawio`)](../diagrams/pattern-c2-tier-hybrid-v7-topology.drawio) · [Figure 2 Live Tier Promotion Swimlane (`.drawio`)](../diagrams/pattern-c-live-tier-promotion-swimlane.drawio)
- **Implementation Guide, Migration Suite & Multi-Tab Google Doc:**
  - [Part 3 Internal Architecture & Implementation Guide (`Tab 2`)](../docs/internal-guides/pattern-c-hybrid-psc-internal-guide.md) · [Terminology Bible (`Tab 3`)](../docs/internal-guides/terminology-bible.md)
  - [Hybrid Router & Live Migrator (`pattern_c_hybrid_router_and_migrator.py`)](../pattern-c-hybrid-psc/solution-implementation/pattern_c_hybrid_router_and_migrator.py) · [Spoke AlloyDB RLS DDL (`hybrid_spoke_rbac_rls.sql`)](../pattern-c-hybrid-psc/solution-implementation/hybrid_spoke_rbac_rls.sql) · [Zero-Downtime Migration Suite (`run_tier_migration_suite.py`)](../pattern-c-hybrid-psc/zero-downtime-tier-upgrade-suite/run_tier_migration_suite.py) · [Terraform Hybrid PSC Blueprint](../pattern-c-hybrid-psc/terraform-hybrid-psc-blueprint/README.md) · [Hub WIF & Spoke Memory Bank CEL (`wif_and_memory_cel.tf`)](../pattern-c-hybrid-psc/terraform-hybrid-psc-blueprint/wif_and_memory_cel.tf)
  - [Open Part 3 Multi-Tab Google Doc ↗](https://docs.google.com/document/d/1T-2w2EYTgIJx195EmXvwt5Qg0UiK90ZsjoXcNbrMl0I/edit?resourcekey=0-I2qSR0LlhnB9ul1V-gZwPw) · [Download Clean Customer `.docx`](../docs/word/pattern-c-hybrid-psc.docx)
- **Series Navigation:**
  - **Previous:** [Part 2: Pattern B Dedicated Sovereign Silos](pattern-b-sovereign-silo.md) · **Next:** [Part 4: Topology Decision Guide & Multi-Agent Catalog](decision-guide-agentic-triad.md) · [Verification Atlas](saas-10-visual-verification-and-redteam-atlas.md)

*Disclaimer: Cymbal CloudOps, FinVault Bank, and RetailStream are fictional examples. This guide and its companion sample are for informational purposes only, are not an officially supported Google product, and do not constitute legal or compliance advice.*

<!-- E2E_FLOW_START -->
<!-- Canonical Step-by-Step Logical & Technical E2E Flows served dynamically from diagrams/diagram_e2e_flows.json via toggleInlineFigureFlow(diagId) -->
<!-- E2E_FLOW_END -->
