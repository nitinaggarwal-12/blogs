---
title: "Building Multi-Tenant AI Agents on Google Cloud, Part 2: The Pooled Architecture"
subtitle: "How SaaS providers isolate tenant data, credentials, code execution, and memory on shared AI agent infrastructure."
series: "Part 2 of 5: Building Multi-Tenant Agentic AI Systems on Google Cloud"
workstream: "Part 2: Pattern A (The Governed Pool)"
authors: "Google Cloud Forward Deployed Engineering & AI Architecture Team"
target_audience: "B2B SaaS CTOs, Platform Architects, Security Engineers, and AI Infrastructure Leads"
reading_time: "14 min read"
tags: ["Gemini", "Pattern A Pooled", "ADK", "Agent Sandboxes", "Memory Bank", "Auth Manager", "AlloyDB", "Model Armor", "Cloud DLP", "Cloud Architecture Center"]
canonical_architecture: "https://docs.cloud.google.com/architecture/multi-tenant-agentic-ai-system"
diagrams: ["ws2-pattern-a-pooled", "ws2-c4-l3-mode-a-cow-prefork-heap-wipe-swimlane", "ws2-c4-l3-mode-b-session-sandbox-sticky-latch-swimlane"]
editable_slides: "slides/ws2-12slide-visual-deck.pptx"
status: "PUBLISH_READY"
---

# Building Multi-Tenant AI Agents on Google Cloud, Part 2: The Pooled Architecture

*How SaaS providers isolate tenant data, credentials, code execution, and memory on shared AI agent infrastructure.*

**Series:** Part 2 — Building Multi-Tenant Agentic AI Systems on Google Cloud

**Contributors:** Google Cloud Forward Deployed Engineering & AI Architecture Team

In [Part 1](ws1-reference-architecture-taxonomy-and-5hop-baseline.md), we compared three deployment models for multi-tenant AI agents: **Siloed** (a dedicated agent stack per customer), **Pooled** (one shared, governed platform), and **Hybrid** (shared compute paired with customer-hosted or dedicated spoke data). Unlike traditional SaaS backends that only isolate database rows, enterprise AI agents reason over live telemetry, execute diagnostic code, hold API credentials, and remember past incidents across weeks. Standing up dedicated cloud projects per customer isolates those layers easily at ten accounts, but at hundreds of tenants you maintain idle stacks between bursts of activity and ship every prompt, tool, and model upgrade hundreds of times.

This post goes deep on **Pattern A (The Governed Pool)** for ISV CTOs and platform architects. By the end of this guide, you will learn how to build a framework-agnostic multi-tenant agent architecture with **Gemini** on Google Cloud without single-stack lock-in, isolating enterprise identity, shared compute and sandboxes, session and long-term memory, governed model inference, and row-level data access. Every hop enforces one non-negotiable invariant outside the model so **Tenant A's users can never read Tenant B's data, User B can never retrieve Coworker A's private sessions or OAuth grants, and Agent A can never invoke Agent B's restricted tools.**

## Use Case

**Cymbal CloudOps** is a fictional B2B SaaS provider offering two catalog agents to enterprise engineering and risk teams: an **SRE Diagnostic Agent** (available to both Standard and Enterprise tiers) and a **Regulatory Compliance Agent** (restricted to Enterprise accounts). Two customers share the same pooled platform: **FinVault Bank** (`finvault`, Enterprise tier) and **RetailStream** (`retailstream`, Standard tier).

Consider one incident from start to finish with **Priya** (`priya@finvault.example.com`), an on-call SRE at **FinVault Bank**. Paged overnight for a payment-API latency spike, Priya signs into the Cymbal console with FinVault's corporate Okta SSO and asks the **SRE Diagnostic Agent** to investigate. The agent loads FinVault's custom runbook skills, parses logs inside an isolated sandbox, and queries FinVault's operational telemetry. When Priya follows up (*"Is this like last month's payment-gateway outage?"*), the agent recalls FinVault's past incident memory without touching coworker or RetailStream context. It identifies a matching connection-pool regression, then uses Priya's delegated Jira OAuth grant with outbound DLP redaction to open a sanitized incident ticket so she can approve the rollback.

*Scope note:* Enterprise agents can also be triggered asynchronously by alerts, chat integrations, or background schedules under a delegated workload identity model (covered in an upcoming installment on long-running asynchronous workflows); this guide focuses on interactive, user-initiated turns from the console or API.

To enforce isolation so FinVault's telemetry, credentials, code execution, and memories stay sealed from RetailStream at every step of Priya's investigation, Cymbal pulls those responsibilities apart using a **Disaggregated Brain** architecture.

## Disaggregated Brain

When teams build a single-tenant agent prototype, they typically co-locate reasoning, code execution, standing credentials, and network access inside one runtime boundary. That shortcut works for a single-customer demo, not for a multi-tenant production platform where one prompt-injected tool call or shared service account can turn a single compromised session into a cross-customer breach.

The **Disaggregated Brain** eliminates that blast radius by moving every isolation boundary outside the model, so security holds even if the model is confused or prompt-injected. Separating an agent into four independent conceptual roles lets each layer scale, recover, and lock down independently:

- **Policy Gateways (Application / API Ingress Gateway & Agent-to-Anywhere Egress Agent Gateway):** Every inbound user request and every outbound model, tool, or SaaS call crosses an infrastructure-enforced proxy outside the agent code. This perimeter enforces authentication, authorization policies, data-loss prevention, quotas, and audit telemetry uniformly across tenants.
- **The Brain (Stateless Turn Orchestrator):** A shared multi-tenant orchestration layer running close to model inference with zero stored session state and zero standing tenant credentials. It plans each turn and dispatches untrusted code execution out-of-process.
- **The Hands (Per-Session Isolated Sandboxes):** Ephemeral per-session execution sandboxes that run untrusted scripts and log parsers behind a hardened kernel boundary with zero mounted credentials, blocked instance metadata endpoints, and no direct internet egress (routing any required external calls strictly through outbound policy gateways).
- **The Vault (Auth Manager & Out-of-Process Credential Broker):** An isolated credential service holding standing secrets and service-account privileges outside both the Brain and the Hands. It issues short-lived, task-bound tokens only after independently verifying tenant, user, and agent workload identity.

### System Architecture & Core Subsystems (Cymbal on Google Cloud)

