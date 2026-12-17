# Zero-Modification Runnable Google Cloud Examples (Parts 1–4)

Every directory below is a **self-contained, runnable Google Cloud reference starter** you can execute directly in your own GCP project with **zero code or `.tfvars` edits** (with an opt-in `prod.tfvars.example` hardening overlay for production-style controls).

Each stack follows the exact same 3-command lifecycle:

```bash
./deploy.sh    # Auto-detects active gcloud project & region, enables APIs, builds app via Cloud Build, applies Terraform
./verify.sh    # Runs live BEFORE -> AFTER isolation & security proofs against your newly deployed GCP resources
./destroy.sh   # Runs terraform destroy (Artifact Registry repo & Cloud KMS keys/rings remain; clean up separately to stop HSM billing)
```

<!-- PRE-PUBLIC-RELEASE: replace cloudshell_git_repo targets with https://github.com/GoogleCloudPlatform/generative-ai once published publicly -->
> **1-Click Cloud Shell Deployment Options:**
> - **Public Mirror (Zero-Auth 1-Click):** Uses `nitinaggarwal-12/blogs` so any reviewer can clone and deploy immediately without GitHub authentication in Cloud Shell.
> - **Internal Org Repo (`cloud-ai-fde/ge-blogs`):** For `cloud-ai-fde` org members validating against the internal repository (if Cloud Shell prompts for GitHub auth on first clone, run `gh auth login` once in Cloud Shell).
> - **Public Community Reference:** [GoogleCloudPlatform/generative-ai](https://github.com/GoogleCloudPlatform/generative-ai).

## Runnable Stack Matrix

| Series Part | Folder | Core GCP Services Provisioned | Live `verify.sh` Proof | 1-Click Cloud Shell (Public Mirror · Zero-Auth) | 1-Click Cloud Shell (Internal `cloud-ai-fde` Org) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Part 2 (Baseline)** | [pattern-a-pooled/baseline-5hop/](pattern-a-pooled/baseline-5hop/README.md) | Cloud Armor WAF (2 policies), Google Cloud Model Armor (2 templates), Cloud KMS EC-P256, Cloud Run Gen2 + Gemini on Google Cloud | Unprotected vs. Hardened Model Armor (`400`), Hop 1 spoof (`403`), KMS-signed Gemini turn (`200`) | [![Open in Cloud Shell](https://www.gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/nitinaggarwal-12/blogs&cloudshell_working_dir=examples/pattern-a-pooled/baseline-5hop&show=terminal) | [![Open in Cloud Shell](https://www.gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/cloud-ai-fde/ge-blogs&cloudshell_working_dir=examples/pattern-a-pooled/baseline-5hop&show=terminal) |
| **Part 2 (Pattern A)** | [pattern-a-pooled/](pattern-a-pooled/README.md) | BigQuery multi-tenant table + native Row-Level Access Policy, named Firestore RPM limiter DB, Cloud Run Gen2 (`concurrency=1`) | BEFORE 7-row bleed → AFTER 2 FinVault rows + noisy-neighbor `HTTP 429` bulkhead | [![Open in Cloud Shell](https://www.gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/nitinaggarwal-12/blogs&cloudshell_working_dir=examples/pattern-a-pooled&show=terminal) | [![Open in Cloud Shell](https://www.gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/cloud-ai-fde/ge-blogs&cloudshell_working_dir=examples/pattern-a-pooled&show=terminal) |
| **Part 4 (Pattern B, upcoming)** | [pattern-b-sovereign-silo/](pattern-b-sovereign-silo/README.md) | Cloud KMS CMEK key + automatic BQ/GCS service-agent IAM, CMEK-encrypted BigQuery & GCS vault, Sovereign VPC, Cloud Run Gen2, optional VPC-SC | BEFORE `200` decrypt → live KMS disable → AFTER `HTTP 423 LOCKED` + BigQuery fail-closed → auto re-enable | [![Open in Cloud Shell](https://www.gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/nitinaggarwal-12/blogs&cloudshell_working_dir=examples/pattern-b-sovereign-silo&show=terminal) | [![Open in Cloud Shell](https://www.gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/cloud-ai-fde/ge-blogs&cloudshell_working_dir=examples/pattern-b-sovereign-silo&show=terminal) |
| **Part 3 (Pattern C)** | [pattern-c-hybrid-psc/](pattern-c-hybrid-psc/README.md) | 2 isolated VPCs (Hub + Spoke, 0 peering), Regional ILB + `/28` PSC Service Attachment + Consumer Endpoint, Firestore routing DB, 3 Cloud Run services | BEFORE `shared_pool` → live atomic Firestore promotion → AFTER `enterprise_spoke` (`10/10` sequential turns `HTTP 200`) | [![Open in Cloud Shell](https://www.gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/nitinaggarwal-12/blogs&cloudshell_working_dir=examples/pattern-c-hybrid-psc&show=terminal) | [![Open in Cloud Shell](https://www.gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/cloud-ai-fde/ge-blogs&cloudshell_working_dir=examples/pattern-c-hybrid-psc&show=terminal) |
| **Companion (Decision Guide)** | [decision-guide-agentic-triad/](decision-guide-agentic-triad/README.md) | 3 authenticated Cloud Run services (`cymbal-p4-a2a-orch` → `cymbal-p4-a2a-spec` → `cymbal-p4-mcp-gw`) + Cloud KMS ES256 + Zero-PII BigQuery `otel_finops_chargeback` | A2A v0.3.0 `/.well-known/agent-card.json` + `/v1/card` (`/v1/a2a/extended-card`), signed `ctx+jwt` MCP stub invoke (`200`), cross-tenant block (`403`), SHA-256 telemetry rows | [![Open in Cloud Shell](https://www.gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/nitinaggarwal-12/blogs&cloudshell_working_dir=examples/decision-guide-agentic-triad&show=terminal) | [![Open in Cloud Shell](https://www.gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/cloud-ai-fde/ge-blogs&cloudshell_working_dir=examples/decision-guide-agentic-triad&show=terminal) |

## Security & Portability Guarantees
- **Zero hardcoded project IDs, org IDs, or pre-hosted container images** — builds directly inside your own Artifact Registry via Cloud Build.
- **No `allUsers` public Cloud Run exposure & Zero plaintext shared secrets** — every service uses least-privilege Service Accounts, cryptographically verifies Google Cloud IAM OIDC ID tokens (`verify_oauth2_token`), and signs inter-service `ctx+jwt` envelopes with asymmetric **Cloud KMS `ES256` (`EC_SIGN_P256_SHA256`)** (downstream verifiers hold `roles/cloudkms.publicKeyViewer` only).
- **Shared Terraform Plugin Cache** — every `deploy.sh` automatically shares `TF_PLUGIN_CACHE_DIR=${HOME}/.cache/tf-plugin-cache` across all stacks and supports optional GCS remote state (`TF_STATE_BUCKET="YOUR_BUCKET"`).
- **Private Service Connect Data-Plane Routing (Part 3)** — Hub Router attaches Direct VPC Egress to Hub VPC and routes promoted Enterprise tenants over the private PSC consumer endpoint (`10.10.0.2` → Regional ILB → Serverless NEG → private `INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER` Enterprise Spoke).

## Production Hardening, Live Gemini & Live Production Evaluations

1. **Enable Live Gemini on Google Cloud + Cloud Monitoring 5xx SLO Alerts on deploy:**
   ```bash
   ENABLE_LIVE_GEMINI=1 ENABLE_MONITORING_ALERTS=1 ./deploy.sh
   ```
2. **Run Live-Deployment Production Evaluations against your live Cloud Run endpoints (`E1–E5`):**
   ```bash
   python3 -B scripts/eval_live_deployment.py --stack all --samples 5 --with-llm-judge --out /tmp/live_eval_scorecard.json
   ```
   Evaluates live OWASP headers, forged JWT rejection, live multi-tenant isolation & adversarial red-team probes, `p50`/`p95`/`p99` latency SLOs (`0` 5xx), Zero-PII BigQuery audit rows, and orthogonal Gemini LLM-as-a-Judge scoring.
3. **Production Hardening Overlay (`prod.tfvars.example` + Remote State + Canary CI/CD):**
   - Copy `terraform/prod.tfvars.example` → `terraform/prod.tfvars` to enable `strict_jwt_tenant_binding = true`, `kms_protection_level = "HSM"`, `cloud_run_ingress = "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"`, `enable_live_gemini = true`, and `enable_monitoring_alerts = true`.
   - Pass `TF_STATE_BUCKET=<your-gcs-bucket> TF_VARS_FILE=terraform/prod.tfvars ./deploy.sh` for GCS remote state + locking.
   - Use [cloudbuild-canary-eval.yaml](cloudbuild-canary-eval.yaml) for gradual Cloud Run canary deployments gated by `scripts/eval_live_deployment.py`.

## Live Google Cloud Console Execution Proof (All 5 Stacks Deployed)

![All 5 runnable blog stacks deployed live in Cloud Run Services with IAM authentication enforced](../screenshots/verified-cloud-console/exec_all_patterns_cloudrun_services.png)
*Live Google Cloud Console verification after executing `./deploy.sh && ./verify.sh` across all 5 runnable blog stacks (9 authenticated Cloud Run Gen2 services green with `Require authentication`).*
