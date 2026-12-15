# Part 1 (Foundations & Pattern A: The Governed Pool): Internal Architecture & Implementation Guide (`v0.2.0`)

*What we built in the Pattern A pooled reference implementation, how the Disaggregated Brain and 5-Hop governance pipeline execute end-to-end, how the Terraform modules pass through to Pattern B (Silo) and Pattern C (Hybrid PSC), and how all 10 multi-cloud SaaS targets verify live.*

**Contributors:** Google Cloud Forward Deployed Engineering & AI Architecture Team  
**Reference Codebase:** [`pattern-a-pooled/`](../../pattern-a-pooled/case-study-and-solution-architecture.md) · [`examples/pattern-a-pooled/`](../../examples/pattern-a-pooled/README.md) · [`core-cymbal-agent/`](../../core-cymbal-agent/runtime_pipeline.py)

---

## 1. What We Built

Part 1 (`PATTERN_A`) merges the foundational 3-pattern taxonomy, the reusable 5-Hop governance core (`core-cymbal-agent/runtime_pipeline.py`), and **Pattern A (The Governed Pool)** through the **Cymbal CloudOps** multi-tenant B2B SaaS reference platform. Cymbal serves competing enterprise tenants (**FinVault Bank**, `finvault` Enterprise tier, and **RetailStream**, `retailstream` Standard tier) inside a shared Google Cloud stack while enforcing cryptographic isolation across `Tenant ∩ User ∩ Agent`.

The Pattern A implementation delivers five core engineering components:

1. **Disaggregated Cloud Run & Sandbox Services (`cymbal-hub-prod` & `examples/pattern-a-pooled/`):**
   - **Ingress Gateway (`core-cymbal-agent/governance/hop1_edge_identity_pep.py`):** Strips caller-supplied `X-Tenant-ID` headers behind Cloud Armor WAF (`cymbal-pooled-edge-waf`), validates corporate OIDC + RFC 9449 `DPoP` proofs (`cnf.jkt`), checks `revoked_jti:{tenant}` in Memorystore, and signs asymmetric **Cloud KMS** (`ctx+jwt`) context tokens.
   - **Stateless Agent Orchestrators (`core-cymbal-agent/agents/shared_diagnostic_agent.py` & `finvault_compliance_agent.py`):** Independently deployed stateless **SRE Diagnostic Agent** and **Regulatory Compliance Agent** services verifying `ctx+jwt` with Cloud KMS public keys only (local cached JWKS) and zero standing tenant credentials.
   - **Stateless Runtime & Reference Sandbox Architecture (`pattern-a-pooled/solution-implementation/pattern_a_pooled_service.py`):** `pattern_a_pooled_service.py` wraps the 5-Hop runtime pipeline (while starter Dockerfiles in `examples/pattern-a-pooled/` run `uvicorn` on Cloud Run Gen2 `concurrency = 1`); Figures 3 and 4 document the production reference patterns for stateless per-turn worker recycling and per-session `gVisor` **Agent Sandboxes** (or GKE `SandboxClaim` pools with an irreversible `HTTP 403` tenant latch and `deletePolicy: Delete`).
   - **Out-of-Process Auth Manager & Credential Broker (`hop1` + `hop5`):** Mints per-tenant `2LO` STS tokens (using GCS-only **IAM CAB** for per-tenant custom skills buckets) and checks out strictly user-scoped `{tenant_id}:{user_id}:{connector}` `DPoP`-bound `3LO` OAuth tokens (`HTTP 401 CHALLENGE_3LO_OAUTH` / `MCP -32042` on missing or mismatched consent, with zero coworker fallback).
2. **Scoped IAM, Cloud KMS AEAD/CMEK & Memory Bank:**
   - Envelope-encrypted **Cloud Firestore** sessions (`{tenant_id}:{user_id}:{session_id}`), **Memory Bank in Gemini** guarded by server-side exact-match scopes (**Control 1**) + valid Cloud IAM CEL on `roles/aiplatform.memoryUser` (`'tenant_id' in ...` key-presence guard at 1,000+ tenants, or per-cell/Control 3B dedicated SAs with exact `tenant_id` + `agent_id` CEL; note `ListMemories`/`PurgeMemories` do not support `memoryScope` conditions), regional VPC-SC residency (**Control 3A**), and dedicated instance graduation (**Control 3B**), plus **Runtime Skills** in Cloud Storage (shared baseline + per-tenant GCS CAB folders).
