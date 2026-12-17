# Companion Guide (Decision Guide, Agentic Triad & Multi-Cloud Federation): Internal Architecture & Implementation Guide

*What we built in the Companion Guide reference implementation: how Shared + Private Agent A2A delegation, Dynamic Runtime Skills, Zero-PII BigQuery telemetry, and Google Cloud <-> AWS Bedrock AgentCore MCP federation (keyless OIDC STS as target architecture; Cognito client-credentials + Lambda fixture peer in the current harness) work across 10 SaaS target schemas.*

**Contributors:** Google Cloud Forward Deployed Engineering & AI Architecture Team  
**Reference Codebase:** [`decision-guide-agentic-triad/`](../../decision-guide-agentic-triad/pattern-comparison-and-decision-guide.md) · [`examples/decision-guide-agentic-triad/`](../../examples/decision-guide-agentic-triad/README.md) · [`core-cymbal-agent/agents/`](../../core-cymbal-agent/agents/shared_diagnostic_agent.py)

---

## 1. What We Built

The **Companion Guide (`Decision Guide`)** unifies **Pattern A (Pool, Part 2)**, **Pattern C1/C2 (Hybrid PSC, Part 3)**, and **Pattern B (Sovereign Silo, Part 4 upcoming)** behind a deterministic **3-Axis Topology Decision Model** (Axis 1 Project Sovereignty -> Pattern B; Axis 2 Data/CMEK Spoke -> Pattern C1; Axis 3 Dedicated Compute/PT SLA -> Pattern C2; otherwise Pattern A), implements the **Multi-Tenant Agentic Triad** (`Shared SRE Diagnostic Agent` -> `A2A` -> `Private Regulatory Compliance Agent` + **Agent Registry `Skill`/`SkillRevision` (`SKILL.md`, Preview)** + **2LO/3LO MCP Hub**), and runs protocol-level **Multi-Cloud MCP** checks from Google Cloud to **AWS Bedrock AgentCore MCP Gateway** across 10 SaaS target schemas (`30/30` flows, `60/60` assertions: live AgentCore + Lambda fixture positive calls via Cognito `client_credentials`, plus deterministic in-memory negative policy assertions; `isLiveLlmCall=false`).

1. **Shared + Private Agent A2A Catalog (`shared_diagnostic_agent.py` & `finvault_compliance_agent.py`):**
   - Hop 2 Agent Registry exposes `agent://cymbal/shared-incident-diagnostic-v2` to both `finvault` and `retailstream` while locking `agent://finvault/regulatory-compliance-agent` strictly to `finvault` (`HTTP 403` on `retailstream` discovery or invocation), propagating the signed `ctx+jwt` across `A2A` sub-agent hops without privilege escalation.
2. **Zero-Rebuild Dynamic Runtime Skills (`gs://cymbal-skills-<tenant>/`):**
   - `load_dynamic_runtime_config` (`F-02`) keeps baseline instructions warm in the immutable Gemini prefix cache while validating in-memory `gs://cymbal-skills-<tenant>/` URI prefixes per turn (live Cloud Storage fetch and SHA-256 digest pinning are target-architecture controls, not yet executed by `hop3`).
3. **Google Cloud <-> AWS Bedrock AgentCore MCP Bridge (`gcp_live_bridge.py` & `enterprise_5_saas_bi_mcp.py`):**
   - Target architecture uses keyless Google Cloud OIDC to AWS STS (`AssumeRoleWithWebIdentity`). In the current repo harness, `gcp_live_bridge.py` calls `sts:GetCallerIdentity` with local `~/.aws/credentials` and `enterprise_5_saas_bi_mcp.py` mints an Amazon Cognito RS256 OAuth2 token (`grant_type=client_credentials` via Secret Manager/env) to invoke `cymbal-a2a-mcp-gateway-suyxm3caof` (`us-east-1`, Lambda fixture peer `cymbal-a2a-mcp-remote-peer`), writing JSON receipts (without S3 Object Lock) to `s3://cymbal-aws-federation-393036065405-us-east-1/cymbal-10saas-ledger/<target>/<pattern>/<tenant>.json`.
