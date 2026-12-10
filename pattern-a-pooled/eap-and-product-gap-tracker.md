# Part 1.4: Consolidated EAP & Product Gap Tracker (`P0`/`P1`/`P2` Gaps & Allowlists)

> **Workstream**: Part 1 — Prepare Reference Architectures & Update GCP Documentation  
> **Output Linkage**: Feeds directly into Milestone 1 (`Part 2.4`), Milestone 2 (`Part 3.4`), and Milestone 3 (`Part 4.4`).

---

## 1. Consolidated Product Gap & Allowlist Ledger

The table below tracks all identified product gaps across **Gemini Enterprise (ADK & Agent Runtime)**, **ADK**, **GCP Agent Identity (Auth Manager)**, **Model Armor**, and **Cloud Networking (VPC-SC / PSC)** required to deliver Patterns A, B, and C at GA quality.

| Gap ID | Priority | Workstream / Pattern | Component / Service | Gap Description & Failure Mode | Engineered Workaround in Reference Repo | Product EAP / Allowlist Requirement | Target Resolution |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`GAP-P0-01`** | **P0** | Pattern A (Pattern A Pooled) | **Gemini Enterprise Agent Registry (PDP)** | Native Agent Registry list/get APIs filter by IAM project principal rather than sub-project cryptographic `tenant_id` claim inside a shared project. | Enforce tenant label check in the Cloud Run Gateway PEP + ADK `before_agent_callback` deterministic tool/agent pruning (`hop2_registry_pdp_callbacks.py`), returning `403 Forbidden` (sunset via `CYMBAL_NATIVE_ARD_ACL_ENABLED=true`). | `geap-registry-tenant-label-pdp-eap` | Feature-Flagged Hook |
| **`GAP-P0-02`** | **P0** | Pattern A (Pattern A Pooled) | **Gemini Enterprise Scoped Memory Bank** | In a shared Gemini Enterprise project, Memory Bank instances support project-level CMEK, but do not yet natively bind distinct Cloud KMS CMEK keys per `tenant_id` namespace prefix (`finvault:user:session`). | Implement envelope encryption per tenant namespace using Cloud KMS `Encrypt`/`Decrypt` in `hop3_compute_finops_bulkhead.py` before writing to shared Memory Bank (sunset via `CYMBAL_NATIVE_MEMBANK_CMEK_ENABLED=true`), or route CMEK-mandated tenants to Pattern C PSC Memory Spoke. | `geap-memory-bank-per-tenant-cmek-eap` | Feature-Flagged Hook |
| **`GAP-P0-03`** | **P0** | Pattern A (Pattern A Pooled) | **GCP Agent Identity (Auth Manager)** | RFC 8693 On-Behalf-Of (OBO) token exchange with RFC 9449 DPoP sender-constrained tokens from external Microsoft Entra ID tenants requires custom Envoy/FastAPI verification before Auth Manager token brokering. | Verify DPoP proof `jkt` thumbprint and strip forged `X-Tenant-ID` headers in `hop1_edge_identity_pep.py` (`<0.15 ms` cached KMS JWKS + `0.4 ms` Memorystore for Redis JTI deny-list) before invoking Auth Manager `{tenant}:{user}` 3LO token broker. | `gcp-agent-identity-dpop-entra-eap` | Feature-Flagged Hook |
| **`GAP-P1-01`** | **P1** | Pattern A (Pattern A Pooled) | **Gemini `ContextCacheConfig` + Model Garden** | Prompt Prefix Caching (`ContextCacheConfig`) works natively on shared Gemini 2.5 Flash / 2.5 Pro endpoints, whereas dedicated Provisioned Throughput (`Gemini 2.5 Flash / Gemini 2.5 Pro (Provisioned Throughput)`) or self-hosted open-weight endpoints (`Gemma 3 27B`) in Model Garden require endpoint-scoped prefix cache descriptors. | Abstract cache configuration in `SharedIncidentDiagnosticAgent` (shared Gemini `ContextCacheConfig`) vs. `FinVaultPrivateAgentAlpha` (dedicated endpoint prefix cache blocks) with Memorystore for Redis `SET NX PX 5000` single-flight rebuild lock. | `vertex-model-garden-unified-cache-api` | Feature-Flagged Hook |
| **`GAP-P1-02`** | **P1** | Pattern A (Pattern A Pooled) | **ADK Inline 3LO OAuth Flow** | When a Standard-tier Microsoft Entra ID user (`RetailStream`) lacks a pre-consented ServiceNow/SharePoint 3LO token mid-turn, pausing and resuming the ADK reasoning loop across stateless Cloud Run instances requires externalizing the continuation state. | Persist paused ADK invocation checkpoint in Firestore/Memorystore for Redis keyed by `retailstream:user:session` (`{tenant}:{user}` DPoP-bound vault) and resume upon OAuth callback completion (`hop4_model_armor_guardrails.py`). | `adk-stateless-oauth-checkpoint-v2` | Feature-Flagged Hook |
| **`GAP-P1-03`** | **P1** | Pattern B (Pattern B Siloed) | **VPC Service Controls (VPC-SC) + Gemini Enterprise Remote MCP** | Ingress/egress policies for Gemini Enterprise Agent Runtime calling external 3P SaaS MCP endpoints (e.g., ServiceNow or Jira Cloud) from inside a strict VPC-SC perimeter require explicit Private Service Connect (PSC) egress proxy configuration. | Deploy an Envoy/Cloud NAT egress proxy in a perimeter bridge project with FQDN allowlisting for verified 3P SaaS OAuth/MCP domains (`pattern-b-sovereign-silo/terraform-silo-blueprint/`). | `vpc-sc-geap-mcp-egress-bridge` | Feature-Flagged Hook |
| **`GAP-P1-04`** | **P1** | Pattern B (Pattern B Siloed) | **Cloud KMS CMEK Revocation Propagation Latency** | When a regulated tenant (`FinVault`) disables/revokes their Cloud KMS CMEK key version, cached credentials or warm memory keys in worker pods must be invalidated without flushing other tenants' warm caches. | Cloud KMS AuditLog → Eventarc → Cloud Run handler sets `revoked_jti:{tenant_id}` and executes targeted Memorystore for Redis `SCAN + UNLINK (cache:{tenant_id}:*)` in `< 5 seconds` (`KMS_KEY_DISABLED` returns HTTP `423 Locked` immediately). | `geap-cmek-instant-killswitch-sla` | Feature-Flagged Hook |
| **`GAP-P2-01`** | **P2** | Pattern C (Pattern C Hybrid) | **Cross-Project Gemini Enterprise Agent Registry over PSC** | Discovering and invoking a tenant's dedicated spoke agent (`cymbal-finvault-silo-prod`) from the central shared Ingress Hub (`cymbal-control-hub-prod`) requires synchronising agent card metadata across project boundaries. | Implement a Firestore-backed Cross-Project Registry sync controller + Private Service Connect (`psc_service_attachment`) routing table (`pattern-c-hybrid-psc/solution-implementation/`, sunset via `CYMBAL_NATIVE_FEDERATED_ARD_ENABLED=true`). | `geap-cross-project-federated-registry` | Feature-Flagged Hook |
| **`GAP-P2-02`** | **P2** | Pattern C (Pattern C Hybrid) | **Zero-Downtime Tenant Tier Upgrade (`Standard -> Enterprise`)** | Upgrading an active tenant from the shared Pooled runtime (Pattern A) to a dedicated PSC Spoke (Pattern C) mid-business-day risks dropping active multi-turn sessions or losing recent Memory Bank entries. | Build the 3-phase **Silent Tenant Migration State Machine** (`Shadow State Replication -> Atomic Firestore Route Cutover -> In-Flight Session Drain`) in `pattern-c-hybrid-psc/solution-implementation/`. | `geap-live-tenant-tier-migrator` | Feature-Flagged Hook |

---

## 2. Customer Project Allowlist Onboarding Checklist

Before deploying the reference architectures in a customer or FDE sandbox environment, ensure the following APIs and EAP allowlists are enabled:

```bash
# 1. Enable Core Google Cloud & Gemini Enterprise APIs
gcloud services enable \
  aiplatform.googleapis.com \
  discoveryengine.googleapis.com \
  modelarmor.googleapis.com \
  dlp.googleapis.com \
  compute.googleapis.com \
  run.googleapis.com \
  alloydb.googleapis.com \
  redis.googleapis.com \
  cloudkms.googleapis.com \
  accesscontextmanager.googleapis.com \
  iam.googleapis.com \
  bigquery.googleapis.com \
  telemetry.googleapis.com

# 2. Verify Model Garden Partner Model Access (for FinVault Regulatory Compliance Agent)
# Ensure Gemini 2.5 Flash / Gemini 2.5 Pro (Provisioned Throughput) is enabled in Model Garden (locations/global or target region).
```
