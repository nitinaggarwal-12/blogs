# Part 3 (Pattern C: Hybrid Hub-and-Spoke & Live Tiering): Internal Architecture & Implementation Guide

*What we built in the Pattern C governed hub-and-spoke implementation, how the two-path Private Service Connect (PSC) design and live Phase 4 atomic Firestore CAS route flip work, what is simulated vs. live, and how the 10 multi-cloud SaaS targets map.*

**Series Alignment (Published Medium Order):** Part 1 = Overview & Strategy · Part 2 = Pattern A (The Pooled Architecture) · **Part 3 = Pattern C (The Hybrid Bridge Architecture)** · Part 4 (upcoming) = Pattern B (Dedicated Silo) · Companion = Topology Decision Guide & Multi-Agent Catalog.  
**Contributors:** Google Cloud Forward Deployed Engineering & AI Architecture Team  
**Reference Codebase:** [`pattern-c-hybrid-psc/`](../../pattern-c-hybrid-psc/case-study-and-solution-architecture.md) · [`examples/pattern-c-hybrid-psc/`](../../examples/pattern-c-hybrid-psc/README.md) · [`core-cymbal-agent/`](../../core-cymbal-agent/runtime_pipeline.py)

---

## 1. What We Built (Live Starter vs. In-Memory Reference vs. Design Blueprint)

Part 3 (**Pattern C: Hybrid Bridge / Governed Hub-and-Spoke**) on **Cymbal CloudOps** extends the shared **Pattern A** Hub (Part 2) so Standard tenants stay in the shared pool while Enterprise tenants connect privately to dedicated CMEK data and MCP spokes (in the same or a dedicated Google Cloud project), with bi-directional mobility (Pool to Spoke, or back to Pool as workload or contract terms change).

1. **Deployable Live Starter (`examples/pattern-c-hybrid-psc/`):**
   - Provisions two isolated custom-mode VPCs (`cymbal-patc-hub-vpc-*` with subnet `10.10.0.0/20`, and `cymbal-patc-spoke-vpc-*` with app subnet `10.140.0.0/24`, `0` VPC peerings; Google Cloud VPCs have no parent CIDR), a Hub `/32` PSC consumer endpoint (auto-assigned; `10.10.0.2` in the live capture), a Spoke `/28` `PRIVATE_SERVICE_CONNECT` producer NAT subnet (`10.140.10.0/28`) + `ServiceAttachment` (`ACCEPT_MANUAL`), a Regional Internal ALB, asymmetric Cloud KMS `ES256` context signing, a named Firestore routing database, and 3 Cloud Run services (`cymbal-ws4-hub-router-*`, `cymbal-ws4-pool-*`, `cymbal-ws4-spoke-*` in Terraform, kept to preserve the live sandbox stack).
   - **Executes Phase 4 live:** `POST /v1/admin/promote` performs the atomic Firestore CAS route flip (`phases_completed: ["ATOMIC_CUTOVER"]`). Defaults: `STRICT_JWT_TENANT_BINDING=0`, `KMS_PROTECTION_LEVEL=SOFTWARE`, `ENABLE_LIVE_GEMINI=0`, `SPOKE_PROJECT_ID=""` (single-project), 1 shared demo spoke, plain HTTP across the demo PSC hop. `destroy.sh` runs `terraform destroy` only (schedules active KMS key versions for destruction; billed during the 30-day default `DESTROY_SCHEDULED` wait and stops once `DESTROYED`, while key/ring metadata stays at zero cost until optionally deleted after `DESTROYED`; remove the Artifact Registry repo `cymbal-ge-examples` separately, and pass matching `SPOKE_PROJECT_ID`/`REGION` if set).
2. **In-Memory Illustrative Router & Migrator (`pattern_c_hybrid_router_and_migrator.py`):**
   - Models fail-closed `ctx+jwt` `tenant_id` lookup (returning `HTTP 403 HYBRID_ROUTER_UNKNOWN_TENANT_DENIED` on missing routes) and an instance-scoped 3-record promotion simulation (`execute_zero_downtime_tier_upgrade`, without mutating global `TENANT_PROFILES`).
   - **Honest scope:** `execute_zero_downtime_tier_upgrade` copies `list(rls_rows)` in memory and emits fixed `replication_lag_ms: 0` / `dropped_sessions: 0`. It does **not** perform live AlloyDB dual-writes, CMEK backfill, watermarked `SHA-256`, `Gemini platform Memory Bank` migration, Memorystore cache invalidation, or a `>300s` epoch drain/soak.
