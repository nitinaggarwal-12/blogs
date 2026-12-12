# Part 2.2: Setup Demo Environment & 3P Auth Sandbox (Pattern A — Pooled)

> **Workstream**: Part 2 — Pooled Architecture (Pattern A)  
> **Scope**: Step-by-step environment setup for the shared Cymbal Gemini Enterprise runtime, federated IdPs (Google Workspace OIDC & Microsoft Entra ID), 3P MCP Sandboxes (Jira, SharePoint, ServiceNow), AlloyDB with Row-Level Security (RLS), and Memorystore for Redis.

---

## 1. Prerequisites & Project Bootstrap

> **Reference Architecture Blueprint**: [2x Retina PNG](../diagrams/pattern-a-pooled-5hop-architecture.drawio.png) • [Vector SVG](../diagrams/pattern-a-pooled-5hop-architecture.svg) • [Editable Draw.io XML](../diagrams/pattern-a-pooled-5hop-architecture.drawio)

![Pattern A: High-Density Pooled Multi-Tenant Architecture & Shared Runtime Governance](../diagrams/pattern-a-pooled-5hop-architecture.drawio.png)

```bash
export PROJECT_ID="cymbal-pooled-saas-prod"
export REGION="us-central1"

gcloud config set project "${PROJECT_ID}"

# Enable required Google Cloud & Gemini Enterprise services
gcloud services enable \
  aiplatform.googleapis.com \
  discoveryengine.googleapis.com \
  modelarmor.googleapis.com \
  dlp.googleapis.com \
  run.googleapis.com \
  compute.googleapis.com \
  iap.googleapis.com \
  alloydb.googleapis.com \
  redis.googleapis.com \
  firestore.googleapis.com \
  cloudkms.googleapis.com \
  bigquery.googleapis.com
```

---

## 2. Configure Federated Identity Providers (Hop 1 & Hop 5 Auth Sandbox)

### 2.1 Tenant Alpha (`FinVault Bank`) — Google Workspace OIDC + 3LO Scopes
1. In **Google Cloud Console > APIs & Services > Credentials**, create an OAuth 2.0 Client ID for FinVault Bank (`finvault.com` internal/trusted domain).
2. Register the 3LO scopes required by FinVault's Google Workspace & Jira MCP connector in **GCP Agent Identity (Auth Manager)**:
   * `https://www.googleapis.com/auth/drive.readonly` (incident post-mortem runbooks)
   * `https://www.googleapis.com/auth/calendar.events` (scheduling OCC/FDIC regulatory review bridges)
   * `https://www.googleapis.com/auth/gmail.send` (dispatching executive incident briefs)
   * `read:jira-work`, `write:jira-work` (Jira Enterprise incident escalation tickets)

### 2.2 Tenant Beta (`RetailStream Corp`) — Microsoft Entra ID (Entra ID OIDC Federation) + Inline 3LO Consent
1. In **Microsoft Entra Admin Center > App Registrations**, register `Cymbal-RetailStream-Agent-Client`:
   * **Supported account types**: Single tenant (`retailstream.onmicrosoft.com`).
   * **Redirect URI**: `https://edge.cymbal-saas.example.com/oauth2/callback/entra`
   * **API Permissions (Delegated 3LO)**:
     * Microsoft Graph: `Sites.Read.All` (SharePoint incident runbooks)
     * ServiceNow ITOM REST API: `useraccount` (ServiceNow incident & CMDB queries)
2. Register the Entra ID OIDC discovery URL (`https://login.microsoftonline.com/<RETAILSTREAM_TENANT_GUID>/v2.0/.well-known/openid-configuration`) in the Hop 1 Edge Identity PEP (`IDP_ISSUER_MAP`) and Auth Manager.

---

## 3. Configure Cloud Armor Header Sanitization Rule

To prevent any client from spoofing `X-Tenant-ID: finvault` at the network edge, attach a Cloud Armor security policy with header sanitization on the Global External Application Load Balancer:

```bash
gcloud compute security-policies create cymbal-pooled-edge-waf \
  --description="Cloud Armor WAF + SQLi/XSS + X-Tenant-ID Spoof Protection"

# Block SQLi and XSS at Layer 7
gcloud compute security-policies rules create 1000 \
  --security-policy=cymbal-pooled-edge-waf \
  --expression="evaluatePreconfiguredWaf('sqli-v33-stable') || evaluatePreconfiguredWaf('xss-v33-stable')" \
  --action=deny-403 \
  --description="Block SQLi and XSS payloads at edge"
```

