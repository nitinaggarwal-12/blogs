#!/usr/bin/env node
/**
 * Builds `slides/pattern-c-runbook.pptx` (26 slides, LAYOUT_16x9, 10.0" x 5.625")
 * using the Dossier / Gate-Divider runbook layout (matching Pattern B's
 * centered cover card, 3 full-bleed phase gate dividers, and top 3-column bento
 * + bottom-left dark terminal + bottom-right exact 16:9 screenshot step layout)
 * styled in Pattern C's Teal palette (#0F766E / #115E59 / #F0FDFA).
 *
 * Includes a dedicated Slide 2 Hub-to-Spoke Resource Map & Starter Scope table
 * and 21 executable, in-order steps (teardown last) backed exclusively by
 * genuine, provenance-verified 2880x1620 screenshots from:
 *   - screenshots/verified-runbooks/pattern-c-hybrid-psc/shots/
 *   - screenshots/verified-runbooks/pattern-c-live-proofs/shots/
 *
 * Usage:
 *   node scripts/build_pattern_c_runbook.mjs [--brief-out /abs/path/brief.json]
 */
import fs from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, "..");
const require = createRequire(import.meta.url);
const PptxGenJS = require(path.join(REPO_ROOT, "node_modules/pptxgenjs"));

let briefOut = "";
for (let i = 2; i < process.argv.length; i++) {
  if (process.argv[i] === "--brief-out" && process.argv[i + 1]) {
    briefOut = process.argv[++i];
  }
}

const CFG = {
  slug: "pattern-c-hybrid-psc",
  outRel: "slides/pattern-c-runbook.pptx",
  gslidesId: "1piL3lTsyaAZWIQWDvj1t70vJCJGE6P73tvuYXt-lEk4",
  title: "Pattern C: Hybrid Bridge - Runbook",
  footer: "Google Cloud · Pattern C: Hybrid Bridge - Runbook",
  accent: "0F766E",       // Teal 700
  accentDark: "115E59",   // Teal 800
  accentTint: "F0FDFA",   // Teal 50
  accentBorder: "99F6E4", // Teal 200
  accentLight: "CCFBF1",  // Teal 100
  accentSoft: "5EEAD4",   // Teal 300
  pillDarkBg: "042F2E",   // Teal 950
};

const INK = "0F172A";
const SLATE = "334155";
const MUTED = "64748B";
const SURFACE = "F8FAFC";
const BORDER = "CBD5E1";

const RB_SHOTS = path.join(REPO_ROOT, "screenshots/verified-runbooks/pattern-c-hybrid-psc/shots");
const LP_SHOTS = path.join(REPO_ROOT, "screenshots/verified-runbooks/pattern-c-live-proofs/shots");

const CS_PUBLIC =
  "https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/nitinaggarwal-12/blogs&cloudshell_working_dir=examples/pattern-c-hybrid-psc";
const CS_ORG =
  "https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/cloud-ai-fde/ge-blogs&cloudshell_working_dir=examples/pattern-c-hybrid-psc";

