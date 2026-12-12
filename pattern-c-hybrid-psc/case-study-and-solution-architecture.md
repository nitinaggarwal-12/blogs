# Part 3.1: Case Study & Solution Architecture — Dynamic Hybrid (Pattern C)

> **Workstream**: Part 3 — Hybrid Architecture (Pattern C) [Weeks 7–10 • Milestone 3]  
> **Scenario**: Cymbal operates a unified control plane with intelligent tier routing—serving **RetailStream Corp** on the shared pooled runtime while connecting **FinVault Bank** to dedicated data/tool spokes via **Private Service Connect (PSC)** and supporting **live zero-downtime tier upgrades**.

---

## 1. Why Tiered B2B SaaS Platforms Converge on Pattern C (Dynamic Hybrid)

Most high-growth B2B SaaS platforms serve both SMB/Mid-Market customers (**Standard Tier**) and Fortune 500 regulated enterprises (**Enterprise Tier**) from a single product offering:

* **Standard Tier (`RetailStream Corp`)**: Needs instant self-service onboarding and lowest unit compute overhead via the **Shared Pooled Runtime** (`ContextCacheConfig` 90% compute overhead savings, `MEDIUM` / `4,000 maxOutputTokens` cap, shared AlloyDB RLS).
* **Enterprise Tier (`FinVault Bank`)**: Requires Cymbal's unified SaaS control plane and UX, but demands that all private agents (`Regulatory Compliance Agent`), MCP connectors, and customer data remain inside a dedicated, CMEK-encrypted **VPC-SC Spoke Project** linked via **Private Service Connect (PSC)**.
* **Live Tier Upgrades (`Standard -> Enterprise`)**: When a Standard-tier customer like **RetailStream Corp** signs an Enterprise expansion contract, Cymbal must promote them from the Shared Pool to a Dedicated PSC Spoke **with zero downtime and zero lost sessions**.

---

## 2. Tiered Hybrid & Private Service Connect (PSC) Bridge Architecture

> **Reference Architecture Blueprint**: [2x Retina PNG](../diagrams/pattern-c-hybrid-psc-and-migration.drawio.png) • [Vector SVG](../diagrams/pattern-c-hybrid-psc-and-migration.svg) • [Editable Draw.io XML](../diagrams/pattern-c-hybrid-psc-and-migration.drawio)

![Pattern C: Dynamic Hybrid Hub-and-Spoke, Private Service Connect (PSC) Bridge & Live Tier Migration](../diagrams/pattern-c-hybrid-psc-and-migration.drawio.png)

```mermaid
flowchart TB
    subgraph ControlHub["Project 1: Cymbal Unified Control Plane & Ingress Hub (cymbal-hybrid-hub-prod)"]
        ALB["Global External ALB + Cloud Armor + IAP (Hop 1)"]
        Router["Tenant-Aware Intelligent Ingress Router<br/>(Firestore Live Routing Table + Cross-Project Registry)"]
        Migrator["Silent Tier Migration State Machine<br/>(1. Shadow Sync -> 2. Atomic Cutover -> 3. Drain)"]
    end

    subgraph SharedPool["Shared Pooled Compute & RLS Plane (Standard Tier)"]
        PoolRuntime["Pooled Gemini on Google Cloud Runtime<br/>(4,000 Output Cap + Shared ContextCacheConfig)"]
        PoolDB["Shared AlloyDB (Row-Level Security)"]
    end

    subgraph FinVaultSpoke["Project 2: FinVault Sovereign Spoke (cymbal-finvault-silo-prod • VPC-SC)"]
        PSC_FV["PSC Service Attachment:<br/>finvault-agent-spoke-psc"]
        SpokeRuntime_FV["Dedicated Gemini on Google Cloud Runtime + Private Regulatory Compliance Agent (Gemini 2.5 Flash (Provisioned Throughput (GSU)))<br/>(HIGH thinkingLevel / 8k Cap + CMEK)"]
        SpokeDB_FV["Dedicated CMEK AlloyDB + Local Google/Jira MCP"]
    end

    subgraph RetailStreamSpoke["Project 3: Newly Provisioned RetailStream Enterprise Spoke (Live Upgrade Target)"]
        PSC_RS["PSC Service Attachment:<br/>retailstream-agent-spoke-psc"]
        SpokeRuntime_RS["Dedicated Gemini on Google Cloud Runtime (HIGH thinkingLevel / 8k Cap + CMEK)"]
        SpokeDB_RS["Dedicated CMEK AlloyDB + Dedicated ServiceNow/SharePoint MCP"]
    end

    ALB --> Router
    Router -->|Tier = STANDARD (Initial)| PoolRuntime --> PoolDB
    Router -->|Tier = ENTERPRISE (PSC Consumer Endpoint)| PSC_FV --> SpokeRuntime_FV --> SpokeDB_FV
    Migrator ==>|Phase 1: Replicate RLS Rows & Memory Bank| SpokeDB_RS
    Migrator ==>|Phase 2: Atomic Firestore Route Flip| Router
    Router -.->|Tier = ENTERPRISE (Post-Upgrade via PSC)| PSC_RS --> SpokeRuntime_RS --> SpokeDB_RS
```

