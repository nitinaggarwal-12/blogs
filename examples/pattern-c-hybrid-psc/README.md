# Part 3 (Pattern C) — Runnable Pattern C Dynamic Hybrid Hub-and-Spoke & Zero-Downtime PSC Cutover

<!-- PRE-PUBLIC-RELEASE: replace cloudshell_git_repo targets with GoogleCloudPlatform/generative-ai at GA -->
**Public Mirror (Zero-Auth 1-Click):** [![Open in Cloud Shell](https://gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/nitinaggarwal-12/blogs&cloudshell_working_dir=examples/pattern-c-hybrid-psc)  
**Internal Org (`cloud-ai-fde`, run `gh auth login` once if prompted):** [![Open in Cloud Shell](https://gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/cloud-ai-fde/ge-blogs&cloudshell_working_dir=examples/pattern-c-hybrid-psc)

Self-contained, **zero-modification** deployment for [Blog 4: Pattern C — Dynamic Hybrid Hub-and-Spoke](../../blogs/pattern-c-hybrid-psc.md).

## What Gets Deployed
- **Two Isolated VPCs (Zero VPC Peering):** Central Hub VPC (`10.10.0.0/20`) and Enterprise Spoke VPC (`10.140.0.0/24`) — runs in a **single** GCP project by default (or pass `SPOKE_PROJECT_ID=<other-project>` for cross-project spokes).
- **Real Unidirectional Private Service Connect (PSC):** Spoke Serverless NEG → Regional Internal Application Load Balancer → `/28` PSC NAT Subnet & Producer Service Attachment (`ACCEPT_MANUAL`) → Hub PSC Consumer Endpoint.
- **Zero-Downtime Firestore Routing Table:** Named Firestore DB (`cymbal-hybrid-router-<id>`) + 3 authenticated Cloud Run Gen2 services (`hub-router`, `shared-pool`, `enterprise-spoke`).

## Quickstart (Zero Code Edits)

```bash
./deploy.sh    # Auto-detects active gcloud project, builds image, provisions VPC/PSC + Cloud Run (~4 min)
./verify.sh    # Proves BEFORE (shared_pool) -> atomic Firestore CAS promotion -> AFTER (enterprise_spoke)
./destroy.sh   # Cleanly removes all billable resources
```

## Live Google Cloud Console Execution Proof

![Live Google Cloud Private Service Connect published service overview provisioned by Blog 4 Terraform deployment](../../screenshots/verified-cloud-console/exec_pattern_c_psc_service_attachment.png)
*Live Google Cloud Network Services Console verification after running `./deploy.sh && ./verify.sh`, showing the Private Service Connect service attachment (`Connected forwarding rules: 1`, `NAT IP addresses in use: 1`, `Accept manually`, `/28` NAT subnet).*
