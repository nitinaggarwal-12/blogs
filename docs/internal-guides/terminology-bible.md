# Multi-Tenant Agentic AI Blog Series: Terminology & Definitions Bible (`v0.2.0`)

**Scope:** Part 1 (`Reference Architecture & Taxonomy`), Part 2 (`Pattern A: The Governed Pool`), Part 3 (`Pattern B: Dedicated Silo`), Part 4 (`Pattern C: Hybrid Bridge`), and Part 5 (`Topology Decision Guide & Multi-Agent Catalog`)

**Contributors:** Google Cloud Forward Deployed Engineering & AI Architecture Team

**Purpose:** Single source of truth for names, plain-English definitions, **October 2026 Gemini Brand Unification** product mappings, reference repository implementations, running-example personas, and editorial red-lines across the 5-part series, companion slide decks, and multi-tab Google Docs.

## TL;DR Quick-Swap Cheat Sheet (Top 13 Terms Most Prone to Drift)

The table below lists the thirteen terms most prone to drift across drafts, reviewer comments, slide decks, and diagrams, updated for the **October 2026 Gemini Brand Unification** rules. Whenever editing customer-facing prose, updating captions, or refreshing slide copy, replace any phrase in the rightmost column with the canonical customer-facing term.

| **Concept** | **Canonical Blog Term (Use This)** | **Official Google Cloud / Gemini Naming (Oct 2026+)** | **Retire / Avoid in Customer Prose** |
| --- | --- | --- | --- |
| AI masterbrand & platform | **Gemini** (on Google Cloud) | **Gemini** (`Gemini for business` only once if contrasting with consumer; unnecessary on Cloud blogs) | Legacy internal/retired agent platform acronyms or legacy masterbrand prefixes |
| Pooled deployment model | **Pattern A (The Governed Pool)** or **Pooled** | Shared **Gemini** & Google Cloud stack | Internal workstream numbers in customer prose |
| Shared reasoning runtime | **The Brain (Stateless Agent Runtime / Turn Orchestrator)** | **Cloud Run** (portable to **GKE** or managed **agent runtime in Gemini**) | Legacy runtime labels or calling the shared runtime a stateful harness |
| Untrusted code runner | **The Hands** | **Agent Sandboxes in Gemini** (first mention), then **Agent Sandboxes** / **gVisor sandboxes** (or GKE gVisor warm pools) | Running untrusted scripts inside the Brain or using retired sandbox brand prefixes |
| Secret & token vault | **The Vault (Auth Manager & Out-of-Process Credential Broker)** | **Auth Manager** pattern (via `cymbal-credential-broker` in the reference implementation) | Bare `"The Vault"` without `Auth Manager` |
| Traffic & policy proxies | **Application / API Ingress Gateway** & **Agent-to-Anywhere Egress Agent Gateway** | **Cloud Run + IAP / Apigee** (request-auth ingress); optional **CTA Agent Gateway** (Model Armor content auth only); **Agent-to-Anywhere Egress Agent Gateway** (Agent Registry + CEL + Model Armor + Cloud DLP) | Mixing gateway aliases without introducing the distinction once |
| Long-term agent memory | **Memory Bank in Gemini** (first mention), then **Memory Bank** (**Pooled Memory**) | **Memory Bank** (keep literal IAM/API strings `roles/aiplatform.memoryUser` & `aiplatform.googleapis.com/memoryScope` intact in code) | Generic `"vector store"` or `"RAG database"` for agent episodic/semantic recall |
| Active session checkpoint | **Cloud Firestore** or managed **sessions in Gemini** | **Cloud Firestore** (Cloud KMS CMEK) / managed **sessions in Gemini** | In-memory session dictionaries or load-balancer sticky routing for isolation |
| Model routing & cache | **Governed Gemini Model Routing** & **context caching in Gemini** | **Gemini** models, **Model Garden** (`model garden` in prose), **context caching in Gemini** | Legacy model-routing or cache brand prefixes |
| Relational database | **AlloyDB for PostgreSQL (reference relational store)** | **AlloyDB for PostgreSQL** (portable across **Cloud SQL**, **Spanner**, **Cloud Firestore**, and **BigQuery**) | Implying Pattern A only supports AlloyDB, or raw SQL role flags in prose |
| Runtime operational playbooks | **Dynamic Runtime Skills** (`SKILL.md` + tenant **Cloud Storage**) | **Cloud Storage** (tenant CMEK folders) + shared immutable prompt cache | Implying SRE workflows require container redeploys per tenant |
| Primary FinVault SRE persona | **Priya** (`priya@finvault.example.com`) at **FinVault Bank** (`finvault`) | Narrative persona across Use Case, Sections 1 to 5, and sequence figures | Mixing persona names or giving FinVault Bank an e-commerce checkout outage |
| Coupled prototype boundary | **Single-tenant prototype** (co-located runtime boundary) | Coupled prototype container/services | Implying multi-agent systems run in one single process |

