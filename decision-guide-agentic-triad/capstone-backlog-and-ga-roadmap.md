# Companion Guide: Engineering Backlog, Preview Sunset Matrix & 10-Week GA Roadmap

> **Series Placement**: Companion Guide (Decision Guide & Multi-Agent Catalog)  
> **Companion Deliverables**:  
> - [Pattern Comparison & Executive Decision Guide](pattern-comparison-and-decision-guide.md)  
> - [Consolidated EAP & Product Gap Tracker](../pattern-a-pooled/eap-and-product-gap-tracker.md)  
> - [Companion Blog: Topology Decision Guide & Multi-Agent Catalog](../blogs/decision-guide-agentic-triad.md)

---

## 1. Progressive 10-Week Delivery & Operational Maturity Roadmap

Enterprise B2B SaaS engineering organizations adopting **Gemini on Google Cloud** and **Google ADK** execute the multi-tenant rollout in three bounded engineering milestones, keeping one shared core architecture (`core-cymbal-agent/`) across every stage:

| Milestone Window | Workstream & Topology | Core Engineering Deliverables | Exit Gate & Automated Verification Proof |
| :--- | :--- | :--- | :--- |
| **Weeks 1–2 (Foundation)** | **Part 1** — Overview & 5-Hop Cryptographic Context Chain | Deploy `core-cymbal-agent/governance/hop1..hop5` (`3LO OAuth + ingress DPoP`, `Catalog PDP`, `gVisor + ContextCache + Memorystore for Redis`, `Model Armor + Sensitive Data Protection`, `AlloyDB FORCE RLS + BigQuery telemetry`) and `eap-and-product-gap-tracker.md`. | `13/13` forensic checks PASS (`scripts/run_deep_forensic_audit.py`) + 5-Hop unit suite (`tests/test_five_hop_pipeline.py`). |
| **Weeks 1–4 (Milestone 1)** | **Part 2** — Pattern A Pooled Architecture (`Maximum Density`) | Provision shared VPC, Cloud Armor, IAP, shared Cloud Run Gen2 + gVisor sandbox pool, Memorystore for Redis (tier RPM/TPM caps), and shared AlloyDB RLS + BigQuery datasets/RAP via [`pattern-a-pooled/terraform-starter/`](../pattern-a-pooled/terraform-starter/). | `10/10` in-memory breach simulations PASS (`run_breach_simulations.py`), context caching (`90%` off cached input on Gemini 2.5/3; `95%` implicit on Gemini 4+). |
| **Weeks 4–7 (Milestone 2)** | **Part 3** — Pattern C Hybrid Bridge (`Intelligent Routing`) | Provision central hub tier router (`Firestore`), unidirectional Private Service Connect (PSC, Hub `/32` EP to Spoke `/28` NAT) spokes, and online live tier migrator (`SHADOW_SYNC -> ATOMIC_CUTOVER -> DRAIN_AND_VERIFY`) via [`pattern-c-hybrid-psc/terraform-hybrid-psc-blueprint/`](../pattern-c-hybrid-psc/terraform-hybrid-psc-blueprint/). | `4/4` in-memory tier promotion & split-brain fencing checks PASS (`run_tier_migration_suite.py`), plus live Phase 4 CAS flip in `examples/pattern-c-hybrid-psc`. |
| **Weeks 7–10 (Milestone 3)** | **Part 4 (upcoming)** — Pattern B Dedicated Silos (`Zero Trust Isolation`) | Provision dedicated per-tenant Google Cloud projects, VPC Service Controls perimeters, IAM Principal Access Boundaries (PAB), Customer CMEK Cloud HSM keys, and optional Gemma 3/4 on Private GKE via [`pattern-b-sovereign-silo/terraform-silo-blueprint/`](../pattern-b-sovereign-silo/terraform-silo-blueprint/). | `6/6` in-memory sovereign exfiltration & KMS CMEK revocation checks PASS (`run_silo_security_tests.py`), scoped Memorystore for Redis `SCAN + UNLINK` eviction + deterministic `HTTP 423 KMS_KEY_DISABLED`. |
| **Week 10+ (Companion GA)** | **Companion** — Multi-Cloud Federation, FinOps Chargeback & Preview Sunset | Run AWS Bedrock AgentCore MCP harness (`30/30` fixture/policy flows across 10 SaaS target schemas), BigQuery `tenant_telemetry_spans` chargeback views (`Even`, `Proportional`, `Tiered`), and feature-flagged sunset hooks as remaining preview Gemini/ADK controls reach GA. | `107/107` total simulation & 10-SaaS assertions PASS + verified Retina UI provenance (`25` verified `2880x1620` captures: `19` Google Cloud Console + `6` Commercial SaaS across Atlassian Jira Cloud & ThoughtSpot Cloud, fail-closed `F-13` & `slides/cloud_viewer_manifest.json`). |

---

## 2. EAP Sunset & Compensating-Control Retirement Backlog

Every compensating control in `core-cymbal-agent/` is wrapped behind an explicit feature flag so platform teams can retire custom glue code cleanly when the corresponding Google Cloud / Gemini Enterprise capability reaches General Availability (see [`1.4-eap-and-product-gap-tracker.md`](../pattern-a-pooled/eap-and-product-gap-tracker.md)):

