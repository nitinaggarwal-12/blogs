---
title: "Building Multi-Tenant AI Agents on Google Cloud, Part 4: The Hybrid Bridge Architecture"
subtitle: "How SaaS providers pair a shared agent control and compute plane with Private Service Connect enterprise spokes and zero-downtime live tier upgrades."
series: "Part 4 of 5: Building Multi-Tenant Agentic AI Systems on Google Cloud"
workstream: "Part 4: Pattern C (Hybrid Bridge & Live Tier Promotion)"
authors: "Google Cloud Forward Deployed Engineering & AI Architecture Team"
target_audience: "Enterprise SaaS Architects, Cloud Networking & Security Engineers, and Platform SRE Leads"
reading_time: "13 min read"
tags: ["Gemini", "Pattern C Hybrid", "Private Service Connect", "Zero-Downtime Migration", "ADK", "Agent Sandboxes", "Memory Bank", "Auth Manager", "AlloyDB", "Cloud Architecture Center"]
canonical_architecture: "https://docs.cloud.google.com/architecture/multi-tenant-agentic-ai-system"
diagrams: ["ws4-pattern-c-hybrid", "ws4-c4-l3-live-tier-promotion-swimlane"]
editable_slides: "slides/ws4-12slide-visual-deck.pptx"
status: "PUBLISH_READY"
---

# Building Multi-Tenant AI Agents on Google Cloud, Part 4: The Hybrid Bridge Architecture

*How SaaS providers pair a shared agent control and compute plane with Private Service Connect enterprise spokes and zero-downtime live tier upgrades.*

**Series:** Part 4 — Building Multi-Tenant Agentic AI Systems on Google Cloud

**Contributors:** Google Cloud Forward Deployed Engineering & AI Architecture Team

In [Part 2](ws2-pattern-a-pooled-architecture.md) and [Part 3](ws3-pattern-b-sovereign-silos.md), we examined the two ends of the multi-tenant spectrum: **Pattern A (The Governed Pool)** for shared infrastructure density and **Pattern B (Dedicated Silo)** for full single-tenant project isolation. In practice, most growing B2B SaaS portfolios span both worlds: the majority of customers thrive on **Pattern A**, while a growing cohort of mid-market and enterprise accounts require dedicated Customer-Managed Encryption Key (`CMEK`) databases, regional data residency, or private Model Context Protocol (`MCP`) servers inside their own or dedicated spoke VPCs without standing up an entire single-tenant compute cluster per customer.

This post goes deep on **Pattern C (Hybrid Bridge)** and solves one of B2B SaaS's hardest day-two challenges: **zero-downtime live tier promotion**. You will learn how to keep **Policy Gateways**, **The Brain**, **The Hands**, and **The Vault** inside one shared Hub while routing Enterprise data and tool traffic over unidirectional **Private Service Connect (`PSC`)** spokes, and how to promote a live pooled customer to an Enterprise PSC Spoke with `0 ms` downtime and `0` dropped active sessions. Every hop enforces our core invariant outside the model so **Tenant A's users can never read Tenant B's data, User B can never retrieve Coworker A's private sessions or OAuth grants, and Agent A can never invoke Agent B's restricted tools.**

## Use Case

On **Cymbal CloudOps**, **FinVault Bank** (`finvault`, Enterprise tier) already operates with a dedicated **Private Service Connect** spoke (`cymbal-finvault-spoke-prod`) where on-call SRE **Priya** (`priya@finvault.example.com`) runs both the **SRE Diagnostic Agent** and **Regulatory Compliance Agent** against FinVault's dedicated CMEK database and private Jira MCP workflows. Meanwhile, **RetailStream** (`retailstream`) started as a Standard-tier customer inside the shared **Pattern A** pool.

Mid-quarter, **RetailStream** signs an Enterprise data-residency and CMEK addendum requiring its operational telemetry, long-term memory, and incident escalation tools to move into a dedicated PSC Spoke (`cymbal-retailstream-spoke-prod`), without scheduling a weekend maintenance outage while RetailStream's SREs are actively running live diagnostic sessions. Cymbal must route FinVault and Standard tenants concurrently without cross-spoke dialing (`HTTP 403` on any spoke impersonation attempt) and promote RetailStream live from Shared Pool to Enterprise PSC Spoke with zero dropped turns.