## 1. Series Topologies, Operational Planes & Core Invariant

Every installment in the blog series uses the same macro model defined in Part 1: three operational planes packaged across three deployment topologies, anchored to one non-negotiable isolation rule. Using identical names across all five posts ensures enterprise architects can trace how a tenant graduates from Pooled to Hybrid or Siloed without rewriting agent code.

- **Three Operational Planes (Macro Model): Control Plane** (tenant onboarding, federation, agent registry, policy, and credential brokerage), **Stateless Compute Plane** (shared ingress/egress gateways, stateless agent turn orchestrators, and ephemeral per-session sandboxes), and **Stateful Data Plane** (Cloud KMS-encrypted sessions, scoped memory, relational databases with row-level security, and tenant skill buckets).
- **Pattern A (The Governed Pool / Pooled):** Default B2B SaaS topology for Standard and Enterprise tiers that share one platform deployment while enforcing cryptographic identity binding, per-tenant Cloud KMS encryption, per-session gVisor execution, and SQL row-level security at every request hop.
- **Pattern B (Dedicated Silo / Siloed):** Dedicated single-tenant Google Cloud project, VPC Service Controls perimeter, IAM Principal Access Boundary, agent runtime, and Cloud HSM CMEK database stamped from the same underlying architecture and Terraform modules for customers with strict physical or regulatory isolation mandates.
- **Pattern C (Hybrid Bridge / Hybrid):** Shared Pattern A control and stateless runtime plane paired with **Private Service Connect (PSC)** egress to customer-hosted or dedicated spoke databases, MCP servers, and Customer-Managed Encryption Keys, supporting live zero-downtime tier promotion.
- **Core Architectural Invariant:** Tenant A's users can never read Tenant B's data, User B can never retrieve Coworker A's private sessions or OAuth grants, and Agent A can never invoke Agent B's restricted tools.
- **Three Isolation Boundaries: Tenant Boundary** separates one corporate customer from another (`FinVault Bank` vs. `RetailStream`); **User Boundary** separates coworkers inside the same tenant (`Priya` vs. a read-only analyst); **Agent Boundary** stops one catalog agent from impersonating another (`SRE Diagnostic Agent` vs. `Regulatory Compliance Agent`).

## 2. The Disaggregated Runtime Planes (Concept vs. Product vs. Reference Implementation)

Every installment organizes agent execution as a **Disaggregated Brain** rather than co-locating reasoning, code execution, credentials, and network access inside one boundary. Each conceptual plane maps cleanly to an official Google Cloud or **Gemini** capability in production, and to a specific verifiable component in the reference codebase.

| **Plane** | **Plain-English Role** | **Target Managed Google Cloud / Gemini Service** | **Reference Implementation** | **Usage Rule** |
| --- | --- | --- | --- | --- |
| **The Brain** | Shared, stateless turn orchestrator that enforces policies, assembles context, plans model/tool steps, and checkpoints state externally after every turn. | **Cloud Run** (portable to **GKE** or managed **agent runtime in Gemini**); open across **Agent Development Kit (ADK)**, **LangGraph**, or **BYO** containers. | `core-cymbal-agent/runtime_pipeline.py` & `examples/blog-01..05-*` on Cloud Run. | Prefer **stateless turn orchestrator** over stateful harness phrasing. |
| **The Hands** | Ephemeral, per-session execution sandbox that runs untrusted code, skill scripts, and log parsers out-of-process with zero credentials and blocked internet/metadata access. | **Agent Sandboxes in Gemini** (first mention; **Agent Sandboxes** thereafter), or self-managed **GKE gVisor** warm pools. | `gVisor` per-turn / per-session sandboxes + portable GKE `SandboxClaim` WarmPool manifests. | Introduce as **Agent Sandboxes in Gemini** on first mention; keep official `docs.cloud.google.com` URLs intact. |
| **The Vault** | Isolated credential store and broker holding all standing OAuth client secrets and service-account privileges out-of-process, vending short-lived 2LO IAM tokens and user-bound 3LO OAuth tokens. | **Auth Manager** & out-of-process Credential Broker pattern. | Out-of-process `2LO` STS + `3LO` DPoP-bound OAuth broker (`hop1` & `hop5`). | Pair as **The Vault (Auth Manager & Out-of-Process Credential Broker)**. |
| **Application / API Ingress Gateway** | Perimeter door validating corporate SSO logins, sender-bound tokens, and caller headers before signing a short-lived context token (`Tenant + User + Agent`). | **Cloud Run + IAP** or **Apigee** for request auth, DPoP, and Cloud KMS context signing. Google-managed **Client-to-Agent (CTA) Agent Gateway** supports content auth (Model Armor) only and may optionally front ingress for prompt screening. | Cloud Armor WAF + Cloud Run behind IAP with Cloud KMS asymmetric signing. | Use **Application / API Ingress Gateway (Cloud Run + IAP / Apigee)** for request auth and context signing; reserve **CTA Agent Gateway** for optional Model Armor content auth. |
| **Agent-to-Anywhere Egress Agent Gateway** | Unified outbound policy proxy verifying workload identity and tool entitlement before scanning prompts/responses and masking sensitive data before traffic reaches models, MCP servers, or SaaS APIs. | **Managed Agent Gateway (Preview)** with **Agent Registry** policies, **Identity-Aware Proxy**, and **Cloud Load Balancing Service Extensions**. | ADK runtime interceptors invoking live **Model Armor**, **Cloud DLP**, **Memorystore for Redis** bulkheads, and MCP wire verification. | Clarify that the reference codebase uses ADK runtime interceptors and MCP wire checks with drop-in compatibility for Managed Agent Gateway. |

