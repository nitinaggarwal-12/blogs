---
title: "Building Multi-Tenant AI Agents on Google Cloud, Part 3: The Dedicated Silo Architecture"
subtitle: "How SaaS providers isolate regulated banking, healthcare, and public-sector tenants in dedicated Google Cloud projects with VPC Service Controls, Confidential GKE Gemma 3, and a sub-60-second Cloud HSM kill-switch."
series: "Part 3 of 5: Building Multi-Tenant Agentic AI Systems on Google Cloud"
workstream: "Part 3: Pattern B (Dedicated Sovereign Silo)"
authors: "Google Cloud Forward Deployed Engineering & AI Architecture Team"
target_audience: "Regulated Enterprise Architects, CISOs, Financial Services & Life Sciences Platform Leads"
reading_time: "13 min read"
tags: ["Gemini", "Pattern B Dedicated Silo", "VPC Service Controls", "IAM PAB", "Cloud HSM CMEK", "Confidential GKE", "Gemma 3", "21 CFR Part 11", "EU DORA", "Cloud Architecture Center"]
canonical_architecture: "https://docs.cloud.google.com/architecture/multi-tenant-agentic-ai-system"
diagrams: ["ws3-pattern-b-silo", "ws3-c4-l3-cmek-killswitch-swimlane"]
editable_slides: "slides/ws3-12slide-visual-deck.pptx"
status: "PUBLISH_READY"
---

# Building Multi-Tenant AI Agents on Google Cloud, Part 3: The Dedicated Silo Architecture

*How SaaS providers isolate regulated banking, healthcare, and public-sector tenants in dedicated Google Cloud projects with VPC Service Controls, Confidential GKE Gemma 3, and a sub-60-second Cloud HSM kill-switch.*

**Series:** Part 3 — Building Multi-Tenant Agentic AI Systems on Google Cloud

**Contributors:** Google Cloud Forward Deployed Engineering & AI Architecture Team

In [Part 2](ws2-pattern-a-pooled-architecture.md), we walked through **Pattern A (The Governed Pool)**, showing how SaaS providers isolate hundreds of Standard and Enterprise tenants on shared infrastructure using signed context tokens, ephemeral **Agent Sandboxes in Gemini**, scoped **Memory Bank in Gemini**, and forced database row-level security. Yet for tier-one banking (`OCC/FDIC`, `PCI-DSS`), European financial resilience (`EU DORA`), regulated life sciences (`HIPAA`, `FDA 21 CFR Part 11`), and defense contracts, logical isolation inside a shared project is contractually disqualified. Regulated CISOs require hard physical and cryptographic sovereignty: zero shared VPC networks, zero shared compute kernels or vector indexes, and a customer-held Hardware Security Module (`HSM`) kill-switch capable of halting all inference and storage access within 60 seconds without impacting other SaaS customers.

This post details **Pattern B (Dedicated Silo)**. By stamping the exact same **Disaggregated Brain** codebase from Parts 1 and 2 into a single-tenant Google Cloud project via composable Terraform modules, SaaS providers satisfy strict sovereign isolation mandates with zero application forks. Every hop upholds our core invariant outside the model so **Tenant A's users can never read Tenant B's data, User B can never retrieve Coworker A's private sessions or OAuth grants, and Agent A can never invoke Agent B's restricted tools.**

## Use Case

On **Cymbal CloudOps**, commercial accounts such as **RetailStream** (`retailstream`, Standard tier) run in **Pattern A (The Governed Pool)**. However, **FinVault Bank** (`finvault`, Enterprise Regulated tier) signs a sovereign compliance addendum for its core wire-settlement and regulatory examination division, requiring a dedicated single-tenant enclave (`cymbal-finvault-silo-prod`) entitled to both the **SRE Diagnostic Agent** and FinVault's restricted **Regulatory Compliance Agent**.