3. **Reference Terraform & SQL Blueprints (`terraform-hybrid-psc-blueprint/` & `hybrid_spoke_rbac_rls.sql`):**
   - `wif_and_memory_cel.tf` defines a Hub Workload Identity Federation pool/provider (`google_iam_workload_identity_pool` + `enterprise_tenant_oidc`, deterministic `sha256()` IDs), per-agent spoke `2LO` service accounts, and `aiplatform.googleapis.com/memoryScope` IAM CEL (human SSO uses Identity Platform / direct OIDC JWKS or SAML X.509 metadata, not provisioned in that file).
   - `hybrid_spoke_rbac_rls.sql` defines `REVOKE ALL`, column-scoped `GRANT`, `ENABLE`/`FORCE ROW LEVEL SECURITY`, `PERMISSIVE` base + `AS RESTRICTIVE` `INSERT`/`UPDATE`/`DELETE` policies, `app.current_tenant_id` (matching published Medium Part 2), and `user_id` (`app.current_user_id`) on `hybrid_spoke_episodic_memory` for full `Tenant ∩ User ∩ Agent` enforcement (reference SQL; not yet executed against a live AlloyDB cluster in the starter).
4. **Local In-Memory Migration & Routing Suite (`run_tier_migration_suite.py`):**
   - Exercises the in-memory `PatternCHybridRouterAndMigrator` (pre-upgrade `finvault` -> Spoke, `retailstream` -> Pool, simulated promotion, and missing-route `HTTP 403` fail-closed check).

---

## 2. Architecture Walkthrough Across the Four Planes

![Pattern C1 Layer-Decoupled Hybrid Bridge Topology](../../diagrams/pattern-c1-topology.svg)

### A. Shared Hub Ingress, SaaS Service Endpoint & Out-of-Band Admin Control Plane
- Upstream callers (Front End, GKE services, or existing ISV apps) call the **API Ingress Gateway** (Cloud Run + IAP; Apigee optional), which invokes **Customer BYO IdP Federation** (Identity Platform / issuer-bound OIDC JWKS or SAML metadata) as a sidecar and verifies RFC 9449 **DPoP strictly at Ingress**.
- The inline **SaaS Service Endpoint (PDP & Tier Router)** reads the Firestore CAS topology table (configured out-of-band by the **Admin Control Plane** and cached in **Memorystore** with `route_epoch` invalidation) and mints a Cloud KMS-signed `ctx+jwt`.

### B. Shared Stateless Compute Plane & Default Hub State (C1)
- Hub **Cloud Run** orchestrators (portable to **GKE** or managed **Agent Runtime**; **ADK**, **LangGraph**, or **BYO**) and ephemeral per-session `gVisor` **Agent Sandboxes** serve both tiers, routing model calls through an **AI Gateway** (Apigee / LiteLLM) to **Model Garden** (Gemini, Claude, Llama, open/3P models) with model-specific Gemini immutable prefix cache floors (`2,048` / `4,096` / `6,144` tokens).
- In **Pattern C1**, active sessions (**Gemini platform Sessions** or **Cloud Firestore** with per-tenant AEAD + TTL) and **Gemini platform Memory Bank** (compact distilled `top-k` facts only; raw logs stay in AlloyDB/`pgvector`/GCS) default to the **Shared Hub compute plane**, with optional dedicated spoke CMEK custody (**Control 3B**) when contracts require it.