// NOTE: Speaker notes are written in natural spoken English (3+ distinct paragraphs,
// >= 440 chars, >= 1 contraction per slide, zero underscores/asterisks/em-dashes,
// zero filler words, zero structural labels like "Slide N" or "Part N") so
// sync_ws_slides_and_notes_360.build_humanized_deck_notes is strictly idempotent
// and never injects padding boilerplate or strips code identifiers.
const STEPS = [
  // ---- GATE 1: Steps 01-08 (Setup, Terraform & Hardened Deploy) ----
  {
    stepNum: "01",
    pill: "SETUP",
    phase: "SIGN IN & PROJECT",
    title: "Step 01: Sign In to Cloud Console & Pick Project",
    shot: path.join(RB_SHOTS, "step_01_console_signin_project.png"),
    cmdLabel: "CONSOLE NAVIGATION",
    cmd: "Open Google Cloud Console\nand select a billing-enabled\nHub project.",
    cmdLinks: [
      { label: "console.cloud.google.com ↗", url: "https://console.cloud.google.com" },
    ],
    cards: [
      { h: "1. Sign In", b: "Open console.cloud.google.com in Chrome and select your billing-enabled Hub project." },
      { h: "2. Project Mode", b: "Default runs 2 VPCs in 1 project. Optional SPOKE_PROJECT_ID is not yet live-tested E2E." },
      { h: "3. Required IAM", b: "Owner, or Service Usage, Storage, Network, Run, Firestore, KMS, AR, Build, IAM/SA, Monitoring, Logs & Vertex." },
    ],
    notes: [
      "Let's start by opening the Google Cloud Console in Chrome and picking a project with billing enabled. The starter builds two isolated VPCs inside that single Hub project by default, with no VPC peering between them.",
      "You can also pass an optional spoke project variable for a two-project layout, though we haven't live-tested cross-project mode end to end yet. If you aren't using the Owner role, grant Service Usage, Compute Network, Cloud Run, Firestore, Cloud KMS, Artifact Registry, Cloud Build, Storage, Service Account Admin and User, Project IAM, Monitoring, Logs Viewer, and Vertex AI User roles.",
      "The screenshot shows our demo sandbox dashboard before deployment, including its prior sample spend and the legacy dashboard banner. Once your project is selected, we'll open Cloud Shell next.",
    ],
  },
  {
    stepNum: "02",
    pill: "SETUP",
    phase: "CLOUD SHELL AUTH",
    title: "Step 02: Launch Cloud Shell & Authenticate gcloud",
    shot: path.join(RB_SHOTS, "step_02_cloudshell_auth.png"),
    cmd: "# Skip login if already authed\ngcloud auth login\ngcloud config set project \\\n  \"YOUR_PROJECT_ID\"\ngcloud auth \\\n  print-identity-token | wc -c",
    cards: [
      { h: "1. Open Shell", b: "Click Activate Cloud Shell (>_) at top right, or visit shell.cloud.google.com." },
      { h: "2. Set Project", b: "Replace YOUR_PROJECT_ID in quotes. Skip gcloud auth login if Cloud Shell is already authed." },
      { h: "3. Check Token", b: "Confirm token exceeds 700 bytes. (Shot: post-clone shell captured Dec 14.)" },
    ],
    notes: [
      "Next, click the Activate Cloud Shell icon in the top right of the Console, or open shell.cloud.google.com directly. When Cloud Shell prompts you to authorize access, approve it so gcloud can issue tokens.",
      "If you're in a fresh local shell or an untrusted temporary Cloud Shell, run gcloud auth login first; otherwise skip straight to setting your active project in quotes. Check that your identity token prints more than 700 bytes so your caller identity is ready for authenticated Cloud Run calls.",
      "One quick transparency note on the screenshot: it's captured inside a previously cloned starter folder on December 14, so the file sizes shown differ slightly from the latest repo commit. You'll clone a fresh copy in the next step.",
    ],
  },
  {
    stepNum: "03",
    pill: "CLONE",
    phase: "CLONE STARTER",
    title: "Step 03: Clone the Starter Repo & Inspect Layout",
    shot: path.join(RB_SHOTS, "step_03_starter_repo_layout.png"),
    cmd: "GH=github.com/nitinaggarwal-12\ngit clone \"https://$GH/blogs\" \\\n  ~/blogs\ncd ~/blogs/examples\ncd pattern-c-hybrid-psc && ls",
    cmdLinks: [
      { label: "1-Click Cloud Shell (Public) ↗", url: CS_PUBLIC },
      { label: "Org Repo (gh auth login) ↗", url: CS_ORG },
    ],
    cards: [
      { h: "1. Clone or 1-Click", b: "Clone into ~/blogs, or use 1-click (check Trust repo to keep creds and Terraform state)." },
      { h: "2. Check Scripts", b: "Confirm deploy.sh, verify.sh, and destroy.sh sit beside README.md (H1 updated Dec 15)." },
      { h: "3. One Shared Image", b: "app/ builds one FastAPI image running hub router, shared pool, and spoke roles." },
    ],
    notes: [
      "Now let's pull down the Pattern C starter repository into ~/blogs and enter the starter folder. You can run the git clone block on the left, or click either Cloud Shell link right below it.",
      "Because neither repo is on Google's default allowlist, check Trust repo when prompted so Cloud Shell keeps your credentials and persistent home directory for Terraform state; the private cloud-ai-fde org repo also needs gh auth login once. Since 1-click clones into Cloud Shell's open folder instead of ~/blogs, later steps resolve the repo root with git rev-parse automatically.",
      "Inside, you'll find deploy.sh, verify.sh, destroy.sh, the terraform folder, and one FastAPI app directory shared by all three Cloud Run roles. The screenshot predates the December 15 README heading refresh, which replaced Zero-Downtime with Live PSC Route Flip.",
    ],
  },
  {
    stepNum: "04",
    pill: "PREREQS",
    phase: "TOOLING CHECK",
    title: "Step 04: Verify Python, CLI Tools & Packages",
    shot: path.join(RB_SHOTS, "step_04_install_prereqs.png"),
    cmd: "python3 --version\njq --version\ngcloud --version | head -n1\ncurl --version | head -n1\nterraform version\ncat app/requirements.txt",
    cards: [
      { h: "1. CLI Tooling", b: "Confirm python3 (3.12+), jq, gcloud, and curl are available on your PATH." },
      { h: "2. Terraform Check", b: "Needs 1.5.0+. If Cloud Shell prints a stub, deploy.sh installs 1.9.8 in ~/.local/bin." },
      { h: "3. App Packages", b: "9 deps (7 exact ==, 2 ranges): fastapi, httpx, firestore, kms & cryptography." },
    ],
    notes: [
      "Before touching infrastructure, let's check that Python 3.12 or newer, jq, gcloud, and curl are all ready in Cloud Shell. The screenshot shows Python, Terraform, jq, and the nine entries in requirements.txt, with seven exact pins and two version ranges.",
      "Pay attention to the Cloud KMS and cryptography packages alongside FastAPI, httpx, and Firestore. Those let the Hub Router sign asymmetric ES256 tenant context tokens and let backends verify them with the public key alone.",
      "If terraform version prints a Cloud Shell stub instead of a real version, don't worry. Our deploy script automatically downloads pinned Terraform 1.9.8 into your local bin folder, while the config itself requires 1.5.0 or higher.",
    ],
  },
  {
    stepNum: "05",
    pill: "TERRAFORM",
    phase: "IAC REVIEW",
    title: "Step 05: Review Dual-VPC, PSC NAT & Firestore IaC",
    shot: path.join(RB_SHOTS, "step_05_terraform_config.png"),
    cmd: "grep -nE \\\n  -e 'compute_network\"' \\\n  -e 'compute_subnetwork\"' \\\n  -e 'ip_cidr_range' \\\n  -e PRIVATE_SERVICE_CONNECT \\\n  -e ACCEPT_MANUAL \\\n  -e 'firestore_database\"' \\\n  terraform/main.tf",
    cards: [
      { h: "1. Two Isolated VPCs", b: "Hub subnet 10.10.0.0/20; Spoke app 10.140.0.0/24 & proxy 10.140.2.0/24. Zero peering." },
      { h: "2. /28 PSC Bridge", b: "Spoke NAT subnet 10.140.10.0/28 with PRIVATE_SERVICE_CONNECT and ACCEPT_MANUAL." },
      { h: "3. Routing Database", b: "Named Firestore DB stores versioned tenant_routes docs for atomic route flips." },
    ],
    notes: [
      "Let's inspect the core network and routing blocks inside terraform/main.tf using a pattern-based grep command. Unlike fixed line numbers, this search stays accurate even after future edits to the file.",
      "You'll see two separate VPCs with zero peering resources: the Hub subnet at 10.10.0.0/20, and the Spoke app, regional managed proxy, and /28 Private Service Connect NAT subnets in the 10.140 range.",
      "You'll also spot the manual-accept service attachment and the named Firestore database that stores versioned tenant routes. The screenshot shows a formatted HCL excerpt from December 14 omitting the proxy subnet and network headers; your grep prints all 13 matching lines.",
    ],
  },
  {
    stepNum: "06",
    pill: "TERRAFORM",
    phase: "IAC VALIDATION",
    title: "Step 06: Initialize & Validate Terraform Config",
    shot: path.join(RB_SHOTS, "step_06_terraform_validate.png"),
    cmd: "P=\"$HOME/.local/bin\"\nexport PATH=\"$P:$PATH\"\nterraform -chdir=terraform \\\n  init\nterraform -chdir=terraform \\\n  validate",
    cards: [
      { h: "1. Stub Fallback", b: "If Terraform is still a Cloud Shell stub, skip to Step 07 so deploy.sh installs 1.9.8." },
      { h: "2. Dual Providers", b: "init loads the default Hub provider and aliased google.spoke provider (plus random/time)." },
      { h: "3. Valid Graph", b: "Confirm 'Success! The configuration is valid.' (Shot shows filtered summary lines.)" },
    ],
    notes: [
      "Now let's initialize and validate the Terraform configuration before creating any cloud resources. Prepending your local bin directory to PATH ensures Cloud Shell finds a previously installed Terraform binary.",
      "If your shell still shows the built-in Terraform stub, just skip ahead to Step 07 because deploy.sh installs version 1.9.8 before running init and apply. Otherwise, init pulls the Google, aliased spoke, random, and time providers.",
      "Confirm the output reports that the configuration is valid. The screenshot shows the filtered summary lines in plain white text rather than the full provider download log.",
    ],
  },
  {
    stepNum: "07",
    pill: "DEPLOY",
    phase: "HARDENED DEPLOY",
    title: "Step 07: Deploy the Hardened Stack (./deploy.sh)",
    shot: path.join(RB_SHOTS, "step_07_live_deploy.png"),
    cmd: "STRICT_JWT_TENANT_BINDING=1 \\\nKMS_PROTECTION_LEVEL=HSM \\\nENABLE_LIVE_GEMINI=1 \\\nENABLE_MONITORING_ALERTS=1 \\\n./deploy.sh",
    cards: [
      { h: "1. Hardened Flags", b: "Pass all 4 flags (51 resources) so Steps 16, 19 & 20 pass. Bare uses SOFTWARE KMS (39)." },
      { h: "2. Four Stages", b: "Enables APIs, creates AR repo, builds shared image, and applies VPCs, PSC, KMS, DB & Run." },
      { h: "3. Check Outputs", b: "Shot: 8 of 9 outputs & 7 of 51 state lines. SAs must set ALERT_NOTIFICATION_EMAIL (else 50)." },
    ],
    notes: [
      "Here's the key deployment step. Run deploy.sh with all four hardened flags enabled so you get strict JWT tenant binding, a hardware Cloud KMS ES256 key, live Gemini inference, and the Cloud Monitoring 5xx alert policy.",
      "If you run bare deploy.sh instead, it uses sandbox defaults with software KMS and 39 resources, which means the strict-JWT refusals in Step 16, the Step 19 evaluation, and the Step 20 HSM check won't pass. When running as a service account, also pass an alert notification email variable, otherwise Terraform creates 50 resources without a channel and Step 19 gate E1 fails.",
      "The script runs four stages: enable APIs, create the Artifact Registry repo, build the shared container image, and apply Terraform. Note that the screenshot shows eight of the nine Terraform outputs and a 7-line excerpt of the 51 state resources after apply finished.",
    ],
  },
  {
    stepNum: "08",
    pill: "HUB IAM",
    phase: "HUB SECURITY",
    title: "Step 08: Inspect Hub Router Security & Service List",
    shot: path.join(RB_SHOTS, "step_08_cloudrun_hybrid_services.png"),
    cmd: "F='metadata.name~^cymbal-ws4-'\ngcloud run services list \\\n  --region=us-central1 \\\n  --filter=\"$F\"\n\n# Console: Cloud Run ->\n# hub-router-* -> Security",
    cards: [
      { h: "1. Hub Security Tab", b: "Shot shows cymbal-ws4-hub-router-* Security tab with Require authentication enabled." },
      { h: "2. List All 3", b: "Run the gcloud filter to list hub-router, pool, and spoke (all Gen2; spoke concurrency=1)." },
      { h: "3. Role Split", b: "Hub verifies caller OIDC and mints signed ctx+jwt; Pool and Spoke verify it." },
    ],
    notes: [
      "Once Terraform finishes, let's verify the Hub Router's authentication posture in the Cloud Run Console and list all three deployed services with gcloud. The screenshot focuses on the Hub Router's Security tab.",
      "Confirm Require authentication is selected and that the Hub Router runs as its own dedicated service account. Unlike the backends, the Hub Router validates the caller's OIDC token and mints the signed ES256 tenant context envelope.",
      "Running the gcloud command on the left lists the Hub Router, Shared Pool, and Enterprise Spoke together. All three use Cloud Run second-generation execution, and Terraform sets spoke concurrency to one request per instance.",
    ],
  },

  // ---- GATE 2: Steps 09-16 (PSC Bridge, Route Flip & Refusal Proofs) ----
  {
    stepNum: "09",
    pill: "PSC",
    phase: "PSC ATTACHMENT",
    title: "Step 09: Inspect PSC Published Service Attachment",
    shot: path.join(RB_SHOTS, "step_09_psc_service_attachment.png"),
    cmdLabel: "CONSOLE NAVIGATION",
    cmd: "Console -> Network Services\n-> Private Service Connect\n-> Published services\n-> cymbal-patc-spoke-psc-*",
    cards: [
      { h: "1. Manual Accept", b: "Confirm Accept manually and Connected forwarding rules = 1 (NAT IP in use: 1)." },
      { h: "2. Producer NAT", b: "Shows subnet cymbal-patc-spoke-psc-nat-*; Step 10 prints its /28 CIDR and accept list." },
      { h: "3. Prod Setting", b: "Connection reconciliation is Disabled here; set reconcile_connections = true in prod." },
    ],
    notes: [
      "Now let's open Network Services, Private Service Connect, and Published services to inspect the spoke's service attachment. You should see one connected forwarding rule and one NAT IP address in use.",
      "The connection preference is set to Accept manually, so unapproved projects can't attach to your spoke. Notice the console shows the producer NAT subnet name here, and we'll verify its exact /28 CIDR and accept list in the very next step.",
      "Also note that connection reconciliation is disabled in this starter config. Before moving to production, enable reconcile connections so removing a project from the accept list drops its existing endpoint right away.",
    ],
  },
  {
    stepNum: "10",
    pill: "NETWORK",
    phase: "TWO-VPC PROOF",
    title: "Step 10: Verify Two VPCs, CIDRs & Zero Peerings",
    shot: path.join(LP_SHOTS, "p3_live_network_two_vpcs_one_way_psc.png"),
    cmd: "R=us-central1\ngcloud compute networks \\\n  subnets list --regions=$R\ngcloud compute networks \\\n  peerings list\ngcloud compute \\\n  forwarding-rules list \\\n  --regions=$R\ngcloud compute \\\n  service-attachments list \\\n  --regions=$R --format=yaml",
    cards: [
      { h: "1. Exact CIDRs", b: "Hub 10.10.0.0/20; Spoke 10.140.0.0/24 app, 10.140.2.0/24 proxy, 10.140.10.0/28 NAT." },
      { h: "2. Zero Peering", b: "VPC peerings = 0, so Hub and Spoke stay isolated with no transitive routing." },
      { h: "3. One-Way PSC", b: "Hub endpoint 10.10.0.2 connects to ACCEPT_MANUAL attachment (limit 10, ACCEPTED)." },
    ],
    notes: [
      "Here's the live network proof showing both VPCs side by side in Cloud Shell. The Hub VPC holds 10.10.0.0/20, while the Spoke VPC holds its app, regional managed proxy, and /28 Private Service Connect NAT subnets.",
      "Look at the peering count: it's zero. Traffic crosses strictly from the Hub consumer endpoint at 10.10.0.2 into the Spoke service attachment, which lists an explicit accept-list limit of 10 and status ACCEPTED.",
      "Because Private Service Connect is unidirectional, a spoke can't initiate connections back into the Hub VPC. The screenshot formats those live gcloud outputs with capture-script labels; running the four commands on the left prints the full raw tables and service-attachment YAML including the accept list.",
    ],
  },
  {
    stepNum: "11",
    pill: "HUB VPC",
    phase: "CONSOLE VPC CHECK",
    title: "Step 11: Inspect Hub VPC Overview in Console",
    shot: path.join(RB_SHOTS, "step_12_hub_vpc_before.png"),
    cmdLabel: "CONSOLE NAVIGATION",
    cmd: "Console -> VPC network\n-> VPC networks\n-> cymbal-patc-hub-vpc-*\n(Open Subnets & Peering tabs)",
    cards: [
      { h: "1. Overview Tab", b: "Confirms custom subnet mode, regional dynamic routing, and MTU 1460 on the Hub VPC." },
      { h: "2. Subnets & Peering", b: "Click Subnets for 10.10.0.0/20 and VPC network peering to confirm 0 peerings in UI." },
      { h: "3. Spoke Parity", b: "Open cymbal-patc-spoke-vpc-* in the same project to view its 3 subnets (shown in Step 10)." },
    ],
    notes: [
      "If you'd like to cross-check the network in the Console, open VPC networks and click your Hub VPC. The screenshot shows its Overview tab with custom subnet creation, regional dynamic routing, and an MTU of 1460.",
      "Because the Overview tab doesn't list IP ranges or peerings, click the Subnets tab to inspect 10.10.0.0/20 and the peering tab to confirm zero peerings. You can inspect the Spoke VPC in the same project right beside it.",
      "Remember that in the full Hybrid Bridge design, managed APIs like Gemini platform Memory Bank are reached over VPC Service Controls rather than hosted inside a Spoke VPC. This starter keeps the spoke focused on the private Cloud Run backend.",
    ],
  },
  {
    stepNum: "12",
    pill: "SIMULATION",
    phase: "IN-MEMORY SUITE",
    title: "Step 12: Run In-Memory Tier Migration Suite (4/4)",
    shot: path.join(RB_SHOTS, "step_10_migration_unit_tests.png"),
    cmd: "(\ncd \"$(git rev-parse \\\n  --show-toplevel)\"\ncd pattern-c-hybrid-psc\nD=zero-downtime-tier-upgrade\ncd \"${D}-suite\"\npython3 -B \\\n  run_tier_migration_suite.py\n)",
    cards: [
      { h: "1. Local Only", b: "In-memory simulation on reference code; does not call your deployed Cloud Run stack." },
      { h: "2. 3-Phase Model", b: "Simulates routing (4k vs 8k budgets) and a 3-phase cutover (blog covers 6 phases)." },
      { h: "3. 403 vs Live 404", b: "Test 4 returns HTTP 403 for a missing route; the live starter returns HTTP 404." },
    ],
    notes: [
      "Before flipping a live route, let's run the local tier migration suite inside a subshell rooted via git rev-parse. That way it works for both manual and 1-click clones without changing your current working directory, printing five pass lines across tests 1A, 1B, 2, 3, and 4.",
      "Keep in mind this script is an in-memory simulation against reference policy code, not a call to your deployed stack. It walks through a simplified three-phase model, whereas the companion blog documents the full six-phase production promotion blueprint.",
      "Notice one important distinction on test four: the in-memory suite returns HTTP 403 for a missing tenant route, while the live FastAPI starter returns HTTP 404 when a Firestore route document doesn't exist.",
    ],
  },
  {
    stepNum: "13",
    pill: "VERIFY",
    phase: "LIVE ROUTE FLIP",
    title: "Step 13: Run Live ./verify.sh (Pool to Spoke Flip)",
    shot: path.join(RB_SHOTS, "step_11_live_verify.png"),
    cmd: "cd \"$(git rev-parse \\\n  --show-toplevel)/examples\"\ncd pattern-c-hybrid-psc\n./verify.sh",
    cards: [
      { h: "1. Before & Flip", b: "Resets retailstream to shared_pool, calls Hub URL, then promotes via Firestore CAS." },
      { h: "2. Phase 4 Only", b: "Returns ATOMIC_CUTOVER only (no data migration); 1 shared demo spoke, HTTP to 10.10.0.2." },
      { h: "3. 10-Turn Sample", b: "10 sequential turns from 1 client (not a load test). Fresh run ends at v5; shot is v9." },
    ],
    notes: [
      "Now let's run verify.sh from the starter directory to test the live route flip. It first resets retailstream to the shared pool, runs a turn, posts the promote call, and confirms the same Hub URL now reaches the spoke over Private Service Connect.",
      "Test four then resets again and sends ten sequential turns from a single client, posting the promote after three turns finish (turn four is already in flight, so four hit pool and six hit spoke). It's a small sequential continuity check, not a concurrent load test, and it runs only the atomic route flip with no data migration.",
      "A fresh first run ends at route version 5 after the two resets and two promotes. The screenshot shows a filtered excerpt from a later re-run ending at version 9.",
    ],
  },
  {
    stepNum: "14",
    pill: "CUTOVER",
    phase: "PSC TRANSPORT PROOF",
    title: "Step 14: Confirm PSC Transport & 10/10 Continuity",
    shot: path.join(LP_SHOTS, "p3_live_before_promote_after_and_continuity.png"),
    cmdLabel: "LOGS EXPLORER QUERY (LQL)",
    cmd: "-- Console -> Logging ->\n-- Logs Explorer (use --):\nresource.labels.service_name\n  =~ \"^cymbal-ws4-hub-router-\"",
    cards: [
      { h: "1. Transport Switch", b: "BEFORE: Cloud Run HTTPS (pool). AFTER: PSC L7 ILB to 10.10.0.2 (spoke)." },
      { h: "2. Shared Demo Spoke", b: "Both retailstream and finvault hit 10.10.0.2 here; prod assigns 1 spoke per tenant." },
      { h: "3. 10/10 HTTP 200", b: "Re-run (v18-v21): pool 4, spoke 6 (turn 4 in flight). LQL uses =~ and -- comments." },
    ],
    notes: [
      "This formatted live Cloud Shell capture (from a later re-run at route versions 18 through 21) summarizes the HTTP responses. Before promotion, retailstream runs on the shared pool over authenticated Cloud Run HTTPS; after the atomic cutover, it lands on the enterprise spoke via 10.10.0.2, with turn four already in flight during the flip.",
      "You'll notice finvault also points to 10.10.0.2 because this starter provisions one shared demo spoke over plain HTTP. In production, each enterprise tenant gets its own spoke, private Cloud DNS HTTPS with frontend mutual TLS or a Hub workload JWT, and a tenant match check.",
      "To inspect matching Cloud Run request logs and httpx dispatch lines in Logs Explorer, paste the query on the left. Logging Query Language uses double-dash comments and the regex operator rather than an equals sign with a wildcard.",
    ],
  },
  {
    stepNum: "15",
    pill: "FIRESTORE",
    phase: "ROUTING RECORD",
    title: "Step 15: Inspect Firestore Routing Record",
    shot: path.join(RB_SHOTS, "step_13_firestore_cutover.png"),
    cmdLabel: "CONSOLE NAVIGATION",
    cmd: "Console -> Firestore\n-> Databases\n-> cymbal-hybrid-router-*\n-> tenant_routes\n-> retailstream",
    cards: [
      { h: "1. Promoted State", b: "Verify tier=ENTERPRISE, PATTERN_C_HYBRID_PSC_SPOKE, and ACTIVE_SPOKE." },
      { h: "2. URL vs PSC IP", b: "target_url holds the run.app OIDC audience; Hub dials psc_endpoint (10.10.0.2)." },
      { h: "3. Version & Rollback", b: "Earlier shot shows v2 (fresh run: v5). Prod rollback bumps epoch and reconciles writes." },
    ],
    notes: [
      "Let's open Firestore in the Console and look at the retailstream document inside the tenant routes collection. You'll see tier set to ENTERPRISE, the hybrid PSC spoke topology, and status set to active spoke.",
      "Don't be surprised that target URL still stores the spoke's run.app address. The Hub Router uses that URL as the OIDC audience and allow-list key while dialing the private PSC endpoint at 10.10.0.2.",
      "This screenshot comes from an earlier capture at route version 2, whereas a fresh verify.sh run lands on version 5. Also note that in production, rolling back after live spoke writes requires advancing to a new epoch and reconciling those writes first.",
    ],
  },
  {
    stepNum: "16",
    pill: "REFUSALS",
    phase: "6/6 REFUSAL PROOF",
    title: "Step 16: Verify 6/6 Refused Requests & Spoke 404",
    shot: path.join(LP_SHOTS, "p3_live_refused_requests.png"),
    cmd: "F='metadata.name~^cymbal-ws4-'\nU=$(gcloud run services list \\\n  --region=us-central1 \\\n  --filter=\"${F}spoke-\" \\\n  --limit=1 \\\n  --format='value(status.url)')\ncurl -s -o /dev/null \\\n  -w \"%{http_code}\\n\" \\\n  \"${U}/health\" # Expect: 404\n# Hub probes run in Step 19",
    cards: [
      { h: "1. Four HTTP 403s", b: "Blocks missing token, spoofed body tenant, unmapped caller, and tenant->pool direct." },
      { h: "2. Pool HTTP 401", b: "Operator calling pool directly without signed ctx+jwt is rejected (Malformed ES256)." },
      { h: "3. Spoke HTTP 404", b: "Public spoke run.app returns 404 (internal ILB ingress); valid Hub turn returns 200." },
    ],
    notes: [
      "Here's where we verify that every unauthorized path fails closed on the hardened stack. Four calls return HTTP 403: no bearer token, a retailstream caller spoofing finvault in the body, a signed-in caller with no tenant mapping, and a tenant calling the pool directly.",
      "When the deploying operator calls the pool directly without a signed tenant context header, the pool app rejects it with HTTP 401. And calling the spoke's public run.app URL returns HTTP 404 because ingress uses internal-and-cloud-load-balancing, which blocks direct public run.app calls (tighten to internal-only in production to exclude external ALBs too).",
      "Meanwhile, the same retailstream caller asking for its own tenant through the Hub receives HTTP 200. The command on the left runs the public-spoke 404 probe (1 of 6); Step 19 automates the unauthenticated, forged-JWT, unmapped-caller, and body-spoof probes, while the two direct-pool checks use standalone curl calls and the screenshot shows a formatted live capture of all six.",
    ],
  },

  // ---- GATE 3: Steps 17-21 (Backend IAM, Evals, KMS & Teardown) ----
  {
    stepNum: "17",
    pill: "POOL IAM",
    phase: "BACKEND SECURITY",
    title: "Step 17: Inspect Shared Pool Backend Security",
    shot: path.join(RB_SHOTS, "step_16_shared_pool_backend.png"),
    cmd: "F='metadata.name~^cymbal-ws4-'\nM='value(metadata.name)'\nS=$(gcloud run services list \\\n  --region=us-central1 \\\n  --filter=\"${F}pool-\" \\\n  --limit=1 --format=\"$M\")\ngcloud run services \\\n  get-iam-policy \"$S\" \\\n  --region=us-central1",
    cards: [
      { h: "1. Auth Required", b: "Security tab confirms Require authentication is enabled on the shared pool service." },
      { h: "2. Shared Backend SA", b: "Pool & Spoke share cymbal-hyb-bkn-*: KMS publicKeyViewer only (+ aiplatform.user)." },
      { h: "3. Invoker IAM Note", b: "Terraform grants Hub Router; deploy.sh also grants operator (revoke operator in prod)." },
    ],
    notes: [
      "Now let's inspect the Shared Pool service's Security tab in Cloud Run. It confirms Require authentication is active, blocking anonymous callers at the Cloud Run edge (note ingress defaults to all traffic in sandbox mode).",
      "In single-project mode, both the Shared Pool and the Enterprise Spoke run under the same backend service account. On Cloud KMS it holds only public key viewer access, plus Vertex AI User on the project when live Gemini is enabled; passing a separate spoke project creates a dedicated spoke service account.",
      "Be accurate about invoker IAM: Terraform grants Cloud Run invoker to the Hub Router, and deploy.sh also grants it to the deploying operator for testing, which is why the operator reached the pool's 401 check in Step 16. Revoke operator invoker access in production, and run get-iam-policy to inspect bindings since this tab doesn't list them.",
    ],
  },
  {
    stepNum: "18",
    pill: "LOCAL EVALS",
    phase: "UNIT & AEF CORE",
    title: "Step 18: Run Local Unit & AEF Core Checks",
    shot: path.join(RB_SHOTS, "step_18_evals_and_gates.png"),
    cmd: "cd \"$(git rev-parse \\\n  --show-toplevel)\"\nT=test_runnable_blog_examples\npython3 -B -m unittest \\\n  \"tests/${T}.py\"\nE=run_agentic_eval_framework\npython3 -B \"scripts/${E}.py\" \\\n  --mode core",
    cards: [
      { h: "1. Starter Tests", b: "Checks ctx+jwt forwarding, OIDC verification, and non-root container configs (8/8)." },
      { h: "2. In-Process AEF", b: "Replays 24 trajectories x5 and 22 red-team probes on local reference policy code." },
      { h: "3. Live /health Note", b: "Only the shot's final /health curl is live (4 of 5 OWASP headers shown). Step 19 is live." },
    ],
    notes: [
      "Switch to the repo root with git rev-parse and run the starter unit test suite plus the Agentic Evaluation Framework in core mode. Both checks run locally inside Cloud Shell and don't call your deployed Cloud Run services or a live model.",
      "The unit tests cover context token forwarding, OIDC checks, and non-root Dockerfiles. Core mode replays 24 scripted trajectories five times and 22 red-team probes against the repository's reference policy code and an ephemeral local loopback server.",
      "The final block in the screenshot is a separate live curl against the Hub's health endpoint, showing four of the five OWASP response headers with permissions-policy omitted from that excerpt. Live end-to-end evaluations run next in Step 19.",
    ],
  },
  {
    stepNum: "19",
    pill: "LIVE EVALS",
    phase: "E1-E5 SCORECARD",
    title: "Step 19: Run Live E1-E5 Production Evals",
    shot: path.join(RB_SHOTS, "step_20_live_prod_eval_scorecard.png"),
    cmd: "cd \"$(git rev-parse \\\n  --show-toplevel)\"\nS=eval_live_deployment.py\npython3 -B \"scripts/$S\" \\\n  --stack \\\n  pattern-c-hybrid-psc \\\n  --require-prod-posture \\\n  --allow-sandbox-ingress \\\n  --with-llm-judge",
    cards: [
      { h: "1. E1-E2 Posture", b: "Requires Step 07 flags: checks OWASP 5/5, strict JWT spoof 403, HSM & PSC routing." },
      { h: "2. E3-E4 Scope", b: "E3 measures n=5 samples (shot predates thinkingLevel=LOW). E4 scans reply for SSN regex." },
      { h: "3. E5 LLM Judge", b: "Calls gemini-3.1-pro-preview (falls back to gemini-3.5-flash-lite if unavailable)." },
    ],
    notes: [
      "Still from the repo root, let's run the live deployment evaluator with production posture and the LLM judge enabled. This requires all four hardened flags from Step 07 (plus an alert email if running as a service account), otherwise E1 fails and E5 is skipped.",
      "Keep the exact scope of each gate in mind. E3 collects five live samples, so p95 equals the slowest sample, and this December 14 screenshot predates the later switch to low thinking level. E4 runs an SSN regex check on the model reply rather than querying Cloud Run audit logs.",
      "E5 requests Gemini 3.1 Pro Preview as an orthogonal judge and falls back to Gemini 3.5 Flash Lite if that endpoint is unavailable. Notice we run this before teardown so your stack is still live.",
    ],
  },
  {
    stepNum: "20",
    pill: "KMS & IAM",
    phase: "SIGNING CUSTODY",
    title: "Step 20: Verify KMS HSM Key, IAM & Hub Posture",
    shot: path.join(LP_SHOTS, "p3_live_kms_signing_key_and_iam.png"),
    cmd: "PATH=\"$HOME/.local/bin:$PATH\"\ncd \"$(git rev-parse \\\n  --show-toplevel)/examples\"\ncd pattern-c-hybrid-psc\nKV=$(terraform \\\n  -chdir=terraform output \\\n  -raw kms_signing_key_version)\nK=\"${KV%/cryptoKeyVersions/*}\"\ngcloud kms keys \\\n  get-iam-policy \"$K\"",
    cards: [
      { h: "1. FIPS 140-2 L3 HSM", b: "ctx-jwt-es256-hsm uses EC_SIGN_P256_SHA256, protection HSM, state ENABLED." },
      { h: "2. Split Key IAM", b: "On KMS, Hub SA holds signerVerifier; Pool & Spoke SA holds publicKeyViewer only." },
      { h: "3. /health & Alerts", b: "strict_jwt_tenant_binding & route_spoke_via_psc = true. Check 5xx alert in Console." },
    ],
    notes: [
      "Now let's verify asymmetric key custody and live Hub posture in one view. Prepending your local bin folder to PATH ensures terraform works even if you skipped Step 06; the formatted screenshot shows our Cloud KMS key version using ECDSA P-256 SHA-256 at FIPS 140-2 Level 3 HSM protection, in the ENABLED state.",
      "Under the key's IAM policy, only the Hub Router service account holds signerVerifier, while the backend service account used by Pool and Spoke holds publicKeyViewer alone. Neither backend can forge a tenant context token; you can also run gcloud kms keys versions describe on KV to inspect version metadata.",
      "The Hub health block also confirms strict JWT tenant binding, PSC routing, live Gemini, and sandbox-open Hub ingress. Open Console, Monitoring, and Alerting separately to verify your 5xx alert policy and email channel, since that screen isn't shown here.",
    ],
  },
  {
    stepNum: "21",
    pill: "TEARDOWN",
    phase: "CLEANUP & NEXT",
    title: "Step 21: Tear Down Stack & Next Steps",
    shot: path.join(RB_SHOTS, "step_19_destroy_and_troubleshoot.png"),
    cmd: "PATH=\"$HOME/.local/bin:$PATH\"\ncd \"$(git rev-parse \\\n  --show-toplevel)/examples\"\ncd pattern-c-hybrid-psc\nKV=$(terraform \\\n  -chdir=terraform output \\\n  -raw kms_signing_key_version)\n./destroy.sh\ngcloud kms keys versions \\\n  describe \"$KV\"",
    cards: [
      { h: "1. KMS & AR Cleanup", b: "Auto-schedules KMS v1 destruction (billed during 30d wait until DESTROYED). AR repo stays." },
      { h: "2. Common Fixes", b: "404 missing tenant -> seed tenant_routes. 403 -> JWT/IAM mismatch. PSC -> accept list." },
      { h: "3. Next in Series", b: "Next: Pattern B (Silo, upcoming) or Decision Guide. Shot shows destroy.sh via cat." },
    ],
    notes: [
      "Last, once you've finished every check, we'll save the KMS key version path before clearing state, then run destroy.sh with auto-approve to remove the Cloud Run services, PSC endpoint, service attachment, load balancer, VPCs, and Firestore database. Pass your spoke project ID too if you deployed across two projects.",
      "Terraform automatically schedules the KMS key version for destruction, which you confirm with the describe command right after. It stays billed during the default 30-day wait until it reaches DESTROYED, after which you can optionally delete the version, key, and key ring; also delete the cymbal-ge-examples Artifact Registry repo manually if unused. The screenshot shows an earlier cat of destroy.sh rather than a live destroy run.",
      "If you hit issues earlier, HTTP 404 means a missing tenant route, while HTTP 403 signals a JWT claim mismatch or IAM denial. From here, continue to Pattern B Dedicated Silo for strict sovereign isolation, or open the companion Decision Guide. Thanks for watching.",
    ],
  },
];

