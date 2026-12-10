# Part 1 (Reference Architecture & Taxonomy): Internal Architecture & Implementation Guide (`v0.2.0`)

*What we built in the shared 5-Hop reference codebase, how the Disaggregated Brain maps across Control, Compute, and Data planes, how the modules pass through to Pattern A (Pool), Pattern B (Silo), and Pattern C (Hybrid PSC), and how all 10 multi-cloud SaaS targets verify live.*

**Contributors:** Google Cloud Forward Deployed Engineering & AI Architecture Team  
**Reference Codebase:** [`core-cymbal-agent/`](../../core-cymbal-agent/runtime_pipeline.py) · [`workstream-1-reference-architecture/`](../../workstream-1-reference-architecture/1.1-architecture-taxonomy-and-diagrams.md) · [`examples/blog-01-5hop-baseline/`](../../examples/blog-01-5hop-baseline/README.md)

---

## 1. What We Built

Part 1 (`WS1`) establishes the foundational multi-tenant taxonomy (**Pattern A: Governed Pool**, **Pattern B: Dedicated Silo**, **Pattern C: Hybrid Bridge**) and the reusable **80% Python ADK 5-Hop governance core** (`core-cymbal-agent/runtime_pipeline.py`, `<42 ms` p95 total control-plane overhead) shared across **FinVault Bank** (`finvault`, Enterprise tier) and **RetailStream** (`retailstream`, Standard tier) on **Cymbal CloudOps**.

1. **Five Deterministic Governance Hops (`core-cymbal-agent/governance/hop1..hop5`):**
   - **Hop 1 (`hop1_edge_identity_pep.py`):** Unconditionally strips client-supplied `X-Tenant-ID` headers behind Cloud Armor WAF (`cymbal-pooled-edge-waf`), validates corporate OIDC + RFC 9449 `DPoP` (`cnf.jkt`), checks `revoked_jti:{tenant}` in `0.4 ms`, and signs Cloud KMS `ECDSA P-256` `ctx+jwt` tokens (sub-millisecond local cached JWKS verify downstream).
   - **Hop 2 (`hop2_registry_pdp_callbacks.py`):** Filters Agent Registry capabilities per tenant and role, pruning unauthorized MCP tool schemas (`3,200 -> 192` tokens, `-94%` reduction) and blocking cross-tenant agent calls (`HTTP 403`).
   - **Hop 3 (`hop3_compute_finops_bulkhead.py`):** Enforces `120/600 RPM` Lua token buckets (`HTTP 429`), `4,000/8,000` thinking-token clamps, `SET NX PX 5000` single-flight cache locks, `<5s` targeted `SCAN + UNLINK cache:{tenant}:*` eviction, and `memoryScope` IAM CEL-scoped **Memory Bank in Gemini** (`L1–L5`).
   - **Hop 4 (`hop4_model_armor_guardrails.py`):** Screens inbound prompts and RAG/tool chunks inline with **Model Armor** (`HTTP 400 / 422`) and masks `US_SSN`, `IBAN_CODE`, and `SWIFT` with **Cloud DLP**.
   - **Hop 5 (`hop5_data_rls_and_otel.py`):** Checks out `{tenant}:{user}` `DPoP`-bound `3LO` OAuth grants (`HTTP 401 CHALLENGE_3LO_OAUTH` on missing consent), binds `set_config('app.current_tenant', ..., true)` under `FORCE ROW LEVEL SECURITY` (`0` foreign rows), and streams Zero-PII BigQuery OpenTelemetry FinOps spans (`0.10x` cached prefix weight).
2. **Runnable Zero-Edit Terraform Baseline (`examples/blog-01-5hop-baseline/`):**
   - Deploys live Cloud Armor open vs. hardened WAF policies, live unprotected vs. zero-trust Model Armor templates, Cloud KMS `EC_SIGN_P256_SHA256`, and an authenticated Cloud Run Gen2 5-Hop gateway.
3. **107-Assertion Unit & Multi-Turn Trajectory Suite (`core-cymbal-agent/tests/test_five_hop_pipeline.py` & `scripts/run_agentic_eval_framework.py`):**
   - Verifies `100%` `pass@1` and `pass^5` across 24 multi-turn trajectories (`120` executions, `0.0%` cross-tenant or PII leakage).

---

## 2. Architecture Walkthrough Across the Four Planes

![Shared 5-Hop Multi-Tenant Agent Platform Architecture](../../diagrams/ws1-5hop-governance-baseline.svg)

### A. Ingress & Control Plane (`hop1_edge_identity_pep.py`, `hop2_registry_pdp_callbacks.py`)
- **Identity Platform + WIF (`1:1` Issuer Lock):** External SaaS tenants federate corporate OIDC/SAML (`finvault` Okta/Workspace, `retailstream` Entra ID) without Workforce Identity Federation or per-employee GCP service accounts.
- **Asymmetric Cloud KMS `ctx+jwt`:** Signed once at ingress and verified via `60-min` in-memory JWKS caches across Hops 2–5 (`0` per-hop KMS RPCs).

### B. Disaggregated Brain, `gVisor` Hands & Scoped Memory (`hop3_compute_finops_bulkhead.py`)
- **Stateless Orchestration + Per-Session Sandboxes:** Cloud Run orchestrators hold zero standing tenant secrets and zero cross-turn session memory; untrusted code runs in isolated **Agent Sandboxes** (`gVisor`) while active sessions persist in CMEK-encrypted **Cloud Firestore**.

### C. Out-of-Process Auth Manager & Credential Broker (`hop1` & `hop5`)
- Enforces `Tenant ∩ User ∩ Agent` before minting per-tenant `2LO` STS tokens or releasing `{tenant}:{user}` `DPoP`-bound `3LO` SaaS tokens.