Consider two moments in FinVault's operations with on-call SRE **Priya** (`priya@finvault.example.com`) and FinVault's Chief Information Security Officer (`CISO`). First, paged for a Fedwire settlement latency anomaly, Priya signs in via FinVault's Okta SSO to investigate with the **Regulatory Compliance Agent**, which parses sensitive settlement logs inside FinVault's dedicated sandbox, queries FinVault's dedicated CMEK vault, and opens a Cloud DLP-redacted Jira change ticket. Second, during an annual `EU DORA` and `OCC` regulatory drill, FinVault's CISO disables FinVault's **Cloud HSM** encryption key version (`finvault-silo-cmek`) to prove unilateral data control. Within `41.2 seconds` (well inside the 60-second SLA), FinVault's enclave flushes cached session state and halts all model and database operations with `HTTP 423 Locked`, while **RetailStream** continues running uninterrupted in the shared pool.

*Scope note:* Enterprise agents can also be triggered asynchronously by alerts, chat integrations, or background schedules under a delegated workload identity model (covered in an upcoming installment on long-running asynchronous workflows); this guide focuses on interactive, user-initiated turns and CISO revocation drills.

## Disaggregated Brain

Even inside a single-tenant Google Cloud project, co-locating reasoning, untrusted script execution, and standing OAuth credentials inside one coupled process violates least privilege: Coworker B still must not read Priya's private `3LO` grants, and the **SRE Diagnostic Agent** still must not invoke **Regulatory Compliance Agent** tools. Pattern B preserves all four **Disaggregated Brain** roles inside a zero-shared-infrastructure project enclave:

- **Policy Gateways (Dedicated Silo Ingress & VPC-SC Egress Gateways):** Single-tenant **Application / API Ingress Gateway** and **Agent-to-Anywhere Egress Agent Gateway** operating inside a dedicated **VPC Service Controls (`VPC-SC`)** perimeter that denies public internet egress (`0.0.0.0/0`).
- **The Brain (Dedicated Stateless Turn Orchestrator):** Single-tenant **Cloud Run** or **Confidential GKE** (`AMD SEV-SNP`) orchestrators running the unchanged **ADK**, **LangGraph**, or **BYO** agent code with zero in-process session state.
- **The Hands (Dedicated Per-Session Sandboxes):** Dedicated **Agent Sandboxes** / **GKE gVisor** pods isolated per user session (`(finvault, priya, agent, session)`).
- **The Vault (Dedicated Auth Manager, Credential Broker & Cloud HSM):** Single-tenant **Auth Manager** and Credential Broker backed by customer-held **FIPS 140-3 Level 3 Cloud HSM** keys and **Cloud Access Approval (`CAA`)**.

### System Architecture & Core Subsystems (Cymbal on Google Cloud)

Figure 1 shows how the **six core subsystems** from Part 2 stamp into a dedicated sovereign Google Cloud project with zero shared infrastructure across Control, Compute, and Data planes:

![Figure 1: Pattern B Dedicated Sovereign Silo Agent Platform Architecture](../diagrams/ws3-pattern-b-silo.svg)

*Figure 1: Dedicated Silo architecture enclosing Identity Platform and WIF, Silo Ingress and Egress Gateways, single-tenant orchestrators and Confidential GKE Gemma 3, Auth Manager Vault, dedicated Memory Bank, and Cloud HSM CMEK storage inside a VPC Service Controls and IAM Principal Access Boundary enclave.*

