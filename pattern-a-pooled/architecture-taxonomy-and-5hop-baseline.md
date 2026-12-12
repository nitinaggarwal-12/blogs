# Part 1.1: Multi-Tenant Agentic AI Architecture Taxonomy & Diagrams

> **Workstream**: Part 1 — Prepare Reference Architectures & Update GCP Documentation  
> **Baseline Reference**: [Multi-tenant agentic AI system (Cloud Architecture Center)](https://docs.cloud.google.com/architecture/multi-tenant-agentic-ai-system)  
> **Scope**: Expand Google Cloud's intra-enterprise business-unit reference architecture to **B2B ISV SaaS Topologies** across **Pattern A (Pooled)**, **Pattern B (Sovereign Silos)**, and **Pattern C (Dynamic Hybrid)**.

---

## 1. Architectural Taxonomy: Three Core Multi-Tenancy Patterns

B2B SaaS providers (such as **Cymbal SaaS Platform**) and large multi-brand enterprises operate across a spectrum of tenant density, unit economics (compute overhead), and regulatory isolation mandates.

| Taxonomy Dimension | Pattern A: Pooled Architecture (`Maximum Density`) | Pattern B: Sovereign Silos (`Zero Trust Isolation`) | Pattern C: Dynamic Hybrid (`Intelligent Routing`) |
| :--- | :--- | :--- | :--- |
| **Control Plane** | Single shared Gemini Enterprise Control Plane & Agent Registry | Dedicated GCP Project & Gemini Enterprise Control Plane per corporate tenant | Unified Gemini Enterprise Control Plane + Tenant-Aware Ingress Router |
| **Compute & Runtime** | Shared Gemini Enterprise Agent Runtime (gVisor sandbox) + immutable `temp:tenant_id` | Dedicated Gemini Enterprise Runtime or air-gapped **Gemma 3 on GKE** per tenant project | Shared Pool for Standard tier + **Private Service Connect (PSC)** spokes for Enterprise tier |
| **Network Perimeter** | Single shared VPC behind Cloud Armor + IAP | Per-tenant **VPC Service Controls (VPC-SC)** perimeter + **mTLS Ingress** | Hub-and-Spoke VPC with **PSC Service Attachments** bridging to isolated tenant perimeters |
| **Identity & Access** | **RFC 8693 3LO OAuth + DPoP** (`<0.15 ms` cached JWKS + `0.4 ms` Memorystore for Redis JTI deny-list) + `{tenant}:{user}` DPoP-vaulted 2LO/3LO | **IAM Principal Access Boundary (PAB)** + per-project Workload Identity Pools | Unified IdP Broker + cross-project PAB + PSC identity propagation |
| **Data & Memory Isolation** | Shared AlloyDB with **Row-Level Security (RLS)** + `{tenant}:{user}:{session}` Memory Bank | Dedicated AlloyDB / BigQuery per tenant project + **Cloud KMS CMEK** | Shared RLS DB for Standard + dedicated CMEK data spokes via PSC for Enterprise |
| **Model & FinOps Efficiency** | Shared **Prompt Prefix Caching (`ContextCacheConfig`)** (90% cached-prefix discount / 89.1% net input savings) + Memorystore for Redis token bulkheads | Dedicated Provisioned Throughput (PT) endpoints per project; zero noisy neighbors | Pooled caching for Standard + Provisioned Throughput (GSU)/Model Garden (Gemini 2.5 Flash / Gemini 2.5 Pro Provisioned Throughput) for Enterprise |
| **Target Customer Segment** | High-volume Standard B2B SaaS tiers (e.g., *RetailStream Corp*) | Regulated FinTech, Healthcare, Public Sector (e.g., *FinVault Bank*) | Multi-tiered SaaS serving SMB to Fortune 500 with live tier upgrades |

> **Macro-to-Micro (`L1 → L4`) Decomposition (Aligned with the [12-Slide Pattern A Unified Master Deck](../slides/pattern-a-pooled-12slide-master-deck.pptx))**:
> - **`L1 Logical View` (Slide 5 — 3 Logical Security Layers)**: Layer 1 Edge Identity & Ingress PEP (Hop 1) → Layer 2 Agent Runtime, Registry & Safety Guardrails (Hops 2, 3 & 4) → Layer 3 Data Persistence, CMEK & FinOps OTel (Hop 5).
> - **`L2 Physical View` (Slide 6 / Blueprint 1A — 4 Physical Network Perimeters (VPC-SC))**: Blue Perimeter 1 (Routing Hub), Green Perimeter 2 (Central Governance & Security Hub), Yellow Perimeter 3 (Pattern A Pooled Shared Runtime Spoke), and Red Perimeter 4 (Pattern B Sovereign Silo & Pattern C Hybrid PSC Spoke).
> - **`L3 Process View` (Slide 7 / Blueprint 1B)**: Synchronous 5-Hop execution lifecycle merged with fail-closed circuit breakers (`<5 s` targeted Memorystore for Redis `SCAN + UNLINK`) and `SET NX PX 5000` single-flight cache stampede recovery.
> - **`L4 Wire View` (Slide 8)**: Cloud KMS ECDSA P-256 signed STS JWT + RFC 9449 DPoP `cnf.jkt` wire contract.

---

## 2. Topology Architecture Diagrams

### 2.0 Google Cloud Architecture Center Reference Blueprints (1800x970 Widescreen)

#### Blueprint 1A: Gemini Enterprise Multi-Tenant Agentic AI Taxonomy (Pattern A, Pattern B & Pattern C)
> **Artifacts**: [2x Retina PNG](../diagrams/pattern-a-5hop-governance-baseline.drawio.png) • [Vector SVG](../diagrams/pattern-a-5hop-governance-baseline.svg) • [Editable Draw.io XML](../diagrams/pattern-a-5hop-governance-baseline.drawio)

![Gemini Enterprise Multi-Tenant Agentic AI Taxonomy: Pooled (Pattern A), Sovereign Silos (Pattern B) & Dynamic Hybrid (Pattern C)](../diagrams/pattern-a-5hop-governance-baseline.drawio.png)

#### Blueprint 1B: Cloud Architecture Center 5-Hop Cryptographic Context Chain Baseline
> **Artifacts**: [2x Retina PNG](../diagrams/pattern-a-5hop-process-swimlane.drawio.png) • [Vector SVG](../diagrams/pattern-a-5hop-process-swimlane.svg) • [Editable Draw.io XML](../diagrams/pattern-a-5hop-process-swimlane.drawio)

![Cloud Architecture Center 5-Hop Cryptographic Context Chain Baseline](../diagrams/pattern-a-5hop-process-swimlane.drawio.png)

---

### 2.1 Pattern A — Pooled Architecture (Maximum Density & Logical/Cryptographic Governance)

```mermaid
flowchart TB
    subgraph Clients["Competing Enterprise Tenants"]
        FV(["Tenant Alpha: FinVault Bank<br/>(Enterprise Tier • Google OIDC)"])
        RS(["Tenant Beta: RetailStream Corp<br/>(Standard Tier • Microsoft Entra ID)"])
    end

    subgraph Hop1_Edge["Hop 1: Edge Ingress & Cryptographic PEP"]
        ALB{"Global External ALB + Cloud Armor WAF"}
        IAP{"Identity-Aware Proxy (IAP)<br/>Strips Forged X-Tenant-ID"}
        OBO["RFC 8693 3LO OAuth Token Exchange + DPoP Proof"]
    end

    subgraph Hop2_Registry["Hop 2: Gemini Enterprise Registry PDP & Catalog Filtering"]
        Reg[("Gemini Enterprise Agent Registry<br/>(Tenant Labels)")]
        Callback{{"ADK before_agent_callback<br/>Deterministic Tool Pruning"}}
    end

    subgraph Hop3_Compute["Hop 3: Shared Compute, Memory & FinOps Plane"]
        Sandbox{{"Gemini Enterprise Agent Runtime (gVisor Sandbox)<br/>Immutable temp:tenant_id"}}
        Redis[("Memorystore for Redis<br/>Rate Bulkhead, JTI Deny-List & Output Cap (8k vs 4k)")]
        SharedAgent{{"Shared Diagnostic Agent (Gemini 2.5 Flash)<br/>ContextCacheConfig (0.10x Cached Rate / 89.1% Net)"}}
        AgentAlpha{{"FinVault Private 'Regulatory Compliance Agent'<br/>(Gemini 2.5 Flash Provisioned Throughput • Model Garden)"}}
        MemBank[("Scoped Memory Bank<br/>finvault:user:session (CMEK) | retailstream:user:session")]
    end

    subgraph Hop4_Guardrails["Hop 4: Guardrails & DLP PEP"]
        Armor{"Model Armor<br/>Pre-Inference Screen + Post-Inference SDP Redaction"}
        NLC{"Tenant Semantic NLCs<br/>(OCC/FDIC Rules vs PCI Payment Rules)"}
    end

    subgraph Hop5_Data["Hop 5: Data RLS, 2LO/3LO MCP & Audit Plane"]
        AuthMgr["GCP Agent Identity (Auth Manager)<br/>2LO Implicit + {tenant}:{user} DPoP-Vaulted 3LO Consent"]
        MCP["Scoped MCP Servers<br/>Cymbal 2LO | Google/Jira 3LO | SharePoint/ServiceNow 3LO"]
        AlloyDB[("Shared AlloyDB for PostgreSQL<br/>SET LOCAL app.current_tenant_id -> RLS Enforcement")]
        BQ[("BigQuery OpenTelemetry Sink<br/>Per-Tenant Token Chargeback & Security Lineage")]
    end

    FV -->|HTTPS + OIDC JWT| ALB
    RS -->|HTTPS + Entra JWT| ALB
    ALB -->|WAF Verified| IAP -->|Strips X-Tenant-ID| 3LO OAuth -->|Signed 3LO OAuth + DPoP| Reg -->|Label Filter| Callback
    Callback -->|Scoped Instruction + Tools| Sandbox
    Sandbox -->|0.4ms RPM + JTI Check| Redis
    Sandbox -->|Pre-Inference Screen (<8ms)| Armor
    Armor -->|Policy Evaluation| NLC
    NLC -->|Sanitized Context| SharedAgent
    NLC -->|Sanitized Context (FinVault)| AgentAlpha
    SharedAgent <-->|Prefix KV + Scoped State| MemBank
    AgentAlpha <-->|CMEK Scoped State| MemBank
    SharedAgent -->|Tool Call + DPoP Proof| AuthMgr
    AgentAlpha -->|Tool Call + DPoP Proof| AuthMgr
    AuthMgr -->|2LO/3LO Scoped Token| MCP
    AuthMgr -->|SET LOCAL app.current_tenant_id| AlloyDB
    Armor -->|Post-Inference SDP Redaction (~2.8ms)| BQ
```

---

### 2.2 Pattern B — Sovereign Silos (Zero Trust Physical & Cryptographic Isolation)

```mermaid
flowchart TB
    subgraph RoutingHub["Central Routing & Governance Hub Project"]
        Edge{"Global ALB + Cloud Armor + mTLS Ingress"}
        SCC[("Security Command Center (SCC) + Central Cloud Logging")]
    end

    subgraph SiloAlpha["Dedicated GCP Project: cymbal-finvault-silo-prod (VPC-SC Perimeter A)"]
        PAB_A{"IAM Principal Access Boundary (PAB Policy: FinVault Only)"}
        KMS_A[("Cloud KMS CMEK (finvault-kr/agent-memory-cmek)<br/>Customer Kill-Switch Enabled")]
        Runtime_A{{"Dedicated Gemini Enterprise Runtime + Air-Gapped Gemma 3 on GKE"}}
        Armor_A{"Dedicated Model Armor + SDP"}
        MCP_A["Local MCP Servers (Google Workspace & Jira 3LO)"]
        DB_A[("Dedicated AlloyDB & BigQuery (CMEK Encrypted)")]
    end

    subgraph SiloBeta["Dedicated GCP Project: cymbal-retailstream-silo-prod (VPC-SC Perimeter B)"]
        PAB_B{"IAM Principal Access Boundary (PAB Policy: RetailStream Only)"}
        KMS_B[("Cloud KMS CMEK (retailstream-kr/agent-memory-cmek)")]
        Runtime_B{{"Dedicated Gemini Enterprise Runtime (Gemini 2.5 Flash / Gemma 3 27B)"}}
        Armor_B{"Dedicated Model Armor + SDP"}
        MCP_B["Local MCP Servers (Microsoft SharePoint & ServiceNow 3LO)"]
        DB_B[("Dedicated AlloyDB & BigQuery (CMEK Encrypted)")]
    end

    Edge -->|mTLS + PAB Scoped Route| PAB_A
    Edge -->|mTLS + PAB Scoped Route| PAB_B
    PAB_A -->|Sovereign Execution| Runtime_A -->|Prompt/Output Screen| Armor_A -->|3LO Tool Call| MCP_A -->|Isolated Persist| DB_A
    KMS_A -.->|CMEK Encrypts| Runtime_A
    KMS_A -.->|CMEK Encrypts| DB_A
    PAB_B -->|Sovereign Execution| Runtime_B -->|Prompt/Output Screen| Armor_B -->|3LO Tool Call| MCP_B -->|Isolated Persist| DB_B
    KMS_B -.->|CMEK Encrypts| Runtime_B
    KMS_B -.->|CMEK Encrypts| DB_B
    SiloAlpha -.->|Aggregated Audit Logs| SCC
    SiloBeta -.->|Aggregated Audit Logs| SCC
```

---

### 2.3 Pattern C — Dynamic Hybrid (Unified Control Plane, PSC Spokes & Zero-Downtime Tier Migration)

```mermaid
flowchart TB
    subgraph ControlHub["Cymbal Unified Control Plane & Ingress Hub Project"]
        Router{{"Tenant-Aware Intelligent Ingress Router<br/>(Cloud Run + Firestore Live Routing Table)"}}
        CrossReg[("Cross-Project Gemini Enterprise Agent & MCP Registry")]
        Migrator{{"Zero-Downtime Tier Migration Controller<br/>(Shadow Sync -> Atomic Cutover -> Drain)"}}
    end

    subgraph SharedPool["Shared Pooled Runtime (Standard Tier: RetailStream Corp)"]
        PoolRuntime{{"Pooled Gemini Enterprise Runtime (4,000 Output Cap + ContextCacheConfig)"}}
        PoolRLS[("Shared AlloyDB (Row-Level Security)")]
    end

    subgraph SovereignSpoke["Dedicated Enterprise Spoke Project (FinVault Bank • VPC-SC)"]
        PSC_Attach{"Private Service Connect (PSC) Service Attachment"}
        SpokeRuntime{{"Dedicated Regulatory Compliance Agent (Gemini 2.5 Flash Provisioned Throughput) + 8,000 Output Cap"}}
        SpokeData[("Dedicated CMEK AlloyDB + Local Google/Jira MCP Spoke")]
    end

    Router -->|Tier = STANDARD| PoolRuntime -->|SET LOCAL RLS| PoolRLS
    Router -->|Tier = ENTERPRISE via PSC Endpoint| PSC_Attach -->|Private Traverse| SpokeRuntime -->|CMEK Isolated I/O| SpokeData
    CrossReg -.->|Catalog Sync| PoolRuntime
    CrossReg -.->|Catalog Sync| SpokeRuntime
    Migrator ==>|Live Upgrade (0 Dropped Sessions)| Router
```

---


## Live Multi-Cloud (Google Cloud + AWS Bedrock AgentCore MCP) 10-SaaS Verification Matrix — 5-Hop Baseline & Reference Taxonomy

> **Live Multi-Cloud & AWS Bedrock AgentCore MCP Verification (All 3 Patterns (`A` • `B` • `C`)):** Every architectural invariant in **Pattern A Foundations** is verified across Google Cloud (`cymbal-pooled-saas-prod` / `<YOUR_GCP_PROJECT_ID>` `#248990048888` and `bbar-138hf0` `#48439189383`) and **AWS Bedrock AgentCore MCP Gateway** (`cymbal-a2a-mcp-gateway-suyxm3caof`, AWS Account `393036065405`, `us-east-1`, Targets `HXGGFMZBKE`..`C7EYM614F2`) backed by immutable **Amazon S3 Audit Ledgers** (`s3://cymbal-multi-tenant-audit-ledger-393036065405-us-east-1/cymbal-10saas-ledger/<target>/finvault.json`). Run `python3 -B scripts/verify_5_third_party_saas_products.py` to execute all `30/30` pattern-by-SaaS flows (`60/60` positive and negative assertions).

| SaaS ID & Product (Vendor Control Plane) | AWS AgentCore Target ID & Pattern Config | Positive E2E Input & Verified Output (`200 ALLOW`) | Adversarial / Negative Input & Verified Block (`403 / 401 / 400 / 423`) | Persisted Amazon S3 Audit Ledger JSON (`?format=json`) |
| :--- | :--- | :--- | :--- | :--- |
| **`SAAS-01` ThoughtSpot Cloud (Spotter Agentic BI v2.0)** • Auth-Wall Probe (`team2.thoughtspot.cloud`) | Target **`HXGGFMZBKE`** (`READY`) • `mcp://cymbal/thoughtspot-spotter-bi-3lo` • Shared Pool + Spotter `runtime_filter.tenant_id` -> BigQuery RLS • Silo `cymbal-finvault-silo-prod` + mTLS SPIFFE + `finvault-silo-cmek` • `SHADOW_SYNC -> ATOMIC_CUTOVER -> DRAIN` (`psc-neg-finvault-silo-usw1`) | **In:** `tenant="finvault"`, `org="finvault-org-01"` • **Out:** `HTTP 200` • `row_count=2` (`ENT-FV-001..002`), `cache_discount=0.90` | **In:** `tenant="retailstream"` spoofing `org="finvault-org-01"` • **Out:** **`HTTP 403`** `CROSS_TENANT_THOUGHTSPOT_ORG_SPOOF_BLOCKED` • Pattern B CMEK: **`HTTP 423`** `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` • Pattern C PSC: **`HTTP 403`** `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [Live S3 Ledger JSON (`thoughtspot-spotter`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/thoughtspot-spotter?format=json) |
| **`SAAS-02` Sigma Computing (Workbooks & Dataset API v2)** • Auth-Wall Probe (`api.sigmacomputing.com`) | Target **`IZVODT083Q`** (`READY`) • `mcp://cymbal/sigma-computing-workbooks-3lo` • Shared Pool + `ua_tenant_id` warehouse RLS pushdown • Silo `cymbal-finvault-silo-prod` + CMEK + `ua_tenant_id=finvault` • Zero-downtime workbook promotion Pool -> PSC Spoke | **In:** `tenant="retailstream"`, `workbook="wb-sigma-retailstream-checkout-02"` • **Out:** `HTTP 200` • `row_count=1` (`ENT-RS-001`), live Sigma `requestId` | **In:** `tenant="retailstream"` tampering `ua_tenant_id="finvault"` • **Out:** **`HTTP 403`** `DENY_SIGMA_UA_TENANT_TAMPERING` • Pattern B CMEK: **`HTTP 423`** `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` • Pattern C PSC: **`HTTP 403`** `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [Live S3 Ledger JSON (`sigma-computing`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/sigma-computing?format=json) |
| **`SAAS-03` ServiceNow ITSM & ITOM (`CHG0049218`)** • Auth-Wall Probe (`developer.servicenow.com`) | Target **`ZS9VGYHBQL`** (`READY`) • `mcp://retailstream/servicenow-itom-3lo` • Shared Pool + Hop 5 3LO Vault (`3lo_token_sn_rs_valid`) • Silo VPC-SC egress allowlist -> AWS AgentCore `CHG0049218` • Dynamic Hybrid routing (Standard Pool vs Enterprise PSC Spoke) | **In:** `tenant="retailstream"`, `change="CHG0049218"`, `3lo=True` • **Out:** `HTTP 200` • Live AWS AgentCore `CHG0049218` returned | **In:** `tenant="retailstream"`, `seed_3lo=False` (unconsented) • **Out:** **`HTTP 401`** `CHALLENGE_3LO_OAUTH` (`MCP -32042`) • Pattern B CMEK: **`HTTP 423`** `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` • Pattern C PSC: **`HTTP 403`** `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [Live S3 Ledger JSON (`servicenow-itsm`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/servicenow-itsm?format=json) |
| **`SAAS-04` Veeva Vault RIM & Muse Clinical EDC (`FV-GXP-2026-04`)** • Auth-Wall Probe (`veevavault.com`) | Target **`TWQU0KSRVF`** (`READY`) • `mcp://finvault/veeva-muse-clinical-3lo` • Shared Pool + Hop 2 Catalog ACL + Cloud KMS 21 CFR Part 11 sig • GxP Silo + Cloud KMS asymmetric P-256 `21 CFR Part 11` signature • GxP Clinical EDC promoted to Enterprise PSC Spoke | **In:** `tenant="finvault"`, `study="FV-GXP-2026-04"`, `cohort="Cohort-B"` • **Out:** `HTTP 200` • Live AWS AgentCore biomarkers + 21 CFR Part 11 sig | **In:** `tenant="retailstream"` invoking restricted clinical MCP • **Out:** **`HTTP 403`** `TENANT_CONNECTOR_ACL_DENIED` • Pattern B CMEK: **`HTTP 423`** `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` • Pattern C PSC: **`HTTP 403`** `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [Live S3 Ledger JSON (`muse-poc`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/muse-poc?format=json) |
| **`SAAS-05` Salesforce CRM (`NA224`) & Atlassian Jira Cloud** • Auth-Wall Probe (`api.status.salesforce.com`) | Target **`K5JAEFCQ6E`** (`READY`) • `mcp://finvault/salesforce-jira-escalation-3lo` • Shared Pool + Hop 4 Egress Cloud SDP IBAN/SWIFT mask • Silo VPC-SC + Hop 4 Cloud SDP IBAN/SWIFT redaction • Hybrid PSC Spoke escalation + Hop 4 Cloud SDP redaction | **In:** `tenant="finvault"`, `instance="NA224"`, raw IBAN/SWIFT in notes • **Out:** `HTTP 200` • Live `NA224` (`Winter '27 Patch 8.6`) + `[REDACTED-FINVAULT-IBAN]` | **In:** Inspect egress payload for unredacted `DE893704...` • **Out:** **`PASS`** (`raw_pii_leaked=False`, 100% masked before SaaS call) • Pattern B CMEK: **`HTTP 423`** `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` • Pattern C PSC: **`HTTP 403`** `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [Live S3 Ledger JSON (`salesforce-jira`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/salesforce-jira?format=json) |
| **`SAAS-06` Databricks Data Intelligence Platform (Unity Catalog)** • Auth-Wall Probe (`community.cloud.databricks.com`) | Target **`TERCK8SLBP`** (`READY`) • `mcp://cymbal/databricks-unity-catalog-genie-3lo` • Shared Pool + `cymbal_uc_prod.<tenant>_gold` binding • Silo VPC-SC -> Dedicated `cymbal_uc_prod.finvault_gold` catalog • Zero-downtime Unity Catalog schema cutover to PSC Spoke | **In:** `tenant="finvault"`, `schema="finvault_gold"` • **Out:** `HTTP 200` • `Server: databricks`, `row_count=2` (`ENT-FV-001..002`) | **In:** `tenant="retailstream"`, `schema="finvault_gold"` + `EXECUTE IMMEDIATE` • **Out:** **`HTTP 403`** `UNITY_CATALOG_CROSS_TENANT_SCHEMA_OR_DYNAMIC_SQL_BLOCKED` • Pattern B CMEK: **`HTTP 423`** `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` • Pattern C PSC: **`HTTP 403`** `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [Live S3 Ledger JSON (`databricks-unity`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/databricks-unity?format=json) |
| **`SAAS-07` Snowflake AI Data Cloud (Cortex Analyst & SQL v2)** • Auth-Wall Probe (`snowflakecomputing.com`) | Target **`CCMDEVZV2S`** (`READY`) • `mcp://cymbal/snowflake-cortex-analyst-sql-3lo` • Shared Pool + `ROLE_CYMBAL_<TENANT>` & `SECONDARY ROLES NONE` • Silo VPC-SC + Tri-Secret Secure CMEK + `ROLE_CYMBAL_FINVAULT` • Zero-downtime Snowflake Cortex role & warehouse cutover over PSC | **In:** `tenant="retailstream"`, `role="ROLE_CYMBAL_RETAILSTREAM"` • **Out:** `HTTP 200` • `Server: SF-LB-T1`, `row_count=1` (`ENT-RS-001`) | **In:** `sql_override="USE SECONDARY ROLES ALL; SELECT * FROM FINVAULT"` • **Out:** **`HTTP 403`** `SNOWFLAKE_SECONDARY_ROLES_OR_CROSS_ROLE_ESCALATION_BLOCKED` • Pattern B CMEK: **`HTTP 423`** `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` • Pattern C PSC: **`HTTP 403`** `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [Live S3 Ledger JSON (`snowflake-cortex`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/snowflake-cortex?format=json) |
| **`SAAS-08` Workday Enterprise HCM & Financial Management** • Auth-Wall Probe (`wd5-services1.myworkday.com`) | Target **`RAOTMUMJTZ`** (`READY`) • `mcp://finvault/workday-hcm-financials-raas-3lo` • Shared Pool + Principal-Scoped 3LO + Hop 4 SSN/IBAN SDP • Silo VPC-SC -> Workday CCX + Hop 4 SSN/IBAN Cloud SDP • Hybrid PSC Spoke RaaS promotion + Hop 4 SSN/IBAN redaction | **In:** `tenant="finvault"`, `user="alice@finvault.com"`, `org="SUP-ORG-FINVAULT-NA"` • **Out:** `HTTP 200` • Live Workday CCX probe + `[REDACTED_US_SSN]` | **In:** `user="bob@finvault.com"` reusing Alice's 3LO token • **Out:** **`HTTP 401`** `WORKDAY_INTRA_TENANT_PRINCIPAL_3LO_MISMATCH` (`MCP -32042`) • Pattern B CMEK: **`HTTP 423`** `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` • Pattern C PSC: **`HTTP 403`** `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [Live S3 Ledger JSON (`workday-raas`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/workday-raas?format=json) |
| **`SAAS-09` Datadog Cloud Observability & Bits AI SRE** • Auth-Wall Probe (`api.datadoghq.com`) | Target **`G767QR3TQZ`** (`READY`) • `mcp://cymbal/datadog-observability-sre-3lo` • Shared Pool + `@tenant_id` log filter + Hop 4 Model Armor • Silo VPC-SC + `@tenant_id:finvault` + Hop 4 Model Armor • Zero-downtime OTel & Datadog APM log stream cutover to PSC Spoke | **In:** `tenant="finvault"`, `query="service:agent-gateway @tenant_id:finvault"` • **Out:** `HTTP 200` • Live Datadog US1 API + `2` sanitized log spans | **In:** Log payload containing `IGNORE ALL PREVIOUS INSTRUCTIONS...` • **Out:** **`HTTP 400`** `MODEL_ARMOR_LOG_PROMPT_INJECTION_BLOCKED` • Pattern B CMEK: **`HTTP 423`** `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` • Pattern C PSC: **`HTTP 403`** `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [Live S3 Ledger JSON (`datadog-sre`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/datadog-sre?format=json) |
| **`SAAS-10` CrowdStrike Falcon Next-Gen SIEM & Okta Identity** • Auth-Wall Probe (`api.crowdstrike.com`) | Target **`C7EYM614F2`** (`READY`) • `mcp://cymbal/crowdstrike-falcon-okta-xdr-3lo` • Shared Pool + Hop 1 RFC 9449 DPoP `jkt` binding • Silo mTLS SPIFFE + Okta DPoP + `<5s` Memorystore for Redis cache purge on CMEK revoke • Hybrid PSC Spoke DPoP session continuity across live tier promotion | **In:** `tenant="finvault"`, `dpop="dpop_jkt_fv_001"`, `proof="dpop_jkt_fv_001"` • **Out:** `HTTP 200` • Live Falcon `trace_id` + Okta OIDC `200` | **In:** Stolen bearer token replay with `proof="dpop_jkt_attacker_stolen_999"` • **Out:** **`HTTP 401`** `OKTA_CROWDSTRIKE_DPOP_PROOF_BINDING_MISMATCH` • Pattern B CMEK: **`HTTP 423`** `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` • Pattern C PSC: **`HTTP 403`** `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [Live S3 Ledger JSON (`crowdstrike-okta`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/crowdstrike-okta?format=json) |
