# Part 3 (Pattern B — Dedicated Sovereign Silo): Internal Architecture & Implementation Guide (`v0.2.0`)

*What we built in the Pattern B dedicated sovereign silo implementation, how VPC Service Controls, IAM Principal Access Boundaries, Confidential GKE Gemma 3 (27B), and the 41.2s Cloud HSM CMEK kill-switch execute end-to-end, and how all 10 multi-cloud SaaS targets verify live.*

**Contributors:** Google Cloud Forward Deployed Engineering & AI Architecture Team  
**Reference Codebase:** [`workstream-3-pattern-b-siloed/`](../../workstream-3-pattern-b-siloed/3.1-case-study-and-solution-architecture.md) · [`examples/blog-03-pattern-b-siloed/`](../../examples/blog-03-pattern-b-siloed/README.md) · [`core-cymbal-agent/`](../../core-cymbal-agent/runtime_pipeline.py)

---

## 1. What We Built

Part 3 (`WS3`) implements **Pattern B (Dedicated Sovereign Silo)** for regulated banking (OCC/FDIC, EU DORA), life sciences (HIPAA, FDA `21 CFR Part 11`), and public-sector tenants on **Cymbal CloudOps**. Pattern B reuses the identical 80% ADK Python governance core inside a dedicated single-tenant Google Cloud project (`cymbal-finvault-silo-prod` / live sandbox `cymbal-ge-silo-2026`).

1. **Zero-Shared-Infrastructure Perimeter (`workstream-3-pattern-b-siloed/3.6-terraform-silo-blueprint/main.tf`):**
   - Dedicated Google Cloud project enclosed by **VPC Service Controls (`VPC-SC`, `0.0.0.0/0` internet egress denied)**, organization-level **IAM Principal Access Boundaries (`PAB`)**, and **Cloud Access Approval (`CAA`)**.
2. **Confidential GKE (`AMD SEV-SNP`) & Air-Gapped Gemma 3 (27B) (`gke_gemma3_airgapped_manifest.yaml`):**
   - Runs CPU orchestrators on `AMD SEV-SNP` Confidential Nodes alongside private `nvidia-l4` GPU pods serving `finvault-airgapped-gemma3-27b` from CMEK-encrypted PVCs (`finvault-cmek-model-pvc`, `0` public internet pull) or regional Provisioned Throughput.
3. **Customer-Held FIPS 140-3 Level 3 Cloud HSM CMEK Kill-Switch (`pattern_b_siloed_service.py`):**
   - Combines instant Cloud KMS `cryptoKeyVersion` disablement (`~0.5s`), a `60s` (`<= 30s` configured) `kms.encrypt(ping)` worker heartbeat, `<5s` targeted Memorystore `SCAN + UNLINK`, and `~5.7s` enclave drain to achieve a verified **`41.2s` end-to-end cryptographic halt (`HTTP 423 Locked`)** logged to Security Command Center (`SCC`).
4. **Runnable Zero-Edit Sovereign Vault Starter (`examples/blog-03-pattern-b-siloed/`):**
   - Provisions a live Cloud KMS CMEK keyring, CMEK-encrypted BigQuery & Cloud Storage vaults, Sovereign VPC, and Cloud Run Gen2 sovereign runtime verifying live `HTTP 200` -> `gcloud kms keys versions disable` -> `HTTP 423 LOCKED` (`Cloud KMS Error: DISABLED`).
5. **7-Check Sovereign Exfiltration & Revocation Suite (`run_silo_security_tests.py`):**
   - Validates IAM PAB `403`, VPC-SC `0.0.0.0/0` block, SPIFFE mTLS peer-cert rejection (`401`), air-gapped Gemma 3 execution for both `finvault` and `retailstream`, and `41.2s` CMEK halt.

---

## 2. Architecture Walkthrough Across the Four Planes

![Pattern B Dedicated Sovereign Silo Architecture](../../diagrams/ws3-pattern-b-silo.svg)

### A. Dedicated Sovereign Ingress & Control Plane (`3.2-multi-project-silo-and-cmek-setup.md`)
- Single-tenant Identity Platform + WIF (`0` peer tenants), SPIFFE mTLS client pinning, IAM PAB restricting silo principals to their own project number, and Private Google Access (`restricted.googleapis.com`) to regional Model Armor and Cloud DLP.

