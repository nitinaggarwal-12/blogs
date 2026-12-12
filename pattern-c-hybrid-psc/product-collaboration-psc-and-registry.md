# Part 3.4: Collaborate with Product Teams & GA Field Enablement Playbook (Milestone 3 Output)

> **Workstream**: Part 3 — Hybrid Architecture (Pattern C) [Weeks 7–10 • Milestone 3]  
> **Milestone 3 Deliverable Output**: Cross-Project Registry & PSC Routing alignment + **GA Migration & Field Enablement Playbook**.

---

## 1. Product Collaboration Outcomes: Cross-Project Registry & PSC Routing

| Capability Area | Product Engineering Alignment | Field Implementation Pattern (`4.3` & `4.6`) |
| :--- | :--- | :--- |
| **Cross-Project Gemini on Google Cloud Agent Registry** | Enterprise tenants running dedicated spoke projects (`cymbal-finvault-silo-prod`) publish agent cards (`Regulatory Compliance Agent`) that must be discoverable by the central Ingress Hub (`cymbal-hybrid-hub-prod`) without exposing the spoke to other tenants. | Federated Firestore/Registry sync with cryptographic `tenant_id` PDP enforcement at Hop 2 + Private Service Connect (`PSC`) consumer forwarding rules. |
| **Private Service Connect (PSC) Spoke Bridge** | Eliminates VPC peering CIDR exhaustion across hundreds of enterprise spokes and supports VPC-SC ingress rules for the central router service account. | Producer `google_compute_service_attachment` in each tenant spoke + Consumer `google_compute_forwarding_rule` in the central Ingress Hub. |
| **Zero-Downtime Live Tier Migration (`Standard -> Enterprise`)** | Allows SaaS operators to upgrade an active customer from the shared Pooled runtime to a dedicated PSC Spoke mid-business-day with `0` dropped turns. | 3-Phase Silent Migration State Machine (`SHADOW_SYNC` $\rightarrow$ `ATOMIC_CUTOVER` $\rightarrow$ `DRAIN_AND_VERIFY`). |

---

## 2. GA Migration & Field Enablement Playbook (For FDEs, CEs & Architects)

### Step 1: Discovery & Workload Qualification (15-Minute Customer Triage)
Ask the customer three qualifying questions to select the right starting pattern:
1. **Are you building a B2B SaaS platform with >20 Standard-tier tenants where unit compute overhead is paramount?** $\rightarrow$ Start with **Pattern A (Pooled)**.
2. **Do 100% of your tenants mandate contractual physical project isolation, customer-revocable CMEK kill-switches, and VPC-SC perimeters?** $\rightarrow$ Deploy **Pattern B (Sovereign Silos)**.
3. **Do you offer tiered SaaS pricing (e.g., Standard/Pro on shared infrastructure + Enterprise/Regulated with dedicated data spokes and custom agents)?** $\rightarrow$ Deploy **Pattern C (Dynamic Hybrid)**.

### Step 2: Live Tier Upgrade Runbook (`Standard Pool -> Enterprise PSC Spoke`)
1. Run the Terraform Spoke module (`pattern-c-hybrid-psc/terraform-hybrid-psc-blueprint/`) to provision the customer's dedicated GCP project, Cloud KMS CMEK key, and PSC `ServiceAttachment`.
2. Trigger `execute_zero_downtime_tier_upgrade()` to replicate AlloyDB RLS rows (`WHERE tenant_id = '<tenant>'`) and Memory Bank Controls 1–3 namespaces to the dedicated spoke.
3. Verify `replication_lag_ms == 0` and `PSC_CONNECTION_ACCEPTED`, then commit the atomic Firestore route cutover.
4. Confirm in BigQuery OTel logs that subsequent turns route to `PATTERN_C_HYBRID_PSC_SPOKE` with an upgraded `HIGH` / `8,000 maxOutputTokens` budget and CMEK encryption.
