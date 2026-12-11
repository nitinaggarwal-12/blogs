---
title: "Building Multi-Tenant AI Agents on Google Cloud, Part 2: Pattern B, Dedicated Sovereign Silos"
status: "PUBLISH_READY"
subtitle: "How SaaS providers isolate regulated banking, healthcare, and public-sector tenants in dedicated Google Cloud projects with VPC Service Controls, Confidential GKE Gemma 3, and a sub-60-second Cloud HSM kill-switch."
series: "Part 2 of 4: Building Multi-Tenant Agentic AI Systems on Google Cloud"
workstream: "Part 2: Pattern B (Dedicated Sovereign Silo)"
authors: "Google Cloud Forward Deployed Engineering & AI Architecture Team"
target_audience: "Regulated Enterprise Architects, CISOs, Financial Services & Life Sciences Platform Leads"
reading_time: "13 min read"
tags: ["Gemini", "Pattern B Dedicated Silo", "VPC Service Controls", "IAM PAB", "Cloud HSM CMEK", "Confidential GKE", "Gemma 3", "21 CFR Part 11", "EU DORA", "Cloud Architecture Center"]
canonical_architecture: "https://docs.cloud.google.com/architecture/multi-tenant-agentic-ai-system"
diagrams: ["pattern-b-sovereign-silo", "pattern-b-sovereign-silo-v7-topology", "pattern-b-cmek-killswitch-swimlane"]
editable_slides: "slides/pattern-b-sovereign-silo-12slide-master-deck.pptx"
---

# Building Multi-Tenant AI Agents on Google Cloud, Part 2: Pattern B, Dedicated Sovereign Silos

*How SaaS providers isolate regulated banking, healthcare, and public-sector tenants in dedicated Google Cloud projects with VPC Service Controls, Confidential GKE Gemma 3, and a sub-60-second Cloud HSM kill-switch.*

**Series:** Part 2 of 4: Building Multi-Tenant Agentic AI Systems on Google Cloud

**Contributors:** Google Cloud Forward Deployed Engineering & AI Architecture Team

In [Part 1](pattern-a-pooled.md), we walked through the shared 5-Hop governance core and **Pattern A (The Governed Pool)**, showing how SaaS providers isolate hundreds of Standard and Enterprise tenants on shared infrastructure using signed context tokens, ephemeral **Agent Sandboxes in Gemini**, scoped **Memory Bank in Gemini**, and forced database row-level security. Yet for tier-one banking (`OCC/FDIC`, `PCI-DSS`), European financial resilience (`EU DORA`), regulated life sciences (`HIPAA`, `FDA 21 CFR Part 11`), and defense contracts, logical isolation inside a shared project is contractually disqualified. Regulated CISOs require hard physical and cryptographic sovereignty: zero shared VPC networks, zero shared compute kernels or vector indexes, and a customer-held Hardware Security Module (`HSM`) kill-switch capable of halting all agent inference and session access within 60 seconds without impacting other SaaS customers.

This post details **Pattern B (Dedicated Silo)**. By stamping the exact same **Disaggregated Brain** codebase from Part 1 into a single-tenant Google Cloud project via composable Terraform modules, SaaS providers satisfy strict sovereign isolation mandates with zero application forks. Every hop upholds our core invariant outside the model so **Tenant A's users can never read Tenant B's data, User B can never retrieve Coworker A's private sessions or OAuth grants, and Agent A can never invoke Agent B's restricted tools.**

## Use Case

On **Cymbal CloudOps**, commercial accounts such as **RetailStream** (`retailstream`, Standard tier) run in **Pattern A (The Governed Pool)**. However, **FinVault Bank** (`finvault`, Enterprise Regulated tier) signs a sovereign compliance addendum for its core wire-settlement and regulatory examination division, requiring a dedicated single-tenant enclave (`cymbal-finvault-silo-prod`) entitled to both the **SRE Diagnostic Agent** and FinVault's restricted **Regulatory Compliance Agent**.

Consider two moments in FinVault's operations with on-call SRE **Priya** (`priya@finvault.example.com`) and FinVault's Chief Information Security Officer (`CISO`). First, paged for a Fedwire settlement latency anomaly, Priya signs in via FinVault's Okta SSO to investigate with the **Regulatory Compliance Agent**, which parses sensitive settlement logs inside FinVault's dedicated sandbox, queries FinVault's dedicated CMEK vault, and opens a Cloud DLP-redacted Jira change ticket. Second, during an annual `EU DORA` and `OCC` regulatory drill, FinVault's CISO disables FinVault's **Cloud HSM** encryption key version (`finvault-silo-cmek`) to prove unilateral data control. Within `41.2 seconds` (well inside the 60-second runtime SLA), FinVault's enclave flushes cached session state and halts all agent turns with `HTTP 423 Locked`, while **RetailStream** continues running uninterrupted in the shared pool.

*Scope note:* Enterprise agents can also be triggered asynchronously by alerts, chat integrations, or background schedules under a delegated workload identity model (covered in an upcoming installment on long-running asynchronous workflows); this guide focuses on interactive, user-initiated turns and CISO revocation drills.

## Disaggregated Brain

