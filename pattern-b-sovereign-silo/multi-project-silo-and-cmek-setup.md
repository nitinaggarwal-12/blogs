# Part 2.2: Setup Multi-Project Silo Demo & Cloud KMS CMEK Keys (Pattern B)

> **Part**: Part 2 - Dedicated Silo Architecture (Pattern B)  
> **Scope**: Provisioning isolated tenant projects (`cymbal-finvault-silo-prod`, `cymbal-retailstream-silo-prod`), Access Context Manager VPC-SC Perimeters, IAM Principal Access Boundaries (PAB), and Cloud KMS Customer-Managed Encryption Keys (CMEK).

---

## 1. Provision Dedicated Tenant Silo Projects

```bash
export ORG_ID="123456789012"
export BILLING_ACCOUNT="01ABCD-23EFGH-45IJKL"
export REGION="us-central1"
export FINVAULT_PROJECT="cymbal-finvault-silo-prod"
export RETAILSTREAM_PROJECT="cymbal-retailstream-silo-prod"

for PROJ in "${FINVAULT_PROJECT}" "${RETAILSTREAM_PROJECT}"; do
  gcloud projects create "${PROJ}" --organization="${ORG_ID}"
  gcloud beta billing projects link "${PROJ}" --billing-account="${BILLING_ACCOUNT}"
  gcloud services enable \
    aiplatform.googleapis.com \
    alloydb.googleapis.com \
    artifactregistry.googleapis.com \
    bigquery.googleapis.com \
    cloudkms.googleapis.com \
    compute.googleapis.com \
    container.googleapis.com \
    discoveryengine.googleapis.com \
    dlp.googleapis.com \
    dns.googleapis.com \
    file.googleapis.com \
    firestore.googleapis.com \
    modelarmor.googleapis.com \
    redis.googleapis.com \
    run.googleapis.com \
    storage.googleapis.com \
    --project="${PROJ}"
done
```

---

## 2. Create Per-Tenant Cloud HSM CMEK Keys & Grant Service Agent IAM

```bash
# Mint Google-managed service agent identities upfront before granting KMS IAM
for SVC in aiplatform.googleapis.com alloydb.googleapis.com container.googleapis.com; do
  gcloud beta services identity create --service="${SVC}" --project="${FINVAULT_PROJECT}"
done

# FinVault Bank CMEK Key Ring, Data-Plane Kill-Switch Key, and Separate GKE etcd Key
gcloud kms keyrings create finvault-sovereign-kr \
  --location="${REGION}" \
  --project="${FINVAULT_PROJECT}"

gcloud kms keys create finvault-silo-cmek \
  --location="${REGION}" \
  --keyring=finvault-sovereign-kr \
  --purpose=encryption \
  --protection-level=hsm \
  --rotation-period="7776000s" \
  --project="${FINVAULT_PROJECT}"

gcloud kms keys create finvault-gke-etcd-cmek \
  --location="${REGION}" \
  --keyring=finvault-sovereign-kr \
  --purpose=encryption \
  --protection-level=hsm \
  --rotation-period="7776000s" \
  --project="${FINVAULT_PROJECT}"

# Grant Gemini / AI Platform, Cloud Run, AlloyDB, and Compute Disk service agents access to the data-plane CMEK key
PROJECT_NUMBER=$(gcloud projects describe "${FINVAULT_PROJECT}" --format="value(projectNumber)")
for SA in \
  "service-${PROJECT_NUMBER}@gcp-sa-aiplatform.iam.gserviceaccount.com" \
  "service-${PROJECT_NUMBER}@gcp-sa-aiplatform-re.iam.gserviceaccount.com" \
  "service-${PROJECT_NUMBER}@gcp-sa-alloydb.iam.gserviceaccount.com" \
  "service-${PROJECT_NUMBER}@compute-system.iam.gserviceaccount.com"; do
  gcloud kms keys add-iam-policy-binding finvault-silo-cmek \
    --location="${REGION}" \
    --keyring=finvault-sovereign-kr \
    --member="serviceAccount:${SA}" \
    --role="roles/cloudkms.cryptoKeyEncrypterDecrypter" \
    --project="${FINVAULT_PROJECT}"
done

# Grant GKE service agent access to the dedicated etcd CMEK key
gcloud kms keys add-iam-policy-binding finvault-gke-etcd-cmek \
  --location="${REGION}" \
  --keyring=finvault-sovereign-kr \
  --member="serviceAccount:service-${PROJECT_NUMBER}@container-engine-robot.iam.gserviceaccount.com" \
  --role="roles/cloudkms.cryptoKeyEncrypterDecrypter" \
  --project="${FINVAULT_PROJECT}"
```

---

## 3. Create & Bind IAM Principal Access Boundary (PAB) Policy

```bash
# `--details-rules` takes a JSON array of rule objects (`effect` only supports `ALLOW` allowlist boundaries)
cat << EOF > /tmp/finvault_pab_rules.json
[
  {
    "description": "Restrict FinVault Agent Runtime and Principals strictly to FinVault Silo Project",
    "resources": [
      "//cloudresourcemanager.googleapis.com/projects/${FINVAULT_PROJECT}"
    ],
    "effect": "ALLOW"
  }
]
EOF

gcloud iam principal-access-boundary-policies create finvault-sovereign-pab \
  --organization="${ORG_ID}" \
  --location=global \
  --display-name="FinVault Dedicated Silo PAB Allowlist" \
  --details-enforcement-version=latest \
  --details-rules=/tmp/finvault_pab_rules.json

# Bind the Org PAB policy onto FinVault's project principal set (project-parented IAM v3 binding)
gcloud iam policy-bindings create finvault-silo-pab-binding \
  --project="${FINVAULT_PROJECT}" \
  --location=global \
  --policy="organizations/${ORG_ID}/locations/global/principalAccessBoundaryPolicies/finvault-sovereign-pab" \
  --policy-kind=principal-access-boundary \
  --target-principal-set="//cloudresourcemanager.googleapis.com/projects/${PROJECT_NUMBER}"
```

---

## 4. Verify Dedicated Silo Controls Locally

Run the 6-check in-memory policy & CMEK revocation state-machine suite (or `examples/pattern-b-sovereign-silo/verify.sh` for live Cloud KMS + BigQuery verification):

```bash
python3 -B pattern-b-sovereign-silo/exfiltration-and-cmek-revocation-tests/run_silo_security_tests.py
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
