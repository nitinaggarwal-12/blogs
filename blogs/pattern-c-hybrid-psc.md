---
title: "Building Multi-Tenant AI Agents on Google Cloud, Part 3: Pattern C, The Hybrid Bridge Architecture"
status: "PUBLISH_READY"
subtitle: "How B2B SaaS providers extend a shared pooled agent platform with two-path Private Service Connect enterprise spokes, BYO-OAuth, and online live tier promotion."
series: "Part 3 of 4 · Building Multi-Tenant Agentic AI Systems for B2B SaaS on Google Cloud"
workstream: "Part 3: Pattern C (Hybrid Bridge & Live Tier Promotion)"
authors: "Google Cloud Forward Deployed Engineering & AI Architecture Team"
target_audience: "Enterprise SaaS Architects, Cloud Networking & Security Engineers, and Platform SRE Leads"
reading_time: "16 min read"
tags: ["Gemini platform", "B2B SaaS", "Pattern C Hybrid", "Private Service Connect", "VPC Service Controls", "BYO-OAuth", "Live Tier Promotion", "ADK", "Agent Sandboxes", "Memory Bank", "Auth Manager", "AlloyDB", "Cloud Architecture Center"]
canonical_architecture: "https://docs.cloud.google.com/architecture/multi-tenant-agentic-ai-system"
diagrams: ["pattern-c-tenant-journey", "pattern-c1-topology", "pattern-c2-topology", "pattern-c-tier-promotion"]
editable_slides: "slides/pattern-c-deck.pptx"
---

# Building Multi-Tenant AI Agents on Google Cloud, Part 3: Pattern C, The Hybrid Bridge Architecture

*How B2B SaaS providers extend a shared pooled agent platform with two-path Private Service Connect enterprise spokes, BYO-OAuth, and online live tier promotion.*

**Series:** Part 3 of 4 · Building Multi-Tenant Agentic AI Systems for B2B SaaS on Google Cloud

**Contributors:** Google Cloud Forward Deployed Engineering & AI Architecture Team

