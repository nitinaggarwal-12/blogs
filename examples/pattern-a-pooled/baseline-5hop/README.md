# Blog 1 (WS1) — Runnable 5-Hop Governance Baseline on Google Cloud

<!-- PRE-PUBLIC-RELEASE: replace cloudshell_git_repo targets with GoogleCloudPlatform/generative-ai at GA -->
**Public Mirror (Zero-Auth 1-Click):** [![Open in Cloud Shell](https://www.gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/nitinaggarwal-12/blogs&cloudshell_working_dir=examples/pattern-a-pooled/baseline-5hop&show=terminal)  
**Internal Org (`cloud-ai-fde`, run `gh auth login` once if prompted):** [![Open in Cloud Shell](https://www.gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/cloud-ai-fde/ge-blogs&cloudshell_working_dir=examples/pattern-a-pooled/baseline-5hop&show=terminal)

Self-contained, **zero-modification** deployment for [Part 1: Foundations & Pattern A — The Pooled Architecture](../../../blogs/pattern-a-pooled.md).

## What Gets Deployed
- **Hop 1 Edge WAF:** 2 live Cloud Armor policies (`before-open-edge` vs. `after-hop1-waf` with Priority `1000` `X-Tenant-ID` anti-spoofing `Deny-403` + OWASP SQLi/XSS).
- **Hop 1 Cryptographic Identity:** Cloud KMS asymmetric `EC_SIGN_P256_SHA256` key signing short-lived `TenantContext` JWTs.
- **Hop 4 AI Firewall:** 2 live Google Cloud Model Armor templates (`before-unprotected` vs. `after-firewall` blocking Prompt Injection, Malicious URIs, Dangerous content, and SDP PII).
- **Hop 1–5 Gateway:** Authenticated Cloud Run Gen2 FastAPI service (`--no-allow-unauthenticated`) invoking live Vertex AI `gemini-3.5-flash` with a dedicated least-privilege Service Account.

## Quickstart (Zero Code Edits)

```bash
./deploy.sh    # Auto-detects active gcloud project, builds image, applies Terraform (~3 min)
./verify.sh    # Runs live BEFORE -> AFTER Model Armor, Hop 1 spoof 403, and KMS + Vertex AI 200 proofs
./destroy.sh   # Cleanly removes billable resources
```

## Live Google Cloud Console Execution Proof

![Live Google Cloud Console Model Armor templates provisioned by Pattern A 5-Hop Terraform deployment](../../../screenshots/verified-cloud-console/exec_pattern_a_model_armor_templates.png)
*Live Google Cloud Console verification after running `./deploy.sh && ./verify.sh`, showing both Terraform-provisioned Model Armor templates (unprotected BEFORE baseline vs. hardened AFTER zero-trust firewall).*
