# Part 4 (Pattern C — Hybrid Hub-and-Spoke & Live Tiering): Internal Architecture & Implementation Guide (`v0.2.0`)

*What we built in the Pattern C governed hub-and-spoke implementation, how unidirectional `/28` Private Service Connect spokes and atomic Firestore CAS live tier upgrades execute end-to-end, and how all 10 multi-cloud SaaS targets verify live.*

**Contributors:** Google Cloud Forward Deployed Engineering & AI Architecture Team  
**Reference Codebase:** [`workstream-4-pattern-c-hybrid/`](../../workstream-4-pattern-c-hybrid/4.1-case-study-and-solution-architecture.md) · [`examples/blog-04-pattern-c-hybrid/`](../../examples/blog-04-pattern-c-hybrid/README.md) · [`core-cymbal-agent/`](../../core-cymbal-agent/runtime_pipeline.py)

---

## 1. What We Built

Part 4 (`WS4`) implements **Pattern C (Hybrid Bridge / Governed Hub-and-Spoke)** on **Cymbal CloudOps**, keeping Hops 1–4 inside the shared Pattern A Hub while routing Enterprise tenants over unidirectional **`/28` Private Service Connect (`PSC`)** spokes to dedicated CMEK databases and private MCP servers—and graduating live tenants (`retailstream` -> Enterprise PSC Spoke) with **zero downtime and `0` dropped sessions**.

1. **Dynamic Hub Tier Router (`pattern_c_hybrid_router_and_migrator.py`):**
   - Resolves signed `ctx+jwt` `tenant_id` against an atomic Firestore routing table (`pool://` vs. `psc://`), blocking any Standard-tier attempt to dial an Enterprise spoke (`HTTP 403 HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED`).
2. **Unidirectional `/28` Private Service Connect Spokes (`4.6-terraform-hybrid-psc-blueprint/main.tf` & `examples/blog-04-pattern-c-hybrid/`):**
   - Connects Hub Cloud Run Direct VPC Egress (`cymbal-pattern-c-hub-vpc`, `10.240.0.0/24`; production `/28` PSC NAT resides in the Producer Spoke VPC alongside `ServiceAttachment`) into isolated producer `ServiceAttachment` endpoints (`cymbal-pattern-c-finvault-spoke-vpc`, `10.140.0.0/24` in `cymbal-ge-silo-2026`), allowing `100+` enterprise spokes to reuse overlapping RFC 1918 CIDRs (`10.40.0.0/20`) with zero VPC peering sprawl.
3. **3-Phase Zero-Downtime Tier Upgrade Coordinator (`execute_zero_downtime_tier_upgrade`):**
   - Executes `SHADOW_SYNC` dual-writes (`route_epoch = N`), historical backfill + Cloud KMS CMEK re-encryption + `SHA-256` row/vector parity verification, and an atomic Firestore Compare-And-Swap (`CAS`) pointer flip (`route_epoch = N + 1`) with a `30s` graceful drain (`dropped_sessions == 0`, instance-scoped without mutating global `TENANT_PROFILES`).
4. **Automated Zero-Downtime Migration & Security Suite (`run_tier_migration_suite.py`):**
   - Verifies steady-state dual routing (`finvault` -> PSC Spoke, `retailstream` -> Shared Pool), live `retailstream` promotion (`4,000` -> `8,000` output token cap, `0` dropped turns), and cross-spoke impersonation rejection (`HTTP 403`).

---

## 2. Architecture Walkthrough Across the Four Planes

![Pattern C Governed Hub-and-Spoke Hybrid Architecture](../../diagrams/ws4-pattern-c-hybrid.svg)

### A. Shared Hub Ingress & Dynamic Tier Router (`pattern_c_hybrid_router_and_migrator.py`)
- Commercial and Enterprise callers enter the same Identity Platform + WIF and Cloud Armor / IAP ingress gateway; `route_and_invoke` binds the verified `ctx+jwt` tenant claim to its authorized storage/MCP target.