### C. Auth Manager (The Vault) & Spoke Re-Verification
- Mints spoke-scoped `2LO` STS tokens and stores user-partitioned `3LO` / `BYO-OAuth` handles keyed by `(tenant_id, user_id, required_scope)`. Switching from a shared vendor OAuth app to a tenant's own `BYO-OAuth` Client ID requires one-time re-consent.
- Behind the Spoke's **Regional Internal ALB** (Envoy), TLS terminates at the ALB: use ALB frontend mTLS with a URL-map custom request header (`headerAction.requestHeadersToAdd`) forwarding `headerName: "X-Client-Cert-SPIFFE"`, `headerValue: "{client_cert_spiffe_id}"` with `replace: true` and `REJECT_INVALID` (or a Hub workload OIDC/SPIFFE JWT). Spoke MCP servers verify the `ctx+jwt` signature against the Hub KMS public key and check `tenant_id == expected_spoke_tenant` (never DPoP, since `ctx+jwt` lacks `cnf.jkt` and DPoP proofs are single-use and bound to the Ingress URI).

### D. Dual Data Plane & Two-Path PSC Split
- **Standard Pool:** Pooled MCP servers and shared AlloyDB (reference DB; portable to Cloud SQL, Spanner, Firestore, BigQuery) with forced RLS (`app.current_tenant_id`).
- **Enterprise Spoke Path A (PSC Published Services):** Hub `/32` consumer endpoint dialed via private **Cloud DNS FQDN** (e.g., `https://mcp.finvault.internal.cymbal.example`, preserving TLS SNI; never a raw IP) -> Spoke `ServiceAttachment` (`projects/{p}/regions/{r}/serviceAttachments/{name}`, `ACCEPT_MANUAL`) backed by a `/28` producer NAT subnet in the **Spoke VPC** -> Regional Internal ALB -> Spoke MCP & CMEK AlloyDB/Cloud SQL.
- **Enterprise Spoke Path B (PSC for Google APIs):** Hub PSC endpoint (`vpc-sc` bundle) + explicit **Spoke VPC-SC Ingress rules** (no `ServiceAttachment`) for Google-managed spoke resources (GCS custom `SKILL.md`, BigQuery, Spanner, and optional Control 3B Sessions/Firestore & Memory Bank).

---

## 3. Three-Layer Security (`Tenant ∩ User ∩ Agent`) & Six-Phase Promotion Blueprint

| **PEP / State Boundary** | **Repository Modules** | **Status & What It Verifies** |
| --- | --- | --- |
| **1. Hub Tier Router & Spoke ACL PEP** | [`examples/pattern-c-hybrid-psc/`](../../examples/pattern-c-hybrid-psc/README.md), [`pattern_c_hybrid_router_and_migrator.py`](../../pattern-c-hybrid-psc/solution-implementation/pattern_c_hybrid_router_and_migrator.py) | **Live (starter, strict binding on):** rejects unauthenticated, cross-tenant, unmapped, and unsigned direct-pool calls (`6/6` refused). **Design:** Spoke MCP checks `tenant_id == expected_spoke_tenant` + ALB mTLS SPIFFE header or workload JWT. |
| **2. `SHADOW_SYNC` & Split Backfill Gate** | [`pattern_c_hybrid_router_and_migrator.py`](../../pattern-c-hybrid-psc/solution-implementation/pattern_c_hybrid_router_and_migrator.py) (in-memory only) | **Design blueprint:** version-checked AlloyDB dual-write + watermarked `T0` `SHA-256` parity over Path A; separate optional Control 3B Memory Bank copy (pause `GenerateMemories`, then `ListMemories` -> `CreateMemory` over Path B). |
| **3. Atomic Firestore CAS, Drain & Soak** | [`examples/pattern-c-hybrid-psc/`](../../examples/pattern-c-hybrid-psc/README.md) (Phase 4 live) | **Live:** Firestore CAS flip (`route_version: N -> N+1` in starter; `route_epoch` in design). **Design:** Memorystore cache invalidation + epoch fencing, drain `>= max(turn timeout, ctx+jwt TTL)` (e.g., `>300s`), read-only Pool soak/rollback window, then purge. |