*Scope note:* Enterprise agents can also be triggered asynchronously by alerts, chat integrations, or background schedules under a delegated workload identity model (covered in an upcoming installment on long-running asynchronous workflows); this guide focuses on interactive, user-initiated turns and live tier promotion.

## Disaggregated Brain

Pattern C demonstrates why the **Disaggregated Brain** pays off operationally: because reasoning, code sandboxing, and credential brokerage are stateless and decoupled from storage hostnames, the shared Hub stays unchanged while only the outbound data boundary switches per tenant:

- **Policy Gateways (Shared Hub Ingress Gateway & Spoke-Aware Egress Agent Gateway):** Authenticate all Standard and Enterprise callers uniformly at ingress, then route outbound data and MCP calls either to the shared pool or over unidirectional `/28` **Private Service Connect** consumer endpoints based strictly on signed context-token claims.
- **The Brain (Shared Hub Stateless Turn Orchestrator):** Stateless **Cloud Run** orchestrators (**ADK**, **LangGraph**, or **BYO**) serve both pooled and hybrid tenants at high concurrency with zero stored session state.
- **The Hands (Shared Hub Per-Session Sandboxes):** Ephemeral per-session **Agent Sandboxes in Gemini** (or **GKE gVisor** warm pools) execute untrusted parsers out-of-process and discard state on session close so spoke data fetched during Turn 1 never lingers in shared worker memory for Turn 2.
- **The Vault (Shared Hub Auth Manager & Credential Broker):** Mints tenant- and spoke-scoped `2LO` STS tokens and checks out user-partitioned `3LO` SaaS tokens seamlessly before, during, and after tier promotion.

### System Architecture & Core Subsystems (Cymbal on Google Cloud)

Figure 1 maps the **six core subsystems** across the shared Hub Control and Compute planes and the dual Data Plane (Shared Pool for Standard accounts alongside isolated `/28` PSC Enterprise Spokes):

![Figure 1: Pattern C Governed Hub-and-Spoke Hybrid Agent Platform Architecture](../diagrams/ws4-pattern-c-hybrid.svg)

*Figure 1: Governed Hub-and-Spoke architecture keeping Identity Platform and WIF, Ingress and Egress Gateways, stateless Cloud Run orchestrators, Agent Sandboxes, and Auth Manager inside one shared Hub while routing Enterprise tenants over unidirectional Private Service Connect spokes to dedicated CMEK databases and MCP servers.*

- **Cross-Cutting Hub & Spoke Security Fabric:** **Identity Platform + WIF**, **Application / API Ingress Gateway**, **Agent-to-Anywhere Egress Agent Gateway**, **The Vault**, **Model Armor**, **Cloud DLP**, and unidirectional **Private Service Connect** enforce zero-trust isolation without VPC peering sprawl.
- **1. Service & Ingress Layer:** Shared **Cloud Armor**, **IAP / Apigee**, and **Cloud KMS** `ctx+jwt` signing authenticate Priya (`finvault`) and RetailStream SREs at a single front door (Section 1).
- **2. Agent Registry & Dynamic Tier Router:** Resolves catalog entitlements and consults an atomic **Cloud Firestore** routing descriptor (`pool://` vs. `psc://`) keyed strictly by verified `tenant_id` (Sections 1 and 4).
- **3. Compute Subsystem:** Shared stateless **Brain** orchestrators and per-session **Agent Sandboxes** (**The Hands**) execute turns with post-turn memory reclamation (Section 2).
- **4. Session & Memory Subsystem:** **Cloud Firestore** checkpoints active turns while **Memory Bank in Gemini** graduates upgraded tenants from pooled scopes to dedicated regional CMEK instances (**Control 3B**, Section 3).
- **5. Model Inference Subsystem:** **Governed Gemini Model Routing** (binding regional Gemini endpoints whenever `spoke_cmek_required` is enabled) and shared immutable prefix caching (Section 4).
- **6. Data & SaaS Integration Subsystem:** Pooled row-level security for Standard tenants paired with dedicated `/28` PSC producer `ServiceAttachment` spokes for Enterprise CMEK **AlloyDB**, **Spanner**, **BigQuery**, and private **Jira/ServiceNow** MCP servers (Section 4).