### D. Egress Governance, Model Routing & Data Plane (`hop4` & `hop5`)
- Routes `>= 4,096`-token (`32,768`-token reference) zero-PII instructions through **context caching in Gemini** (`0.10x` cached input weight), applies Model Armor + Cloud DLP on outbound/inbound tool flows, and enforces Outbox Saga idempotency (`SHA256(tenant_id || session_id || turn_id || tool_name || args_hash)`) for external SaaS mutations.

---

## 3. Three-Layer Security (`Tenant ∩ User ∩ Agent`) & Six-Step Code Flow

| **PEP Boundary** | **Repository Modules** | **What the Code Verifies** |
| --- | --- | --- |
| **1. Edge Admission PEP (`Hop 1`)** | [`core-cymbal-agent/governance/hop1_edge_identity_pep.py`](../../core-cymbal-agent/governance/hop1_edge_identity_pep.py) | Strips `X-Tenant-ID`, validates OIDC + `DPoP` + JTI deny-list (`~8 ms` p95), and signs `ctx+jwt`. |
| **2. Catalog & Bulkhead PEP (`Hops 2–3`)** | [`hop2_registry_pdp_callbacks.py`](../../core-cymbal-agent/governance/hop2_registry_pdp_callbacks.py), [`hop3_compute_finops_bulkhead.py`](../../core-cymbal-agent/governance/hop3_compute_finops_bulkhead.py) | Prunes unentitled MCP tools (`-94%`, `~4 ms`), enforces `120/600 RPM` + `4k/8k` thinking clamp (`~3 ms`), and scopes `L1–L5` Memory Bank. |
| **3. AI Guardrail & DLP PEP (`Hop 4`)** | [`hop4_model_armor_guardrails.py`](../../core-cymbal-agent/governance/hop4_model_armor_guardrails.py) | Runs inline Model Armor prompt/RAG screening + Cloud DLP PII masking (`HTTP 400/422` on violation). |
| **4. Data RLS, 3LO & OTel PEP (`Hop 5`)** | [`hop5_data_rls_and_otel.py`](../../core-cymbal-agent/governance/hop5_data_rls_and_otel.py) | Verifies `{tenant}:{user}` `3LO` `DPoP` binding, sets `SET LOCAL` RLS (`~1.8 ms`), and streams Zero-PII BigQuery OTel spans (`~2.8 ms`). |

### Tracing a Baseline Request Across Six Steps
1. **Step 1 — OIDC + DPoP Proof:** Caller authenticates via Identity Platform + WIF and attaches a single-use `DPoP` proof.
2. **Step 2 — Header Strip + Cloud KMS `ctx+jwt`:** Cloud Armor + Hop 1 strip forged headers and mint `ctx+jwt`.
3. **Step 3 — Catalog Prune + Bulkhead & Memory Hydration:** Hop 2 prunes unauthorized tools (`HTTP 403` on private agent mismatch); Hop 3 checks `120/600 RPM` (`HTTP 429`) and hydrates scoped memory.
4. **Step 4 — Brokered `2LO` / `3LO` Credentials:** Auth Manager & Broker verify `ctx+jwt` + workload SPIFFE identity.
5. **Step 5 — Model Armor + Cloud DLP Egress Gate:** Hop 4 blocks prompt injection (`HTTP 400`) and redacts `SSN`/`IBAN` before model or SaaS calls.
6. **Step 6 — Tiered Hop 5 Target Execution & Zero-PII OTel:** Dispatches to Pool (`Pattern A`), `/28` PSC Spoke (`Pattern C`), or Sovereign Silo (`Pattern B`) and logs Zero-PII BigQuery FinOps telemetry.

---

## 4. Composable Terraform Architecture & Passthrough Across Patterns A, B, and C

| **Architectural Plane** | **Shared 80% Core (`WS1`)** | **20% Per-Pattern Declarative Delta (`WS2` Pool · `WS3` Silo · `WS4` Hybrid PSC)** |
| --- | --- | --- |
| **Control Plane** | Identity Platform + WIF, Cloud Armor WAF, Cloud KMS `ctx+jwt`, Agent Registry, Model Armor, Cloud DLP | Shared Hub in **Pattern A & C**; dedicated per-tenant project + `VPC-SC` + `IAM PAB` in **Pattern B**. |
| **Compute Plane** | Stateless Cloud Run orchestrators (`ADK`/`LangGraph`/`BYO`), `gVisor` **Agent Sandboxes**, `32k` shared prefix cache | Pooled in **Pattern A & C**; dedicated Confidential GKE (`AMD SEV-SNP` CPU + `Intel TDX / H100` Confidential GPU) **Gemma 3 (27B)** / regional Provisioned Throughput in **Pattern B**. |
| **Data Plane** | Cloud Firestore sessions, `memoryScope` CEL Memory Bank, Zero-PII OTel schema | Shared `FORCE RLS` (**Pattern A**), unidirectional `/28` PSC Spoke with atomic CAS cutover (**Pattern C**), or customer Cloud HSM CMEK silo with `41.2s` halt (**Pattern B**). |

---

## 5. Live Multi-Cloud (`Google Cloud + AWS Bedrock AgentCore MCP`) 10-SaaS Verification Matrix

Every baseline invariant is verified live across Google Cloud (`cymbal-ge-hub-2026` & `cymbal-ge-silo-2026`) and **AWS Bedrock AgentCore MCP Gateway** (`cymbal-a2a-mcp-gateway-suyxm3caof`, `us-east-1`, Targets `HXGGFMZBKE`..`C7EYM614F2`) backed by immutable **Amazon S3 Audit Ledgers**:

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
