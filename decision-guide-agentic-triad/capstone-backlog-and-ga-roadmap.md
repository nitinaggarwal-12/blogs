# Part 4.2: Capstone Engineering Backlog, EAP Sunset Matrix & 10-Week GA Roadmap

> **Workstream**: Part 4 — Wrap-Up & Capstone Backlog (Deliverable 5.2 • Slides 11 & 12)  
> **Companion Deliverables**:  
> - [Pattern Comparison & Executive Decision Guide](pattern-comparison-and-decision-guide.md)  
> - [1.4 Consolidated EAP & Product Gap Tracker](../pattern-a-pooled/eap-and-product-gap-tracker.md)  
> - [Blog Part 4: Executive Decision Guide & The Multi-Tenant Agentic Triad](../blogs/decision-guide-agentic-triad.md)

---

## 1. Progressive 10-Week Delivery & Operational Maturity Roadmap

Enterprise B2B SaaS engineering organizations adopting **Gemini Enterprise Agent Platform (Gemini Enterprise)** and **Google ADK** execute the multi-tenant rollout in three bounded engineering milestones, preserving **80% code reuse** (`core-cymbal-agent/`) across every stage:

| Milestone Window | Workstream & Topology | Core Engineering Deliverables | Exit Gate & Automated Verification Proof |
| :--- | :--- | :--- | :--- |
| **Weeks 1–2 (Foundation)** | **Part 1** — 5-Hop Cryptographic Context Chain | Deploy `core-cymbal-agent/governance/hop1..hop5` (`OBO + DPoP`, `Catalog PDP`, `gVisor + ContextCache + Memorystore for Redis`, `Model Armor + Cloud SDP`, `AlloyDB FORCE RLS + BigQuery OTel`) and `1.4-eap-and-product-gap-tracker.md`. | `13/13` forensic checks PASS (`scripts/run_deep_forensic_audit.py`) + 5-Hop unit suite (`tests/test_five_hop_pipeline.py`). |
| **Weeks 1–4 (Milestone 1)** | **Part 2** — Pattern A Pooled Architecture (`Maximum Density`) | Provision shared VPC, Cloud Armor, IAP, shared Cloud Run gVisor pool, Memorystore for Memorystore for Redis (`120 / 600 RPM`), and shared AlloyDB + BigQuery RLS via [`pattern-a-pooled/terraform-starter/`](../pattern-a-pooled/terraform-starter/). | `10/10` red-team breach simulations PASS (`run_breach_simulations.py`), `90%` shared prompt cache hit rate (`89.1%` net token compute overhead savings). |
| **Weeks 4–7 (Milestone 2)** | **Part 3** — Pattern B Sovereign Silos (`Zero Trust Isolation`) | Provision dedicated per-tenant GCP projects, VPC Service Controls perimeters, IAM Principal Access Boundaries (PAB), Customer CMEK KMS keys, and air-gapped Gemma 3 (27B) on Private GKE via [`pattern-b-sovereign-silo/terraform-silo-blueprint/`](../pattern-b-sovereign-silo/terraform-silo-blueprint/). | `6/6` sovereign exfiltration & KMS CMEK revocation tests PASS (`run_silo_security_tests.py`), `< 5s` Memorystore for Redis purge + deterministic `HTTP 423 KMS_KEY_DISABLED`. |
| **Weeks 7–10 (Milestone 3)** | **Part 4** — Pattern C Dynamic Hybrid (`Intelligent Routing`) | Provision central hub tier router (`Firestore`), unidirectional Private Service Connect (PSC) spokes, and 3-phase zero-downtime live tier migrator (`SHADOW_SYNC -> ATOMIC_CUTOVER -> DRAIN_AND_VERIFY`) via [`pattern-c-hybrid-psc/terraform-hybrid-psc-blueprint/`](../pattern-c-hybrid-psc/terraform-hybrid-psc-blueprint/). | `4/4` live tier promotion & split-brain fencing tests PASS (`run_tier_migration_suite.py`), `0` dropped turns, `74%` portfolio TCO savings (`950` Standard + `50` Enterprise). |
| **Week 10+ (Capstone GA)** | **Part 4** — Multi-Cloud Federation, FinOps Chargeback & EAP Sunset | Enable AWS Bedrock AgentCore MCP federation (`30/30` SaaS flows), BigQuery `tenant_telemetry_spans` chargeback views (`Even`, `Proportional`, `Tiered`), and feature-flagged EAP sunset hooks as native Gemini Enterprise/ADK controls reach GA. | `107/107` total simulation & 10-SaaS assertions PASS + verified Retina UI provenance (`19/19 Verified Live 2880x1620 Retina captures: 13 Google Cloud Console + 6 Commercial SaaS across Atlassian Jira Cloud & ThoughtSpot Cloud`, fail-closed `F-13` & `slides/cloud_viewer_manifest.json`). |

---

## 2. EAP Sunset & Compensating-Control Retirement Backlog