const DIVIDERS = {
  0: {
    gate: "GATE 01 OF 03",
    title: "Phase 1: Setup, Terraform & Hardened Deploy",
    sub: "Steps 01-08: Console, Cloud Shell, starter clone, dual-VPC IaC, and 51-resource deploy.",
    notes: [
      "Welcome to Gate one of our Pattern C Hybrid Bridge runbook. Over the next eight steps, you'll sign into Google Cloud, clone the starter, inspect the dual-VPC Terraform config, and deploy the hardened stack.",
      "We'll pass all four opt-in flags on deploy.sh so strict JWT tenant binding, Cloud KMS HSM signing, live Gemini, and the 5xx alert policy are all active from the start.",
      "Keep an eye on the Hub Router's Security tab at the end of this phase. Once all three Cloud Run services are up, we'll move into the live Private Service Connect checks.",
    ],
  },
  8: {
    gate: "GATE 02 OF 03",
    title: "Phase 2: PSC Bridge, Route Flip & Refusals",
    sub: "Steps 09-16: One-way PSC, zero peerings, live route flip, Firestore, and 6/6 refusals.",
    notes: [
      "We've reached Gate two, where we prove network isolation, live tier promotion, and fail-closed access control. First you'll verify the Private Service Connect attachment, every subnet CIDR, and zero VPC peerings.",
      "Next you'll run the local in-memory migration simulation, followed by verify.sh against your live Hub Router. We'll watch retailstream move from the shared pool to the private spoke over 10.10.0.2 across ten sequential turns.",
      "We'll close this phase by inspecting the Firestore routing document and confirming six out of six unauthorized requests are refused, including HTTP 404 on the spoke's public URL.",
    ],
  },
  16: {
    gate: "GATE 03 OF 03",
    title: "Phase 3: Backend IAM, Evals, KMS & Teardown",
    sub: "Steps 17-21: Pool IAM, local & live E1-E5 evals, KMS HSM custody, and cleanup.",
    notes: [
      "Welcome to Gate three, our final verification and cleanup phase. You'll inspect the Shared Pool's IAM settings, run the local unit and evaluation suites, and execute the live E1 through E5 scorecard.",
      "Then you'll verify Cloud KMS HSM key custody and the Hub health posture to confirm only the Hub Router can sign tenant context tokens. Every check runs while the stack is still online.",
      "Finally, Step 21 walks through teardown last so you don't delete resources early, and verifies the HSM key version enters scheduled destruction for its 30-day wait window.",
    ],
  },
};

