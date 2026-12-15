# Google for Developers Blog Submission — Part 2 of 4: Pattern B Dedicated Sovereign Silos

*Template alignment: `go/devblog-template` (`go/gds-social-request-template`) · Submit via `go/gfd-form` or `go/gds-request` >= 10 business days before target publish date (includes 5-business-day 6-language localization freeze).*

## Section 1: Approvals

- Engineering / PM: Pending LGTM (set >= 2 business days review deadline)
- Marketing: Pending LGTM (Cloud AI DevRel / PMM Editor)
- Legal: Pending LGTM (go/whichlawyer or go/cloudlegalbypass via Cloud North Star)
- PR: Pending LGTM (Cloud PA Comms via go/dev-pr-review)

## Section 2: Metadata and Assets

- Publish Date: TBD (Target Q1 / staggered 1–2 weeks after Part 1 of 4)
- Title: Build sovereign single-tenant AI agent silos on Google Cloud
- Authors: Nitin Aggarwal, Cloud AI Architect (max 2 authors)
- Product Stack: Cloud, AI
- Developer Focus: Solve
- Content Type: How-To
- Permalink: https://developers.googleblog.com/en/build-sovereign-single-tenant-ai-agent-silos-on-google-cloud/
- Word Count: 1353
- Summary: Regulated banking, healthcare, and public-sector contracts often require physical project isolation and a unilateral customer key kill-switch. Part 2 of 4 shows how to stamp the unchanged Disaggregated Brain into dedicated Google Cloud projects with VPC Service Controls, IAM Principal Access Boundaries, Confidential GKE, and a sub-60-second Cloud HSM kill-switch.
- Meta Description: Stamp single-tenant AI agent silos on Google Cloud using VPC Service Controls, IAM PAB, Confidential GKE, and a sub-60s Cloud HSM kill-switch. Part 2 of 4.
- Companion Public Code: https://github.com/GoogleCloudPlatform/generative-ai
- Drive Assets Folder: https://drive.google.com/drive/folders/11Np1ARHVEcStmsU0dSqclkTo88bgTyvS
- Required Drive Sharing Before Intake: Share this Google Doc and the Drive Assets Folder above with `googlefordevelopers-all@google.com` and `gds-dml@google.com`.
- Media Checklist: Hero Banner `hero-banner-1600x900.png` (1600x900), Meta/Social Share Card `social-card-1200x630.png` (1200x630), 3 inline 1600x900 PNGs (zero raw SVGs, zero GIFs, zero Markdown tables), captioned demo clip `pattern-b-sovereign-silo-demo.mp4` (<32 MB, 1280x720) + `pattern-b-sovereign-silo-demo.srt`.

## Section 3: Blog Post Body

# Build sovereign single-tenant AI agent silos on Google Cloud

*Part 2 of 4 in the Multi-Tenant AI Agents on Google Cloud series.*

![Dedicated sovereign AI agent silo hero with VPC Service Controls, IAM PAB, Confidential GKE, and Cloud HSM CMEK](assets/hero-banner-1600x900.png)

In Part 1 of this series, we built **Pattern A (The Governed Pool)** to serve hundreds or thousands of commercial B2B SaaS tenants inside one shared Google Cloud project while enforcing isolation outside the model. Yet regulated banking, healthcare, life sciences, and public-sector contracts often disqualify shared infrastructure outright, requiring zero shared Virtual Private Cloud networks, zero shared compute hosts or vector indexes, hardware-encrypted memory, and a customer-held Hardware Security Module (HSM) key that halts agent inference in under 60 seconds without affecting peer customers.