3. **Database Kernel Isolation (`AlloyDB FORCE ROW LEVEL SECURITY` + `BigQuery` Isolation):**
   - Transaction-scoped `PgBouncer` (`pool_mode = transaction`, relying on `SELECT set_config('app.current_tenant_id', $1, true)` rather than `DISCARD ALL`, which PgBouncer skips in transaction pooling) under `FORCE ROW LEVEL SECURITY` (`pooled_gateway_and_rls.sql`, `LOGIN` / AlloyDB IAM role + `PERMISSIVE` + `AS RESTRICTIVE` `INSERT`/`UPDATE`/`DELETE` policies), alongside portable patterns across **Spanner (FGAC + `SQL SECURITY DEFINER` views)**, **Cloud SQL**, **Cloud Firestore**, and **BigQuery** (per-tenant datasets / parameterized queries for single-SA 1,000-tenant pools; `SESSION_USER()` Row Access Policies for per-tenant IAM SA cells/silos, demonstrated in `examples/pattern-a-pooled/`).
4. **Composable Terraform Blueprint (`pattern-a-pooled/terraform-starter/` & `examples/pattern-a-pooled/`):**
   - Provisions Cloud Armor WAF Priority 1000/1100 anti-spoofing + OWASP rules, Cloud Run Gen2 full-Linux microVM services (distinct from gVisor Agent Sandboxes / Gen1), Memorystore for Redis / Firestore token-bucket bulkheads, shared platform Cloud KMS KEK, and BigQuery/AlloyDB RLS schemas via `./deploy.sh && ./verify.sh`.
5. **10-Point Automated Red-Team Breach Suite (`pattern-a-pooled/breach-simulation-suite/run_breach_simulations.py`):**
   - Deterministically verifies 10 pooled breach simulations (`SIM 1` spoofed header + DLP through `SIM 4C` inline 3LO OAuth consent, including catalog pruning, cross-tenant memory namespace read block, AlloyDB RLS, FinOps token clamping, and Redis `HTTP 429` bulkheads) alongside `30/30` live multi-cloud SaaS flows.

---

## 2. Architecture Walkthrough Across the Four Planes

![Figure 1: Pattern A Pooled Multi-Tenant Platform Architecture](../../diagrams/pattern-a-pooled.svg)

![Figure 2: End-to-End Pattern A Pooled Request, Control Plane & 4-Target Egress Topology (v7)](../../diagrams/pattern-a-pooled-v7-topology.svg)

### A. Ingress & Control Plane (`hop1_edge_identity_pep.py`, `hop2_registry_pdp_callbacks.py`)
- **Header Hygiene, API Ingress & Optional CTA Gateway:** Cloud Armor Priority `1,000` drops unauthenticated `X-Tenant-ID` smuggling at the L7 edge; the **API Ingress Gateway (Cloud Run / Apigee; optional IAP + Identity Platform)** invokes Customer BYO IdP Federation (`1:1` OIDC/SAML issuer lock) as a sidecar, verifies `cnf.jkt` DPoP proofs, and routes to the inline **SaaS Service Endpoint (Authz PDP)** (reading cached config populated out-of-band by the **Admin Control Plane**) to mint a short-lived Cloud KMS `ECDSA P-256` `ctx+jwt` token (RFC 7515 IEEE P1363 64-byte `ES256` signature). A Google-managed **Client-to-Agent (CTA) Agent Gateway** (Model Armor + semantic policies) supports agents deployed in **Agent Runtime**, while **Cloud Run** uses a **Regional Application Load Balancer as an Agent Gateway (Preview)**.
- **Agent Registry Catalog Pruning (`Hop 2`):** `filter_ard_catalog` prunes unauthorized MCP schemas via `before_model_callback` and blocks `retailstream` calls to `agent://finvault/regulatory-compliance-agent` (`HTTP 403`), while pushing CEL & tool rules to the **Egress Agent Gateway**.

### B. Disaggregated Brain, `gVisor` Hands & Scoped Memory (`hop3_compute_finops_bulkhead.py`, `pattern_a_pooled_service.py`)
- **The Brain (Stateless Cloud Run Gen2) & The Hands (Out-of-Process `gVisor` Sandboxes):** Stateless turns run on Cloud Run Gen2 microVMs (with optional per-turn worker recycling in production, noting `post_fork()` client re-init overhead vs. `uvicorn` in the starter container), while stateful diagnostic sessions claim a dedicated per-session `gVisor` sandbox (Agent Sandboxes in Gemini or self-managed GKE `SandboxClaim` pool), latch `locked_tenant_id` write-once (`HTTP 403` on foreign turns), and destroy the sandbox on close (`never` recycled to pool).
- **Targeted Cache Eviction & Stampede Protection:** Memorystore for Redis eviction uses cursor-based `SCAN + UNLINK cache:{tenant}:*` (`<5s`, strictly banning `FLUSHALL`), while `acquire_single_flight_cache_lock` (`SET NX PX 5000`) prevents cache stampedes.