### B. Confidential Compute Plane (`gke_gemma3_airgapped_manifest.yaml`, `pattern_b_siloed_service.py`)
- Hardware memory encryption (`AMD SEV-SNP`) protects weights, prompts, and tool results in RAM; `60s` KMS liveness heartbeats prevent stale in-memory DEKs from surviving key revocation.

### C. Dedicated Auth Manager & HSM Vault (`cymbal-multi-tenant-kr`)
- Customer-controlled FIPS 140-3 Level 3 Cloud HSM keys (`finvault-silo-cmek`) govern every secret, session checkpoint, Memory Bank instance, and database volume.

### D. Dedicated CMEK Data Plane (`BigQuery` / `AlloyDB` / `Memorystore`)
- Dedicated storage and HNSW vector indexes encrypted under the customer's HSM key version; disabling the key immediately fails closed across storage and RAM (`0` residual cached tokens).

---

## 3. Three-Layer Security (`Tenant ∩ User ∩ Agent`) & Five-Step CMEK Revocation Flow

| **PEP Boundary** | **Repository Modules** | **What the Code Verifies** |
| --- | --- | --- |
| **1. mTLS & IAM PAB Perimeter PEP** | [`pattern_b_siloed_service.py`](../../workstream-3-pattern-b-siloed/3.3-solution-implementation/pattern_b_siloed_service.py) | Verifies SPIFFE mTLS (`HTTP 401` on rogue cert) and IAM PAB project match (`HTTP 403` on cross-project access). |
| **2. VPC-SC Egress & 5-Hop Core PEP** | [`pattern_b_siloed_service.py`](../../workstream-3-pattern-b-siloed/3.3-solution-implementation/pattern_b_siloed_service.py), [`runtime_pipeline.py`](../../core-cymbal-agent/runtime_pipeline.py) | Blocks unauthorized `0.0.0.0/0` or foreign-project egress (`HTTP 403 VPC_SC_EGRESS_DENIED`) while running Hops 1–5. |
| **3. 60s Cloud KMS Heartbeat & L1 Unlink PEP** | [`pattern_b_siloed_service.py`](../../workstream-3-pattern-b-siloed/3.3-solution-implementation/pattern_b_siloed_service.py), [`run_silo_security_tests.py`](../../workstream-3-pattern-b-siloed/3.5-exfiltration-and-cmek-revocation-tests/run_silo_security_tests.py) | Pings `kms.encrypt` every `<= 30s`, purges L1 Memorystore in `<5s`, and halts enclave inference in `41.2s` (`HTTP 423`). |
| **4. Air-Gapped Gemma 3 & HSM Storage PEP** | [`gke_gemma3_airgapped_manifest.yaml`](../../workstream-3-pattern-b-siloed/3.3-solution-implementation/gke_gemma3_airgapped_manifest.yaml), [`examples/blog-03-pattern-b-siloed/`](../../examples/blog-03-pattern-b-siloed/README.md) | Serves `gemma-3-27b-it` off CMEK PVCs without public internet and enforces HSM DEK unwrap on BigQuery/AlloyDB. |

### Tracing CISO CMEK Revocation Across Five Steps
1. **Step 1 — CISO Disables `cryptoKeyVersion`:** `gcloud kms keys versions disable` immediately halts new DEK unwraps (`~0.5s`).
2. **Step 2 — IAM Decrypter Revocation & Audit Event:** Cloud Audit Logs emit the revocation event into the silo control plane.
3. **Step 3 — `60s` KMS Heartbeat Fails Closed:** Active sovereign workers detect `FAILED_PRECONDITION` on their `kms.encrypt(ping)` check.
4. **Step 4 — `<5s` L1 Cache Unlink + `41.2s` Enclave Halt:** Dedicated Memorystore keys are unlinked and Gemma 3 / database I/O drains cleanly.
5. **Step 5 — Deterministic `HTTP 423` & SCC Attestation:** All subsequent calls return `HTTP 423 Locked` (`CMEK_LOCKED`) with an immutable SCC compliance record.

---

## 4. Composable Terraform Architecture & Passthrough Across Patterns

