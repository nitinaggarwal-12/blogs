# Part 4 (Decision Guide) — Runnable Multi-Agent A2A + MCP & Zero-PII BigQuery Telemetry Starter

<!-- PRE-PUBLIC-RELEASE: replace cloudshell_git_repo targets with GoogleCloudPlatform/generative-ai at GA -->
**Public Mirror (Zero-Auth 1-Click):** [![Open in Cloud Shell](https://gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/nitinaggarwal-12/blogs&cloudshell_working_dir=examples/decision-guide-agentic-triad)  
**Internal Org (`cloud-ai-fde`, run `gh auth login` once if prompted):** [![Open in Cloud Shell](https://gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/cloud-ai-fde/ge-blogs&cloudshell_working_dir=examples/decision-guide-agentic-triad)

Self-contained, **zero-modification** deployment for [Part 4: Topology Decision Guide & Multi-Agent Catalog](../../blogs/decision-guide-agentic-triad.md).

## What Gets Deployed
- **3 Authenticated Cloud Run Gen2 Services (Least-Privilege IAM + Signed `ctx+jwt` Chain):**
  1. `a2a-orchestrator` — cryptographically verifies incoming Google Cloud OIDC Bearer tokens (`verify_oauth2_token`), discovers the specialist via spec-valid `/.well-known/agent-card.json` + authenticated `/v1/a2a/extended-card`, mints a short-lived signed `ctx+jwt` (`X-Tenant-Context`), delegates over Google Cloud OIDC, and writes Zero-PII SHA-256 telemetry rows to BigQuery.
  2. `a2a-specialist` — exposes a spec-valid A2A v0.3/v1.0 `AgentCard` (`securitySchemes` + `security` + `capabilities.extendedAgentCard: true`, leaking zero tenant names), verifies both OIDC and `X-Tenant-Context`, and invokes downstream MCP tools using its own least-privilege Service Account.
  3. `mcp-tool-gateway` — derives `tenant_id` strictly from verified `X-Tenant-Context` claims (never trusting raw request body fields; returns `HTTP 403 TENANT_CLAIM_MISMATCH` on spoofed body claims and `HTTP 403 MCP_TENANT_SCOPE_DENIED` on cross-tenant tool calls).
- **Asymmetric Cloud KMS `ES256` (`EC_SIGN_P256_SHA256`) Delegation Chain:** Zero plaintext shared signing secrets — `a2a-orchestrator` and `a2a-specialist` sign `X-Tenant-Context` via Cloud KMS (`roles/cloudkms.signerVerifier`), while `mcp-tool-gateway` verifies signatures strictly via the KMS public key (`roles/cloudkms.publicKeyViewer` only).
- **Zero-PII BigQuery Telemetry Table (`otel_finops_chargeback`):** Records `trace_id`, `tenant_id`, `agent_id`, `prompt_sha256`, real Gemini `input_tokens` & `cached_tokens` (when `ENABLE_LIVE_GEMINI=1`), `mcp_tool`, and `http_status` with zero raw prompt text.
- **Production Opt-Ins:** `STRICT_JWT_TENANT_BINDING=1`, configurable `cloud_run_ingress`, opt-in live Vertex AI Gemini (`ENABLE_LIVE_GEMINI=1`), and opt-in Cloud Monitoring 5xx SLO alert policy (`ENABLE_MONITORING_ALERTS=1`).

## Quickstart (Zero Code Edits)

```bash
./deploy.sh                                                          # Auto-detects active gcloud project, builds image, deploys 3 services + Cloud KMS ES256 + BigQuery (~3 min)
ENABLE_LIVE_GEMINI=1 ENABLE_MONITORING_ALERTS=1 ./deploy.sh          # Production opt-in: live Vertex AI Gemini token telemetry + 5xx SLO alerting
./verify.sh                                                          # Proves spec-valid A2A discovery, verified OIDC + KMS ES256 ctx+jwt 200/403 isolation, and live Zero-PII BigQuery rows
python3 -B ../../scripts/eval_live_deployment.py --stack decision-guide-agentic-triad --with-llm-judge  # Live E1-E5 prod evals + orthogonal Vertex AI LLM-as-a-Judge
./destroy.sh                                                         # Cleanly removes all billable resources
```

> **Production Hardening:** Copy `terraform/prod.tfvars.example` and `terraform/backend.tf.gcs.example` (or export `TF_STATE_BUCKET=<bucket>`).

## Live Google Cloud Console Execution Proof

![Live Google Cloud BigQuery Zero-PII telemetry ledger provisioned by Part 4 Terraform deployment](../../screenshots/verified-cloud-console/exec_decision_guide_bigquery_finops_ledger.png)
*Live Google Cloud Console BigQuery verification after running `./deploy.sh && ./verify.sh`, confirming the Zero-PII `otel_finops_chargeback` table schema.*
