# Part 3.8: Workshop Deck - Dedicated Silos & Air-Gapped Agentic AI (Pattern B)

> **Presentation Format**: 10-Slide Technical Workshop Deck (90-Min Session)  
> **Milestone**: Milestone 2 • Week 7 Release

---

## Slide 1: Title Slide
* **Title**: Pattern B: Dedicated Silos & Zero-Trust Air-Gapped Agentic AI
* **Subtitle**: Physical Project Isolation, VPC Service Controls, IAM PAB, CMEK Kill-Switches, and Gemma 3 on Private GKE

## Slide 2: Why Regulated Enterprises Demand Pattern B
* **Drivers**: OCC/FDIC banking mandates, HIPAA, DORA, and public-sector data residency.
* **Mandate**: Zero shared compute, zero shared storage, customer-revocable encryption keys, and hard network perimeters.

## Slide 3: 80% Code Reuse + 20% Silo Infrastructure Delta
* **Core Reuse**: Cymbal's 5-Hop Cryptographic Context Chain (`core-cymbal-agent/`) runs unchanged inside each silo.
* **20% Delta**: Dedicated GCP Project Factory + mTLS Ingress + IAM PAB + VPC-SC + Cloud KMS CMEK + Private GKE Gemma 3.

## Slide 4: Layer 1 - mTLS Ingress & IAM Principal Access Boundaries (PAB)
* **How PAB Works**: Unlike resource IAM policies ("who can read this bucket"), PAB defines an organization allowlist (`effect: ALLOW`) of "which project boundary this identity can ever access."
* **Result**: Eliminates cross-project lateral movement even if another project has overly permissive IAM bindings.

## Slide 5: Layer 2 - VPC Service Controls (VPC-SC) Perimeters
* **Protected APIs**: 21 restricted services (`aiplatform`, `discoveryengine`, `modelarmor`, `dlp`, `alloydb`, `bigquery`, `storage`, `cloudkms`, `container`, `run`, `redis`, `firestore`, etc.) via `restricted.googleapis.com` (`199.36.153.4/30`) plus a regional PSC endpoint for `modelarmor.<region>.rep.googleapis.com`.
* **Exfiltration Block**: Blocks compromised MCP tools from writing tenant context to external Cloud Storage buckets or BigQuery datasets.

## Slide 6: Layer 3 - Cloud KMS / EKM CMEK Cryptographic Kill-Switch
* **Mechanism**: FinVault controls `finvault-sovereign-kr/finvault-silo-cmek` (`HSM` FIPS 140-3 Level 3).
* **Runtime vs. Storage SLA**: A `<= 30s` KMS liveness heartbeat + `< 5s` targeted Memorystore `UNLINK` halts runtime turns in `< 60s` (`41.2s` measured -> `HTTP 423 KMS_KEY_DISABLED`), while native GCP storage KEK caches shut down asynchronously (`<= 5m` AlloyDB, `<= 1h` BigQuery, `<= 3h` Spanner).

## Slide 7: Layer 4 - Air-Gapped Gemma 3 (27B IT) on Standard Private GKE
* **Architecture**: Standard Private GKE cluster combining `n2d` `AMD SEV-SNP` Confidential CPU nodes (ADK orchestrator) with `a3-highgpu-1g` (`Intel TDX` + `1x NVIDIA H100 80GB` Confidential GPU, `--tensor-parallel-size=1`) or `g2-standard-48` (`4x NVIDIA L4 = 96 GB`, `--tensor-parallel-size=4`) and CMEK Filestore `ReadOnlyMany` storage over an internal load balancer with zero external internet egress.

## Slide 8: Live Demo - Exfiltration Block & CMEK Revocation
* **Walkthrough**: Execute `run_silo_security_tests.py` (6/6 policy checks) and `examples/blog-03-pattern-b-siloed/verify.sh` (live KMS + BigQuery lockout).

## Slide 9: Operational Trade-Offs of Pattern B
* **Pros**: Zero blast radius, zero noisy neighbors, simplest per-project quota accounting, full regulatory compliance.
* **Cons**: Higher baseline infrastructure floor per tenant (`1.6x-1.8x` operational overhead above Pooled) and multi-project fleet lifecycle management.

## Slide 10: Preview of Part 4 - Pattern C (Dynamic Hybrid)
* **Next Step**: How to unify Pattern A's pooled unit economics with Pattern B's dedicated data/tool silos using **Private Service Connect (PSC) Spokes** and **Zero-Downtime Tier Migration**.
