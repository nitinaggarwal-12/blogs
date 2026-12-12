# Part 1 — Runnable Pattern A: High-Density Pooled Architecture on Google Cloud

<!-- PRE-PUBLIC-RELEASE: replace cloudshell_git_repo targets with GoogleCloudPlatform/generative-ai at GA -->
**Public Mirror (Zero-Auth 1-Click):** [![Open in Cloud Shell](https://gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/nitinaggarwal-12/blogs&cloudshell_working_dir=examples/pattern-a-pooled)  
**Internal Org (`cloud-ai-fde`, run `gh auth login` once if prompted):** [![Open in Cloud Shell](https://gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/cloud-ai-fde/ge-blogs&cloudshell_working_dir=examples/pattern-a-pooled)

Self-contained, **zero-modification** deployment for [Part 1: Foundations and Pattern A, The Pooled Architecture](../../blogs/pattern-a-pooled.md).

## What Gets Deployed
- **Shared Multi-Tenant BigQuery Table + Native Row-Level Access Policy:** Seeded with 7 rows across 4 competing tenants (`finvault`, `retailstream`, `globex`, `medcore`) and guarded by `google_bigquery_row_access_policy` + parameterized queries.
- **Distributed Per-Tenant Noisy-Neighbor Bulkhead:** Dedicated named Firestore database (`cymbal-pool-limiter-<id>`) enforcing atomic per-tenant RPM caps (`HTTP 429` with `Retry-After`) without colliding with any existing `(default)` database.
- **Turn-Isolated Cloud Run Gen2 Pooled Runtime:** `max_instance_request_concurrency = 1` with deterministic `maxOutputTokens` clamping (`STANDARD -> 4,000`, `ENTERPRISE -> 16,000`).

## Quickstart (Zero Code Edits)

```bash
./deploy.sh    # Auto-detects active gcloud project, builds image, applies Terraform & seeds BigQuery (~3 min)
./verify.sh    # Proves BEFORE (7-row bleed) -> AFTER (2 FinVault rows) + HTTP 429 bulkhead isolation
./destroy.sh   # Cleanly removes all billable resources
```

## Live Google Cloud Console Execution Proof

![Live Google Cloud BigQuery Studio Row-Level Access Policies provisioned by Blog 2 Terraform deployment](../../screenshots/verified-cloud-console/exec_pattern_a_bigquery_rls_pooled.png)
*Live Google Cloud Console BigQuery Studio `INFORMATION_SCHEMA.ROW_ACCESS_POLICIES` verification after running `./deploy.sh && ./verify.sh`, confirming native tenant row-level access policies active on `pooled_rls_entities`.*