### B. Shared Stateless Compute Plane + 1-Turn Heap Hygiene
- Hub Cloud Run orchestrators and per-session `gVisor` **Agent Sandboxes** serve both tiers over the shared `>= 4,096`-token (`32,768`-token reference) Gemini prefix cache while purging per-turn state after execution.

### C. Auth Manager Vault & Spoke CMEK Re-Keying
- Mints spoke-scoped `2LO` tokens and preserves `{tenant}:{user}` `DPoP`-bound `3LO` OAuth sessions (`Atlassian Jira Cloud` `SCRUM-5` & `SCRUM-6`) seamlessly across tier promotion.

### D. Dual Data Plane (Shared `FORCE RLS` Pool + Unidirectional `/28` PSC Spokes)
- Standard tenants query pooled RLS storage; Enterprise tenants traverse consumer PSC endpoints (`10.10.0.50:443`) into customer-CMEK AlloyDB/BigQuery and private MCP servers with zero reverse network path into the Hub.

---

## 3. Three-Layer Security (`Tenant ∩ User ∩ Agent`) & Three-Phase Live Promotion Flow

| **PEP / State Boundary** | **Repository Modules** | **What the Code Verifies** |
| --- | --- | --- |
| **1. Hub Tier Router & Spoke ACL PEP** | [`pattern_c_hybrid_router_and_migrator.py`](../../workstream-4-pattern-c-hybrid/4.3-solution-implementation/pattern_c_hybrid_router_and_migrator.py) | Verifies `ctx+jwt` `tenant_id` matches the target PSC `ServiceAttachment` owner (`HTTP 403` on spoke impersonation). |
| **2. `SHADOW_SYNC` & `SHA-256` Parity Gate** | [`pattern_c_hybrid_router_and_migrator.py`](../../workstream-4-pattern-c-hybrid/4.3-solution-implementation/pattern_c_hybrid_router_and_migrator.py), [`run_tier_migration_suite.py`](../../workstream-4-pattern-c-hybrid/4.5-zero-downtime-tier-upgrade-suite/run_tier_migration_suite.py) | Dual-writes new turns while backfilling and re-encrypting historical rows under spoke CMEK; aborts cutover if `SHA-256` parity drift != `0`. |
| **3. Atomic Firestore CAS Cutover & Drain** | [`pattern_c_hybrid_router_and_migrator.py`](../../workstream-4-pattern-c-hybrid/4.3-solution-implementation/pattern_c_hybrid_router_and_migrator.py), [`examples/blog-04-pattern-c-hybrid/`](../../examples/blog-04-pattern-c-hybrid/README.md) | Increments `route_epoch: N -> N+1` in one Firestore CAS transaction (atomic cutover), drains `epoch N` turns over `30s`, and purges old pool rows. |

### Tracing a Zero-Downtime Promotion Across Six Steps
1. **Step 1 — Provision `/28` PSC Spoke:** Terraform stamps the spoke VPC, CMEK key, AlloyDB/BigQuery store, and `ServiceAttachment`.
2. **Step 2 — Enable `SHADOW_SYNC` (`epoch N`):** Reads stay on Shared Pool; writes dual-commit to Pool and Spoke.
3. **Step 3 — Backfill & CMEK Re-Encrypt:** Historical tenant records and embeddings stream over PSC into the spoke CMEK store.
4. **Step 4 — Verify `100%` `SHA-256` Parity:** Row counts, primary keys, and vector checksums match deterministically.
5. **Step 5 — Execute Atomic CAS Flip (`epoch N+1`):** Firestore routing pointer flips to `psc://...` with zero dropped turns and automatic Enterprise policy promotion (`8,000` token cap).
6. **Step 6 — `30s` Epoch Drain & Pool Cleanup:** In-flight `epoch N` turns complete cleanly before pooled historical rows are tombstoned and unlinked.

---

## 4. Composable Terraform Architecture & Cross-Pattern Reuse

