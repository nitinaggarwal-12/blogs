# Part 2 — Runnable Pattern B Dedicated Silos & Live CMEK Kill-Switch on Google Cloud

<!-- PRE-PUBLIC-RELEASE: replace cloudshell_git_repo targets with GoogleCloudPlatform/generative-ai at GA -->
**Public Mirror (Zero-Auth 1-Click):** [![Open in Cloud Shell](https://gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/nitinaggarwal-12/blogs&cloudshell_working_dir=examples/pattern-b-sovereign-silo)  
**Internal Org (`cloud-ai-fde`, run `gh auth login` once if prompted):** [![Open in Cloud Shell](https://gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/cloud-ai-fde/ge-blogs&cloudshell_working_dir=examples/pattern-b-sovereign-silo)

Self-contained, **zero-modification** deployment for [Part 2: Pattern B — Dedicated Sovereign Silos](../../blogs/pattern-b-sovereign-silo.md).

## What Gets Deployed
- **Customer-Managed Encryption Key (CMEK) Kill-Switch:** Dedicated Cloud KMS keyring + symmetric CMEK key (`sovereign-vault-cmek`, checking `crypto_key.primary` dynamically across 90-day rotations) with automatic IAM grants to BigQuery and Cloud Storage encryption service agents. *(Defaults to `Software` protection level for low-cost Cloud Shell testing; production silos set `protection_level = "HSM"` per [`pattern-b-sovereign-silo/terraform-silo-blueprint/main.tf`](../../pattern-b-sovereign-silo/terraform-silo-blueprint/main.tf).)*
- **CMEK-Encrypted Data Plane:** Encrypted BigQuery vault table + Uniform Bucket-Level Access GCS bucket (public access prevention enforced).
- **Dedicated Silo VPC + Direct VPC Egress Cloud Run Gen2 Agent:** Attaches `silo_service` directly to `cymbal-silo-vpc` (`PRIVATE_RANGES_ONLY`), enforces authenticated OIDC Bearer tokens, returns fail-closed `HTTP 423 LOCKED` immediately when the primary CMEK key version is disabled, and returns `HTTP 403` on cross-perimeter egress.
- **Optional Org-Level VPC-SC Perimeter:** Pass `-var="enable_vpc_sc=true" -var="access_context_policy_id=<ID>"` if deploying with Org Access Context Manager permissions.

## Quickstart (Zero Code Edits)

```bash
./deploy.sh    # Auto-detects active gcloud project, builds image, applies Terraform & seeds CMEK vault (~3 min)
./verify.sh    # Proves BEFORE (200 decrypt) -> live KMS disable -> AFTER (423 fail-closed) -> auto re-enable
./destroy.sh   # Cleanly removes billable resources
```

## Live Google Cloud Console Execution Proof

![Live Google Cloud KMS symmetric CMEK key provisioned by Part 2 Terraform deployment](../../screenshots/verified-cloud-console/exec_pattern_b_kms_cmek_silo.png)
*Live Google Cloud KMS Console verification (`cymbal-silo-cmek-kr-629253` in `us-central1`) after running `./deploy.sh && ./verify.sh`, showing the active `sovereign-vault-cmek` symmetric key (`Available`, `Software` starter tier, 90-day automatic rotation) backing the CMEK BigQuery and GCS vault.*
