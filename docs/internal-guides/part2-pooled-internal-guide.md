# Part 2 (Pattern A — The Governed Pool): Internal Architecture & Implementation Guide (`v0.2.0`)

*What we built in the Pattern A pooled reference implementation, how the Disaggregated Brain and 5-Hop governance pipeline execute end-to-end, how the Terraform modules pass through to Pattern B (Silo) and Pattern C (Hybrid PSC), and how all 10 multi-cloud SaaS targets verify live.*

**Contributors:** Google Cloud Forward Deployed Engineering & AI Architecture Team  
**Reference Codebase:** [`workstream-2-pattern-a-pooled/`](../../workstream-2-pattern-a-pooled/2.1-case-study-and-solution-architecture.md) · [`examples/blog-02-pattern-a-pooled/`](../../examples/blog-02-pattern-a-pooled/README.md) · [`core-cymbal-agent/`](../../core-cymbal-agent/runtime_pipeline.py)

---

## 1. What We Built

Part 2 (`WS2`) implements **Pattern A (The Governed Pool)** through the **Cymbal CloudOps** multi-tenant B2B SaaS reference platform. Cymbal serves competing enterprise tenants—**FinVault Bank** (`finvault`, Enterprise tier) and **RetailStream** (`retailstream`, Standard tier)—inside a shared Google Cloud stack while enforcing cryptographic isolation across `Tenant ∩ User ∩ Agent`.

The Pattern A implementation delivers five core engineering components:

1. **Disaggregated Cloud Run & Sandbox Services (`cymbal-ge-hub-2026` & `examples/blog-02-pattern-a-pooled/`):**
   - **Ingress Gateway (`core-cymbal-agent/governance/hop1_edge_identity_pep.py`):** Strips caller-supplied `X-Tenant-ID` headers behind Cloud Armor WAF (`cymbal-pooled-edge-waf`), validates corporate OIDC + RFC 9449 `DPoP` proofs (`cnf.jkt`), checks `revoked_jti:{tenant}` in Memorystore, and signs asymmetric **Cloud KMS** (`ctx+jwt`) context tokens.
   - **Stateless Agent Orchestrators (`core-cymbal-agent/agents/shared_diagnostic_agent.py` & `finvault_agent_alpha.py`):** Independently deployed stateless **SRE Diagnostic Agent** and **Regulatory Compliance Agent** services verifying `ctx+jwt` with Cloud KMS public keys only (local cached JWKS) and zero standing tenant credentials.
   - **Per-Turn & Per-Session `gVisor` Sandboxes (`workstream-2-pattern-a-pooled/2.3-solution-implementation/pattern_a_pooled_service.py`):** Stateless Copy-on-Write (`CoW`) pre-fork + single-request concurrency for 1-turn dirty-page reclamation, paired with per-session `gVisor` **Agent Sandboxes** (or self-managed GKE `SandboxClaim` pools) enforcing an irreversible `HTTP 403 SESSION_POD_TENANT_LATCH_VIOLATION` tenant latch and `deletePolicy: Delete` teardown on session close.
   - **Out-of-Process Auth Manager & Credential Broker (`hop1` + `hop5`):** Mints per-tenant `2LO` STS tokens and checks out `{tenant_id}:{user_id}:{connector}` `DPoP`-bound `3LO` OAuth tokens (`HTTP 401 CHALLENGE_3LO_OAUTH` / `MCP -32042` on missing or mismatched consent).
2. **Per-Tenant IAM, Cloud KMS CMEK & Scoped Memory Bank:**
   - Envelope-encrypted **Cloud Firestore** sessions (`{tenant_id}:{user_id}:{session_id}`), **Memory Bank in Gemini** guarded by exact-match scopes (**Control 1**), Cloud IAM CEL on `roles/aiplatform.memoryUser` reading `aiplatform.googleapis.com/memoryScope` (**Control 2**), regional VPC-SC residency (**Control 3A**), and dedicated instance graduation (**Control 3B**), plus **Runtime Skills** in Cloud Storage (shared baseline + per-tenant KMS directories).
3. **Database Kernel Isolation (`AlloyDB FORCE ROW LEVEL SECURITY` + `BigQuery Row Access Policies`):**
   - Transaction-scoped `PgBouncer` (`pool_mode = transaction`, `DISCARD ALL`) executing `SELECT set_config('app.current_tenant', $1, true)` (`SET LOCAL`) under `FORCE ROW LEVEL SECURITY` (`pooled_gateway_and_rls.sql`), alongside portable isolation patterns across **Spanner (FGAC)**, **Cloud SQL**, **Cloud Firestore**, and live **BigQuery Row Access Policy** verification (`finvault_tenant_rls_policy` in `examples/blog-02-pattern-a-pooled/`).