## 1. Identity, Authorization & Credential Brokerage (Ingress Gateway & The Vault)

In Pattern C, every tenant enters through the same **Identity Platform + WIF** (`1:1` issuer lock) and **Application / API Ingress Gateway** as Pattern A, receiving a **short-lived, configurable** DPoP token and a Cloud KMS-signed `ctx+jwt` token.

### Preventing Cross-Spoke Impersonation with the Three-Layer Lock (`Tenant ∩ User ∩ Agent`)

Because Enterprise spokes expose private internal PSC endpoints (`10.10.0.50:443`) inside the Hub consumer VPC, network reachability alone is never sufficient: a confused or prompt-injected Standard-tier turn must never dial FinVault's PSC endpoint. **The Vault (Auth Manager & Out-of-Process Credential Broker)** and the Hub Tier Router enforce two linked checks outside the model:

- **Signed Route Binding:** The router looks up the target endpoint (`pool://` vs. `psc://projects/cymbal-finvault-silo-prod/serviceAttachments/...`) exclusively from the verified `tenant_id` inside `ctx+jwt`, rejecting any mismatched spoke request fail-closed (`HTTP 403 HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED`).
- **Continuity of `2LO` & `3LO` Grants Across Promotion:** Because Priya's and RetailStream's `3LO` OAuth handles (`Jira`, `ServiceNow`) are partitioned in **The Vault** by `(tenant_id, user_id, required_scope)` rather than physical database IP, promoting a tenant from Pool to PSC Spoke requires zero user re-authentication or OAuth re-consent.

## 2. Compute & Execution: Stateless Hub Orchestrator, Agent Sandboxes & Dynamic Skills

Keeping **The Brain** (stateless **Cloud Run** orchestrator across **ADK**, **LangGraph**, or **BYO**) and **The Hands** ([Agent Sandboxes in Gemini](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox)) inside the shared Hub avoids duplicating idle compute clusters across dozens of mid-market enterprise accounts:

- **One-Turn Memory Reclamation Protects Spoke Data:** Stateless Copy-on-Write worker reclamation and per-session **gVisor** **Agent Sandboxes** ensure that telemetry fetched from FinVault's dedicated PSC spoke during Priya's turn is never left in shared container RAM for a subsequent RetailStream turn.
- **Spoke-Scoped Dynamic Runtime Skills:** While baseline `SKILL.md` playbooks remain warm in the shared prompt prefix, Enterprise custom skills load per turn from each tenant's dedicated spoke CMEK **Cloud Storage** bucket using its brokered `2LO` identity.

## 3. Session & Memory Layer: Firestore Checkpoints, Memory Bank Graduation & Live State Sync

Active sessions persist in CMEK-encrypted **Cloud Firestore** (`{tenant_id}:{user_id}:{session_id}`), while **Memory Bank in Gemini** enforces **Control 1** (exact-match `tenant_id`, `lob`, `user_id`, `agent_id` scopes and isolated consolidation) and **Control 2** (`roles/aiplatform.memoryUser` + `aiplatform.googleapis.com/memoryScope` IAM CEL).

### Control 3A & 3B in Action: Graduating Pooled Memory to a Dedicated Spoke Instance

When **RetailStream** upgrades from Standard Pool to Enterprise Hybrid, **Control 3A** pins its extraction and storage endpoints to its contracted region (`us-central1` or `europe-west1`), and **Control 3B** graduates RetailStream from the pooled **Memory Bank** to a dedicated regional CMEK **Memory Bank** instance by updating its tenant routing metadata in **Agent Registry** with zero changes to agent application code.

## 4. Governed Egress, Private Service Connect, Data Layer & Zero-Downtime Promotion

### Why Unidirectional `/28` Private Service Connect Beats VPC Peering

Traditional VPC Network Peering hits operational walls quickly in multi-tenant B2B SaaS: it caps peered networks per VPC and fails whenever two enterprise customers use overlapping internal RFC 1918 address spaces (such as `10.40.0.0/20`). Pattern C replaces VPC Peering with **Private Service Connect (`PSC`)** paired with **Agent-to-Anywhere Egress Agent Gateway** screening (**Model Armor**, **Cloud DLP**, and **Memorystore for Redis** bulkheads) and **context caching in Gemini** (**4,096-token minimum** immutable prefixes for **up to a 90% discount on cached input tokens**):