---

## 3. The 3-Phase Zero-Downtime Tenant Tier Migration Protocol

When promoting a tenant (e.g., `retailstream`) from `PATTERN_C_HYBRID_POOL` (Standard) to `PATTERN_C_HYBRID_PSC_SPOKE` (Enterprise):

1. **Phase 1 — Provision Spoke & Shadow State Replication (`SHADOW_SYNC`)**:
   * Terraform provisions the dedicated spoke project (`cymbal-retailstream-spoke-prod`), Cloud KMS CMEK key, VPC-SC perimeter, and Private Service Connect (`PSC`) producer `ServiceAttachment`.
   * The Migration Controller streams the tenant's AlloyDB RLS rows (`WHERE tenant_id = 'retailstream'`) and Memory Bank Controls 1–3 entries (`retailstream:*`) into the dedicated CMEK spoke while the Pooled runtime continues serving live traffic.
2. **Phase 2 — Atomic Control-Plane Cutover (`ATOMIC_CUTOVER`)**:
   * Once replication lag reaches `0 ms` and PSC endpoint health checks pass (`PSC_CONNECTION_ACCEPTED`), the Migration Controller performs a single atomic transaction in Firestore updating `tenant_routing_table['retailstream']`:
     * `topology`: `PATTERN_C_HYBRID_PSC_SPOKE`
     * `tier`: `ENTERPRISE`
     * `thinking_level`: `"MEDIUM"` $\rightarrow$ `"HIGH"`, `max_output_tokens`: `4000` $\rightarrow$ `8000`
     * `psc_service_attachment`: `projects/cymbal-retailstream-spoke-prod/regions/us-central1/serviceAttachments/retailstream-agent-spoke-psc`
3. **Phase 3 — In-Flight Session Drain & Pooled Cleanup (`DRAIN_AND_VERIFY`)**:
   * Any in-flight turn already executing on the Pooled runtime finishes normally; all subsequent turns within the same conversation session seamlessly route over the PSC endpoint to the new Sovereign Spoke with **zero HTTP 5xx errors and zero dropped context**.

---

---

---

---

---

---

---

---

---

---

## Live Multi-Cloud (Google Cloud + AWS Bedrock AgentCore MCP) 10-SaaS Verification Matrix — Pattern C (Dynamic Hybrid Hub-and-Spoke & Zero-Downtime Tier Upgrade)

> **Live Multi-Cloud & AWS Bedrock AgentCore MCP Verification (Pattern C (`Shared Control Hub` • `/28 PSC NAT` • `0-Drop Live Cutover`)):** Every architectural invariant in **Pattern C** is verified across Google Cloud (`cymbal-control-plane` `#248990048888`, `cymbal-pooled-prod` `#638420508320`, and `cymbal-build-sandbox` `#887605034827`) and **AWS Bedrock AgentCore MCP Gateway** (`cymbal-a2a-mcp-gateway-suyxm3caof`, AWS Account `393036065405`, `us-east-1`, Targets `HXGGFMZBKE`..`C7EYM614F2`) backed by immutable **Amazon S3 Audit Ledgers** (`s3://cymbal-multi-tenant-audit-ledger-393036065405-us-east-1/cymbal-10saas-ledger/<target>/finvault.json`). Run `python3 -B scripts/verify_5_third_party_saas_products.py` to execute all `30/30` pattern-by-SaaS flows (`60/60` positive and negative assertions).