| **Terraform Resource** | **Pattern B Sovereign Silo (`3.6-terraform-silo-blueprint/`)** | **Relationship to Pattern A (`WS2`) & Pattern C (`WS4`)** |
| --- | --- | --- |
| **`google_access_context_manager_service_perimeter`** | Wraps dedicated project (`0.0.0.0/0` denied, `restricted.googleapis.com` VIP). | Added declaratively on top of the shared 80% ADK application container. |
| **`google_kms_crypto_key` (`protection_level = "HSM"`)** | Customer-controlled FIPS 140-3 L3 HSM key with `41.2s` kill-switch. | Reuses the same `tenant_cmek` module interface as Pattern C spoke CMEK keys. |
| **Confidential GKE + `finvault-airgapped-gemma3-27b`** | `AMD SEV-SNP` CPU pool + `nvidia-l4` GPU vLLM pool on CMEK PVCs. | Swaps inference backend via config without rewriting `core-cymbal-agent/` tool/MCP logic. |

---

## 5. Pattern B Enforcement Across All 10 Live Multi-Cloud SaaS Targets (`AWS Bedrock AgentCore MCP`)

| SaaS & Target ID | Pattern B Sovereign Control Enforced | Verified Revocation / Exfil Block | Live S3 Audit Ledger |
| :--- | :--- | :--- | :--- |
| **`SAAS-01` ThoughtSpot (`HXGGFMZBKE`)** | Dedicated silo project + VPC-SC egress + CMEK key check | `HTTP 423` `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/thoughtspot-spotter?format=json) |
| **`SAAS-02` Sigma Computing (`IZVODT083Q`)** | Sovereign org boundary + KMS-backed workbook attestation | `HTTP 423` CMEK halt + `403` cross-org exfil block | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/sigma-computing?format=json) |
| **`SAAS-03` ServiceNow ITSM (`ZS9VGYHBQL`)** | Siloed change-control audit + `3LO` + KMS key attestation | `HTTP 423` CMEK halt / `HTTP 401` missing 3LO | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/servicenow-itsm?format=json) |
| **`SAAS-04` Veeva / Muse EDC (`TWQU0KSRVF`)** | Cloud KMS `ECDSA P-256` `21 CFR Part 11` enclave signature | `HTTP 423` `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/muse-poc?format=json) |
| **`SAAS-05` Salesforce & Jira (`K5JAEFCQ6E`)** | VPC-SC egress filter + Hop 4 Cloud DLP PII/IBAN scrub | `HTTP 423` CMEK halt (`raw_pii_leaked=False`) | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/salesforce-jira?format=json) |
| **`SAAS-06` Databricks Unity (`TERCK8SLBP`)** | Dedicated FinVault workspace catalog + VPC-SC perimeter | `HTTP 423` CMEK halt + `403` cross-catalog block | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/databricks-unity?format=json) |
| **`SAAS-07` Snowflake Cortex (`CCMDEVZV2S`)** | Tri-Secret Secure CMEK + isolated sovereign warehouse role | `HTTP 423` `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/snowflake-cortex?format=json) |
| **`SAAS-08` Workday HCM RaaS (`RAOTMUMJTZ`)** | Sovereign HCM enclave + principal 3LO + SSN redaction | `HTTP 423` CMEK halt / `401` principal mismatch | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/workday-raas?format=json) |
| **`SAAS-09` Datadog SRE (`G767QR3TQZ`)** | Isolated Zero-PII OTel sink + Model Armor egress filter | `HTTP 423` CMEK halt / `400` log injection block | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/datadog-sre?format=json) |
| **`SAAS-10` CrowdStrike / Okta (`C7EYM614F2`)** | SPIFFE mTLS pinning + `DPoP` host-containment rotation | `HTTP 423` CMEK halt / `401` `DPoP` replay block | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/crowdstrike-okta?format=json) |

### Run the Verification Suite Locally in 2 Minutes

```bash
python3 -B workstream-3-pattern-b-siloed/3.5-exfiltration-and-cmek-revocation-tests/run_silo_security_tests.py
python3 -B -m unittest core-cymbal-agent/tests/test_five_hop_pipeline.py -v
cd examples/blog-03-pattern-b-siloed && ./deploy.sh && ./verify.sh
```

<!-- E2E_FLOW_START -->
<!-- Canonical Step-by-Step Logical & Technical E2E Flows served dynamically from diagrams/diagram_e2e_flows.json -->
<!-- E2E_FLOW_END -->
