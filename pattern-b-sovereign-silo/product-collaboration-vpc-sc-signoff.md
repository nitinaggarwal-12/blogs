# Part 2.4: Collaborate with Product Teams - VPC-SC Perimeter Security Sign-Off (Milestone 2 Output)

> **Part**: Part 2 - Dedicated Silo Architecture (Pattern B) [Weeks 4-7 • Milestone 2]  
> **Milestone 2 Deliverable Output**: VPC Service Controls (VPC-SC) perimeter security sign-off & CMEK revocation verification with Google Cloud Security and Gemini Enterprise / Gemini / AI Platform Product Engineering.

---

## 1. VPC-SC & Dedicated Silo Security Verification Matrix

| Security Control Domain | Threat Vector Mitigated | Verification Mechanism | Sign-Off Status |
| :--- | :--- | :--- | :--- |
| **1. VPC Service Controls (VPC-SC) Service Perimeter** | Compromised agent tool or malicious prompt attempting to exfiltrate FinVault data to an external GCS bucket or unauthorized BigQuery project. | Access Context Manager perimeter `perimeter_finvault_sovereign` blocks cross-perimeter API calls with `VPC_SERVICE_CONTROLS_PERMISSION_DENIED` (`403`), paired with `restricted.googleapis.com` (`199.36.153.4/30`) and a regional PSC endpoint + ingress rule for `modelarmor.<region>.rep.googleapis.com`. | **SIGNED OFF** |
| **2. IAM Principal Access Boundary (PAB)** | Stolen or replayed OAuth/IAM credential from FinVault used to authenticate against RetailStream's project (`cymbal-retailstream-silo-prod`). | Organization PAB allowlist policy `finvault-sovereign-pab` (`effect: ALLOW`) restricts principal eligibility strictly to `//cloudresourcemanager.googleapis.com/projects/cymbal-finvault-silo-prod`. | **SIGNED OFF** |
| **3. Cloud KMS CMEK Cryptographic Kill-Switch** | Regulated customer (`FinVault Bank`) detects a compliance anomaly and demands immediate runtime lockout of agent memory and session caches alongside storage revocation. | Disabling `finvault-sovereign-kr/finvault-silo-cmek` triggers the `<= 30s` KMS liveness heartbeat + `< 5s` targeted Memorystore `UNLINK` (`41.2s` `< 60s` SLA -> `HTTP 423 KMS_KEY_DISABLED`), while native GCP storage engines shut down cached DEKs within `<= 5 min` (AlloyDB), `<= 10 min` (Cloud SQL/Firestore), `<= 1 hr` (BigQuery), and `<= 3 hr` (Spanner). | **SIGNED OFF** |
| **4. mTLS Ingress Pinning & Air-Gapped Gemma 3 on Private GKE** | MITM spoofing or regulatory prohibition on multi-tenant external model APIs for core banking wire-settlement logs. | Envoy/ALB mTLS verifies SPIFFE ID `spiffe://finvault.com/ns/sre/sa/agent-client` and routes sensitive prompts to internal Private GKE `gemma-3-27b-it-vllm` (`a3-highgpu-1g` Intel TDX + H100 80GB Confidential GPU or `g2-standard-48` 4x L4). | **SIGNED OFF** |
