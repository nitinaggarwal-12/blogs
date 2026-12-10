---
title: "Building Multi-Tenant AI Agents on Google Cloud, Part 4: Topology Decision Guide & Multi-Agent Catalog"
status: "PUBLISH_READY"
subtitle: "How SaaS CTOs choose between Pooled, Dedicated Silo, and Hybrid topologies, delegate across shared and private catalog agents, and federate across multi-cloud SaaS tools."
series: "Part 4 of 4: Building Multi-Tenant Agentic AI Systems on Google Cloud"
workstream: "Part 4: Topology Decision Guide, Multi-Agent Delegation & Multi-Cloud Federation"
authors: "Google Cloud Forward Deployed Engineering & AI Architecture Team"
target_audience: "CTOs, CISOs, VP Engineering, Principal Cloud Architects, and Multi-Cloud AI Platform Leads"
reading_time: "14 min read"
tags: ["Gemini", "Decision Guide", "A2A Delegation", "Dynamic Runtime Skills", "ADK", "Agent Sandboxes", "Memory Bank", "Auth Manager", "Multi-Cloud Federation", "Cloud Architecture Center"]
canonical_architecture: "https://docs.cloud.google.com/architecture/multi-tenant-agentic-ai-system"
diagrams: ["decision-guide-pattern-selector", "decision-guide-a2a-v7-topology", "decision-guide-quick-ref-matrix-v7-topology", "decision-guide-dynamic-skill-delegation-swimlane", "saas10-multicloud-a2a-mcp-bridge"]
editable_slides: "slides/decision-guide-agentic-triad-12slide-master-deck.pptx"
---

# Building Multi-Tenant AI Agents on Google Cloud, Part 4: Topology Decision Guide & Multi-Agent Catalog

*How SaaS CTOs choose between Pooled, Dedicated Silo, and Hybrid topologies, delegate across shared and private catalog agents, and federate across multi-cloud SaaS tools.*

**Series:** Part 4 of 4 — Building Multi-Tenant Agentic AI Systems on Google Cloud

**Contributors:** Google Cloud Forward Deployed Engineering & AI Architecture Team

Across [Part 1](pattern-a-pooled.md), [Part 2](pattern-b-sovereign-silo.md), and [Part 3](pattern-c-hybrid-psc.md), we designed and verified three multi-tenant deployment patterns on Google Cloud: **Pattern A (The Governed Pool)**, **Pattern B (Dedicated Sovereign Silo)**, and **Pattern C (Hybrid Bridge & Live Tier Promotion)**. Yet production enterprise AI platforms rarely stop at a single generalist prompt or a single cloud boundary. Platform architects need an objective rule to assign every new customer contract to the right topology, a safe way for shared catalog agents to delegate specialized sub-tasks over **Agent-to-Agent (`A2A`)** protocols to tenant-restricted agents without privilege escalation, and keyless federation to SaaS and data estates hosted across multiple clouds.

In this capstone installment, we codify a **Two-Question Binary Topology Selector**, trace multi-agent **A2A** delegation and hot-swapped **Dynamic Runtime Skills** with **Gemini** on Google Cloud, and walk through keyless multi-cloud MCP governance and Zero-PII OpenTelemetry attribution. Every hop preserves our core invariant outside the model so **Tenant A's users can never read Tenant B's data, User B can never retrieve Coworker A's private sessions or OAuth grants, and Agent A can never invoke Agent B's restricted tools.**

## Use Case

On **Cymbal CloudOps**, **RetailStream** (`retailstream`, Standard tier) is entitled to the shared **SRE Diagnostic Agent**, whereas **FinVault Bank** (`finvault`, Enterprise tier) is entitled to both the **SRE Diagnostic Agent** and FinVault's private **Regulatory Compliance Agent**.

Follow on-call FinVault SRE **Priya** (`priya@finvault.example.com`) through a cross-agent, multi-cloud incident. Investigating a payment-API latency spike that touches cross-border settlement reporting, Priya starts a turn with the **SRE Diagnostic Agent** via FinVault's Okta SSO. After isolating a connection-pool regression inside an **Agent Sandbox**, the **SRE Diagnostic Agent** delegates regulatory impact assessment over **A2A** to FinVault's **Regulatory Compliance Agent**, propagating Priya's signed context token without escalating privileges (whereas any **RetailStream** attempt to discover or invoke that compliance agent fails closed with `HTTP 403`). The compliance agent loads FinVault's custom regulatory runbook skill from **Cloud Storage**, queries cross-cloud BI and observability tools via keyless OIDC federation, and opens a Cloud DLP-redacted Jira escalation ticket while recording Zero-PII token attribution in **BigQuery**.