In [Part 1 (Series Overview & Strategy)](https://medium.com/google-cloud/building-multi-tenant-agentic-ai-systems-using-gemini-enterprise-agent-platform-for-b2b-saas-5075a8dfd1db), we introduced the three multi-tenant packaging topologies for B2B SaaS agentic AI, and in [Part 2 (Pattern A: The Pooled Architecture)](https://medium.com/@jjuneja/building-multi-tenant-agentic-ai-systems-using-gemini-agent-platform-for-b2b-saas-part-2-the-37d05fb30b5d) (companion sample at [GoogleCloudPlatform/generative-ai](https://github.com/GoogleCloudPlatform/generative-ai/tree/main/agents/pooled-multi-tenant-agents); extended guide in [pattern-a-pooled.md](pattern-a-pooled.md)), we built the shared, high-density baseline. In practice, a hybrid architecture is **not** something a B2B SaaS business has to build on day one: it is an **extension of the pooled pattern**. Most customers onboard onto **Pattern A**, and later a subset of mid-market and enterprise accounts require dedicated Customer-Managed Encryption Key (`CMEK`) databases, regional data residency, customer-owned OAuth app registrations, or private Model Context Protocol (`MCP`) servers without duplicating a full single-tenant platform per customer. Regulated buyers can also onboard directly onto **Pattern C (Hybrid Bridge)** or onto **Pattern B (Dedicated Silo)**, covered in the upcoming Part 4 (preview guide in [pattern-b-sovereign-silo.md](pattern-b-sovereign-silo.md)).

**What the hybrid pattern means to the business:** Beyond networking, Pattern C gives a SaaS provider two direct commercial levers:

- **Lower operational overhead and infrastructure cost than per-tenant silos:** Keeping the compute plane, ingress, and governance shared across customers while giving regulated accounts dedicated data sources avoids running, patching, and scaling an isolated runtime fleet for every enterprise logo.
- **Bi-directional tenant mobility across the contract lifecycle:** A customer can start on shared pooled infrastructure and later move to a dedicated database spoke, **or move back** to the shared pool, as their size, workload profile, or contract terms change, all behind the same SaaS URL and agent codebase.

This post goes deep on **Pattern C (Hybrid Bridge)** and one of B2B SaaS's hardest day-two challenges: **online live tier promotion**. You will learn how to keep **Policy Gateways**, **The Brain**, **The Hands**, and **The Vault** (Auth Manager) inside one shared Hub (with sessions and memory staying in the Hub compute plane by default, and optional spoke CMEK custody when contracts demand it), how to connect Enterprise spokes over **two distinct Private Service Connect (`PSC`) paths**, and how to design a six-phase, fail-closed migration from Shared Pool to Enterprise Spoke. Throughout, we clearly separate what runs live in the companion starter (the Phase 4 atomic Firestore route flip and fail-closed routing) from the full production design blueprint. Every hop enforces our core invariant outside the model so **Tenant A's users can never read Tenant B's data, User B can never retrieve Coworker A's private sessions or OAuth grants, and Agent A can never invoke Agent B's restricted tools.**

## Use Case

On **Cymbal CloudOps**, **FinVault Bank** (`finvault`, Enterprise tier) operates with a dedicated **Private Service Connect** spoke (`cymbal-finvault-spoke-prod`) where on-call SRE **Priya** (`priya@finvault.example.com`) runs both the **SRE Diagnostic Agent** and **Regulatory Compliance Agent** against FinVault's dedicated CMEK database and private Jira MCP workflows. Meanwhile, **RetailStream** (`retailstream`) started on day one as a Standard-tier customer inside the shared **Pattern A** pool.

Mid-quarter, **RetailStream** expands into regulated production workflows and signs an Enterprise compliance addendum setting three hard conditions:

- **Dedicated Data & Optional Memory Custody:** Operational telemetry, raw incident logs, and custom runbooks must move into a dedicated spoke (hosted either as an isolated VPC or dedicated database within a large cluster in the **same Google Cloud project** or inside a **dedicated Google Cloud project** such as `cymbal-retailstream-spoke-prod` with a VPC Service Controls (`VPC-SC`) perimeter) encrypted with a customer-held **Cloud KMS CMEK** key (per-tenant CMEK requires a dedicated AlloyDB cluster or Cloud SQL instance, or a dedicated database in Spanner/Firestore). Because RetailStream's addendum also covers conversation memories, it opts into dedicated regional spoke CMEK custody (`Control 3B`); tenants without that clause keep sessions and memory in the shared Hub compute plane.
- **Private Tool Execution & Bring-Your-Own-OAuth (`BYO-OAuth`):** Internal MCP tools touching RetailStream's ticketing and ledger APIs must stay unreachable from the public internet behind a unidirectional PSC endpoint, authenticated using RetailStream's own enterprise OAuth app registration rather than a shared vendor client secret.
- **Dedicated Capacity Option & Online Upgrade:** During P0 outages, Enterprise turns can optionally bind reserved **Gemini Provisioned Throughput** (`PT`) on a dedicated runtime (`Pattern C2`), and the move from Shared Pool to Enterprise Spoke must keep the same SaaS URL with an atomic route cutover, safe epoch draining, and a rollback window rather than a disruptive full-platform rebuild.

*Scope note:* Enterprise agents can also be triggered asynchronously by alerts, chat integrations, or background schedules under a delegated workload identity model (covered in an upcoming installment on long-running asynchronous workflows); this guide focuses on interactive, user-initiated turns and online live tier promotion.

## Disaggregated Brain

Pattern C demonstrates why the **Disaggregated Brain** pays off operationally. Rather than duplicating the entire SaaS platform, Hybrid decouples multi-tenancy along **two orthogonal axes** so platform teams can dial isolation up per layer without forking agent code:

- **Axis 1: Layer Decoupling (`Pattern C1` - Shared Hub Compute + Dedicated Data/MCP Spokes):** **The Brain**, **The Hands**, and (by default) **active sessions and Memory Bank** stay inside Cymbal's shared Hub compute plane, preserving single-fleet CI/CD and shared prompt-prefix caching (note that the shared Hub still processes decrypted prompts and tool outputs in memory during an active turn; choose `Pattern C2` when a contract forbids shared runtime memory). Customer-specific databases, raw logs, and private MCP servers live in a dedicated spoke (same project or dedicated project) connected via two separate PSC paths: **Path A (PSC Published Services)** for VPC-hosted Spoke MCP servers and AlloyDB/Cloud SQL, and **Path B (PSC for Google APIs `vpc-sc` bundle + Spoke VPC-SC Ingress rules)** for Google-managed spoke resources (Cloud Storage, BigQuery, Spanner, and optional `Control 3B` spoke CMEK Sessions/Firestore and Memory Bank).
- **Axis 2: Tier Bifurcation (`Pattern C2` - Dynamic Compute & Capacity Routing):** When an Enterprise contract also prohibits shared agent compute or requires reserved latency/capacity SLAs, the Hub's inline Tier Router keeps Standard turns in the shared Pooled project while dispatching Enterprise turns over PSC to a dedicated single-tenant spoke project with its own runtime, state, and reserved **Provisioned Throughput (`PT`)**.

Across both axes, the four conceptual roles stay cleanly separated:

- **Policy Gateways (Shared Hub API Ingress Gateway & Spoke-Aware Egress Agent Gateway):** Upstream callers (the SaaS Front End, SDKs, or existing ISV/GKE services) hit the **API Ingress Gateway** (Cloud Run + IAP; Apigee optional), which invokes **Customer BYO IdP Federation** as a sidecar and verifies RFC 9449 DPoP strictly at ingress. Outbound calls pass through the **Agent-to-Anywhere Egress Agent Gateway**, routing either to the shared pool or to the tenant's spoke over a Hub `/32` **PSC** consumer endpoint (dialed by private FQDN) or the `vpc-sc` Google APIs bundle, strictly from signed `ctx+jwt` claims.
- **The Brain (Shared Hub Stateless Turn Orchestrator):** Stateless **Cloud Run** orchestrators (portable to **GKE** or managed **Agent Runtime**, and open across **ADK**, **LangGraph**, or **BYO** frameworks) serve both pooled and `C1` hybrid tenants with zero stored session state between turns (or dispatch `Pattern C2` turns to a dedicated spoke runtime).
- **The Hands (Shared Hub Per-Session Sandboxes):** Ephemeral per-session **Agent Sandboxes in Gemini** (or self-managed GKE `gVisor` warm pools) execute untrusted parsers out-of-process behind a hardened **gVisor** boundary and discard state on session close so spoke data fetched during Turn 1 never lingers in shared worker memory for Turn 2.
- **The Vault (Shared Hub Auth Manager & Credential Broker):** Mints short-lived, tenant- and spoke-scoped `2LO` STS tokens and checks out user-partitioned `3LO` or `BYO-OAuth` SaaS tokens out-of-process so agent runtimes never hold standing secrets.

### System Architecture & Core Subsystems (Cymbal on Google Cloud)

Figure 1A shows how a B2B SaaS business adopts **Pattern C** as an extension of **Pattern A** (including upgrade, optional move-back, direct onboarding, and what an Enterprise spoke actually holds). Figure 1B details **Pattern C1 (Layer-Decoupled Hybrid)** with the Day-1 Shared Pool alongside a two-path PSC Enterprise Spoke, and Figure 1C contrasts **Pattern C2 (Tier-Based Hybrid Bridge)** for contracts that also isolate compute:

![Figure 1A: Pattern C Tenant Journey and Tier Mobility showing Hybrid as an extension of Pattern A Pooled](../diagrams/pattern-c-tenant-journey.svg)

*Figure 1A: Tenant journey and tier mobility (design blueprint). Pattern C extends Pattern A rather than replacing it on day one: most tenants onboard onto the shared pool and later upgrade to Hybrid (or move back as workload or contract terms change), migrate directly to Pattern B, or onboard directly onto Hybrid or Silo. The bottom strip summarizes what an Enterprise spoke holds and how a tenant moves without changing its SaaS URL.*

![Figure 1B: Pattern C1 Layer-Decoupled Hybrid Bridge Topology with Day-1 Shared Pool and Two-Path PSC Spoke](../diagrams/pattern-c1-topology.svg)

*Figure 1B: Pattern C1 Layer-Decoupled Hybrid (design blueprint). Upstream Front End and ISV callers reach the API Ingress Gateway (DPoP verified strictly here; BYO IdP invoked as a sidecar) and inline SaaS Service Endpoint (configured out-of-band by the Admin Control Plane). The shared Hub hosts the stateless runtime, sandboxes, AI Gateway to Model Garden, and default Sessions and Memory Bank, serving both the Day-1 Shared Pool (top right) and Enterprise Spokes (bottom right) over Path A (PSC Published Services: Hub `/32` endpoint + Cloud DNS FQDN to Spoke `ServiceAttachment` and `/28` producer NAT) and Path B (PSC for Google APIs `vpc-sc` bundle + Spoke VPC-SC Ingress rules, including optional Control 3B spoke CMEK state).*

![Figure 1C: Pattern C2 Tier-Based Hybrid Bridge Topology](../diagrams/pattern-c2-topology.svg)

*Figure 1C: Pattern C2 Tier-Based Hybrid Bridge (design blueprint). One unified front door and inline SaaS Service Endpoint route Standard tenants to a shared high-density pooled project and Enterprise tenants over one-way PSC (Hub `/32` endpoint + Cloud DNS FQDN to Spoke `/28` producer NAT) into dedicated single-tenant spoke projects with isolated compute, CMEK state, and reserved Provisioned Throughput (PT) across Model Garden.*

| **Core Subsystem** | **Standard Tier (Pooled Path)** | **Enterprise Tier (Hybrid Bridge Path)** |
| --- | --- | --- |
| **1. Ingress & SaaS Service Endpoint** | Upstream Front End / ISV app -> Shared ALB, Cloud Armor, API Ingress Gateway (Cloud Run + IAP; opt. Apigee) invoking BYO IdP sidecar; inline SaaS Service Endpoint (out-of-band Admin Control Plane) mints Cloud KMS `ctx+jwt` | Same unified front door and URL; enriches `ctx+jwt` with verified `subscription_tier`, `route_epoch`, and spoke private FQDN / resource URIs (Section 1) |
| **2. Agent Registry & Governance** | Shared entitlement catalog & Egress PEP policies (configured out-of-band by Admin Control Plane) | Same centralized Agent Registry; adds per-tenant Natural Language Constraints (`NLCs`) and PSC route allowlists (Sections 1 and 4) |
| **3. Compute & Sandboxes** | Shared stateless Brain (`Cloud Run`, portable to `GKE` or `Agent Runtime`) + ephemeral `gVisor` Agent Sandboxes | Shared stateless Brain (`Pattern C1`) or optional dedicated spoke runtime + reserved Provisioned Throughput (`PT`) (`Pattern C2`, Section 2) |
| **4. Session & Memory** | Shared Hub **Gemini platform Sessions** (or **Cloud Firestore** with AEAD + TTL) + **Gemini platform Memory Bank** (distilled `top-k` facts; Control 1 proxy + IAM guard) | **C1 default:** stays in Shared Hub compute plane. **Optional `Control 3B` (and C2):** dedicated regional CMEK Sessions/Firestore & Memory Bank in the spoke via Path B (Section 3) |
| **5. Model Inference & Quotas** | **AI Gateway** (Apigee / LiteLLM) -> **Model Garden** (Gemini, Claude, Llama, open/3P models); Gemini immutable prefix cache + **Memorystore** token-bucket bulkheads | Same multi-model **AI Gateway** -> **Model Garden** with regional routing (`C1`) or reserved **Provisioned Throughput (`PT`)** and dedicated 3P capacity (`C2`, Section 4) |
| **6. Data & MCP Tool Fabric** | Pooled MCP servers (optionally reaching same-project, cross-project, or dedicated tenant stores) + **AlloyDB** (reference DB; portable to Cloud SQL, Spanner, Firestore, BigQuery) with forced RLS (`app.current_tenant_id`) | **Path A:** Hub `/32` PSC endpoint (FQDN) -> Spoke `ServiceAttachment` (`/28` producer NAT) -> MCP & CMEK AlloyDB/Cloud SQL. **Path B:** PSC for Google APIs (`vpc-sc`) + VPC-SC Ingress -> GCS, BigQuery, Spanner (Section 4) |

## 1. Identity, Authorization & Credential Brokerage (Ingress Gateway & The Vault)

In Pattern C, the SaaS **Front End** (or an upstream ISV application / GKE microservice) sits **in front of** the **Application / API Ingress Gateway** (Cloud Run + IAP by default; **Apigee** is optional when you need full API-management features, since it can be heavier than needed for pure internal ingress). Tenants do **not** call identity federation directly: they call the API Ingress Gateway, which invokes **Customer BYO IdP Federation** (**Identity Platform** multi-tenancy or direct issuer-bound OIDC JWKS / SAML X.509 metadata with a `1:1` issuer lock, zero per-human Google Cloud IAM principals) as a sidecar. The caller presents a **short-lived, configurable** DPoP-bound access token paired with a client-signed, single-use RFC 9449 DPoP proof bound to the Ingress URI; **DPoP is verified strictly at the Ingress Gateway** and is never forwarded to downstream spokes.

Separate from human SSO, the companion Terraform blueprint [wif_and_memory_cel.tf](../pattern-c-hybrid-psc/terraform-hybrid-psc-blueprint/wif_and_memory_cel.tf) provisions a Hub **Workload Identity Federation** pool and issuer-locked OIDC provider (`google_iam_workload_identity_pool`, not Identity Platform), deterministic `sha256()` per-agent spoke `2LO` workload service accounts, and `aiplatform.googleapis.com/memoryScope` IAM CEL bindings for dedicated spoke Memory Bank access.

### Inline SaaS Service Endpoint vs. Out-of-Band Admin Control Plane

Keep the runtime request path distinct from administration. The **Admin Control Plane** lives **out-of-band**: operators and tenant admins use it to configure onboarding, tier entitlements, quotas, and `route_epoch` topology entries in **Cloud Firestore**. On the live request path, the inline **SaaS Service Endpoint** (Policy Decision Point and Tier Router) reads that configuration, strips untrusted client headers, and mints a Cloud KMS-signed `ctx+jwt` (`ES256`).

Because Enterprise spokes expose private `/32` PSC consumer endpoints inside the Hub VPC, network reachability alone is never sufficient: a confused or prompt-injected Standard-tier turn must never dial FinVault's spoke. The SaaS Service Endpoint queries the fail-closed **Cloud Firestore** topology registry (cached in **Memorystore** and invalidated on every `route_epoch` flip). If the lookup fails or returns an unrecognized tier, it denies the request (`HTTP 403` `HYBRID_ROUTER_UNKNOWN_TENANT_DENIED` in the reference router; `HTTP 404` for a missing route record in starter code, not pictured in `PC-LIVE-02`) rather than falling back to the shared pool. Notice that the JOSE header carries `{"alg": "ES256", "typ": "ctx+jwt", "kid": "..."}`, while the payload below carries a **private FQDN** (resolved via Cloud DNS Private Zones or PSC consumer DNS) and the full regional `serviceAttachments` URI, never a raw IP to dial:

```json
{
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
    "memory_custody": "spoke_cmek",
    "memory_resource": "projects/cymbal-finvault-spoke-prod/locations/us-central1/reasoningEngines/1234567890",
    "egress_psc_host": "https://mcp.finvault.internal.cymbal.example",
    "psc_service_attachment": "projects/cymbal-finvault-spoke-prod/regions/us-central1/serviceAttachments/finvault-agent-spoke-psc"
  },
  "scope": ["2lo:finvault.spoke.telemetry.read", "3lo:finvault.jira.write"],
  "exp": 1801440000
}
```

*Note:* For default `Pattern C1` tenants that keep state in the shared Hub compute plane, `memory_custody` is `"shared_hub"` and `memory_resource` points to the Hub's shared regional Memory Bank. The `ctx+jwt` above shows FinVault's optional `Control 3B` spoke-CMEK override.

### Preventing Cross-Spoke Impersonation, Jira via MCP & `BYO-OAuth`

**The Vault (Auth Manager & Out-of-Process Credential Broker)** and the Hub Tier Router enforce three linked protections outside the model:

- **Signed Route Binding & TLS-Terminating ALB Auth (`Tenant ∩ User ∩ Agent`):** The router resolves the target private HTTPS FQDN (shared Hub pool vs. `https://mcp.finvault.internal.cymbal.example`, backed by a Hub `/32` endpoint pointing to `projects/cymbal-finvault-spoke-prod/regions/us-central1/serviceAttachments/finvault-agent-spoke-psc`) strictly from the verified `tenant_id` inside `ctx+jwt`. Because the spoke's **Regional Internal Application Load Balancer** (Envoy) terminates TLS, backends do not see raw client certificates; configure **ALB frontend mTLS** and forward the verified caller identity via a URL-map custom request header (`headerName: "X-Client-Cert-SPIFFE"`, `headerValue: "{client_cert_spiffe_id}"`, `replace: true`, `REJECT_INVALID` mTLS mode, overwriting any client-sent header), or attach a short-lived Hub workload OIDC / SPIFFE JWT. Every spoke then checks `tenant_id == expected_spoke_tenant` in addition to verifying the KMS signature, rejecting mismatches fail-closed (`HTTP 403`).
- **Bring-Your-Own-OAuth (`BYO-OAuth`) & SaaS Calls via MCP:** Agents do not call Jira or ServiceNow REST APIs directly with embedded keys. Instead, **Agent Registry** resolves the entitled Jira MCP tool manifest, the **Egress Agent Gateway** enforces policy (Model Armor + Sensitive Data Protection / Cloud DLP API), **The Vault** checks out a user-scoped `3LO` token, and the **Jira MCP server** invokes the Jira API. Standard pooled tenants typically share one vendor-registered multi-tenant OAuth client; in Pattern C, FinVault registers its own enterprise-managed OAuth Client ID and Client Secret as a dedicated Auth Provider bound exclusively to `finvault` (Google-managed vault in Agent Identity auth manager, Preview; or a self-managed broker backed by Cloud KMS-encrypted Secret Manager when CMEK is required).
- **Continuity of `2LO` & `3LO` Grants Across Promotion (and Re-Consent Caveat):** Because user `3LO` OAuth handles are partitioned in **The Vault** by `(tenant_id, user_id, required_scope)` rather than database IP, moving a tenant from Pool to Spoke requires no user re-authentication or re-consent **as long as the OAuth Client ID stays unchanged**. However, if promotion also swaps the tenant from a shared vendor OAuth app to a new customer-owned `BYO-OAuth` Client ID, users (or a tenant admin) must complete a one-time OAuth re-consent because grants are bound to the client that received them.

## 2. Compute & Execution: Stateless Hub Orchestrator, Agent Sandboxes & Dynamic Skills

Keeping **The Brain** (stateless **Cloud Run** orchestrator, portable to **GKE** or managed **Agent Runtime**, across **ADK**, **LangGraph**, or **BYO**) and **The Hands** ([Agent Sandboxes in Gemini](https://docs.cloud.google.com/gemini/platform/scale/sandbox)) inside the shared Hub avoids duplicating idle compute clusters across dozens of mid-market enterprise accounts (`Pattern C1`). On every turn, the stateless worker executes a deterministic **per-turn bootstrap**: it verifies `ctx+jwt`, loads the caller's active session checkpoint, retrieves bounded `top-k` distilled memories, fetches tenant policies and entitled MCP manifests from **Agent Registry**, and attaches any tenant-specific `SKILL.md` playbooks before invoking the model. When an Enterprise contract mandates physical compute isolation or guaranteed burst throughput (`Pattern C2`), the inline Tier Router forwards verified `ctx+jwt` turns over PSC to a dedicated spoke runtime backed by reserved **Gemini Provisioned Throughput (`PT`)**.

- **Per-Turn Memory Reclamation & Sandbox Scale Envelope:** Stateless per-turn worker reclamation and ephemeral **gVisor** **Agent Sandboxes** ensure telemetry fetched from FinVault's spoke during Priya's turn never lingers in shared container RAM for a subsequent RetailStream turn. At high scale (for example, approaching 10,000 concurrent sandboxed runs during fleet-wide incidents), plan explicitly against regional sandbox concurrency quotas and place bursty or long-running code-execution tasks behind an **asynchronous queue with per-tenant backpressure**; **never reuse a dirty sandbox across tenants** (always wipe or discard the sandbox on session close; warm pools may only supply fresh, uninitialized instances).
- **Spoke-Scoped Dynamic Runtime Skills (via Path B):** While baseline `SKILL.md` playbooks remain warm in the shared prompt prefix, Enterprise custom skills load per turn from each tenant's dedicated spoke CMEK **Cloud Storage** bucket using its brokered `2LO` identity over **PSC for Google APIs (`vpc-sc` bundle)** plus an explicit Spoke **VPC-SC Ingress** rule (not through a `ServiceAttachment`).

### Fail-Closed Topology Resolution in ADK

The same agent codebase serves both Standard and Enterprise tenants by resolving verified `ctx+jwt` topology claims in an ingress callback. Crucially, the callback **must fail closed** for hybrid tenants: it never defaults a missing `egress_psc_host` or a missing `Control 3B` `spoke_cmek` memory URI back to the shared pool:

```python
"""Fail-closed Hybrid Topology Resolver for ADK."""

from google.adk.agents.callback_context import CallbackContext

POOLED_MEMORY_URI = "projects/cymbal-pool-prod/locations/us-central1/reasoningEngines/0987654321"
POOLED_EGRESS_HOST = "https://shared-pool.internal.cymbal.example"


async def resolve_hybrid_topology_callback(
    callback_context: CallbackContext,
) -> None:
    """Binds verified tenant spoke or pool endpoints from signed ctx+jwt (fail-closed)."""
    claims = callback_context.state.get("verified_ctx_jwt")
    if not claims or not claims.get("tenant_id"):
        raise PermissionError("E_UNVERIFIED_CONTEXT: Missing verified ctx+jwt.")

    route_epoch = claims.get("route_epoch")
    if not isinstance(route_epoch, int) or isinstance(route_epoch, bool) or route_epoch < 1:
        raise PermissionError("E_MISSING_ROUTE_EPOCH: Missing valid route_epoch.")
    callback_context.state["temp:route_epoch"] = route_epoch
    tier = claims.get("subscription_tier")
    topology = claims.get("topology") or {}

    if tier == "enterprise_hybrid":
        psc_host = topology.get("egress_psc_host")
        custody = topology.get("memory_custody")
        if not psc_host or not psc_host.startswith("https://") or psc_host == POOLED_EGRESS_HOST:
            raise PermissionError(
                "E_MISSING_SPOKE_TOPOLOGY: Enterprise hybrid token missing egress_psc_host; "
                "refusing fail-open fallback to shared pool."
            )
        if custody == "spoke_cmek":
            mem_uri = topology.get("memory_resource")
            if not mem_uri or mem_uri == POOLED_MEMORY_URI:
                raise PermissionError(
                    "E_MISSING_SPOKE_MEMORY: Control 3B requires a dedicated spoke memory_resource."
                )
        elif custody == "shared_hub":
            mem_uri = topology.get("memory_resource") or POOLED_MEMORY_URI
        else:
            raise PermissionError(f"E_UNKNOWN_CUSTODY: Unrecognized memory_custody={custody!r}.")
        callback_context.state["temp:memory_bank_uri"] = mem_uri
        callback_context.state["temp:egress_psc_host"] = psc_host
    elif tier == "standard_pooled":
        callback_context.state["temp:memory_bank_uri"] = POOLED_MEMORY_URI
        callback_context.state["temp:egress_psc_host"] = POOLED_EGRESS_HOST
    else:
        raise PermissionError(f"E_UNKNOWN_TIER: Unrecognized subscription_tier={tier!r}.")
```

## 3. Session & Memory Layer: Gemini platform Sessions, Firestore & Memory Bank Custody

In **Pattern C1**, active conversation sessions and long-term memory **belong to the Shared Hub compute plane by default**, keeping latency low and avoiding extra per-tenant managed-state instances for customers whose contracts only require dedicated operational databases. When a contract explicitly mandates customer-managed key custody over conversation state and distilled memories (such as FinVault or RetailStream's regulated addendum), **Control 3B** moves those stores into the dedicated spoke over **Path B (PSC for Google APIs `vpc-sc` bundle + Spoke VPC-SC Ingress rules)**.

Just as important, **keep raw data out of Memory Bank**: [Gemini platform Memory Bank](https://docs.cloud.google.com/gemini/platform/scale/memory-bank) stores only **compact, distilled user- and org-level facts** retrieved with bounded `top-k` recall. Raw logs, telemetry, incident documents, and large RAG corpora stay in **AlloyDB / `pgvector`**, **BigQuery**, or **Cloud Storage**.

### Choosing a Session Store: Gemini platform Sessions vs. Cloud Firestore

Teams building on Google Cloud should start by evaluating [Gemini platform Sessions](https://docs.cloud.google.com/gemini/platform/scale/sessions) (1P managed, accessible via the ADK managed session service or REST API) alongside **Cloud Firestore** (and ADK `DatabaseSessionService` on AlloyDB if you already run a relational session tier). Regardless of which store holds conversation turns, **Cloud Firestore** remains the Hub's atomic Compare-And-Swap (`CAS`) `route_epoch` topology registry:

| **Dimension** | **Gemini platform Sessions (1P Managed)** | **Cloud Firestore (Co-Equal / Repo Default)** |
| --- | --- | --- |
| **Best role in Pattern C** | Recommended 1P option for active agent sessions paired with **Gemini platform Memory Bank** | Custom/LangGraph/BYO JSON checkpoints, pooled per-tenant AEAD, and the Hub's atomic CAS `route_epoch` table |
| **TTL / Expiry** | Native `ttl` and `expire_time` | Native Firestore TTL policies |
| **Access Control** | `roles/aiplatform.sessionUser`, `sessionEditor`, `sessionViewer` + IAM CEL on `aiplatform.googleapis.com/sessionUserId` (project-level conditional bindings) | App-enforced `{tenant_id}:{user_id}:{session_id}` keys (avoids per-tenant IAM binding sprawl across 1,000+ pooled tenants) |
| **CMEK & Encryption** | `encryption_spec.kms_key_name` on a standalone parent instance (regional or multi-regional; no `global`; key is immutable after creation; single-region if runtime code is also deployed; supports VPC-SC via `aiplatform.googleapis.com`) | Shared platform KMS + per-tenant app-layer **AEAD** DEKs inside one shared pool; dedicated CMEK database in a spoke |
| **Why our sample uses Firestore** | Requires a parent `reasoningEngine` resource with one CMEK key per instance | Supports per-tenant AEAD in one shared pool, read-time prompt-injection screening, keeps chatty turn writes off AlloyDB pools, and reuses the same store as the CAS router (note: the lightweight Part 3 starter uses Firestore only for `tenant_routes` via `route_version`, not session storage) |

### Control 3A & 3B: Shared Hub Default vs. Optional Dedicated CMEK Spoke Custody

**Gemini platform Memory Bank** enforces **Control 1** (exact-match `tenant_id`, `lob`, `user_id`, `agent_id` scopes via the server-side proxy in 1,000-tenant pools) and **Control 2** (`roles/aiplatform.memoryUser` + `aiplatform.googleapis.com/memoryScope` IAM CEL on dedicated per-agent spoke service accounts, provisioned in [wif_and_memory_cel.tf](../pattern-c-hybrid-psc/terraform-hybrid-psc-blueprint/wif_and_memory_cel.tf)). Because **Cloud KMS CMEK** attaches at the project and regional resource boundary, graduating a tenant to per-tenant key custody splits state cleanly without rewriting retrieval code:

| **State & Memory Dimension** | **Standard Tier & Default C1 (Shared Hub)** | **Optional C1 `Control 3B` & C2 (Dedicated Spoke)** |
| --- | --- | --- |
| **Active Session Checkpoints** | Shared Hub **Gemini platform Sessions** or **Cloud Firestore** (`{tenant_id}:{user_id}:{session_id}`) | Dedicated regional CMEK **Gemini platform Sessions** instance or **Cloud Firestore** database in the spoke (via Path B) |
| **Long-Term Memory Bank** | Shared Hub **Gemini platform Memory Bank** (distilled `top-k` facts; Control 1 proxy + IAM key-presence guard) | Dedicated regional CMEK **Gemini platform Memory Bank** inside the spoke's `VPC-SC` perimeter with per-agent SA `memoryScope` IAM CEL (`Control 3B`, via Path B) |
| **Raw Logs, Telemetry & RAG** | Shared **AlloyDB / `pgvector`**, GCS, BigQuery (logical RLS / per-tenant isolation) | Dedicated spoke CMEK **AlloyDB / `pgvector`** (Path A) and GCS / BigQuery / Spanner (Path B) |
| **Encryption Custody** | Shared platform KMS key + per-tenant AEAD envelope encryption (Firestore) | Customer-owned regional **Cloud KMS CMEK** key |
| **Residency & Revocation** | Logical tenant deletion in shared region (`Control 3A` regional pinning) | Hard regional pinning (`Control 3A`); revoke IAM key-user bindings (seconds) + disable CMEK (eventually consistent across KMS endpoints), paired with a `<= 30-second` KMS heartbeat for `<60s` runtime lockout ahead of async native storage KEK caches (detailed in upcoming Part 4, [pattern-b-sovereign-silo.md](pattern-b-sovereign-silo.md)) |

When **RetailStream** opts into `Control 3B`, **Control 3A** pins extraction and storage endpoints to its contracted region (`us-central1` or `europe-west1`), and `Control 3B` points its **Cloud Firestore** topology record (`route_epoch`) to the dedicated regional CMEK **Memory Bank** instance with zero agent code changes. Note that disabling a Cloud KMS key version is reversible, eventually consistent across KMS endpoints, and does not immediately evict warm database Key Encryption Key (`KEK`) caches; workloads requiring a sub-60-second halt pair IAM key revocation and spoke CMEK disablement with the active KMS heartbeat and **Memorystore** cache-unlink pattern in [pattern-b-sovereign-silo.md](pattern-b-sovereign-silo.md).

## 4. Governed Egress, Two-Path Private Service Connect, Data Layer & Live Tier Promotion

### Why Two-Path Private Service Connect Beats VPC Peering

Traditional VPC Network Peering hits operational walls quickly in multi-tenant B2B SaaS: it exposes broad subnet routing, hits per-VPC peering quotas before reaching large enterprise fleets, and fails whenever two enterprise customers use overlapping internal RFC 1918 address spaces. Pattern C replaces VPC Peering with **Private Service Connect (`PSC`)**, paired with **Agent-to-Anywhere Egress Agent Gateway** screening (**Model Armor**, **Sensitive Data Protection**, and **Memorystore** token-bucket bulkheads), a multi-model **AI Gateway** (Apigee or LiteLLM) routing to **Model Garden** (**Gemini**, **Claude**, **Llama**, and open/third-party models), and **context caching in Gemini** (minimum immutable prefix thresholds vary by model generation: `2,048`, `4,096`, or `6,144` tokens, delivering **up to 90% discounts on cached input tokens (95% for implicit caching on Gemini 4+ models)** on supported Gemini models per Google Cloud documentation).

Crucially, **a PSC `ServiceAttachment` only exposes a VPC load balancer forwarding rule or Secure Web Proxy (not Google-managed APIs)**, and calling managed APIs inside a Spoke `VPC-SC` perimeter without an ingress rule returns `HTTP 403`. Split **Pattern C1** spoke connectivity into **two distinct paths**:

- **Path A: PSC Published Services (VPC-Hosted Spoke Workloads):** Used for Spoke MCP servers, **AlloyDB for PostgreSQL**, and **Cloud SQL**. The **Spoke (producer) VPC** hosts a `PRIVATE_SERVICE_CONNECT` `/28` NAT subnet and a `ServiceAttachment` (`projects/{project}/regions/{region}/serviceAttachments/{name}`, `connection_preference = "ACCEPT_MANUAL"`). The **Hub (consumer) VPC** allocates only a single **`/32`** internal IP endpoint (forwarding rule) per spoke, allowing spokes to reuse overlapping RFC 1918 CIDRs with zero VPC peering and strictly unidirectional Hub-to-Spoke initiation. Always dial a **private FQDN** (such as `https://mcp.finvault.internal.cymbal.example`) mapped via **Cloud DNS Private Zones** or PSC consumer DNS rather than a raw IP so TLS SNI and Regional Internal ALB host routing work cleanly.
- **Path B: PSC for Google APIs (`vpc-sc` Bundle) + Spoke VPC-SC Ingress Rules (Managed APIs):** Used for Google-managed spoke resources: **Cloud Storage** (custom `SKILL.md`), **BigQuery**, **Spanner**, and optional `Control 3B` **Gemini platform Sessions**, **Cloud Firestore**, and **Gemini platform Memory Bank**. Traffic exits through a Hub PSC endpoint targeting the `vpc-sc` bundle and crosses into the spoke's perimeter only via explicit **Spoke VPC-SC Ingress rules** scoped to the tenant's `2LO` service account, Hub source VPC, and allowed API methods (default-deny `HTTP 403`).
- **Scale, Quota & NAT Port Planning:** By default, PSC allocates **1 NAT IP per connected endpoint**, giving **`64,512` source ports** (ports `1024–65535`). Widening a producer `/28` NAT subnet (12 usable IPs; 4 are reserved), or attaching extra NAT subnets, adds room for **more connected endpoints**, **not** more ports on a single endpoint connection. For per-endpoint port headroom, enable `--nat-ips-per-endpoint=2` on the `ServiceAttachment` (note: once increased from `1` to `2`, it **cannot be decreased**; and while two NAT IPs provide `129,024` source ports in total, for VM backends, simultaneous IPv4 connections are also capped by producer VM vCPUs: `65,535` for `1–7` vCPUs, `98,302` for `8–15` vCPUs, and `131,070` for `16+` vCPUs (with `129,024` remaining the 2-IP source-port ceiling per destination IP, port, and protocol). For Envoy-based Regional Internal ALBs, Google Cloud adds proxy instances so total connections scale beyond the `65,535` per-proxy baseline as long as the proxy-only subnet has free IPs), add extra consumer endpoints, and enforce **HTTP/2 or gRPC connection pooling** at the Egress Agent Gateway. Set explicit `consumer_accept_lists` connection limits and shard Hub consumer VPCs per region when approaching regional consumer endpoint quotas.
- **Independent Spoke MCP Re-Verification (Never Implicit Network Trust):** Private PSC transport never grants implicit authorization. Each Spoke MCP server performs three checks before touching data: (1) verifies the `ctx+jwt` `ES256` signature against the Hub's **Cloud KMS** public key; (2) confirms caller workload identity from the **Regional Internal ALB** (since Envoy terminates TLS, either ALB frontend mTLS forwarding `X-Client-Cert-SPIFFE` with value `{client_cert_spiffe_id}` (`replace: true`, `REJECT_INVALID`) or a verified Hub workload OIDC/SPIFFE JWT) and **does not** attempt to verify caller DPoP (DPoP stays strictly at Ingress because `ctx+jwt` carries no `cnf.jkt` and DPoP proofs are single-use and bound to the Ingress URI); and (3) asserts **`tenant_id == expected_spoke_tenant`** because `aud` (`cymbal-agent-runtime`) is shared across spokes, stopping a misrouted Hub token from passing on the wrong spoke. It then validates the scoped `2LO`/`3LO` (`BYO-OAuth`) token and enforces intra-tenant RBAC.

### Four-Engine Data-Lock Contract & Intra-Tenant AlloyDB RLS

**AlloyDB for PostgreSQL** is our *reference* relational store, not the only option. Whether a tenant routes to the shared Hub pool or a dedicated spoke (in the same or a dedicated Google Cloud project), the same four-engine contract applies:

| **Database Engine** | **PSC Path (Spoke)** | **How Pooled & Dedicated Spoke Isolation Are Enforced** |
| --- | --- | --- |
| **AlloyDB for PostgreSQL & Cloud SQL** *(reference)* | **Path A** (PSC Published Services) | Pooled tier uses transaction-scoped `set_config('app.current_tenant_id', ..., true)` under forced RLS; Enterprise spokes run dedicated CMEK clusters behind a `ServiceAttachment` with intra-tenant `Tenant ∩ User ∩ Agent` RLS. |
| **Spanner** | **Path B** (`vpc-sc` + VPC-SC Ingress) | Pooled multi-tenant tables use **FGAC** and definer-rights views; Enterprise spokes route to dedicated regional instances or isolated CMEK-enabled databases without SQL rewrites. |
| **Cloud Firestore** | Hub default (no PSC); opt. `Control 3B`: **Path B** (`vpc-sc` + VPC-SC Ingress) | Atomic Compare-And-Swap (`CAS`) transactions govern Hub `route_epoch` pointers; optional spoke CMEK database holds `Control 3B` session checkpoints. |
| **BigQuery** | **Path B** (`vpc-sc` + VPC-SC Ingress) | Pooled single-SA datasets use per-tenant datasets or gateway-enforced parameterized queries (since BigQuery RAPs filter by `SESSION_USER()`); Enterprise spokes bind dedicated regional CMEK datasets with `SESSION_USER()` RAPs and policy tags. |

Even inside a single-tenant Enterprise Spoke, keep **intra-tenant** `Tenant ∩ User ∩ Agent` row-level security enabled on **AlloyDB for PostgreSQL** under a non-superuser, non-bypass LOGIN / IAM database role (defined in [hybrid_spoke_rbac_rls.sql](../pattern-c-hybrid-psc/solution-implementation/hybrid_spoke_rbac_rls.sql); reference DDL, not executed by the lightweight starter). Three details matter before anyone copies this snippet:

1. **Close the `DELETE` gap:** In PostgreSQL, a `FOR ALL` policy applies `USING` to `DELETE` too (`WITH CHECK` does not cover `DELETE`). Pair `REVOKE ALL` and column-scoped `GRANT SELECT, INSERT, UPDATE` (no `DELETE` grant) with an explicit `AS RESTRICTIVE FOR DELETE` policy alongside `INSERT` and `UPDATE` (always keeping a `PERMISSIVE` base policy, because `RESTRICTIVE`-only tables return `0` rows).
2. **Include `user_id` for user-owned memory:** Enforce `app.current_user_id` alongside `tenant_id` and `agent_id` so coworkers cannot read or mutate each other's private episodic memories. (Team-shared operational telemetry in `hybrid_spoke_telemetry` intentionally scopes to `Tenant + Role + Agent`; keep shared memories in a separate table or an audited visibility predicate.)
3. **Match Part 2's SQL GUC name:** Use `app.current_tenant_id` (matching published [Part 2](https://medium.com/@jjuneja/building-multi-tenant-agentic-ai-systems-using-gemini-agent-platform-for-b2b-saas-part-2-the-37d05fb30b5d)'s `schema.sql` and session middleware so queries do not silently return `0` rows).

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS hybrid_spoke_episodic_memory (
  id VARCHAR(64) PRIMARY KEY,
  tenant_id VARCHAR(64) NOT NULL,
  user_id VARCHAR(128) NOT NULL,
  agent_id VARCHAR(96) NOT NULL,
  content TEXT NOT NULL,
  embedding VECTOR(768),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Assumes non-superuser role cymbal_hybrid_mcp_app without RLS bypass (created in hybrid_spoke_rbac_rls.sql)
REVOKE ALL ON TABLE hybrid_spoke_episodic_memory FROM PUBLIC, cymbal_hybrid_mcp_app;
GRANT SELECT (id, tenant_id, user_id, agent_id, content, embedding, created_at)
  ON TABLE hybrid_spoke_episodic_memory TO cymbal_hybrid_mcp_app;
GRANT INSERT (id, tenant_id, user_id, agent_id, content, embedding)
  ON TABLE hybrid_spoke_episodic_memory TO cymbal_hybrid_mcp_app;
GRANT UPDATE (content, embedding)
  ON TABLE hybrid_spoke_episodic_memory TO cymbal_hybrid_mcp_app;

ALTER TABLE hybrid_spoke_episodic_memory ENABLE ROW LEVEL SECURITY;
ALTER TABLE hybrid_spoke_episodic_memory FORCE ROW LEVEL SECURITY;

-- 1. PERMISSIVE base policy: enforces Tenant ∩ User ∩ Agent reads inside the spoke
CREATE POLICY spoke_memory_base_rls_policy ON hybrid_spoke_episodic_memory
  AS PERMISSIVE
  FOR ALL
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
    AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
  );

-- 2. RESTRICTIVE INSERT, UPDATE & DELETE RBAC policies: block read_only_analyst & cross-user mutations
CREATE POLICY spoke_memory_insert_rbac_policy ON hybrid_spoke_episodic_memory
  AS RESTRICTIVE
  FOR INSERT
  WITH CHECK (
    tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')
    AND user_id = NULLIF(current_setting('app.current_user_id', true), '')
    AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
    AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
  );

CREATE POLICY spoke_memory_update_rbac_policy ON hybrid_spoke_episodic_memory
  AS RESTRICTIVE
  FOR UPDATE
  USING (
    tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')
    AND user_id = NULLIF(current_setting('app.current_user_id', true), '')
    AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
    AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
  )
  WITH CHECK (
    tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')
    AND user_id = NULLIF(current_setting('app.current_user_id', true), '')
    AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
    AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
  );

CREATE POLICY spoke_memory_delete_rbac_policy ON hybrid_spoke_episodic_memory
  AS RESTRICTIVE
  FOR DELETE
  USING (
    tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')
    AND user_id = NULLIF(current_setting('app.current_user_id', true), '')
    AND agent_id = NULLIF(current_setting('app.current_agent_id', true), '')
    AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin')
  );
```

### Putting It All Together: Online Live Tier Promotion Blueprint (Six Phases)

Figure 2 traces the **production design blueprint** for promoting **RetailStream** from the Shared Pool to a dedicated Enterprise PSC Spoke while handling real distributed-systems edge cases: separating deterministic **AlloyDB** backfill from non-deterministic **Memory Bank** consolidation, invalidating **Memorystore** caches with epoch fencing, draining longer than the `ctx+jwt` TTL, and holding a rollback soak window before purging the pool.

> [!NOTE]
> **Live starter vs. reference simulation:** In the companion repository, [examples/pattern-c-hybrid-psc](../examples/pattern-c-hybrid-psc/README.md) executes **Phase 4 (the atomic Firestore CAS route flip)** live over a real PSC bridge (with one demo spoke provisioned at deploy time and no tenant database to copy). Separately, `execute_zero_downtime_tier_upgrade` in [pattern_c_hybrid_router_and_migrator.py](../pattern-c-hybrid-psc/solution-implementation/pattern_c_hybrid_router_and_migrator.py) is an **in-memory illustrative reference** that copies rows in Python and emits fixed simulated metrics (`replication_lag_ms: 0`, `dropped_sessions: 0`); Phases 2, 3, 5, and 6 below are the production design blueprint, not live-executed in the starter.

![Figure 2: Pattern C Six-Phase Live Tier Promotion Sequence Swimlane (Design Blueprint)](../diagrams/pattern-c-tier-promotion.svg)

*Figure 2: Six-phase live tier promotion swimlane (design blueprint; starter executes Phase 4 CAS flip only). Separates Path A AlloyDB/`pgvector` version-checked backfill and watermarked `T0` `SHA-256` parity from optional Path B Control 3B Gemini platform Memory Bank migration (pause `GenerateMemories`, then `ListMemories` -> `CreateMemory`), adds Memorystore cache invalidation and `route_epoch` fencing on the CAS flip, and drains `epoch N` for `>= max(turn timeout, ctx+jwt TTL)` (e.g., `>300s`) with a read-only soak window before purging the pool.*

| **Migration Phase** | **Status** | **Platform Action** | **Live Traffic & Safety Invariant** |
| --- | --- | --- | --- |
| **1. Provision Spoke & Wire Paths A/B** | At deploy (1 demo spoke in starter) | Apply Terraform (extending [terraform-hybrid-psc-blueprint](../pattern-c-hybrid-psc/terraform-hybrid-psc-blueprint/README.md), which covers the VPCs, `/28` producer NAT, `ServiceAttachment`, Hub `/32` endpoint, WIF, and Memory Bank CEL) to also provision the spoke CMEK key, Cloud DNS FQDN, Path B `vpc-sc` endpoint + VPC-SC Ingress rules, and optional `BYO-OAuth` app | No traffic impact; tenant stays on Shared Pool (`route_epoch = N`) |
| **2. Enable `SHADOW_SYNC` Dual-Writes** | Design | Switch state to `SHADOW_SYNC`; reads stay on Pool while new **AlloyDB** writes dual-commit to Pool and Spoke with monotonic row versions / `route_epoch` (do **not** dual-write Memory Bank for hashing) | No read pause; version-checked upserts prevent stale overwrites |
| **3. Split Backfill & Parity Gate** | Design | **(3a) AlloyDB / `pgvector` (Path A):** pin watermark timestamp `T0`, backfill rows `<= T0` under spoke CMEK skipping rows where the spoke holds a newer version, and compare canonical `SHA-256` digests at `T0`. **(3b) Optional `Control 3B` Memory Bank (Path B):** pause `GenerateMemories` on the old scope and copy distilled facts via `ListMemories` -> `CreateMemory` (skip if keeping state in the Hub) | Fail-closed: abort cutover on any DB checksum drift, failed PSC FQDN/mTLS preflight, or failed cross-spoke `HTTP 403` canary |
| **4. Atomic Firestore CAS Flip** | **CAS live in starter** (cache flush: design) | Run one **Cloud Firestore** CAS transaction flipping the route to the spoke's private FQDN (e.g., `mcp.retailstream.internal.cymbal.example`, `route_epoch = N + 1`), then invalidate **Memorystore** topology caches and enforce `route_epoch` fencing across all Ingress/Egress replicas | New turns receive `epoch N + 1` `ctx+jwt` and dial the spoke FQDN; stale cached routes are rejected |
| **5. Drain `epoch N` & Soak Window** | Design | Drain in-flight `epoch N` turns for **`>= max(turn timeout, ctx+jwt TTL)`** (for example, **`>300s`** to cover multi-step turns and Part 2's `300`-second `ctx+jwt` TTL; a 30-second window is too short). Hold the Pool copy read-only during a short soak window while monitoring 5xx, latency, RLS, and SNAT port usage | Prevents split-brain writes and allows fast CAS rollback by advancing to `epoch N + 2` pointing back to Pool (preserving monotonic fencing; reconcile or reverse-sync any `epoch N + 1` spoke writes first) if errors spike |
| **6. Tombstone & Purge Pool** | Design | Only after the soak window passes, tombstone and delete residual Pool DB rows, unlink the pooled AEAD DEK, and purge the old Memory Bank scope (if `Control 3B` moved it). Same flow reverses cleanly if a tenant moves back to Pool | Tenant operates in `STEADY_STATE_SPOKE` on the same SaaS URL |

*Why Memory Bank is migrated separately from AlloyDB:* **Gemini platform Memory Bank** is a managed API (reached over Path B, not a `ServiceAttachment`) whose `GenerateMemories` consolidation uses an LLM and is non-deterministic, so dual-writing raw turns to two scopes will not yield identical `SHA-256` hashes. Pausing `GenerateMemories` on the old scope, copying already-distilled facts with `ListMemories` -> `CreateMemory` (using a dedicated migration identity, since `memoryScope` IAM CEL conditions do not support `ListMemories` or `PurgeMemories`), verifying fact counts, and resuming `GenerateMemories` on the spoke scope after Phase 4 avoids silent drift.

<!-- GENUINE_3P_BEFORE_AFTER_START -->

### Verified Live Cloud Shell Proofs (Deployed Starter, 14 Dec 2026)

> [!IMPORTANT]
> **What these three live captures prove (and what they do not):** All three captures (`2880x1620` source PNGs) were recorded live in Google Cloud Shell on 14 Dec 2026 against the deployed [examples/pattern-c-hybrid-psc](../examples/pattern-c-hybrid-psc/README.md) starter with `STRICT_JWT_TENANT_BINDING=1` and `KMS_PROTECTION_LEVEL=HSM` (lines beginning with `==>` are labels printed by the verification script; all values come from `gcloud` and live HTTP responses). They verify network isolation, fail-closed refusals, and the Phase 4 atomic route flip on a **single-project, single-demo-spoke** stack; they do **not** test data migration, `BYO-OAuth`, a 2-tenant concurrent multi-turn workload, or multi-client load.

#### Proof 1 (`PC-LIVE-01`): Two Isolated VPCs, Zero Peerings & One-Way PSC (`/28` NAT in Spoke)

![PC-LIVE-01: Live Cloud Shell gcloud output showing Hub VPC and Spoke VPC subnets in us-central1, /28 PRIVATE_SERVICE_CONNECT NAT subnet in the Spoke VPC, 0 VPC peerings, and 1 ACCEPTED PSC endpoint](../screenshots/verified-runbooks/pattern-c-live-proofs/shots/p3_live_network_two_vpcs_one_way_psc.png)
*PC-LIVE-01: Live `gcloud` read-out in `us-central1` showing two separate custom-mode VPCs (`cymbal-patc-hub-vpc-686975`, subnet `10.10.0.0/20`, and `cymbal-patc-spoke-vpc-686975`, app subnet `10.140.0.0/24`) with `0` VPC peerings. The `/28` `PRIVATE_SERVICE_CONNECT` NAT subnet (`10.140.10.0/28`) resides in the Spoke (producer) VPC, while the Hub holds a single `/32` endpoint (`10.10.0.2`) connected (`ACCEPTED`) to the `ACCEPT_MANUAL` `ServiceAttachment` (single-project default in the starter; pass `SPOKE_PROJECT_ID` for cross-project spokes; cross-project mode enables spoke APIs, a spoke-project service account, and Artifact Registry reader IAM in Terraform, and has not yet been live-tested end to end).*

#### Proof 2 (`PC-LIVE-02`): Fail-Closed Routing & `6/6` Refused Requests (Strict Binding On)

![PC-LIVE-02: Live Cloud Shell output showing 6 refused HTTP requests tagged by answering layer (3 Cloud Run, 2 Hub app, 1 pool app) and 1 allowed same-tenant HTTP 200 request](../screenshots/verified-runbooks/pattern-c-live-proofs/shots/p3_live_refused_requests.png)
*PC-LIVE-02: Live refusal check with `STRICT_JWT_TENANT_BINDING=1` (off by default in `deploy.sh`). All 6 unauthorized calls are refused: 3 by Cloud Run IAM/ingress before application code runs (no token `403`, direct pool call by tenant `403`, public spoke `run.app` URL `404`), 2 by the Hub app (cross-tenant body mismatch `403`, unmapped caller `403`), and 1 by the pool app (operator call missing signed `ES256` `ctx+jwt`, `401`). The legitimate `retailstream` request through the Hub returns `HTTP 200`.*

#### Proof 3 (`PC-LIVE-03`): Before/After Atomic Firestore Route Flip & `10/10` Sequential Turns

![PC-LIVE-03: Live Cloud Shell output showing retailstream moving from shared_pool v18 to enterprise_spoke v19 after POST /v1/admin/promote with ATOMIC_CUTOVER, plus 10 of 10 sequential turns returning HTTP 200 (4 pool, 6 spoke)](../screenshots/verified-runbooks/pattern-c-live-proofs/shots/p3_live_before_promote_after_and_continuity.png)
*PC-LIVE-03: Before `POST /v1/admin/promote`, `retailstream` runs on `shared_pool` (`v18`); after the single-transaction flip (`phases_completed: ["ATOMIC_CUTOVER"]`, `v18 -> v19`), the same request to the same Hub URL runs on `enterprise_spoke` over `PRIVATE_SERVICE_CONNECT_L7_ILB` with `ES256_CLOUD_KMS` verification. Across a second flip (`v20 -> v21` after reset; stored as `route_version` in the starter vs. `route_epoch` in the design), `10/10` sequential turns from one client returned `HTTP 200` (`4` pool, `6` spoke; at most one in flight, so this is not a concurrent load test). Note also that the starter deploys one shared demo spoke (so `finvault` and `retailstream` share endpoint `10.10.0.2` over plain HTTP here); production provisions one spoke per Enterprise tenant and dials a private Cloud DNS FQDN over HTTPS.*

<!-- GENUINE_3P_BEFORE_AFTER_END -->

## 5. Key Takeaways, Upcoming Posts & Conclusion

**Pattern C (Hybrid Bridge)** extends **Pattern A** with a practical middle path between shared pooling and full project-per-tenant silos. Keeping **Policy Gateways**, **The Brain**, **The Hands**, and **The Vault** (Auth Manager) in one shared Hub (with default Hub sessions and memory in `C1`) while bridging dedicated CMEK data stores, `BYO-OAuth` credentials, and private MCP servers over two-path **Private Service Connect** lets customers start in the pool, upgrade as compliance needs grow, move back if contracts change, or onboard directly onto a spoke:

| **Packaging Pattern** | **Series Post** | **Primary Fit** | **Infrastructure & Data Boundary** |
| --- | --- | --- | --- |
| **Pattern A: Governed Pool** | [Part 2 (Medium)](https://medium.com/@jjuneja/building-multi-tenant-agentic-ai-systems-using-gemini-agent-platform-for-b2b-saas-part-2-the-37d05fb30b5d) | Day-1 default for Standard & commercial SaaS tiers | Shared compute pool + ephemeral `gVisor` sandboxes, `O(1)` shared `2LO` broker service account (scoped per turn; zero per-human GCP IAM), shared platform KMS key + per-tenant AEAD, and forced database RLS (`app.current_tenant_id`) |
| **Pattern C: Hybrid Bridge** | **Part 3 (this post)** | Mixed SaaS fleets with regulated Enterprise accounts (bi-directional Pool ↔ Spoke) | Shared Hub + two-path PSC spokes (Path A `/32` EP + FQDN -> `/28` producer NAT for MCP/AlloyDB; Path B `vpc-sc` + VPC-SC Ingress for managed APIs & opt. `Control 3B` state), `BYO-OAuth` (`C1`), or optional dedicated spoke runtime + Provisioned Throughput (`C2`) |
| **Pattern B: Dedicated Silo** | Part 4 (upcoming) | Strict sovereign or regulator-mandated isolation (no shared Hub) | Dedicated Google Cloud project, `VPC-SC` perimeter, IAM Principal Access Boundary, dedicated ingress (or optional shared global ingress gateway), dedicated agent runtime, and Cloud HSM CMEK (`FIPS 140-2 Level 3`) with KMS heartbeat revocation |

### What Comes Next in This Series

- **Part 4 (upcoming): Pattern B, The Dedicated Silo Architecture** (preview guide: [pattern-b-sovereign-silo.md](pattern-b-sovereign-silo.md)): Full single-tenant project isolation with `VPC-SC`, IAM Principal Access Boundary, dedicated ingress (or optional shared global ingress gateway), `FIPS 140-2 Level 3` Cloud HSM CMEK, and the active KMS heartbeat revocation pattern when contracts forbid any shared Hub.
- **Companion Guide: [Topology Decision Guide & Multi-Agent Catalog](decision-guide-agentic-triad.md):** Unifying **Patterns A, C1, C2, and B** in a 3-axis topology decision model, orchestrating shared and private catalog agents (`A2A`) with **Agent Registry** standalone skills (`SKILL.md`), and federating across multi-cloud SaaS estates.

### Conclusion: Deploy and Test the Hybrid Bridge Starter

By encoding tenant topology inside Cloud KMS-signed `ctx+jwt` claims and bridging over two-path **Private Service Connect**, SaaS providers manage tier mobility under a **shared responsibility model** (Google Cloud secures the underlying managed services and PSC transport, while the SaaS provider and enterprise customers govern corporate IdPs, `BYO-OAuth` app credentials, spoke CMEK key lifecycles, `ACCEPT_MANUAL` producer approvals, `VPC-SC` ingress rules, IAM/RLS policies, and compliance sign-offs).

Explore Google Cloud's public reference samples at [GoogleCloudPlatform/generative-ai](https://github.com/GoogleCloudPlatform/generative-ai) (including the [Part 2 pooled sample](https://github.com/GoogleCloudPlatform/generative-ai/tree/main/agents/pooled-multi-tenant-agents)), or launch the companion Pattern C starter via the 1-click Open in Cloud Shell button in [examples/pattern-c-hybrid-psc/README.md](../examples/pattern-c-hybrid-psc/README.md):

```bash
gcloud config set project "YOUR_PROJECT_ID"
cd examples/pattern-c-hybrid-psc

# Defaults: STRICT_JWT_TENANT_BINDING=0, KMS_PROTECTION_LEVEL=SOFTWARE, ENABLE_LIVE_GEMINI=0, SPOKE_PROJECT_ID=""
# Pass strict binding + HSM to match the hardened PC-LIVE-02 / PC-LIVE-03 captures:
STRICT_JWT_TENANT_BINDING=1 KMS_PROTECTION_LEVEL=HSM ./deploy.sh

# Runs BEFORE (shared_pool) -> atomic Firestore CAS flip -> AFTER (enterprise_spoke) + 10 sequential turns:
./verify.sh

# Runs terraform destroy (schedules KMS key version destruction; billed during the 30-day default wait, stops once DESTROYED). Delete the Artifact Registry repo separately; delete empty KMS key/ring metadata after DESTROYED:
./destroy.sh
```

*Production hardening checklist before leaving the sandbox:* replace the single shared demo spoke with one spoke per Enterprise tenant (setting `SPOKE_PROJECT_ID` when cross-project isolation is required), keep `STRICT_JWT_TENANT_BINDING=1`, restrict `/v1/admin/*` to an out-of-band admin role, switch the PSC hop from plain HTTP on a raw IP to HTTPS over a private Cloud DNS FQDN with Regional Internal ALB frontend mTLS (or Hub workload OIDC/SPIFFE JWT) and `tenant_id == expected_spoke_tenant`, set `reconcile_connections = true` on the `ServiceAttachment`, add concurrent multi-tenant isolation tests, and implement Phases 2, 3, 5, and 6 (including Memorystore cache invalidation, `>300s` drain, and soak) before migrating live customer data.

![Pattern C Runnable Deployment Proof: Live Google Cloud Private Service Connect service details for cymbal-patc-spoke-psc-686975 showing Connected forwarding rules 1 and NAT IP addresses in use 1.](../screenshots/verified-cloud-console/exec_pattern_c_psc_service_attachment.png)
*Pattern C Runnable Deployment Proof: Live Network Services Console view after running `examples/pattern-c-hybrid-psc`, confirming the active PSC `ServiceAttachment` `cymbal-patc-spoke-psc-686975` (`Connected forwarding rules: 1`, `NAT IP addresses in use: 1`, producer NAT subnet `cymbal-patc-spoke-psc-nat-686975` in the Spoke VPC; `/28` CIDR shown in `PC-LIVE-01`).*

## References

- [Private Service Connect Overview](https://docs.cloud.google.com/vpc/docs/private-service-connect)
- [Cloud Run Direct VPC Egress](https://docs.cloud.google.com/run/docs/configuring/vpc-direct-vpc)
- [Gemini platform Sessions Documentation](https://docs.cloud.google.com/gemini/platform/scale/sessions)
- [Gemini platform Memory Bank Documentation](https://docs.cloud.google.com/gemini/platform/scale/memory-bank)
- [Agent Sandboxes in Gemini Documentation](https://docs.cloud.google.com/gemini/platform/scale/sandbox)
- [Cloud Firestore Transactions & Atomic Compare-And-Swap](https://docs.cloud.google.com/firestore/native/docs/manage-data/transactions)
- [AlloyDB Customer-Managed Encryption Keys (CMEK)](https://docs.cloud.google.com/alloydb/docs/cmek)
- [Google Cloud Architecture Center: Multi-tenant agentic AI system](https://docs.cloud.google.com/architecture/multi-tenant-agentic-ai-system)
- [Context Caching in Gemini Overview](https://docs.cloud.google.com/gemini/platform/models/capabilities/context-caching)

## What's next

- **Companion Presentations & Editable Diagrams:**
  - [Download Part 3 Master Deck (16 slides, `.pptx`)](../slides/pattern-c-deck.pptx)
  - [Figure 1A Tenant Journey & Tier Mobility (`.drawio`)](../diagrams/pattern-c-tenant-journey.drawio) · [Figure 1B Pattern C1 Layer Hybrid (`.drawio`)](../diagrams/pattern-c1-topology.drawio) · [Figure 1C Pattern C2 Tier Hybrid (`.drawio`)](../diagrams/pattern-c2-topology.drawio) · [Figure 2 Live Tier Promotion Swimlane (`.drawio`)](../diagrams/pattern-c-tier-promotion.drawio)
- **Companion Code, Reference SQL & Downloadable Word Guide:**
  - [Runnable Hybrid PSC Starter (`examples/pattern-c-hybrid-psc`)](../examples/pattern-c-hybrid-psc/README.md) · [Spoke AlloyDB RLS DDL (`hybrid_spoke_rbac_rls.sql`)](../pattern-c-hybrid-psc/solution-implementation/hybrid_spoke_rbac_rls.sql) · [Terraform Hybrid PSC Blueprint](../pattern-c-hybrid-psc/terraform-hybrid-psc-blueprint/README.md) · [Hub WIF & Spoke Memory Bank CEL (`wif_and_memory_cel.tf`)](../pattern-c-hybrid-psc/terraform-hybrid-psc-blueprint/wif_and_memory_cel.tf)
  - [In-Memory Router & Migration Reference (`pattern_c_hybrid_router_and_migrator.py`)](../pattern-c-hybrid-psc/solution-implementation/pattern_c_hybrid_router_and_migrator.py) · [In-Memory Migration Test Suite (`run_tier_migration_suite.py`)](../pattern-c-hybrid-psc/zero-downtime-tier-upgrade-suite/run_tier_migration_suite.py)
  - [Download Word Guide (`.docx`)](../docs/word/pattern-c-hybrid-psc.docx)
- **Series Navigation:**
  - **Part 1:** [Series Overview & Strategy (Medium)](https://medium.com/google-cloud/building-multi-tenant-agentic-ai-systems-using-gemini-enterprise-agent-platform-for-b2b-saas-5075a8dfd1db) · **Previous (Part 2):** [Pattern A: The Pooled Architecture (Medium)](https://medium.com/@jjuneja/building-multi-tenant-agentic-ai-systems-using-gemini-agent-platform-for-b2b-saas-part-2-the-37d05fb30b5d) ([extended guide](pattern-a-pooled.md)) · **Next (Part 4, upcoming):** [Pattern B: Dedicated Silo](pattern-b-sovereign-silo.md) · **Companion:** [Topology Decision Guide & Multi-Agent Catalog](decision-guide-agentic-triad.md)

*Disclaimer: Cymbal CloudOps, FinVault Bank, and RetailStream are fictional examples. This guide and its companion sample are for informational purposes only, are not an officially supported Google product, and do not constitute legal or compliance advice.*

<!-- E2E_FLOW_START -->
<!-- Canonical Step-by-Step Logical & Technical E2E Flows served dynamically from diagrams/diagram_e2e_flows.json via toggleInlineFigureFlow(diagId) -->
<!-- E2E_FLOW_END -->