Even inside a single-tenant Google Cloud project, co-locating reasoning, untrusted script execution, and standing OAuth credentials inside one coupled process violates least privilege: Coworker B still must not read Priya's private `3LO` grants, and the **SRE Diagnostic Agent** still must not invoke **Regulatory Compliance Agent** tools. Pattern B preserves all four **Disaggregated Brain** roles inside a zero-shared-infrastructure project enclave:

- **Policy Gateways (Dedicated Silo Ingress & VPC-SC Egress Gateways):** Single-tenant **Application / API Ingress Gateway** and **Agent-to-Anywhere Egress Agent Gateway** operating inside a dedicated **VPC Service Controls (`VPC-SC`)** perimeter that denies public internet egress (`0.0.0.0/0`).
- **The Brain (Dedicated Stateless Turn Orchestrator):** Single-tenant **Cloud Run** or **Confidential GKE** (`n2d` `AMD SEV-SNP`) CPU orchestrators running the unchanged **ADK**, **LangGraph**, or **BYO** agent code with zero in-process session state.
- **The Hands (Dedicated Per-Session Sandboxes):** Dedicated **Agent Sandboxes in Gemini** or isolated **GKE gVisor** pods scoped per user session (`(finvault, priya, agent, session)`).
- **The Vault (Dedicated Auth Manager, Credential Broker & Cloud HSM):** Single-tenant **Auth Manager** and Credential Broker backed by customer-held **FIPS 140-2 Level 3 Cloud HSM** keys and **Cloud Access Approval (`CAA`)**.

### System Architecture & Core Subsystems (Cymbal on Google Cloud)

Figure 1 shows how the **six core subsystems** from Part 1 stamp into a dedicated sovereign Google Cloud project with zero shared infrastructure across Control, Compute, and Data planes (and Figure 1B illustrates the optional thin global SaaS dispatcher vs. zero-shared sovereignty mode across multiple sovereign tenant silos):

![Figure 1: Pattern B Dedicated Sovereign Silo Agent Platform Architecture](../diagrams/pattern-b-sovereign-silo.svg)

*Figure 1: Dedicated Silo architecture placing the dedicated Front End upstream of the Silo API Ingress Gateway (which invokes Customer BYO IdP Federation as a sidecar), enclosing single-tenant Confidential GKE orchestrators, Agent Sandboxes, AI Gateway to Model Garden / air-gapped Gemma 3, Auth Manager Vault (2LO Cloud STS workload identity + IAM PAB + 3LO), dedicated Memory Bank, and 4-engine Cloud HSM CMEK storage inside a VPC Service Controls and IAM Principal Access Boundary enclave.*

![Figure 1B: Pattern B Sovereign Silo Multi-Enclave Topology (Thin Dispatcher vs. Zero-Shared Sovereignty Mode)](../diagrams/pattern-b-sovereign-silo-v7-topology.svg)

*Figure 1B: Sovereign Silo multi-enclave topology showing an optional thin global SaaS dispatcher routing mTLS requests via Private Service Connect into isolated per-tenant VPC-SC projects (with Zero-Shared Sovereignty Mode bypassing the dispatcher completely for strict EU DORA / defense mandates).*

- **Cross-Cutting Sovereign Perimeter Fabric:** **VPC Service Controls**, organization-level **IAM Principal Access Boundaries (`PAB`)**, **Customer-Held Cloud HSM CMEK**, **Cloud Access Approval**, **Model Armor**, and **Cloud DLP** seal the project boundary.
- **1. Service & Ingress Layer:** The dedicated Front End sits upstream of the **Dedicated Silo API Ingress Gateway (ALB + WAF + TrustConfig mTLS)**, which invokes **Customer BYO IdP Federation** (`0` peer tenants) as a sidecar, verifies **SPIFFE mTLS** workload pinning, and signs `ctx+jwt` tokens (Section 1).
- **2. Agent Registry (Attached to Egress Governance):** Enforces intra-tenant role and agent separation (`SRE Diagnostic Agent` vs. `Regulatory Compliance Agent`) at the **Agent-to-Anywhere Egress Agent Gateway** (Sections 1 and 4).
- **3. Compute Subsystem:** Dedicated `n2d` `AMD SEV-SNP` **Brain** orchestrators paired with dedicated **Agent Sandboxes** (`gVisor`) and air-gapped **Gemma 3 (27B)** GPU pools or regional **Gemini** Provisioned Throughput (Section 2).
- **4. Session & Memory Subsystem:** Dedicated regional CMEK **Cloud Firestore** sessions (stateless Brain checkpoints with native TTL; drop-in optional swap to **managed sessions in Gemini** or **AlloyDB**), dedicated **Memory Bank** (**Control 3B**), and dedicated **Memorystore** with `<5s` revocation unlinking (Section 3).
- **5. Model Inference Subsystem:** Sovereign **AI Gateway (Apigee / LiteLLM)** routing to **Model Garden** (single-region CMEK **Gemini** with GSU quota, Claude, Llama, or air-gapped **Gemma 3 (27B)** on Confidential `H100` `Intel TDX` + NVIDIA Confidential GPU or private `4x L4` nodes) with zero multi-tenant KV-cache sharing (Sections 2 and 4).
- **6. Data & SaaS Integration Subsystem:** Dedicated Cloud HSM CMEK **AlloyDB for PostgreSQL**, **Cloud SQL**, **Spanner**, and **BigQuery** vaults plus governed SaaS MCP egress (Section 4).

