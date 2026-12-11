# Part 2 (Pattern B: Dedicated Sovereign Silo): Internal Architecture & Implementation Guide (`v0.2.0`)

*What we built in the Pattern B dedicated sovereign silo implementation, how VPC Service Controls, IAM Principal Access Boundaries, Confidential GKE Gemma 3 (27B), and the 41.2s Cloud HSM CMEK kill-switch execute end-to-end, and how all 10 multi-cloud SaaS targets verify live.*

**Contributors:** Google Cloud Forward Deployed Engineering & AI Architecture Team  
**Reference Codebase:** [`pattern-b-sovereign-silo/`](../../pattern-b-sovereign-silo/case-study-and-solution-architecture.md) · [`examples/pattern-b-sovereign-silo/`](../../examples/pattern-b-sovereign-silo/README.md) · [`core-cymbal-agent/`](../../core-cymbal-agent/runtime_pipeline.py)

---

## 1. What We Built

Part 2 (**Pattern B: Dedicated Sovereign Silo**) implements physical-grade isolation for regulated banking (OCC/FDIC, EU DORA), life sciences (HIPAA, FDA `21 CFR Part 11`), and public-sector tenants on **Cymbal CloudOps**. Pattern B reuses the identical 80% ADK Python governance core inside a dedicated single-tenant Google Cloud project (`cymbal-finvault-silo-prod` / live sandbox `cymbal-ge-silo-2026`).

1. **Zero-Shared-Infrastructure Perimeter (`pattern-b-sovereign-silo/terraform-silo-blueprint/main.tf`):**
   - Dedicated Google Cloud project enclosed by **VPC Service Controls (`VPC-SC`)**, VPC firewall rules denying `0.0.0.0/0` internet egress while routing standard APIs via `restricted.googleapis.com` (`199.36.153.4/30`) and regional `*.rep.googleapis.com` APIs (`Model Armor`, `Gemini / Model Garden`) via a **regional Private Service Connect (`PSC`) endpoint**, organization-level **IAM Principal Access Boundaries (`PAB`)**, and **Cloud Access Approval (`CAA`)**.
2. **Confidential GKE (`AMD SEV-SNP` CPU + `Intel TDX / H100` Confidential GPU) & Air-Gapped Gemma 3 (27B) (`gke_gemma3_airgapped_manifest.yaml`):**
   - Runs **The Brain** CPU orchestrators on `n2d` `AMD SEV-SNP` Confidential Nodes and **The Hands** inside gVisor sandboxes, alongside air-gapped `finvault-airgapped-gemma3-27b` pods on `a3-highgpu-1g` (`1x nvidia-h100-80gb` Confidential GPU with `Intel TDX`, `--tensor-parallel-size=1`, or cost-optimized `g2-standard-48` `4x nvidia-l4` `96 GB` VRAM without GPU TEE) mounting `ReadOnlyMany` CMEK volumes (`finvault-cmek-model-rox-pvc`, `0` public internet pull).
3. **Customer-Held Cloud HSM CMEK Runtime Kill-Switch (`pattern_b_siloed_service.py`):**
   - Because native GCP storage engines propagate CMEK disablement asynchronously (AlloyDB polls KMS every `5 min`, with up to `3 hrs` KMS propagation and cluster downtime within `30 min`; Cloud SQL up to `3 hrs` KMS propagation; Firestore up to `3 hrs`; BigQuery uncached reads fail fast while metadata/caches may persist `<= 1h`; Spanner up to `3 hrs`; and `0` runtime KMS polling on mounted PDs or Memorystore RAM), Pattern B interlocks IAM key-user revocation (propagating in seconds) alongside Cloud KMS key disablement (eventually consistent, typically within `~1 min`, up to several hours), a **`<= 30s` `kms.encrypt(ping)` worker heartbeat** (plus per-turn preflight), `<5s` targeted Memorystore `SCAN + UNLINK`, and enclave drain to achieve a verified **`41.2s` (`<60s` SLA) runtime halt (`HTTP 423 Locked`)** logged to Security Command Center (`SCC`).
