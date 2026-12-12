# Part 2: `examples/README.md` Submission Package & 5-Minute Video Script (Pattern B - Dedicated Silos)

> **Part**: Part 2 - Dedicated Silo Architecture (Pattern B)  
> **Milestone**: Milestone 2 • Week 7 Release

---

## 1. `examples/README.md` Catalog Metadata Entry

* **Demo Title**: Cymbal Multi-Tenant Agentic AI - Pattern B: Dedicated Tenant Silos (VPC-SC, PAB, CMEK & Air-Gapped Gemma 3)
* **Demo Slug**: `gemini-enterprise-multi-tenant-pattern-b-siloed`
* **Primary Products**: Gemini Enterprise, Cloud Run, Agent Development Kit (ADK), VPC Service Controls (VPC-SC), IAM Principal Access Boundary (PAB), Cloud KMS (CMEK), Google Kubernetes Engine (GKE), Gemma 3 (27B IT), Model Armor
* **GitHub Blueprint**: `pattern-b-sovereign-silo/terraform-silo-blueprint/`
* **Codelab Link**: `pattern-b-sovereign-silo/codelab-and-workshop/codelab-90min-regulated-airgapped.md`

---

## 2. 5-Minute Demo Video Script & Run-of-Show

| Timestamp | Visual / Screen Cue | Speaker Narration (165 WPM Keynote Pace) |
| :--- | :--- | :--- |
| **`00:00-00:50`** | **Pattern B Dedicated Silo Architecture Diagram**: Showing dedicated projects for FinVault Bank and RetailStream Corp enclosed in VPC-SC perimeters. | "Hi everyone, welcome back to our multi-tenant AI agents series on Google Cloud. For regulated financial and healthcare customers like FinVault Bank, logical isolation isn't enough: auditors require dedicated project boundaries, zero noisy neighbors, and customer-controlled encryption keys. Here in Part 2, Pattern B: Dedicated Silos, we reuse 80% of our core Cymbal agent code and add four physical and cryptographic perimeter layers." |
| **`00:50-02:00`** | **Policy Verification (Checks 1, 2 & 3)**: mTLS SPIFFE rejection (`401`), IAM PAB cross-project block (`403`), and VPC-SC exfiltration denial (`403`). | "First, let's test perimeter defense. When a request presents a mismatched mTLS SPIFFE certificate, ingress rejects it with HTTP 401. Next, when a FinVault identity attempts to reach RetailStream's project, Google Cloud's IAM Principal Access Boundary allowlist blocks the call before resource IAM is even checked. And if a compromised tool tries to exfiltrate wire-settlement logs to an external project, VPC Service Controls drops the request with `VPC_SERVICE_CONTROLS_PERMISSION_DENIED`." |
| **`02:00-03:30`** | **Live CMEK Revocation Kill-Switch (Check 4 + `verify.sh`)**: FinVault CISO disables `finvault-silo-cmek` -> `< 60s` (`41.2s`) Runtime HTTP `423 KMS_KEY_DISABLED`. | "Now let's test FinVault's cryptographic kill-switch. Because native database KEK caches take minutes to hours to expire, Cymbal runs a 30-second Cloud KMS liveness heartbeat paired with a sub-5-second Memorystore UNLINK. When FinVault disables its CMEK key version, runtime turns halt in 41.2 seconds with HTTP 423 Locked while BigQuery and AlloyDB shut down decryption in the background." |
| **`03:30-04:30`** | **Air-Gapped Gemma 3 on Private GKE (Check 5)**: Inspecting `gke_gemma3_airgapped_manifest.yaml` and sovereign inference output. | "Finally, for workloads that can't call external model APIs, FinVault routes sensitive wire-settlement diagnostics to an air-gapped Gemma 3 27B deployment running on Standard Private GKE with Intel TDX and NVIDIA H100 80GB Confidential GPUs inside the VPC-SC perimeter." |
| **`04:30-05:00`** | **Closing Summary & Terraform Blueprint Callout** | "All six Pattern B checks pass out of the box, and you can deploy the entire VPC-SC, PAB, CMEK, and Private GKE topology using our validated Terraform blueprint. Up next in Part 3: Pattern C, Dynamic Hybrid with Private Service Connect and zero-downtime live tier upgrades. Thanks for watching!" |