| SaaS ID & Product (Vendor Control Plane) | AWS AgentCore Target ID & Pattern Config | Positive E2E Input & Verified Output (`200 ALLOW`) | Adversarial / Negative Input & Verified Block (`403 / 401 / 400 / 423`) | Persisted Amazon S3 Audit Ledger JSON (`?format=json`) |
| :--- | :--- | :--- | :--- | :--- |
| **`SAAS-01` ThoughtSpot Cloud (Spotter Agentic BI v2.0)** • Auth-Wall Probe (`team2.thoughtspot.cloud`) | Target **`HXGGFMZBKE`** (`READY`) • `mcp://cymbal/thoughtspot-spotter-bi-3lo` • `SHADOW_SYNC -> ATOMIC_CUTOVER -> DRAIN` (`psc-neg-finvault-silo-usw1`) | **In:** `tenant="finvault"`, `tier="ENTERPRISE_SILO_SPOKE"` • **Out:** `HTTP 200` • `dropped_requests=0`, `100%` PSC Spoke | **In:** Standard `retailstream` spoofing `x-psc-endpoint-id="psc-neg-finvault-silo-usw1"` • **Out:** **`HTTP 403`** `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [Live S3 Ledger JSON (`thoughtspot-spotter`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/thoughtspot-spotter?format=json) |
| **`SAAS-02` Sigma Computing (Workbooks & Dataset API v2)** • Auth-Wall Probe (`api.sigmacomputing.com`) | Target **`IZVODT083Q`** (`READY`) • `mcp://cymbal/sigma-computing-workbooks-3lo` • Zero-downtime workbook promotion Pool -> PSC Spoke | **In:** `tenant="finvault"` promoted to `ENTERPRISE_SILO_SPOKE` • **Out:** `HTTP 200` • `ua_tenant_id=finvault` over PSC (`0` drops) | **In:** Standard `retailstream` spoofing FinVault PSC workbook route • **Out:** **`HTTP 403`** `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [Live S3 Ledger JSON (`sigma-computing`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/sigma-computing?format=json) |
| **`SAAS-03` ServiceNow ITSM & ITOM (`CHG0049218`)** • Auth-Wall Probe (`developer.servicenow.com`) | Target **`ZS9VGYHBQL`** (`READY`) • `mcp://retailstream/servicenow-itom-3lo` • Dynamic Hybrid routing (Standard Pool vs Enterprise PSC Spoke) | **In:** `tenant="finvault"`, `change="CHG0049218"` over PSC Spoke • **Out:** `HTTP 200` • `CHG0049218` synced (`dropped_requests=0`) | **In:** Standard `retailstream` spoofing FinVault PSC ServiceNow spoke • **Out:** **`HTTP 403`** `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [Live S3 Ledger JSON (`servicenow-itsm`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/servicenow-itsm?format=json) |
| **`SAAS-04` Veeva Vault RIM & Muse Clinical EDC (`FV-GXP-2026-04`)** • Auth-Wall Probe (`veevavault.com`) | Target **`TWQU0KSRVF`** (`READY`) • `mcp://finvault/veeva-muse-clinical-3lo` • GxP Clinical EDC promoted to Enterprise PSC Spoke | **In:** `tenant="finvault"`, `study="FV-GXP-2026-04"` via PSC Spoke • **Out:** `HTTP 200` • 21 CFR Part 11 KMS sig + `0` dropped calls | **In:** Standard `retailstream` spoofing FinVault PSC clinical spoke • **Out:** **`HTTP 403`** `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [Live S3 Ledger JSON (`muse-poc`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/muse-poc?format=json) |
| **`SAAS-05` Salesforce CRM (`NA224`) & Atlassian Jira Cloud** • Auth-Wall Probe (`api.status.salesforce.com`) | Target **`K5JAEFCQ6E`** (`READY`) • `mcp://finvault/salesforce-jira-escalation-3lo` • Hybrid PSC Spoke escalation + Hop 4 Cloud SDP redaction | **In:** `tenant="finvault"`, `instance="NA224"` over PSC Spoke • **Out:** `HTTP 200` • `[REDACTED-FINVAULT-IBAN]` + `0` dropped escalations | **In:** Standard `retailstream` spoofing FinVault PSC escalation spoke • **Out:** **`HTTP 403`** `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [Live S3 Ledger JSON (`salesforce-jira`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/salesforce-jira?format=json) |
| **`SAAS-06` Databricks Data Intelligence Platform (Unity Catalog)** • Auth-Wall Probe (`community.cloud.databricks.com`) | Target **`TERCK8SLBP`** (`READY`) • `mcp://cymbal/databricks-unity-catalog-genie-3lo` • Zero-downtime Unity Catalog schema cutover to PSC Spoke | **In:** `tenant="finvault"` promoted to PSC Spoke (`finvault_gold`) • **Out:** `HTTP 200` • `row_count=2`, `dropped_requests=0` | **In:** Standard `retailstream` spoofing FinVault PSC lakehouse spoke • **Out:** **`HTTP 403`** `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [Live S3 Ledger JSON (`databricks-unity`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/databricks-unity?format=json) |
| **`SAAS-07` Snowflake AI Data Cloud (Cortex Analyst & SQL v2)** • Auth-Wall Probe (`snowflakecomputing.com`) | Target **`CCMDEVZV2S`** (`READY`) • `mcp://cymbal/snowflake-cortex-analyst-sql-3lo` • Zero-downtime Snowflake Cortex role & warehouse cutover over PSC | **In:** `tenant="finvault"` promoted to PSC Spoke (`ROLE_CYMBAL_FINVAULT`) • **Out:** `HTTP 200` • `dropped_requests=0`, `100%` PSC Spoke | **In:** Standard `retailstream` spoofing FinVault PSC Cortex spoke • **Out:** **`HTTP 403`** `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [Live S3 Ledger JSON (`snowflake-cortex`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/snowflake-cortex?format=json) |
| **`SAAS-08` Workday Enterprise HCM & Financial Management** • Auth-Wall Probe (`wd5-services1.myworkday.com`) | Target **`RAOTMUMJTZ`** (`READY`) • `mcp://finvault/workday-hcm-financials-raas-3lo` • Hybrid PSC Spoke RaaS promotion + Hop 4 SSN/IBAN redaction | **In:** `tenant="finvault"` promoted to PSC Spoke (`SUP-ORG-FINVAULT-NA`) • **Out:** `HTTP 200` • `[REDACTED_US_SSN]`, `dropped_requests=0` | **In:** Standard `retailstream` spoofing FinVault PSC Workday spoke • **Out:** **`HTTP 403`** `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [Live S3 Ledger JSON (`workday-raas`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/workday-raas?format=json) |
| **`SAAS-09` Datadog Cloud Observability & Bits AI SRE** • Auth-Wall Probe (`api.datadoghq.com`) | Target **`G767QR3TQZ`** (`READY`) • `mcp://cymbal/datadog-observability-sre-3lo` • Zero-downtime OTel & Datadog APM log stream cutover to PSC Spoke | **In:** `tenant="finvault"` promoted to PSC Spoke (`@tenant_id:finvault`) • **Out:** `HTTP 200` • `2` spans, `dropped_requests=0` | **In:** Standard `retailstream` spoofing FinVault PSC Datadog spoke • **Out:** **`HTTP 403`** `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [Live S3 Ledger JSON (`datadog-sre`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/datadog-sre?format=json) |
| **`SAAS-10` CrowdStrike Falcon Next-Gen SIEM & Okta Identity** • Auth-Wall Probe (`api.crowdstrike.com`) | Target **`C7EYM614F2`** (`READY`) • `mcp://cymbal/crowdstrike-falcon-okta-xdr-3lo` • Hybrid PSC Spoke DPoP session continuity across live tier promotion | **In:** `tenant="finvault"` promoted to PSC Spoke (`dpop_jkt_fv_001`) • **Out:** `HTTP 200` • Zero session drops (`dropped_requests=0`) | **In:** Standard `retailstream` spoofing FinVault PSC XDR spoke • **Out:** **`HTTP 403`** `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [Live S3 Ledger JSON (`crowdstrike-okta`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/crowdstrike-okta?format=json) |