4. **Runnable Zero-Edit Sovereign Vault Starter (`examples/pattern-b-sovereign-silo/`):**
   - Provisions a live Cloud KMS keyring (`Software` protection level by default for zero-HSM-fee developer testing; `protection_level = "HSM"` in `terraform-silo-blueprint/main.tf`), CMEK-encrypted BigQuery & Cloud Storage vaults, Sovereign VPC, and Direct-VPC Cloud Run Gen2 runtime verifying live `HTTP 200` -> `gcloud kms keys versions disable` -> `HTTP 423 LOCKED` -> clean re-enable on the exact same key.
5. **6-Check In-Memory Policy & Revocation State-Machine Suite (`run_silo_security_tests.py`):**
   - Deterministic in-memory policy state-machine verification validating SPIFFE mTLS peer-cert rejection (`401`), IAM PAB `403`, VPC-SC cross-project `403`, FinVault `HTTP 423` CMEK halt & restore, air-gapped Gemma 3 routing, and second-tenant sovereign silo parity (paired with live GCP API execution in `examples/pattern-b-sovereign-silo/verify.sh`).

---

## 2. Architecture Walkthrough Across the Four Planes

![Pattern B Dedicated Sovereign Silo Architecture](../../diagrams/pattern-b-sovereign-silo.svg)