4. **Composable Terraform Blueprint (`workstream-2-pattern-a-pooled/2.6-terraform-starter/` & `examples/blog-02-pattern-a-pooled/`):**
   - Provisions Cloud Armor WAF anti-spoofing rules, Cloud Run Gen2 `gVisor` services, Memorystore for Redis / Firestore token-bucket bulkheads, Cloud KMS CMEK keys, and BigQuery/AlloyDB RLS schemas cleanly in any sandbox project via `./deploy.sh && ./verify.sh`.
5. **10-Point Automated Red-Team Breach Suite (`workstream-2-pattern-a-pooled/2.5-breach-simulation-suite/run_breach_simulations.py`):**
   - Deterministically blocks all 10 pooled attack vectors (`V1` spoofed header -> `V10` confused-deputy `3LO` / per-session sandbox hijack) alongside `30/30` live multi-cloud SaaS flows.

---

## 2. Architecture Walkthrough Across the Four Planes

![Figure 1: Pattern A Pooled Multi-Tenant Platform Architecture](../../diagrams/ws2-pattern-a-pooled.svg)

![Figure 2: End-to-End Pattern A Pooled Request, Control Plane & 4-Target Egress Topology (v7)](../../diagrams/ws2-pattern-a-pooled-v7-topology.svg)

### A. Ingress & Control Plane (`hop1_edge_identity_pep.py`, `hop2_registry_pdp_callbacks.py`)
- **Header Hygiene, API Ingress & Optional CTA Gateway:** Cloud Armor Priority `1,000` drops unauthenticated `X-Tenant-ID` smuggling at the L7 edge; the **API Ingress Gateway (Cloud Run + IAP / Apigee)** binds `1:1` OIDC issuer claims (`finvault` Okta vs. `retailstream` Entra ID) to `cnf.jkt` and delegates to the SaaS Control Plane to mint a short-lived Cloud KMS `ECDSA P-256` `ctx+jwt` token. A Google-managed **Client-to-Agent (CTA) Agent Gateway** can optionally front ingress strictly for **Model Armor** input screening (keeping auth, DPoP, and KMS signing in API Ingress).
- **Agent Registry Catalog Pruning (`Hop 2`):** `filter_ard_catalog` prunes unauthorized MCP schemas via `before_model_callback` and blocks `retailstream` calls to `agent://finvault/private-agent-alpha-regulatory` (`HTTP 403`), while pushing CEL & tool rules to the **Egress Agent Gateway**.

### B. Disaggregated Brain, `gVisor` Hands & Scoped Memory (`hop3_compute_finops_bulkhead.py`, `pattern_a_pooled_service.py`)
- **The Brain (Stateless Cloud Run) & The Hands (Out-of-Process `gVisor` Sandboxes):** Stateless turns fork ephemeral workers with Copy-on-Write (`CoW`) heap reclamation (`prctl(PR_SET_DUMPABLE, 0)`, single-request concurrency), while stateful diagnostic sessions claim a dedicated per-session `gVisor` sandbox (Agent Sandboxes in Gemini or self-managed GKE `SandboxClaim` pool), latch `locked_tenant_id` write-once (`HTTP 403` on foreign turns), and destroy the sandbox on close (`never` recycled to pool).
- **Targeted Cache Eviction & Stampede Protection:** Memorystore for Redis eviction uses cursor-based `SCAN + UNLINK cache:{tenant}:*` (`<5s`, strictly banning `FLUSHALL`), while `acquire_single_flight_cache_lock` (`SET NX PX 5000`) prevents cache stampedes.

### C. Out-of-Process Auth Manager & Credential Broker (`hop1` & `hop5`)
- Holds standing secrets outside both the Brain and the Hands, verifying `ctx+jwt` + `SPIFFE` workload identity before minting short-lived per-tenant `2LO` STS tokens or checking out `{tenant}:{user}` `DPoP`-bound `3LO` SaaS tokens (Jira / ServiceNow with human approval step-up).