4. **Runnable A2A + Signed `ctx+jwt` + MCP + Zero-PII Telemetry Starter (`examples/decision-guide-agentic-triad/`):**
   - Deploys 3 authenticated Cloud Run Gen2 services (`cymbal-p4-a2a-orch` -> `cymbal-p4-a2a-spec` serving A2A v0.3.0 `/.well-known/agent-card.json` + authenticated `/v1/card` and custom `/v1/a2a/extended-card` -> `cymbal-p4-mcp-gw` verifying OIDC + `X-Tenant-Context` via `publicKeyViewer` only, returning a stubbed tool response; Orchestrator and Specialist share one KMS `signerVerifier` key in this starter) and BigQuery `otel_finops_chargeback` (9 columns via `insert_rows_json`, unsalted `prompt_sha256`, `input_tokens`, `cached_tokens`, no raw prompt or email column).

---

## 2. Architecture Walkthrough Across the Four Planes

![Architecture Pattern Selector & Agentic Triad](../../diagrams/decision-guide-selector.svg)

### A. 3-Axis Topology Decision Model (`pattern-comparison-and-decision-guide.md`)
- Evaluates three independent axes: **Axis 1 (Project & Control-Plane Sovereignty)** -> **Pattern B (Dedicated Sovereign Silo)**; **Axis 2 (Dedicated CMEK Data / Private PSC Spoke)** -> **Pattern C1 (Layer-Decoupled Hybrid)**; **Axis 3 (Dedicated Compute / Provisioned Throughput / Noisy-Neighbor SLA under Shared Control Plane)** -> **Pattern C2 (Tier-Based Hybrid)**; otherwise -> **Pattern A (Governed Pool)** in the contracted region, keeping the shared 5-Hop governance core consistent.

### B. A2A Sub-Agent Delegation & Agent Registry Skills (`decision-guide-skills.svg`)
- Shared Diagnostic Agent delegates specialized compliance steps over `A2A` (`securitySchemes` + authenticated extended Agent Card: v0.3 `agent/getAuthenticatedExtendedCard` or `GET /v1/card`; v1.0 `GetExtendedAgentCard`, zero `allowed_tenants` in discovery cards) carrying the caller's signed `ctx+jwt`; Private Agent resolves scanned `SkillRevision` (`SKILL.md`, Preview, default `ENABLED_BLOCKING`) packages from **Agent Registry** (or SHA-256-pinned app runbooks from Cloud Storage) and executes scripts inside **Agent Sandboxes**.

### C. Multi-Cloud Credential Brokerage (`saas-mcp-bridge.svg`, Target Architecture)
- In the target architecture, Auth Manager (GA; Google-managed vault, no CMEK) and the out-of-process broker exchange verified workload tokens for short-lived federated credentials (keyless OIDC -> AWS STS) without storing static AWS keys or cross-tenant OAuth tokens in container memory.

### D. Zero-PII BigQuery FinOps Telemetry & Feature-Flagged GA Sunset (`capstone-backlog-and-ga-roadmap.md`)
- When `CYMBAL_LIVE_GCP=1`, `hop5_data_rls_and_otel.py` inserts simulated `cached_input_tokens` (`0.10x` weight), `uncached_input_tokens`, `thinking_tokens`, and `output_tokens` to BigQuery (`skill_sha256` and `raw_pii_logged` are target-schema fields not yet emitted). Implemented feature flags in `core-cymbal-agent/` are `CYMBAL_NATIVE_ARD_ACL_ENABLED` (`hop2`) and `CYMBAL_NATIVE_MEMBANK_CMEK_ENABLED` (`hop3`); additional flags in `capstone-backlog-and-ga-roadmap.md` (`CAP-03`..`CAP-06`) are planned only.

