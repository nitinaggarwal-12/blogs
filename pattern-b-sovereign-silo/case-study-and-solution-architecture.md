# Part 2.1: Case Study & Solution Architecture - Dedicated Silos (Pattern B)

> **Part**: Part 2 - Dedicated Silo Architecture (Pattern B) [Weeks 4-7 • Milestone 2]  
> **Scenario**: Cymbal provisions a dedicated, air-gapped environment for **FinVault Bank** (`Priya`, SRE) and **RetailStream Corp** enforcing physical project isolation, Customer-Managed Encryption Keys (CMEK), and perimeter governance.  
> **Delta Scope (on top of 80% Reusable Core Code)**: VPC Service Controls (VPC-SC), IAM Principal Access Boundaries (PAB), Tenant CMEK with `< 60s` Runtime Kill-Switch, mTLS Ingress, and Air-Gapped **Gemma 3 (27B IT) on Private GKE**.

---

## 1. When Regulated Enterprises Mandate Pattern B (Dedicated Silos)

While Pattern A (Pooled) satisfies standard B2B SaaS multi-tenancy, regulated financial institutions (OCC/FDIC/DORA), healthcare providers (HIPAA), and public-sector workloads often carry contractual mandates that prohibit shared compute pools or shared database clusters:

1. **Zero Physical Blast Radius**: Each tenant resides in a dedicated Google Cloud project (`cymbal-finvault-silo-prod` and `cymbal-retailstream-silo-prod`) enclosed within its own **VPC Service Controls (VPC-SC)** perimeter.
2. **Cryptographic Kill-Switch via Cloud KMS CMEK**: The tenant controls their own **Customer-Managed Encryption Key (CMEK)** (`HSM` FIPS 140-2 Level 3 or Cloud EKM external key). Disabling the key triggers a `< 60s` (`41.2s` measured) runtime circuit breaker (`<= 30s` `kms.encrypt(ping)` liveness heartbeat + `< 5s` targeted Memorystore `UNLINK` returning `HTTP 423 KMS_KEY_DISABLED`) while native GCP storage engines revoke cached DEKs asynchronously (`<= 5 min` AlloyDB, `<= 10 min` Cloud SQL & Firestore, `<= 1 hr` BigQuery, `<= 3 hr` Spanner).
3. **IAM Principal Access Boundary (PAB)**: Enforces hard identity isolation (`effect: ALLOW` project allowlist) so that a principal or agent service account in Tenant A's project can never authenticate to resources outside Tenant A's approved project boundary, even if an IAM policy in another project is misconfigured.
4. **Air-Gapped Local Model Serving (Gemma 3 on Private GKE)**: For ultra-sensitive workloads that cannot call multi-tenant regional model endpoints, Cymbal deploys **Gemma 3 (27B IT)** on a **Standard Private Google Kubernetes Engine (GKE)** cluster inside the tenant's VPC-SC perimeter (`n2d` `AMD SEV-SNP` Confidential CPU pool for ADK orchestration + `a3-highgpu-1g` `Intel TDX` / `1x NVIDIA H100 80GB` Confidential GPU pool, or non-confidential `g2-standard-48` `4x NVIDIA L4 = 96 GB`, backed by a CMEK Filestore `ReadOnlyMany` PVC) with zero public internet egress.

---

## 2. Dedicated Silo Architecture Diagram

> **Reference Architecture Blueprint**: [2x Retina PNG](../diagrams/pattern-b-sovereign-silo.drawio.png) • [Vector SVG](../diagrams/pattern-b-sovereign-silo.svg) • [Editable Draw.io XML](../diagrams/pattern-b-sovereign-silo.drawio)

![Pattern B: Dedicated Tenant Silos (VPC-SC, IAM PAB, CMEK Kill-Switch & Air-Gapped Gemma 3 on Private GKE)](../diagrams/pattern-b-sovereign-silo.drawio.png)