- **Zero CIDR Collisions Across 100+ Enterprise Spokes:** Every spoke VPC can use the exact same internal subnet range (`10.40.0.0/20`) behind a producer `ServiceAttachment` backed by a `/28` PSC NAT subnet (paired with connection pooling and regional consumer VPC sharding as spoke counts grow).
- **Strictly Unidirectional Zero-Trust Initiation:** Connections initiate solely outbound from the Hub's PSC consumer endpoint into the target `ServiceAttachment`; a spoke network can never initiate reverse connections into the Hub or laterally into another customer's spoke.

Whether a tenant currently routes to `pool://` or `psc://`, the exact same 4-engine data-lock contract applies:

| **Database Engine** | **How Pooled RLS & Dedicated PSC Spoke Isolation Are Enforced** |
| --- | --- |
| **AlloyDB for PostgreSQL & Cloud SQL** | Pooled Standard tier uses transaction-scoped session claims under forced row-level security; graduated Enterprise spokes run dedicated CMEK clusters behind PSC `ServiceAttachment` endpoints with identical role/agent RBAC. |
| **Spanner** | Pooled multi-tenant tables use **FGAC** and definer-rights views; Enterprise spokes route to dedicated regional CMEK instances or isolated databases without SQL rewrites. |
| **Cloud Firestore** | Atomic Compare-And-Swap (`CAS`) transactions govern `route_epoch` cutover pointers alongside CMEK-encrypted per-tenant session collections. |
| **BigQuery** | Pooled datasets enforce **Row-Level Access Policies** and policy tags; Enterprise spokes bind dedicated regional CMEK datasets for sovereign analytics and Zero-PII OpenTelemetry attribution. |

<!-- GENUINE_3P_BEFORE_AFTER_START -->

### Verified Live Before-vs-After Cloud Console & Commercial SaaS Proofs

> [!IMPORTANT]
> **Two Live Before-to-After Proof Pairs (`WS4-BA-01` Atlassian Jira Cloud `3LO` Scoping & `WS4-BA-02` Shared Hub VPC to Dedicated FinVault PSC Spoke VPC):** All `4` live `2880x1620` Retina captures below are part of our series-wide `19/19` verified capture catalog (see the [Verification Atlas](saas-10-visual-verification-and-redteam-atlas.md) and [Part 4 Internal Implementation Guide](../docs/internal-guides/part4-hybrid-internal-guide.md) for all `19/19` captures and 10-SaaS protocol-level AWS Bedrock AgentCore MCP / S3 audit ledgers).

