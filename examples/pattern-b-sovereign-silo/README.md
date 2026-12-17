# Part 2 — Runnable Pattern B Dedicated Silos & Live CMEK Kill-Switch on Google Cloud

<!-- PRE-PUBLIC-RELEASE: replace cloudshell_git_repo targets with GoogleCloudPlatform/generative-ai at GA -->
**Public Mirror (Zero-Auth 1-Click):** [![Open in Cloud Shell](https://www.gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/nitinaggarwal-12/blogs&cloudshell_working_dir=examples/pattern-b-sovereign-silo&show=terminal)  
**Internal Org (`cloud-ai-fde`, run `gh auth login` once if prompted):** [![Open in Cloud Shell](https://www.gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/cloud-ai-fde/ge-blogs&cloudshell_working_dir=examples/pattern-b-sovereign-silo&show=terminal)

Self-contained, **zero-modification** deployment for [Part 2: Pattern B — Dedicated Sovereign Silos](../../blogs/pattern-b-sovereign-silo.md).

## What Gets Deployed
- **Customer-Managed Encryption Key (CMEK) Kill-Switch:** Dedicated Cloud KMS keyring + symmetric CMEK key (`sovereign-vault-cmek`, checking `crypto_key.primary` dynamically across 90-day rotations) with configurable `kms_protection_level` (`SOFTWARE` default for sandboxes; `HSM` for FIPS 140-2 L3 production silos) and automatic IAM grants to BigQuery and Cloud Storage encryption service agents.
- **CMEK-Encrypted Data Plane:** Encrypted BigQuery vault table + Uniform Bucket-Level Access GCS bucket (public access prevention enforced).
- **Dedicated Silo VPC + Direct VPC Egress Cloud Run Gen2 Agent:** Attaches `silo_service` directly to `cymbal-silo-vpc` (`PRIVATE_RANGES_ONLY`), enforces authenticated OIDC Bearer tokens + `STRICT_JWT_TENANT_BINDING` locked to `SOVEREIGN_TENANT_ID`, supports regional-pinned live Vertex AI Gemini (`ENABLE_LIVE_GEMINI=1`, strictly `var.region`), opt-in Cloud Monitoring 5xx SLO alerts (`ENABLE_MONITORING_ALERTS=1`), returns fail-closed `HTTP 423 LOCKED` immediately when the primary CMEK key version is disabled, and returns `HTTP 403` on cross-perimeter egress.
- **Optional Org-Level VPC-SC Perimeter:** Pass `-var="enable_vpc_sc=true" -var="access_context_policy_id=<ID>"` if deploying with Org Access Context Manager permissions.

## Quickstart (Zero Code Edits)

```bash
./deploy.sh                                                          # Auto-detects active gcloud project, builds image, applies Terraform & seeds CMEK vault (~3 min)
ENABLE_LIVE_GEMINI=1 ENABLE_MONITORING_ALERTS=1 ./deploy.sh          # Production opt-in: regional Vertex AI Gemini + 5xx SLO alerting
./verify.sh                                                          # Proves BEFORE (200 decrypt) -> live KMS disable -> AFTER (423 fail-closed) -> auto re-enable
python3 -B ../../scripts/eval_live_deployment.py --stack pattern-b-sovereign-silo --with-llm-judge  # Live E1-E5 prod evals
./destroy.sh                                                         # Cleanly removes billable resources
```

> **Production Hardening:** Copy `terraform/prod.tfvars.example` (`kms_protection_level = "HSM"`, internal LB ingress, `STRICT_JWT_TENANT_BINDING=1`, 5xx alerts) and `terraform/backend.tf.gcs.example` (or export `TF_STATE_BUCKET=<bucket>`).

## Live Google Cloud Console Execution Proof

![Live Google Cloud KMS symmetric CMEK key provisioned by Part 2 Terraform deployment](../../screenshots/verified-cloud-console/exec_pattern_b_kms_cmek_silo.png)
*Live Google Cloud KMS Console verification (`cymbal-silo-cmek-kr-629253` in `us-central1`) after running `./deploy.sh && ./verify.sh`, showing the active `sovereign-vault-cmek` symmetric key (`Available`, `Software` starter tier, 90-day automatic rotation) backing the CMEK BigQuery and GCS vault.*