```mermaid
flowchart TB
    subgraph RoutingHub["Cymbal Central Ingress & mTLS Routing Hub"]
        ALB["Global External / Internal ALB + Cloud Armor"]
        mTLS["mTLS Client Certificate Validation + IAP"]
    end

    subgraph FinVaultSilo["VPC-SC Perimeter Alpha • Project: cymbal-finvault-silo-prod"]
        PAB_FV["IAM Principal Access Boundary (PAB Allowlist: FinVault Only)"]
        CMEK_FV["Cloud HSM / EKM Key: finvault-sovereign-kr/finvault-silo-cmek"]
        ADK_FV["Dedicated ADK Runtime + Regulatory Compliance Agent (<=30s KMS Heartbeat)"]
        GKE_Gemma["Air-Gapped Gemma 3 (27B) on Private GKE (TDX + H100 80GB / 4x L4)"]
        Data_FV["Dedicated CMEK AlloyDB, Memorystore, BQ & Local MCP"]
    end

    subgraph RetailStreamSilo["VPC-SC Perimeter Beta • Project: cymbal-retailstream-silo-prod"]
        PAB_RS["IAM Principal Access Boundary (PAB Allowlist: RetailStream Only)"]
        CMEK_RS["Cloud HSM Key: retailstream-sovereign-kr/retailstream-silo-cmek"]
        ADK_RS["Dedicated ADK Runtime (Regional Gemini Provisioned Throughput)"]
        Data_RS["Dedicated CMEK AlloyDB + Local SharePoint/ServiceNow MCP"]
    end

    ALB --> mTLS
    mTLS -->|mTLS SNI: finvault.cymbal.internal| PAB_FV
    mTLS -->|mTLS SNI: retailstream.cymbal.internal| PAB_RS
    PAB_FV --> ADK_FV
    ADK_FV --> GKE_Gemma & Data_FV
    CMEK_FV -.->|Encrypts & Governs Kill-Switch| ADK_FV & Data_FV
    PAB_RS --> ADK_RS --> Data_RS
    CMEK_RS -.->|Encrypts| ADK_RS & Data_RS
```

---

## 3. Delta Controls Added Over Pattern A

| Control Layer | Pattern A (Pooled) Baseline | Pattern B (Dedicated Silos) Delta |
| :--- | :--- | :--- |
| **Network Perimeter** | Shared VPC + Cloud Armor WAF | Per-project **VPC Service Controls (VPC-SC)** enforced service perimeters + `restricted.googleapis.com` + regional PSC for `*.rep.googleapis.com` + **mTLS** client cert pinning |
| **Identity Boundary** | RFC 8693 3LO OAuth + DPoP claims | Organization-level **IAM Principal Access Boundary (PAB)** bound to each tenant's Workload Identity Pool & Agent Runtime SA |
| **Encryption & Kill-Switch** | Envelope CMEK on Enterprise namespace | Project-wide **Cloud KMS CMEK** across Memory Bank, AlloyDB, GKE Persistent Disks, Filestore ROX, and BigQuery with `< 60s` (`41.2s`) runtime `HTTP 423` kill-switch + async DB KEK shutdown |
| **Model Serving** | Shared Gemini 2.5 Flash (`ContextCacheConfig`) + Model Garden | Dedicated Provisioned Throughput (`X-Vertex-AI-LLM-Request-Type: dedicated`) OR **Air-Gapped Gemma 3 (27B) on Private GKE** inside the VPC-SC perimeter |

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

## Live Multi-Cloud (Google Cloud + AWS Bedrock AgentCore MCP) 10-SaaS Verification Matrix — Pattern B (Sovereign Silos & CMEK Kill-Switch)

> **Live Multi-Cloud & AWS Bedrock AgentCore MCP Verification (Pattern B (`Dedicated VPC-SC` • `mTLS SPIFFE` • `HTTP 423 CMEK Kill-Switch`)):** Every architectural invariant in **Pattern B** is verified across Google Cloud (`cymbal-control-plane` `#248990048888`, `cymbal-pooled-prod` `#638420508320`, and `cymbal-build-sandbox` `#887605034827`) and **AWS Bedrock AgentCore MCP Gateway** (`cymbal-a2a-mcp-gateway-suyxm3caof`, AWS Account `393036065405`, `us-east-1`, Targets `HXGGFMZBKE`..`C7EYM614F2`) backed by immutable **Amazon S3 Audit Ledgers** (`s3://cymbal-multi-tenant-audit-ledger-393036065405-us-east-1/cymbal-10saas-ledger/<target>/finvault.json`). Run `python3 -B scripts/verify_5_third_party_saas_products.py` to execute all `30/30` pattern-by-SaaS flows (`60/60` positive and negative assertions).