### C. Out-of-Process Auth Manager & Credential Broker (`hop1` & `hop5`)
- Holds standing secrets outside both the Brain and the Hands, verifying `ctx+jwt` + `SPIFFE` workload identity before minting short-lived `2LO` STS tokens (downscoped via **GCS-only IAM CAB** for per-tenant custom skills) or checking out strictly per-user `{tenant}:{user}` `DPoP`-bound `3LO` SaaS tokens (Jira / ServiceNow with human approval step-up).

### D. Egress Governance, Model Routing & Data Plane (`hop4_model_armor_guardrails.py`, `hop5_data_rls_and_otel.py`)
- **Inline Model Armor & Cloud DLP:** Screens prompts/tool outputs inline (`HTTP 400 / 422` on injection or Semantic NLC violations) and masks `US_SSN`, `IBAN_CODE`, and `SWIFT` pre-egress across all 4 governed target planes (Data Layer, Pooled MCP Servers, Gemini Models, and Enterprise SaaS & Pooled A2A).
- **Prefix Caching & RLS:** Pins zero-PII system instructions, tool schemas, and baseline skills above the model-specific threshold (`2,048` / `4,096` / `6,144` tokens) in `context caching in Gemini` (**up to 90%–95% off cached input tokens** on supported Gemini models) and enforces `SET LOCAL app.current_tenant_id` under PostgreSQL `FORCE ROW LEVEL SECURITY` (`PERMISSIVE + AS RESTRICTIVE` `INSERT`/`UPDATE`/`DELETE`, `0` foreign rows).

---

## 3. Three-Layer Security (`Tenant ∩ User ∩ Agent`) & Six-Step Code Flow

### Where the Four Policy Enforcement Points (PEPs) Live in the Repository

| **PEP Boundary** | **Repository Modules** | **What the Code Verifies** |
| --- | --- | --- |
| **1. Ingress Admission PEP** | [`core-cymbal-agent/governance/hop1_edge_identity_pep.py`](../../core-cymbal-agent/governance/hop1_edge_identity_pep.py) | Strips spoofed `X-Tenant-ID`, validates OIDC issuer + `DPoP` `cnf.jkt` + JTI deny-list, and signs `ctx+jwt` via Cloud KMS (optional CTA Gateway adds edge Model Armor screen). |
| **2. Runtime, Catalog & Sandbox PEP** | [`core-cymbal-agent/governance/hop2_registry_pdp_callbacks.py`](../../core-cymbal-agent/governance/hop2_registry_pdp_callbacks.py), [`hop3_compute_finops_bulkhead.py`](../../core-cymbal-agent/governance/hop3_compute_finops_bulkhead.py), [`pattern_a_pooled_service.py`](../../pattern-a-pooled/solution-implementation/pattern_a_pooled_service.py) | Verifies `ctx+jwt` locally via cached public JWKS, prunes unauthorized MCP tools (`HTTP 403`), enforces per-tenant RPM/TPM token buckets (`HTTP 429`), and enforces CoW turn wipe / per-session `gVisor` `403` latch. |
| **3. Outbound AI Safety & DLP PEP** | [`core-cymbal-agent/governance/hop4_model_armor_guardrails.py`](../../core-cymbal-agent/governance/hop4_model_armor_guardrails.py) | Screens prompts and tool payloads with Model Armor (`HTTP 400/422`) and redacts PII/IBAN/SSN via Cloud DLP prior to model, MCP, or SaaS egress. |
| **4. 3LO Vault & Kernel RLS Data PEP** | [`core-cymbal-agent/governance/hop5_data_rls_and_otel.py`](../../core-cymbal-agent/governance/hop5_data_rls_and_otel.py), [`pooled_gateway_and_rls.sql`](../../pattern-a-pooled/solution-implementation/pooled_gateway_and_rls.sql) | Verifies `{tenant}:{user}` `DPoP` `3LO` binding (`HTTP 401` on mismatch), binds `SET LOCAL app.current_tenant_id` under `FORCE ROW LEVEL SECURITY`, and emits Zero-PII BigQuery OTel spans. |

### Tracing a Pooled Request Across Six Steps