## 3. Identity, Tokens & Three-Layer Security Glossary

- **Three-Layer Identity Lock (`Tenant ∩ User ∩ Agent`):** Every privileged action evaluates the intersection of three independent identities: who the corporate customer is (`Tenant`), which employee signed in and consented (`User`), and which specific agent service is executing the turn (`Agent`).
- **Pooled Identity Platform & Workload Identity Federation (WIF):** Customers authenticate employees through their own corporate Identity Providers (**Okta**, **Microsoft Entra ID**, **Ping Identity**, or **Google Workspace**) via **Google Cloud Identity Platform** multi-tenancy paired with **Workload Identity Federation (WIF)** (`1:1` issuer and audience lock). External SaaS customers never use Workforce Identity Federation or per-human Google Cloud IAM service accounts.
- **Sender-Bound Gateway Token (RFC 9449 DPoP):** Short-lived, configurable gateway access token bound via **Demonstrating Proof-of-Possession (DPoP)** to a cryptographic key held only by the caller's session, paired with a single-use proof per request.
- **Signed Context Token (`ctx+jwt` in code):** Asymmetric JWT signed exclusively by the ingress gateway using a non-exportable **Cloud KMS** hardware key. Downstream orchestrators, brokers, and MCP servers verify the token using Cloud KMS public keys only and strip or reject caller-supplied tenant headers.
- **Cloud Run Agent Identity (Preview) & SPIFFE mTLS:** Managed **SPIFFE** X.509 mTLS certificates and workload tokens identifying each independently deployed agent service so **The Vault** can verify that the calling container matches `agent_id` inside `ctx+jwt`.
- **2LO Per-Tenant Service Account Token vs. 3LO Delegated User OAuth Token:** `2LO` mints a short-lived Google Cloud STS access token scoped to one tenant's deterministic Cloud Service Account and Cloud KMS key; `3LO` checks out a user-bound OAuth handle (`tenant_id + user_id + required_scope`) for external SaaS actions such as Jira or ServiceNow.

## 4. Data, Memory, Skills, Guardrails & Model Routing

