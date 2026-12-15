# Part 1.2: Product Team Review Pack — Gemini Enterprise Multi-Tenancy & Governance

> **Workstream**: Part 1 — Prepare Reference Architectures & Update GCP Documentation  
> **Target Stakeholders**: Product Management & Engineering Leads across **Gemini Enterprise (ADK & Agent Runtime)**, **ADK**, **GCP Agent Identity (Auth Manager)**, **Model Armor**, and **VPC Service Controls / IAM PAB**.

---

## 1. Executive Objective of Product Alignment

The current Cloud Architecture Center guide ([Multi-tenant agentic AI system](https://docs.cloud.google.com/architecture/multi-tenant-agentic-ai-system)) documents a **single-enterprise, multi-business-unit** topology where each internal division receives its own GCP project.

However, our field engagements with B2B SaaS ISVs and large enterprises show that **90%+ of B2B SaaS providers** cannot deploy a dedicated GCP project for every $500/month Standard-tier customer due to project quota ceilings, control-plane sprawl, and baseline infrastructure compute overhead. Conversely, their Fortune 500 financial and healthcare customers demand physical/cryptographic isolation.

This review pack aligns Product Engineering around the **5-Hop Cryptographic Context Chain** across **Pooled (Pattern A)**, **Siloed (Pattern B)**, and **Hybrid (Pattern C)** topologies.

---

## 2. Pillar-by-Pillar Product Verification Matrix

| Governance Pillar | Hop | Core GCP / Gemini Enterprise Services | Product Review Validation Item | Status / Target Release |
| :--- | :--- | :--- | :--- | :--- |
| **1. Catalog & Agent Visibility** | **Hop 2** | Gemini Enterprise Agent Registry (PDP), ARD Catalog, ADK `before_agent_callback` | Verify that Gemini Enterprise Agent Registry enforces `tenant_id` label selectors prior to returning agent/MCP tool descriptors, and that direct REST/gRPC invocation of a private tenant agent (`Regulatory Compliance Agent`) by another tenant returns HTTP `403 Forbidden`. | Validated in ADK callback; native Registry PDP tenant label enforcement tracked in EAP (`GAP-P0-01`). |
| **2. Identity & Tool Auth** | **Hop 1 & 4** | Cloud Armor, IAP, RFC 8693 3LO OAuth + DPoP (`<0.15 ms` cached JWKS + `0.4 ms` Memorystore for Redis JTI deny-list), GCP Agent Identity (Auth Manager) | Confirm Cloud Armor header sanitization rules strip client-supplied `X-Tenant-ID`, and verify Auth Manager supports both **2LO Implicit Session Passthrough** (ISV core API) and **`{tenant}:{user}` DPoP-Vaulted 3LO OIDC / Microsoft Entra ID Inline OAuth Consent** mid-turn. | Validated; Entra ID inline OAuth refresh token rotation tracked in `GAP-P1-02`. |
| **3. Model, Memory & FinOps** | **Hop 3** | Gemini Enterprise Agent Runtime (gVisor), Gemini `ContextCacheConfig`, Scoped Memory Bank, Memorystore for Redis | Confirm shared **Prompt Prefix Caching (`ContextCacheConfig`)** is strictly read-only for the shared operator system prompt so Tenant A's conversation suffix never enters the shared cache key. Validate per-tenant CMEK bindings on Scoped Memory Bank and `SET NX PX 5000` single-flight cache rebuilds. | Prefix caching verified (0.10x cached token discount / 89.1% production net input savings); per-namespace CMEK in pooled Memory Bank tracked in `GAP-P0-02`. |
| **4. Guardrails, Data & Audit** | **Hop 4 & 5** | Model Armor, Sensitive Data Protection (SDP), AlloyDB RLS (`SET LOCAL app.current_tenant_id`), BigQuery OTel | Confirm ALB Service Extensions + ADK inline hooks invoke tenant-specific Model Armor templates (custom SDP detectors per tenant) and propagate `tenant_id` into OpenTelemetry baggage for BigQuery FinOps chargeback (`0.1×` cached prefix token weight). | Validated end-to-end. |

---

## 3. Deep-Dive Architecture Questions for Product Engineering Sign-Off

### 3.1 Gemini Enterprise Agent Runtime & ADK Team
1. **Immutable Session Context (`temp:tenant_id`)**:
   * *Design*: In Pattern A (Pooled), Hop 1 mints a signed `CryptographicContext` and injects `temp:tenant_id` as an immutable session variable inside the ADK `InvocationContext`.
   * *Sign-Off Request*: Confirm that LLM tool-call arguments or sub-agent transfers (`transfer_to_agent`) cannot overwrite `temp:` prefixed state keys injected by the runner.
2. **Hot-Swappable Model Garden Routing (`Regulatory Compliance Agent`)**:
   * *Design*: FinVault Bank provisions a private `Regulatory Compliance Agent` via REST API / `agents-cli` configured to run **Gemini 2.5 Flash / Gemini 2.5 Pro (Provisioned Throughput) on Model Garden** (or air-gapped **Gemma 3 (27B) on private GKE**), while Cymbal's shared agent runs **Gemini 2.5 Flash** (`core-cymbal-agent` compact CI test fixtures use `gemini-2.5-pro`).
   * *Sign-Off Request*: Confirm unified ADK `thinkingConfig` (`thinkingLevel` + `maxOutputTokens`) and OpenTelemetry token accounting parity across Gemini 2.5 Flash, Gemini 2.5 Pro, and Model Garden partner models.

### 3.2 GCP Agent Identity (Auth Manager) & MCP Team
1. **Zero Google Footprint Tenants (`RetailStream Corp`)**:
   * *Design*: RetailStream authenticates 100% via **Microsoft Entra ID** and uses SharePoint & ServiceNow MCP servers. When a RetailStream engineer triggers an incident workflow requiring ServiceNow write access without a cached token, ADK pauses the turn and emits an interactive 3LO OAuth consent challenge vaulted under `{tenant}:{user}` and bound to `dpop_jkt`.
   * *Sign-Off Request*: Confirm Auth Manager's external OIDC federation supports Entra ID v2.0 endpoints with DPoP binding (`rfc9449`) without requiring a Google Workspace shadow account.

### 3.3 Cloud Networking, VPC-SC & Security Team
1. **Pattern B (VPC-SC + CMEK Revocation Kill-Switch)**:
   * *Design*: In Sovereign Silos, revoking a tenant's Cloud KMS CMEK key version triggers an AuditLog → Eventarc → Cloud Run handler that writes `revoked_jti:{tenant_id}` and executes a targeted Memorystore for Redis `SCAN + UNLINK (cache:{tenant_id}:*)`, halting Gemini Enterprise Memory Bank reads, AlloyDB queries, and Gemini context caches with `HTTP 423 Locked` while preserving all other tenants' warm caches.
   * *Sign-Off Request*: Confirm end-to-end SLA for CMEK key revocation propagation across Gemini Enterprise Agent Runtime memory stores (`< 60 seconds`, `41.2s` verified).
2. **Pattern C (Private Service Connect Spokes)**:
   * *Design*: In Hybrid mode, the shared control-plane router reaches FinVault's dedicated MCP and data spoke over **Private Service Connect (PSC) Service Attachments** without VPC peering CIDR overlap.
   * *Sign-Off Request*: Confirm VPC-SC ingress/egress policy syntax for allowing the central Gemini Enterprise Routing Hub service account to traverse PSC into a tenant's VPC-SC perimeter while preserving PAB enforcement.