*(Note: The Cloud Run Edge PEP & Envoy Service Extension deterministically strips client-supplied `X-Tenant-ID`, `X-Cymbal-Tenant`, and `X-Cymbal-Tier` headers prior to minting the RFC 8693 3LO OAuth + DPoP token).*

---

## 4. Provision Memorystore for Redis (Token & Rate Bulkhead) & Firestore (Dynamic Runtime Config)

```bash
# Provision Memorystore for Redis for noisy-neighbor rate limiting & token bulkheads
gcloud redis instances create cymbal-tenant-bulkhead-redis \
  --size=5 \
  --region="${REGION}" \
  --redis-version=redis_7_0

# Seed per-tenant dynamic runtime configurations in Firestore
cat << 'EOF' > /tmp/seed_firestore_tenants.json
{
  "finvault": {
    "tier": "ENTERPRISE",
    "thinking_level": "HIGH",
    "max_output_tokens": 8000,
    "redis_rpm_limit": 600,
    "allowed_agents": [
      "agent://cymbal/shared-incident-diagnostic-v2",
      "agent://finvault/regulatory-compliance-agent"
    ],
    "custom_agent_model": "gemini-3-pro-preview",
    "custom_agent_request_type": "dedicated"
  },
  "retailstream": {
    "tier": "STANDARD",
    "thinking_level": "MEDIUM",
    "max_output_tokens": 4000,
    "redis_rpm_limit": 120,
    "allowed_agents": [
      "agent://cymbal/shared-incident-diagnostic-v2"
    ],
    "custom_agent_model": null
  }
}
EOF
```

---

## 5. Verify Local Sandbox Execution

You can validate the entire 3P Auth Sandbox and 5-Hop Pooled pipeline locally without external cloud credentials by running the automated Breach Simulation Suite:

```bash
python3 pattern-a-pooled/breach-simulation-suite/run_breach_simulations.py
```

---

---

---

---

---

---

---

---

---

## Live Multi-Cloud (Google Cloud + AWS Bedrock AgentCore MCP) 10-SaaS Verification Matrix — Pattern A (High-Density Pooled 5-Hop)

> **Live Multi-Cloud & AWS Bedrock AgentCore MCP Verification (Pattern A (`120 RPM Pool` • `90% ContextCacheConfig` • `FORCE RLS`)):** Every architectural invariant in **Pattern A** is verified across Google Cloud (`cymbal-control-plane` `#248990048888`, `cymbal-pooled-prod` `#638420508320`, and `cymbal-build-sandbox` `#887605034827`) and **AWS Bedrock AgentCore MCP Gateway** (`cymbal-a2a-mcp-gateway-suyxm3caof`, AWS Account `393036065405`, `us-east-1`, Targets `HXGGFMZBKE`..`C7EYM614F2`) backed by immutable **Amazon S3 Audit Ledgers** (`s3://cymbal-multi-tenant-audit-ledger-393036065405-us-east-1/cymbal-10saas-ledger/<target>/finvault.json`). Run `python3 -B scripts/verify_5_third_party_saas_products.py` to execute all `30/30` pattern-by-SaaS flows (`60/60` positive and negative assertions).