### D. Egress Governance, Model Routing & Data Plane (`hop4_model_armor_guardrails.py`, `hop5_data_rls_and_otel.py`)
- **Inline Model Armor & Cloud DLP:** Screens prompts/tool outputs inline (`HTTP 400 / 422` on injection or Semantic NLC violations) and masks `US_SSN`, `IBAN_CODE`, and `SWIFT` pre-egress across all 4 governed target planes (Data Layer, Pooled MCP Servers, Gemini Models, and Enterprise SaaS & Pooled A2A).
- **Prefix Caching & RLS:** Pins `>= 4,096`-token immutable zero-PII system instructions, tool schemas, and baseline skills in `context caching in Gemini` (**up to 90% off cached input tokens**, as of Nov 2026) and enforces `SET LOCAL app.current_tenant` under PostgreSQL `FORCE ROW LEVEL SECURITY` (`PERMISSIVE + AS RESTRICTIVE`, `0` foreign rows).

---

## 3. Three-Layer Security (`Tenant ∩ User ∩ Agent`) & Six-Step Code Flow

### Where the Four Policy Enforcement Points (PEPs) Live in the Repository

| **PEP Boundary** | **Repository Modules** | **What the Code Verifies** |
| --- | --- | --- |
| **1. Ingress Admission PEP** | [`core-cymbal-agent/governance/hop1_edge_identity_pep.py`](../../core-cymbal-agent/governance/hop1_edge_identity_pep.py) | Strips spoofed `X-Tenant-ID`, validates OIDC issuer + `DPoP` `cnf.jkt` + JTI deny-list, and signs `ctx+jwt` via Cloud KMS (optional CTA Gateway adds edge Model Armor screen). |
| **2. Runtime, Catalog & Sandbox PEP** | [`core-cymbal-agent/governance/hop2_registry_pdp_callbacks.py`](../../core-cymbal-agent/governance/hop2_registry_pdp_callbacks.py), [`hop3_compute_finops_bulkhead.py`](../../core-cymbal-agent/governance/hop3_compute_finops_bulkhead.py), [`pattern_a_pooled_service.py`](../../workstream-2-pattern-a-pooled/2.3-solution-implementation/pattern_a_pooled_service.py) | Verifies `ctx+jwt` locally via cached public JWKS, prunes unauthorized MCP tools (`HTTP 403`), enforces per-tenant RPM/TPM token buckets (`HTTP 429`), and enforces CoW turn wipe / per-session `gVisor` `403` latch. |
| **3. Outbound AI Safety & DLP PEP** | [`core-cymbal-agent/governance/hop4_model_armor_guardrails.py`](../../core-cymbal-agent/governance/hop4_model_armor_guardrails.py) | Screens prompts and tool payloads with Model Armor (`HTTP 400/422`) and redacts PII/IBAN/SSN via Cloud DLP prior to model, MCP, or SaaS egress. |
| **4. 3LO Vault & Kernel RLS Data PEP** | [`core-cymbal-agent/governance/hop5_data_rls_and_otel.py`](../../core-cymbal-agent/governance/hop5_data_rls_and_otel.py), [`pooled_gateway_and_rls.sql`](../../workstream-2-pattern-a-pooled/2.3-solution-implementation/pooled_gateway_and_rls.sql) | Verifies `{tenant}:{user}` `DPoP` `3LO` binding (`HTTP 401` on mismatch), binds `SET LOCAL app.current_tenant` under `FORCE ROW LEVEL SECURITY`, and emits Zero-PII BigQuery OTel spans. |

### Tracing a Pooled Request Across Six Steps

