# Part 4 (Decision Guide, Agentic Triad & Multi-Cloud Federation): Internal Architecture & Implementation Guide (`v0.2.0`)

*What we built in the Part 4 capstone implementation, how Shared + Private Agent A2A delegation, Dynamic Runtime Skills in Cloud Storage, Zero-PII BigQuery FinOps OTel, and keyless Google Cloud <-> AWS Bedrock AgentCore federation execute end-to-end across all 10 SaaS targets.*

**Contributors:** Google Cloud Forward Deployed Engineering & AI Architecture Team  
**Reference Codebase:** [`decision-guide-agentic-triad/`](../../decision-guide-agentic-triad/pattern-comparison-and-decision-guide.md) · [`examples/decision-guide-agentic-triad/`](../../examples/decision-guide-agentic-triad/README.md) · [`core-cymbal-agent/agents/`](../../core-cymbal-agent/agents/shared_diagnostic_agent.py)

---

## 1. What We Built

Part 4 (`Decision Guide`) unifies **Pattern A (Pool)**, **Pattern C1/C2 (Hybrid PSC)**, and **Pattern B (Sovereign Silo)** behind a deterministic **3-Axis Topology Decision Model** (Axis 1 Project Sovereignty -> Pattern B; Axis 2 Data/CMEK Spoke -> Pattern C1; Axis 3 Dedicated Compute/GSU SLA -> Pattern C2; otherwise Pattern A), implements the **Multi-Tenant Agentic Triad** (`Shared SRE Diagnostic Agent` -> `A2A` -> `Private Regulatory Compliance Agent` + **Agent Registry `Skill`/`SkillRevision` (`SKILL.md`)** + **2LO/3LO MCP Hub**), and verifies keyless **Multi-Cloud Federation** from Google Cloud to **AWS Bedrock AgentCore MCP Gateway** across 10 enterprise SaaS platforms (`30/30` flows, `60/60` assertions).

1. **Shared + Private Agent A2A Catalog (`shared_diagnostic_agent.py` & `finvault_compliance_agent.py`):**
   - Hop 2 Agent Registry exposes `agent://cymbal/shared-incident-diagnostic-v2` to both `finvault` and `retailstream` while locking `agent://finvault/regulatory-compliance-agent` strictly to `finvault` (`HTTP 403` on `retailstream` discovery or invocation), propagating the signed `ctx+jwt` across `A2A` sub-agent hops without privilege escalation.
2. **Zero-Rebuild Dynamic Runtime Skills (`gs://cymbal-skills-<tenant>/`):**
   - `load_dynamic_runtime_config` (`F-02`) keeps baseline instructions warm in the immutable Gemini prefix cache while loading SHA-256-pinned tenant playbooks per turn from Cloud KMS-isolated Cloud Storage buckets (`0` container image rebuilds).
3. **Keyless Google Cloud <-> AWS Bedrock AgentCore MCP Bridge (`gcp_live_bridge.py` & `enterprise_5_saas_bi_mcp.py`):**
   - Federates Google Cloud workload tokens via keyless OIDC STS (`0` static AWS IAM keys) to `cymbal-a2a-mcp-gateway-suyxm3caof` (`us-east-1`, Amazon Cognito RS256 + Lambda MCP Proxy) and writes cryptographic receipts to `s3://cymbal-aws-federation-393036065405-us-east-1/cymbal-10saas-ledger/<target>/finvault.json`.
4. **Runnable A2A + Signed `ctx+jwt` + MCP + Zero-PII Telemetry Starter (`examples/decision-guide-agentic-triad/`):**
   - Deploys 3 authenticated Cloud Run Gen2 services (`a2a-orchestrator` -> `a2a-specialist` serving spec-valid `/.well-known/agent-card.json` + authenticated `/v1/a2a/extended-card` -> `mcp-tool-gateway` verifying OIDC + `X-Tenant-Context`) and BigQuery `otel_finops_chargeback` (`prompt_sha256`, `input_tokens`, `cached_tokens`, zero raw PII).

---

## 2. Architecture Walkthrough Across the Four Planes

![Architecture Pattern Selector & Agentic Triad](../../diagrams/decision-guide-pattern-selector.svg)