| Backlog ID | Gap Reference | Compensating Control in `core-cymbal-agent/` | Sunset Feature Flag | GA Native Replacement & Cutover Verification |
| :--- | :--- | :--- | :--- | :--- |
| **`CAP-01`** | `GAP-P0-01` | Gateway PEP tenant label check + ADK `before_agent_callback` pruning (`hop2_registry_pdp_callbacks.py`) | `CYMBAL_NATIVE_ARD_ACL_ENABLED=true` | Native Discovery Engine Agent Registry sub-project `tenant_id` IAM/ACL filtering; verify `RetailStream` still receives `HTTP 403` on private `Compliance Agent`. |
| **`CAP-02`** | `GAP-P0-02` | Envelope Cloud KMS `Encrypt`/`Decrypt` per `{tenant}:{user}:{session}` namespace (`hop3_compute_finops_bulkhead.py`) | `CYMBAL_NATIVE_MEMBANK_CMEK_ENABLED=true` | Native per-namespace Cloud KMS CMEK key binding in Gemini on Google Cloud / Gemini Enterprise Memory Bank Controls 1–3; verify `HTTP 423` upon key disable without cross-tenant flush. |
| **`CAP-03`** | `GAP-P0-03` | Custom FastAPI/Envoy RFC 8693 3LO OAuth + ingress RFC 9449 DPoP `jkt` proof & Memorystore for Redis `jti` replay gate (`hop1_edge_identity_pep.py`) | `CYMBAL_NATIVE_AUTH_MANAGER_DPOP_ENABLED=true` *(Planned, not yet in code)* | Auth Manager (GA; Google-managed vault, no CMEK) for 3LO OAuth brokerage, with caller DPoP verified and terminated at API Ingress. |
| **`CAP-04`** | `GAP-P1-01` & `GAP-P1-02` | Memorystore for Redis single-flight prefix cache lock + Firestore stateless 3LO OAuth continuation checkpoint (`hop3` / `hop4`) | `CYMBAL_NATIVE_ADK_OAUTH_RESUME_V2=true` *(Planned, not yet in code)* | Unified Gemini on Google Cloud Model Garden prefix cache API + ADK native stateless OAuth pause/resume across Cloud Run revisions. |
| **`CAP-05`** | `GAP-P1-03` & `GAP-P1-04` | PSC egress FQDN proxy + Eventarc KMS AuditLog Memorystore for Redis `SCAN + UNLINK` invalidator | `CYMBAL_NATIVE_VPCSC_MCP_BRIDGE_ENABLED=true` *(Planned, not yet in code)* | Native VPC-SC + Agent Gateway Remote MCP egress bridge (Cloud Run early preview) and app-level KMS heartbeat polling into runtime pods. |
| **`CAP-06`** | `GAP-P2-01` & `GAP-P2-02` | Firestore cross-project registry sync + 3-phase `SHADOW_SYNC -> ATOMIC_CUTOVER -> DRAIN_AND_VERIFY` state machine | `CYMBAL_NATIVE_FEDERATED_ARD_ENABLED=true` *(Planned, not yet in code)* | Cross-project Agent Registry discovery over PSC and managed online tenant tier promotion workflow. |

---

## 3. Production SRE, Security & FinOps Go-Live Checklist

1. **Zero-Trust Identity & Replay Gate**: Confirm `hop1_edge_identity_pep.py` strips untrusted `X-Tenant-ID` headers (`V1`), rejects missing/mismatched DPoP `jkt` proofs (`V8`), and blocks replayed `jti` nonces (`V9`) with `HTTP 401`/`403`.
2. **Data Plane Row-Level Security & Zero Cross-Tenant Leakage**: Confirm AlloyDB `FORCE ROW LEVEL SECURITY` (`SET LOCAL app.current_tenant_id`) and BigQuery `ROW ACCESS POLICY` (`SESSION_USER`) return strictly `0` cross-tenant rows (`V3`, `V4`, `V7`).
3. **Bi-Directional Model Armor & Cloud SDP**: Confirm prompt injections (`V6`) return `HTTP 400`, egress IBAN/SWIFT/SSN tokens are redacted (`[REDACTED-FINVAULT-IBAN]`, `[REDACTED_US_SSN]`), and unconsented 3LO tool calls return `HTTP 401 CHALLENGE_3LO_OAUTH` (`V10`).
4. **FinOps Prefix Caching & Telemetry Chargeback**: Confirm `ContextCacheConfig` meets model-specific minimum immutable prefix floors (`2,048` / `4,096` / `6,144` tokens; up to `90%` off cached input tokens on Gemini 2.5/3 and `95%` implicit on Gemini 4+) and `cymbal_agentic_finops_otel.tenant_telemetry_spans` records zero raw PII (`0` SSN/IBAN/email matches).
5. **Continuous CI/CD Forensic Gate**: Require `python3 -B scripts/run_deep_forensic_audit.py` (`13/13 FORENSIC CHECKS PASSED • 107/107 SIMULATION & SAAS ASSERTIONS PASSED`) on every pull request and Cloud Build release.