1. **Step 1 — Customer BYO IdP SSO + DPoP Exchange:** Caller authenticates through their corporate IdP (Okta, Entra ID, Ping via Cloud Identity Platform or issuer-bound OIDC/SAML JWKS, `1:1` issuer lock to `finvault` or `retailstream`) and binds `cnf.jkt`. (Workload Identity Federation / Cloud STS stays strictly downstream in **The Vault** for 2LO workload access.)
2. **Step 2 — API Ingress Header Strip, Optional CTA & KMS `ctx+jwt` Sign:** Cloud Armor + API Ingress Gateway strip untrusted headers, check Agent Registry entitlement, and sign `ctx+jwt` (optionally fronted by CTA Agent Gateway for edge Model Armor input screening).
3. **Step 3 — Stateless Turn Hydration & Sandbox Dispatch:** Cloud Run orchestrator (**The Brain**) verifies `ctx+jwt` with public JWKS, hydrates CMEK Firestore session + `memoryScope` CEL-locked Memory Bank + GCS Runtime Skills, and dispatches untrusted code to out-of-process `gVisor` **Agent Sandboxes** (**The Hands**).
4. **Step 4 — Brokered `2LO` & `3LO` Checkout:** Auth Manager & Credential Broker (**The Vault**) verify `ctx+jwt` + workload SPIFFE identity before minting `2LO` STS tokens or checking out Priya's `3LO` Jira handle.
5. **Step 5 — Egress Agent Gateway Screening & Bulkheads:** Memorystore for Redis enforces per-tenant RPM/TPM and tier-clamped thinking caps (`HTTP 429`), Agent Registry enforces CEL/tool rules, Model Armor blocks injection (`HTTP 400`), and Cloud DLP masks `IBAN`/`SSN`.
6. **Step 6 — Forced RLS Query, Prefix Cache & Scoped Consolidation:** AlloyDB/BigQuery returns strictly authorized `finvault` rows (`0` foreign rows), Gemini serves over the shared `>= 4k` immutable prefix cache (up to 90% off cached input), and Memory Bank consolidates within `finvault`'s scope.

---

## 4. Composable Terraform Architecture & Passthrough to Pattern B (Silo) and Pattern C (Hybrid PSC)

| **Terraform Module / Layer** | **What It Provisions** | **How Pattern A (`WS2`), Pattern B (`WS3`), and Pattern C (`WS4`) Reuse It** |
| --- | --- | --- |
| **Ingress & BYO IdP (`cymbal_pooled_waf`)** | Cloud Armor Priority 1000/1100 WAF rules, Cloud KMS asymmetric `ctx+jwt` signing key, Customer BYO IdP OIDC/SAML issuer bindings, and Vault 2LO Cloud STS workload identity pool. | **Pattern A & C:** Deployed once in the shared Hub project. **Pattern B:** Stamped per tenant inside each dedicated sovereign project. |
| **Stateless Agent Runtime (`Cloud Run Gen2 microVM`)** | Per-agent Cloud Run v2 services (`SRE Diagnostic Agent`, `Regulatory Compliance Agent`), `SPIFFE` workload identities, and `gVisor` sandboxes. | **Pattern A & C:** Shared stateless orchestrator pool. **Pattern B:** Dedicated single-tenant runtime + Confidential GKE (`AMD SEV-SNP` CPU + `Intel TDX / H100` GPU) Gemma 3 (27B). |
| **Per-Tenant IAM & Cloud KMS (`CMEK`)** | Deterministic per-tenant service accounts, Cloud KMS CMEK keys (`finvault_memory_cmek`), and `memoryScope` IAM CEL bindings. | **Pattern A, B & C:** Instantiated uniformly per tenant (`for_each = var.tenants`), enabling `41.2s` HSM kill-switch in Pattern B. |
| **Data & Network Plane (`RLS` vs. `/28 PSC` vs. `VPC-SC`)** | Pooled AlloyDB `FORCE RLS` + BigQuery Row Access Policies (`examples/blog-02-pattern-a-pooled/`). | **Pattern A:** Shared RLS store. **Pattern C:** Unidirectional `/28` PSC Spoke (atomic Firestore CAS cutover). **Pattern B:** Dedicated VPC-SC (`0.0.0.0/0` denied) + IAM PAB silo. |

---

## 5. Built vs. Simulated vs. Target Roadmap, 10-SaaS Matrix & Local Verification

| **Category** | **Verified Components** |
| --- | --- |
| **Live Verified Cloud Resources (`cymbal-ge-hub-2026` & `examples/blog-02-pattern-a-pooled/`)** | Cloud Run Gen2 `cymbal-multi-tenant-patterns` & `mcp-oauth21-obo-gateway` (`Require authentication`), BigQuery `pattern_a_pooled_rls_entities` + `finvault_tenant_rls_policy` (`WS2-BA-01` `1-7 of 7` -> `1-2 of 2` FinVault rows), Firestore noisy-neighbor RPM bulkhead (`HTTP 429`), and `30/30` live AWS Bedrock AgentCore MCP flows. |
| **Deterministic In-Repo Reference State Machines (`core-cymbal-agent/` & `workstream-2/`)** | Stateless `CoW` pre-fork (`--max-requests=1`), per-session `gVisor` `SandboxClaim` `HTTP 403` latch (`pattern_a_pooled_service.py`), `PgBouncer` + AlloyDB `FORCE ROW LEVEL SECURITY` DDL (`pooled_gateway_and_rls.sql`), and `10/10` automated breach simulations (`run_breach_simulations.py`). |
| **Target Managed Gemini & Google Cloud Roadmap Alignment** | Drop-in network-layer migration from in-process ADK interceptors to **Managed Agent Gateway (Preview)** + **Agent Registry** CEL policies, native **Auth Manager** `3LO` vaults (`CYMBAL_NATIVE_AUTH_MGR_3LO`), and sub-tenant quota/billing exports (`CYMBAL_NATIVE_SUBTENANT_QUOTA`). |