### A. 3-Axis Topology Decision Model (`pattern-comparison-and-decision-guide.md`)
- Evaluates three independent axes: **Axis 1 (Project & Control-Plane Sovereignty)** -> **Pattern B (Dedicated Sovereign Silo)**; **Axis 2 (Dedicated CMEK Data / Private PSC Spoke)** -> **Pattern C1 (Layer-Decoupled Hybrid)**; **Axis 3 (Dedicated Compute / GSU / Noisy-Neighbor SLA under Shared Control Plane)** -> **Pattern C2 (Tier-Based Hybrid)**; otherwise -> **Pattern A (Governed Pool)** in the contracted region, holding the 80% 5-Hop governance core constant.

### B. A2A Sub-Agent Delegation & Agent Registry Skills (`decision-guide-dynamic-skill-delegation-swimlane.svg`)
- Shared Diagnostic Agent delegates specialized compliance steps over `A2A` (`securitySchemes` + `GetExtendedAgentCard`, zero `allowed_tenants` in discovery cards) carrying the caller's signed `ctx+jwt`; Private Agent resolves scanned `SkillRevision` (`SKILL.md`) packages from **Agent Registry** (or SHA-256-pinned app runbooks from GCS) and executes scripts inside **Agent Sandboxes**.

### C. Keyless Multi-Cloud Credential Brokerage (`saas10-multicloud-a2a-mcp-bridge.svg`)
- Auth Manager & Broker exchange verified workload tokens for short-lived federated credentials without storing static AWS keys or cross-tenant OAuth tokens in container memory.

### D. Zero-PII BigQuery FinOps OTel & Feature-Flagged GA Sunset (`capstone-backlog-and-ga-roadmap.md`)
- Streams `cached_input_tokens` (`0.10x` weight), `uncached_input_tokens`, `thinking_tokens`, `skill_sha256`, and `raw_pii_logged = FALSE` to BigQuery, while feature flags (`CYMBAL_NATIVE_ARD_ACL_ENABLED`, `CYMBAL_NATIVE_AUTH_MGR_3LO`, `CYMBAL_NATIVE_CMEK_CACHE_SYNC`, `CYMBAL_NATIVE_SUBTENANT_QUOTA`, `CYMBAL_NATIVE_VERTEX_TENANT_BILLING`) govern clean migration to managed GA capabilities.

---

## 3. Three-Layer Security (`Tenant ∩ User ∩ Agent`) & A2A Delegation Code Flow

| **PEP Boundary** | **Repository Modules** | **What the Code Verifies** |
| --- | --- | --- |
| **1. Catalog & A2A Delegation PEP** | [`shared_diagnostic_agent.py`](../../core-cymbal-agent/agents/shared_diagnostic_agent.py), [`finvault_compliance_agent.py`](../../core-cymbal-agent/agents/finvault_compliance_agent.py), [`hop2_registry_pdp_callbacks.py`](../../core-cymbal-agent/governance/hop2_registry_pdp_callbacks.py) | Blocks unentitled `Private Compliance Agent` calls (`HTTP 403`), preserves signed `ctx+jwt` across A2A hops, and enforces FinVault-only model hot-swapping (`F-03`). |
| **2. Dynamic Skill & Prefix Cache PEP** | [`hop3_compute_finops_bulkhead.py`](../../core-cymbal-agent/governance/hop3_compute_finops_bulkhead.py) | Verifies `gs://cymbal-skills-<tenant>/` bucket match + SHA-256 skill pin (`F-02`) and keeps tenant skills strictly post-prefix. |
| **3. Multi-Cloud 2LO/3LO MCP Hub PEP** | [`cymbal_mcp_hub.py`](../../core-cymbal-agent/mcp_servers/cymbal_mcp_hub.py), [`gcp_live_bridge.py`](../../core-cymbal-agent/gcp_live_bridge.py) | Enforces `DPoP`-bound `{tenant}:{user}` `3LO` tokens (`F-04`), Cloud DLP egress scrubbing, and keyless AWS AgentCore federation. |
| **4. Zero-PII FinOps OTel PEP** | [`hop5_data_rls_and_otel.py`](../../core-cymbal-agent/governance/hop5_data_rls_and_otel.py) | Emits linked parent/child A2A OTel spans with `prompt_sha256` and `raw_pii_logged = FALSE`. |

---

## 4. Composable Terraform & Feature-Flagged Roadmap Matrix