In this guide, we build **Pattern B (Dedicated Sovereign Silos)**. Instead of maintaining forked agent codebases for regulated accounts, you stamp the same Disaggregated Brain from Part 1 into a dedicated Google Cloud project per tenant via Terraform. We cover network sealing with [VPC Service Controls](https://cloud.google.com/vpc-service-controls/docs/overview) and [IAM Principal Access Boundary policies](https://cloud.google.com/iam/docs/principal-access-boundary-policies), Confidential Google Kubernetes Engine (GKE) compute, closing asynchronous storage key-cache windows in under 60 seconds, and when to choose hybrid spokes instead. Explore companion tooling in the [Agent Development Kit (ADK) documentation](https://google.github.io/adk-docs/) and the [Google Cloud generative AI repository](https://github.com/GoogleCloudPlatform/generative-ai).

## When logical pooling hits contractual limits

Four compliance mandates move an account into a dedicated single-tenant enclave:

- **Physical network boundaries:** Dedicated Google Cloud project wrapped in a VPC Service Controls perimeter with a firewall denying `0.0.0.0/0` egress.
- **Credential containment:** Organization-level IAM assurance that an exfiltrated token cannot reach any peer project.
- **Hardware-encrypted memory:** Confidential Computing attestation across orchestrator CPU RAM and, for open-weights serving, GPU VRAM.
- **Unilateral kill-switch:** Customer-held Cloud HSM key revocation that halts active inference within 60 seconds while peer customers remain online.

## Multi-enclave sovereign topology

Pattern B stamps every subsystem of the Disaggregated Brain into an isolated project so compute, sessions, memory, credentials, and datastores never mix across tenants.

![Pattern B sovereign silo topology with optional thin dispatcher or zero-shared mode across VPC-SC projects](assets/pattern-b-sovereign-silo-topology-1600x900.png)

Requests enter over mutual TLS (mTLS) and verify corporate logins against the customer's identity provider (Okta, Microsoft Entra ID, or Ping) via **Customer BYO IdP Federation** invoked as a sidecar by API Ingress. An optional thin stateless global SaaS dispatcher routes mTLS requests over Private Service Connect into each tenant's dedicated VPC Service Controls project. For contracts forbidding any shared edge router, **Zero-Shared Sovereignty Mode** bypasses the global dispatcher completely and deploys the regional External Application Load Balancer, Certificate Manager TrustConfig, and BYO IdP verifier inside each customer project.

Inside the enclave, the dedicated Front End sits upstream of the **Silo API Ingress Gateway**. The stateless **Brain** runs on Confidential GKE CPU nodes, untrusted scripts execute in per-session **gVisor Agent Sandboxes**, and **The Vault** brokers short-lived two-legged Cloud STS workload identity tokens alongside user-consented three-legged OAuth grants. Every outbound call passes through a dedicated **Agent Gateway** enforcing Model Armor and Cloud Data Loss Prevention before reaching private Model Context Protocol (MCP) tools, a sovereign **AI Gateway** (Apigee or LiteLLM) routing to Model Garden, or CMEK-encrypted enterprise datastores.

## Seal the perimeter with VPC-SC and IAM Principal Access Boundaries

Two Google Cloud controls lock down the project perimeter before any agent runs. First, a VPC Service Controls perimeter encloses Google APIs inside the sovereign project while a VPC firewall denies `0.0.0.0/0` egress. Standard APIs traverse `restricted.googleapis.com` (`199.36.153.4/30`), while multi-label regional endpoints such as `modelarmor.<region>.rep.googleapis.com` and `aiplatform.<region>.rep.googleapis.com` route over a [regional Private Service Connect endpoint for Google APIs](https://cloud.google.com/vpc/docs/configure-private-service-connect-apis) paired with a VPC Service Controls ingress rule so TLS hostname verification succeeds.

Second, an organization-level **IAM Principal Access Boundary (PAB)** restricts every principal in the silo project to that project's resource hierarchy, returning HTTP 403 on any cross-project call even if a token leaks.

```hcl
# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

resource "google_kms_crypto_key" "tenant_data_cmek" {
  name            = "${var.tenant_slug}-silo-cmek"
  key_ring        = google_kms_key_ring.tenant_hsm_kr.id
  rotation_period = "7776000s" # 90-day rotation

  version_template {
    algorithm        = "GOOGLE_SYMMETRIC_ENCRYPTION"
    protection_level = "HSM"
  }
}

resource "google_iam_principal_access_boundary_policy" "silo_pab" {
  organization                        = var.organization_id
  location                            = "global"
  principal_access_boundary_policy_id = "${var.tenant_slug}-silo-pab"

  details {
    rules {
      description = "Restrict sovereign silo principals to their dedicated project."
      effect      = "ALLOW"
      resources   = ["//cloudresourcemanager.googleapis.com/projects/${var.tenant_project_number}"]
    }
  }
}
```

Keep the cluster control-plane encryption key (such as GKE etcd) separate from the tenant data-plane kill-switch key so a customer security drill locks agent turns and datastores cleanly without interrupting Kubernetes control-plane recovery.

## Run Confidential GKE compute and sovereign inference

Google Cloud separates Confidential Computing across CPU and GPU families, letting you pair encrypted orchestration with managed regional models or air-gapped open weights.

- **Hardware-encrypted Brain and gVisor Hands:** Run the stateless orchestrator on `n2d` [Confidential GKE Nodes](https://cloud.google.com/kubernetes-engine/docs/how-to/confidential-gke-nodes) with AMD SEV-SNP DRAM encryption. Dispatch untrusted scripts to per-session gVisor Agent Sandboxes with zero standing credentials, loading skills from a CMEK Cloud Storage bucket.
- **Air-gapped Gemma 3 on Confidential GPU:** Serve Gemma 3 (27B) from `ReadOnlyMany` CMEK volumes with zero internet pulls. On `a3-highgpu-1g` nodes, Intel Xeon TDX encrypts host RAM and an NVIDIA H100 80GB Confidential GPU encrypts weights and KV caches in VRAM. Teams skipping GPU memory encryption can use a four-GPU NVIDIA L4 pool (`g2-standard-48`).
- **Regional Gemini Provisioned Throughput:** For managed inference inside the perimeter, pin the AI Gateway to a single CMEK-supported region such as `us-central1`, `europe-west4`, or `europe-west3` instead of `locations/global`.

## Close the storage CMEK propagation gap in under 60 seconds

A common design gap is assuming that disabling a Cloud KMS key stops every managed storage engine instantaneously. Storage services cache unwrapped Key Encryption Keys (KEKs) asynchronously: AlloyDB for up to 5 minutes, Cloud SQL and Cloud Firestore up to 10 minutes, BigQuery cached metadata up to 1 hour after uncached reads fail, and Spanner up to 3 hours, while warm Memorystore RAM stays readable because CMEK encrypts persistence rather than live memory.

![Sequence diagram of Cloud HSM key disable, 30-second KMS heartbeat, Memorystore unlink, and 41.2-second HTTP 423 lock](assets/pattern-b-cmek-killswitch-1600x900.png)

Pattern B closes that asynchronous propagation window at the agent runtime gateway in four steps verified at 41.2 seconds total elapsed time:

- **Instant HSM disablement:** The customer disables their [Cloud HSM](https://cloud.google.com/kms/docs/hsm) key version (`gcloud kms keys versions disable`), rejecting new KMS decrypt and encrypt calls in under a second.
- **Active KMS heartbeat:** Every orchestrator and inference worker runs a `kms.encrypt(ping)` probe at least every 30 seconds (plus per-turn preflight) and trips a local `CMEK_LOCKED` circuit breaker immediately on `FAILED_PRECONDITION`.
- **Targeted L1 cache eviction:** The runtime controller runs cursor-based `SCAN` and `UNLINK` across the tenant's dedicated Memorystore cluster in under 5 seconds so warm tokens and prompts cannot be replayed from RAM.
- **Deterministic HTTP 423 lockout:** Active turns drain, subsequent calls fail closed with `HTTP 423 Locked`, and Security Command Center records an audit finding while backend databases complete asynchronous KEK shutdown.

![BigQuery Studio before and after CMEK proof showing active decryption versus disabled Cloud KMS denial](assets/pattern-b-cmek-before-after-1600x900.png)

Inside the dedicated project, enforce intra-tenant least privilege in AlloyDB for PostgreSQL so read-only analysts or diagnostic agents cannot update compliance records. Always pair an `AS PERMISSIVE` base policy with any `AS RESTRICTIVE` write rule, because PostgreSQL returns zero rows on tables with restrictive policies alone.

```sql
-- Copyright 2026 Google LLC
-- SPDX-License-Identifier: Apache-2.0

ALTER TABLE regulatory_examination_dockets ENABLE ROW LEVEL SECURITY;
ALTER TABLE regulatory_examination_dockets FORCE ROW LEVEL SECURITY;

CREATE POLICY silo_docket_base_rls ON regulatory_examination_dockets
  AS PERMISSIVE FOR ALL
  USING (
    tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')
    AND current_setting('app.current_user_role', true)
        IN ('compliance_officer', 'sre_admin', 'read_only_analyst')
    AND current_setting('app.current_agent_id', true)
        = 'cymbal_regulatory_compliance_agent'
  )
  WITH CHECK (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), ''));

CREATE POLICY silo_docket_write_rbac ON regulatory_examination_dockets
  AS RESTRICTIVE FOR UPDATE
  USING (current_setting('app.current_user_role', true) = 'compliance_officer')
  WITH CHECK (current_setting('app.current_user_role', true) = 'compliance_officer');
```

## Trade-offs, disaster recovery, and when not to silo

Plan upfront for four operational limits before stamping dedicated projects:

- **VPC Service Controls quota ceilings:** Organizations cap perimeters per access policy, so reserve Pattern B for regulated contracts mandating dedicated projects.
- **Multi-region disaster recovery keys:** Regional Cloud KMS and Cloud HSM keys do not replicate across regions. Provision a standby regional keyring, re-encrypt cross-region read pools and backups under it, and disable both regional key versions during an emergency drill.
- **Fleet automation:** Manage sovereign projects via pinned Terraform modules and GitOps so every enclave runs one container digest.
- **When to choose another pattern:** Keep commercial tenants on **Pattern A** from Part 1. When accounts only need dedicated CMEK storage or customer-VPC data locality without duplicating compute, use **Pattern C (Hybrid Bridge)** in Part 3.

## What comes next

Stamp a sovereign enclave from your shared Disaggregated Brain container without forks, then validate mTLS pinning, IAM Principal Access Boundaries, VPC Service Controls, and live `HTTP 423` revocation in CI.

- Read the Google Cloud Architecture Center [multi-tenant agentic AI system guide](https://docs.cloud.google.com/architecture/multi-tenant-agentic-ai-system).
- Review [Confidential GKE Nodes](https://cloud.google.com/kubernetes-engine/docs/how-to/confidential-gke-nodes) and [VPC Service Controls](https://cloud.google.com/vpc-service-controls/docs/overview) before planning perimeter quotas.
- Continue to **Part 3 of 4** for **Pattern C (Hybrid Bridge)** with Private Service Connect spokes and live tier promotion.

## Section 4: Social Copy

### X (Twitter)

Need physical isolation for regulated AI agents without forking your codebase? Part 2 of 4 covers dedicated silos with VPC Service Controls, IAM PAB, Confidential GKE, and a 41.2s Cloud HSM kill-switch. #GoogleCloud #AIAgents #CloudSecurity

### LinkedIn

Regulated banking and healthcare customers often disqualify shared pools. Part 2 of 4 shows how to stamp the same Disaggregated Brain into dedicated Google Cloud silos with VPC Service Controls, IAM Principal Access Boundaries, Confidential GKE, and a sub-60-second Cloud HSM kill-switch. #GoogleCloud #AIAgents #CloudSecurity

### Developer Newsletter Blurb

Stamp your shared ADK agent container into single-tenant VPC Service Controls enclaves, pair AMD SEV-SNP orchestrators with Confidential H100 Gemma 3 or regional Gemini, and close asynchronous storage CMEK key-cache gaps with a 30-second Cloud KMS heartbeat.