Applying the **Disaggregated Brain** to **Cymbal CloudOps**, Figure 1 maps these four conceptual roles onto Google Cloud services. The shared stack serves both **FinVault Bank** (Enterprise tier, entitled to both the **SRE Diagnostic Agent** and **Regulatory Compliance Agent**) and **RetailStream** (Standard tier, entitled to the **SRE Diagnostic Agent**).

![Figure 1: Pooled Multi-Tenant Agent Platform Architecture for Cymbal CloudOps on Google Cloud](../diagrams/ws2-pattern-a-pooled.svg)

*Figure 1: End-to-end Google Cloud reference architecture for Cymbal CloudOps across Identity Platform and WIF, Application / API Ingress Gateway, Cloud Run stateless orchestrators, Agent Sandboxes, Auth Manager Vault, Agent Registry and Egress Agent Gateway, Memory Bank, and AlloyDB.*

End to end, running this pooled SRE platform in production combines **six core subsystems** in request-flow order, wrapped by one horizontal trust and governance fabric across every layer (Figure 1):

- **Cross-Cutting Identity, Security & Networking Fabric:** **Identity Platform + WIF**, **Application / API Ingress Gateway**, **Agent-to-Anywhere Egress Agent Gateway**, **The Vault (Auth Manager & Out-of-Process Credential Broker)**, **Model Armor**, and **Cloud Data Loss Prevention (Cloud DLP)** enforce authentication, authorization, encryption, network policy, and audit logging across every subsystem below (Sections 1 and 4).
- **1. Service & Ingress Layer:** The console and API edge paired with the **Application / API Ingress Gateway (Cloud Run + IAP / Apigee)** authenticate Priya's corporate SSO login, verify DPoP proofs, and sign the short-lived context token (Section 1).
- **2. Agent Registry (Attached to Egress Governance):** The policy decision point governing catalog entitlements, tier limits, encryption key bindings, and active MCP tools per tenant and role. Request-level policy enforcement (CEL expressions and HTTP deny rules) executes at the **Agent-to-Anywhere Egress Agent Gateway** (Sections 2 and 4).
- **3. Compute Subsystem:** **The Brain** (stateless turn orchestrator) handles multi-tenant reasoning while **The Hands** (**Agent Sandboxes**) execute untrusted diagnostic scripts out-of-process (Section 2).
- **4. Session & Memory Subsystem:** **Cloud Firestore** (Cloud KMS CMEK) checkpoints active turns while scoped **Memory Bank** serves bounded long-term recall (Section 3).
- **5. Model Inference Subsystem:** **Governed Gemini Model Routing**, shared prefix caching, and **Memorystore for Redis** quota bulkheads protect latency and token budgets across tiers (Section 4).
- **6. Data & SaaS Integration Subsystem:** **AlloyDB for PostgreSQL** (with row-level security, portable across Google Cloud databases) and delegated **Jira/ServiceNow** MCP tools ground diagnostics and remediation (Section 4).

> [!NOTE]
> **When to graduate beyond Pattern A:** Route regulated customers to [Pattern C (Hybrid Bridge)](ws4-pattern-c-hybrid-dynamic-tiering.md) when their contract mandates dedicated customer-hosted or spoke databases over Private Service Connect, or to [Pattern B (Dedicated Silo)](ws3-pattern-b-sovereign-silos.md) when banking, defense, or healthcare rules require a dedicated Google Cloud project, VPC Service Controls perimeter, and a customer-held Cloud HSM kill-switch.

To see how a platform architect builds, secures, and scales this stack without gaps, the next four sections follow Priya's incident in request-flow order, from identity and authorization through stateless compute, session memory, and governed egress.

## 1. Identity, Authorization & Credential Brokerage (Ingress Gateway & The Vault)

Every pooled request starts at the trust boundary before touching an agent container or cloud resource. Instead of trusting tenant IDs from HTTP headers or sharing one coarse service account downstream, Cymbal derives tenant, user, and target agent identity cryptographically at ingress and enforces a three-layer lock before issuing any cloud or SaaS credential.

### User Trigger & Pooled Corporate SSO (Identity Platform + WIF)

When Priya starts a diagnostic turn from the Cymbal console, CLI, or API, she signs in with FinVault's corporate SSO login using OpenID Connect (OIDC) or SAML. Syncing enterprise employees into Google Cloud IAM across hundreds of customers creates severe credential sprawl and operational friction, so Cymbal combines **Google Cloud Identity Platform** multi-tenancy with **Workload Identity Federation (WIF)**:

- **Issuer-Bound Federation (Zero Directory Sync):** Each new tenant binds its corporate issuer and client audience (`1:1` with its tenant identifier) at the ingress gateway. Because identity derives strictly from the verified cryptographic signature and issuer binding, one enterprise's IdP is prevented from asserting a user inside another tenant. Onboarding a new enterprise tenant requires zero new compute or database clusters: bind the tenant's corporate OIDC issuer, provision its dedicated **Cloud KMS** key and per-tenant IAM service account, and register its catalog entitlements in **Agent Registry**.
- **No Workforce Identity Federation or Per-Human GCP Service Accounts:** End users invoke Cymbal's SaaS application endpoints rather than direct Google Cloud IAM consoles. Enterprise employees never receive personal Google Cloud IAM principals; downstream Google Cloud resource access uses workload federation and per-tenant service accounts managed exclusively by **The Vault**.

```yaml
# WIF Pool Provider Attribute Mapping & Issuer Lock (FinVault Okta IdP)
attribute_mapping:
  google.subject: "assertion.sub"
  attribute.tenant_id: "'finvault'"
  attribute.user_role: "assertion.groups"
attribute_condition: "assertion.iss == 'https://finvault.okta.com/oauth2/default'"
```

### Sender-Bound DPoP & Application / API Ingress Gateway

Once the identity edge validates Priya's corporate SSO login, the **Application / API Ingress Gateway** prepares the internal trust envelope. The reference deployment runs this ingress boundary on **Cloud Run behind Identity-Aware Proxy (IAP)** and **Cloud Armor** for SaaS portals and upstream callers, with **Apigee** available as an optional enterprise API-management perimeter for external developer portals. Where teams want managed prompt-injection screening directly at the edge, a Google-managed **Client-to-Agent (CTA) Agent Gateway** can optionally front this ingress layer strictly for content authorization (**Model Armor**). Request authentication, DPoP verification, and Cloud KMS context-token signing remain in the Cloud Run, IAP, or Apigee ingress tier:

- **DPoP Token Exchange & Header Hygiene:** Priya's browser or API client exchanges her IdP token once for a short-lived, configurable gateway access token bound via **Demonstrating Proof-of-Possession (DPoP)** to a cryptographic key only her session holds. Each subsequent request carries a single-use proof, while the gateway strips untrusted caller-supplied tenant headers and rejects caller-forged tenant fields.
- **Cloud KMS Context Token Signing:** Using a non-exportable **Cloud Key Management Service (Cloud KMS)** hardware signing key held exclusively by the gateway, the ingress service signs a short-lived context token binding FinVault (`tenant_id`), Priya (`sub`, `user_role`), the entitled catalog agent (`agent_id`), and allowed scopes. It defers deep prompt and tool inspection to Section 4's outbound agent gateway, where full assembled tool payloads are visible:

```json
{
  "typ": "ctx+jwt",
  "iss": "cymbal-ingress-gateway",
  "aud": "cymbal-agent-runtime",
  "sub": "priya@finvault.example.com",
  "tenant_id": "finvault",
  "user_role": "sre_admin",
  "agent_id": "cymbal_shared_diagnostic_agent",
  "scope": ["2lo:cymbal.telemetry.read", "3lo:jira.incidents.write"],
  "exp": 1794888000
}
```

### Three-Layer Identity Lock (Tenant ∩ User ∩ Agent)

Most multi-tenant breaches happen when an application validates tenant identity once at the login edge and then lets downstream runtimes share one coarse service account. Checking only tenant and user identity also fails whenever two enterprises share identical role names (`sre_admin`, `analyst`) or when a diagnostic agent tries to call a restricted compliance API. Because **neither the Brain nor the Hands holds standing credentials**, every downstream request must satisfy **three independent locks** enforced outside the model before **The Vault** mints or releases a single credential:

- **Layer 1 (Tenant Lock):** Proven by the ingress gateway's IdP binding (**FinVault Bank** vs. **RetailStream**), designed to prevent one customer from reading another's secrets, storage folders, or database rows.
- **Layer 2 (User & Role Lock):** Carried inside the signed context token on every hop (separating FinVault SRE **Priya** from read-only colleagues without creating per-employee Google Cloud service accounts), preventing coworker memory leaks or OAuth token confusion.
- **Layer 3 (Agent Workload Lock):** Enforced via **Cloud Run Agent Identity (Preview)**, which provisions managed **SPIFFE X.509 mTLS certificates** and workload tokens per agent service. Downstream gates verify that the calling container's SPIFFE identity matches the signed `agent_id` in the context token, failing closed on any mismatch.

### The Vault: Auth Manager & Out-of-Process Credential Broker

**The Vault** pairs **Auth Manager** with an out-of-process **Credential Broker** service in the reference deployment. At runtime, whenever **The Brain** (Section 2) needs cloud data or an external SaaS API during Priya's turn, it presents both the signed context token and its SPIFFE workload identity to **The Vault**, which returns two strictly scoped credential types:

- **2LO Cloud Access (Infrastructure IAM Wall):** Mints a short-lived Google Cloud Security Token Service (STS) access token scoped exclusively to FinVault's deterministic per-tenant Cloud Service Account and **Cloud KMS** encryption key.
- **3LO SaaS OAuth (User Consent Partition):** Checks out Priya's user-bound external OAuth handle (Jira or ServiceNow) from a consent vault partitioned strictly by `(tenant_id, user_id, required_scope)`, blocking any cross-tenant or coworker token misuse.

To reduce repeated STS exchange latency on multi-step tool chains without bypassing per-tenant scoping, **The Vault** caches brokered tokens strictly by `(tenant, agent, scope)` with automatic pre-expiry refresh. Agent suspension or tenant offboarding immediately revokes cached credentials and disables **Cloud KMS** decryption access across replicas. Downstream gates also check tenant active status against a shared revocation store (**Cloud Firestore** or **Memorystore for Redis**), failing closed immediately even before a short-lived context token expires.

## 2. Compute & Execution: Stateless Turn Orchestrator, Agent Sandboxes & Dynamic Skills

With identity cryptographically locked into the signed context token and **The Vault** enforcing the three-layer lock on every downstream credential request, the ingress gateway forwards Priya's turn into the shared compute plane. Here the architecture splits planning from execution so high-concurrency multi-tenant routing never compromises runtime isolation.

### The Brain: Stateless Agent Runtime / Turn Orchestrator

**The Brain** is a stateless turn orchestrator running on **Cloud Run** (portable to **Google Kubernetes Engine** or managed **agent runtime in Gemini**). Because the control and data planes rely on standard HTTP/JSON-RPC, signed context tokens, and workload mTLS identities, teams can run catalog agents built with **Agent Development Kit (ADK)**, **LangGraph**, or **bring-your-own (BYO)** containerized frameworks side by side without platform lock-in.

When a turn arrives at an orchestrator replica:

1. It verifies the signed context token signature using **Cloud KMS public keys only** with zero signing privileges.
2. It resolves FinVault's tenant configuration and **Agent Registry** policies (subscription tier limits, Customer-Managed Encryption Key metadata, custom skills, and entitled `Tenant ∩ Role ∩ User Consent` tools), pruning unauthorized tools before the model sees them.
3. It binds request-scoped context isolation strictly for the active request, hydrates session and memory externally (Section 3), orchestrates reasoning and model or tool selection, checkpoints updated state externally, and discards local turn state immediately when the request completes.

### Why Stateless Orchestration + Per-Session Sandboxes Beat Sticky Routing