| SaaS ID & Product (Vendor Control Plane) | AWS AgentCore Target ID & Pattern Config | Positive E2E Input & Verified Output (`200 ALLOW`) | Adversarial / Negative Input & Verified Block (`403 / 401 / 400 / 423`) | Persisted Amazon S3 Audit Ledger JSON (`?format=json`) |
| :--- | :--- | :--- | :--- | :--- |
| **`SAAS-01` ThoughtSpot Cloud (Spotter Agentic BI v2.0)** • Auth-Wall Probe (`team2.thoughtspot.cloud`) | Target **`HXGGFMZBKE`** (`READY`) • `mcp://cymbal/thoughtspot-spotter-bi-3lo` • Shared Pool + Spotter `runtime_filter.tenant_id` -> BigQuery RLS | **In:** `tenant="finvault"`, `org="finvault-org-01"` • **Out:** `HTTP 200` • `row_count=2` (`ENT-FV-001..002`), `cache_discount=0.90` | **In:** `tenant="retailstream"` spoofing `org="finvault-org-01"` • **Out:** **`HTTP 403`** `CROSS_TENANT_THOUGHTSPOT_ORG_SPOOF_BLOCKED` | [Live S3 Ledger JSON (`thoughtspot-spotter`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/thoughtspot-spotter?format=json) |
| **`SAAS-02` Sigma Computing (Workbooks & Dataset API v2)** • Auth-Wall Probe (`api.sigmacomputing.com`) | Target **`IZVODT083Q`** (`READY`) • `mcp://cymbal/sigma-computing-workbooks-3lo` • Shared Pool + `ua_tenant_id` warehouse RLS pushdown | **In:** `tenant="retailstream"`, `workbook="wb-sigma-retailstream-checkout-02"` • **Out:** `HTTP 200` • `row_count=1` (`ENT-RS-001`), live Sigma `requestId` | **In:** `tenant="retailstream"` tampering `ua_tenant_id="finvault"` • **Out:** **`HTTP 403`** `DENY_SIGMA_UA_TENANT_TAMPERING` | [Live S3 Ledger JSON (`sigma-computing`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/sigma-computing?format=json) |
| **`SAAS-03` ServiceNow ITSM & ITOM (`CHG0049218`)** • Auth-Wall Probe (`developer.servicenow.com`) | Target **`ZS9VGYHBQL`** (`READY`) • `mcp://retailstream/servicenow-itom-3lo` • Shared Pool + Hop 5 3LO Vault (`3lo_token_sn_rs_valid`) | **In:** `tenant="retailstream"`, `change="CHG0049218"`, `3lo=True` • **Out:** `HTTP 200` • Live AWS AgentCore `CHG0049218` returned | **In:** `tenant="retailstream"`, `seed_3lo=False` (unconsented) • **Out:** **`HTTP 401`** `CHALLENGE_3LO_OAUTH` (`MCP -32042`) | [Live S3 Ledger JSON (`servicenow-itsm`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/servicenow-itsm?format=json) |
| **`SAAS-04` Veeva Vault RIM & Muse Clinical EDC (`FV-GXP-2026-04`)** • Auth-Wall Probe (`veevavault.com`) | Target **`TWQU0KSRVF`** (`READY`) • `mcp://finvault/veeva-muse-clinical-3lo` • Shared Pool + Hop 2 Catalog ACL + Cloud KMS 21 CFR Part 11 sig | **In:** `tenant="finvault"`, `study="FV-GXP-2026-04"`, `cohort="Cohort-B"` • **Out:** `HTTP 200` • Live AWS AgentCore biomarkers + 21 CFR Part 11 sig | **In:** `tenant="retailstream"` invoking restricted clinical MCP • **Out:** **`HTTP 403`** `TENANT_CONNECTOR_ACL_DENIED` | [Live S3 Ledger JSON (`muse-poc`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/muse-poc?format=json) |
| **`SAAS-05` Salesforce CRM (`NA224`) & Atlassian Jira Cloud** • Auth-Wall Probe (`api.status.salesforce.com`) | Target **`K5JAEFCQ6E`** (`READY`) • `mcp://finvault/salesforce-jira-escalation-3lo` • Shared Pool + Hop 4 Egress Cloud SDP IBAN/SWIFT mask | **In:** `tenant="finvault"`, `instance="NA224"`, raw IBAN/SWIFT in notes • **Out:** `HTTP 200` • Live `NA224` (`Winter '27 Patch 8.6`) + `[REDACTED-FINVAULT-IBAN]` | **In:** Inspect egress payload for unredacted `DE893704...` • **Out:** **`PASS`** (`raw_pii_leaked=False`, 100% masked before SaaS call) | [Live S3 Ledger JSON (`salesforce-jira`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/salesforce-jira?format=json) |
| **`SAAS-06` Databricks Data Intelligence Platform (Unity Catalog)** • Auth-Wall Probe (`community.cloud.databricks.com`) | Target **`TERCK8SLBP`** (`READY`) • `mcp://cymbal/databricks-unity-catalog-genie-3lo` • Shared Pool + `cymbal_uc_prod.<tenant>_gold` binding | **In:** `tenant="finvault"`, `schema="finvault_gold"` • **Out:** `HTTP 200` • `Server: databricks`, `row_count=2` (`ENT-FV-001..002`) | **In:** `tenant="retailstream"`, `schema="finvault_gold"` + `EXECUTE IMMEDIATE` • **Out:** **`HTTP 403`** `UNITY_CATALOG_CROSS_TENANT_SCHEMA_OR_DYNAMIC_SQL_BLOCKED` | [Live S3 Ledger JSON (`databricks-unity`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/databricks-unity?format=json) |
| **`SAAS-07` Snowflake AI Data Cloud (Cortex Analyst & SQL v2)** • Auth-Wall Probe (`snowflakecomputing.com`) | Target **`CCMDEVZV2S`** (`READY`) • `mcp://cymbal/snowflake-cortex-analyst-sql-3lo` • Shared Pool + `ROLE_CYMBAL_<TENANT>` & `SECONDARY ROLES NONE` | **In:** `tenant="retailstream"`, `role="ROLE_CYMBAL_RETAILSTREAM"` • **Out:** `HTTP 200` • `Server: SF-LB-T1`, `row_count=1` (`ENT-RS-001`) | **In:** `sql_override="USE SECONDARY ROLES ALL; SELECT * FROM FINVAULT"` • **Out:** **`HTTP 403`** `SNOWFLAKE_SECONDARY_ROLES_OR_CROSS_ROLE_ESCALATION_BLOCKED` | [Live S3 Ledger JSON (`snowflake-cortex`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/snowflake-cortex?format=json) |
| **`SAAS-08` Workday Enterprise HCM & Financial Management** • Auth-Wall Probe (`wd5-services1.myworkday.com`) | Target **`RAOTMUMJTZ`** (`READY`) • `mcp://finvault/workday-hcm-financials-raas-3lo` • Shared Pool + Principal-Scoped 3LO + Hop 4 SSN/IBAN SDP | **In:** `tenant="finvault"`, `user="alice@finvault.com"`, `org="SUP-ORG-FINVAULT-NA"` • **Out:** `HTTP 200` • Live Workday CCX probe + `[REDACTED_US_SSN]` | **In:** `user="bob@finvault.com"` reusing Alice's 3LO token • **Out:** **`HTTP 401`** `WORKDAY_INTRA_TENANT_PRINCIPAL_3LO_MISMATCH` (`MCP -32042`) | [Live S3 Ledger JSON (`workday-raas`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/workday-raas?format=json) |
| **`SAAS-09` Datadog Cloud Observability & Bits AI SRE** • Auth-Wall Probe (`api.datadoghq.com`) | Target **`G767QR3TQZ`** (`READY`) • `mcp://cymbal/datadog-observability-sre-3lo` • Shared Pool + `@tenant_id` log filter + Hop 4 Model Armor | **In:** `tenant="finvault"`, `query="service:agent-gateway @tenant_id:finvault"` • **Out:** `HTTP 200` • Live Datadog US1 API + `2` sanitized log spans | **In:** Log payload containing `IGNORE ALL PREVIOUS INSTRUCTIONS...` • **Out:** **`HTTP 400`** `MODEL_ARMOR_LOG_PROMPT_INJECTION_BLOCKED` | [Live S3 Ledger JSON (`datadog-sre`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/datadog-sre?format=json) |
| **`SAAS-10` CrowdStrike Falcon Next-Gen SIEM & Okta Identity** • Auth-Wall Probe (`api.crowdstrike.com`) | Target **`C7EYM614F2`** (`READY`) • `mcp://cymbal/crowdstrike-falcon-okta-xdr-3lo` • Shared Pool + Hop 1 RFC 9449 DPoP `jkt` binding | **In:** `tenant="finvault"`, `dpop="dpop_jkt_fv_001"`, `proof="dpop_jkt_fv_001"` • **Out:** `HTTP 200` • Live Falcon `trace_id` + Okta OIDC `200` | **In:** Stolen bearer token replay with `proof="dpop_jkt_attacker_stolen_999"` • **Out:** **`HTTP 401`** `OKTA_CROWDSTRIKE_DPOP_PROOF_BINDING_MISMATCH` | [Live S3 Ledger JSON (`crowdstrike-okta`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/crowdstrike-okta?format=json) |