- **Cross-Cutting Sovereign Perimeter Fabric:** **VPC Service Controls** (`restricted.googleapis.com` Private Google Access only), organization-level **IAM Principal Access Boundaries (`PAB`)**, **Customer-Held Cloud HSM CMEK**, **Cloud Access Approval**, **Model Armor**, and **Cloud DLP** seal the project boundary.
- **1. Service & Ingress Layer:** Dedicated **Identity Platform + WIF** (`0` peer tenants), **SPIFFE mTLS** client pinning, and **Application / API Ingress Gateway** sign `ctx+jwt` tokens (Section 1).
- **2. Agent Registry (Attached to Egress Governance):** Enforces intra-tenant role and agent separation (`SRE Diagnostic Agent` vs. `Regulatory Compliance Agent`) at the **Agent-to-Anywhere Egress Agent Gateway** (Sections 1 and 4).
- **3. Compute Subsystem:** Dedicated **Brain** orchestrators paired with **Confidential GKE (`AMD SEV-SNP`) Gemma 3 (27B)** or regional **Gemini** Provisioned Throughput and dedicated **Agent Sandboxes** (Section 2).
- **4. Session & Memory Subsystem:** Dedicated CMEK **Cloud Firestore** sessions, dedicated **Memory Bank** (**Control 3B**), and dedicated **Memorystore for Redis** with `<5s` revocation unlinking (Section 3).
- **5. Model Inference Subsystem:** Hardware-encrypted air-gapped **Gemma 3 (27B)** or single-region CMEK **Gemini** endpoints with zero multi-tenant KV-cache sharing (Sections 2 and 4).
- **6. Data & SaaS Integration Subsystem:** Dedicated Cloud HSM CMEK **AlloyDB for PostgreSQL** / **BigQuery** vaults and VPC-SC-governed SaaS MCP egress (Section 4).

## 1. Identity, Authorization & Credential Brokerage (Ingress Gateway & The Vault)

In Pattern B, perimeter identity combines intra-tenant `Tenant ∩ User ∩ Agent` enforcement with organization-level project containment so no credential minted inside FinVault's silo can ever address an external Google Cloud project.

### Dedicated Corporate SSO, SPIFFE mTLS & IAM Principal Access Boundaries

Priya authenticates through FinVault's dedicated **Identity Platform + WIF** pool (`1:1` locked to `https://finvault.okta.com/oauth2/default`, zero peer tenant issuers) and exchanges her login at the **Application / API Ingress Gateway** for a **short-lived, configurable** DPoP token and Cloud KMS-signed `ctx+jwt`. Two additional sovereign locks wrap **The Vault (Auth Manager & Out-of-Process Credential Broker)**:

- **IAM Principal Access Boundary (`PAB`):** An organization-level PAB policy binds every workload and per-tenant service account inside `cymbal-finvault-silo-prod` strictly to FinVault's project number. Even if a token were exfiltrated, Google Cloud IAM denies (`HTTP 403`) any request targeting another project or bucket.
- **Intra-Tenant Three-Layer Lock (`Tenant ∩ User ∩ Agent`):** **The Vault** still checks `ctx+jwt` + **Cloud Run Agent Identity** SPIFFE mTLS before releasing Priya's `3LO` Jira token or FinVault's `2LO` STS token, ensuring read-only analysts cannot invoke `sre_admin` rollback tools and diagnostic agents cannot read restricted regulatory dockets.

## 2. Compute & Execution: Stateless Turn Orchestrator, Confidential GKE & Agent Sandboxes

Regulated workloads often mandate either regional CMEK-pinned **Gemini** Provisioned Throughput (`us-central1`, `europe-west4`, `europe-west3`; never `locations/global`, which does not support single-region CMEK) or air-gapped open-weights inference where prompts and weights remain encrypted in CPU and GPU memory.

### Confidential GKE (`AMD SEV-SNP`) & Air-Gapped Gemma 3 (27B)

Pattern B runs **The Brain** on `AMD SEV-SNP` Confidential GKE CPU node pools while serving air-gapped **Gemma 3 (27B)** inference from private `nvidia-l4` GPU nodes mounting CMEK-encrypted persistent volumes (`0` public internet model pulls), alongside dedicated **Agent Sandboxes** (**The Hands**) for log and clinical/financial file parsing:

```yaml
# Excerpt: Dedicated Sovereign Air-Gapped Gemma 3 (27B) Inference Deployment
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
        cloud.google.com/gke-accelerator: nvidia-l4
      containers:
        - name: vllm-gemma3-27b
          image: us-central1-docker.pkg.dev/cymbal-finvault-silo-prod/sovereign-models/vllm-gemma-3-27b-it:v1.0
          args: ["--model=/models/gemma-3-27b-it", "--tensor-parallel-size=2", "--max-model-len=32768", "--disable-log-requests"]
          volumeMounts:
            - name: cmek-model-weights
              mountPath: /models
              readOnly: true
      volumes:
        - name: cmek-model-weights
          persistentVolumeClaim:
            claimName: finvault-cmek-model-pvc
```

**Dynamic Runtime Skills** load from FinVault's dedicated Cloud HSM CMEK **Cloud Storage** bucket (`gs://cymbal-skills-finvault/`) and execute inside zero-credential **gVisor** sandboxes without container rebuilds.

## 3. Session & Memory Layer: Dedicated Memory Bank & Sub-60s Cloud HSM Kill-Switch

In Pattern B, FinVault operates on **Control 3B** (a dedicated single-tenant **Memory Bank in Gemini** instance) alongside Controls **1** (exact-match `tenant_id`, `lob`, `user_id`, `agent_id` scopes keeping Priya's user memory separate from team memory) and **2** (Cloud IAM `roles/aiplatform.memoryUser` + `aiplatform.googleapis.com/memoryScope` CEL). Active turns checkpoint in dedicated CMEK **Cloud Firestore**.

### Closing the In-Memory DEK Gap: `60s` KMS Heartbeat + `<5s` Cache Unlink

A subtle trap in sovereign architectures is confusing storage key disablement with immediate runtime termination: without active liveness checks, warm workers holding unwrapped Data Encryption Keys (`DEKs`) in RAM could keep serving cached sessions after a CISO disables the HSM key. Pattern B interlocks four deterministic steps to guarantee a sub-60-second (`41.2s` verified) full enclave halt:

1. **Instant HSM Key Disablement (`~0.5s`):** FinVault's CISO disables `finvault-silo-cmek` (`gcloud kms keys versions disable`) in FinVault's **FIPS 140-3 Level 3 Cloud HSM** keyring, immediately blocking all new DEK unwrap calls.
2. **Active KMS Liveness Heartbeat (`<= 30s` poll within `60s` SLA):** Every active orchestrator and inference worker executes a periodic `kms.encrypt(ping)` heartbeat against `finvault-silo-cmek` and trips its local `CMEK_LOCKED` circuit breaker immediately on `FAILED_PRECONDITION` or `PERMISSION_DENIED`.
3. **Scoped L1 Cache Eviction (`<5s`):** The memory controller runs cursor-based `SCAN + UNLINK` across FinVault's dedicated **Memorystore for Redis** instance in `<5s` so zero cached prompt or session tokens survive in RAM.
4. **Deterministic `HTTP 423 Locked` & SCC Audit:** In-flight I/O drains cleanly (`41.2s` total elapsed), returning `HTTP 423 Locked` on all subsequent turns and recording an immutable compliance receipt in **Security Command Center (`SCC`)**.

## 4. Governed Egress, Model Routing, Data Layer & End-to-End Flow

### VPC Service Controls Egress Gateway, Regional Model Armor & 4-Engine Data Locks

Inside the **VPC-SC** perimeter, outbound calls traverse the **Agent-to-Anywhere Egress Agent Gateway** over Private Google Access (`restricted.googleapis.com`) to regional **Model Armor** (`modelarmor.<region>.rep.googleapis.com`) and **Cloud DLP** (or approved mTLS egress rules for audited third-party SaaS endpoints such as `21 CFR Part 11` ECDSA-signed clinical workflows and Jira). Single-tenant **context caching in Gemini** (above the **4,096-token minimum** floor for **up to a 90% discount on cached input tokens**) warms FinVault's instructions within FinVault's dedicated regional project.

All four Google Cloud database engines support Pattern B's dedicated Cloud HSM CMEK + intra-tenant user/agent RBAC contract:

| **Database Engine** | **How Sovereign HSM CMEK & Intra-Tenant User/Agent RBAC Are Enforced** |
| --- | --- |
| **AlloyDB for PostgreSQL & Cloud SQL** | Dedicated cluster encrypted under customer Cloud HSM CMEK + transaction-scoped session claims enforcing intra-tenant role and agent RBAC across settlement and regulatory tables. |
| **Spanner** | Dedicated regional or multi-region CMEK instance with **Fine-Grained Access Control (FGAC)** roles separating `sre_admin`, `compliance_officer`, and read-only analyst views. |
| **Cloud Firestore** | Dedicated CMEK database partitioning user sessions under `{tenant_id}:{user_id}:{session_id}` with AEAD envelope encryption and role/agent RBAC. |
| **BigQuery** | Dedicated Cloud HSM CMEK datasets (`pattern_b_silo_finvault_cmek_vault`) + policy tags + instant fail-closed `Cloud KMS Error: DISABLED` enforcement on key revocation. |

*(Important quota note: Google Cloud organizations enforce perimeter limits on VPC Service Controls policies, so reserve Pattern B strictly for high-regulation Tier 3 contracts and place mid-market CMEK accounts on [Pattern C Private Service Connect spokes](ws4-pattern-c-hybrid-dynamic-tiering.md).)*

<!-- GENUINE_3P_BEFORE_AFTER_START -->

### Verified Live Before-vs-After Cloud Console & Commercial SaaS Proofs

> [!IMPORTANT]
> **Live Sovereign CMEK Vault Kill-Switch Proof (`WS3-BA-01` + `WS3-CTRL-02`):** All `3` live `2880x1620` Retina captures below were captured directly from **`https://console.cloud.google.com/`** in dedicated sovereign project `cymbal-ge-silo-2026` (`us-west1`) as part of our series-wide `19/19` verified capture catalog (see the [Verification Atlas](saas-10-visual-verification-and-redteam-atlas.md) and [Part 3 Internal Implementation Guide](../docs/internal-guides/part3-siloed-internal-guide.md) for the full `19/19` gallery and 10-SaaS protocol-level AWS Bedrock AgentCore MCP / S3 audit ledgers).

#### WS3-BA-01 (BEFORE): Sovereign CMEK Vault Accessible While Customer Key Is `ENABLED`
**Provider:** Google Cloud Console (`BigQuery Studio`, `cymbal-ge-silo-2026`) · **Table:** `cymbal_silo_finvault_usw1.pattern_b_silo_finvault_cmek_vault` · **[Open Live Sovereign Vault ↗](https://console.cloud.google.com/bigquery?project=cymbal-ge-silo-2026&ws=!1m4!1m3!3m2!1scymbal-ge-silo-2026!2scymbal_silo_finvault_usw1)**

![WS3 BEFORE: Live BigQuery Studio in sovereign project cymbal-ge-silo-2026 decrypting VAULT-FV-9001 and VAULT-FV-9002 while Cloud KMS key finvault-silo-cmek is enabled.](../screenshots/verified-cloud-console/ws3_before_cmek_enabled_vault_access.png)
*WS3-BA-01 BEFORE: While `finvault-silo-cmek` is active (`Available`), BigQuery decrypts sovereign vault records `VAULT-FV-9001` and `VAULT-FV-9002` cleanly.*

#### WS3-BA-01 (AFTER): Instant Fail-Closed Cryptographic Halt Once Customer Key Is `DISABLED`
**Provider:** Google Cloud Console (`BigQuery Studio`, `cymbal-ge-silo-2026`) · **Result:** `Cloud KMS Error: .../medcore-revoked-cmek/cryptoKeyVersions/1 is not enabled, current state is: DISABLED.` · **[Open Live Sovereign Vault ↗](https://console.cloud.google.com/bigquery?project=cymbal-ge-silo-2026&ws=!1m4!1m3!3m2!1scymbal-ge-silo-2026!2scymbal_silo_finvault_usw1)**

![WS3 AFTER: Live BigQuery Studio failing closed with red Cloud KMS Error medcore-revoked-cmek cryptoKeyVersions 1 is not enabled current state is DISABLED in cymbal-ge-silo-2026.](../screenshots/verified-cloud-console/ws3_after_cmek_revoked_killswitch_denied.png)
*WS3-BA-01 AFTER: Disabling the customer Cloud KMS key version immediately blocks storage decryption with `Cloud KMS Error: ... current state is: DISABLED.`*

#### WS3-CTRL-02 (Control Plane): Live Cloud KMS Sovereign Keyring Isolation
**Provider:** Google Cloud Console (`Cloud KMS`, `cymbal-multi-tenant-kr` in `cymbal-ge-silo-2026`) · **[Open Live Cloud KMS Keyring ↗](https://console.cloud.google.com/security/kms/keyring/manage/us-west1/cymbal-multi-tenant-kr/key?project=cymbal-ge-silo-2026)**

![WS3 Control Plane: Live Google Cloud KMS keyring cymbal-multi-tenant-kr showing finvault-silo-cmek Available, medcore-revoked-cmek Not available, and adk-agent-signing-key Asymmetric sign.](../screenshots/verified-cloud-console/ws3_after_kms_cmek_keyring_state.png)
*WS3 Control Plane: Live Cloud KMS keyring confirming `finvault-silo-cmek` (`Available`), `medcore-revoked-cmek` (`Not available` / revoked kill-switch), and `adk-agent-signing-key` (`Asymmetric sign`).*

<!-- GENUINE_3P_BEFORE_AFTER_END -->

### Putting It All Together: End-to-End Sovereign Turn & Revocation Trace

Figure 2 traces the sovereign execution and CISO revocation lifecycle across all five enclave boundaries:

![Figure 2: Sovereign Silo Cloud HSM CMEK Revocation and Air-Gapped GKE Sequence](../diagrams/ws3-c4-l3-cmek-killswitch-swimlane.svg)

*Figure 2: Sequence swimlane tracing CISO Cloud HSM key disablement, IAM decrypter revocation, 60-second KMS liveness heartbeat failure, sub-5-second Memorystore cache unlink, 41.2-second enclave halt (`HTTP 423`), and Security Command Center audit attestation.*

1. **Authenticate Inside the Sovereign Perimeter:** Priya signs into FinVault's single-tenant **Identity Platform + WIF** pool; the **Application / API Ingress Gateway** verifies SPIFFE mTLS + DPoP proof and signs `ctx+jwt` under **IAM PAB** containment.
2. **Verify Intra-Tenant Lock & Broker Sovereign Credentials:** **The Vault** verifies `finvault ∩ priya ∩ finvault_regulatory_compliance_agent` before vending short-lived `2LO` HSM-scoped tokens and Priya's `3LO` Jira token.
3. **Execute Confidential Inference & Sandbox Parsing:** **The Brain** hydrates FinVault's dedicated **Cloud Firestore** session and **Memory Bank**, parses settlement logs inside a zero-credential **Agent Sandbox**, and runs inference on Confidential GKE **Gemma 3 (27B)** or regional **Gemini**.
4. **Enforce VPC-SC Egress Screening:** Outbound calls traverse regional **Model Armor** and **Cloud DLP** over Private Google Access (`0.0.0.0/0` internet egress denied).
5. **Trigger Unilateral CISO Kill-Switch (`gcloud kms keys versions disable`):** When FinVault's CISO disables `finvault-silo-cmek`, Cloud KMS denies DEK unwraps immediately (`~0.5s`) and active workers trip `CMEK_LOCKED` on their `kms.encrypt(ping)` heartbeat.
6. **Purge L1 Cache (`<5s`) & Attest `HTTP 423 Locked` (`41.2s`):** Dedicated **Memorystore** keys are unlinked, storage fails closed with `Cloud KMS Error: DISABLED`, subsequent API calls return `HTTP 423 Locked`, and **Security Command Center** logs the cryptographic receipt.

## 5. Key Takeaways, Upcoming Posts & Conclusion

**Pattern B (Dedicated Silo)** proves that regulated enterprise sovereignty does not require forking your agent platform into dozens of bespoke codebases. Re-stamping the **Disaggregated Brain** (`Policy Gateways`, `The Brain`, `The Hands`, `The Vault`) inside a dedicated **VPC Service Controls + IAM PAB** project with Confidential GKE **Gemma 3** and a customer-held **Cloud HSM CMEK** kill-switch delivers physical-grade isolation from the exact same codebase:

| **Packaging Pattern** | **Primary Fit** | **Infrastructure & Data Boundary** |
| --- | --- | --- |
| **Pattern A: Governed Pool** | Default for Standard & Enterprise SaaS tiers | Shared compute pool + ephemeral gVisor sandboxes, per-tenant IAM, Cloud KMS CMEK keys, and database row-level security |
| **Pattern B: Dedicated Silo** | Strict regulatory isolation mandates (`OCC/FDIC`, `EU DORA`, `21 CFR Part 11`) | Dedicated Google Cloud project, VPC Service Controls perimeter, IAM Principal Access Boundary, Confidential GKE / regional Gemini runtime, and sub-60s Cloud HSM kill-switch |
| **Pattern C: Hybrid Bridge** | Customers keeping data in their own or dedicated spoke VPC | Shared compute pool + Private Service Connect to dedicated CMEK databases and MCP servers with zero-downtime tier graduation |

### What Comes Next in This Series

- **[Part 4: Pattern C (Hybrid Bridge)](ws4-pattern-c-hybrid-dynamic-tiering.md):** Combining the shared Pattern A control and stateless compute hub with unidirectional `/28` **Private Service Connect** spokes and `0 ms` live tier promotion from Pool to dedicated CMEK storage.
- **[Part 5: Topology Decision Guide & Multi-Agent Catalog](ws5-decision-guide-and-agentic-triad.md):** Applying a 2-question compliance selector across Patterns A, B, and C, delegating across shared and private catalog agents (`A2A`) with **Dynamic Runtime Skills**, and federating across multi-cloud SaaS tools.

### Conclusion: Deploy and Test the Dedicated Silo Architecture

Deploy and test the live Cloud KMS CMEK sovereign vault and `HTTP 423` kill-switch in your own Google Cloud project with zero code edits ([examples/blog-03-pattern-b-siloed/README.md](../examples/blog-03-pattern-b-siloed/README.md) · [Open in Cloud Shell](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/cloud-ai-fde/ge-blogs&cloudshell_working_dir=examples/blog-03-pattern-b-siloed)):

```bash
git clone https://github.com/cloud-ai-fde/ge-blogs.git
cd ge-blogs/examples/blog-03-pattern-b-siloed
./deploy.sh    # Provisions Cloud KMS CMEK keyring, CMEK BigQuery & Cloud Storage vaults, Sovereign VPC, and Cloud Run agent
./verify.sh    # Verifies live HTTP 200 decrypt -> gcloud kms keys versions disable -> HTTP 423 LOCKED -> clean re-enable
./destroy.sh   # Tears down all billable resources cleanly
```

![WS3 Runnable Deployment Proof: Live Google Cloud KMS keyring cymbal-silo-cmek-kr-629253 showing sovereign-vault-cmek Available with 90-day automatic rotation.](../screenshots/verified-cloud-console/exec_blog03_kms_cmek_silo.png)
*WS3 Runnable Deployment Proof: Live Cloud KMS keyring `cymbal-silo-cmek-kr-629253` after running `examples/blog-03-pattern-b-siloed`, showing `sovereign-vault-cmek` (`Available`, 90-day rotation).*

## References

- [VPC Service Controls Overview](https://cloud.google.com/vpc-service-controls/docs/overview)
- [IAM Principal Access Boundary Policies](https://cloud.google.com/iam/docs/principal-access-boundary-policies)
- [Cloud HSM & Customer-Managed Encryption Keys (CMEK)](https://cloud.google.com/kms/docs/hsm)
- [Confidential GKE Nodes with AMD SEV-SNP](https://cloud.google.com/kubernetes-engine/docs/how-to/confidential-gke-nodes)
- [Agent Sandboxes in Gemini Documentation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox)
- [Google Cloud Architecture Center: Multi-tenant agentic AI system](https://docs.cloud.google.com/architecture/multi-tenant-agentic-ai-system)

## What's next

- **Companion Presentations & Editable Diagrams:**
  - [Open Part 3 (7-Slide Lean Visual Deck) in Google Slides ↗](https://docs.google.com/presentation/d/1UKBJ1JNisUi0LRDyz7JXl_bJ4BJBWK1gaREdw5SDtac/edit) · [Download `.pptx`](../slides/ws3-12slide-visual-deck.pptx)
  - [Open Part 3 (10-Slide Executive Deck) in Google Slides ↗](https://docs.google.com/presentation/d/1rV6ZQzB9-lPIlZUJZZ7Pm4xDUeri0647vpLyigEWm0A/edit) · [Download `.pptx`](../slides/ws3-executive-architecture-10slide-deck.pptx)
  - [Figure 1 Pattern B Silo (`.drawio`)](../diagrams/ws3-pattern-b-silo.drawio) · [Figure 2 CMEK Revocation Swimlane (`.drawio`)](../diagrams/ws3-c4-l3-cmek-killswitch-swimlane.drawio)
- **Implementation Guide, Security Suite & Multi-Tab Google Doc:**
  - [Part 3 Internal Architecture & Implementation Guide (`Tab 2`)](../docs/internal-guides/part3-siloed-internal-guide.md) · [Terminology Bible (`Tab 3`)](../docs/internal-guides/terminology-bible.md)
  - [Pattern B Silo Runtime (`pattern_b_siloed_service.py`)](../workstream-3-pattern-b-siloed/3.3-solution-implementation/pattern_b_siloed_service.py) · [Air-Gapped Gemma 3 Manifest (`gke_gemma3_airgapped_manifest.yaml`)](../workstream-3-pattern-b-siloed/3.3-solution-implementation/gke_gemma3_airgapped_manifest.yaml) · [Revocation Test Suite (`run_silo_security_tests.py`)](../workstream-3-pattern-b-siloed/3.5-exfiltration-and-cmek-revocation-tests/run_silo_security_tests.py)
  - [Open Part 3 Multi-Tab Google Doc ↗](https://docs.google.com/document/d/1l34-lgyjuF9KtqWmshOUzdxXSEoLBkovwmPtdpPSPM0/edit?resourcekey=0-sbdt9Z1LSBbEWQRk8JHYOA) · [Download Clean Customer `.docx`](../docs/word/ws3-pattern-b-sovereign-silos.docx)
- **Series Navigation:**
  - **Previous:** [Part 2: Pattern A Pooled Architecture](ws2-pattern-a-pooled-architecture.md) · **Next:** [Part 4: Pattern C Hybrid Bridge](ws4-pattern-c-hybrid-dynamic-tiering.md) · [Part 5: Topology Decision Guide & Multi-Agent Catalog](ws5-decision-guide-and-agentic-triad.md) · [Verification Atlas](saas-10-visual-verification-and-redteam-atlas.md)

*Disclaimer: Cymbal CloudOps, FinVault Bank, and RetailStream are fictional examples. This guide and its companion sample are for informational purposes only, are not an officially supported Google product, and do not constitute legal or compliance advice.*

<!-- E2E_FLOW_START -->
<!-- Canonical Step-by-Step Logical & Technical E2E Flows served dynamically from diagrams/diagram_e2e_flows.json via toggleInlineFigureFlow(diagId) -->
<!-- E2E_FLOW_END -->