function addFooter(slide, slideNum, total, leftX = 0.30, rightEdge = 9.70) {
  slide.addText(CFG.footer, {
    x: leftX, y: 5.30, w: 7.40 - leftX, h: 0.24,
    fontFace: "Arial", fontSize: 8.5, color: MUTED, valign: "middle", margin: 0,
  });
  slide.addText(`${String(slideNum).padStart(2, "0")} / ${total}`, {
    x: rightEdge - 1.15, y: 5.30, w: 1.15, h: 0.24, align: "right",
    fontFace: "Arial", fontSize: 8.5, bold: true, color: CFG.accent, valign: "middle", margin: 0,
  });
}

function sanitizeAndVerifyPptx(outPptx) {
  execFileSync(
    "python3",
    [
      "-B",
      "-c",
      `
import os, re, sys, zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

p = Path(${JSON.stringify(outPptx)})
NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
for pr, ur in [("a","http://schemas.openxmlformats.org/drawingml/2006/main"),("r","http://schemas.openxmlformats.org/officeDocument/2006/relationships"),("p",NS_P)]:
    ET.register_namespace(pr, ur)

with zipfile.ZipFile(p, "r") as zf:
    files = {n: zf.read(n) for n in zf.namelist()}

cur_user = os.environ.get("USER", "").strip()
for sname in sorted(k for k in files if re.match(r"^ppt/slides/slide\\d+\\.xml$", k)):
    root = ET.fromstring(files[sname])
    nid = 1
    for el in root.iter(f"{{{NS_P}}}cNvPr"):
        el.attrib["id"] = str(nid); nid += 1
        for attr in ("descr", "name", "title"):
            val = el.attrib.get(attr)
            if val and ("/usr/local/" in val or "/home/" in val or (cur_user and cur_user in val)):
                el.attrib[attr] = "Verified live runbook screenshot" if attr == "descr" else f"Image {nid-1}"
    files[sname] = ET.tostring(root, xml_declaration=True, encoding="UTF-8")

if "docProps/core.xml" in files:
    ct = files["docProps/core.xml"].decode("utf-8", "ignore")
    ct = ct.replace("PptxGenJS Presentation", "Google Cloud Pattern C Hybrid Bridge Runbook")
    if cur_user:
        ct = re.sub(re.escape(cur_user) + r"[^\\s<]*", "Google Cloud Architecture", ct, flags=re.I)
    files["docProps/core.xml"] = ct.encode("utf-8")

if "docProps/app.xml" in files:
    at = files["docProps/app.xml"].decode("utf-8", "ignore")
    at = at.replace("PptxGenJS", "Google Cloud")
    files["docProps/app.xml"] = at.encode("utf-8")

# Ensure hyperlink theme color has high contrast (#5EEAD4) on the dark #0F172A command card
for tname in [k for k in files if re.match(r"^ppt/theme/theme\\d+\\.xml$", k)]:
    tt = files[tname].decode("utf-8", "ignore")
    tt = re.sub(r'(<a:hlink>\\s*<a:srgbClr val=")[0-9A-Fa-f]{6}(")', r'\\g<1>5EEAD4\\2', tt)
    tt = re.sub(r'(<a:folHlink>\\s*<a:srgbClr val=")[0-9A-Fa-f]{6}(")', r'\\g<1>99F6E4\\2', tt)
    files[tname] = tt.encode("utf-8")

with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as zout:
    for n, d in files.items():
        zout.writestr(n, d)

# Run sync360 ONLY to normalize XML paragraphs & verify strict idempotency + zero injected boilerplate
sys.path.insert(0, ${JSON.stringify(REPO_ROOT)})
from scripts import sync_ws_slides_and_notes_360 as s360

with zipfile.ZipFile(p, "r") as zf:
    nnames = sorted([n for n in zf.namelist() if re.match(r"^ppt/notesSlides/notesSlide\\d+\\.xml$", n)],
                    key=lambda s: int(re.search(r"(\\d+)", s).group(1)))
    raw_notes = [s360._extract_pptx_note_text(zf.read(n)).strip() for n in nnames]

cleaned = s360.build_humanized_deck_notes(p.name, raw_notes)
for i, (rn, cn) in enumerate(zip(raw_notes, cleaned), 1):
    assert "OpenTelemetry" not in cn, f"Slide {i} got fake OTel padding!"
    assert "multi-cloud red-team" not in cn, f"Slide {i} got fake red-team padding!"
    for pad in s360.PADDING_POOL:
        assert pad not in cn, f"Slide {i} got PADDING_POOL: {pad[:60]}"
    rn_norm = re.sub(r"\\s+", " ", rn).strip()
    cn_norm = re.sub(r"\\s+", " ", cn).strip()
    if rn_norm != cn_norm:
        raise AssertionError(f"Slide {i} speaker note words mutated by sync360!\\n  RAW: {rn_norm}\\n  CLN: {cn_norm}")

s360.update_local_pptx(p, [])
with zipfile.ZipFile(p, "r") as zf:
    after = [s360._extract_pptx_note_text(zf.read(n)).strip() for n in nnames]
assert s360.build_humanized_deck_notes(p.name, after) == after, "Notes not idempotent!"
print(f"  Verified {len(after)} speaker notes: 0 padding boilerplate, 100% idempotent.")
`,
    ],
    { stdio: "inherit", env: { ...process.env, PYTHONDONTWRITEBYTECODE: "1" } }
  );
}