| **Subsystem** | **Canonical Term (Oct 2026 Brand Unification)** | **Isolation / Enforcement Mechanism** |
| --- | --- | --- |
| **Active Session Store** | **Cloud Firestore** or managed **sessions in Gemini** | Envelope encryption (**AEAD**) per session record wrapped under each tenant's **Cloud KMS CMEK**, bound to `(tenant, user, scope, key)`, plus prompt-injection screening on read. |
| **Long-Term Agent Memory** | **Memory Bank in Gemini** (first mention), then **Memory Bank** | **Control 1:** Exact-match 4-key scope dictionary (`tenant_id`, `lob`, `user_id`, `agent_id`) & isolated consolidation. **Control 2:** IAM Conditions (**CEL**) on `roles/aiplatform.memoryUser` reading `aiplatform.googleapis.com/memoryScope`. **Control 3A:** Regional residency + **VPC Service Controls (VPC-SC)**. **Control 3B:** Dedicated instance graduation. |
| **Relational & Analytical Stores** | **AlloyDB for PostgreSQL**, **Cloud SQL**, **Spanner**, **Cloud Firestore**, **BigQuery** | Transaction-scoped session claims under forced row-level security (AlloyDB/Cloud SQL), FGAC + definer-rights views (Spanner), composite keys + RBAC (Firestore), and Row-Level Access Policies + policy tags (BigQuery). |
| **Runtime Operational Skills** | **Dynamic Runtime Skills** | Shared baseline skills cached in the immutable prompt prefix; tenant-specific runbooks loaded per turn from tenant Cloud KMS-encrypted **Cloud Storage** folders and executed inside **The Hands**. |
| **Egress AI Guardrails** | **Model Armor** & **Cloud Data Loss Prevention (Cloud DLP)** | **Model Armor** screens prompts and tool responses for prompt/SQL injection; **Cloud DLP** redacts sensitive fields (`IBAN`, `SSN`, payment cards) prior to model or SaaS egress. |
| **Noisy-Neighbor Bulkheads** | **Memorystore for Redis** Token-Bucket Bulkheads | Per-tenant **RPM**, **TPM**, thinking-budget, and session turn caps enforced atomically so a burst from `RetailStream` returns `HTTP 429` without starving `FinVault Bank`. |
| **Governed Model Routing** | **Governed Gemini Model Routing** & **context caching in Gemini** | Shared default **Gemini** model with tier-clamped thinking budgets, **`4,096`-token** minimum immutable prefixes (up to **90% discount** on cached input tokens), and bounded frontier **Gemini** advisor escalation. |

## 5. Canonical Running Example: Cymbal CloudOps, Tenants & Personas

| **Story Element** | **Canonical Blog Value** | **Identifier in Code / SQL / CEL** | **Usage Rule** |
| --- | --- | --- | --- |
| **ISV Provider Product** | **Cymbal CloudOps** | `cymbal` | Fictional B2B SaaS AI operations and compliance platform across Parts 1 to 5. |
| **Catalog Agents (`2`)** | **SRE Diagnostic Agent** & **Regulatory Compliance Agent** | `cymbal_shared_diagnostic_agent` & `finvault_regulatory_compliance_agent` | Introduce both in `## Use Case` so the cross-agent lock contrast is concrete. |
| **Enterprise Tenant** | **FinVault Bank** | `finvault` | Always use `finvault` in JSON, CEL, and SQL snippets, and `FinVault Bank` in prose. |
| **Primary FinVault SRE Persona** | **Priya** (`priya@finvault.example.com`, `lob: "retail_banking"`) | `priya@finvault.example.com` (`sre_admin`) | Investigates a payment-API latency spike and opens a Cloud DLP-redacted Jira rollback ticket. |
| **Standard Retail Tenant** | **RetailStream** | `retailstream` | Standard tier (Microsoft Entra ID, ServiceNow 3LO); source of flash-sale noisy-neighbor bursts. |

## 6. Seven Mandatory Editorial Guardrails

1. **October 2026 Gemini Brand Unification:** Use **Gemini** as the masterbrand (`Agent Sandboxes in Gemini` -> `Agent Sandboxes`, `Memory Bank in Gemini` -> `Memory Bank`, `sessions in Gemini`, `context caching in Gemini`). Keep literal IAM/API identifiers (`roles/aiplatform.memoryUser`, `aiplatform.googleapis.com/memoryScope`) and verified `docs.cloud.google.com` URLs intact.
2. **Zero Dollar Pricing Commitments:** Never quote monthly or per-tenant USD costs or COGS multipliers in customer-facing series prose or slides. Use latency savings (**50 to 200ms** STS exchange saved via broker caching, **sub-second** warm starts), **`4,096`-token** minimum immutable cache prefixes, and **up to a 90% discount on cached input tokens**.
3. **Zero Internal Code Symbols or Raw Config Flags in Prose:** Keep internal Python variable names, WSGI worker flags, raw SQL role flags, and link-local metadata IPs inside code blocks or Tab 2 (`Internal Architecture & Implementation Guide`) rather than customer-facing prose.
4. **Configurable DPoP Lifetimes:** Describe DPoP gateway tokens as **short-lived, configurable** rather than hardcoding a single fixed TTL in prose.
5. **Plain-Text Punctuation Hygiene:** Avoid em-dashes in customer-facing body prose, headings, captions, and slide shapes (using commas, colons, or parentheses instead, apart from the `Series:` header line).
6. **Accurate Production vs. Reference Repo Transparency:** Distinguish clearly between managed Google Cloud target services and lightweight local/Terraform reference implementations.
7. **Tab-Scoped Publish Discipline:** Keep Google Docs Tab 1 (`1. Customer-Facing Blog`) free of marketing header tables and internal implementation notes so Tab 1 exports standalone 1:1 for Medium and `.docx`.