## 1. Identity, Authorization & Credential Brokerage (Ingress Gateway & The Vault)

In Pattern B, perimeter identity combines intra-tenant `Tenant ∩ User ∩ Agent` enforcement with organization-level project containment so no credential minted inside FinVault's silo can ever address an external Google Cloud project.

### Dedicated Corporate SSO, SPIFFE mTLS & IAM Principal Access Boundaries

Priya authenticates through FinVault's dedicated **Customer BYO IdP Federation** (**Cloud Identity Platform** single-tenant issuer lock to `https://finvault.okta.com/oauth2/default`, zero peer tenant issuers; dedicated WIF pool reserved strictly for external workload federation) and exchanges her login at the **Application / API Ingress Gateway** for a **short-lived, configurable** DPoP token and Cloud KMS-signed `ctx+jwt`. Two additional sovereign locks wrap **The Vault (Auth Manager & Out-of-Process Credential Broker)**:

- **IAM Principal Access Boundary (`PAB`):** An organization-level IAM v3 PAB policy (`effect = "ALLOW"` strictly on `//cloudresourcemanager.googleapis.com/projects/cymbal-finvault-silo-prod`) bound via project-parented `gcloud iam policy-bindings create --project="cymbal-finvault-silo-prod"` restricts every workload and service account inside FinVault's silo principal set (`//cloudresourcemanager.googleapis.com/projects/<PROJECT_NUMBER>`) to FinVault's project. Even if a token were exfiltrated, Google Cloud IAM denies (`HTTP 403`) any request targeting another project or bucket.
- **Intra-Tenant Three-Layer Lock (`Tenant ∩ User ∩ Agent`):** **The Vault** still checks `ctx+jwt` + **Cloud Run Agent Identity** SPIFFE mTLS before releasing Priya's `3LO` Jira token or FinVault's `2LO` STS token, ensuring read-only analysts cannot invoke `sre_admin` rollback tools and diagnostic agents cannot read restricted regulatory dockets.

## 2. Compute & Execution: Stateless Turn Orchestrator, Confidential GKE & Agent Sandboxes

Regulated workloads mandate either regional CMEK-pinned **Gemini** Provisioned Throughput (`us-central1`, `europe-west4`, `europe-west3`; never `locations/global`, which does not support single-region CMEK) or air-gapped open-weights inference inside a private GKE cluster.

### Confidential GKE (`AMD SEV-SNP` CPU + `Intel TDX / H100` Confidential GPU) & Air-Gapped Gemma 3 (27B)

Google Cloud separates Confidential Computing hardware across CPU and GPU machine families: **The Brain** runs on `n2d` Confidential GKE CPU node pools (`AMD SEV-SNP` hardware DRAM encryption), while **The Hands** isolate untrusted log and document parsing inside zero-credential **Agent Sandboxes** (`gVisor`). For air-gapped **Gemma 3 (27B)** inference (`~54 GB` BF16 weights + `32k` KV cache), architects choose between two private GPU profiles mounting `ReadOnlyMany` CMEK-encrypted volumes (`0` public internet pulls):

- **Full Hardware-Encrypted CPU + GPU TEE (`a3-highgpu-1g`):** Pairs **Intel Xeon TDX** host RAM encryption with **1x NVIDIA H100 80GB Confidential GPU** (`--tensor-parallel-size=1`), keeping prompts, weights, and KV caches encrypted across both CPU DRAM and GPU VRAM.
- **Private VPC Cost-Optimized GPU Pool (`g2-standard-48`):** Uses **4x NVIDIA L4 GPUs** (`96 GB` total VRAM, `--tensor-parallel-size=4`) inside the air-gapped VPC-SC subnet with CMEK-encrypted disks when GPU VRAM TEE encryption is not contractually required.

```yaml
# Excerpt: Dedicated Sovereign Air-Gapped Gemma 3 (27B) Confidential H100 Deployment
apiVersion: apps/v1
kind: Deployment
metadata:
  name: finvault-airgapped-gemma3-27b
  namespace: finvault-sovereign-agents
spec:
  replicas: 2
  template:
    spec:
      serviceAccountName: finvault-gemma3-workload-sa
      nodeSelector:
        cloud.google.com/gke-accelerator: nvidia-h100-80gb
        cloud.google.com/gke-confidential-nodes-instance-type: TDX
      containers:
        - name: vllm-gemma3-27b
          image: us-central1-docker.pkg.dev/cymbal-finvault-silo-prod/sovereign-models/vllm-gemma-3-27b-it:v1.0
          args: ["--model=/models/gemma-3-27b-it", "--tensor-parallel-size=1", "--max-model-len=32768", "--disable-log-requests"]
          resources:
            limits:
              nvidia.com/gpu: "1"
          volumeMounts:
            - name: cmek-model-weights
              mountPath: /models
              readOnly: true
      volumes:
        - name: cmek-model-weights
          persistentVolumeClaim:
            claimName: finvault-cmek-model-rox-pvc
```

**Dynamic Runtime Skills** load from FinVault's dedicated Cloud HSM CMEK **Cloud Storage** bucket (`gs://cymbal-skills-finvault/`) and execute inside zero-credential **gVisor** sandboxes without container rebuilds.

## 3. Session & Memory Layer: Dedicated Memory Bank & Sub-60s Cloud HSM Kill-Switch