#### WS4-BA-01 (BEFORE): Unfiltered Atlassian Jira Cloud Board Exposing Mixed Cross-Domain Issues
**Provider:** Atlassian Jira Cloud (`gcp-team-sbiarllr.atlassian.net`) · **[Open Live Jira Board ↗](https://gcp-team-sbiarllr.atlassian.net/jira/software/projects/SCRUM/boards/1)**

![WS4 BEFORE: Unfiltered live Atlassian Jira Cloud Scrum board on gcp-team-sbiarllr.atlassian.net exposing all 6 mixed tickets SCRUM-5 through SCRUM-10 across 4 columns.](../screenshots/verified-cloud-console/saas_06_atlassian_jira_confluence.png)
*WS4-BA-01 BEFORE: Without per-user `3LO` OAuth and scope filtering, all 6 mixed issues (`SCRUM-5` through `SCRUM-10`) appear simultaneously across all 4 board columns.*

#### WS4-BA-01 (AFTER): Scoped `'3LO'` Jira Board View Isolating Authorized OAuth Issues
**Provider:** Atlassian Jira Cloud (`gcp-team-sbiarllr.atlassian.net`) · **Filter:** `textfields ~ "3LO*"` (`SCRUM-5` and `SCRUM-6`) · **[Open Live Jira Board ↗](https://gcp-team-sbiarllr.atlassian.net/jira/software/projects/SCRUM/boards/1)**

![WS4 AFTER: Live Atlassian Jira Cloud board on gcp-team-sbiarllr.atlassian.net after applying 3LO scope filtering, showing strictly SCRUM-5 and SCRUM-6 while To Do, In Review, and Done show 0 issues.](../screenshots/verified-cloud-console/ws4_after_jira_3lo_scoped_issue.png)
*WS4-BA-01 AFTER: Scoped `'3LO'` filtering isolates `SCRUM-5` and `SCRUM-6` (`In Progress 2`, `0` issues in other columns), paired with server-side `3LO` OAuth and cross-spoke `HTTP 403` enforcement at the egress gateway.*

#### WS4-BA-02 (BEFORE): Shared Commercial Hub VPC & `/28` PSC NAT Subnet (`cymbal-ge-hub-2026`)
**Provider:** Google Cloud Console (`VPC Network`, `cymbal-pattern-c-hub-vpc`) · **[Open Live Hub VPC Subnets ↗](https://console.cloud.google.com/networking/networks/details/cymbal-pattern-c-hub-vpc?project=cymbal-ge-hub-2026)**

![WS4 BEFORE: Live Google Cloud VPC Subnets tab for cymbal-pattern-c-hub-vpc in cymbal-ge-hub-2026 showing cymbal-hub-app-us-west1 10.240.0.0/24 and cymbal-psc-nat-us-west1 10.240.10.0/28.](../screenshots/verified-cloud-console/ws4_before_shared_hub_vpc.png)
*WS4-BA-02 BEFORE: Standard accounts start in the shared Hub VPC (`cymbal-hub-app-us-west1` `10.240.0.0/24` + `/28` PSC NAT subnet `10.240.10.0/28`).*

#### WS4-BA-02 (AFTER): Dedicated FinVault PSC Spoke VPC (`cymbal-ge-silo-2026`)
**Provider:** Google Cloud Console (`VPC Network`, `cymbal-pattern-c-finvault-spoke-vpc`) · **[Open Live Spoke VPC Subnets ↗](https://console.cloud.google.com/networking/networks/details/cymbal-pattern-c-finvault-spoke-vpc?project=cymbal-ge-silo-2026)**

![WS4 AFTER: Live Google Cloud VPC Subnets tab for cymbal-pattern-c-finvault-spoke-vpc in sovereign project cymbal-ge-silo-2026 showing isolated subnet cymbal-finvault-spoke-us-west1 10.140.0.0/24.](../screenshots/verified-cloud-console/ws4_after_dedicated_finvault_spoke_vpc.png)
*WS4-BA-02 AFTER: Enterprise accounts route over unidirectional `/28` Private Service Connect into their isolated Spoke VPC (`10.140.0.0/24` in separate project `cymbal-ge-silo-2026`) with zero VPC peering.*

<!-- GENUINE_3P_BEFORE_AFTER_END -->

### Putting It All Together: Zero-Downtime Live Tier Promotion Trace (`execute_zero_downtime_tier_upgrade`)

Figure 2 traces how **RetailStream** promotes live from Shared Pool to a dedicated `/28` PSC Spoke across six deterministic steps with `0 ms` cutover downtime and `0` dropped sessions:

![Figure 2: Pattern C Private Service Connect and Zero-Downtime Live Tier Promotion Sequence](../diagrams/ws4-c4-l3-live-tier-promotion-swimlane.svg)

*Figure 2: Sequence swimlane tracing RetailStream's live promotion from Pattern A Shared Pool to an Enterprise Private Service Connect Spoke across `SHADOW_SYNC` dual-writes, CMEK backfill and `SHA-256` parity verification, `0 ms` atomic Cloud Firestore Compare-And-Swap pointer flip, and 30-second epoch drain.*

1. **Authenticate & Serve Baseline Pooled Traffic:** RetailStream SREs sign in via Microsoft Entra ID (`Identity Platform + WIF`), verify `ctx+jwt`, and run turns against `pool://` while Terraform stamps `cymbal-retailstream-spoke-prod` and its `/28` PSC `ServiceAttachment`.
2. **Enable `SHADOW_SYNC` Dual-Writes (`route_epoch = N`):** Calling `execute_zero_downtime_tier_upgrade` switches RetailStream's routing state to `SHADOW_SYNC`: active reads continue from Shared Pool with zero latency pause while new session and memory writes dual-commit to both Pool and Spoke.
3. **Backfill Historical State & Re-Encrypt Under Spoke CMEK:** The migration coordinator streams historical rows and embeddings over PSC into the spoke database, wrapping every record under RetailStream's dedicated **Cloud KMS CMEK** key.
4. **Verify `100%` `SHA-256` Parity Gate:** Before permitting cutover, the coordinator compares `SHA-256` digests across row counts, primary keys, and vector checksums between Pool and Spoke, aborting fail-closed on any drift.
5. **Execute `0 ms` Atomic Firestore Compare-And-Swap (`route_epoch = N + 1`):** Once parity reaches `100%`, a single **Cloud Firestore** CAS transaction flips RetailStream's target pointer from `pool://` to `psc://.../retailstream-agent-spoke-psc` and promotes its tier limits (`8,000` output token cap, regional CMEK Gemini routing).
6. **Drain In-Flight `epoch N` Turns (`30s`) & Clean Up Pool:** In-flight `epoch N` turns finish cleanly (`0` dropped sessions) before historical pooled rows are asynchronously tombstoned and unlinked.

## 5. Key Takeaways, Upcoming Posts & Conclusion

**Pattern C (Hybrid Bridge)** gives B2B SaaS providers a smooth middle path between shared pooling and full project-per-tenant silos. Sharing **Policy Gateways**, **The Brain**, **The Hands**, and **The Vault** in one Hub while connecting dedicated CMEK databases and private MCP servers over unidirectional **Private Service Connect** spokes lets customers start in **Pattern A** and upgrade live in `0 ms` as compliance needs grow:

| **Packaging Pattern** | **Primary Fit** | **Infrastructure & Data Boundary** |
| --- | --- | --- |
| **Pattern A: Governed Pool** | Default for Standard & Enterprise SaaS tiers | Shared compute pool + ephemeral gVisor sandboxes, per-tenant IAM, Cloud KMS CMEK keys, and database row-level security |
| **Pattern B: Dedicated Silo** | Strict regulatory isolation mandates | Dedicated Google Cloud project, VPC Service Controls perimeter, IAM Principal Access Boundary, agent runtime, and sub-60s Cloud HSM kill-switch |
| **Pattern C: Hybrid Bridge** | Customers keeping data in their own or dedicated spoke VPC | Shared compute pool + unidirectional `/28` Private Service Connect spokes to dedicated CMEK databases and MCP servers with `0 ms` live tier promotion |

### What Comes Next in This Series

- **[Part 5: Topology Decision Guide & Multi-Agent Catalog](ws5-decision-guide-and-agentic-triad.md):** Bringing **Patterns A, B, and C** together into a 2-question compliance decision tree, orchestrating shared and private catalog agents (`A2A`) with **Dynamic Runtime Skills**, and federating cleanly across multi-cloud SaaS estates.

### Conclusion: Deploy and Test the Hybrid Bridge Architecture

Deploy two isolated VPCs, a real Regional Internal Application Load Balancer + `/28` **Private Service Connect** `ServiceAttachment`, and live atomic **Cloud Firestore** CAS tier promotion in your own Google Cloud project with zero code edits ([examples/blog-04-pattern-c-hybrid/README.md](../examples/blog-04-pattern-c-hybrid/README.md) · [Open in Cloud Shell](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/cloud-ai-fde/ge-blogs&cloudshell_working_dir=examples/blog-04-pattern-c-hybrid)):

```bash
git clone https://github.com/cloud-ai-fde/ge-blogs.git
cd ge-blogs/examples/blog-04-pattern-c-hybrid
./deploy.sh    # Provisions Hub + Spoke VPCs, /28 PSC ServiceAttachment, Firestore router, and 3 Cloud Run services
./verify.sh    # Verifies live BEFORE (shared_pool) -> atomic Firestore CAS promotion -> AFTER (enterprise_spoke, 0 drops)
./destroy.sh   # Tears down all billable resources cleanly
```

![WS4 Runnable Deployment Proof: Live Google Cloud Private Service Connect service details for cymbal-patc-spoke-psc-686975 showing Connected forwarding rules 1 and NAT IP addresses in use 1.](../screenshots/verified-cloud-console/exec_blog04_psc_service_attachment.png)
*WS4 Runnable Deployment Proof: Live Network Services Console view after running `examples/blog-04-pattern-c-hybrid`, confirming active `/28` PSC `ServiceAttachment` `cymbal-patc-spoke-psc-686975` (`Connected forwarding rules: 1`).*

## References

- [Private Service Connect Overview](https://cloud.google.com/vpc/docs/private-service-connect)
- [Cloud Run Direct VPC Egress](https://cloud.google.com/run/docs/configuring/vpc-direct-vpc)
- [Cloud Firestore Transactions & Atomic Compare-And-Swap](https://cloud.google.com/firestore/docs/manage-data/transactions)
- [AlloyDB Customer-Managed Encryption Keys (CMEK)](https://cloud.google.com/alloydb/docs/cmek)
- [Agent Sandboxes in Gemini Documentation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox)
- [Google Cloud Architecture Center: Multi-tenant agentic AI system](https://docs.cloud.google.com/architecture/multi-tenant-agentic-ai-system)

## What's next

- **Companion Presentations & Editable Diagrams:**
  - [Open Part 4 (11-Slide Lean Visual Deck) in Google Slides ↗](https://docs.google.com/presentation/d/1pMbcBaIa3XajlphcWjif_4ylrmGoNBiCOqqUEJhz46c/edit?resourcekey=0-nfE6x8lGqVjWoF7MRHA2IQ) · [Download `.pptx`](../slides/ws4-12slide-visual-deck.pptx)
  - [Open Part 4 (12-Slide Executive Deck) in Google Slides ↗](https://docs.google.com/presentation/d/1ju5AEtNrAuhR8RojxN8pc71Vp9vse7PeTV0w7hP8G0s/edit) · [Download `.pptx`](../slides/ws4-executive-architecture-10slide-deck.pptx)
  - [Figure 1 Pattern C Hybrid PSC (`.drawio`)](../diagrams/ws4-pattern-c-hybrid.drawio) · [Figure 2 Live Tier Promotion Swimlane (`.drawio`)](../diagrams/ws4-c4-l3-live-tier-promotion-swimlane.drawio)
- **Implementation Guide, Migration Suite & Multi-Tab Google Doc:**
  - [Part 4 Internal Architecture & Implementation Guide (`Tab 2`)](../docs/internal-guides/part4-hybrid-internal-guide.md) · [Terminology Bible (`Tab 3`)](../docs/internal-guides/terminology-bible.md)
  - [Hybrid Router & Live Migrator (`pattern_c_hybrid_router_and_migrator.py`)](../workstream-4-pattern-c-hybrid/4.3-solution-implementation/pattern_c_hybrid_router_and_migrator.py) · [Zero-Downtime Migration Suite (`run_tier_migration_suite.py`)](../workstream-4-pattern-c-hybrid/4.5-zero-downtime-tier-upgrade-suite/run_tier_migration_suite.py) · [Terraform Hybrid PSC Blueprint](../workstream-4-pattern-c-hybrid/4.6-terraform-hybrid-psc-blueprint/README.md)
  - [Open Part 4 Multi-Tab Google Doc ↗](https://docs.google.com/document/d/1T-2w2EYTgIJx195EmXvwt5Qg0UiK90ZsjoXcNbrMl0I/edit?resourcekey=0-I2qSR0LlhnB9ul1V-gZwPw) · [Download Clean Customer `.docx`](../docs/word/ws4-pattern-c-hybrid-dynamic-tiering.docx)
- **Series Navigation:**
  - **Previous:** [Part 3: Pattern B Dedicated Silo](ws3-pattern-b-sovereign-silos.md) · **Next:** [Part 5: Topology Decision Guide & Multi-Agent Catalog](ws5-decision-guide-and-agentic-triad.md) · [Verification Atlas](saas-10-visual-verification-and-redteam-atlas.md)

*Disclaimer: Cymbal CloudOps, FinVault Bank, and RetailStream are fictional examples. This guide and its companion sample are for informational purposes only, are not an officially supported Google product, and do not constitute legal or compliance advice.*

<!-- E2E_FLOW_START -->
<!-- Canonical Step-by-Step Logical & Technical E2E Flows served dynamically from diagrams/diagram_e2e_flows.json via toggleInlineFigureFlow(diagId) -->
<!-- E2E_FLOW_END -->