A common misconception is that load-balancer session affinity (sticky routing) or configuring [single-request container concurrency](https://cloud.google.com/run/docs/configuring/concurrency) makes it safe to execute untrusted skills, arbitrary code, or network I/O directly inside a shared SRE runtime container:

- **Sticky routing does not isolate SRE sessions:** Affinity cookies only attempt to route Priya's follow-up turn back to the same Cloud Run replica. They do not stop a **RetailStream** SRE's diagnostic turn from landing on that exact same replica milliseconds later.
- **Single-concurrency containers reuse warm process heaps:** Even with one active request at a time, RetailStream's SRE turn reuses the same warm container process and filesystem where FinVault's payment-API diagnostics just ran unless dirty memory pages are reclaimed or execution is isolated out-of-process.

Figures 2 and 3 illustrate the two complementary isolation patterns Cymbal uses to keep shared compute fast and clean across stateless and stateful workloads:

![Figure 2: Stateless Per-Turn Copy-on-Write Pre-Fork and Sandbox Execution Flow](../diagrams/ws2-c4-l3-mode-a-cow-prefork-heap-wipe-swimlane.svg)

*Figure 2: Stateless turn execution flow pairing lightweight orchestration with one-turn Copy-on-Write worker reclamation and out-of-process gVisor sandbox execution.*

![Figure 3: Per-Session Warm-Pool Sandbox Claim and Irreversible Tenant Latch Flow](../diagrams/ws2-c4-l3-mode-b-session-sandbox-sticky-latch-swimlane.svg)

*Figure 3: Stateful multi-turn session sandbox flow claiming a pre-warmed gVisor sandbox, latching it irreversibly to Priya's verified tenant and session (`HTTP 403` on any foreign caller), and destroying the sandbox on session close without recycling it to the pool.*

By keeping **The Brain** strictly for lightweight orchestration while running FinVault's log parsers and runbook scripts inside **The Hands**, any stateless orchestrator replica can serve Priya's next turn at high concurrency with sub-second warm starts. If a sandbox restarts mid-outage, **The Brain** rehydrates cleanly from external session storage without losing conversation history or risking cross-tenant heap exposure.

### Dynamic Runtime Skills & The Hands (Agent Sandboxes)

Enterprise teams codify operational runbooks through **two-tier dynamic runtime skills** without redeploying shared containers per customer:

- **Shared Baseline Skills:** Provider-authored diagnostic skills (`SKILL.md`) live in the immutable prompt prefix and stay warm across turns in the shared prompt cache.
- **Per-Tenant Custom Skills:** Customer-specific runbooks and diagnostic scripts load dynamically per turn from each tenant's IAM- and Cloud KMS-isolated **Cloud Storage** folder.

Whenever the agent executes untrusted diagnostic scripts, custom skill scripts, or log parsers, the orchestrator dispatches execution out-of-process to **The Hands**, implemented with [Agent Sandboxes in Gemini](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox) (or self-managed **GKE gVisor** warm pools). Each per-session **Agent Sandbox** runs inside a **gVisor** user-space kernel boundary as an unprivileged user in an isolated filesystem, enforces a short-lived configurable TTL, blocks cloud metadata endpoints, and mounts zero standing credentials. **The Brain** fetches telemetry using FinVault's brokered 2LO identity and stages sanitized, read-only input files via the execution API; workloads whose sandboxes require external package or API access route traffic exclusively through Section 4's outbound gateway.

## 3. Session & Memory Layer: Firestore Checkpoints and Scoped Memory Bank

When Priya asks her follow-up question (*"Is this like last month's payment-gateway outage?"*), **The Brain** remains completely stateless between turns, hydrating both active multi-turn conversation history and long-term cross-incident recall from external, tenant-isolated Google Cloud data planes via FinVault's brokered 2LO identity.

### Active Session State: Cloud Firestore & Managed Sessions in Gemini

To keep multi-turn investigations consistent across any stateless orchestrator replica, Cymbal persists active session history externally in **Cloud Firestore** (or managed **sessions in Gemini**) partitioned by `{tenant_id}:{user_id}:{session_id}`. Every session record uses **Authenticated Encryption with Associated Data (AEAD) envelope encryption** under FinVault's dedicated **Cloud KMS Customer-Managed Encryption Key (CMEK)** bound cryptographically to `(tenant, user, scope, key)` and screened on read for indirect prompt injection. If a sandbox restarts or a load balancer routes turn two to a different Cloud Run container, Priya's session resumes cleanly without sticky routing.

### Long-Term Memory: Memory Bank Isolation

Raw incident logs, operational telemetry, and full postmortem archives do not belong in agent memory or raw prompt context, where they would quickly bloat the context window. Instead, the **SRE Diagnostic Agent** queries **AlloyDB** telemetry on demand via MCP tools, reads FinVault runbooks from **Cloud Storage**, and parses logs inside **Agent Sandboxes** so only compact findings reach **The Brain**.

For cross-week recall without context bloat, **Memory Bank in Gemini** retrieves a bounded set of distilled **semantic** (facts) and **episodic** (past interaction) memories (`top_k=5` in the reference implementation). Scope keys separate **user-level memory** (`tenant_id + lob + user_id + agent_id`, such as Priya's preferred diagnostic sequence and Jira rollback formatting) from **team or org-level memory** (`tenant_id + lob + agent_id`, such as FinVault's distilled takeaway from last month's payment-gateway connection-pool regression). Even when tenants share one pooled **Memory Bank** instance, four layered controls enforce the `Tenant ∩ User ∩ Agent` invariant outside the model.

#### Control 1: Exact-Match Scopes & Isolated Consolidation

Every memory is saved with a **scope** dictionary of up to five key-value labels populated strictly by server-verified context token claims (never by model output):

```json
{
  "tenant_id": "finvault",
  "lob": "retail_banking",
  "user_id": "priya@finvault.example.com",
  "agent_id": "cymbal_shared_diagnostic_agent"
}
```

Lookups perform exact matching with zero wildcards, so a prompt-injected turn cannot query another user's or tenant's memories. Background **consolidation and deduplication** uphold the same boundary: the consolidation model compares newly extracted semantic or episodic memories strictly against existing memories sharing that exact scope dictionary, preventing cross-tenant mixing during memory synthesis.

#### Control 2: Cloud IAM `memoryScope` CEL Enforcement

Because application code could contain a bug that constructs the wrong scope label, **Memory Bank** exposes each request's scope attributes directly to **Google Cloud IAM**. Attaching a **Common Expression Language (CEL)** condition to `roles/aiplatform.memoryUser` binds FinVault's brokered 2LO service account to FinVault's own tenant and agent scope at the cloud perimeter, returning `403 PERMISSION_DENIED` on any cross-tenant read or write:

```cel
api.getAttribute('aiplatform.googleapis.com/memoryScope', {})['tenant_id'] == 'finvault' &&
api.getAttribute('aiplatform.googleapis.com/memoryScope', {})['agent_id'] == 'cymbal_shared_diagnostic_agent'
```

#### Control 3A & 3B: Regional Residency & Dedicated Instance Graduation

Memories remain at rest in the region where the **Memory Bank** is provisioned. To help support GDPR and regional data residency requirements (**Control 3A**), pair regional Memory Bank instances with regional Google Cloud projects, **VPC Service Controls (VPC-SC)** perimeters, and regional Gemini extraction endpoints so US workloads cannot query EU memories. When a regulated customer requires a dedicated CMEK key, an isolated VPC-SC perimeter, custom retention TTLs, or dedicated quota (**Control 3B**), graduate that tenant to a dedicated Memory Bank instance by routing its per-call resource name with zero agent code changes.

## 4. Governed Egress, Model Routing, Data Layer & End-to-End Flow

With FinVault's past outage context hydrated, Priya's turn calls **Gemini** to synthesize root cause, queries **AlloyDB** operational telemetry, and opens a **Jira** incident. Every outbound call crosses a unified egress control point before returning results to Priya's console.

### Agent-to-Anywhere Egress Agent Gateway & AI Guardrails

Because the platform cannot predict at login which model tier, MCP server, or third-party SaaS endpoint an agent will call mid-turn, every outbound call from **The Brain** or **The Hands** routes through the **Agent-to-Anywhere Egress Agent Gateway**. This egress boundary is where **Agent Registry** request-policy enforcement executes (including CEL expressions, tool allowlists, and HTTP deny rules). In the local-first companion repository ([`pooled-multi-tenant-agents`](https://github.com/GoogleCloudPlatform/generative-ai/tree/main/agents/pooled-multi-tenant-agents)), Python runtime interceptors and in-memory token buckets model these outbound checks cleanly without requiring cloud dependencies, mapping in production to **ADK** interceptors, **Memorystore for Redis** (or **Firestore** atomic bulkheads in `examples/blog-02-pattern-a-pooled`), and **Managed Agent Gateway (Preview)** paired with **Agent Registry** policies and **Cloud Load Balancing Service Extensions**:

- **AI Security Screening (Model Armor & Cloud DLP):** **Model Armor** inspects outbound prompts and inbound tool responses for prompt or indirect SQL injection. In parallel, **Cloud Data Loss Prevention (Cloud DLP)** redacts sensitive fields (payment card numbers, IBANs, SSNs, routing numbers) before data reaches models or third-party APIs.
- **Noisy-Neighbor Quota Bulkheads (Memorystore for Redis):** Atomic token-bucket rate limits in **Memorystore for Redis** enforce each tenant's per-minute request (RPM), token (TPM), thinking-budget, and session turn caps, paired with targeted per-tenant key eviction on offboarding rather than global cache flushes. If **RetailStream** launches a flash-sale burst that saturates its Standard-tier bucket, Cymbal returns `HTTP 429` cleanly without starving **FinVault Bank**'s Enterprise latency targets.

### Governed Gemini Model Routing & Shared Prefix Caching

Both Standard and Enterprise tiers run on a shared default **Gemini** model configured with tier-clamped thinking budgets and schema trimming for fast lookups, escalating mid-turn to a frontier **Gemini** reasoning advisor at most once per turn when deep root-cause synthesis is needed. To cut inference latency and token consumption without risking cross-tenant leakage, per-model [context caching in Gemini](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/context-cache/context-cache-overview) stores strictly static, provider-authored system prompts, tool schemas, and baseline skills. As of November 2026, supported **Gemini** models offer **4,096-token minimum** immutable prefixes for **up to a 90% discount on cached input tokens** (per Google Cloud documentation), while tenant-specific custom skills and retrieved memories are injected post-prefix per turn.

### Multi-Tenant Data Layer & Enterprise SaaS Actions

At the bottom of the call path sit enterprise telemetry stores and customer SaaS workflows, both verified independently against the signed context envelope.

**Database Portability (AlloyDB for PostgreSQL & Google Cloud):** **AlloyDB for PostgreSQL** serves as Cymbal's reference relational store. Before executing any SQL query, the MCP server re-verifies the signed context token using Cloud KMS public keys, checks workload SPIFFE binding, opens a zero-password per-tenant IAM database connection under a non-bypass database role (defined in [`pooled_gateway_and_rls.sql`](../workstream-2-pattern-a-pooled/2.3-solution-implementation/pooled_gateway_and_rls.sql)), and sets transaction-scoped session claims under forced row-level security. *(PostgreSQL requires at least one `PERMISSIVE` base policy alongside any `AS RESTRICTIVE` write-RBAC policy; a table with only `RESTRICTIVE` policies denies all rows.)*

```sql
ALTER TABLE agent_episodic_memory ENABLE ROW LEVEL SECURITY;
ALTER TABLE agent_episodic_memory FORCE ROW LEVEL SECURITY;

-- 1. PERMISSIVE base policy: isolates rows strictly by verified transaction-scoped claims
CREATE POLICY tenant_isolation_policy ON agent_episodic_memory
  AS PERMISSIVE
  FOR ALL
  USING (
    tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
    AND current_setting('app.current_user_role', true) IN ('sre_admin', 'compliance_officer', 'read_only_analyst')
    AND current_setting('app.current_agent_id', true) IN ('cymbal_shared_diagnostic_agent', 'finvault_regulatory_escalation_agent')
  )
  WITH CHECK (tenant_id = NULLIF(current_setting('app.current_tenant', true), ''));

-- 2. RESTRICTIVE write RBAC policy: blocks read_only_analyst mutations
CREATE POLICY tenant_memory_write_rbac_policy ON agent_episodic_memory
  AS RESTRICTIVE
  FOR UPDATE
  USING (
    tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
    AND current_setting('app.current_user_role', true) IN ('sre_admin', 'compliance_officer')
  )
  WITH CHECK (
    tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
    AND current_setting('app.current_user_role', true) IN ('sre_admin', 'compliance_officer')
  );

BEGIN;
  SELECT set_config('app.current_tenant', 'finvault', true);
  SELECT set_config('app.current_user_role', 'sre_admin', true);
  SELECT set_config('app.current_agent_id', 'cymbal_shared_diagnostic_agent', true);
  SELECT id, content FROM agent_episodic_memory LIMIT 8;
COMMIT;
```

The table below shows how Cymbal's data-lock pattern maps identically across Google Cloud database engines:

| **Database Engine** | **How Tenant RLS & User/Agent RBAC Are Enforced** |
| --- | --- |
| **AlloyDB for PostgreSQL & Cloud SQL** | Sets transaction-scoped session variables for the verified tenant, user role, and agent identity under forced row-level security (using a non-bypass role that resets state on connection return) so policies filter rows by tenant while column grants and restrictive write policies govern mutations by role and agent. |
| **Spanner** | Combines parameterized or definer-rights views over tenant-keyed tables (with optional table interleaving for physical co-location) and **Fine-Grained Access Control (FGAC)** database roles mapped to the verified user role and agent scope. |
| **Cloud Firestore** | Partitions documents under per-tenant collections and tenant-and-user composite keys, enforcing read and write RBAC against the verified role and agent claims. |
| **BigQuery** | Pairs **Row-Level Access Policies** over the tenant identifier with **BigQuery column-level access control (policy tags)** and authorized views or table IAM scoped to the verified role and agent identity. |

Because every backend database checks the verified context envelope independently, agent application code stays insulated from storage-engine differences.

**Enterprise SaaS Actions (Jira & ServiceNow):** When Priya's diagnostic turn opens or updates a Jira incident, **The Brain** resolves FinVault's entitled tool via the **Agent Registry** and checks out Priya's user-scoped 3LO OAuth token from **The Vault (Auth Manager & Out-of-Process Credential Broker)**. It then executes the outbound REST or MCP call through the **Agent-to-Anywhere Egress Agent Gateway** under outbound **Cloud DLP** masking and inbound **Model Armor** screening.

<!-- GENUINE_3P_BEFORE_AFTER_START -->

### Verified Live Before-vs-After Cloud Console & Commercial SaaS Proofs

> [!IMPORTANT]
> **Live Cloud Console Proof Pair (`WS2-BA-01` Pooled Row-Level Security) & Authenticated Pooled Runtime (`WS2-CTRL-02`):** The live `2880x1620` Retina captures below are part of the series-wide `19/19` cryptographically verified captures (`13` Google Cloud Console + `6` commercial SaaS captures in Atlassian Jira Cloud and ThoughtSpot Cloud across `9` BEFORE-to-AFTER pairs, alongside protocol-level AWS Bedrock AgentCore MCP and Amazon S3 audit ledger verification across all 10 SaaS targets). Explore the full catalog in the [Multi-Cloud Console & Commercial SaaS Verification Atlas](saas-10-visual-verification-and-redteam-atlas.md) and the [Part 2 Internal Architecture & Implementation Guide](../docs/internal-guides/part2-pooled-internal-guide.md).

#### WS2-BA-01 (BEFORE): Unscoped Pooled Query Exposing 7 Rows Across Competing Tenants
**Provider:** Google Cloud Console (`BigQuery Studio`) · **Table:** `cymbal-ge-hub-2026.cymbal_agentic_finops_otel.pattern_a_pooled_rls_entities` · **[Open Live BigQuery Studio ↗](https://console.cloud.google.com/bigquery?project=cymbal-ge-hub-2026&ws=!1m4!1m3!3m2!1scymbal-ge-hub-2026!2scymbal_agentic_finops_otel)**

![WS2 BEFORE: Live BigQuery Studio query without Pattern A tenant isolation returning 1 to 7 of 7 rows across competing tenants finvault, globex, and medcore in cymbal-ge-hub-2026.](../screenshots/verified-cloud-console/ws2_before_pooled_rls_cross_tenant_bleed.png)
*WS2-BA-01 BEFORE: Without Pattern A signed context binding, an unscoped pooled query returns 1 to 7 of 7 rows exposing `finvault`, `globex`, `medcore`, and `retailstream` in the same result grid.*

#### WS2-BA-01 (AFTER): Pattern A Signed Context Scoping Returning Strictly 2 FinVault Rows (`0` Foreign Rows)
**Provider:** Google Cloud Console (`BigQuery Studio`) · **Policy:** Active Row Access Policy `tenant_pooled_rls_policy` · **[Open Live BigQuery Studio ↗](https://console.cloud.google.com/bigquery?project=cymbal-ge-hub-2026&ws=!1m4!1m3!3m2!1scymbal-ge-hub-2026!2scymbal_agentic_finops_otel)**

![WS2 AFTER: Live BigQuery Studio Pattern A JWT tenant-context query returning strictly 1 to 2 of 2 FinVault rows ENT-FV-1001 and ENT-FV-1003 with zero globex, medcore, or retailstream rows leaked.](../screenshots/verified-cloud-console/ws2_after_pooled_rls_tenant_isolated.png)
*WS2-BA-01 AFTER: Enforcing Pattern A signed tenant-context scoping returns strictly 1 to 2 of 2 authorized FinVault records (`ENT-FV-1001` and `ENT-FV-1003`) with zero rows from `globex`, `medcore`, or `retailstream`.*

#### WS2-CTRL-02 (Control Plane): Authenticated Pooled Cloud Run Orchestrator & OAuth Gateway
**Provider:** Google Cloud Console (`Cloud Run Services`, `cymbal-ge-hub-2026`) · **[Open Live Cloud Run Services ↗](https://console.cloud.google.com/run/services?project=cymbal-ge-hub-2026)**

![WS2 Control Plane: Live Google Cloud Run Services in cymbal-ge-hub-2026 showing cymbal-multi-tenant-patterns and mcp-oauth21-obo-gateway running in us-west1 with Require authentication.](../screenshots/verified-cloud-console/ws5_after_a2a_gateway_federation.png)
*WS2 Control Plane: Live Cloud Run services verifying the authenticated Pattern A pooled orchestrator tier (`cymbal-multi-tenant-patterns`) and MCP OAuth gateway (`mcp-oauth21-obo-gateway`) with `Require authentication` enforced.*

<!-- GENUINE_3P_BEFORE_AFTER_END -->

### Putting It All Together: End-to-End Request Trace

Priya's investigation traverses six independent security checkpoints in chronological order. Because every gate re-verifies the signed context envelope independently outside the model, this layered design helps prevent a single prompt injection, confused tool call, or container restart from crossing tenant, user, or agent boundaries:

1. **Sign In (Identity Platform & WIF):** Priya signs into the Cymbal console with FinVault's Okta SSO, binding her verified issuer and role (`sre_admin`) to `finvault` and exchanging her login for a short-lived, configurable DPoP sender-bound token.
2. **Enter Application / API Ingress Gateway & Sign Context Token:** The **Application / API Ingress Gateway (Cloud Run + IAP / Apigee)** strips untrusted caller-supplied tenant headers and verifies single-use DPoP proof and catalog entitlement. It then signs a short-lived **Cloud KMS** `ctx+jwt` token locking tenant, user, and target agent identity.
3. **Hydrate Session & Scoped Memory + Run Sandbox:** **The Brain** verifies `ctx+jwt` with Cloud KMS public keys only, using FinVault's brokered 2LO identity to hydrate CMEK-encrypted **Cloud Firestore** session state and bounded **Memory Bank** recall. It then dispatches untrusted log parsing to an isolated gVisor **Agent Sandbox** (**The Hands**).
4. **Mint & Check Out Task-Bound Credentials (Auth Manager Vault):** **Auth Manager** and the out-of-process **Credential Broker** verify both `ctx+jwt` and the caller's SPIFFE workload identity before minting short-lived per-tenant 2LO cloud tokens or checking out Priya's partitioned 3LO Jira OAuth grant.
5. **Screen Outbound Calls at the Egress Gateway:** Outbound model, MCP, and SaaS calls pass unified egress governance (**ADK** interceptors or **Managed Agent Gateway**). This boundary enforces **Agent Registry** policies (CEL expressions and tool allowlists), **Memorystore for Redis** tenant token buckets, **Model Armor** prompt-injection screening, and **Cloud DLP** PII redaction.
6. **Enforce Data Locks, Prefix Cache & Scoped Consolidation:** **AlloyDB for PostgreSQL** (or **BigQuery** / **Spanner** / **Cloud Firestore**) enforces transaction-scoped tenant row-level security and role or agent RBAC, **Gemini** serves inference over the shared immutable prompt cache, and **Memory Bank** consolidates distilled takeaways strictly within FinVault's IAM CEL-locked scope.

## 5. Key Takeaways, Upcoming Posts & Conclusion

Running AI agents on shared infrastructure does not mean bundling reasoning, code execution, and standing credentials into one shared service account. By disaggregating **The Brain** (stateless turn orchestrator), **The Hands** (ephemeral, zero-credential **Agent Sandboxes**), and **The Vault** (**Auth Manager** & out-of-process 2LO/3LO Credential Broker) between an **Application / API Ingress Gateway** and an **Agent-to-Anywhere Egress Agent Gateway**, each layer scales and locks down independently. SaaS providers achieve fast tenant onboarding and **up to a 90% discount on cached input tokens** (as of November 2026) while enforcing the `Tenant ∩ User ∩ Agent` invariant at every hop.

This design also provides **architectural portability**. Because tenant, user, and agent identity travel inside the signed context token rather than hardcoded hostnames, agent code stays unchanged as customer compliance mandates tighten. The same codebase supports all three deployment topologies through Terraform configuration alone:

| **Packaging Pattern** | **Primary Fit** | **Infrastructure & Data Boundary** |
| --- | --- | --- |
| **Pattern A: Governed Pool** | Default for Standard & Enterprise SaaS tiers | Shared compute pool + ephemeral gVisor sandboxes, per-tenant IAM, Cloud KMS CMEK keys, and database row-level security |
| **Pattern B: Dedicated Silo** | Strict regulatory isolation mandates | Dedicated Google Cloud project, VPC Service Controls perimeter, IAM Principal Access Boundary, agent runtime, and Cloud HSM CMEK database per tenant |
| **Pattern C: Hybrid Bridge** | Customers keeping data in their own or dedicated spoke VPC | Shared compute pool + Private Service Connect to dedicated CMEK databases and MCP servers with zero-downtime live tier graduation |

Because the deployment patterns in this table isolate each layer cleanly via configuration, teams can start most SaaS customers in **Pattern A** and promote regulated accounts to **Pattern B** or **Pattern C** with zero agent rewrites.

### What Comes Next in This Series

In the next installments of this series, we build directly on this pooled foundation:

- **[Part 3: Pattern B (Dedicated Silo)](ws3-pattern-b-sovereign-silos.md):** Isolating regulated banking, healthcare, and public-sector tenants in dedicated Google Cloud projects with **VPC Service Controls**, **IAM Principal Access Boundaries**, Confidential GKE **Gemma 3**, and a sub-60-second customer-held **Cloud HSM CMEK** kill-switch.
- **[Part 4: Pattern C (Hybrid Bridge)](ws4-pattern-c-hybrid-dynamic-tiering.md):** Pairing the shared Pattern A control and stateless compute plane with unidirectional **Private Service Connect** spokes and zero-downtime live tier promotion.
- **[Part 5: Topology Decision Guide & Multi-Agent Catalog](ws5-decision-guide-and-agentic-triad.md):** Selecting deterministically across Patterns A, B, and C, orchestrating shared and private catalog agents with **Dynamic Runtime Skills**, and federating cleanly across multi-cloud SaaS tools.

### Conclusion: Deploy and Test the Pooled Architecture

Combining **Application / API Ingress and Agent-to-Anywhere Egress Gateways**, **Pooled Identity Platform and Workload Identity Federation**, **Auth Manager** (**The Vault** for 2LO and 3LO credentials), and scoped **Memory Bank** isolation around a **Disaggregated Brain & Hands** runtime separates trust from execution. With those boundaries enforced outside the model, SaaS providers can serve hundreds of enterprise tenants on shared infrastructure under a **shared responsibility model** (where customers configure and govern their own corporate IdPs, IAM/RLS policies, and deployments). For a zero-GCP local-first FastAPI walkthrough with real EC P-256 `ES256`, RFC 9449 DPoP replay checks, AES-256-GCM AEAD sessions, optional live **Gemini** calls via `google-genai`, and 14 automated `pytest` isolation tests, also explore the official Apache-2.0 [Pooled Multi-Tenant Agents Sample in `GoogleCloudPlatform/generative-ai`](https://github.com/GoogleCloudPlatform/generative-ai/tree/main/agents/pooled-multi-tenant-agents). Note that the local Cloud Shell stack below pairs live **BigQuery Row-Level Access Policies**, **Firestore** atomic RPM bulkheads, and authenticated **Cloud Run Gen2** (providing drop-in architectural compatibility with **Apigee**, **Memorystore for Redis**, and **Managed Agent Gateway (Preview)**).

Deploy and verify the complete Pattern A reference stack in your own Google Cloud project with zero code edits ([examples/blog-02-pattern-a-pooled/README.md](../examples/blog-02-pattern-a-pooled/README.md) · [Open in Cloud Shell](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/cloud-ai-fde/ge-blogs&cloudshell_working_dir=examples/blog-02-pattern-a-pooled)):

```bash
git clone https://github.com/cloud-ai-fde/ge-blogs.git
cd ge-blogs/examples/blog-02-pattern-a-pooled
./deploy.sh    # Provisions pooled BigQuery RLS table, Firestore RPM bulkhead, and Cloud Run gVisor service
./verify.sh    # Verifies live BEFORE -> AFTER row isolation (0 foreign rows) and HTTP 429 noisy-neighbor bulkhead
./destroy.sh   # Tears down all billable resources cleanly
```

![WS2 Runnable Deployment Proof: Live BigQuery Studio INFORMATION_SCHEMA.ROW_ACCESS_POLICIES results showing finvault_tenant_rls_policy on cymbal_pattern_a_pooled_ab385c.pooled_rls_entities.](../screenshots/verified-cloud-console/exec_blog02_bigquery_rls_pooled.png)
*WS2 Runnable Deployment Proof: Live BigQuery Studio `INFORMATION_SCHEMA.ROW_ACCESS_POLICIES` check after running `examples/blog-02-pattern-a-pooled`, confirming active `finvault_tenant_rls_policy` (`tenant_id = 'finvault'`).*

## References

- [Google Cloud Architecture Center: Multi-tenant agentic AI system](https://docs.cloud.google.com/architecture/multi-tenant-agentic-ai-system)
- [Official Companion Sample: `GoogleCloudPlatform/generative-ai` Pooled Multi-Tenant Agents (Apache-2.0)](https://github.com/GoogleCloudPlatform/generative-ai/tree/main/agents/pooled-multi-tenant-agents)
- [Agent Sandboxes in Gemini Documentation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox)
- [Context Caching in Gemini Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/context-cache/context-cache-overview)
- [Identity Platform Multi-Tenancy Overview](https://docs.cloud.google.com/identity-platform/docs/multi-tenancy)
- [AlloyDB for PostgreSQL Row-Level Security & Vector Search](https://cloud.google.com/alloydb/docs/ai/perform-vector-search)
- [Model Armor Overview](https://cloud.google.com/security-command-center/docs/model-armor-overview)
- [IETF RFC 9449: OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://datatracker.ietf.org/doc/html/rfc9449)

## What's next

- **Companion Presentations & Editable Diagrams:**
  - [Open Part 2 (10-Slide Lean Visual Deck) in Google Slides ↗](https://docs.google.com/presentation/d/1iDisKsFsqbgxX5lFh3KHd4vI7fWQlRDf8iph74kJdRQ/edit) · [Download `.pptx`](../slides/ws2-12slide-visual-deck.pptx)
  - [Open Part 2 (12-Slide Executive Deck) in Google Slides ↗](https://docs.google.com/presentation/d/1OjWG78L8T8JGTxsJid6vzU5wcacJNIYxO2qVGlNPMNI/edit) · [Download `.pptx`](../slides/ws2-executive-architecture-10slide-deck.pptx)
  - [Figure 1 Pattern A Pool (`.drawio`)](../diagrams/ws2-pattern-a-pooled.drawio) · [Figure 2 Mode A CoW Pre-Fork (`.drawio`)](../diagrams/ws2-c4-l3-mode-a-cow-prefork-heap-wipe-swimlane.drawio) · [Figure 3 Mode B Session Sandbox (`.drawio`)](../diagrams/ws2-c4-l3-mode-b-session-sandbox-sticky-latch-swimlane.drawio)
- **Implementation Guide, Breach Suite & Editable Google Doc:**
  - [Part 2 Internal Architecture & Implementation Guide (`Tab 2`)](../docs/internal-guides/part2-pooled-internal-guide.md) · [Terminology Bible (`Tab 3`)](../docs/internal-guides/terminology-bible.md)
  - [Pattern A Runtime (`pattern_a_pooled_service.py`)](../workstream-2-pattern-a-pooled/2.3-solution-implementation/pattern_a_pooled_service.py) · [AlloyDB RLS DDL (`pooled_gateway_and_rls.sql`)](../workstream-2-pattern-a-pooled/2.3-solution-implementation/pooled_gateway_and_rls.sql) · [10-Point Breach Suite (`run_breach_simulations.py`)](../workstream-2-pattern-a-pooled/2.5-breach-simulation-suite/run_breach_simulations.py) · [Terraform Starter](../workstream-2-pattern-a-pooled/2.6-terraform-starter/README.md) · [WIF & Memory Bank CEL (`wif_and_memory_cel.tf`)](../workstream-2-pattern-a-pooled/2.6-terraform-starter/wif_and_memory_cel.tf)
  - [Open Part 2 Multi-Tab Google Doc ↗](https://docs.google.com/document/d/15YASIZEeZ4i9X0KnooxjDcPIDoGnfuyWf-50UR51SM0/edit?resourcekey=0-lLM1d36y60xMkgO678CtSA) · [Download Clean Customer `.docx`](../docs/word/ws2-pattern-a-pooled-architecture.docx)
- **Series Navigation:**
  - **Previous:** [Part 1: Reference Architecture & Deployment Taxonomy](ws1-reference-architecture-taxonomy-and-5hop-baseline.md) · **Next:** [Part 3: Pattern B Dedicated Silo](ws3-pattern-b-sovereign-silos.md) · [Part 4: Pattern C Hybrid Bridge](ws4-pattern-c-hybrid-dynamic-tiering.md) · [Part 5: Topology Decision Guide & Multi-Agent Catalog](ws5-decision-guide-and-agentic-triad.md)

*Disclaimer: Cymbal CloudOps, FinVault Bank, and RetailStream are fictional examples. This guide and its companion sample are for informational purposes only, are not an officially supported Google product, and do not constitute legal or compliance advice.*

<!-- E2E_FLOW_START -->
<!-- Canonical Step-by-Step Logical & Technical E2E Flows served dynamically from diagrams/diagram_e2e_flows.json via toggleInlineFigureFlow(diagId) -->
<!-- E2E_FLOW_END -->