*Scope note:* Enterprise agents can also be triggered asynchronously by alerts, chat integrations, or background schedules under a delegated workload identity model (covered in an upcoming companion note on long-running asynchronous workflows); this guide focuses on synchronous user-initiated multi-agent turns and architecture selection.

## Disaggregated Brain

Scaling from one agent to a multi-agent catalog makes the **Disaggregated Brain** essential. Rather than letting sub-agents pass raw bearer credentials or share mutable memory in-process, every **A2A** hop crosses the exact same four boundaries:

- **Policy Gateways (API Ingress Gateway, Optional CTA Screen, Agent-to-Anywhere Egress Agent Gateway & AI Gateway):** API Ingress invokes Customer BYO IdP Federation as a sidecar and stamps Cloud KMS `ctx+jwt`; the mandatory **Egress Agent Gateway** governs internal **A2A** sub-agent delegation and external multi-cloud MCP calls, while the **AI Gateway (Apigee / LiteLLM)** governs routing across **Model Garden** (`Gemini`, `Claude`, `Llama`, and open models).
- **The Brain (Stateless Multi-Agent Turn Orchestrators):** Independently deployed stateless **Cloud Run** services per catalog agent (`SRE Diagnostic Agent` and `Regulatory Compliance Agent`, portable across **ADK**, **LangGraph**, and **BYO**) with distinct SPIFFE workload identities.
- **The Hands (Per-Session Isolated Sandboxes):** Ephemeral per-session **Agent Sandboxes in Gemini** (or **GKE gVisor** warm pools) executing custom skill scripts with zero credentials and blocked metadata access.
- **The Vault (Auth Manager & Out-of-Process Credential Broker):** Verifies `Tenant ∩ User ∩ Target Agent` on every delegated sub-agent hop before minting `2LO` Cloud STS tokens, `3LO` SaaS tokens, or keyless cross-cloud OIDC tokens.

### System Architecture, Two-Question Selector & Quick-Reference Matrix

Figure 1 codifies the **Binary Topology Selector** that maps any customer's compliance contract to **Pattern A (Pool)**, **Pattern C (Hybrid Bridge)**, or **Pattern B (Dedicated Silo)** using two yes-or-no questions while holding 80% of the **Disaggregated Brain** core constant:

![Figure 1: Multi-Tenant Architecture Pattern Selector across Pool, Hybrid Bridge, and Dedicated Silo](../diagrams/decision-guide-pattern-selector.svg)

*Figure 1: Binary governance selector mapping customer data-plane and compute-perimeter mandates deterministically to Pattern A (Governed Pool), Pattern C (Hybrid Private Service Connect Bridge), and Pattern B (Dedicated Sovereign Silo) over one shared architecture.*

1. **Question 1 (Full Silo & Project Sovereignty):** *Does a banking, healthcare, or defense regulator forbid shared Google Cloud projects, shared compute kernels, or require a customer-held Cloud HSM project kill-switch and `VPC Service Controls` (plus VPC firewall `0.0.0.0/0` egress deny)?* If **Yes**, deploy in **Pattern B (Dedicated Silo)** regardless of Question 2.
2. **Question 2 (Data & Network Residency, when Q1 is No):** *Does the customer contract require dedicated CMEK databases, regional data pinning, or private MCP servers inside a dedicated or customer-hosted VPC?* If **Yes**, deploy in **Pattern C (Hybrid Bridge)** (`C1` layer-decoupled hub compute + data spokes, or `C2` tier-based routing to dedicated spoke compute); if **No**, deploy in **Pattern A (The Governed Pool)**.

Figure 1B maps the complete two-question decision flow directly onto the Multi-Agent Catalog (`Shared + Private A2A`) and Multi-Cloud SaaS Federation plane, followed by the companion **Quick-Reference Matrix** (Figure 1C) comparing every pattern and subsystem side by side:

![Figure 1B: Decision Selector, Multi-Agent A2A Catalog & Multi-Cloud Federation Topology](../diagrams/decision-guide-a2a-v7-topology.svg)

*Figure 1B: End-to-end Part 4 topology uniting the two-question binary selector (top) with the multi-agent A2A delegation plane and governed multi-cloud SaaS federation plane (bottom).*