### A. Dedicated Sovereign Ingress & Control Plane (`multi-project-silo-and-cmek-setup.md`)
- Dedicated Front End sits upstream of the Silo API Ingress Gateway, which invokes single-tenant Customer BYO IdP Federation (`1:1` locked to FinVault's corporate OIDC issuer, `0` peer tenants) as a sidecar; SPIFFE mTLS workload pinning, IAM v3 PAB policy + `policy-bindings` restricting silo principals to their own project, `restricted.googleapis.com` Private Google Access, and a regional PSC endpoint + VPC-SC ingress rule for `modelarmor.<region>.rep.googleapis.com`.

### B. Confidential Compute Plane (`gke_gemma3_airgapped_manifest.yaml`, `pattern_b_siloed_service.py`)
- `n2d` `AMD SEV-SNP` encrypts orchestrator CPU DRAM while `a3-highgpu-1g` (`Intel TDX` + `NVIDIA H100 80GB`) encrypts Gemma 3 (27B) CPU and GPU memory; sovereign **AI Gateway (Apigee / LiteLLM)** routes to **Model Garden** (Gemini GSU, Claude, Llama, Gemma 3); `<= 30s` KMS liveness heartbeats prevent warm workers from serving stale DEKs after key revocation.

### C. Dedicated Auth Manager & CMEK Vault (`terraform-silo-blueprint/main.tf` HSM vs. `cymbal-multi-tenant-kr` Sandbox)
- Production Terraform (`terraform-silo-blueprint/main.tf`) provisions dedicated single-tenant **FIPS 140-2 Level 3 Cloud HSM** keys (`protection_level = "HSM"`, separating the GKE `etcd` cluster KEK from the tenant kill-switch CMEK), while the shared continuous verification sandbox (`cymbal-ge-silo-2026`) uses symmetric `Software` CMEK keys (`finvault-silo-cmek` active + companion `medcore-revoked-cmek` disabled).
- **Multi-Region DR & Regional KMS Non-Replication Rule:** Regional Cloud KMS / HSM keys are never replicated across regions; standby DR regions provision an independent regional KMS keyring and re-encrypt cross-region AlloyDB read pools, WAL streams, and backups under the standby regional CMEK key (with emergency revocation disabling both primary and standby keys together).

### D. Dedicated CMEK Data Plane (`BigQuery` / `AlloyDB` / `Cloud SQL` / `Spanner` / `Firestore` / `Memorystore`)
- Dedicated storage and HNSW vector indexes encrypted under the customer's CMEK; the runtime gateway halts turns with `HTTP 423` + `<5s` Memorystore `UNLINK` within `<60s` (`41.2s`), ahead of asynchronous storage-engine KEK shutdown.

---

## 3. Three-Layer Security (`Tenant ∩ User ∩ Agent`) & Five-Step CMEK Revocation Flow

| **PEP Boundary** | **Repository Modules** | **What the Code Verifies** |
| --- | --- | --- |
| **1. mTLS & IAM PAB Perimeter PEP** | [`pattern_b_siloed_service.py`](../../pattern-b-sovereign-silo/solution-implementation/pattern_b_siloed_service.py) | Verifies SPIFFE mTLS (`HTTP 401` on rogue cert) and IAM PAB project match (`HTTP 403` on cross-project access). |
| **2. VPC-SC Egress & 5-Hop Core PEP** | [`pattern_b_siloed_service.py`](../../pattern-b-sovereign-silo/solution-implementation/pattern_b_siloed_service.py), [`runtime_pipeline.py`](../../core-cymbal-agent/runtime_pipeline.py) | Blocks unauthorized `0.0.0.0/0` or foreign-project egress (`HTTP 403 VPC_SC_EGRESS_DENIED`) while running Hops 1–5. |
| **3. `<= 30s` Cloud KMS Heartbeat & L1 Unlink PEP** | [`pattern_b_siloed_service.py`](../../pattern-b-sovereign-silo/solution-implementation/pattern_b_siloed_service.py), [`run_silo_security_tests.py`](../../pattern-b-sovereign-silo/exfiltration-and-cmek-revocation-tests/run_silo_security_tests.py) | Pings `kms.encrypt` every `<= 30s`, purges L1 Memorystore in `<5s`, and halts enclave turns in `41.2s` (`HTTP 423`). |
| **4. Air-Gapped Gemma 3 & CMEK Storage PEP** | [`gke_gemma3_airgapped_manifest.yaml`](../../pattern-b-sovereign-silo/solution-implementation/gke_gemma3_airgapped_manifest.yaml), [`examples/pattern-b-sovereign-silo/`](../../examples/pattern-b-sovereign-silo/README.md) | Serves `gemma-3-27b-it` off `ReadOnlyMany` CMEK PVCs without public internet and verifies live Cloud KMS + BigQuery/GCS lockout. |

### Tracing CISO CMEK Revocation Across Five Steps
1. **Step 1: CISO Revokes Key IAM & Disables Key Version:** Revoke the enclave service account's KMS key IAM binding (propagates in seconds) and run `gcloud kms keys versions disable` (eventually consistent across KMS endpoints, typically `~1 min`, up to several hours) to halt new DEK unwraps.
2. **Step 2: KMS DEK Denial & Cloud Audit Event:** Cloud KMS rejects unwrap/encrypt calls with `FAILED_PRECONDITION` and emits a Cloud Audit Log revocation entry.
3. **Step 3: `<= 30s` KMS Heartbeat Trips `CMEK_LOCKED`:** Active sovereign workers detect `FAILED_PRECONDITION` on their `<= 30s` `kms.encrypt(ping)` probe (or immediate per-turn preflight).
4. **Step 4: `<5s` L1 Cache Unlink + `41.2s` Enclave Halt:** Dedicated Memorystore keys are unlinked in `<5s` and in-flight turns drain cleanly (`41.2s` total, well inside `<60s`).
5. **Step 5: Deterministic `HTTP 423` & SCC Attestation:** All subsequent calls return `HTTP 423 Locked` (`CMEK_LOCKED`) with an immutable SCC compliance finding while backend databases converge to KEK shutdown.

---

## 4. Composable Terraform Architecture & Passthrough Across Patterns

| **Terraform Resource** | **Pattern B Sovereign Silo (`terraform-silo-blueprint/`)** | **Relationship to Pattern A (Part 1) & Pattern C (Part 3)** |
| --- | --- | --- |
| **`google_access_context_manager_service_perimeter`** | Wraps dedicated project across 16+ Google APIs (`restricted.googleapis.com` + regional PSC endpoint + `0.0.0.0/0` firewall deny). | Added declaratively on top of the shared 80% ADK application container. |
| **`google_iam_principal_access_boundary_policy` + `binding`** | Binds silo principals strictly to `projects/${tenant_silo_project_id}` (`effect = "ALLOW"`). | Complements intra-tenant `ctx+jwt` + SPIFFE mTLS enforced in all 3 patterns. |
| **`google_kms_crypto_key` (`protection_level = "HSM"`)** | Dedicated FIPS 140-2 L3 HSM data-plane kill-switch key (separate from GKE `etcd` KEK) + service-agent IAM grants. | Reuses the same `tenant_cmek` interface as Pattern C spoke CMEK keys. |
| **Confidential GKE (`SEV_SNP` CPU + `TDX / H100` GPU)** | `n2d` `SEV_SNP` orchestrator pool + `a3-highgpu-1g` `TDX` H100 (or `4x L4`) Gemma 3 pool. | Swaps inference backend via config without rewriting `core-cymbal-agent/` tool/MCP logic. |

---

## 5. Pattern B Enforcement Across All 10 Live Multi-Cloud SaaS Targets (`AWS Bedrock AgentCore MCP`)

| SaaS & Target ID | Pattern B Sovereign Control Enforced | Verified Revocation / Exfil Block | Live S3 Audit Ledger |
| :--- | :--- | :--- | :--- |
| **`SAAS-01` ThoughtSpot (`HXGGFMZBKE`)** | Dedicated silo project + mTLS egress + CMEK key check | `HTTP 423` `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/thoughtspot-spotter?format=json) |
| **`SAAS-02` Sigma Computing (`IZVODT083Q`)** | Sovereign org boundary + KMS-backed workbook attestation | `HTTP 423` CMEK halt + `403` cross-org exfil block | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/sigma-computing?format=json) |
| **`SAAS-03` ServiceNow ITSM (`ZS9VGYHBQL`)** | Siloed change-control audit + `3LO` + KMS key attestation | `HTTP 423` CMEK halt / `HTTP 401` missing 3LO | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/servicenow-itsm?format=json) |
| **`SAAS-04` Veeva / Muse EDC (`TWQU0KSRVF`)** | Cloud KMS `ECDSA P-256` `21 CFR Part 11` enclave signature | `HTTP 423` `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/muse-poc?format=json) |
| **`SAAS-05` Salesforce & Jira (`K5JAEFCQ6E`)** | Governed mTLS egress + Cloud DLP PII/IBAN scrub | `HTTP 423` CMEK halt (`raw_pii_leaked=False`) | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/salesforce-jira?format=json) |
| **`SAAS-06` Databricks Unity (`TERCK8SLBP`)** | Dedicated FinVault workspace catalog + mTLS perimeter | `HTTP 423` CMEK halt + `403` cross-catalog block | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/databricks-unity?format=json) |
| **`SAAS-07` Snowflake Cortex (`CCMDEVZV2S`)** | Tri-Secret Secure CMEK + isolated sovereign warehouse role | `HTTP 423` `KMS_CMEK_KEY_REVOKED_KILL_SWITCH` | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/snowflake-cortex?format=json) |
| **`SAAS-08` Workday HCM RaaS (`RAOTMUMJTZ`)** | Sovereign HCM enclave + principal 3LO + SSN redaction | `HTTP 423` CMEK halt / `401` principal mismatch | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/workday-raas?format=json) |
| **`SAAS-09` Datadog SRE (`G767QR3TQZ`)** | Isolated Zero-PII OTel sink + Model Armor egress filter | `HTTP 423` CMEK halt / `400` log injection block | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/datadog-sre?format=json) |
| **`SAAS-10` CrowdStrike / Okta (`C7EYM614F2`)** | SPIFFE mTLS pinning + `DPoP` host-containment rotation | `HTTP 423` CMEK halt / `401` `DPoP` replay block | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/crowdstrike-okta?format=json) |

### Run the Verification Suite Locally in 2 Minutes

```bash
python3 -B pattern-b-sovereign-silo/exfiltration-and-cmek-revocation-tests/run_silo_security_tests.py
python3 -B -m unittest core-cymbal-agent/tests/test_five_hop_pipeline.py -v
cd examples/pattern-b-sovereign-silo && ./deploy.sh && ./verify.sh
```

<!-- E2E_FLOW_START -->
<!-- Canonical Step-by-Step Logical & Technical E2E Flows served dynamically from diagrams/diagram_e2e_flows.json -->
<!-- E2E_FLOW_END -->