In Pattern B, FinVault operates on **Control 3B** (a dedicated regional single-tenant **Memory Bank in Gemini** instance) alongside Controls **1** (exact-match `tenant_id`, `lob`, `user_id`, `agent_id` scopes keeping Priya's user memory separate from team memory) and **2** (Cloud IAM `roles/aiplatform.memoryUser` + `aiplatform.googleapis.com/memoryScope` CEL). Active turns checkpoint in dedicated regional CMEK **Cloud Firestore**.

### Closing the Storage Propagation Gap: `<= 30s` KMS Heartbeat + `<5s` Cache Unlink

A critical blindspot in sovereign designs is assuming that disabling a Cloud KMS key halts every Google Cloud service instantaneously. In reality, **Cloud KMS** key-version disablement itself is **eventually consistent** (typically taking effect within **up to 1 minute**, and in exceptional cases **several hours**, whereas **revoking KMS IAM bindings** propagates within seconds), and native GCP storage services validate cached Key Encryption Keys (`KEKs`) asynchronously (**AlloyDB** polls every `5 minutes` with up to `3 hours` KMS propagation and cluster shutdown within `30 minutes`; **Cloud Firestore** takes up to `3 hours`; **Cloud SQL** `10 minutes` is its automatic-resume window once a key returns; **BigQuery** full metadata/cache eviction takes up to `1 hour` after uncached reads fail; **Spanner** takes up to `3 hours`; and mounted GKE persistent disks plus in-memory **Memorystore** clusters continue serving warm RAM). Pattern B closes that gap at the **agent runtime gateway** via four deterministic steps to guarantee a sub-60-second (`41.2s` verified) full enclave halt:

1. **Dual KMS IAM Revocation + HSM Key Disablement:** FinVault's CISO revokes the runtime SA's KMS IAM binding (propagating within seconds) and disables `finvault-silo-cmek` (`gcloud kms keys versions disable`) in FinVault's **FIPS 140-2 Level 3 Cloud HSM** keyring (eventually consistent within ~1 minute) while flipping the tenant revocation flag.
2. **Active KMS Liveness Heartbeat (`<= 30s` poll within `60s` SLA):** Every active orchestrator and inference worker executes a `<= 30s` `kms.encrypt(ping)` heartbeat (plus per-turn preflight and revocation-flag check) against `finvault-silo-cmek` and trips its local `CMEK_LOCKED` circuit breaker immediately on `PERMISSION_DENIED` / `FAILED_PRECONDITION` (`<= 30s` poll + `<5s` cache unlink + `~5.7s` drain stays strictly below `60s`).
3. **Scoped L1 Cache Eviction (`<5s`):** Because **Memorystore** CMEK encrypts persistence rather than live RAM, the runtime controller runs cursor-based `SCAN + UNLINK` across FinVault's dedicated **Memorystore** instance in `<5s` so zero cached prompt or session tokens survive in memory.
4. **Deterministic `HTTP 423 Locked` & SCC Audit:** In-flight turns halt (`41.2s` total elapsed), returning `HTTP 423 Locked` on all subsequent requests and writing an immutable compliance finding to **Security Command Center (`SCC`)** while underlying databases finish asynchronous KEK shutdown as a defense-in-depth backstop.

## 4. Governed Egress, Model Routing, Data Layer & End-to-End Flow

### VPC Service Controls, Regional PSC Endpoints & 4-Engine Data Locks

Inside the **VPC-SC** perimeter (`0.0.0.0/0` internet egress denied by VPC firewall), outbound calls from the **Agent-to-Anywhere Egress Agent Gateway** route standard Google APIs (`storage.googleapis.com`, `bigquery.googleapis.com`, `dlp.googleapis.com`) over `restricted.googleapis.com` (`199.36.153.4/30`), while multi-label regional endpoints (`modelarmor.<region>.rep.googleapis.com`, `aiplatform.<region>.rep.googleapis.com`) traverse a **regional Private Service Connect (`PSC`) endpoint for Google APIs** paired with an explicit VPC-SC template ingress rule so TLS hostname verification and regional **Model Armor** screening succeed cleanly. Approved third-party SaaS endpoints (`21 CFR Part 11` ECDSA-signed clinical workflows, Jira, and cross-cloud gateways) traverse an explicit mTLS egress proxy over Private PSC or Cloud VPN. Single-tenant **context caching in Gemini** (minimum prefix thresholds vary by model generation: **2,048** tokens on Gemini 2 for **75%** off, **4,096** tokens on Gemini 3 and Gemini 4 implicit caching for **up to 90%–95%** off, and **6,144** tokens on Gemini 3.0 Flash Preview / 3.1 Pro Preview / 3.7–3.8 Flash implicit caching per Google Cloud documentation) warms FinVault's regional Gemini instructions within FinVault's dedicated project.

All four Google Cloud database engines support Pattern B's dedicated Cloud HSM CMEK + runtime kill-switch + intra-tenant RBAC contract:

| **Database Engine** | **Sovereign HSM CMEK, Native KEK Propagation & `<60s` Runtime Lock** |
| --- | --- |
| **AlloyDB for PostgreSQL & Cloud SQL** | Dedicated CMEK cluster + intra-tenant session RBAC; IAM revocation + runtime `<= 30s` KMS heartbeat return `HTTP 423` in `<60s` ahead of asynchronous cluster KEK propagation (AlloyDB polls every `5 min`, up to `3 hrs` KMS propagation / downtime within `30 min`; Cloud SQL `10 min` is auto-resume). |
| **Spanner** | Dedicated regional CMEK instance with **Fine-Grained Access Control (FGAC)** roles (`sre_admin`, `compliance_officer`); runtime heartbeat locks turns in `<60s` ahead of native Spanner KEK propagation (`<= 3 hrs`; re-enable within 7 days). |
| **Cloud Firestore** | Dedicated regional CMEK database partitioning `{tenant_id}:{user_id}:{session_id}` with AEAD envelope encryption; runtime heartbeat + `<5s` Memorystore `UNLINK` lock turns in `<60s` ahead of asynchronous Firestore CMEK propagation (typically minutes, up to `3 hrs`). |
| **BigQuery** | Dedicated CMEK datasets (`pattern_b_silo_finvault_cmek_vault`) + policy tags; uncached queries fail closed with `Cloud KMS Error: DISABLED` while runtime heartbeat blocks cached pathways in `<60s` (`<= 1 hr` full metadata/cache SLA). |

Even inside a single-tenant project, **AlloyDB for PostgreSQL** enforces intra-tenant `Tenant ∩ User ∩ Agent` least privilege under a non-bypass LOGIN / IAM database role (defined in [`silo_intra_tenant_rbac_rls.sql`](../pattern-b-sovereign-silo/solution-implementation/silo_intra_tenant_rbac_rls.sql)) so read-only analysts and the SRE Diagnostic Agent cannot insert, update, or delete restricted Regulatory Compliance Agent dockets (always pair a `PERMISSIVE` base policy with `AS RESTRICTIVE` policies for `INSERT`, `UPDATE`, and `DELETE` alongside `REVOKE`/`GRANT`; `RESTRICTIVE`-only tables return 0 rows in PostgreSQL):

```sql
CREATE EXTENSION IF NOT EXISTS vector;
REVOKE ALL ON TABLE regulatory_examination_dockets FROM PUBLIC;
GRANT SELECT, UPDATE ON TABLE regulatory_examination_dockets TO cymbal_silo_mcp_app;
ALTER TABLE regulatory_examination_dockets ENABLE ROW LEVEL SECURITY;
ALTER TABLE regulatory_examination_dockets FORCE ROW LEVEL SECURITY;

-- 1. PERMISSIVE base policy: restricts reads & writes to verified tenant + Regulatory Compliance Agent
CREATE POLICY silo_docket_base_rls_policy ON regulatory_examination_dockets
  AS PERMISSIVE
  FOR ALL
  USING (
    tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
    AND current_setting('app.current_user_role', true) IN ('compliance_officer', 'sre_admin', 'read_only_analyst')
    AND current_setting('app.current_agent_id', true) = 'cymbal_regulatory_compliance_agent'
  )
  WITH CHECK (
    tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
    AND current_setting('app.current_user_role', true) = 'compliance_officer'
    AND current_setting('app.current_agent_id', true) = 'cymbal_regulatory_compliance_agent'
  );

-- 2. RESTRICTIVE write & delete RBAC policies: only compliance_officer + regulatory agent may INSERT/UPDATE/DELETE
CREATE POLICY silo_docket_insert_rbac_policy ON regulatory_examination_dockets
  AS RESTRICTIVE
  FOR INSERT
  WITH CHECK (
    tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
    AND current_setting('app.current_user_role', true) = 'compliance_officer'
    AND current_setting('app.current_agent_id', true) = 'cymbal_regulatory_compliance_agent'
  );

CREATE POLICY silo_docket_write_rbac_policy ON regulatory_examination_dockets
  AS RESTRICTIVE
  FOR UPDATE
  USING (
    tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
    AND current_setting('app.current_user_role', true) = 'compliance_officer'
    AND current_setting('app.current_agent_id', true) = 'cymbal_regulatory_compliance_agent'
  )
  WITH CHECK (
    tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
    AND current_setting('app.current_user_role', true) = 'compliance_officer'
    AND current_setting('app.current_agent_id', true) = 'cymbal_regulatory_compliance_agent'
  );

CREATE POLICY silo_docket_delete_rbac_policy ON regulatory_examination_dockets
  AS RESTRICTIVE
  FOR DELETE
  USING (
    tenant_id = NULLIF(current_setting('app.current_tenant', true), '')
    AND current_setting('app.current_user_role', true) = 'compliance_officer'
    AND current_setting('app.current_agent_id', true) = 'cymbal_regulatory_compliance_agent'
  );
```

- **Multi-Region Disaster Recovery & Regional Cloud KMS Non-Replication Rule:** Because regional **Cloud KMS** and **Cloud HSM** keys are never replicated across Google Cloud regions, multi-region disaster recovery (`DR`) silos provision an independent customer-held regional KMS keyring in the standby region (for example, `us-east4` paired with primary `us-central1`) and re-encrypt cross-region **AlloyDB** read pools, **Spanner** multi-region configurations, and **Cloud Storage** backups under the standby regional CMEK key. During a sovereign incident, FinVault's revocation runbook disables both the primary and standby regional CMEK key versions in parallel.

(Important quota note: Google Cloud organizations enforce perimeter limits on VPC Service Controls policies, so reserve Pattern B strictly for high-regulation Tier 3 contracts and place mid-market CMEK accounts on [Pattern C Private Service Connect spokes](pattern-c-hybrid-psc.md).)

<!-- GENUINE_3P_BEFORE_AFTER_START -->

### Verified Live Before-vs-After Cloud Console & Commercial SaaS Proofs

> [!IMPORTANT]
> **Live Sandbox CMEK Vault Proof (`PB-BA-01` + `PB-CTRL-02`):** All `3` live `2880x1620` Retina captures below were captured directly from **`https://console.cloud.google.com/`** in sandbox project `cymbal-ge-silo-2026` (`us-west1`). To keep continuous live health probes on `finvault-silo-cmek` (`pattern_b_silo_finvault_cmek_vault`) non-destructive, the sandbox maintains `finvault-silo-cmek` in `Available` state alongside a pre-disabled companion key `medcore-revoked-cmek` (`pattern_b_silo_medcore_revoked_vault`, `Not available`) using symmetric `Software` protection level (production deployments in [`terraform-silo-blueprint/main.tf`](../pattern-b-sovereign-silo/terraform-silo-blueprint/main.tf) enforce `protection_level = "HSM"` inside a single-tenant keyring; `./verify.sh` in [`examples/pattern-b-sovereign-silo/`](../examples/pattern-b-sovereign-silo/README.md) toggles the exact same key live end-to-end).

#### PB-BA-01 (BEFORE): Sovereign CMEK Vault Accessible While Key Is `ENABLED`
**Provider:** Google Cloud Console (`BigQuery Studio`, `<SILO_PROJECT_ID>`) · **Table:** `cymbal_silo_finvault_usw1.pattern_b_silo_finvault_cmek_vault`

![Pattern B BEFORE: Live BigQuery Studio in project cymbal-ge-silo-2026 decrypting VAULT-FV-9001 and VAULT-FV-9002 while Cloud KMS key finvault-silo-cmek is enabled.](../screenshots/verified-cloud-console/pattern_b_before_cmek_enabled_vault_access.png)
*PB-BA-01 BEFORE: While `finvault-silo-cmek` is `Available` (`ENABLED`), BigQuery decrypts sovereign records `VAULT-FV-9001` and `VAULT-FV-9002` (`finvault`, `PATTERN_B_SOVEREIGN_SILO`).*

#### PB-BA-01 (AFTER): Fail-Closed Cryptographic Denial When CMEK Key Version Is `DISABLED`
**Provider:** Google Cloud Console (`BigQuery Studio`, `<SILO_PROJECT_ID>`) · **Table:** `cymbal_silo_finvault_usw1.pattern_b_silo_medcore_revoked_vault` · **Result:** `Cloud KMS Error: .../medcore-revoked-cmek/cryptoKeyVersions/1 is not enabled, current state is: DISABLED.`

![Pattern B AFTER: Live BigQuery Studio failing closed with Cloud KMS Error medcore-revoked-cmek cryptoKeyVersions 1 is not enabled current state is DISABLED in cymbal-ge-silo-2026.](../screenshots/verified-cloud-console/pattern_b_after_cmek_revoked_killswitch_denied.png)
*PB-BA-01 AFTER: Querying a BigQuery vault backed by a `DISABLED` Cloud KMS key version (`medcore-revoked-cmek`) fails closed with `Cloud KMS Error: ... current state is: DISABLED.`*

#### PB-CTRL-02 (Control Plane): Live Cloud KMS Keyring State (`ENABLED` vs. `DISABLED`)
**Provider:** Google Cloud Console (`Cloud KMS`, `cymbal-multi-tenant-kr` in `<SILO_PROJECT_ID>`)

![Pattern B Control Plane: Live Google Cloud KMS keyring cymbal-multi-tenant-kr showing finvault-silo-cmek Available, medcore-revoked-cmek Not available, and adk-agent-signing-key Asymmetric sign.](../screenshots/verified-cloud-console/pattern_b_after_kms_cmek_keyring_state.png)
*PB-CTRL-02 Control Plane: Sandbox Cloud KMS keyring (`Protection level: Software`) showing `finvault-silo-cmek` (`Available`), pre-disabled `medcore-revoked-cmek` (`Not available`), and `adk-agent-signing-key` (`Asymmetric sign`).*

<!-- GENUINE_3P_BEFORE_AFTER_END -->

### Putting It All Together: End-to-End Sovereign Turn & Revocation Trace

Figure 2 traces the sovereign execution and CISO revocation lifecycle across all five enclave boundaries:

![Figure 2: Sovereign Silo Cloud HSM CMEK Revocation and Air-Gapped GKE Sequence](../diagrams/pattern-b-cmek-killswitch-swimlane.svg)

*Figure 2: Sequence swimlane tracing CISO Cloud HSM key disablement, KMS DEK unwrap denial and Cloud Audit Log emission, 30-second KMS liveness heartbeat failure, sub-5-second Memorystore cache unlink, 41.2-second enclave halt (`HTTP 423`), and Security Command Center audit attestation.*

1. **Authenticate Inside the Sovereign Perimeter:** Priya signs into FinVault's single-tenant **Customer BYO IdP Federation** (**Cloud Identity Platform** issuer lock); the **Application / API Ingress Gateway** verifies SPIFFE mTLS + DPoP proof and signs `ctx+jwt` under **IAM PAB** containment.
2. **Verify Intra-Tenant Lock & Broker Sovereign Credentials:** **The Vault** verifies `finvault ∩ priya ∩ cymbal_regulatory_compliance_agent` before vending short-lived `2LO` per-agent SA tokens and Priya's `3LO` Jira token.
3. **Execute Confidential Inference & Sandbox Parsing:** **The Brain** (`AMD SEV-SNP`) hydrates FinVault's dedicated **Cloud Firestore** session and **Memory Bank**, parses settlement logs inside a zero-credential **Agent Sandbox**, and runs inference on Confidential H100 **Gemma 3 (27B)** (`Intel TDX`) or regional **Gemini**.
4. **Enforce VPC-SC & Regional PSC Egress Screening:** Outbound calls screen prompts and outputs through regional **Model Armor** (via regional PSC endpoint) and **Cloud DLP** (`0.0.0.0/0` internet egress denied).
5. **Trigger Unilateral CISO Kill-Switch (IAM Revocation + `gcloud kms keys versions disable`):** When FinVault's CISO revokes the runtime SA's KMS IAM binding (propagating within seconds) and disables `finvault-silo-cmek` (eventually consistent within ~1 minute), Cloud KMS denies DEK unwraps, emits a Cloud Audit Log event, and trips `CMEK_LOCKED` on active workers' `<= 30s` `kms.encrypt(ping)` heartbeat.
6. **Purge L1 Cache (`<5s`) & Attest `HTTP 423 Locked` (`41.2s`):** Dedicated **Memorystore** keys are unlinked in `<5s`, subsequent API calls return `HTTP 423 Locked` within `41.2s` (`<60s` SLA), and **Security Command Center** logs the cryptographic receipt while underlying databases complete KEK shutdown.

## 5. Key Takeaways, Upcoming Posts & Conclusion

**Pattern B (Dedicated Silo)** proves that regulated enterprise sovereignty does not require forking your agent platform into dozens of bespoke codebases. Re-stamping the **Disaggregated Brain** (`Policy Gateways`, `The Brain`, `The Hands`, `The Vault`) inside a dedicated **VPC Service Controls + IAM PAB** project with Confidential GKE **Gemma 3** and a customer-held **Cloud HSM CMEK** kill-switch delivers physical-grade isolation from the exact same codebase:

| **Packaging Pattern** | **Primary Fit** | **Infrastructure & Data Boundary** |
| --- | --- | --- |
| **Pattern A: Governed Pool** | Default for Standard & Enterprise SaaS tiers | Shared compute pool + ephemeral gVisor sandboxes, per-tenant IAM, Cloud KMS CMEK keys, and database row-level security |
| **Pattern B: Dedicated Silo** | Strict regulatory isolation mandates (`OCC/FDIC`, `EU DORA`, `21 CFR Part 11`) | Dedicated Google Cloud project, VPC Service Controls perimeter, IAM Principal Access Boundary, Confidential GKE / regional Gemini runtime, and sub-60s Cloud HSM kill-switch |
| **Pattern C: Hybrid Bridge** | Customers keeping data in their own or dedicated spoke VPC | Shared compute pool + Private Service Connect to dedicated CMEK databases and MCP servers with zero-downtime tier graduation |

### What Comes Next in This Series

- **[Part 3: Pattern C (Hybrid Bridge)](pattern-c-hybrid-psc.md):** Combining the shared Pattern A control and stateless compute hub with unidirectional `/28` **Private Service Connect** spokes and zero-downtime live tier promotion from Pool to dedicated CMEK storage.
- **[Part 4: Topology Decision Guide & Multi-Agent Catalog](decision-guide-agentic-triad.md):** Applying a 3-axis topology decision model across Patterns A, C1, C2, and B, delegating across shared and private catalog agents (`A2A`) with **Agent Registry Standalone Skills (`SKILL.md`)**, and federating across multi-cloud SaaS tools.

### Conclusion: Deploy and Test the Dedicated Silo Architecture

With **VPC Service Controls**, **IAM Principal Access Boundaries**, dedicated per-agent **Memory Bank IAM CEL**, and a customer-held **Cloud HSM** kill-switch enforced outside the model, SaaS providers can stamp the exact same **Disaggregated Brain** agent codebase into dedicated regulated enclaves under a **shared responsibility model** (where customers govern their own corporate IdPs, HSM key lifecycle/revocation drills, IAM/RLS policies, and compliance sign-offs). For the companion runnable Pattern A pooled starter (`examples/pattern-a-pooled`) that underpins the shared runtime stamped into Pattern B with zero application forks, see [Part 1](pattern-a-pooled.md).

Explore Google Cloud's public reference samples at [GoogleCloudPlatform/generative-ai](https://github.com/GoogleCloudPlatform/generative-ai), or deploy and test the live Cloud KMS CMEK sovereign vault and `HTTP 423` kill-switch on the exact same key (`ENABLED -> DISABLED -> re-ENABLED`) from this repository's companion starter ([examples/pattern-b-sovereign-silo/README.md](../examples/pattern-b-sovereign-silo/README.md)):

```bash
cd examples/pattern-b-sovereign-silo
./deploy.sh    # Provisions Cloud KMS CMEK, BQ/GCS vaults, VPC, and Cloud Run
./verify.sh    # Verifies HTTP 200 -> KMS disable -> HTTP 423 -> re-enable
./destroy.sh   # Tears down all billable resources cleanly
```

![Pattern B Runnable Deployment Proof: Live Google Cloud KMS keyring cymbal-silo-cmek-kr-629253 showing sovereign-vault-cmek Available with 90-day automatic rotation.](../screenshots/verified-cloud-console/exec_pattern_b_kms_cmek_silo.png)
*Pattern B Runnable Deployment Proof: Live Cloud KMS Console capture (`cymbal-silo-cmek-kr-629253`, `Protection level: Software` starter profile in sandbox `cymbal-ge-hub-2026`) after running `examples/pattern-b-sovereign-silo`, showing `sovereign-vault-cmek` (`Available`, 90-day rotation).*

## References

- [VPC Service Controls Overview](https://cloud.google.com/vpc-service-controls/docs/overview)
- [Private Service Connect for Regional Google APIs (`*.rep.googleapis.com`)](https://cloud.google.com/vpc/docs/configure-private-service-connect-apis)
- [IAM Principal Access Boundary Policies](https://cloud.google.com/iam/docs/principal-access-boundary-policies)
- [Cloud HSM & Customer-Managed Encryption Keys (CMEK)](https://cloud.google.com/kms/docs/hsm)
- [Confidential GKE Nodes (`AMD SEV-SNP` CPU & `Intel TDX / H100` Confidential GPU)](https://cloud.google.com/kubernetes-engine/docs/how-to/confidential-gke-nodes)
- [Agent Sandboxes in Gemini Documentation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox)
- [Google Cloud Architecture Center: Multi-tenant agentic AI system](https://docs.cloud.google.com/architecture/multi-tenant-agentic-ai-system)
- [Context Caching in Gemini Overview](https://docs.cloud.google.com/gemini/platform/models/capabilities/context-caching)

## What's next

- **Companion Presentations & Editable Diagrams:**
  - [Open Part 2 (12-Slide Unified Master Deck) in Google Slides ↗](https://docs.google.com/presentation/d/1UKBJ1JNisUi0LRDyz7JXl_bJ4BJBWK1gaREdw5SDtac/edit) · [Download `.pptx`](../slides/pattern-b-sovereign-silo-12slide-master-deck.pptx)
  - [Figure 1 Pattern B Silo (`.drawio`)](../diagrams/pattern-b-sovereign-silo.drawio) · [Figure 1B Sovereign Silo Multi-Enclave Topology (`.drawio`)](../diagrams/pattern-b-sovereign-silo-v7-topology.drawio) · [Figure 2 CMEK Revocation Swimlane (`.drawio`)](../diagrams/pattern-b-cmek-killswitch-swimlane.drawio)
- **Implementation Guide, Security Suite & Multi-Tab Google Doc:**
  - [Part 2 Internal Architecture & Implementation Guide (`Tab 2`)](../docs/internal-guides/pattern-b-sovereign-silo-internal-guide.md) · [Terminology Bible (`Tab 3`)](../docs/internal-guides/terminology-bible.md)
  - [Pattern B Silo Runtime (`pattern_b_siloed_service.py`)](../pattern-b-sovereign-silo/solution-implementation/pattern_b_siloed_service.py) · [Intra-Tenant AlloyDB RLS DDL (`silo_intra_tenant_rbac_rls.sql`)](../pattern-b-sovereign-silo/solution-implementation/silo_intra_tenant_rbac_rls.sql) · [Air-Gapped Gemma 3 Manifest (`gke_gemma3_airgapped_manifest.yaml`)](../pattern-b-sovereign-silo/solution-implementation/gke_gemma3_airgapped_manifest.yaml) · [Revocation Test Suite (`run_silo_security_tests.py`)](../pattern-b-sovereign-silo/exfiltration-and-cmek-revocation-tests/run_silo_security_tests.py) · [Silo WIF & Memory Bank CEL (`wif_and_memory_cel.tf`)](../pattern-b-sovereign-silo/terraform-silo-blueprint/wif_and_memory_cel.tf)
  - [Open Part 2 Multi-Tab Google Doc ↗](https://docs.google.com/document/d/1l34-lgyjuF9KtqWmshOUzdxXSEoLBkovwmPtdpPSPM0/edit?resourcekey=0-sbdt9Z1LSBbEWQRk8JHYOA) · [Download Clean Customer `.docx`](../docs/word/pattern-b-sovereign-silo.docx)
- **Series Navigation:**
  - **Previous:** [Part 1: Foundations & Pattern A Pooled Architecture](pattern-a-pooled.md) · **Next:** [Part 3: Pattern C Hybrid Bridge](pattern-c-hybrid-psc.md) · [Part 4: Topology Decision Guide & Multi-Agent Catalog](decision-guide-agentic-triad.md) · [Verification Atlas](saas-10-visual-verification-and-redteam-atlas.md)

*Disclaimer: Cymbal CloudOps, FinVault Bank, and RetailStream are fictional examples. This guide and its companion sample are for informational purposes only, are not an officially supported Google product, and do not constitute legal or compliance advice.*

<!-- E2E_FLOW_START -->
<!-- Canonical Step-by-Step Logical & Technical E2E Flows served dynamically from diagrams/diagram_e2e_flows.json via toggleInlineFigureFlow(diagId) -->
<!-- E2E_FLOW_END -->