![Figure 1C: Part 4B Quick-Reference Matrix: What and When to Use Across Patterns A, B, C, A2A, and Multi-Cloud Federation](../diagrams/decision-guide-quick-ref-matrix-v7-topology.svg)

*Figure 1C: Quick-reference executive decision matrix comparing Pattern A, Pattern C1/C2, Pattern B, every multi-agent A2A plane component, and every multi-cloud federation transport.*

Across all three deployment outcomes, the same **six core subsystems** operate in request-flow order: **1. Service & Ingress Layer** (`Customer BYO IdP Federation` invoked as a sidecar by `API Ingress Gateway`), **2. Agent Registry** (catalog visibility & `A2A` / MCP policy), **3. Compute Subsystem** (`The Brain` & `Agent Sandboxes`), **4. Session & Memory Subsystem** (`Cloud Firestore` with optional managed sessions / AlloyDB & `Memory Bank`), **5. Model Inference Subsystem** (`AI Gateway -> Model Garden`, shared prefix cache, & `Memorystore for Redis` bulkheads), and **6. Data & Multi-Cloud SaaS Subsystem** (`AlloyDB`/`Spanner`/`Firestore`/`BigQuery` & federated MCP tools).

## 1. Identity, Authorization & Multi-Agent Delegation (Ingress Gateway & The Vault)

When an orchestrator delegates a sub-task to another catalog agent over **A2A**, naive architectures authenticate the sub-agent call using the parent container's broad service account, creating a classic **Confused Deputy** escalation path.

### Preserving the Three-Layer Lock (`Tenant ∩ User ∩ Agent`) Across `A2A` Hops

Cymbal closes that gap by re-evaluating all three locks on every **A2A** and multi-cloud transition:

- **Catalog Entitlement Pruning (`Agent Registry`):** When **RetailStream** signs in, **Agent Registry** filters FinVault's restricted **Regulatory Compliance Agent** out of the visible `A2A` catalog and rejects direct URI calls with `HTTP 403`.
- **Audience-Scoped `ctx+jwt` Re-Verification:** When Priya's **SRE Diagnostic Agent** delegates to the **Regulatory Compliance Agent** (`/.well-known/agent.json`), it forwards the Cloud KMS-signed context envelope binding `finvault` (`Tenant`), `priya@finvault.example.com` (`User`), and the target `agent_id` (`Agent`). The receiving agent verifies `ctx+jwt` using Cloud KMS public keys only, and **The Vault (Auth Manager & Out-of-Process Credential Broker)** verifies the receiving container's **Cloud Run Agent Identity** SPIFFE mTLS certificate before releasing compliance-scoped `2LO` or `3LO` tokens.
- **Keyless Cross-Cloud Federation (Zero Static AWS Keys):** When an entitled tool resides in an AWS-hosted SaaS or lakehouse environment, **The Vault** exchanges short-lived Google Cloud OIDC workload tokens via AWS STS federation rather than storing long-lived static IAM keys anywhere in the platform.

A restricted specialist agent publishes a tenant-scoped `A2A` Agent Card at `/.well-known/agent.json` declaring the required `ctx+jwt` audience and entitlement lock before accepting any delegated task:

```json
{
  "name": "regulatory-compliance-agent",
  "url": "https://a2a-specialist-finvault.run.app/a2a/v1/tasks",
  "authentication": {
    "schemes": ["CloudRunOIDC", "CtxJwtES256"],
    "expected_audience": "agent://finvault/regulatory-compliance-agent",
    "verify_with": "cloud-kms-public-key-only"
  },
  "entitlement_policy": {
    "allowed_tenants": ["finvault"],
    "deny_default_http_status": 403,
    "require_caller_spiffe_mtls": true
  }
}
```

## 2. Compute & Execution: Shared + Private Catalog Agents, Agent Sandboxes & Dynamic Skills

Figure 2 traces how Cymbal combines shared catalog agents, tenant-restricted private agents, and zero-rebuild **Dynamic Runtime Skills** on **Cloud Run** (**The Brain**) and [Agent Sandboxes in Gemini](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox) (**The Hands**):

![Figure 2: Shared and Private Agent A2A Delegation, Dynamic Cloud Storage Skills, and OpenTelemetry Flow](../diagrams/decision-guide-dynamic-skill-delegation-swimlane.svg)