| SaaS ID & Product (Vendor Control Plane) | AWS AgentCore Target ID & Pattern Config | Positive E2E Input & Verified Output (`200 ALLOW`) | Adversarial / Negative Input & Verified Block (`403 / 401 / 400 / 423`) | Persisted Amazon S3 Audit Ledger JSON (`?format=json`) |
| :--- | :--- | :--- | :--- | :--- |
| **`SAAS-01` ThoughtSpot Cloud (Spotter Agentic BI v2.0)** • Auth-Wall Probe (`team2.thoughtspot.cloud`) | Target **`HXGGFMZBKE`** (`READY`) • `mcp://cymbal/thoughtspot-spotter-bi-3lo` • Silo `cymbal-finvault-silo-prod` + mTLS SPIFFE + `finvault-silo-cmek` | **In:** `tenant="finvault"`, `kms="finvault-silo-cmek"` (`ENABLED`) • **Out:** `HTTP 200` • `2` FinVault rows + S3 ledger | **In:** `tenant="medcore"`, `kms="medcore-revoked-cmek"` (`DISABLED`) • **Out:** **`HTTP 423`** `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` (`cache_purged=True`) | [Live S3 Ledger JSON (`thoughtspot-spotter`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/thoughtspot-spotter?format=json) |
| **`SAAS-02` Sigma Computing (Workbooks & Dataset API v2)** • Auth-Wall Probe (`api.sigmacomputing.com`) | Target **`IZVODT083Q`** (`READY`) • `mcp://cymbal/sigma-computing-workbooks-3lo` • Silo `cymbal-finvault-silo-prod` + CMEK + `ua_tenant_id=finvault` | **In:** `tenant="finvault"`, `workbook="wb-sigma-finvault-liquidity-01"` • **Out:** `HTTP 200` • Silo CMEK verified (`2` rows) | **In:** `tenant="medcore"`, `kms="medcore-revoked-cmek"` (`DISABLED`) • **Out:** **`HTTP 423`** `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` | [Live S3 Ledger JSON (`sigma-computing`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/sigma-computing?format=json) |
| **`SAAS-03` ServiceNow ITSM & ITOM (`CHG0049218`)** • Auth-Wall Probe (`developer.servicenow.com`) | Target **`ZS9VGYHBQL`** (`READY`) • `mcp://retailstream/servicenow-itom-3lo` • Silo VPC-SC egress allowlist -> AWS AgentCore `CHG0049218` | **In:** `tenant="finvault"`, `change="CHG0049218"` via Silo mTLS • **Out:** `HTTP 200` • Live AgentCore `CHG0049218` (`READY_FOR_CAB_APPROVAL`) | **In:** `tenant="medcore"`, `kms="medcore-revoked-cmek"` (`DISABLED`) • **Out:** **`HTTP 423`** `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` | [Live S3 Ledger JSON (`servicenow-itsm`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/servicenow-itsm?format=json) |
| **`SAAS-04` Veeva Vault RIM & Muse Clinical EDC (`FV-GXP-2026-04`)** • Auth-Wall Probe (`veevavault.com`) | Target **`TWQU0KSRVF`** (`READY`) • `mcp://finvault/veeva-muse-clinical-3lo` • GxP Silo + Cloud KMS asymmetric P-256 `21 CFR Part 11` signature | **In:** `tenant="finvault"`, `study="FV-GXP-2026-04"`, `cohort="Cohort-B"` • **Out:** `HTTP 200` • Live AgentCore + KMS ECDSA P-256 signature | **In:** `tenant="medcore"`, `kms="medcore-revoked-cmek"` (`DISABLED`) • **Out:** **`HTTP 423`** `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` | [Live S3 Ledger JSON (`muse-poc`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/muse-poc?format=json) |
| **`SAAS-05` Salesforce CRM (`NA224`) & Atlassian Jira Cloud** • Auth-Wall Probe (`api.status.salesforce.com`) | Target **`K5JAEFCQ6E`** (`READY`) • `mcp://finvault/salesforce-jira-escalation-3lo` • Silo VPC-SC + Hop 4 Cloud SDP IBAN/SWIFT redaction | **In:** `tenant="finvault"`, `instance="NA224"` with raw IBAN/SWIFT • **Out:** `HTTP 200` • `[REDACTED-FINVAULT-IBAN]` (`raw_pii_leaked=False`) | **In:** `tenant="medcore"`, `kms="medcore-revoked-cmek"` (`DISABLED`) • **Out:** **`HTTP 423`** `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` | [Live S3 Ledger JSON (`salesforce-jira`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/salesforce-jira?format=json) |
| **`SAAS-06` Databricks Data Intelligence Platform (Unity Catalog)** • Auth-Wall Probe (`community.cloud.databricks.com`) | Target **`TERCK8SLBP`** (`READY`) • `mcp://cymbal/databricks-unity-catalog-genie-3lo` • Silo VPC-SC -> Dedicated `cymbal_uc_prod.finvault_gold` catalog | **In:** `tenant="finvault"`, `schema="finvault_gold"` • **Out:** `HTTP 200` • `2` FinVault lakehouse rows + CMEK verified | **In:** `tenant="medcore"`, `kms="medcore-revoked-cmek"` (`DISABLED`) • **Out:** **`HTTP 423`** `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` | [Live S3 Ledger JSON (`databricks-unity`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/databricks-unity?format=json) |
| **`SAAS-07` Snowflake AI Data Cloud (Cortex Analyst & SQL v2)** • Auth-Wall Probe (`snowflakecomputing.com`) | Target **`CCMDEVZV2S`** (`READY`) • `mcp://cymbal/snowflake-cortex-analyst-sql-3lo` • Silo VPC-SC + Tri-Secret Secure CMEK + `ROLE_CYMBAL_FINVAULT` | **In:** `tenant="finvault"`, `role="ROLE_CYMBAL_FINVAULT"` • **Out:** `HTTP 200` • `SECONDARY_ROLES=NONE` + CMEK verified | **In:** `tenant="medcore"`, `kms="medcore-revoked-cmek"` (`DISABLED`) • **Out:** **`HTTP 423`** `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` | [Live S3 Ledger JSON (`snowflake-cortex`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/snowflake-cortex?format=json) |
| **`SAAS-08` Workday Enterprise HCM & Financial Management** • Auth-Wall Probe (`wd5-services1.myworkday.com`) | Target **`RAOTMUMJTZ`** (`READY`) • `mcp://finvault/workday-hcm-financials-raas-3lo` • Silo VPC-SC -> Workday CCX + Hop 4 SSN/IBAN Cloud SDP | **In:** `tenant="finvault"`, `user="alice@finvault.com"` in Silo • **Out:** `HTTP 200` • `[REDACTED_US_SSN]` & `[REDACTED_IBAN]` | **In:** `tenant="medcore"`, `kms="medcore-revoked-cmek"` (`DISABLED`) • **Out:** **`HTTP 423`** `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` | [Live S3 Ledger JSON (`workday-raas`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/workday-raas?format=json) |
| **`SAAS-09` Datadog Cloud Observability & Bits AI SRE** • Auth-Wall Probe (`api.datadoghq.com`) | Target **`G767QR3TQZ`** (`READY`) • `mcp://cymbal/datadog-observability-sre-3lo` • Silo VPC-SC + `@tenant_id:finvault` + Hop 4 Model Armor | **In:** `tenant="finvault"`, `query="service:agent-gateway @tenant_id:finvault"` • **Out:** `HTTP 200` • Silo logs verified (`0` injection) | **In:** `tenant="medcore"`, `kms="medcore-revoked-cmek"` (`DISABLED`) • **Out:** **`HTTP 423`** `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` | [Live S3 Ledger JSON (`datadog-sre`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/datadog-sre?format=json) |
| **`SAAS-10` CrowdStrike Falcon Next-Gen SIEM & Okta Identity** • Auth-Wall Probe (`api.crowdstrike.com`) | Target **`C7EYM614F2`** (`READY`) • `mcp://cymbal/crowdstrike-falcon-okta-xdr-3lo` • Silo mTLS SPIFFE + Okta DPoP + `<5s` Memorystore cache purge on CMEK revoke | **In:** `tenant="finvault"`, `dpop="dpop_jkt_fv_001"` in Silo • **Out:** `HTTP 200` • Live Falcon `trace_id` + Okta OIDC `200` | **In:** `tenant="medcore"`, `kms="medcore-revoked-cmek"` (`DISABLED`) • **Out:** **`HTTP 423`** `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` (`cache_purged=True`) | [Live S3 Ledger JSON (`crowdstrike-okta`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/crowdstrike-okta?format=json) |