---

## 3. Three-Layer Security (`Tenant ∩ User ∩ Agent`) & A2A Delegation Code Flow

| **PEP Boundary** | **Repository Modules** | **What the Code Verifies** |
| --- | --- | --- |
| **1. Catalog & A2A Delegation PEP** | [`shared_diagnostic_agent.py`](../../core-cymbal-agent/agents/shared_diagnostic_agent.py), [`finvault_compliance_agent.py`](../../core-cymbal-agent/agents/finvault_compliance_agent.py), [`hop2_registry_pdp_callbacks.py`](../../core-cymbal-agent/governance/hop2_registry_pdp_callbacks.py) | Blocks unentitled `Private Compliance Agent` calls (`HTTP 403`), preserves signed `ctx+jwt` across A2A hops, and enforces FinVault-only model hot-swapping (`F-03`). |
| **2. Dynamic Skill & Prefix Cache PEP** | [`hop3_compute_finops_bulkhead.py`](../../core-cymbal-agent/governance/hop3_compute_finops_bulkhead.py) | Validates `gs://cymbal-skills-<tenant>/` URI prefix match in memory (`F-02`); SHA-256 digest pinning and post-prefix prompt assembly are target controls. |
| **3. Multi-Cloud 2LO/3LO MCP Hub PEP** | [`cymbal_mcp_hub.py`](../../core-cymbal-agent/mcp_servers/cymbal_mcp_hub.py), [`gcp_live_bridge.py`](../../core-cymbal-agent/gcp_live_bridge.py) | Enforces user-scoped `{tenant}:{user}` `3LO` tokens (`F-04`; DPoP verified at ingress only), Sensitive Data Protection egress scrubbing, and Cognito-authenticated AWS AgentCore MCP calls (keyless OIDC STS is target architecture). |
| **4. Zero-PII FinOps Telemetry PEP** | [`hop5_data_rls_and_otel.py`](../../core-cymbal-agent/governance/hop5_data_rls_and_otel.py) | Records per-turn simulated token-attribution rows (and optional BigQuery insert when `CYMBAL_LIVE_GCP=1`); `prompt_sha256` lives in `examples/decision-guide-agentic-triad/app/core.py`. |

---

## 4. Composable Terraform & Feature-Flagged Roadmap Matrix

| **Compensating Hook (`core-cymbal-agent/`)** | **Active Protection Verified Today** | **Feature-Flagged Managed Target** |
| --- | --- | --- |
| **`hop2_registry_pdp_callbacks.py`** | Sub-project `tenant_id` catalog filter + unauthorized MCP tool pruning (`HTTP 403`) | `CYMBAL_NATIVE_ARD_ACL_ENABLED` (implemented in `hop2`) -> Agent Registry RBAC + Egress CEL |
| **`hop3_compute_finops_bulkhead.py`** | `{tenant}:{user}:{session}` keys + simulated `SCAN + UNLINK` eviction command + in-memory `120/600 RPM` buckets | `CYMBAL_NATIVE_MEMBANK_CMEK_ENABLED` (implemented in `hop3`); cache-sync/quota flags planned |
| **`hop5_data_rls_and_otel.py`** | User-scoped `{tenant}:{user}` `3LO` Vault (DPoP at ingress only) + BigQuery token-attribution rows | Planned only (not yet wired in `hop5`; see `CAP-03` in `capstone-backlog-and-ga-roadmap.md`) |

---

## 5. Unified 10-SaaS AgentCore MCP Fixture & Policy Matrix (`30/30` Flows, `60/60` Assertions)