### Pattern A Enforcement Across All 10 Live Multi-Cloud SaaS Targets (`AWS Bedrock AgentCore MCP`)

| SaaS & Target ID | Pattern A Pooled Control Enforced | Verified Red-Team Block | Live S3 Audit Ledger |
| :--- | :--- | :--- | :--- |
| **`SAAS-01` ThoughtSpot (`HXGGFMZBKE`)** | Pooled `tenant_id` Org-ID binding + `0.90` prefix cache | `HTTP 403` `CROSS_TENANT_THOUGHTSPOT_ORG_SPOOF_BLOCKED` | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/thoughtspot-spotter?format=json) |
| **`SAAS-02` Sigma Computing (`IZVODT083Q`)** | Pooled User Attribute (`ua_tenant_id`) cryptographic claim | `HTTP 403` `DENY_SIGMA_UA_TENANT_TAMPERING` | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/sigma-computing?format=json) |
| **`SAAS-03` ServiceNow ITSM (`ZS9VGYHBQL`)** | Per-user `3LO` OAuth vault + single-flight lock | `HTTP 401` `CHALLENGE_3LO_OAUTH` (`MCP -32042`) | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/servicenow-itsm?format=json) |
| **`SAAS-04` Veeva / Muse EDC (`TWQU0KSRVF`)** | Hop 2 Agent Registry tenant-connector allowlist | `HTTP 403` `TENANT_CONNECTOR_ACL_DENIED` | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/muse-poc?format=json) |
| **`SAAS-05` Salesforce & Jira (`K5JAEFCQ6E`)** | Hop 4 Cloud DLP IBAN/SWIFT masking pre-egress | `PASS` (`raw_pii_leaked=False`, 100% masked) | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/salesforce-jira?format=json) |
| **`SAAS-06` Databricks Unity (`TERCK8SLBP`)** | Unity Catalog schema binding (`finvault_gold`) + SQL guard | `HTTP 403` cross-catalog / `EXECUTE IMMEDIATE` block | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/databricks-unity?format=json) |
| **`SAAS-07` Snowflake Cortex (`CCMDEVZV2S`)** | Single-role `ROLE_CYMBAL_<TENANT>` + `SECONDARY ROLES NONE` | `HTTP 403` `SNOWFLAKE_SECONDARY_ROLES_BLOCKED` | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/snowflake-cortex?format=json) |
| **`SAAS-08` Workday HCM RaaS (`RAOTMUMJTZ`)** | Principal-bound `3LO` + Hop 4 `[REDACTED_US_SSN]` scrub | `HTTP 401` `PRINCIPAL_3LO_MISMATCH` | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/workday-raas?format=json) |
| **`SAAS-09` Datadog SRE (`G767QR3TQZ`)** | `@tenant_id` APM scope + Hop 4 Model Armor log screen | `HTTP 400` `MODEL_ARMOR_LOG_PROMPT_INJECTION_BLOCKED` | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/datadog-sre?format=json) |
| **`SAAS-10` CrowdStrike / Okta (`C7EYM614F2`)** | Sender-constrained `DPoP` (`jkt`) token binding on every call | `HTTP 401` `DPOP_PROOF_BINDING_MISMATCH` | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/crowdstrike-okta?format=json) |

### Run the Verification Suite Locally in 2 Minutes

```bash
python3 -B workstream-2-pattern-a-pooled/2.5-breach-simulation-suite/run_breach_simulations.py
python3 -B -m unittest core-cymbal-agent/tests/test_five_hop_pipeline.py -v
cd examples/blog-02-pattern-a-pooled && ./deploy.sh && ./verify.sh
```

<!-- E2E_FLOW_START -->
<!-- Canonical Step-by-Step Logical & Technical E2E Flows served dynamically from diagrams/diagram_e2e_flows.json -->
<!-- E2E_FLOW_END -->
