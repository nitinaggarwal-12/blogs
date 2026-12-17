# Companion Guide (Decision Guide): Runnable Multi-Agent A2A + MCP & Zero-PII BigQuery Telemetry Starter

<!-- PRE-PUBLIC-RELEASE: replace cloudshell_git_repo targets with GoogleCloudPlatform/generative-ai at GA -->
**Public Mirror (Zero-Auth 1-Click):** [![Open in Cloud Shell](https://www.gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/nitinaggarwal-12/blogs&cloudshell_working_dir=examples/decision-guide-agentic-triad&show=terminal)  
**Internal Org (`cloud-ai-fde`, run `gh auth login` once if prompted):** [![Open in Cloud Shell](https://www.gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/cloud-ai-fde/ge-blogs&cloudshell_working_dir=examples/decision-guide-agentic-triad&show=terminal)

Self-contained, **zero-modification** deployment for the [Companion Guide: Topology Decision Guide & Multi-Agent Catalog](../../blogs/decision-guide-agentic-triad.md).

## What Gets Deployed
- **3 Authenticated Cloud Run Gen2 Services (One Shared FastAPI Image + Signed `ctx+jwt` Chain):**
  1. `cymbal-p4-a2a-orch-<id>` — cryptographically verifies incoming Google-signed OIDC Bearer tokens (`verify_oauth2_token`), fetches the specialist's `/.well-known/agent-card.json` and authenticated extended card, mints a short-lived (300s) signed `ctx+jwt` (`X-Tenant-Context`), delegates over Google Cloud OIDC, and writes Zero-PII telemetry rows to BigQuery via `insert_rows_json`.
  2. `cymbal-p4-a2a-spec-<id>` — exposes a spec-valid A2A v0.3.0 `AgentCard` (`securitySchemes`, `security`, and top-level `supportsAuthenticatedExtendedCard: true`, leaking zero tenant names; A2A v1.0 moves that flag to `capabilities.extendedAgentCard`) plus authenticated `GET /v1/card` (and custom starter alias `GET /v1/a2a/extended-card`), verifies OIDC and `X-Tenant-Context`, re-mints an audience-scoped `ctx+jwt` for the MCP gateway, and optionally calls `gemini-3.5-flash` (`thinkingLevel: "LOW"`).
  3. `cymbal-p4-mcp-gw-<id>` — derives `tenant_id` strictly from verified `X-Tenant-Context` claims (never trusting raw request body fields; returns `HTTP 403 TENANT_CLAIM_MISMATCH` on spoofed body claims and `HTTP 403 MCP_TENANT_SCOPE_DENIED` on cross-tenant tool calls) and returns a stubbed REST confirmation string from `POST /v1/mcp/invoke`.
- **Asymmetric Cloud KMS `ES256` (`EC_SIGN_P256_SHA256`) Signing:** No plaintext shared signing secrets. In this minimal starter, `orchestrator_sa` and `specialist_sa` both hold `roles/cloudkms.signerVerifier` on the same KMS key, while `mcp_sa` verifies signatures strictly via the KMS public key (`roles/cloudkms.publicKeyViewer` only).
- **Zero-PII BigQuery Telemetry Table (`otel_finops_chargeback`):** 9 required columns (`trace_id`, `tenant_id`, `agent_id`, `prompt_sha256`, `input_tokens`, `cached_tokens`, `mcp_tool`, `http_status`, `recorded_at`) with no raw prompt column. Defaults to `bq_location = "US"` (override in `tfvars` for `EU` or single-region residency).
- **Production Opt-Ins:** `STRICT_JWT_TENANT_BINDING=1` (provisions 2 demo caller SAs `cymbal-p4-fv-<id>` and `cymbal-p4-rs-<id>`), `KMS_PROTECTION_LEVEL=HSM`, `ENABLE_LIVE_GEMINI=1`, `ENABLE_MONITORING_ALERTS=1` (5xx alert using `ALIGN_DELTA` + `REDUCE_SUM`, `> 1` per 60s), `expected_oidc_audience`, and configurable `cloud_run_ingress`.

## Quickstart (Zero Code Edits)

When run in an interactive terminal, `./deploy.sh` prompts for any missing values (login, GCP project ID, region, Sandbox vs. Hardened mode, and alert email). Pass env vars or `NON_INTERACTIVE=1` for scripted/CI runs.

```bash
# Interactive (prompts for missing project, region, and Sandbox vs. Hardened mode):
./deploy.sh

# Or non-interactive hardened / live-eval deploy (38 Terraform resources; matches the Runbook & E1-E5 checks;
# service-account callers must also set ALERT_NOTIFICATION_EMAIL):
STRICT_JWT_TENANT_BINDING=1 KMS_PROTECTION_LEVEL=HSM ENABLE_LIVE_GEMINI=1 ENABLE_MONITORING_ALERTS=1 ./deploy.sh

# Wait ~2 min (up to 7 min) for IAM propagation on first strict-JWT deploy, then verify A2A card, 200/403, and BQ rows:
./verify.sh

# Optional live E1-E5 evaluation suite (add --require-prod-posture --allow-sandbox-ingress for hardened sandbox runs):
python3 -B ../../scripts/eval_live_deployment.py --stack decision-guide-agentic-triad --with-llm-judge

# Runs `terraform destroy` (auto-schedules KMS key version destruction; remains billed during the default 30-day
# DESTROY_SCHEDULED wait until DESTROYED, after which you can delete version -> key -> ring; Artifact Registry repo
# `cymbal-ge-examples` and enabled APIs remain until removed manually):
./destroy.sh
```

> **Production Hardening:** Copy `terraform/prod.tfvars.example` to `terraform/prod.tfvars` (`TF_VARS_FILE=prod.tfvars ./deploy.sh`) and `terraform/backend.tf.gcs.example` (or export `TF_STATE_BUCKET=<bucket>`). Before switching `cloud_run_ingress` off `INGRESS_TRAFFIC_ALL`, attach Direct VPC egress (`ALL_TRAFFIC` + Private Google Access) or an internal ALB/PSC so Orchestrator → Specialist → MCP Gateway calls continue to route.

## What This Starter Does and Does Not Prove

- **Runs live:** Authenticated 3-service Cloud Run Gen2 chain, A2A v0.3.0 `/.well-known/agent-card.json` (zero tenant names) + tenant-filtered extended card, Cloud KMS `ES256` `ctx+jwt` signing/verification, `HTTP 200` (`finvault` → `finvault-wire-ledger`), `HTTP 403` (`retailstream` cross-tenant deny and body-spoof mismatch), and BigQuery `otel_finops_chargeback` writes for allowed and downstream-denied turns.
- **Sandbox simplifications (close before production):**
  - `orchestrator_sa` and `specialist_sa` share `roles/cloudkms.signerVerifier` on one key (use separate per-hop keys or STS `act` chains in production); `ctx+jwt` carries no `scope` claim, `kid` check, or `jti` replay cache, and key version `/1` is pinned.
  - `EXPECTED_OIDC_AUDIENCE` defaults to empty so human `gcloud auth print-identity-token` works in `verify.sh`; `verify_oauth2_token` accepts Google-signed tokens only (terminate Entra ID / Okta at Identity Platform or an ingress gateway).
  - `deploy.sh` grants the deploying operator `roles/run.invoker` on Orchestrator and Specialist (for card/smoke checks), not MCP Gateway; revoke operator access on Specialist in production.
  - All 3 services mount the same FastAPI routes regardless of `TRIAD_ROLE`, and `POST /v1/mcp/invoke` is a plain REST stub backed by an in-memory `MCP_TOOL_ACL` dict (not MCP JSON-RPC or Agent Registry).
  - BigQuery rows are written best-effort by the Orchestrator only via `insert_rows_json` (not an OpenTelemetry Collector); Orchestrator-level `403`s return before logging; `prompt_sha256` is unsalted SHA-256 (use keyed HMAC-SHA256 in production); `input_tokens` uses a `char/4` estimate when `ENABLE_LIVE_GEMINI=0` or on non-200 turns; `output_tokens` is not persisted.
  - PII scrubbing is a demo SSN/IBAN regex only (not Model Armor or Sensitive Data Protection). Gemini calls target `aiplatform.{us,eu}.rep.googleapis.com` and the configured region without falling back to `global` unless `ALLOW_GLOBAL_GEMINI_FALLBACK=1`.
- **Not implemented here:** Managed Agent Registry `Skill`/`SkillRevision`, Auth Manager 3LO OAuth, Agent Gateway, SPIFFE mTLS, Gemini platform Memory Bank, or live cross-cloud AWS STS `AssumeRoleWithWebIdentity` federation.

## Live Google Cloud Console Execution Proof

![BigQuery Schema tab for otel_finops_chargeback showing 9 required columns with no raw prompt column](../../screenshots/verified-runbooks/decision-guide-agentic-triad/shots/step_15_bq_finops_schema.png)
*Google Cloud Console BigQuery `Schema` tab for `otel_finops_chargeback` (9 `REQUIRED` columns: `trace_id`, `tenant_id`, `agent_id`, `prompt_sha256`, `input_tokens`, `cached_tokens`, `mcp_tool`, `http_status`, `recorded_at`; no raw prompt column; captured Dec 12, 2026 in the sandbox project).*
