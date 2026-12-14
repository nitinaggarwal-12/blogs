# Part 3 (Pattern C) — Runnable Pattern C Dynamic Hybrid Hub-and-Spoke & Zero-Downtime PSC Cutover

<!-- PRE-PUBLIC-RELEASE: replace cloudshell_git_repo targets with GoogleCloudPlatform/generative-ai at GA -->
**Public Mirror (Zero-Auth 1-Click):** [![Open in Cloud Shell](https://gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/nitinaggarwal-12/blogs&cloudshell_working_dir=examples/pattern-c-hybrid-psc)  
**Internal Org (`cloud-ai-fde`, run `gh auth login` once if prompted):** [![Open in Cloud Shell](https://gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/cloud-ai-fde/ge-blogs&cloudshell_working_dir=examples/pattern-c-hybrid-psc)

Self-contained, **zero-modification** deployment for [Part 3: Pattern C — Dynamic Hybrid Hub-and-Spoke](../../blogs/pattern-c-hybrid-psc.md).

## What Gets Deployed
- **Two Isolated VPCs (Zero VPC Peering):** Central Hub VPC (`10.10.0.0/20`) and Enterprise Spoke VPC (`10.140.0.0/24`) — runs in a **single** GCP project by default (or pass `SPOKE_PROJECT_ID=<other-project>` for cross-project spokes).
- **Real Unidirectional Private Service Connect (PSC) Data Plane:** `hub-router` attaches Direct VPC Egress (`PRIVATE_RANGES_ONLY`) onto `hub-vpc` and routes promoted Enterprise Spoke turns directly through the Hub PSC consumer IP (`10.10.0.2`) → Spoke `/28` PSC NAT & Producer Service Attachment (`ACCEPT_MANUAL`) → Regional Internal Application Load Balancer → Serverless NEG → private `enterprise-spoke` (`INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER`).
- **Asymmetric Cloud KMS `ES256` (`EC_SIGN_P256_SHA256`) Context Signing:** Zero plaintext shared signing secrets — `hub-router` signs `X-Tenant-Context` via Cloud KMS (`roles/cloudkms.signerVerifier`), while `shared-pool` and `enterprise-spoke` verify signatures with public keys only (`roles/cloudkms.publicKeyViewer`).
- **Zero-Downtime Firestore Routing Table & Live Gemini / Monitoring Opt-In:** Named Firestore DB (`cymbal-hybrid-router-<id>`), idempotent `/v1/admin/reset`, opt-in `ENABLE_LIVE_GEMINI=1`, and opt-in Cloud Monitoring 5xx SLO alerts (`ENABLE_MONITORING_ALERTS=1`).

## Quickstart (Zero Code Edits)

```bash
./deploy.sh                                                          # Auto-detects active gcloud project, builds image, provisions VPC/PSC + KMS ES256 + Cloud Run (~4 min)
ENABLE_LIVE_GEMINI=1 ENABLE_MONITORING_ALERTS=1 ./deploy.sh          # Production opt-in: live Vertex AI Gemini + 5xx SLO alerting
./verify.sh                                                          # Proves BEFORE (shared_pool) -> atomic Firestore route flip -> AFTER (enterprise_spoke over PSC + KMS ES256), then repeats the flip while 10 back-to-back turns are in flight and counts every HTTP status
python3 -B ../../scripts/eval_live_deployment.py --stack pattern-c-hybrid-psc --with-llm-judge  # Live E1-E5 prod evals
./destroy.sh                                                         # Cleanly removes all billable resources
```

> **Production Hardening:** Copy `terraform/prod.tfvars.example` and `terraform/backend.tf.gcs.example` (or export `TF_STATE_BUCKET=<bucket>`).

## What This Starter Does and Does Not Prove

- **Runs live:** the per-tenant route in Firestore is flipped in one transaction (`/v1/admin/promote` returns `phases_completed: ["ATOMIC_CUTOVER"]`), and `./verify.sh` TEST 4 sends `CONTINUITY_TURNS` (default 10) back-to-back turns from one client while that flip happens, then fails unless every turn returned HTTP 200 and turns landed on both `shared_pool` and `enterprise_spoke`.
- **Not implemented here:** copying tenant data into the spoke before the flip (shadow sync), parity checks, and draining or purging the pool afterwards. The Part 3 blog describes those as the production migration design; this starter has no per-tenant data store to migrate.
- **Not measured here:** concurrent multi-client load, long-running streaming turns, or regional failover during the flip.

## Live Google Cloud Console Execution Proof

![Live Google Cloud Private Service Connect published service overview provisioned by Part 3 Terraform deployment](../../screenshots/verified-cloud-console/exec_pattern_c_psc_service_attachment.png)
*Live Google Cloud Network Services Console verification after running `./deploy.sh && ./verify.sh`, showing the Private Service Connect service attachment (`Connected forwarding rules: 1`, `NAT IP addresses in use: 1`, `Accept manually`, `/28` NAT subnet).*
