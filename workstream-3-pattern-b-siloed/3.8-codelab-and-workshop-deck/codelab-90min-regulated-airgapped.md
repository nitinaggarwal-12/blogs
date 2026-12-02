# 90-Minute Hands-On Codelab: Regulated Air-Gapped Dedicated Silos on Google Cloud (Pattern B)

> **Part 3.8 • Codelab Guide**  
> **Duration**: 90 Minutes  
> **Level**: Advanced Security & Infrastructure (L300-L400)  
> **Scenario**: Cymbal CloudOps - Provisioning Air-Gapped Dedicated Silos for FinVault Bank & RetailStream Corp

---

## Lab Overview & Schedule

In this 90-minute hands-on lab, you will take Cymbal's 80% reusable core agent runtime and deploy it into **Pattern B: Dedicated Silos** protected by **mTLS Client Certificate Pinning**, **IAM Principal Access Boundaries (PAB)**, **VPC Service Controls (VPC-SC)**, **Cloud KMS CMEK Runtime Kill-Switches (`< 60s`)**, and **Air-Gapped Gemma 3 (27B IT) on Private GKE**.

| Module | Time | Focus Area | Verification Gate |
| :--- | :--- | :--- | :--- |
| **Module 1** | `00:00-00:20` | Provision Multi-Project Silos & Separated Cloud HSM CMEK Keys | Terraform blueprint review (`3.6-terraform-silo-blueprint/`) |
| **Module 2** | `00:20-00:40` | Configure mTLS SPIFFE Pinning & IAM Principal Access Boundaries (PAB) | Verify `401` on spoofed SPIFFE cert & `403` on cross-project PAB |
| **Module 3** | `00:40-01:00` | Enforce VPC-SC Perimeters (`restricted.googleapis.com` + Regional PSC) | Verify `403 VPC_SERVICE_CONTROLS_PERMISSION_DENIED` |
| **Module 4** | `01:00-01:15` | Execute Cloud KMS CMEK Kill-Switch (`<= 30s` Heartbeat + `< 5s` UNLINK) | Verify `< 60s` runtime `423 KMS_KEY_DISABLED` halt & restoration |
| **Module 5** | `01:15-01:30` | Deploy Air-Gapped Gemma 3 (27B IT) on Standard Private GKE | Verify local inference (`a3-highgpu-1g` TDX H100 / `4x L4` + Filestore ROX) |

---

## Step-by-Step Lab Execution

### Step 1: Inspect the Dedicated Silo Terraform Blueprint
Open [`workstream-3-pattern-b-siloed/3.6-terraform-silo-blueprint/main.tf`](../3.6-terraform-silo-blueprint/main.tf) and review:
* `google_kms_crypto_key.tenant_agent_cmek` (Customer-managed data-plane kill-switch key) vs. `google_kms_crypto_key.tenant_gke_etcd_cmek` (isolated GKE etcd key).
* `google_access_context_manager_service_perimeter.tenant_sovereign_perimeter` (VPC-SC perimeter locking down 21 Google Cloud APIs plus regional Model Armor REP ingress).
* `google_container_cluster.airgapped_gemma3_cluster` (Standard Private GKE cluster with `n2d` `AMD SEV-SNP` CPU pool, optional `a3-highgpu-1g` `Intel TDX` / `H100 80GB` Confidential GPU pool, and zero public node IPs).

### Step 2: Test mTLS Pinning & IAM Principal Access Boundaries (PAB)
Inspect [`pattern_b_siloed_service.py`](../3.3-solution-implementation/pattern_b_siloed_service.py):
* When a client presents RetailStream's SPIFFE ID (`spiffe://retailstream.com/...`) against FinVault's silo, ingress rejects the handshake with HTTP `401 MTLS_CERTIFICATE_MISMATCH`.
* When a FinVault principal attempts to target `cymbal-retailstream-silo-prod`, the IAM Principal Access Boundary blocks the request with HTTP `403 PAB_BOUNDARY_VIOLATION`.

### Step 3: Trigger VPC-SC Perimeter Exfiltration Defense & CMEK Kill-Switch
Run the 6-check in-memory policy & revocation state-machine suite (and `examples/blog-03-pattern-b-siloed/verify.sh` for live Cloud KMS + BigQuery verification):

```bash
python3 -B workstream-3-pattern-b-siloed/3.5-exfiltration-and-cmek-revocation-tests/run_silo_security_tests.py
```