### Six-Phase Production Promotion Blueprint (Matches Figure 2)
1. **Phase 1 (Provision Spoke, `epoch N`):** Terraform stamps the spoke VPC (same or dedicated project), CMEK key, `/28` producer NAT subnet + `ServiceAttachment`, Hub `/32` endpoint + Cloud DNS FQDN, Path B `vpc-sc` endpoint + VPC-SC Ingress rules, and optional `BYO-OAuth` app.
2. **Phase 2 (`SHADOW_SYNC`, `epoch N`, design):** Reads stay on Shared Pool; new AlloyDB writes dual-commit with monotonic row versions. Do **not** dual-write Memory Bank for hash comparison (LLM consolidation is non-deterministic).
3. **Phase 3 (Split Backfill & Parity, `epoch N`, design):** (3a) Pin watermark `T0`, backfill AlloyDB/`pgvector` rows `<= T0` skipping newer spoke versions, compare `SHA-256` at `T0` (abort on drift). (3b) If Control 3B applies, pause `GenerateMemories` on the old scope and copy distilled facts via `ListMemories` -> `CreateMemory` (using a migration identity, since `memoryScope` IAM CEL does not cover `ListMemories`/`PurgeMemories`).
4. **Phase 4 (Atomic CAS Flip, `N -> N+1`, CAS live in starter):** Flip Firestore route to the spoke's private FQDN; invalidate Memorystore caches and enforce `route_epoch` fencing across Ingress/Egress replicas (design).
5. **Phase 5 (Drain & Soak, design):** Drain in-flight `epoch N` turns for `>= max(turn timeout, ctx+jwt TTL)` (e.g., `>300s` to cover Part 2's `300s` `ctx+jwt` TTL), keeping the Pool read-only across a soak/rollback window (rollback advances monotonically to `epoch N+2` after reconciling any `N+1` spoke writes).
6. **Phase 6 (Purge Pool, design):** Only after soak passes, tombstone and delete residual Pool rows, unlink the pooled AEAD DEK, and purge the old Memory Bank scope (if Control 3B).

---

## 4. Composable Terraform Architecture & PSC Sizing

| **Component** | **Pattern C Configuration (`terraform-hybrid-psc-blueprint/` & starter)** | **Why It Avoids VPC Peering Sprawl & SNAT Pitfalls** |
| --- | --- | --- |
| **Hub Consumer VPC** | Cloud Run Direct VPC Egress (starter) + `/32` PSC consumer forwarding rule; extend with Cloud DNS Private Zone FQDN and a `vpc-sc` PSC endpoint for Google APIs (design). | Avoids per-VPC peering quotas and transitive routing limits; preserves TLS SNI and ALB host routing; shard Hub VPCs per region when approaching consumer endpoint quotas. |
| **Spoke Producer VPC** | Regional Internal ALB (starter; input var in blueprint) + `/28` `PRIVATE_SERVICE_CONNECT` NAT subnet (in the **Spoke** VPC: `10.140.10.0/28` in starter, `10.240.0.0/28` in blueprint) + `ServiceAttachment` (`ACCEPT_MANUAL`). | Spokes can reuse overlapping RFC 1918 CIDRs with strictly unidirectional Hub -> Spoke initiation. Default `1` NAT IP/endpoint = `64,512` ports; widening `/28` (12 usable IPs; 4 reserved) adds room for more *endpoints*, not ports/connection. Use `--nat-ips-per-endpoint=2` (cannot be decreased once set; for VM backends, simultaneous IPv4 connections are capped by VM vCPUs: `65,535` for 1–7, `98,302` for 8–15, `131,070` for 16+, with `129,024` as the 2-IP source-port ceiling per destination IP/port/protocol; Envoy-based Regional Internal ALBs add proxy instances so total connections scale past the `65,535` per-proxy baseline when the proxy-only subnet has free IPs (each endpoint stays capped by its NAT source ports)), extra endpoints, and HTTP/2 or gRPC pooling. |

---

## 5. Pattern C Enforcement Across All 10 Multi-Cloud SaaS Targets (`AWS Bedrock AgentCore MCP`)

| SaaS & Target ID | Pattern C Hybrid PSC Control Enforced | Verified Spoke Impersonation Block | Live S3 Audit Ledger |
| :--- | :--- | :--- | :--- |
| **`SAAS-01` ThoughtSpot (`HXGGFMZBKE`)** | Hub-routed Liveboard cutover from Pool to Enterprise PSC Spoke | `HTTP 403` spoke impersonation blocked (external AWS ledger code: `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED`; not emitted by repo `*.py`) | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/thoughtspot-spotter?format=json&pattern=PATTERN_C_HYBRID_PSC_SPOKE) |
| **`SAAS-02` Sigma Computing (`IZVODT083Q`)** | Atomic workbook route switch (`Pool -> Enterprise PSC Spoke`) | `HTTP 403` cross-org / spoke route spoof blocked | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/sigma-computing?format=json&pattern=PATTERN_C_HYBRID_PSC_SPOKE) |
| **`SAAS-03` ServiceNow ITSM (`ZS9VGYHBQL`)** | Tier-aware `3LO` Vault routing across Hub and Enterprise Spoke | `HTTP 403` spoke spoof / `HTTP 401` missing 3LO | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/servicenow-itsm?format=json&pattern=PATTERN_C_HYBRID_PSC_SPOKE) |
| **`SAAS-04` Veeva / Muse EDC (`TWQU0KSRVF`)** | Spoke CMEK clinical enclave pinning via PSC endpoint (FQDN) | `HTTP 403` spoke impersonation blocked (external AWS ledger code: `HYBRID_ROUTER_SPOKE_IMPERSONATION_BLOCKED`; not emitted by repo `*.py`) | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/muse-poc?format=json&pattern=PATTERN_C_HYBRID_PSC_SPOKE) |
| **`SAAS-05` Salesforce & Jira (`K5JAEFCQ6E`)** | Continuous Hub Sensitive Data Protection (DLP API) IBAN/SWIFT scrub across spoke cutover | `HTTP 403` spoke spoof (`raw_pii_leaked=False`) | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/salesforce-jira?format=json&pattern=PATTERN_C_HYBRID_PSC_SPOKE) |
| **`SAAS-06` Databricks Unity (`TERCK8SLBP`)** | Dynamic SQL route switch from shared catalog to spoke catalog | `HTTP 403` cross-spoke Unity catalog spoof blocked | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/databricks-unity?format=json&pattern=PATTERN_C_HYBRID_PSC_SPOKE) |
| **`SAAS-07` Snowflake Cortex (`CCMDEVZV2S`)** | Spoke CMEK warehouse binding + `SECONDARY ROLES NONE` guard | `HTTP 403` spoke impersonation / role escalation | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/snowflake-cortex?format=json&pattern=PATTERN_C_HYBRID_PSC_SPOKE) |
| **`SAAS-08` Workday HCM RaaS (`RAOTMUMJTZ`)** | Principal `3LO` continuity across `CAS` cutover (same OAuth client) | `HTTP 403` spoke spoof / `401` principal mismatch | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/workday-raas?format=json&pattern=PATTERN_C_HYBRID_PSC_SPOKE) |
| **`SAAS-09` Datadog SRE (`G767QR3TQZ`)** | Uninterrupted `@tenant_id` OTel spans across promotion epochs | `HTTP 403` spoke spoof / `400` log injection block | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/datadog-sre?format=json&pattern=PATTERN_C_HYBRID_PSC_SPOKE) |
| **`SAAS-10` CrowdStrike / Okta (`C7EYM614F2`)** | `DPoP` (`jkt`) verified at Ingress; KMS `ctx+jwt` + `tenant_id` check on Hub -> Spoke | `HTTP 403` spoke spoof / `401` Ingress `DPoP` replay block | [S3 Ledger JSON](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/crowdstrike-okta?format=json&pattern=PATTERN_C_HYBRID_PSC_SPOKE) |

### Run the Verification Suite

```bash
# Local in-memory reference simulation + 5-hop unit tests:
python3 -B pattern-c-hybrid-psc/zero-downtime-tier-upgrade-suite/run_tier_migration_suite.py
python3 -B -m unittest core-cymbal-agent/tests/test_five_hop_pipeline.py -v

# Live GCP starter (Phase 4 atomic Firestore CAS flip over PSC):
cd examples/pattern-c-hybrid-psc
STRICT_JWT_TENANT_BINDING=1 KMS_PROTECTION_LEVEL=HSM ./deploy.sh
./verify.sh
```

<!-- E2E_FLOW_START -->
<!-- Canonical Step-by-Step Logical & Technical E2E Flows served dynamically from diagrams/diagram_e2e_flows.json -->
<!-- E2E_FLOW_END -->