async function main() {
  // Sanity-check all 21 screenshots exist and are unique
  const seenShots = new Set();
  for (const st of STEPS) {
    if (!fs.existsSync(st.shot)) throw new Error(`Missing screenshot: ${st.shot}`);
    if (seenShots.has(st.shot)) throw new Error(`Duplicate screenshot: ${st.shot}`);
    seenShots.add(st.shot);
    if (st.title.includes("—") || st.cards.some((c) => c.h.includes("—") || c.b.includes("—"))) {
      throw new Error(`Em-dash found in Step ${st.stepNum}`);
    }
    // Enforce <= 31 chars/line so Courier New 10.5pt bold in w=2.96" (~33.8 chars)
    // never soft-wraps in Google Slides or drops hyphens in PDF text extraction.
    const cmdLines = st.cmd.split("\n");
    const maxLines = st.cmdLinks ? 7 : 11;
    if (cmdLines.length > maxLines) {
      throw new Error(`Step ${st.stepNum} cmd has ${cmdLines.length} lines (max ${maxLines})`);
    }
    for (const ln of cmdLines) {
      if (ln.length > 31) {
        throw new Error(`Step ${st.stepNum} cmd line exceeds 31 chars (${ln.length}): ${ln}`);
      }
    }
  }

  const total = 1 + 1 + Object.keys(DIVIDERS).length + STEPS.length; // 26
  const pptx = new PptxGenJS();
  pptx.layout = "LAYOUT_16x9";
  pptx.author = "Google Cloud Architecture";
  pptx.company = "Google Cloud";
  pptx.subject = "Google Cloud Pattern C Hybrid Bridge Runbook";
  pptx.title = CFG.title;

  const briefSlides = [];
  const shotSlides = [];
  let slideNum = 0;

  // Slide 01: Cover — Exact Pattern B Centered Dossier Card (Teal)
  {
    slideNum++;
    const s = pptx.addSlide();
    s.background = { color: CFG.accentTint };
    s.addShape(pptx.ShapeType.roundRect, {
      x: 0.80, y: 0.45, w: 8.40, h: 4.55, rectRadius: 0.14,
      fill: { color: "FFFFFF" }, line: { color: CFG.accent, width: 1.5 },
    });
    s.addShape(pptx.ShapeType.rect, {
      x: 0.80, y: 0.45, w: 8.40, h: 0.62,
      fill: { color: CFG.accentDark }, line: { color: CFG.accentDark, width: 0 },
    });
    s.addText("HYBRID BRIDGE RUNBOOK · 21 STEPS · 3 GATES", {
      x: 1.05, y: 0.52, w: 7.90, h: 0.48,
      fontFace: "Arial", fontSize: 10.5, bold: true, color: CFG.accentLight, valign: "middle", margin: 0,
    });
    s.addText("Pattern C: Hybrid Bridge - Runbook", {
      x: 1.10, y: 1.32, w: 7.80, h: 0.64,
      fontFace: "Arial", fontSize: 25, bold: true, color: INK, margin: 0,
    });
    s.addText("Dual-VPC /28 PSC, Cloud KMS HSM ES256, live route flip & E1-E5 evals.", {
      x: 1.10, y: 2.02, w: 7.80, h: 0.52,
      fontFace: "Arial", fontSize: 12, color: SLATE, margin: 0,
    });

    const gates = [
      "GATE 1 · Steps 01-08: Setup, Terraform & Hardened Deploy",
      "GATE 2 · Steps 09-16: PSC Bridge, Route Flip & Refusals",
      "GATE 3 · Steps 17-21: Backend IAM, Evals, KMS & Teardown",
    ];
    gates.forEach((txt, i) => {
      const y = 2.74 + i * 0.66;
      s.addShape(pptx.ShapeType.roundRect, {
        x: 1.10, y, w: 7.80, h: 0.54, rectRadius: 0.06,
        fill: { color: CFG.accentTint }, line: { color: CFG.accentBorder, width: 0.8 },
      });
      s.addText(txt, {
        x: 1.28, y: y + 0.05, w: 7.44, h: 0.44,
        fontFace: "Arial", fontSize: 10.5, bold: true, color: CFG.accentDark, valign: "middle", margin: 0,
      });
    });

    addFooter(s, slideNum, total, 0.80, 9.20);
    s.addNotes([
      "Hi everyone, let's walk through the live implementation runbook for Pattern C, the Hybrid Bridge architecture on Google Cloud. It covers 21 ordered steps grouped into three clear gates, ending with clean teardown.",
      "You'll deploy two isolated VPCs linked by a one-way Private Service Connect internal load balancer, sign tenant context tokens with Cloud KMS HSM ES256, and flip a live tenant route in Firestore.",
      "You'll also verify six refused requests, inspect asymmetric KMS key IAM, and run the live E1 through E5 evaluation scorecard. Every command includes its exact folder and required flags so you can follow along in order.",
    ].join("\n\n"));
    briefSlides.push({
      slideNumber: slideNum, slideClass: "cover",
      layout: "centered-security-clearance-card-cover", role: "cover",
      actionTitle: "Pattern C: Hybrid Bridge - Runbook",
    });
  }

  // Slide 02: Hub-to-Spoke Resource Map & Starter Scope (Teal top-band table)
  {
    slideNum++;
    const s = pptx.addSlide();
    s.background = { color: "FFFFFF" };
    s.addShape(pptx.ShapeType.rect, {
      x: 0, y: 0, w: 10.0, h: 0.66,
      fill: { color: CFG.accentDark }, line: { color: CFG.accentDark, width: 0 },
    });
    s.addShape(pptx.ShapeType.roundRect, {
      x: 0.30, y: 0.16, w: 2.25, h: 0.34, rectRadius: 0.14,
      fill: { color: CFG.accent }, line: { color: CFG.accentBorder, width: 0.8 },
    });
    s.addText("OVERVIEW · SCOPE", {
      x: 0.30, y: 0.16, w: 2.25, h: 0.34,
      fontFace: "Arial", fontSize: 10.5, bold: true, color: "FFFFFF", align: "center", valign: "middle", margin: 0,
    });
    s.addText("Hub-to-Spoke Resource Map & Starter Scope", {
      x: 2.68, y: 0.14, w: 7.02, h: 0.38,
      fontFace: "Arial", fontSize: 14.5, bold: true, color: "FFFFFF", valign: "middle", margin: 0,
    });

    const hdr = (text, bg) => ({ text, options: { bold: true, color: "FFFFFF", fill: { color: bg }, fontSize: 10.5 } });
    const keyCell = (text) => ({ text, options: { bold: true, color: CFG.accentDark, fill: { color: CFG.accentTint }, fontSize: 10.5 } });
    const rows = [
      [hdr("Layer", CFG.accentDark), hdr("Hub Router (Hub VPC)", CFG.accent), hdr("Shared Pool (Standard)", "0D9488"), hdr("Demo Spoke (Spoke VPC)", "0369A1")],
      [keyCell("Compute"), "cymbal-ws4-hub-router-<id>\nGen2, Direct VPC Egress", "cymbal-ws4-pool-<id>\nGen2, no VPC attach", "cymbal-ws4-spoke-<id>\nGen2, conc=1, no VPC egress"],
      [keyCell("Network"), "10.10.0.0/20 · PSC /32\n(auto IP, typ. 10.10.0.2)", "HTTPS, IAM-auth\n(sandbox ingress: ALL)", "10.140.0.0/24 ILB, .2.0/24 proxy\n10.140.10.0/28 NAT (ACCEPT_MANUAL)"],
      [keyCell("KMS & Auth"), "KMS signerVerifier (ES256)\nMints ctx+jwt (300s)", "KMS publicKeyViewer\n(+ aiplatform.user)", "KMS publicKeyViewer\nInternal ILB (404 public)"],
      [keyCell("Scope"), "Firestore CAS flip\n(Phase 4 of 6)", "Default retailstream\ntarget pre-promote", "1 shared demo spoke, HTTP\nto PSC IP (no DB sync)"],
    ];
    s.addTable(rows, {
      x: 0.30, y: 0.88, w: 9.40,
      colW: [1.30, 2.65, 2.35, 3.10],
      rowH: [0.44, 0.76, 0.78, 0.76, 0.76],
      fontFace: "Arial", fontSize: 10.5, color: INK, valign: "middle",
      border: { type: "solid", color: BORDER, pt: 0.8 },
      fill: { color: "FFFFFF" }, autoPage: false,
    });

    s.addShape(pptx.ShapeType.roundRect, {
      x: 0.30, y: 4.56, w: 9.40, h: 0.56, rectRadius: 0.06,
      fill: { color: CFG.accentTint }, line: { color: CFG.accentBorder, width: 0.8 },
    });
    s.addText(
      "Prod: 1 spoke/tenant, HTTPS FQDN + mTLS/JWT, /v1/admin/* RBAC, 6-phase sync. Starter aud: pattern-c://cymbal/backend.",
      { x: 0.46, y: 4.60, w: 9.08, h: 0.48, fontFace: "Arial", fontSize: 10.5, color: CFG.accentDark, valign: "middle", margin: 0 }
    );

    addFooter(s, slideNum, total, 0.30);
    s.addNotes([
      "Before running any command, let's review the three Cloud Run roles separately so we don't conflate the Hub Router with the Shared Pool. Only the Hub Router attaches to the Hub VPC and holds the Cloud KMS signerVerifier role.",
      "On Cloud KMS, both the Shared Pool and the Enterprise Spoke hold publicKeyViewer only (plus Vertex AI User when live Gemini is enabled), so neither backend can mint tokens. The starter keeps both VPCs in one project by default with zero peering, using 10.10.0.0/20 on the Hub and an auto-allocated /32 endpoint, typically 10.10.0.2.",
      "Also note what this starter simplifies: Hub and Pool default to all-traffic IAM-authenticated ingress, the spoke has no VPC egress attachment (it's reached via a Serverless NEG behind the spoke ILB), it deploys one shared demo spoke over plain HTTP, any Hub invoker can call the admin endpoints, and it runs only the atomic route flip with no database migration or BYO-OAuth tool calls.",
    ].join("\n\n"));
    briefSlides.push({
      slideNumber: slideNum, slideClass: "table",
      layout: "hub-spoke-cutover-matrix", role: "agenda",
      actionTitle: "Hub-to-Spoke Resource Map & Starter Scope",
    });
  }

  // Gates + 21 Step Slides (exact Pattern B Dossier geometry in Teal)
  STEPS.forEach((st, idx) => {
    if (DIVIDERS[idx]) {
      slideNum++;
      const dv = DIVIDERS[idx];
      const d = pptx.addSlide();
      d.background = { color: CFG.accentDark };
      d.addShape(pptx.ShapeType.rect, {
        x: 0, y: 0, w: 0.24, h: 5.625,
        fill: { color: CFG.accentBorder }, line: { color: CFG.accentBorder, width: 0 },
      });
      d.addShape(pptx.ShapeType.roundRect, {
        x: 0.80, y: 1.35, w: 3.15, h: 0.36, rectRadius: 0.16,
        fill: { color: CFG.accent }, line: { color: CFG.accentBorder, width: 1 },
      });
      d.addText(dv.gate, {
        x: 0.80, y: 1.35, w: 3.15, h: 0.36,
        fontFace: "Arial", fontSize: 10.5, bold: true, color: "FFFFFF", align: "center", valign: "middle", margin: 0,
      });
      d.addText(dv.title, {
        x: 0.80, y: 1.92, w: 8.40, h: 0.90,
        fontFace: "Arial", fontSize: 24, bold: true, color: "FFFFFF", margin: 0,
      });
      d.addText(dv.sub, {
        x: 0.80, y: 3.00, w: 8.20, h: 0.85,
        fontFace: "Arial", fontSize: 13, color: CFG.accentLight, margin: 0,
      });
      d.addText(`${String(slideNum).padStart(2, "0")} / ${total}`, {
        x: 8.55, y: 5.30, w: 1.15, h: 0.24, align: "right",
        fontFace: "Arial", fontSize: 8.5, bold: true, color: CFG.accentBorder, margin: 0,
      });
      d.addNotes(dv.notes.join("\n\n"));
      briefSlides.push({
        slideNumber: slideNum, slideClass: "divider",
        layout: "teal-gate-divider", role: "section_divider",
        actionTitle: dv.title,
      });
    }

    slideNum++;
    shotSlides.push(slideNum);
    const s = pptx.addSlide();
    s.background = { color: "FFFFFF" };

    // Top Dark-Teal Header Band (0..0.66) — matches Pattern B
    s.addShape(pptx.ShapeType.rect, {
      x: 0, y: 0, w: 10.0, h: 0.66,
      fill: { color: CFG.accentDark }, line: { color: CFG.accentDark, width: 0 },
    });
    s.addShape(pptx.ShapeType.roundRect, {
      x: 0.30, y: 0.16, w: 2.25, h: 0.34, rectRadius: 0.14,
      fill: { color: CFG.accent }, line: { color: CFG.accentBorder, width: 0.8 },
    });
    s.addText(`STEP ${st.stepNum} · ${st.pill}`, {
      x: 0.30, y: 0.16, w: 2.25, h: 0.34,
      fontFace: "Arial", fontSize: 10.5, bold: true, color: "FFFFFF", align: "center", valign: "middle", margin: 0,
    });
    s.addText(st.title, {
      x: 2.68, y: 0.14, w: 7.02, h: 0.38,
      fontFace: "Arial", fontSize: 14, bold: true, color: "FFFFFF", valign: "middle", margin: 0,
    });

    // Zone 1: Top 3-Column Bento Strip (y=0.76, 3 x 3.02 x 0.92) — matches Pattern B
    st.cards.forEach((c, ci) => {
      const cx = 0.30 + ci * 3.17;
      s.addShape(pptx.ShapeType.roundRect, {
        x: cx, y: 0.76, w: 3.02, h: 0.92, rectRadius: 0.08,
        fill: { color: CFG.accentTint }, line: { color: CFG.accentBorder, width: 0.8 },
      });
      s.addShape(pptx.ShapeType.rect, {
        x: cx, y: 0.76, w: 3.02, h: 0.05,
        fill: { color: CFG.accent }, line: { color: CFG.accent, width: 0 },
      });
      s.addText(c.h, {
        x: cx + 0.12, y: 0.83, w: 2.78, h: 0.23,
        fontFace: "Arial", fontSize: 10.5, bold: true, color: CFG.accentDark, margin: 0,
      });
      s.addText(c.b, {
        x: cx + 0.12, y: 1.07, w: 2.78, h: 0.57,
        fontFace: "Arial", fontSize: 10.5, color: SLATE, valign: "top", margin: 0,
      });
    });

    // Zone 2: Bottom-Left Dark Terminal Command Panel (0.30, 1.80, 3.20 x 3.35) — matches Pattern B
    s.addShape(pptx.ShapeType.roundRect, {
      x: 0.30, y: 1.80, w: 3.20, h: 3.35, rectRadius: 0.09,
      fill: { color: INK }, line: { color: CFG.accent, width: 1 },
    });
    s.addText(st.cmdLabel || "OPERATOR COMMAND", {
      x: 0.42, y: 1.96, w: 2.96, h: 0.24,
      fontFace: "Arial", fontSize: 10.5, bold: true, color: CFG.accentSoft, margin: 0,
    });
    const cmdH = st.cmdLinks ? 1.40 : 2.12;
    s.addText(st.cmd, {
      x: 0.42, y: 2.24, w: 2.96, h: cmdH,
      fontFace: "Courier New", fontSize: 10.5, bold: true, color: "F8FAFC", valign: "middle", margin: 0,
    });
    if (st.cmdLinks) {
      st.cmdLinks.forEach((lk, li) => {
        s.addText(lk.label, {
          x: 0.42, y: 3.74 + li * 0.30, w: 2.96, h: 0.28,
          fontFace: "Arial", fontSize: 10.5, bold: true, color: CFG.accentSoft,
          underline: true, hyperlink: { url: lk.url }, valign: "middle", margin: 0,
        });
      });
    }
    s.addShape(pptx.ShapeType.roundRect, {
      x: 0.48, y: 4.46, w: 2.84, h: 0.50, rectRadius: 0.06,
      fill: { color: CFG.pillDarkBg }, line: { color: CFG.accent, width: 0.8 },
    });
    s.addText(`PHASE: ${st.phase}`, {
      x: 0.58, y: 4.52, w: 2.64, h: 0.38,
      fontFace: "Arial", fontSize: 10.5, bold: true, color: CFG.accentLight, valign: "middle", margin: 0,
    });

    // Zone 3: Bottom-Right Exact 16:9 Screenshot (3.70, 1.80, 5.96 x 3.353) — matches Pattern B
    s.addShape(pptx.ShapeType.rect, {
      x: 3.69, y: 1.79, w: 5.98, h: 3.373,
      fill: { color: SURFACE }, line: { color: CFG.accentBorder, width: 1 },
    });
    s.addImage({ path: st.shot, altText: st.title, x: 3.70, y: 1.80, w: 5.96, h: 3.353 });

    addFooter(s, slideNum, total, 0.30);
    s.addNotes(st.notes.join("\n\n"));
    briefSlides.push({
      slideNumber: slideNum,
      slideClass: "runbook-step",
      layout: "top-3col-bento-left-term-bottom-right-shot",
      role: idx === 13 || idx === 15 ? "money_visual" : idx === 18 ? "verification_proof" : idx === 20 ? "next_step_cta" : "runbook_step",
      actionTitle: st.title,
    });
  });

  if (slideNum !== total) throw new Error(`Expected ${total} slides, built ${slideNum}`);

  const outPptx = path.join(REPO_ROOT, CFG.outRel);
  await pptx.writeFile({ fileName: outPptx });
  sanitizeAndVerifyPptx(outPptx);

  // Clear old preview PNGs so count matches strictly
  const prevDir = path.join(REPO_ROOT, "slides/previews/pattern-c-runbook");
  if (fs.existsSync(prevDir)) {
    for (const f of fs.readdirSync(prevDir)) {
      if (f.endsWith(".png")) fs.unlinkSync(path.join(prevDir, f));
    }
  }
  execFileSync("python3", ["-B", path.join(REPO_ROOT, "scripts/render_pptx_preview.py"), outPptx], {
    cwd: REPO_ROOT,
    stdio: "inherit",
    env: { ...process.env, PYTHONDONTWRITEBYTECODE: "1" },
  });

  if (briefOut) {
    const brief = {
      schemaVersion: "3.0.0",
      slug: "pattern-c-hybrid-psc-live-implementation-runbook",
      title: CFG.title,
      archetype: "enterprise-integration",
      assetType: "implementation-runbook",
      salesPlay: "scale-ai-apps-and-agents",
      patternScope: "horizontal",
      engagementModes: ["customer-workshop", "architecture-review", "debugging-bug-fix"],
      maturity: "POC",
      dataFreshness: "2026-12-17",
      expectedSlideCount: total,
      screenshotSlides: shotSlides,
      audienceModel: {
        mode: "clean-first-external-only",
        externalPresentationId: CFG.gslidesId,
        externalCompanionSheetId: null,
        internalPresentationId: null,
        internalOverlaySlideCount: 0,
      },
      intake: {
        primaryPersona: "platform-builder",
        decisionToMake: "Deploy, verify, evaluate, and cleanly tear down the Pattern C Hybrid Bridge starter over Private Service Connect with Cloud KMS HSM ES256 signing.",
        architecturalComplexity: "medium",
        consumptionMode: "live-runbook",
      },
      earnedCharts: [],
      visualIdentity: {
        themeFamily: "runbook-dossier-teal",
        primaryAccentHex: "#0F766E",
        secondaryAccentHex: "#0F172A",
        coverArchetype: "centered-security-clearance-card-cover",
        chromeStyle: "teal-top-bento-left-terminal-bottom-right-shot",
        layoutVocabulary: [
          "centered-security-clearance-card-cover",
          "hub-spoke-cutover-matrix",
          "teal-gate-divider",
          "top-3col-bento-left-term-bottom-right-shot",
        ],
      },
      slides: briefSlides,
    };
    fs.mkdirSync(path.dirname(briefOut), { recursive: true });
    fs.writeFileSync(briefOut, JSON.stringify(brief, null, 2) + "\n");
  }

  console.log(`BUILT: ${CFG.outRel} (${total} slides, ${shotSlides.length} unique screenshots)`);
}

main().catch((err) => {
  console.error("Build failed:", err);
  process.exit(1);
});