*Note: Each `?format=json` link below returns the latest-written single-pattern S3 mirror (`latest_key`; `servicenow-itsm` last wrote `PATTERN_A_POOLED`, the other 9 last wrote `PATTERN_C_HYBRID_PSC_SPOKE`, and `snowflake-cortex` resolves to `tenantId=retailstream`). Append `&pattern=PATTERN_A_POOLED`, `&pattern=PATTERN_B_SOVEREIGN_SILO`, or `&pattern=PATTERN_C_HYBRID_PSC_SPOKE` to inspect a specific pattern. Positive calls hit the live AgentCore gateway backed by Lambda fixture `cymbal-a2a-mcp-remote-peer`; negative checks are deterministic in-memory policy assertions (`isLiveLlmCall=false`).*

| SaaS & Target ID (`READY`) | Pattern A (Pool) Proof | Pattern B (Silo) Proof | Pattern C (Hybrid PSC) Proof | Live S3 Audit Ledger |
| :--- | :--- | :--- | :--- | :--- |
| **`SAAS-01` ThoughtSpot (`HXGGFMZBKE`)** | Org-ID RLS (`403` spoof block) | VPC-SC + CMEK (`423` halt) | Atomic Liveboard spoke cutover | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/thoughtspot-spotter?format=json) |
| **`SAAS-02` Sigma Computing (`IZVODT083Q`)** | `ua_tenant_id` tamper (`403`) | KMS org attestation (`423`) | Workbook PSC spoke cutover (`403` spoof) | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/sigma-computing?format=json) |
| **`SAAS-03` ServiceNow ITSM (`ZS9VGYHBQL`)** | `3LO` Vault (`401 -32042`) | Siloed change KMS (`423`) | Hub->Spoke 3LO ticket promotion | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/servicenow-itsm?format=json) |
| **`SAAS-04` Veeva / Muse EDC (`TWQU0KSRVF`)** | Hop 2 Agent Registry ACL (`403` deny) | `21 CFR Part 11` ECDSA (`423`) | `/28` PSC clinical enclave route | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/muse-poc?format=json) |
| **`SAAS-05` Salesforce & Jira (`K5JAEFCQ6E`)** | SDP IBAN/SWIFT mask | VPC-SC + SDP (`423` halt) | Scoped spoke escalation cutover | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/salesforce-jira?format=json) |
| **`SAAS-06` Databricks Unity (`TERCK8SLBP`)** | Schema binding (`403` SQL guard) | Dedicated catalog + CMEK (`423`) | Dynamic Pool->Spoke SQL cutover | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/databricks-unity?format=json) |
| **`SAAS-07` Snowflake Cortex (`CCMDEVZV2S`)** | `SECONDARY ROLES NONE` (`403`) | Tri-Secret CMEK (`423` halt) | Spoke CMEK warehouse pinning | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/snowflake-cortex?format=json) |
| **`SAAS-08` Workday HCM RaaS (`RAOTMUMJTZ`)** | Principal `3LO` (`401` replay) | Sovereign HCM + SSN mask (`423`) | Continuous 3LO across CAS flip | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/workday-raas?format=json) |
| **`SAAS-09` Datadog SRE (`G767QR3TQZ`)** | Model Armor log screen (`400`) | Isolated OTel sink (`423` halt) | Scoped `@tenant_id` telemetry | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/datadog-sre?format=json) |
| **`SAAS-10` CrowdStrike / Okta (`C7EYM614F2`)** | Ingress `DPoP` `jkt` proof (`401` replay) | SPIFFE mTLS + CMEK (`423` halt) | Ingress `DPoP` + spoke `ctx+jwt` | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/crowdstrike-okta?format=json) |

### Run the Verification Suite (Local Checks + Live Starter Deploy)

```bash
python3 -B scripts/verify_5_third_party_saas_products.py
python3 -B scripts/run_deep_forensic_audit.py
cd examples/decision-guide-agentic-triad && ./deploy.sh && ./verify.sh
```

<!-- E2E_FLOW_START -->
<!-- Canonical Step-by-Step Logical & Technical E2E Flows served dynamically from diagrams/diagram_e2e_flows.json -->
<!-- E2E_FLOW_END -->