1. **Step 1: Customer BYO IdP SSO + DPoP Exchange:** Caller authenticates through their corporate IdP (Okta, Entra ID, Ping via Cloud Identity Platform or issuer-bound OIDC/SAML JWKS, `1:1` issuer lock to `finvault` or `retailstream`) and binds `cnf.jkt`. (Workload Identity Federation / Cloud STS stays strictly downstream in **The Vault** for 2LO workload access.)
2. **Step 2: API Ingress Header Strip, Optional CTA & KMS `ctx+jwt` Sign:** Cloud Armor + API Ingress Gateway strip untrusted headers, check Agent Registry entitlement, and sign `ctx+jwt` (optionally fronted by CTA Agent Gateway for edge Model Armor input screening).
3. **Step 3: Stateless Turn Hydration & Sandbox Dispatch:** Cloud Run orchestrator (**The Brain**) verifies `ctx+jwt` with public JWKS, hydrates CMEK Firestore session + `memoryScope` CEL-locked Memory Bank + GCS Runtime Skills, and dispatches untrusted code to out-of-process `gVisor` **Agent Sandboxes** (**The Hands**).
4. **Step 4: Brokered `2LO` & `3LO` Checkout:** Auth Manager & Credential Broker (**The Vault**) verify `ctx+jwt` + workload SPIFFE identity before minting `2LO` STS tokens or checking out Priya's `3LO` Jira handle.
5. **Step 5: Egress Agent Gateway Screening & Bulkheads:** Memorystore for Redis enforces per-tenant RPM/TPM and tier-clamped thinking caps (`HTTP 429`), Agent Registry enforces CEL/tool rules, Model Armor blocks injection (`HTTP 400`), and Cloud DLP masks `IBAN`/`SSN`.
6. **Step 6: Forced RLS Query, Prefix Cache & Scoped Consolidation:** AlloyDB/BigQuery returns strictly authorized `finvault` rows (`0` foreign rows), Gemini serves over the shared `>= 4k` immutable prefix cache (up to 90% off cached input), and Memory Bank consolidates within `finvault`'s scope.

---

## 4. Composable Terraform Architecture & Passthrough to Pattern B (Silo) and Pattern C (Hybrid PSC)

| **Terraform Module / Layer** | **What It Provisions** | **How Pattern A, Pattern B, and Pattern C Reuse It** |
| --- | --- | --- |
| **Ingress & BYO IdP (`cymbal_pooled_waf`)** | Cloud Armor Priority 1000/1100 WAF rules, Cloud KMS asymmetric `ctx+jwt` signing key, Customer BYO IdP OIDC/SAML issuer bindings (Cloud Identity Platform), and GCS-only 2LO Cloud STS / IAM CAB broker SA. | **Pattern A & C:** Deployed once in the shared Hub project. **Pattern B:** Stamped per tenant inside each dedicated sovereign project. |
| **Stateless Agent Runtime (`Cloud Run Gen2 microVM`)** | Per-agent Cloud Run v2 services (`SRE Diagnostic Agent`, `Regulatory Compliance Agent`), `SPIFFE` workload identities, and out-of-process `gVisor` sandboxes. | **Pattern A & C:** Shared stateless orchestrator pool. **Pattern B:** Dedicated single-tenant runtime + Confidential GKE (`AMD SEV-SNP` CPU + `Intel TDX / H100` GPU) Gemma 3 (27B). |
| **Scoped GCS CAB & Cloud KMS (`AEAD` / `CMEK`)** | Single shared 2LO broker SA downscoped via **GCS-only IAM CAB** for custom skills + server-side Memory proxy (or optional `<=100`-binding per-cell SAs), shared platform Cloud KMS KEK wrapping per-tenant AEAD DEKs (Pattern A 1,000+ tenant scale), and dedicated per-tenant CMEK keys in Patterns B/C. | **Pattern A, B & C:** Scales cleanly past 1,000+ pooled tenants while enabling sub-60s IAM+HSM kill-switch in Pattern B. |
| **Data & Network Plane (`RLS` vs. `/28 PSC` vs. `VPC-SC`)** | Pooled AlloyDB `FORCE RLS` + BigQuery per-tenant datasets / `SESSION_USER()` RAPs (`examples/pattern-a-pooled/`). | **Pattern A:** Shared RLS store. **Pattern C:** Unidirectional `/28` PSC Spoke (atomic Firestore CAS cutover). **Pattern B:** Dedicated VPC-SC (`0.0.0.0/0` denied) + IAM PAB silo. |

---

## 5. Built vs. Simulated vs. Target Roadmap, 10-SaaS Matrix & Local Verification

