# Part 2.4: Collaborate with Product Teams on Gaps & Prioritize (Milestone 1 Output)

> **Workstream**: Part 2 — Pooled Architecture (Pattern A) [Weeks 1–4 Priority]  
> **Milestone 1 Deliverable Output**: Product backlog gap prioritization for High-Density Pooled Multi-Tenancy on Gemini Enterprise & ADK.

---

## 1. Executive Summary of Pattern A Product Backlog Prioritization

During the build and red-team validation of **Pattern A (Pooled Architecture)** for the Cymbal SaaS scenario (**FinVault Bank** vs. **RetailStream Corp**), we collaborated with Agent Runtime, ADK, Auth Manager, and Model Armor product teams to prioritize the four highest-impact backlog items required for turnkey B2B SaaS multi-tenancy.

| Rank | Backlog Item ID | Target Service | Business / Security Impact if Unresolved | Engineered Solution in Pattern A Repo (`2.3`) | Target GA Feature Request |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **#1 (P0)** | `GE-POOL-01` | **Gemini Enterprise Agent Registry (PDP)** | Competing SaaS tenants sharing a single GCP project can enumerate private tenant-built agents (`Regulatory Compliance Agent`) if catalog filtering relies solely on GCP project IAM roles. | Enforced cryptographic `tenant_id` label evaluation in `RegistryPDP` (`hop2_registry_pdp_callbacks.py`) + ADK `before_agent_callback` deterministic tool pruning (`403 Forbidden`). | Native `X-Verified-Tenant` claim evaluation in Agent Registry `ListAgents` and `GetAgent` APIs. |
| **#2 (P0)** | `GE-POOL-02` | **GCP Agent Identity (Auth Manager)** | External Microsoft Entra ID tenants (`RetailStream`) with zero Google Workspace footprint require RFC 8693 On-Behalf-Of (OBO) + RFC 9449 DPoP proof verification and mid-session 3LO OAuth consent challenges. | Implemented DPoP `jkt` thumbprint verification at Hop 1 (`hop1_edge_identity_pep.py`) and interactive `CHALLENGE_3LO_OAUTH` flow in `hop5_data_rls_and_otel.py`. | Native Entra ID v2.0 DPoP token exchange & stateless ADK OAuth continuation checkpoints in Auth Manager. |
| **#3 (P0)** | `GE-POOL-03` | **Gemini Enterprise 4-Key Scoped Memory Bank** | Enterprise tenants (`FinVault`) operating in a pooled tier still require per-tenant Cloud KMS CMEK encryption keys on their `finvault:user:session` memory namespace. | Added tenant-scoped CMEK URI verification and envelope encryption hooks in `hop3_compute_finops_bulkhead.py`. | Native per-namespace CMEK key binding in Gemini Enterprise Memory Bank (`memory_namespace_cmek_config`). |
| **#4 (P1)** | `GE-POOL-04` | **AI Gateway (`Apigee` / `LiteLLM`) & Model Garden `ContextCacheConfig`** | SaaS operators need unified prompt prefix caching across supported Gemini models (`SharedDiagnosticAgent`) and Model Garden multi-model routing (`Regulatory Compliance Agent`) with strict read-only prefix isolation. | Configured immutable `READ_ONLY_IMMUTABLE_PREFIX` on shared system instructions (up to `90%` cached prefix discount on supported Gemini models) while isolating tenant suffixes in memory. | Unified `ContextCacheConfig` abstraction across Gemini and Model Garden endpoints behind AI Gateway. |

---

## 2. Joint Engineering Sign-Off Criteria (Milestone 1 Gate)

1. **Zero Forged Header Passthrough**: 100% of client-supplied `X-Tenant-ID` headers are stripped at Hop 1 before reaching ADK callbacks.
2. **Deterministic Tool & Agent Pruning**: RetailStream receives HTTP `403 Forbidden` when calling FinVault's `Regulatory Compliance Agent` directly by URI or attempting to invoke FinVault's Google Workspace / Jira MCP servers.
3. **Tiered Thinking & Rate Bulkheads**: RetailStream requests exceeding `4,000` reasoning output tokens are automatically clamped to `4,000`, and bursts above `120 RPM` are rejected with `429 Too Many Requests` without impacting FinVault's `HIGH` (`8,000 maxOutputTokens`) / `600 RPM` lane.
4. **Tenant-Aware PII Redaction & RLS**: FinVault stack traces have bank account (`ACCT-...`) and SWIFT codes redacted while RetailStream logs have credit card PANs redacted; AlloyDB RLS (`SET LOCAL app.current_tenant_id`) prevents cross-tenant row reads even under simulated SQL filter tampering.