| **Compensating Hook (`core-cymbal-agent/`)** | **Active Protection Verified Today** | **Feature-Flagged Managed Target** |
| --- | --- | --- |
| **`hop2_registry_pdp_callbacks.py`** | Sub-project `tenant_id` catalog filter + `-94%` MCP schema prune (`HTTP 403`) | `CYMBAL_NATIVE_ARD_ACL_ENABLED` -> Managed Agent Registry RBAC + Egress CEL |
| **`hop3_compute_finops_bulkhead.py`** | `{tenant}:{user}:{session}` keys + `<5s` `SCAN + UNLINK` + `120/600 RPM` Lua buckets | `CYMBAL_NATIVE_CMEK_CACHE_SYNC` & `CYMBAL_NATIVE_SUBTENANT_QUOTA` |
| **`hop5_data_rls_and_otel.py`** | `{tenant}:{user}` `DPoP`-bound `3LO` Vault + Zero-PII BigQuery OTel FinOps spans | `CYMBAL_NATIVE_AUTH_MGR_3LO` & `CYMBAL_NATIVE_VERTEX_TENANT_BILLING` |

---

## 5. Unified 10-SaaS Multi-Cloud Governance Matrix (`30/30` Flows PASS Across Patterns A, B & C)

| SaaS & Target ID (`READY`) | Pattern A (Pool) Proof | Pattern B (Silo) Proof | Pattern C (Hybrid PSC) Proof | Live S3 Audit Ledger |
| :--- | :--- | :--- | :--- | :--- |
| **`SAAS-01` ThoughtSpot (`HXGGFMZBKE`)** | Org-ID RLS (`403` spoof block) | VPC-SC + CMEK (`423` halt) | Atomic Liveboard spoke cutover | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/thoughtspot-spotter?format=json) |
| **`SAAS-02` Sigma Computing (`IZVODT083Q`)** | `ua_tenant_id` tamper (`403`) | KMS org attestation (`423`) | Workbook PSC spoke cutover (`403` spoof) | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/sigma-computing?format=json) |
| **`SAAS-03` ServiceNow ITSM (`ZS9VGYHBQL`)** | `3LO` Vault (`401 -32042`) | Siloed change KMS (`423`) | Hub->Spoke 3LO ticket promotion | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/servicenow-itsm?format=json) |
| **`SAAS-04` Veeva / Muse EDC (`TWQU0KSRVF`)** | Hop 2 Agent Registry ACL (`403` deny) | `21 CFR Part 11` ECDSA (`423`) | `/28` PSC clinical enclave route | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/muse-poc?format=json) |
| **`SAAS-05` Salesforce & Jira (`K5JAEFCQ6E`)** | Cloud DLP IBAN/SWIFT mask | VPC-SC + DLP (`423` halt) | Zero-leak spoke escalation cutover | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/salesforce-jira?format=json) |
| **`SAAS-06` Databricks Unity (`TERCK8SLBP`)** | Schema binding (`403` SQL guard) | Dedicated catalog + CMEK (`423`) | Dynamic Pool->Spoke SQL cutover | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/databricks-unity?format=json) |
| **`SAAS-07` Snowflake Cortex (`CCMDEVZV2S`)** | `SECONDARY ROLES NONE` (`403`) | Tri-Secret CMEK (`423` halt) | Spoke CMEK warehouse pinning | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/snowflake-cortex?format=json) |
| **`SAAS-08` Workday HCM RaaS (`RAOTMUMJTZ`)** | Principal `3LO` (`401` replay) | Sovereign HCM + SSN mask (`423`) | Continuous 3LO across CAS flip | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/workday-raas?format=json) |
| **`SAAS-09` Datadog SRE (`G767QR3TQZ`)** | Model Armor log screen (`400`) | Isolated OTel sink (`423` halt) | Zero-drop `@tenant_id` telemetry | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/datadog-sre?format=json) |
| **`SAAS-10` CrowdStrike / Okta (`C7EYM614F2`)** | `DPoP` `jkt` proof (`401` replay) | SPIFFE mTLS + CMEK (`423` halt) | Continuous `DPoP` over PSC spoke | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/crowdstrike-okta?format=json) |

### Run the Verification Suite Locally in 2 Minutes

```bash
python3 -B scripts/verify_5_third_party_saas_products.py
python3 -B scripts/run_deep_forensic_audit.py
cd examples/decision-guide-agentic-triad && ./deploy.sh && ./verify.sh
```

<!-- E2E_FLOW_START -->
<!-- Canonical Step-by-Step Logical & Technical E2E Flows served dynamically from diagrams/diagram_e2e_flows.json -->
<!-- E2E_FLOW_END -->
