#!/usr/bin/env node
/**
 * Builds `slides/decision-guide-runbook.pptx` (27 slides, LAYOUT_16x9, 10.0" x 5.625")
 * using the Dossier / Gate-Divider runbook layout (matching Pattern B & Pattern C's
 * centered cover card, full-bleed phase gate dividers, and top 3-column bento
 * + bottom-left dark terminal + bottom-right exact 16:9 screenshot step layout)
 * styled in the Decision Guide's Amber palette (#B45309 / #92400E / #FFFBEB).
 *
 * Structure (27 slides — distinct from A=22, B=25, C=26):
 *   S01  Cover (4 gate rows)
 *   S02  Three-Service Triad Resource Map & Starter Scope
 *   S03  GATE 01 OF 04 (Steps 01-07: S04-S10)
 *   S11  GATE 02 OF 04 (Steps 08-13: S12-S17)
 *   S18  GATE 03 OF 04 (Steps 14-17: S19-S22)
 *   S23  GATE 04 OF 04 (Steps 18-21: S24-S27; teardown LAST as Step 21)
 *
 * Backed exclusively by the 21 provenance-verified 2880x1620 screenshots in:
 *   screenshots/verified-runbooks/decision-guide-agentic-triad/shots/
 *
 * Usage:
 *   node scripts/build_decision_guide_runbook.mjs [--brief-out /abs/path/brief.json]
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
  slug: "decision-guide-agentic-triad",
  outRel: "slides/decision-guide-runbook.pptx",
  gslidesId: "1xAnybTGjigt8ssNVzrjcBt4KrakQ1mItON3-i_4uMEM",
  title: "Decision Guide - Runbook",
  footer: "Google Cloud · Decision Guide (Companion) - Runbook",
  accent: "B45309",       // Amber 700 (5.02:1 w/ white; RGB dist >= 196 from A/B/C)
  accentDark: "92400E",   // Amber 800 (7.0:1 w/ white)
  accentTint: "FFFBEB",   // Amber 50
  accentBorder: "FDE68A", // Amber 200
  accentLight: "FEF3C7",  // Amber 100
  accentSoft: "FCD34D",   // Amber 300 (high contrast on #0F172A)
  pillDarkBg: "451A03",   // Amber 950
};

const INK = "0F172A";
const SLATE = "334155";
const MUTED = "64748B";
const SURFACE = "F8FAFC";
const BORDER = "CBD5E1";

const RB_SHOTS = path.join(REPO_ROOT, "screenshots/verified-runbooks/decision-guide-agentic-triad/shots");

const CS_PUBLIC =
  "https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/nitinaggarwal-12/blogs&cloudshell_working_dir=examples/decision-guide-agentic-triad&show=terminal";
const CS_ORG =
  "https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/cloud-ai-fde/ge-blogs&cloudshell_working_dir=examples/decision-guide-agentic-triad&show=terminal";

// NOTE: Speaker notes are written in natural spoken English (3 distinct paragraphs,
// >= 440 chars, >= 1 contraction per slide, zero underscores/asterisks/em-dashes,
// zero filler words, zero structural labels like "Slide N", "Part N", "Pillar N",
// "Table N", "View N", "Blog N") so sync_ws_slides_and_notes_360.build_humanized_deck_notes
// is strictly idempotent and never injects PADDING_POOL boilerplate.
const STEPS = [
  // ---- GATE 1: Steps 01-07 (Setup, Terraform & Hardened Deploy) ----
  {
    stepNum: "01",
    pill: "SETUP",
    phase: "SIGN IN & PROJECT",
    title: "Step 01: Sign In to Cloud Console & Pick Project",
    shot: path.join(RB_SHOTS, "step_01_console_signin_project.png"),
    cmdLabel: "CONSOLE NAVIGATION",
    cmd: "Open Google Cloud Console\nand select a billing-enabled\nsandbox project.",
    cmdLinks: [
      { label: "console.cloud.google.com ↗", url: "https://console.cloud.google.com" },
    ],
    cards: [
      { h: "1. Sign In", b: "Open console.cloud.google.com and pick a billing-enabled sandbox project." },
      { h: "2. Single Project", b: "Deploys 3 Cloud Run services, 1 KMS key, and 1 BigQuery dataset in 1 project." },
      { h: "3. Required IAM", b: "Owner, or Service Usage, Run, BQ, KMS, AR, Build, Storage, IAM/SA, Monitoring, Logs & AI." },
    ],
    notes: [
      "Let's start by opening the Google Cloud Console in Chrome and picking a sandbox project with billing enabled. This companion starter deploys three authenticated Cloud Run services, one Cloud KMS signing key, and one BigQuery dataset inside that single project.",
      "If you aren't using the Owner role, grant Service Usage Admin, Cloud Run Admin, BigQuery Admin, Cloud KMS Admin, Artifact Registry Admin, Cloud Build Editor, Storage Admin, Service Account Admin and User, Project IAM Admin, Monitoring Editor, Logs Viewer, and Vertex AI User for the optional E5 judge.",
      "The screenshot shows our demo sandbox dashboard captured on December 12, including prior sample spend and the legacy dashboard banner. Once your project is selected, we'll launch Cloud Shell next.",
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
      { h: "2. Set Project", b: "Replace YOUR_PROJECT_ID in quotes. (deploy.sh also prompts if left unset.)" },
      { h: "3. Check Token", b: "Confirm token exceeds 700 bytes (shot: 878 B, post-clone shell on Dec 14)." },
    ],
    notes: [
      "Next, click the Activate Cloud Shell icon in the top right of the Console, or open shell.cloud.google.com directly. Approve the authorization prompt so gcloud can mint identity tokens for authenticated Cloud Run calls.",
      "If you're in a fresh local shell, run gcloud auth login first; otherwise skip straight to setting your active project in quotes. Our deploy, verify, and destroy scripts also prompt interactively with a project picker if you haven't set one yet.",
      "Check that your identity token prints more than 700 bytes, like the 878 bytes shown here. Note that this screenshot was captured inside an already cloned folder on December 14, so file sizes differ slightly from the latest commit.",
    ],
  },
  {
    stepNum: "03",
    pill: "CLONE",
    phase: "CLONE STARTER",
    title: "Step 03: Clone the Starter Repo & Inspect Layout",
    shot: path.join(RB_SHOTS, "step_03_starter_repo_layout.png"),
    cmd: "GH=github.com/nitinaggarwal-12\ngit clone \"https://$GH/blogs\" \\\n  ~/blogs\ncd ~/blogs/examples\ncd decision-guide-agentic-triad\nls -la",
    cmdLinks: [
      { label: "1-Click Cloud Shell (Public) ↗", url: CS_PUBLIC },
      { label: "Org Repo (gh auth login) ↗", url: CS_ORG },
    ],
    cards: [
      { h: "1. Clone or 1-Click", b: "Clone into ~/blogs, or click 1-click (opens terminal; check Trust repo)." },
      { h: "2. Check 13 Files", b: "Confirm deploy.sh, verify.sh, destroy.sh, README.md, app/ & terraform/." },
      { h: "3. Shared Image", b: "One FastAPI image serves all 3 roles. (Shot predates Dec 17 README H1.)" },
    ],
    notes: [
      "Now let's clone the repository into ~/blogs and enter the Decision Guide starter folder. You can run the git clone block on the left, or use either 1-click Cloud Shell link right below it, which opens straight in terminal mode.",
      "Check Trust repo when prompted so Cloud Shell keeps your credentials and persistent home directory for Terraform state; the private cloud-ai-fde org link also needs gh auth login once. Because 1-click clones into a separate folder, later steps resolve the repo root with git rev-parse automatically.",
      "You'll see 13 starter files across the folder, app, and terraform directories, backed by a shared prompt helper under examples. Note that the December 14 screenshot predates the December 17 README heading update to Companion Guide.",
    ],
  },
  {
    stepNum: "04",
    pill: "PREREQS",
    phase: "TOOLING CHECK",
    title: "Step 04: Verify Python, CLI Tools & Packages",
    shot: path.join(RB_SHOTS, "step_04_install_prereqs.png"),
    cmd: "python3 --version\njq --version\ngcloud --version | head -n1\nbq version\ncurl --version | head -n1\nterraform version\ncat app/requirements.txt",
    cards: [
      { h: "1. CLI Tooling", b: "Check python3 (3.12+), jq, gcloud, bq & curl. (Shot shows Python, TF, jq.)" },
      { h: "2. Terraform Floor", b: "Config needs >= 1.5.0. If stubbed, deploy.sh installs 1.9.8 in ~/.local/bin." },
      { h: "3. 9 App Packages", b: "7 exact ==, 2 ranges: fastapi, httpx, bigquery, kms & cryptography." },
    ],
    notes: [
      "Before touching infrastructure, let's check that Python 3.12 or newer, jq, gcloud, bq, and curl are available on your path. The December 14 screenshot shows Python 3.12.3, Terraform 1.9.8, jq 1.7, and all nine lines of requirements.txt.",
      "Seven packages use exact version pins and two use bounded ranges, including FastAPI, Starlette, httpx, google-cloud-bigquery, google-cloud-kms, and cryptography. Notice there are no OpenTelemetry SDK packages here, because the starter writes directly to BigQuery.",
      "The Terraform config requires version 1.5.0 or higher. If Cloud Shell prints a stub instead of a real version, don't worry: deploy.sh downloads and checksum-verifies Terraform 1.9.8 into your local bin folder.",
    ],
  },
  {
    stepNum: "05",
    pill: "TERRAFORM",
    phase: "IAC REVIEW",
    title: "Step 05: Review Triad SAs, KMS, BQ & Invoker IaC",
    shot: path.join(RB_SHOTS, "step_05_terraform_config.png"),
    cmd: "grep -nE \\\n  -e 'service_account\"' \\\n  -e '^  account_id' \\\n  -e 'otel_finops|prompt_sha' \\\n  -e 'var\\.bq_location' \\\n  -e 'roles/cloudkms\\.' \\\n  -e 'roles/run\\.invoker' \\\n  terraform/main.tf",
    cards: [
      { h: "1. Service Accounts", b: "3 runtime SAs (orc, spc, mcp-gw) + 2 optional demo caller SAs (fv, rs)." },
      { h: "2. KMS & BQ Scope", b: "Orch & Spec share signerVerifier; MCP is publicKeyViewer. BQ defaults to US." },
      { h: "3. 17 Matched Lines", b: "grep avoids brittle line numbers. (Shot shows earlier 15-line excerpt.)" },
    ],
    notes: [
      "Let's inspect the key security bindings in terraform/main.tf using a pattern-based grep instead of brittle line numbers. Today it returns 17 lines covering the service accounts, KMS roles, BigQuery location and schema, and Cloud Run invoker bindings.",
      "Look closely at the KMS split: both the Orchestrator and Specialist service accounts hold signerVerifier on the same signing key in this minimal starter, while only the MCP Tool Gateway is restricted to publicKeyViewer. In production, you'll separate per-hop keys or use a token-exchange actor chain.",
      "Also note that BigQuery's dataset location uses the configurable bq location variable, which defaults to the US multi-region; override it for EU or single-region residency. The screenshot shows an earlier 15-line excerpt of the same file.",
    ],
  },
  {
    stepNum: "06",
    pill: "TERRAFORM",
    phase: "INIT & VALIDATE",
    title: "Step 06: Initialize & Validate Terraform Config",
    shot: path.join(RB_SHOTS, "step_06_terraform_validate.png"),
    cmd: "P=\"$HOME/.local/bin\"\nexport PATH=\"$P:$PATH\"\nterraform -chdir=terraform \\\n  init\nterraform -chdir=terraform \\\n  validate",
    cards: [
      { h: "1. Three Providers", b: "Downloads hashicorp/google, random & time (>= floors; no lockfile in git)." },
      { h: "2. Local vs. GCS", b: "Uses local state by default; set TF_STATE_BUCKET for remote GCS state." },
      { h: "3. Valid Config", b: "Expect 'Success! The configuration is valid.' (26 resource blocks, 10 outputs)." },
    ],
    notes: [
      "Now let's put your local bin folder on the path and run terraform init followed by terraform validate. That checks syntax and provider compatibility before we build a container image or create any billable resource.",
      "This starter uses three HashiCorp providers: google, random, and time. They're declared with minimum version floors and no committed lockfile, so commit your generated lockfile when promoting to a team repository.",
      "State lives locally by default, or in Cloud Storage if you export a state bucket before deploying. Expect the message saying the configuration is valid across all 26 resource blocks and 10 outputs; the screenshot shows those filtered summary lines.",
    ],
  },
  {
    stepNum: "07",
    pill: "DEPLOY",
    phase: "HARDENED DEPLOY",
    title: "Step 07: Deploy the Hardened 38-Resource Stack",
    shot: path.join(RB_SHOTS, "step_07_live_deploy.png"),
    cmd: "STRICT_JWT_TENANT_BINDING=1 \\\nKMS_PROTECTION_LEVEL=HSM \\\nENABLE_LIVE_GEMINI=1 \\\nENABLE_MONITORING_ALERTS=1 \\\n./deploy.sh",
    cards: [
      { h: "1. All 4 Flags", b: "Or run bare ./deploy.sh and pick mode 2. (Bare non-TTY = 26 resources.)" },
      { h: "2. 38 Resources", b: "User account adds alert email = 38. SA callers must set ALERT_NOTIFICATION_EMAIL." },
      { h: "3. IAM Wait", b: "Wait ~2 min (up to 7 min) for IAM. Shot shows 9/10 outputs (suffix aa3a4d)." },
    ],
    notes: [
      "Now let's deploy the hardened stack with all four opt-in flags enabled, or run deploy.sh with no flags in a terminal and pick mode two from the interactive menu. It enables APIs, creates the Artifact Registry repo, builds the shared image, and applies Terraform.",
      "Passing all four flags as a user account creates 38 managed resources, matching the December 14 screenshot, compared with 26 for a bare sandbox deploy. If you're running as a service account, also set an alert notification email, otherwise you'll get 37 resources and the E1 posture check will fail.",
      "The screenshot displays 9 of the 10 outputs and 6 of the 38 state lines, omitting the tenant caller service accounts map. After apply finishes, allow roughly two minutes, and occasionally up to seven, for IAM bindings to propagate.",
    ],
  },

  // ---- GATE 2: Steps 08-13 (Triad Services, A2A Card & Live Proof) ----
  {
    stepNum: "08",
    pill: "ORCH IAM",
    phase: "ORCHESTRATOR",
    title: "Step 08: Inspect Orchestrator Cloud Run Security",
    shot: path.join(RB_SHOTS, "step_08_cloudrun_triad_services.png"),
    cmd: "F='metadata.name~^cymbal-p4-'\ngcloud run services list \\\n  --region=us-central1 \\\n  --filter=\"$F\"\n\n# Console: Cloud Run ->\n# cymbal-p4-a2a-orch-* ->\n# Security",
    cards: [
      { h: "1. 3 Triad Services", b: "CLI lists orch, spec & mcp-gw. Shot shows Orchestrator Security tab only." },
      { h: "2. IAM Auth On", b: "Require authentication (IAM) checked; IAP off; custom audiences: None." },
      { h: "3. Sandbox Posture", b: "Google-managed encryption; ingress is ALL in sandbox (see Networking tab)." },
    ],
    notes: [
      "Let's confirm all three Cloud Run services are running in us-central1 using the gcloud filter on the left, then open the Orchestrator's Security tab in the Console. Notice the screenshot shows only the Orchestrator service, not all three at once.",
      "Verify that Require authentication and IAM are selected, with IAP unchecked and the dedicated Orchestrator service account attached. Cloud Run's deterministic URL in the Console header points to the same service as the hash-based URL printed by Terraform.",
      "Also note what this tab doesn't show: sandbox ingress defaults to All on the Networking tab, encryption is Google-managed, and Threat Detection is disabled. Restricting ingress in production requires adding VPC egress with Private Google Access or an internal load balancer.",
    ],
  },
  {
    stepNum: "09",
    pill: "A2A CARD",
    phase: "DISCOVERY CARD",
    title: "Step 09: Fetch the A2A v0.3.0 Discovery Card",
    shot: path.join(RB_SHOTS, "step_09_a2a_agent_card.png"),
    cmd: "PATH=\"$HOME/.local/bin:$PATH\"\nS=$(terraform \\\n  -chdir=terraform output \\\n  -raw specialist_url)\nT=$(gcloud auth \\\n  print-identity-token)\nP=/.well-known/agent-card.json\ncurl -sS -H \\\n  \"Authorization: Bearer $T\" \\\n  \"$S$P\" | jq .",
    cards: [
      { h: "1. OIDC Required", b: "Cloud Run IAM still requires Bearer OIDC (SA callers add --audiences=\"$S\")." },
      { h: "2. Zero Tenant Leak", b: "Lists only shared-telemetry. Extended card needs KMS-signed X-Tenant-Context." },
      { h: "3. v0.3.0 Fix Note", b: "Dec 14 jq shot shows old capabilities flag; repo now uses top-level v0.3 flag." },
    ],
    notes: [
      "Here we fetch the Specialist's discovery card at well-known agent-card.json. Even though it's the non-tenant-specific discovery card, Cloud Run IAM still requires a Bearer OIDC token; service account callers should also pass the audiences flag set to the Specialist URL.",
      "Confirm zero tenant names appear in the discovery card, only the generic shared-telemetry skill. Tenant-entitled skills live behind the authenticated extended card at /v1/card or the starter's custom alias /v1/a2a/extended-card, which requires both OIDC and a KMS-signed tenant context header.",
      "One important transparency note: the December 14 screenshot is jq-projected and predates our December 17 fix. The repo now emits top-level supportsAuthenticatedExtendedCard for valid A2A v0.3.0, plus proxy headers so the card URL uses https.",
    ],
  },
  {
    stepNum: "10",
    pill: "UNIT TESTS",
    phase: "LOCAL TESTS",
    title: "Step 10: Run Local Starter Unit & Crypto Tests",
    shot: path.join(RB_SHOTS, "step_10_unit_and_stack_tests.png"),
    cmd: "(\ncd \"$(git rev-parse \\\n  --show-toplevel)\"\nT=test_runnable_blog_examples\npython3 -B -m unittest -v \\\n  \"tests/${T}.py\"\n)",
    cards: [
      { h: "1. Subshell CWD", b: "Parentheses jump to repo root and keep your shell inside the starter dir." },
      { h: "2. 9 Local Tests", b: "Checks A2A v0.3 card, ES256 sign/verify, MCP 403 & interactive PTY prompts." },
      { h: "3. Local Scope", b: "Uses ephemeral P-256 keys (not KMS) & static OIDC check. Shot: Dec 14 (8/8)." },
    ],
    notes: [
      "Before calling the live chain, let's run the starter unit test suite inside a subshell from the repository root. Wrapping the command in parentheses brings your working directory right back to the starter folder when it exits.",
      "The suite now runs nine fast tests covering all five starters, A2A v0.3.0 required fields, ES256 signature tampering and audience mismatch, MCP cross-tenant denial, zero-PII hashing, and the new interactive prompt helper. The December 14 screenshot shows eight of eight passing before that ninth test was added.",
      "Keep the scope clear: these are strictly local checks, not live cloud calls. The OIDC check verifies the library call is present in source code, and the ES256 checks use ephemeral local P-256 keys rather than Cloud KMS.",
    ],
  },
  {
    stepNum: "11",
    pill: "LIVE",
    phase: "LIVE 200 / 403",
    title: "Step 11: Run ./verify.sh (A2A Card, 200 & 403)",
    shot: path.join(RB_SHOTS, "step_11_live_verify.png"),
    cmd: "cd \"$(git rev-parse \\\n  --show-toplevel)/examples\"\ncd decision-guide-agentic-triad\n./verify.sh",
    cards: [
      { h: "1. Card + Allow 200", b: "Checks A2A v0.3 card (0 tenant leaks), then FinVault -> wire-ledger (200)." },
      { h: "2. Deny 403", b: "RetailStream -> finvault-wire-ledger fails closed: MCP_TENANT_SCOPE_DENIED." },
      { h: "3. Row Count Note", b: "Fresh run adds 2 BQ rows. Shot is filtered + shows 64 cumulative rows." },
    ],
    notes: [
      "Now let's run verify.sh against your live deployed Triad. Under strict JWT binding, it impersonates the FinVault and RetailStream demo caller service accounts, so if you hit an IAM error right after deploy, wait a couple of minutes and retry.",
      "First it asserts the Specialist card returns HTTP 200 with valid A2A v0.3.0 fields and zero tenant names. Next it proves FinVault receives HTTP 200 on finvault-wire-ledger with live Gemini 3.5 Flash output, while RetailStream is denied with HTTP 403 and MCP tenant scope denied.",
      "Finally it queries the latest 10 BigQuery rows. In the December 14 screenshot, verify.sh output was grep-filtered and followed by a separate cumulative CSV showing 64 rows across prior runs; your first fresh run inserts two rows.",
    ],
  },
  {
    stepNum: "12",
    pill: "DESIGN",
    phase: "BEFORE (DESIGN)",
    title: "Step 12: Contrast Per-Connection Wizard (Design)",
    shot: path.join(RB_SHOTS, "step_12_connectors_before.png"),
    cmdLabel: "CONSOLE NAVIGATION",
    cmd: "Console ->\nIntegration Connectors ->\nConnections -> Create\n\n(Design comparison only;\nno connector is created\nby this starter.)",
    cards: [
      { h: "1. Design Only", b: "Blank Create Connection wizard; deploy.sh does not enable or create this." },
      { h: "2. Fair Comparison", b: "Integration Connectors supports OAuth 2.0 & SA auth (not static-only)." },
      { h: "3. Why a Gateway", b: "A2A hops still need per-turn ctx+jwt binding & central agent-level ACLs." },
    ],
    notes: [
      "This step is a design comparison only, so you don't create any resource here. The screenshot shows the blank first screen of the Integration Connectors wizard, and our deploy script never enables the connectors API.",
      "To be accurate about Google Cloud capabilities, Integration Connectors supports OAuth 2.0 and service account authentication, not only static credentials. It's a solid managed option when you need point-to-point system integration.",
      "The architectural gap in a multi-tenant agent catalog is managing per-turn tenant, user, and agent context across many hops without duplicating endpoint rules. Next we'll inspect the starter's authenticated MCP Tool Gateway.",
    ],
  },
  {
    stepNum: "13",
    pill: "MCP IAM",
    phase: "MCP GATEWAY",
    title: "Step 13: Verify MCP Tool Gateway IAM & Scope",
    shot: path.join(RB_SHOTS, "step_13_triad_after.png"),
    cmd: "F='metadata.name~^cymbal-p4-'\nM='value(metadata.name)'\nS=$(gcloud run services list \\\n  --region=us-central1 \\\n  --filter=\"${F}mcp-gw-\" \\\n  --limit=1 --format=\"$M\")\ngcloud run services \\\n  get-iam-policy \"$S\" \\\n  --region=us-central1",
    cards: [
      { h: "1. Invoker Policy", b: "Terraform grants run.invoker to Specialist SA only (not operator or Orch)." },
      { h: "2. Check via CLI", b: "Shot shows Security tab (IAM auth on); run get-iam-policy to view bindings." },
      { h: "3. Starter Stub", b: "POST /v1/mcp/invoke is a REST stub + in-memory ACL (no Agent Registry yet)." },
    ],
    notes: [
      "Let's inspect the MCP Tool Gateway, the third hop in the Triad. The Console screenshot confirms Require authentication and IAM are enabled under its own service account, while the gcloud command on the left prints the exact invoker bindings.",
      "Terraform grants run.invoker on the MCP Gateway strictly to the Specialist service account. Our updated deploy script adds your operator account only to the Orchestrator and Specialist for card and smoke checks, so revoke operator access on the Specialist in production.",
      "Be transparent about what runs inside this hop: it checks the ES256 tenant context token and blocks body spoofing, then evaluates a hardcoded Python ACL dictionary and returns a REST stub string. Managed Agent Registry and MCP JSON-RPC are production upgrades.",
    ],
  },

  // ---- GATE 3: Steps 14-17 (BigQuery Ledger, Logs & IAM) ----
  {
    stepNum: "14",
    pill: "BIGQUERY",
    phase: "LEDGER ROWS",
    title: "Step 14: Query Zero-PII BigQuery Telemetry Rows",
    shot: path.join(RB_SHOTS, "step_14_bq_finops_rows.png"),
    cmd: "PATH=\"$HOME/.local/bin:$PATH\"\nTF=\"terraform -chdir=terraform\"\nD=$($TF output -raw bq_dataset)\nT=\"$D.otel_finops_chargeback\"\nbq query --nouse_legacy_sql \\\n  \"SELECT tenant_id,\n   http_status,input_tokens,\n   cached_tokens,\n   SUBSTR(prompt_sha256,1,16) h\n   FROM \\`$T\\` ORDER BY\n   recorded_at DESC LIMIT 10\"",
    cards: [
      { h: "1. Query", b: "Reads bq_dataset from Terraform; prints hashes and tokens." },
      { h: "2. Limits", b: "Orch calls insert_rows_json; 403s estimate char/4." },
      { h: "3. Shot Note", b: "Dec 12 (9 rows): right cols scroll; toast hides row 8." },
    ],
    notes: [
      "Now let's query the BigQuery telemetry ledger directly from Cloud Shell using the dataset name from Terraform output. Running it in the terminal prints the hash prefix and both token columns cleanly without horizontal clipping.",
      "Notice how the starter records rows: only the Orchestrator calls BigQuery streaming insert, not an OpenTelemetry Collector, and insert errors are logged without failing the request. Orchestrator-level 403s return before logging, and downstream 403s or runs without live Gemini store a character-divided-by-four token estimate.",
      "Two visual caveats on the December 12 screenshot: it shows 9 rows from before the December 14 runs, the hash and token columns are scrolled off the right edge, and a transient starring error toast overlaps row eight. Use the CLI query to inspect your full row values.",
    ],
  },
  {
    stepNum: "15",
    pill: "SCHEMA",
    phase: "BQ SCHEMA",
    title: "Step 15: Confirm the 9-Column Zero-PII Schema",
    shot: path.join(RB_SHOTS, "step_15_bq_finops_schema.png"),
    cmd: "PATH=\"$HOME/.local/bin:$PATH\"\nTF=\"terraform -chdir=terraform\"\nD=$($TF output -raw bq_dataset)\nT=otel_finops_chargeback\nbq show --schema \\\n  --format=prettyjson \"$D.$T\"\n\n# Console: BigQuery ->\n# cymbal_triad_finops_* ->\n# otel_finops_chargeback",
    cards: [
      { h: "1. 9 REQUIRED Cols", b: "trace_id, tenant_id, agent_id, prompt_sha256, tokens, tool, status, time." },
      { h: "2. No Raw Prompt", b: "Zero prompt-text or email columns. Note: no actor hash or output_tokens." },
      { h: "3. Prod Upgrade", b: "Replace unsalted SHA-256 with keyed HMAC-SHA256; add output_tokens & model." },
    ],
    notes: [
      "Let's verify the BigQuery table schema either with bq show or on the Schema tab in BigQuery Studio. Every one of the nine fields is marked REQUIRED and matches terraform/main.tf one to one.",
      "There's no raw prompt column and no user email column. At the same time, don't overstate what's stored: there's no actor hash column, no estimated USD column, and no output token or model column yet, while tenant and agent IDs are plaintext.",
      "For production, replace the starter's unsalted SHA-256 prompt digest with a keyed HMAC-SHA256 so short prompts aren't exposed to dictionary lookup, and add output tokens, thinking tokens, and model ID for full chargeback.",
    ],
  },
  {
    stepNum: "16",
    pill: "LOGGING",
    phase: "CLOUD LOGGING",
    title: "Step 16: Inspect Orchestrator Logs in Logs Explorer",
    shot: path.join(RB_SHOTS, "step_16_cloud_logging_triad.png"),
    cmdLabel: "LOGS EXPLORER QUERY (LQL)",
    cmd: "-- Console -> Logging ->\n-- Logs Explorer (use --):\nresource.labels.service_name\n  =~ \"^cymbal-p4-a2a-orch-\"\n-- Or all 3 Triad services:\n-- resource.labels.service_name\n--   =~ \"^cymbal-p4-\"",
    cards: [
      { h: "1. Valid LQL Regex", b: "Use =~ for prefix matching (not = with *). Comment lines start with --." },
      { h: "2. Plain-Text Logs", b: "Shows httpRequest + httpx/uvicorn lines (JSON payload: No results found)." },
      { h: "3. Shot Caveats", b: "Dec 12 Orch-only (72 rows, Error 3 from prior calls; 531 ms, Gemini off)." },
    ],
    notes: [
      "Next, let's open Cloud Logging Logs Explorer and paste the regex filter on the left. In Logging Query Language, a single equals sign is exact matching, so you'll always want equals-tilde with a quoted regex instead of an asterisk wildcard.",
      "The December 12 screenshot filters strictly to the Orchestrator service and shows 72 results, including HTTP 200 and 403 requests plus httpx calls to the Specialist card and task endpoints. Because the starter uses standard Python basicConfig logging, these are plain-text lines rather than structured JSON audit spans.",
      "Notice the 531 millisecond latency reflects a run with live Gemini disabled, and the three error entries came from earlier sandbox calls. Uncomment the broader prefix filter to inspect all three Triad services together.",
    ],
  },
  {
    stepNum: "17",
    pill: "IAM SAS",
    phase: "IDENTITIES",
    title: "Step 17: Verify Keyless Triad Service Accounts",
    shot: path.join(RB_SHOTS, "step_17_iam_triad_service_accounts.png"),
    cmd: "PATH=\"$HOME/.local/bin:$PATH\"\nTF=\"terraform -chdir=terraform\"\nO=$($TF output -raw \\\n  orchestrator_service_name)\nSFX=\"${O##*-}\"\ngcloud iam service-accounts \\\n  list --filter=\"email:$SFX\"\n\n# Console: IAM & Admin ->\n# Service Accounts",
    cards: [
      { h: "1. Zero JSON Keys", b: "All 3 runtime SAs (orc, spc, mcp-gw) are Enabled with No keys exported." },
      { h: "2. 3 vs. 5 SAs", b: "Dec 12 shot shows 3. Hardened deploy adds 2 caller SAs (fv, rs) = 5 total." },
      { h: "3. Auth Mechanism", b: "Uses Cloud Run metadata OIDC & IAM impersonation (not Cloud STS exchange)." },
    ],
    notes: [
      "Let's check the service accounts created for your deployment suffix. Every runtime identity should be Enabled with zero downloaded JSON keys, eliminating long-lived static service account secrets.",
      "Here's an important date note on the screenshot: it was captured on December 12 before strict JWT binding was turned on, so it lists the three runtime accounts. After your hardened deploy, the CLI command lists five accounts, adding the FinVault and RetailStream demo caller accounts.",
      "This view confirms identities and key counts, not IAM role bindings. Between services, the starter uses Cloud Run metadata-server OIDC tokens and IAM Credentials impersonation for demo callers rather than Cloud STS token exchange.",
    ],
  },

  // ---- GATE 4: Steps 18-21 (Evals, KMS Custody & Teardown) ----
  {
    stepNum: "18",
    pill: "SIMULATION",
    phase: "LOCAL EVALS",
    title: "Step 18: Run Local Core Evaluation Gate (2 of 8)",
    shot: path.join(RB_SHOTS, "step_18_evals_and_gates.png"),
    cmd: "cd \"$(git rev-parse \\\n  --show-toplevel)\"\nE=run_agentic_eval_framework\npython3 -B \"scripts/${E}.py\" \\\n  --mode core",
    cards: [
      { h: "1. Local Core Mode", b: "Runs 2 of 8 checks in-process: 24/24 x k=5 (120 runs) & 22/22 red-team." },
      { h: "2. Scope Note", b: "0 Triad-specific P1 cases; 12/22 P2 probes test local server.py portal." },
      { h: "3. OWASP Excerpt", b: "Shot appends 4 of 5 live /health headers (permissions-policy omitted)." },
    ],
    notes: [
      "Moving into our final gate, let's run the local Agentic Evaluation Framework in core mode from the repository root. It executes two of the eight evaluation checks in-process and completes in well under a second.",
      "Let's be exact about what core mode covers: the trajectory check runs 24 cases five times across Patterns A, B, C, and shared hops, with zero Triad-specific trajectories. The red-team check runs 10 runtime probes plus 12 HTTP probes against a local ephemeral portal server.",
      "The bottom of the December 14 screenshot also shows a separate curl excerpt of four of the five OWASP headers from the live Orchestrator health endpoint, omitting permissions-policy. Live Triad verification comes next in Step 19.",
    ],
  },
  {
    stepNum: "19",
    pill: "LIVE EVALS",
    phase: "E1-E5 SCORECARD",
    title: "Step 19: Run Live E1-E5 Evaluation Scorecard",
    shot: path.join(RB_SHOTS, "step_20_live_prod_eval_scorecard.png"),
    cmd: "cd \"$(git rev-parse \\\n  --show-toplevel)\"\nS=eval_live_deployment.py\nK=decision-guide-agentic-triad\npython3 -B \"scripts/$S\" \\\n  --stack \"$K\" \\\n  --require-prod-posture \\\n  --allow-sandbox-ingress \\\n  --with-llm-judge",
    cards: [
      { h: "1. E1-E2 Checks", b: "OWASP 5/5, strict_jwt, HSM, alert channel, card, forged ctx, 200/403, spoof." },
      { h: "2. E3-E4 Scope", b: "n=5 seq. (p50 1607ms, p95 1804ms). E4: LIMIT 10, len=64, SSN regex only." },
      { h: "3. E5 Judge Note", b: "Scores 1 answer (5/5/5). Stdout omits judge_model; pass --out JSON to check." },
    ],
    notes: [
      "Now let's run the live E1 through E5 scorecard against your deployed Triad while it's still online. E1 checks all five OWASP headers, unauthenticated and forged-token rejection, self-reported health posture, and the attached alert channel; E2 checks the card, forged context rejection, 200, 403, and body spoofing.",
      "E3 measures five sequential requests, showing 1,606.89 ms median and 1,803.77 ms p95 in the December 14 capture, so treat it as a smoke check rather than a load test. E4 inspects the latest 10 BigQuery rows for 64-character hashes, both 200 and 403 statuses, and an SSN regex only.",
      "E5 grades one live Gemini response, scoring 5, 5, and 5 here, trying gemini-3.1-pro-preview with a fallback to gemini-3.5-flash-lite. Stdout doesn't print which judge model answered, so pass --out to inspect the JSON, and note that a skipped E5 still yields a pass when live Gemini is off.",
    ],
  },
  {
    stepNum: "20",
    pill: "KMS & IAM",
    phase: "KEY CUSTODY",
    title: "Step 20: Verify Cloud KMS HSM Key & IAM Split",
    shot: path.join(RB_SHOTS, "step_21_prod_hardening_kms_monitoring.png"),
    cmd: "PATH=\"$HOME/.local/bin:$PATH\"\ncd \"$(git rev-parse \\\n  --show-toplevel)/examples\"\ncd decision-guide-agentic-triad\nKV=$(terraform \\\n  -chdir=terraform output \\\n  -raw kms_signing_key_version)\nK=\"${KV%/cryptoKeyVersions/*}\"\ngcloud kms keys \\\n  get-iam-policy \"$K\"",
    cards: [
      { h: "1. HSM P-256 Key", b: "Shot: Versions tab (HSM, FIPS 140-2 L3, EC P-256 SHA256, v1 Enabled)." },
      { h: "2. IAM Split (CLI)", b: "Orch & Spec share signerVerifier; MCP holds publicKeyViewer only." },
      { h: "3. Alert & Prod", b: "5xx alert is on Orchestrator (ALIGN_DELTA >1/min). Add VPC egress for prod." },
    ],
    notes: [
      "Before tearing down, let's verify the Cloud KMS signing key and its IAM bindings. The December 13 screenshot shows the Versions tab for triad-ctx-es256-hsm in us-central1: HSM protection level, which is FIPS 140-2 Level 3, asymmetric sign, and version 1 enabled with EC P-256 SHA-256.",
      "Because the screenshot doesn't show the Permissions tab or Cloud Monitoring, run the get-iam-policy command on the left. You'll confirm the MCP Gateway holds publicKeyViewer only, while the Orchestrator and Specialist share signerVerifier on this single starter key.",
      "The optional 5xx alert policy watches the Orchestrator, not the MCP Gateway, using ALIGN DELTA plus REDUCE SUM for more than one error per minute. Before applying prod.tfvars.example, attach Direct VPC egress with Private Google Access so restricted-ingress calls still route.",
    ],
  },
  {
    stepNum: "21",
    pill: "TEARDOWN",
    phase: "CLEANUP & NEXT",
    title: "Step 21: Tear Down Stack & Check KMS State",
    shot: path.join(RB_SHOTS, "step_19_destroy_and_troubleshoot.png"),
    cmd: "PATH=\"$HOME/.local/bin:$PATH\"\ncd \"$(git rev-parse \\\n  --show-toplevel)/examples\"\ncd decision-guide-agentic-triad\nKV=$(terraform \\\n  -chdir=terraform output \\\n  -raw kms_signing_key_version)\n./destroy.sh\ngcloud kms keys versions \\\n  describe \"$KV\"",
    cards: [
      { h: "1. KMS 30-Day Wait", b: "v1 enters DESTROY_SCHEDULED (billed until DESTROYED; then delete key/ring)." },
      { h: "2. Leftover Items", b: "AR repo cymbal-ge-examples & enabled APIs stay; delete repo if unused." },
      { h: "3. Shot & Prompt", b: "destroy.sh asks [y/N] in TTY. Shot: Dec 14 read-only cat (pre-prompt)." },
    ],
    notes: [
      "Last, once you've finished every check, save the KMS key version path before clearing Terraform state, then run destroy.sh and confirm when prompted in your terminal. That's what deletes the three Cloud Run services, BigQuery dataset, service accounts, and optional alert policy.",
      "Terraform schedules KMS key version 1 into DESTROY SCHEDULED, which you confirm with the describe command right after. Key versions stay billed during the default 30-day wait until DESTROYED, after which you can delete the version, key, and empty key ring; also delete the cymbal-ge-examples Artifact Registry repo manually if unused.",
      "Note that the screenshot shows a read-only cat of the December 14 destroy script rather than a live destroy run, before we added the interactive prompt and billing notice. If you hit 403s earlier, check IAM propagation or strict JWT caller mapping. Thanks for watching.",
    ],
  },
];

const DIVIDERS = {
  0: {
    gate: "GATE 01 OF 04",
    title: "Phase 1: Setup, Terraform & Hardened Deploy",
    sub: "Steps 01-07: Console, Cloud Shell, starter clone, IaC review, and 38-resource deploy.",
    notes: [
      "Welcome to Gate one of our Decision Guide companion runbook. Over the next seven steps, you'll pick a billing-enabled sandbox project, open Cloud Shell, clone the starter, review the Terraform config, and deploy the hardened stack.",
      "We'll enable all four opt-in flags on deploy.sh, or pick hardened mode from its interactive prompt, so strict JWT tenant binding, Cloud KMS HSM signing, live Gemini, and the Orchestrator 5xx alert policy are all active.",
      "By the end of this phase, you'll have 38 Terraform-managed resources running cleanly in one project, ready for live A2A discovery and delegation checks.",
    ],
  },
  7: {
    gate: "GATE 02 OF 04",
    title: "Phase 2: Triad Services, A2A Card & Live Proof",
    sub: "Steps 08-13: Orchestrator IAM, A2A card, tests, 200/403 & MCP IAM.",
    notes: [
      "We've reached Gate two, where we inspect the three-service Triad and verify tenant isolation live. First you'll check the Orchestrator's Security tab and fetch the Specialist's A2A v0.3.0 discovery card.",
      "Next you'll run the nine local unit tests, then execute verify.sh to prove FinVault succeeds with HTTP 200 while RetailStream is blocked with HTTP 403 on FinVault's wire-ledger tool.",
      "We'll close this phase with a design-only comparison against the Integration Connectors wizard and a CLI check of the MCP Tool Gateway's invoker policy.",
    ],
  },
  13: {
    gate: "GATE 03 OF 04",
    title: "Phase 3: BigQuery Ledger, Logs & IAM",
    sub: "Steps 14-17: Zero-PII BigQuery rows, 9-column schema, Logs Explorer, and keyless SAs.",
    notes: [
      "Welcome to Gate three, focused on observability, schema hygiene, and runtime identities. You'll query the BigQuery telemetry ledger from Cloud Shell and verify all nine required columns with zero raw prompt text.",
      "Then you'll inspect Orchestrator entries in Logs Explorer using a valid regex filter, noting where the starter emits plain-text logs instead of structured OpenTelemetry spans.",
      "We'll wrap up by listing your deployment's keyless service accounts and distinguishing the three runtime identities from the two optional demo caller accounts.",
    ],
  },
  17: {
    gate: "GATE 04 OF 04",
    title: "Phase 4: Evals, KMS Custody & Teardown",
    sub: "Steps 18-21: Local core evals, live E1-E5 scorecard, KMS HSM IAM, and cleanup last.",
    notes: [
      "Welcome to Gate four, our final evaluation and cleanup phase. You'll run the local core evaluation check first, then execute the live E1 through E5 scorecard while your Triad is still running.",
      "Next you'll verify the Cloud KMS HSM P-256 signing key and inspect its IAM bindings to confirm the MCP Tool Gateway holds publicKeyViewer only, while noting the shared starter signing key.",
      "Finally, Step 21 runs teardown last so you never delete resources early, and checks that the KMS key version enters its 30-day scheduled destruction window.",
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
    ct = ct.replace("PptxGenJS Presentation", "Google Cloud Decision Guide Companion Runbook")
    if cur_user:
        ct = re.sub(re.escape(cur_user) + r"[^\\s<]*", "Google Cloud Architecture", ct, flags=re.I)
    files["docProps/core.xml"] = ct.encode("utf-8")

if "docProps/app.xml" in files:
    at = files["docProps/app.xml"].decode("utf-8", "ignore")
    at = at.replace("PptxGenJS", "Google Cloud")
    files["docProps/app.xml"] = at.encode("utf-8")

# Ensure hyperlink theme color has high contrast (#FCD34D) on the dark #0F172A command card
for tname in [k for k in files if re.match(r"^ppt/theme/theme\\d+\\.xml$", k)]:
    tt = files[tname].decode("utf-8", "ignore")
    tt = re.sub(r'(<a:hlink>\\s*<a:srgbClr val=")[0-9A-Fa-f]{6}(")', r'\\g<1>FCD34D\\2', tt)
    tt = re.sub(r'(<a:folHlink>\\s*<a:srgbClr val=")[0-9A-Fa-f]{6}(")', r'\\g<1>FDE68A\\2', tt)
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
  // Sanity-check all 21 screenshots exist and are unique, and enforce command/text budgets
  const seenShots = new Set();
  for (const st of STEPS) {
    if (!fs.existsSync(st.shot)) throw new Error(`Missing screenshot: ${st.shot}`);
    if (seenShots.has(st.shot)) throw new Error(`Duplicate screenshot: ${st.shot}`);
    seenShots.add(st.shot);
    if (st.title.includes("—") || st.cards.some((c) => c.h.includes("—") || c.b.includes("—"))) {
      throw new Error(`Em-dash found in Step ${st.stepNum}`);
    }
    if (st.notes.some((n) => n.includes("—") || n.includes("_") || n.includes("*"))) {
      throw new Error(`Banned punctuation (—/_/*) in Step ${st.stepNum} notes`);
    }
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

  const total = 1 + 1 + Object.keys(DIVIDERS).length + STEPS.length; // 27
  const pptx = new PptxGenJS();
  pptx.layout = "LAYOUT_16x9";
  pptx.author = "Google Cloud Architecture";
  pptx.company = "Google Cloud";
  pptx.subject = "Google Cloud Decision Guide Companion Runbook";
  pptx.title = CFG.title;

  const briefSlides = [];
  const shotSlides = [];
  let slideNum = 0;

  // Slide 01: Cover — Centered Dossier Card (Amber, 4 gate rows)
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
    s.addText("COMPANION GUIDE RUNBOOK · 21 STEPS · 4 GATES", {
      x: 1.05, y: 0.52, w: 7.90, h: 0.48,
      fontFace: "Arial", fontSize: 10.5, bold: true, color: CFG.accentLight, valign: "middle", margin: 0,
    });
    s.addText("Decision Guide: A2A Triad - Runbook", {
      x: 1.10, y: 1.28, w: 7.80, h: 0.60,
      fontFace: "Arial", fontSize: 25, bold: true, color: INK, margin: 0,
    });
    s.addText("3-service A2A v0.3 + MCP starter, Cloud KMS HSM ES256, BigQuery ledger & E1-E5 evals.", {
      x: 1.10, y: 1.96, w: 7.80, h: 0.48,
      fontFace: "Arial", fontSize: 12, color: SLATE, margin: 0,
    });

    const gates = [
      "GATE 1 · Steps 01-07: Setup, Terraform & Hardened Deploy",
      "GATE 2 · Steps 08-13: Triad Services, A2A Card & Live Proof",
      "GATE 3 · Steps 14-17: BigQuery Ledger, Logs & IAM",
      "GATE 4 · Steps 18-21: Evals, KMS Custody & Teardown",
    ];
    gates.forEach((txt, i) => {
      const y = 2.62 + i * 0.55;
      s.addShape(pptx.ShapeType.roundRect, {
        x: 1.10, y, w: 7.80, h: 0.46, rectRadius: 0.06,
        fill: { color: CFG.accentTint }, line: { color: CFG.accentBorder, width: 0.8 },
      });
      s.addText(txt, {
        x: 1.28, y: y + 0.03, w: 7.44, h: 0.40,
        fontFace: "Arial", fontSize: 10.5, bold: true, color: CFG.accentDark, valign: "middle", margin: 0,
      });
    });

    addFooter(s, slideNum, total, 0.80, 9.20);
    s.addNotes([
      "Hi everyone, let's walk through the live implementation runbook for the companion Decision Guide and its three-service A2A Triad starter on Google Cloud. It covers 21 ordered steps across four gates, finishing with teardown last.",
      "You'll deploy an authenticated Orchestrator, Specialist, and MCP Tool Gateway on Cloud Run, sign tenant context tokens with Cloud KMS HSM ES256, and inspect a nine-column zero-PII BigQuery telemetry ledger.",
      "We'll also run the live E1 through E5 evaluation scorecard and call out every sandbox simplification honestly so you can see what to harden before production. Every command specifies its folder and flags so you can follow straight through.",
    ].join("\n\n"));
    briefSlides.push({
      slideNumber: slideNum, slideClass: "cover",
      layout: "centered-security-clearance-card-cover", role: "cover",
      actionTitle: "Decision Guide: A2A Triad - Runbook",
    });
  }

  // Slide 02: Three-Service Triad Resource Map & Starter Scope (Amber top-band table)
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
    s.addText("Three-Service Triad Resource Map & Starter Scope", {
      x: 2.68, y: 0.14, w: 7.02, h: 0.38,
      fontFace: "Arial", fontSize: 14.5, bold: true, color: "FFFFFF", valign: "middle", margin: 0,
    });

    const hdr = (text, bg) => ({ text, options: { bold: true, color: "FFFFFF", fill: { color: bg }, fontSize: 10.5 } });
    const keyCell = (text) => ({ text, options: { bold: true, color: CFG.accentDark, fill: { color: CFG.accentTint }, fontSize: 10.5 } });
    const rows = [
      [hdr("Layer", CFG.accentDark), hdr("A2A Orchestrator (Hop 1)", CFG.accent), hdr("A2A Specialist (Hop 2)", "78350F"), hdr("MCP Tool Gateway (Hop 3)", "0F766E")],
      [keyCell("Compute"), "cymbal-p4-a2a-orch-<id>\nGen2, no VPC attach", "cymbal-p4-a2a-spec-<id>\nGen2, no VPC attach", "cymbal-p4-mcp-gw-<id>\nGen2, no VPC attach"],
      [keyCell("Runtime SA"), "cymbal-a2a-orc-<id>\nbq.dataEditor + jobUser", "cymbal-a2a-spc-<id>\n+ aiplatform.user (opt-in)", "cymbal-mcp-gw-<id>\nNo BQ or aiplatform IAM"],
      [keyCell("KMS & Auth"), "signerVerifier (shared key)\nMints ctx+jwt (300s)", "signerVerifier (same key)\nRe-mints ctx+jwt (no scope)", "publicKeyViewer ONLY\nVerifies ES256 & aud"],
      [keyCell("Role & Scope"), "POST /v1/triad/execute\nWrites BQ (insert_rows_json)", "Serves AgentCard + /v1/card\nCalls gemini-3.5-flash", "POST /v1/mcp/invoke (stub)\nIn-memory MCP_TOOL_ACL"],
    ];
    s.addTable(rows, {
      x: 0.30, y: 0.88, w: 9.40,
      colW: [1.30, 2.70, 2.70, 2.70],
      rowH: [0.44, 0.76, 0.76, 0.78, 0.76],
      fontFace: "Arial", fontSize: 10.5, color: INK, valign: "middle",
      border: { type: "solid", color: BORDER, pt: 0.8 },
      fill: { color: "FFFFFF" }, autoPage: false,
    });

    s.addShape(pptx.ShapeType.roundRect, {
      x: 0.30, y: 4.56, w: 9.40, h: 0.56, rectRadius: 0.06,
      fill: { color: CFG.accentTint }, line: { color: CFG.accentBorder, width: 0.8 },
    });
    s.addText(
      "1 shared FastAPI image (ingress: ALL; strict JWT adds 2 caller SAs). Prod: per-hop KMS keys, VPC egress + PGA, Agent Registry, HMAC-SHA256, OTel.",
      { x: 0.46, y: 4.60, w: 9.08, h: 0.48, fontFace: "Arial", fontSize: 10.5, color: CFG.accentDark, valign: "middle", margin: 0 }
    );

    addFooter(s, slideNum, total, 0.30);
    s.addNotes([
      "Before running any command, let's map the three Cloud Run services and their real permissions so nothing gets conflated. Only the Orchestrator holds BigQuery dataEditor and jobUser roles and writes telemetry rows, while the Specialist optionally holds Vertex AI User to call Gemini 3.5 Flash.",
      "On Cloud KMS, both the Orchestrator and Specialist share signerVerifier on one key in this minimal starter, and the context token carries no scope claim. Only the MCP Tool Gateway is restricted to publicKeyViewer, checking the ES256 signature and the target audience mcp://cymbal/tool-gateway.",
      "All three services run one shared FastAPI image with every route mounted and sandbox ingress set to All; strict JWT mode also adds two demo caller service accounts for FinVault and RetailStream. Before production, split per-hop KMS keys, attach VPC egress with Private Google Access, add Agent Registry and OpenTelemetry, switch to keyed HMAC-SHA256, and revoke operator invoker access on the Specialist.",
    ].join("\n\n"));
    briefSlides.push({
      slideNumber: slideNum, slideClass: "table",
      layout: "triad-resource-scope-matrix", role: "agenda",
      actionTitle: "Three-Service Triad Resource Map & Starter Scope",
    });
  }

  // 4 Gates + 21 Step Slides (exact Pattern B/C Dossier geometry in Amber)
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
        layout: "amber-gate-divider", role: "section_divider",
        actionTitle: dv.title,
      });
    }

    slideNum++;
    shotSlides.push(slideNum);
    const s = pptx.addSlide();
    s.background = { color: "FFFFFF" };

    // Top Dark-Amber Header Band (0..0.66)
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

    // Zone 1: Top 3-Column Bento Strip (y=0.76, 3 x 3.02 x 0.92)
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

    // Zone 2: Bottom-Left Dark Terminal Command Panel (0.30, 1.80, 3.20 x 3.35)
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

    // Zone 3: Bottom-Right Exact 16:9 Screenshot (3.70, 1.80, 5.96 x 3.353)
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
      role: idx === 10 || idx === 14 ? "money_visual" : idx === 18 ? "verification_proof" : idx === 20 ? "next_step_cta" : "runbook_step",
      actionTitle: st.title,
    });
  });

  if (slideNum !== total) throw new Error(`Expected ${total} slides, built ${slideNum}`);

  const outPptx = path.join(REPO_ROOT, CFG.outRel);
  await pptx.writeFile({ fileName: outPptx });
  sanitizeAndVerifyPptx(outPptx);

  // Clear old preview PNGs so count matches strictly (27)
  const prevDir = path.join(REPO_ROOT, "slides/previews/decision-guide-runbook");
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
      slug: "decision-guide-agentic-triad-live-implementation-runbook",
      title: CFG.title,
      archetype: "multi-agent-orchestration",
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
        decisionToMake: "Deploy, verify, evaluate, and cleanly tear down the Decision Guide 3-service A2A Triad starter with Cloud KMS HSM ES256 signing and a Zero-PII BigQuery telemetry ledger.",
        architecturalComplexity: "medium",
        consumptionMode: "live-runbook",
      },
      earnedCharts: [],
      visualIdentity: {
        themeFamily: "runbook-dossier-amber",
        primaryAccentHex: "#B45309",
        secondaryAccentHex: "#0F172A",
        coverArchetype: "centered-security-clearance-card-cover",
        chromeStyle: "amber-top-bento-left-terminal-bottom-right-shot",
        layoutVocabulary: [
          "centered-security-clearance-card-cover",
          "triad-resource-scope-matrix",
          "amber-gate-divider",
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