| **Component** | **Pattern C Configuration (`4.6-terraform-hybrid-psc-blueprint/`)** | **Why It Avoids VPC Peering Sprawl** |
| --- | --- | --- |
| **Hub Consumer VPC (`cymbal-pattern-c-hub-vpc`)** | Cloud Run Direct VPC Egress + PSC consumer forwarding rule. | Scales well past VPC Peering's 25-network ceiling via regional PSC endpoints. |
| **Spoke Producer VPC (`cymbal-pattern-c-finvault-spoke-vpc`)** | Internal LB + `/28` PSC NAT subnet (`10.240.10.0/28`) + `ServiceAttachment`. | Every enterprise spoke can reuse `10.40.0.0/20` with zero CIDR conflicts and strictly unidirectional Hub -> Spoke TCP initiation. |

---

## 5. Pattern C Enforcement Across All 10 Live Multi-Cloud SaaS Targets (`AWS Bedrock AgentCore MCP`)

| SaaS & Target ID | Pattern C Hybrid PSC Control Enforced | Verified Spoke Impersonation Block | Live S3 Audit Ledger |
| :--- | :--- | :--- | :--- |
| **`SAAS-01` ThoughtSpot (`HXGGFMZBKE`)** | Hub-routed Liveboard cutover from Pool to Enterprise PSC Spoke | `HTTP 403` `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/thoughtspot-spotter?format=json) |
| **`SAAS-02` Sigma Computing (`IZVODT083Q`)** | Atomic workbook route switch (`Pool -> FinVault PSC Spoke`) | `HTTP 403` cross-org / spoke route spoof blocked | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/sigma-computing?format=json) |
| **`SAAS-03` ServiceNow ITSM (`ZS9VGYHBQL`)** | Tier-aware `3LO` Vault routing across Hub and Enterprise Spoke | `HTTP 403` spoke spoof / `HTTP 401` missing 3LO | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/servicenow-itsm?format=json) |
| **`SAAS-04` Veeva / Muse EDC (`TWQU0KSRVF`)** | Spoke CMEK clinical enclave pinning via `/28` PSC endpoint | `HTTP 403` `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED` | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/muse-poc?format=json) |
| **`SAAS-05` Salesforce & Jira (`K5JAEFCQ6E`)** | Continuous Hub Cloud DLP IBAN/SWIFT scrub across spoke cutover | `HTTP 403` spoke spoof (`raw_pii_leaked=False`) | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/salesforce-jira?format=json) |
| **`SAAS-06` Databricks Unity (`TERCK8SLBP`)** | Dynamic SQL route switch from shared catalog to spoke catalog | `HTTP 403` cross-spoke Unity catalog spoof blocked | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/databricks-unity?format=json) |
| **`SAAS-07` Snowflake Cortex (`CCMDEVZV2S`)** | Spoke CMEK warehouse binding + `SECONDARY ROLES NONE` guard | `HTTP 403` spoke impersonation / role escalation | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/snowflake-cortex?format=json) |
| **`SAAS-08` Workday HCM RaaS (`RAOTMUMJTZ`)** | Zero-drop principal `3LO` continuity across `CAS` cutover | `HTTP 403` spoke spoof / `401` principal mismatch | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/workday-raas?format=json) |
| **`SAAS-09` Datadog SRE (`G767QR3TQZ`)** | Uninterrupted `@tenant_id` OTel spans through Phase 1->3 | `HTTP 403` spoke spoof / `400` log injection block | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/datadog-sre?format=json) |
| **`SAAS-10` CrowdStrike / Okta (`C7EYM614F2`)** | Continuous `DPoP` (`jkt`) binding across Hub -> PSC Spoke | `HTTP 403` spoke spoof / `401` `DPoP` replay block | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/crowdstrike-okta?format=json) |

### Run the Verification Suite Locally in 2 Minutes

```bash
python3 -B workstream-4-pattern-c-hybrid/4.5-zero-downtime-tier-upgrade-suite/run_tier_migration_suite.py
python3 -B -m unittest core-cymbal-agent/tests/test_five_hop_pipeline.py -v
cd examples/blog-04-pattern-c-hybrid && ./deploy.sh && ./verify.sh
```

<!-- E2E_FLOW_START -->
<!-- Canonical Step-by-Step Logical & Technical E2E Flows served dynamically from diagrams/diagram_e2e_flows.json -->
<!-- E2E_FLOW_END -->
