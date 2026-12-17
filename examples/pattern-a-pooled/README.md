# Part 1 — Runnable Pattern A: High-Density Pooled Architecture on Google Cloud

<!-- PRE-PUBLIC-RELEASE: replace cloudshell_git_repo targets with GoogleCloudPlatform/generative-ai at GA -->
**Public Mirror (Zero-Auth 1-Click):** [![Open in Cloud Shell](https://www.gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/nitinaggarwal-12/blogs&cloudshell_working_dir=examples/pattern-a-pooled&show=terminal)  
**Internal Org (`cloud-ai-fde`, run `gh auth login` once if prompted):** [![Open in Cloud Shell](https://www.gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/cloud-ai-fde/ge-blogs&cloudshell_working_dir=examples/pattern-a-pooled&show=terminal)

Self-contained, **zero-modification** deployment for [Part 1: Foundations and Pattern A, The Pooled Architecture](../../blogs/pattern-a-pooled.md).

## What Gets Deployed
- **Shared Multi-Tenant BigQuery Table + Native Row-Level Access Policy:** Seeded with 7 rows across 4 competing tenants (`finvault`, `retailstream`, `globex`, `medcore`) and guarded by `google_bigquery_row_access_policy` + parameterized queries.
- **Distributed Per-Tenant Noisy-Neighbor Bulkhead:** Dedicated named Firestore database (`cymbal-pool-limiter-<id>`) — or optional Memorystore for Redis (`REDIS_HOST`, atomic `INCR`/`EXPIRE`) — enforcing per-tenant RPM caps (`HTTP 429` with `Retry-After`) without colliding with any existing `(default)` database.
- **Turn-Isolated Cloud Run Gen2 Pooled Runtime:** `max_instance_request_concurrency = 1`, `STRICT_JWT_TENANT_BINDING` (BYO IdP claim binding), configurable `cloud_run_ingress`, opt-in live Vertex AI Gemini inference (`ENABLE_LIVE_GEMINI=1`), opt-in Cloud Monitoring 5xx SLO alert policy (`ENABLE_MONITORING_ALERTS=1`), and deterministic `maxOutputTokens` clamping (`STANDARD -> 4,000`, `ENTERPRISE -> 16,000`).

## Quickstart (Zero Code Edits)

```bash
./deploy.sh                                                          # Auto-detects active gcloud project, builds image, applies Terraform & seeds BigQuery (~3 min)
ENABLE_LIVE_GEMINI=1 ENABLE_MONITORING_ALERTS=1 ./deploy.sh          # Production opt-in: live Vertex AI Gemini + 5xx SLO alerting
./verify.sh                                                          # Proves BEFORE (7-row bleed) -> AFTER (2 FinVault rows) + HTTP 429 bulkhead isolation
python3 -B ../../scripts/eval_live_deployment.py --stack pattern-a-pooled --with-llm-judge  # Live E1-E5 prod evals + orthogonal Vertex AI LLM-as-a-Judge
./destroy.sh                                                         # Cleanly removes all billable resources
```

> **Production Hardening:** Copy `terraform/prod.tfvars.example` (internal LB ingress, `STRICT_JWT_TENANT_BINDING=1`, Redis bulkhead, 5xx alert policy) and `terraform/backend.tf.gcs.example` (or export `TF_STATE_BUCKET=<bucket>` before `./deploy.sh`) for remote GCS Terraform state.

## Live Google Cloud Console Execution Proof

![Live Google Cloud BigQuery Studio Row-Level Access Policies provisioned by Part 1 Terraform deployment](../../screenshots/verified-cloud-console/exec_pattern_a_bigquery_rls_pooled.png)
*Live Google Cloud Console BigQuery Studio `INFORMATION_SCHEMA.ROW_ACCESS_POLICIES` verification after running `./deploy.sh && ./verify.sh`, confirming native tenant row-level access policies active on `pooled_rls_entities`.*