Every compensating control in `core-cymbal-agent/` is wrapped behind an explicit feature flag so platform teams can retire custom glue code cleanly when the corresponding Google Cloud / Gemini Enterprise capability reaches General Availability (see [`1.4-eap-and-product-gap-tracker.md`](../pattern-a-pooled/eap-and-product-gap-tracker.md)):

| Backlog ID | Gap Reference | Compensating Control in `core-cymbal-agent/` | Sunset Feature Flag | GA Native Replacement & Cutover Verification |
| :--- | :--- | :--- | :--- | :--- |
| **`CAP-01`** | `GAP-P0-01` | Gateway PEP tenant label check + ADK `before_agent_callback` pruning (`hop2_registry_pdp_callbacks.py`) | `CYMBAL_NATIVE_ARD_ACL_ENABLED=true` | Native Discovery Engine Agent Registry sub-project `tenant_id` IAM/ACL filtering; verify `RetailStream` still receives `HTTP 403` on private `Compliance Agent`. |
| **`CAP-02`** | `GAP-P0-02` | Envelope Cloud KMS `Encrypt`/`Decrypt` per `{tenant}:{user}:{session}` namespace (`hop3_compute_finops_bulkhead.py`) | `CYMBAL_NATIVE_MEMBANK_CMEK_ENABLED=true` | Native per-namespace Cloud KMS CMEK key binding in Gemini on Google Cloud / Gemini Enterprise 5-Level Memory Bank; verify `HTTP 423` upon key disable without cross-tenant flush. |
| **`CAP-03`** | `GAP-P0-03` | Custom FastAPI/Envoy RFC 8693 OBO + RFC 9449 DPoP `jkt` proof & Memorystore for Redis `jti` replay gate (`hop1_edge_identity_pep.py`) | `CYMBAL_NATIVE_AUTH_MANAGER_DPOP_ENABLED=true` | Native GCP Agent Identity (Auth Manager) DPoP sender-constrained token exchange for Microsoft Entra ID v2.0 and Google Workspace OIDC. |
| **`CAP-04`** | `GAP-P1-01` & `GAP-P1-02` | Memorystore for Redis single-flight prefix cache lock + Firestore stateless 3LO OAuth continuation checkpoint (`hop3` / `hop4`) | `CYMBAL_NATIVE_ADK_OAUTH_RESUME_V2=true` | Unified Gemini on Google Cloud Model Garden prefix cache API + ADK v2 native stateless OAuth pause/resume across Cloud Run revisions. |
| **`CAP-05`** | `GAP-P1-03` & `GAP-P1-04` | PSC egress FQDN proxy + Eventarc KMS AuditLog `< 5s` Memorystore for Redis `SCAN + UNLINK` invalidator | `CYMBAL_NATIVE_VPCSC_MCP_BRIDGE_ENABLED=true` | Native VPC-SC + Gemini Enterprise Remote MCP egress bridge and sub-5-second native KMS key-revocation propagation into ADK runtime pods. |
| **`CAP-06`** | `GAP-P2-01` & `GAP-P2-02` | Firestore cross-project registry sync + 3-phase `SHADOW_SYNC -> ATOMIC_CUTOVER -> DRAIN_AND_VERIFY` state machine | `CYMBAL_NATIVE_FEDERATED_ARD_ENABLED=true` | Native cross-project federated Gemini Enterprise Agent Registry over PSC and managed live tenant tier promotion API. |

---

## 3. Production SRE, Security & FinOps Go-Live Checklist

1. **Zero-Trust Identity & Replay Gate**: Confirm `hop1_edge_identity_pep.py` strips untrusted `X-Tenant-ID` headers (`V1`), rejects missing/mismatched DPoP `jkt` proofs (`V8`), and blocks replayed `jti` nonces (`V9`) with `HTTP 401`/`403`.
2. **Data Plane Row-Level Security & Zero Cross-Tenant Leakage**: Confirm AlloyDB `FORCE ROW LEVEL SECURITY` (`SET LOCAL app.current_tenant_id`) and BigQuery `ROW ACCESS POLICY` (`SESSION_USER`) return strictly `0` cross-tenant rows (`V3`, `V4`, `V7`).
3. **Bi-Directional Model Armor & Cloud SDP**: Confirm prompt injections (`V6`) return `HTTP 400`, egress IBAN/SWIFT/SSN tokens are redacted (`[REDACTED-FINVAULT-IBAN]`, `[REDACTED_US_SSN]`), and unconsented 3LO tool calls return `HTTP 401 CHALLENGE_3LO_OAUTH` (`V10`).
4. **FinOps Prefix Caching & Telemetry Chargeback**: Confirm `ContextCacheConfig` achieves `>= 90%` shared prefix cache hits (`89.1%` net token compute overhead savings) and `cymbal_agentic_finops_otel.tenant_telemetry_spans` records zero raw PII (`0` SSN/IBAN/email matches).
5. **Continuous CI/CD Forensic Gate**: Require `python3 -B scripts/run_deep_forensic_audit.py` (`13/13 FORENSIC CHECKS PASSED • 107/107 SIMULATION & SAAS ASSERTIONS PASSED`) on every pull request and Cloud Build release.