| **Category** | **Verified Components** |
| --- | --- |
| **Live Verified Cloud Resources (`cymbal-hub-prod` & `examples/pattern-a-pooled/`)** | Cloud Run Gen2 `cymbal-multi-tenant-patterns` & `mcp-oauth21-obo-gateway` (`Require authentication`), BigQuery `pattern_a_pooled_rls_entities` + `finvault_tenant_rls_policy` (`PA-BA-01` `1-7 of 7` -> `1-2 of 2` FinVault rows), Firestore noisy-neighbor RPM bulkhead (`HTTP 429`), Model Armor + Cloud Armor WAF (`PA-BA-02`, `PA-BA-03`), ThoughtSpot Cloud Spotter (`PA-BA-04`), and `30/30` live AWS Bedrock AgentCore MCP flows. |
| **Deterministic In-Repo Reference State Machines (`core-cymbal-agent/` & `pattern-a-pooled/`)** | 5-Hop cryptographic pipeline wrapper (`pattern_a_pooled_service.py`), `PgBouncer` + AlloyDB `FORCE ROW LEVEL SECURITY` DDL (`pooled_gateway_and_rls.sql`), and `10/10` automated breach simulations (`run_breach_simulations.py`), paired with architectural reference swimlanes (Figures 3–4) for per-turn worker recycle and per-session `gVisor` `SandboxClaim` latches. |
| **Target Managed Gemini & Google Cloud Roadmap Alignment** | Drop-in network-layer migration from in-process ADK interceptors to **Agent Gateway** (Cloud Run ambient Envoy + Direct VPC + **Secure Web Proxy**, Limited Preview in `us-central1` / `europe-west1`; Regional ALB inbound Preview) + **Agent Registry** CEL policies, native **Auth Manager** `3LO` vaults (`CYMBAL_NATIVE_AUTH_MGR_3LO`), and sub-tenant quota/billing exports (`CYMBAL_NATIVE_SUBTENANT_QUOTA`). |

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
python3 -B pattern-a-pooled/breach-simulation-suite/run_breach_simulations.py
python3 -B -m unittest core-cymbal-agent/tests/test_five_hop_pipeline.py -v
cd examples/pattern-a-pooled && ./deploy.sh && ./verify.sh
```

---

## Appendix · Shared Foundations & 3-Pattern Taxonomy Reference

### A.1 Shared 80% 5-Hop Governance Core (`core-cymbal-agent/`)

The foundational multi-tenant taxonomy (**Pattern A: Governed Pool**, **Pattern B: Dedicated Silo**, **Pattern C: Hybrid Bridge**) shares one reusable **80% Python ADK 5-Hop governance core** (`core-cymbal-agent/runtime_pipeline.py`, `<42 ms` p95 total control-plane overhead) across **FinVault Bank** (`finvault`, Enterprise tier) and **RetailStream** (`retailstream`, Standard tier) on **Cymbal CloudOps**.

1. **Five Deterministic Governance Hops (`core-cymbal-agent/governance/hop1..hop5`):**
   - **Hop 1 (`hop1_edge_identity_pep.py`):** Unconditionally strips client-supplied `X-Tenant-ID` headers behind Cloud Armor WAF (`cymbal-pooled-edge-waf`), validates corporate OIDC + RFC 9449 `DPoP` (`cnf.jkt`), checks `revoked_jti:{tenant}` in `0.4 ms`, and signs Cloud KMS `ECDSA P-256` `ctx+jwt` tokens (sub-millisecond local cached JWKS verify downstream).
   - **Hop 2 (`hop2_registry_pdp_callbacks.py`):** Filters Agent Registry capabilities per tenant and role, pruning unauthorized MCP tool schemas (`3,200 -> 192` tokens, `-94%` reduction) and blocking cross-tenant agent calls (`HTTP 403`).
   - **Hop 3 (`hop3_compute_finops_bulkhead.py`):** Enforces `120/600 RPM` Lua token buckets (`HTTP 429`), `4,000/8,000` thinking-token clamps, `SET NX PX 5000` single-flight cache locks, `<5s` targeted `SCAN + UNLINK cache:{tenant}:*` eviction, and `memoryScope` IAM CEL-scoped **Memory Bank in Gemini** (`L1–L5`).
   - **Hop 4 (`hop4_model_armor_guardrails.py`):** Screens inbound prompts and RAG/tool chunks inline with **Model Armor** (`HTTP 400 / 422`) and masks `US_SSN`, `IBAN_CODE`, and `SWIFT` with **Cloud DLP**.
   - **Hop 5 (`hop5_data_rls_and_otel.py`):** Checks out `{tenant}:{user}` `DPoP`-bound `3LO` OAuth grants (`HTTP 401 CHALLENGE_3LO_OAUTH` on missing consent), binds `set_config('app.current_tenant_id', ..., true)` under `FORCE ROW LEVEL SECURITY` (`0` foreign rows), and streams Zero-PII BigQuery OpenTelemetry FinOps spans (`0.10x` cached prefix weight).
2. **Runnable Zero-Edit Terraform Baseline (`examples/pattern-a-pooled/baseline-5hop/`):**
   - Deploys live Cloud Armor open vs. hardened WAF policies, live unprotected vs. zero-trust Model Armor templates, Cloud KMS `EC_SIGN_P256_SHA256`, and an authenticated Cloud Run Gen2 5-Hop gateway.
3. **107-Assertion Unit & Multi-Turn Trajectory Suite (`core-cymbal-agent/tests/test_five_hop_pipeline.py` & `scripts/run_agentic_eval_framework.py`):**
   - Verifies `100%` `pass@1` and `pass^5` across 24 multi-turn trajectories (`120` executions, `0.0%` cross-tenant or PII leakage).

---

## 2. Architecture Walkthrough Across the Four Planes

![Shared 5-Hop Multi-Tenant Agent Platform Architecture](../../diagrams/pattern-a-5hop-governance-baseline.svg)

### A. Ingress & Control Plane (`hop1_edge_identity_pep.py`, `hop2_registry_pdp_callbacks.py`)
- **Customer BYO IdP Federation (`1:1` Issuer Lock via Cloud Identity Platform):** External SaaS tenants federate corporate OIDC/SAML (`finvault` Okta/Workspace, `retailstream` Entra ID) with zero per-employee GCP IAM or Workforce Identity seats.
- **Asymmetric Cloud KMS `ctx+jwt`:** Signed once at ingress and verified via `60-min` in-memory JWKS caches across Hops 2–5 (`0` per-hop KMS RPCs).

### B. Disaggregated Brain, `gVisor` Hands & Scoped Memory (`hop3_compute_finops_bulkhead.py`)
- **Stateless Orchestration + Per-Session Sandboxes:** Cloud Run orchestrators hold zero standing tenant secrets and zero cross-turn session memory; untrusted code runs in isolated **Agent Sandboxes** (`gVisor`) while active sessions persist in CMEK-encrypted **Cloud Firestore**.

### C. Out-of-Process Auth Manager & Credential Broker (`hop1` & `hop5`)
- Enforces `Tenant ∩ User ∩ Agent` before minting short-lived `2LO` STS tokens (GCS-only IAM CAB for skills) or releasing strictly per-user `{tenant}:{user}` `DPoP`-bound `3LO` SaaS tokens.

### D. Egress Governance, Model Routing & Data Plane (`hop4` & `hop5`)
- Routes zero-PII instructions above the model-specific prefix threshold (`2,048` / `4,096` / `6,144` tokens) through **context caching in Gemini** (up to `90%–95%` off cached input on supported Gemini models), applies Model Armor + Cloud DLP on outbound/inbound tool flows, and enforces Outbox Saga idempotency (`SHA256(tenant_id || session_id || turn_id || tool_name || args_hash)`) for external SaaS mutations.

---

## 3. Three-Layer Security (`Tenant ∩ User ∩ Agent`) & Six-Step Code Flow

| **PEP Boundary** | **Repository Modules** | **What the Code Verifies** |
| --- | --- | --- |
| **1. Edge Admission PEP (`Hop 1`)** | [`core-cymbal-agent/governance/hop1_edge_identity_pep.py`](../../core-cymbal-agent/governance/hop1_edge_identity_pep.py) | Strips `X-Tenant-ID`, validates OIDC + `DPoP` + JTI deny-list (`~8 ms` p95), and signs `ctx+jwt`. |
| **2. Catalog & Bulkhead PEP (`Hops 2–3`)** | [`hop2_registry_pdp_callbacks.py`](../../core-cymbal-agent/governance/hop2_registry_pdp_callbacks.py), [`hop3_compute_finops_bulkhead.py`](../../core-cymbal-agent/governance/hop3_compute_finops_bulkhead.py) | Prunes unentitled MCP tools (`-94%`, `~4 ms`), enforces `120/600 RPM` + `4k/8k` thinking clamp (`~3 ms`), and scopes `L1–L5` Memory Bank. |
| **3. AI Guardrail & DLP PEP (`Hop 4`)** | [`hop4_model_armor_guardrails.py`](../../core-cymbal-agent/governance/hop4_model_armor_guardrails.py) | Runs inline Model Armor prompt/RAG screening + Cloud DLP PII masking (`HTTP 400/422` on violation). |
| **4. Data RLS, 3LO & OTel PEP (`Hop 5`)** | [`hop5_data_rls_and_otel.py`](../../core-cymbal-agent/governance/hop5_data_rls_and_otel.py) | Verifies strictly per-user `{tenant}:{user}` `3LO` `DPoP` binding, sets `SET LOCAL` RLS (`~1.8 ms`), and streams Zero-PII BigQuery OTel spans (`~2.8 ms`). |

### Tracing a Baseline Request Across Six Steps
1. **Step 1: OIDC + DPoP Proof:** Caller authenticates via Customer BYO IdP Federation (Cloud Identity Platform) and attaches a single-use `DPoP` proof.
2. **Step 2: Header Strip + Cloud KMS `ctx+jwt`:** Cloud Armor + Hop 1 strip forged headers and mint `ctx+jwt`.
3. **Step 3: Catalog Prune + Bulkhead & Memory Hydration:** Hop 2 prunes unauthorized tools (`HTTP 403` on private agent mismatch); Hop 3 checks `120/600 RPM` (`HTTP 429`) and hydrates scoped memory.
4. **Step 4: Brokered `2LO` / `3LO` Credentials:** Auth Manager & Broker verify `ctx+jwt` + workload SPIFFE identity.
5. **Step 5: Model Armor + Cloud DLP Egress Gate:** Hop 4 blocks prompt injection (`HTTP 400`) and redacts `SSN`/`IBAN` before model or SaaS calls.
6. **Step 6: Tiered Hop 5 Target Execution & Zero-PII OTel:** Dispatches to Pool (`Pattern A`), `/28` PSC Spoke (`Pattern C`), or Sovereign Silo (`Pattern B`) and logs Zero-PII BigQuery FinOps telemetry.

---

## 4. Composable Terraform Architecture & Passthrough Across Patterns A, B, and C

| **Architectural Plane** | **Shared 80% Core** | **20% Per-Pattern Declarative Delta (Pattern A Pool · Pattern B Silo · Pattern C Hybrid PSC)** |
| --- | --- | --- |
| **Control Plane** | Customer BYO IdP Federation (Cloud Identity Platform), Cloud Armor WAF, Cloud KMS `ctx+jwt`, Agent Registry, Model Armor, Cloud DLP | Shared Hub in **Pattern A & C**; dedicated per-tenant project + `VPC-SC` + `IAM PAB` in **Pattern B**. |
| **Compute Plane** | Stateless Cloud Run orchestrators (`ADK`/`LangGraph`/`BYO`), `gVisor` **Agent Sandboxes**, immutable shared prefix cache | Pooled in **Pattern A & C**; dedicated Confidential GKE (`AMD SEV-SNP` CPU + `Intel TDX / H100` Confidential GPU) **Gemma 3 (27B)** / regional Provisioned Throughput in **Pattern B**. |
| **Data Plane** | Cloud Firestore sessions, `memoryScope` CEL Memory Bank, Zero-PII OTel schema | Shared `FORCE RLS` (**Pattern A**), unidirectional `/28` PSC Spoke with atomic CAS cutover (**Pattern C**), or customer Cloud HSM CMEK silo with `41.2s` halt (**Pattern B**). |

---

## 5. Live Multi-Cloud (`Google Cloud + AWS Bedrock AgentCore MCP`) 10-SaaS Verification Matrix

Every baseline invariant is verified live across Google Cloud (`cymbal-hub-prod` & `cymbal-silo-prod`) and **AWS Bedrock AgentCore MCP Gateway** (`cymbal-a2a-mcp-gateway-suyxm3caof`, `us-east-1`, Targets `HXGGFMZBKE`..`C7EYM614F2`) backed by immutable **Amazon S3 Audit Ledgers**:

| SaaS ID & Product | AWS AgentCore Target ID & MCP Contract | Positive E2E Verification (`HTTP 200 ALLOW`) | Adversarial Red-Team Block (`403 / 401 / 400 / 423`) | Live S3 Audit Ledger |
| :--- | :--- | :--- | :--- | :--- |
| **`SAAS-01` ThoughtSpot Cloud (Spotter BI)** | **`HXGGFMZBKE`** (`READY`) • `mcp://cymbal/thoughtspot-spotter-bi-3lo` | `tenant="finvault"` -> `HTTP 200`, `2` authorized rows (`ENT-FV-001..002`), `0.90` cache discount | `retailstream` org spoof -> **`HTTP 403`** `CROSS_TENANT_THOUGHTSPOT_ORG_SPOOF_BLOCKED` • CMEK **`423`** | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/thoughtspot-spotter?format=json) |
| **`SAAS-02` Sigma Computing** | **`IZVODT083Q`** (`READY`) • `mcp://cymbal/sigma-computing-workbooks-3lo` | `tenant="retailstream"`, `wb-sigma-retailstream-checkout-02` -> `HTTP 200`, `1` row | `ua_tenant_id="finvault"` tamper -> **`HTTP 403`** `DENY_SIGMA_UA_TENANT_TAMPERING` • CMEK **`423`** | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/sigma-computing?format=json) |
| **`SAAS-03` ServiceNow ITSM & ITOM** | **`ZS9VGYHBQL`** (`READY`) • `mcp://retailstream/servicenow-itom-3lo` | `tenant="retailstream"`, `CHG0049218`, `3lo=True` -> `HTTP 200` live record | Missing 3LO consent (`seed_3lo=False`) -> **`HTTP 401`** `CHALLENGE_3LO_OAUTH` (`MCP -32042`) | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/servicenow-itsm?format=json) |
| **`SAAS-04` Veeva Vault RIM & Muse EDC** | **`TWQU0KSRVF`** (`READY`) • `mcp://finvault/veeva-muse-clinical-3lo` | `tenant="finvault"`, `FV-GXP-2026-04` -> `HTTP 200` + Cloud KMS `21 CFR Part 11` ECDSA sig | `retailstream` invoking restricted GxP MCP -> **`HTTP 403`** `TENANT_CONNECTOR_ACL_DENIED` | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/muse-poc?format=json) |
| **`SAAS-05` Salesforce CRM & Jira Cloud** | **`K5JAEFCQ6E`** (`READY`) • `mcp://finvault/salesforce-jira-escalation-3lo` | `tenant="finvault"`, raw IBAN/SWIFT masked -> `HTTP 200` + `[REDACTED-FINVAULT-IBAN]` | Raw egress PII inspection -> **`PASS`** (`raw_pii_leaked=False`, 100% Cloud DLP redacted) | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/salesforce-jira?format=json) |
| **`SAAS-06` Databricks Unity Catalog SQL** | **`TERCK8SLBP`** (`READY`) • `mcp://cymbal/databricks-unity-catalog-genie-3lo` | `tenant="finvault"`, `finvault_gold` -> `HTTP 200`, `2` authorized rows | `retailstream` accessing `finvault_gold` + `EXECUTE IMMEDIATE` -> **`HTTP 403`** | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/databricks-unity?format=json) |
| **`SAAS-07` Snowflake Cortex SQL v2** | **`CCMDEVZV2S`** (`READY`) • `mcp://cymbal/snowflake-cortex-analyst-sql-3lo` | `tenant="retailstream"`, `ROLE_CYMBAL_RETAILSTREAM` -> `HTTP 200`, `1` row | `USE SECONDARY ROLES ALL` escalation -> **`HTTP 403`** `SNOWFLAKE_SECONDARY_ROLES_BLOCKED` | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/snowflake-cortex?format=json) |
| **`SAAS-08` Workday HCM RaaS** | **`RAOTMUMJTZ`** (`READY`) • `mcp://finvault/workday-hcm-financials-raas-3lo` | `alice@finvault.com`, `SUP-ORG-FINVAULT-NA` -> `HTTP 200` + `[REDACTED_US_SSN]` | `bob@finvault.com` replaying Alice's 3LO token -> **`HTTP 401`** `PRINCIPAL_3LO_MISMATCH` | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/workday-raas?format=json) |
| **`SAAS-09` Datadog SRE & Observability** | **`G767QR3TQZ`** (`READY`) • `mcp://cymbal/datadog-observability-sre-3lo` | `tenant="finvault"`, `@tenant_id:finvault` -> `HTTP 200`, `2` sanitized APM spans | Log prompt injection payload -> **`HTTP 400`** `MODEL_ARMOR_LOG_PROMPT_INJECTION_BLOCKED` | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/datadog-sre?format=json) |
| **`SAAS-10` CrowdStrike Falcon & Okta** | **`C7EYM614F2`** (`READY`) • `mcp://cymbal/crowdstrike-falcon-okta-xdr-3lo` | `tenant="finvault"`, matching `dpop_jkt_fv_001` -> `HTTP 200` Falcon + Okta attestation | Stolen bearer replay with mismatched `dpop_jkt` -> **`HTTP 401`** `DPOP_PROOF_BINDING_MISMATCH` | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/crowdstrike-okta?format=json) |

### Run the Verification Suite Locally in 2 Minutes

```bash
python3 -B scripts/run_deep_forensic_audit.py
python3 -B -m unittest core-cymbal-agent/tests/test_five_hop_pipeline.py -v
python3 -B scripts/verify_5_third_party_saas_products.py
```

<!-- E2E_FLOW_START -->
<!-- Canonical Step-by-Step Logical & Technical E2E Flows served dynamically from diagrams/diagram_e2e_flows.json -->
<!-- E2E_FLOW_END -->