*Figure 2: Sequence swimlane tracing Shared SRE Diagnostic Agent to Private Regulatory Compliance Agent A2A delegation, Agent Registry entitlement checks, SHA-256-pinned Dynamic Runtime Skill hydration from Cloud Storage, shared prefix cache hit, and Zero-PII BigQuery OpenTelemetry attribution.*

- **Zero-Rebuild Dynamic Runtime Skills:** Provider-authored diagnostic `SKILL.md` bundles stay cached inside the immutable prompt prefix, while FinVault's compliance team updates custom playbooks (`gs://cymbal-skills-finvault/v2/skill.yaml`, verified against a pinned `SHA-256` digest) in FinVault's Cloud KMS-encrypted **Cloud Storage** bucket with `0` container image rebuilds.
- **Isolated Skill Execution in The Hands:** Any Python or shell parser bundled in a custom skill executes inside a per-session **gVisor** **Agent Sandbox** with zero standing credentials and blocked metadata endpoints.

```yaml
# gs://cymbal-skills-finvault/v2/skill.yaml (loaded at turn time, 0 image rebuilds)
skill_id: finvault-cross-border-settlement-v2
tenant_scope: finvault
allowed_agents:
  - regulatory-compliance-agent
integrity:
  algorithm: sha256
  pinned_digest: "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"
execution_boundary:
  runtime: agent-sandbox-gvisor
  egress_policy: deny-all-direct
  metadata_access: blocked
```

## 3. Session & Memory Layer: Multi-Agent Scopes in Firestore & Memory Bank

Multi-agent delegation requires careful memory scoping so a specialist sub-agent never contaminates or leaks another agent's recall:

- **Active Session Checkpoints (`Cloud Firestore`):** Parent and sub-agent turn checkpoints persist in CMEK-encrypted **Cloud Firestore** (or managed **sessions in Gemini** / optional AlloyDB) keyed by `{tenant_id}:{user_id}:{session_id}` with AEAD envelope encryption and native TTL cleanup.
- **Agent-Scoped Memory Bank (`Controls 1 to 3B`):** Because **Memory Bank in Gemini** includes `agent_id` inside **Control 1**'s exact-match 4-key scope (`tenant_id`, `lob`, `user_id`, `agent_id`) and **Control 2**'s Cloud IAM CEL condition on `roles/aiplatform.memoryUser` (`aiplatform.googleapis.com/memoryScope`), memories consolidated by FinVault's **Regulatory Compliance Agent** stay partitioned from the **SRE Diagnostic Agent** and from **RetailStream**, while **Controls 3A & 3B** enforce regional VPC-SC residency and dedicated instance graduation.

## 4. Governed Egress, Multi-Cloud Federation, Data Layer & End-to-End Flow

### Multi-Cloud Federation Bridge & Egress Guardrails

Figure 3 illustrates how the **Agent-to-Anywhere Egress Agent Gateway** (**Model Armor**, **Cloud DLP**, **Agent Registry** CEL, and **Memorystore for Redis** bulkheads) governs cross-cloud MCP calls from Google Cloud to external SaaS and lakehouse estates:

![Figure 3: Keyless Multi-Cloud Federation Bridge Between Google Cloud Agent Plane and Enterprise SaaS Targets](../diagrams/saas10-multicloud-a2a-mcp-bridge.svg)

*Figure 3: Multi-cloud federation architecture linking the Google Cloud control and stateless runtime plane via keyless OIDC STS federation and outbound Cloud DLP / Model Armor guardrails to AWS Bedrock AgentCore MCP targets and immutable S3 audit ledgers.*

Across both parent and delegated **A2A** turns, **AI Gateway (Apigee / LiteLLM) -> Model Garden** and [context caching in Gemini](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/context-cache/context-cache-overview) (above the **4,096-token minimum** floor for immutable prefixes on supported Gemini models, delivering **up to a 90% discount on cached input tokens** per Google Cloud documentation) keep shared instructions warm, while every parent and child hop emits a linked **Zero-PII OpenTelemetry** span (`tenant_id`, `agent_id`, `skill_sha256`, `cached_input_tokens`, `prompt_sha256`, `raw_pii_logged = FALSE`) to **BigQuery** for accurate per-tenant token attribution.

The four-engine Google Cloud data-lock pattern remains identical across single-agent and multi-agent turns:

| **Database Engine** | **How Tenant RLS & Multi-Agent RBAC Are Enforced** |
| --- | --- |
| **AlloyDB for PostgreSQL & Cloud SQL** | Transaction-scoped session claims bind `tenant_id`, `user_role`, and `agent_id` under forced row-level security (`PERMISSIVE` base policy paired with `AS RESTRICTIVE` tenant/agent guards) so compliance tables remain inaccessible to diagnostic-only agents. |
| **Spanner** | **Fine-Grained Access Control (FGAC)** roles and definer-rights views scope table and column visibility to both verified tenant keys and delegated `agent_id` claims. |
| **Cloud Firestore** | Composite per-tenant and per-agent document paths enforce fine-grained read/write RBAC across active session checkpoints and routing tables. |
| **BigQuery** | **Row-Level Access Policies** and policy tags isolate analytical queries per tenant and role while storing Zero-PII OpenTelemetry token attribution spans. |

### Putting It All Together: End-to-End Multi-Agent & Multi-Cloud Request Trace

1. **Sign In & Verify Catalog Entitlements:** Priya signs in via FinVault's Okta SSO (`Customer BYO IdP Federation` invoked by `API Ingress Gateway`), receives a short-lived, configurable DPoP token, and enters the **API Ingress Gateway**, which signs `ctx+jwt` and verifies FinVault's entitlement to both catalog agents.
2. **Run Primary Diagnostic Turn & Sandbox Parser:** The **SRE Diagnostic Agent** (**The Brain**) hydrates Priya's **Cloud Firestore** session and **Memory Bank** scope and runs log diagnostics inside a zero-credential **Agent Sandbox** (**The Hands**).
3. **Delegate Over `A2A` Without Privilege Escalation:** Identifying a settlement compliance impact, the **SRE Diagnostic Agent** invokes FinVault's **Regulatory Compliance Agent** (`/.well-known/agent.json`), forwarding the signed context envelope for independent Cloud KMS public-key verification.
4. **Hydrate Dynamic Cloud Storage Skills & Broker Cross-Cloud Tokens:** The **Regulatory Compliance Agent** loads FinVault's `SHA-256`-pinned regulatory skill from **Cloud Storage** and exchanges its SPIFFE-verified `ctx+jwt` at **The Vault** for FinVault's `2LO` STS token, keyless cross-cloud OIDC credentials, and Priya's `3LO` Jira handle.
5. **Enforce Outbound Model Armor, Cloud DLP & Quota Bulkheads:** Every **AI Gateway -> Model Garden** call and multi-cloud MCP call crosses the **Agent-to-Anywhere Egress Agent Gateway** (**Memorystore for Redis** bulkheads, **Model Armor** prompt/log injection screening, and **Cloud DLP** PII redaction).
6. **Commit Scoped Memory & Zero-PII OpenTelemetry Spans:** **AlloyDB** / **BigQuery** enforce tenant and agent RBAC, **Memory Bank** consolidates takeaways strictly inside each agent's IAM CEL-locked scope, and linked Zero-PII OpenTelemetry spans stream to **BigQuery**.

<!-- GENUINE_3P_BEFORE_AFTER_START -->

### Verified Live Before-vs-After Cloud Console & Commercial SaaS Proofs

> [!IMPORTANT]
> **Three Live Before-to-After Proof Pairs (ThoughtSpot Cloud BI, Cloud Run `A2A`/MCP Federation Hub, and Atlassian Jira Cloud `3LO`):** All `6` live `2880x1620` Retina captures below verify Google Cloud Console and commercial SaaS governance side by side, paired with protocol-level AWS Bedrock AgentCore MCP and S3 audit ledger flows across all 10 SaaS targets in the [Verification Atlas](saas-10-visual-verification-and-redteam-atlas.md) and [Part 4 Internal Implementation Guide](../docs/internal-guides/decision-guide-agentic-triad-internal-guide.md).

