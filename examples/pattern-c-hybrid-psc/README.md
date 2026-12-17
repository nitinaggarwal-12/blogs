# Part 3 (Pattern C): Runnable Hybrid Hub-and-Spoke & Live PSC Route Flip

<!-- PRE-PUBLIC-RELEASE: replace cloudshell_git_repo targets with GoogleCloudPlatform/generative-ai at GA -->
**Public Mirror (Zero-Auth 1-Click):** [![Open in Cloud Shell](https://www.gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/nitinaggarwal-12/blogs&cloudshell_working_dir=examples/pattern-c-hybrid-psc&show=terminal)  
**Internal Org (`cloud-ai-fde`, run `gh auth login` once if prompted):** [![Open in Cloud Shell](https://www.gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/cloud-ai-fde/ge-blogs&cloudshell_working_dir=examples/pattern-c-hybrid-psc&show=terminal)

Self-contained, **zero-modification** deployment for [Part 3: Pattern C, The Hybrid Bridge Architecture](../../blogs/pattern-c-hybrid-psc.md).

## What Gets Deployed
- **Two Isolated VPCs (Zero VPC Peering):** Central Hub VPC (`10.10.0.0/20`) and Enterprise Spoke VPC (`10.140.0.0/24`). Runs in a **single** GCP project by default (`SPOKE_PROJECT_ID=""`), or pass `SPOKE_PROJECT_ID="OTHER_PROJECT_ID"` for a cross-project spoke (enables spoke APIs, a dedicated spoke-project service account, and Hub Artifact Registry reader IAM; cross-project mode has not yet been live-tested end to end).
- **Unidirectional Private Service Connect (PSC) Data Plane:** `hub-router` attaches Direct VPC Egress (`PRIVATE_RANGES_ONLY`) onto `hub-vpc` and routes promoted Enterprise turns through the Hub `/32` PSC consumer endpoint (auto-assigned, e.g., `10.10.0.2`) → Spoke `/28` `PRIVATE_SERVICE_CONNECT` producer NAT subnet (`10.140.10.0/28`) & `ServiceAttachment` (`ACCEPT_MANUAL`) → Regional Internal Application Load Balancer → Serverless NEG → private `enterprise-spoke` (`INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER` by default; `INGRESS_TRAFFIC_INTERNAL_ONLY` in `prod.tfvars.example`).
- **Asymmetric Cloud KMS `ES256` (`EC_SIGN_P256_SHA256`) Context Signing:** No plaintext shared signing secrets. `hub-router` signs `X-Tenant-Context` via Cloud KMS (`roles/cloudkms.signerVerifier`), while `shared-pool` and `enterprise-spoke` verify signatures with public keys only (`roles/cloudkms.publicKeyViewer`).
- **Atomic Firestore Routing Table & Opt-In Gemini / Monitoring:** Named Firestore DB (`cymbal-hybrid-router-<id>`), idempotent `/v1/admin/reset`, opt-in `ENABLE_LIVE_GEMINI=1`, and opt-in Cloud Monitoring 5xx SLO alerts (`ENABLE_MONITORING_ALERTS=1`).

## Quickstart (Zero Code Edits)

When run in an interactive terminal, `./deploy.sh` prompts for any missing values (login, GCP project ID, region, optional spoke project, Sandbox vs. Hardened mode, and alert email). Pass env vars or `NON_INTERACTIVE=1` for scripted/CI runs.

```bash
# Interactive (prompts for missing project, region, spoke project, and Sandbox vs. Hardened mode):
./deploy.sh

# Hardened / live-eval opt-in (matches the Part 3 refusal and HSM signing-key checks):
STRICT_JWT_TENANT_BINDING=1 KMS_PROTECTION_LEVEL=HSM ENABLE_LIVE_GEMINI=1 ENABLE_MONITORING_ALERTS=1 ./deploy.sh

# Verifies BEFORE (shared_pool) -> atomic Firestore CAS route flip -> AFTER (enterprise_spoke over PSC + KMS ES256),
# then repeats the flip across 10 sequential turns from one client and checks every HTTP status:
./verify.sh

# Optional live E1-E5 evaluation suite:
python3 -B ../../scripts/eval_live_deployment.py --stack pattern-c-hybrid-psc --with-llm-judge

# Runs `terraform destroy` (auto-schedules KMS key version destruction; remains billed during the default 30-day DESTROY_SCHEDULED wait until DESTROYED, after which you can delete version -> key -> ring; Artifact Registry repo `cymbal-ge-examples` remains until deleted manually):
./destroy.sh
```

> **Production Hardening:** Copy `terraform/prod.tfvars.example` and `terraform/backend.tf.gcs.example` (or export `TF_STATE_BUCKET=<bucket>`).

## What This Starter Does and Does Not Prove

- **Runs live:** The per-tenant route in Firestore is flipped in one transaction (`/v1/admin/promote` returns `phases_completed: ["ATOMIC_CUTOVER"]`, Phase 4 of the six-phase promotion blueprint in the blog), and `./verify.sh` TEST 4 sends `CONTINUITY_TURNS` (default 10) sequential turns from one client while a flip is posted, failing unless every turn returned HTTP 200 and turns landed on both `shared_pool` and `enterprise_spoke`.
- **Sandbox simplifications (close before production):** Provisions **one shared demo spoke** (both `finvault` and a promoted `retailstream` hit the same demo spoke endpoint), defaults to `STRICT_JWT_TENANT_BINDING=0` and `KMS_PROTECTION_LEVEL=SOFTWARE`, leaves `/v1/admin/*` callable by any principal permitted to invoke the Hub, and dials the PSC consumer IP over plain HTTP (production dials a private Cloud DNS FQDN over HTTPS with Regional Internal ALB frontend mTLS or a Hub workload OIDC/SPIFFE JWT, plus `tenant_id == expected_spoke_tenant`).
- **Not implemented here:** `SHADOW_SYNC` dual-writes, version-checked AlloyDB backfill and watermarked `SHA-256` parity, optional `Gemini platform Memory Bank` migration (`ListMemories` → `CreateMemory`), Memorystore cache invalidation, `>300s` epoch drain, soak/rollback window, pool purge, or `BYO-OAuth` tool calls. The Part 3 blog covers those as the production design blueprint; this starter has no per-tenant database to migrate.
- **Not measured here:** Concurrent multi-client load, long-running streaming turns, or regional failover during the flip.

## Live Google Cloud Console Execution Proof

![Live Google Cloud Private Service Connect published service overview provisioned by Part 3 Terraform deployment](../../screenshots/verified-cloud-console/exec_pattern_c_psc_service_attachment.png)
*Live Google Cloud Network Services Console verification after running `./deploy.sh && ./verify.sh`, showing the Private Service Connect service attachment (`Connected forwarding rules: 1`, `NAT IP addresses in use: 1`, `Accept manually`, producer NAT subnet `cymbal-patc-spoke-psc-nat-686975` in the Spoke VPC; `/28` CIDR shown in `PC-LIVE-01`).*