#### Before: Unfiltered Multi-Region ThoughtSpot Cloud Executive Liveboard (`DG-BA-01`)
**Provider:** ThoughtSpot Cloud (`team2.thoughtspot.cloud`) · **[Open Live Console ↗](https://team2.thoughtspot.cloud/)**

![Part 4 BEFORE: Unfiltered ThoughtSpot Cloud Executive Liveboard on team2.thoughtspot.cloud exposing global sales KPIs with all 6 dimension filters unselected.](../screenshots/verified-cloud-console/saas_01_thoughtspot_liveboard.png)
*Before (`DG-BA-01`): Unconstrained multi-region ThoughtSpot Cloud Liveboard with all 6 dimension filters (`Store Region`, `Store State`, `Category`, `Department`, `Brand`, `Store Name`) left unselected.*

#### After: Governed Single-Domain ThoughtSpot Saved Answer (`DG-BA-01`)
**Provider:** ThoughtSpot Cloud (`team2.thoughtspot.cloud`) · **Scope:** Single authorized domain dataset & `Received Date = last 3 months` · **[Open Live Console ↗](https://team2.thoughtspot.cloud/)**

![Part 4 AFTER: Governed ThoughtSpot Cloud Saved Answer on team2.thoughtspot.cloud pinned to a single authorized domain dataset and 3-month window.](../screenshots/verified-cloud-console/saas_02_thoughtspot_saved_answer.png)
*After (`DG-BA-01`): Governed ThoughtSpot Saved Answer bound to a single authorized domain dataset and 3-month time window.*

#### Before: Manual Point-to-Point Connector Credential Setup (`DG-BA-02`)
**Provider:** Google Cloud Console (`Integration Connectors`, `cymbal-ge-hub-2026`) · **[Open Live Integration Connectors ↗](https://console.cloud.google.com/connectors/connections?project=cymbal-ge-hub-2026)**

![Part 4 BEFORE: Live Google Cloud Integration Connectors Create Connection wizard requiring point-to-point manual connection and static authentication setup in cymbal-ge-hub-2026.](../screenshots/verified-cloud-console/decision_guide_before_connectors_baseline.png)
*Before (`DG-BA-02`): Point-to-point connector setup requiring static per-endpoint credential management without centralized A2A or OBO token brokerage.*

#### After: Unified Authenticated Cloud Run A2A & MCP OBO Federation Hub (`DG-BA-02`)
**Provider:** Google Cloud Console (`Cloud Run Services`, `cymbal-ge-hub-2026`) · **[Open Live Cloud Run Services ↗](https://console.cloud.google.com/run/services?project=cymbal-ge-hub-2026)**

![Part 4 AFTER: Live Google Cloud Run Services table in cymbal-ge-hub-2026 showing a2a-gateway, a2a-ge-orchestrator, cymbal-multi-tenant-patterns, and mcp-oauth21-obo-gateway all running with Require authentication.](../screenshots/verified-cloud-console/decision_guide_after_a2a_gateway_federation.png)
*After (`DG-BA-02`): Authenticated Cloud Run Gen2 services (`a2a-gateway`, `a2a-ge-orchestrator`, `cymbal-multi-tenant-patterns`, `mcp-oauth21-obo-gateway`) enforcing `Require authentication` across multi-agent and multi-cloud hops.*

#### Before & After: Atlassian Jira Cloud Unfiltered Board vs. Scoped `3LO` View (`PC-BA-02`)
**Provider:** Atlassian Jira Cloud (`gcp-team-sbiarllr.atlassian.net`) · **[Open Live Jira Board ↗](https://gcp-team-sbiarllr.atlassian.net/jira/software/projects/SCRUM/boards/1)**

![Part 4 Cross-Pattern Proof (PC-BA-02 BEFORE): Unfiltered live Atlassian Jira Cloud Scrum board on gcp-team-sbiarllr.atlassian.net exposing 6 mixed tickets.](../screenshots/verified-cloud-console/saas_06_atlassian_jira_confluence.png)
*Before (`PC-BA-02`): Unfiltered Jira Cloud Scrum board exposing all 6 mixed cross-domain issues simultaneously.*

![Part 4 Cross-Pattern Proof (PC-BA-02 AFTER): Live 3LO-scoped Atlassian Jira Cloud Scrum board on gcp-team-sbiarllr.atlassian.net isolating SCRUM-5 and SCRUM-6.](../screenshots/verified-cloud-console/pattern_c_after_jira_3lo_scoped_issue.png)
*After (`PC-BA-02`): Scoped `3LO` board view isolating `SCRUM-5` and `SCRUM-6` alongside server-side `3LO` OAuth enforcement.*

<!-- GENUINE_3P_BEFORE_AFTER_END -->

## 5. Key Takeaways, Series Summary & Conclusion

Across all four parts of this series, one architectural principle holds everything together: **move every multi-tenant isolation boundary outside the model**. By separating **Policy Gateways**, **The Brain**, **The Hands**, and **The Vault** around a Cloud KMS-signed `Tenant ∩ User ∩ Agent` context token, SaaS teams ship one unified agent codebase across every enterprise tier under a **shared responsibility model** (where Google Cloud secures the underlying managed services, sandboxes, and Private Service Connect transport, while the SaaS provider and enterprise customers govern corporate IdPs, `BYO-OAuth` app credentials, Cloud KMS / HSM key lifecycles, `A2A` catalog entitlements, IAM/RLS policies, and compliance sign-offs):

| **Packaging Pattern** | **Primary Fit** | **Infrastructure & Data Boundary** |
| --- | --- | --- |
| **Pattern A: Governed Pool** ([Part 1](pattern-a-pooled.md)) | Default for Standard & Enterprise SaaS tiers | Shared compute pool + ephemeral gVisor sandboxes, shared platform Cloud KMS key + per-tenant AEAD envelope encryption (DEK), per-tenant IAM, and PostgreSQL `PERMISSIVE` + `AS RESTRICTIVE` row-level security |
| **Pattern B: Dedicated Silo** ([Part 2](pattern-b-sovereign-silo.md)) | Strict regulatory isolation mandates | Dedicated Google Cloud project, VPC Service Controls perimeter, IAM Principal Access Boundary, dedicated CMEK & sub-60s Cloud HSM kill-switch, and intra-tenant `PERMISSIVE` + `AS RESTRICTIVE` row-level security |
| **Pattern C: Hybrid Bridge** ([Part 3](pattern-c-hybrid-psc.md)) | Customers keeping data in their own or dedicated spoke VPC (`C1` layer-decoupled hub compute + data/MCP spokes / `C2` tier-based dynamic routing to dedicated spoke compute) | Shared compute pool + unidirectional `/28` Private Service Connect spokes to dedicated CMEK databases and MCP servers, optional `GSU` Provisioned Throughput isolation, `BYO-OAuth`, and zero-downtime live tier promotion |

### What Comes Next Beyond This Core Series

Building on this four-part synchronous architecture foundation, three companion topics extend the platform for large-scale autonomous fleets:

- **Zero-Touch Enterprise Onboarding & Permission-Aware Semantic Indexing:** Automated tenant Terraform provisioning and continuous ACL-preserving document ingestion.
- **Long-Running Asynchronous Agent Workflows:** Durable background task queues, alert-triggered workload delegation, checkpoint recovery, and human-in-the-loop approval sagas.
- **Multi-Region Capacity Governance & Token Attribution:** Cross-region **AI Gateway -> Model Garden** routing resilience and automated per-tenant OpenTelemetry chargeback pipelines.

### Conclusion: Deploy and Test the Multi-Agent Catalog Architecture

Explore the public multi-tenant reference repository at [GoogleCloudPlatform/generative-ai](https://github.com/GoogleCloudPlatform/generative-ai), or (for internal reviewers with access to the companion private repository `cloud-ai-fde/ge-blogs`) deploy three least-privilege authenticated **Cloud Run** services (`a2a-orchestrator` -> `a2a-specialist` publishing `/.well-known/agent.json` -> `mcp-tool-gateway`) and a Zero-PII **BigQuery** OpenTelemetry ledger in your own Google Cloud project with zero code edits ([examples/decision-guide-agentic-triad/README.md](../examples/decision-guide-agentic-triad/README.md) · [Open in Cloud Shell](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/cloud-ai-fde/ge-blogs&cloudshell_working_dir=examples/decision-guide-agentic-triad)):

```bash
# Public reference samples: https://github.com/GoogleCloudPlatform/generative-ai
# Companion internal FDE starter (requires repo access):
git clone https://github.com/cloud-ai-fde/ge-blogs.git
cd ge-blogs/examples/decision-guide-agentic-triad
./deploy.sh    # Provisions 3 authenticated Cloud Run A2A + MCP OBO services and Zero-PII BigQuery OTel table
./verify.sh    # Verifies live A2A Agent Card discovery, authorized OBO execution (200), cross-tenant block (403), and Zero-PII ledger
./destroy.sh   # Tears down all billable resources cleanly
```

![Part 4 Runnable Deployment Proof: Live BigQuery Zero-PII telemetry ledger table cymbal_triad_finops_2590db.otel_finops_chargeback showing prompt_sha256, token counters, and http_status schema.](../screenshots/verified-cloud-console/exec_decision_guide_bigquery_finops_ledger.png)
*Part 4 Runnable Deployment Proof: Live BigQuery `otel_finops_chargeback` schema after running `examples/decision-guide-agentic-triad`, capturing `prompt_sha256`, cached vs. dynamic token counts, and MCP OBO outcomes with zero raw PII.*

## References

- [Google Cloud Architecture Center: Multi-tenant agentic AI system](https://docs.cloud.google.com/architecture/multi-tenant-agentic-ai-system)
- [Workload Identity Federation with AWS & Other Clouds](https://cloud.google.com/iam/docs/workload-identity-federation-with-other-clouds)
- [Agent Sandboxes in Gemini Documentation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox)
- [Context Caching in Gemini Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/context-cache/context-cache-overview)
- [Cloud Data Loss Prevention (Sensitive Data Protection) Overview](https://docs.cloud.google.com/sensitive-data-protection/docs/sensitive-data-protection-overview)
- [Google Cloud OpenTelemetry Instrumentation Overview](https://cloud.google.com/stackdriver/docs/instrumentation/overview)

## What's next

- **Companion Presentations & Editable Diagrams:**
  - [Open Part 4 (12-Slide Unified Master Deck) in Google Slides ↗](https://docs.google.com/presentation/d/1zg6g3ZuASSc68bw04ec9UOPFCBuRkpGq9l6x3A7gy8A/edit) · [Download `.pptx`](../slides/decision-guide-agentic-triad-12slide-master-deck.pptx)
  - [Figure 1 Pattern Selector (`.drawio`)](../diagrams/decision-guide-pattern-selector.drawio) · [Figure 1B A2A Topology (`.drawio`)](../diagrams/decision-guide-a2a-v7-topology.drawio) · [Figure 1C Quick-Reference Matrix (`.drawio`)](../diagrams/decision-guide-quick-ref-matrix-v7-topology.drawio) · [Figure 2 A2A & Dynamic Skills Swimlane (`.drawio`)](../diagrams/decision-guide-dynamic-skill-delegation-swimlane.drawio) · [Figure 3 Multi-Cloud Federation Bridge (`.drawio`)](../diagrams/saas10-multicloud-a2a-mcp-bridge.drawio)
- **Implementation Guide, Multi-Agent Codebase & Multi-Tab Google Doc:**
  - [Part 4 Internal Architecture & Implementation Guide (`Tab 2`)](../docs/internal-guides/decision-guide-agentic-triad-internal-guide.md) · [Terminology Bible (`Tab 3`)](../docs/internal-guides/terminology-bible.md)
  - [Shared Diagnostic Agent (`shared_diagnostic_agent.py`)](../core-cymbal-agent/agents/shared_diagnostic_agent.py) · [FinVault Private Compliance Agent (`finvault_agent_alpha.py`)](../core-cymbal-agent/agents/finvault_agent_alpha.py) · [2LO/3LO MCP Hub (`cymbal_mcp_hub.py`)](../core-cymbal-agent/mcp_servers/cymbal_mcp_hub.py)
  - [Open Part 4 Multi-Tab Google Doc ↗](https://docs.google.com/document/d/1ate8K63qHrYP6OUQ7qO0H6Quq8S5g3TnLbDhbaAZ_SU/edit?resourcekey=0-XWkODR5elYC9-fuGO6aBaQ) · [Download Clean Customer `.docx`](../docs/word/decision-guide-agentic-triad.docx)
- **Complete 4-Part Series Navigation:**
  - [Part 1: Pattern A Pooled Architecture](pattern-a-pooled.md) · [Part 2: Pattern B Dedicated Silo](pattern-b-sovereign-silo.md) · [Part 3: Pattern C Hybrid Bridge](pattern-c-hybrid-psc.md) · [Part 4: Topology Decision Guide & Multi-Agent Catalog](decision-guide-agentic-triad.md) · [Multi-Cloud Visual Verification Atlas](saas-10-visual-verification-and-redteam-atlas.md)

*Disclaimer: Cymbal CloudOps, FinVault Bank, and RetailStream are fictional examples. This guide and its companion sample are for informational purposes only, are not an officially supported Google product, and do not constitute legal or compliance advice.*

<!-- E2E_FLOW_START -->
<!-- Canonical Step-by-Step Logical & Technical E2E Flows served dynamically from diagrams/diagram_e2e_flows.json via toggleInlineFigureFlow(diagId) -->
<!-- E2E_FLOW_END -->
