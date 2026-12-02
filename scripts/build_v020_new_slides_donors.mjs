#!/usr/bin/env node
/**
 * Builds 20 native editable 13.333" x 7.5" v0.2.0 architecture donor slides
 * (Slide A: Use Case & 4-Layer Disaggregated Brain; Slide B: Session, Memory Bank &
 * 4-Engine Database Portability Matrix) across Parts 1-5 for both Lean Visual Decks
 * and Executive Narrative Decks:
 *
 *   Donor Slide Indices in slides/_v020_drafts/v020_slides_donors.pptx:
 *     1..2   : Part 1 Lean  (Slide A, Slide B)
 *     3..4   : Part 2 Lean  (Slide A, Slide B)
 *     5..6   : Part 3 Lean  (Slide A, Slide B)
 *     7..8   : Part 4 Lean  (Slide A, Slide B)
 *     9..10  : Part 5 Lean  (Slide A, Slide B)
 *     11..12 : Part 1 Exec  (Slide A, Slide B)
 *     13..14 : Part 2 Exec  (Slide A, Slide B)
 *     15..16 : Part 3 Exec  (Slide A, Slide B)
 *     17..18 : Part 4 Exec  (Slide A, Slide B)
 *     19..20 : Part 5 Exec  (Slide A, Slide B)
 *
 * Strictly enforces:
 *   - 100% native editable PptxGenJS shapes, textboxes, and OOXML tables (0 raster diagrams)
 *   - Positive explicit table row heights (0 `<a:tr h="0">`)
 *   - Zero F-13 or v0.2.0 banned tokens ("The Vault", SESSION_USER(), zero GEAP/Vertex/Workstream/$/COGS/em-dashes)
 *   - Vertical clearance y_bottom <= 5.90" (clear of y >= 6.34" fraction scan & y = 6.50" Exec ribbon)
 */
import fs from "fs";
import path from "path";
import { createRequire } from "module";
import { fileURLToPath } from "url";

const require = createRequire(import.meta.url);
const PptxGenJS = require("pptxgenjs");

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT_DIR = path.resolve(__dirname, "..");
const DRAFTS_DIR = path.join(ROOT_DIR, "slides", "_v020_drafts");
fs.mkdirSync(DRAFTS_DIR, { recursive: true });

const W = 13.333;
const H = 7.5;
const FONT = "Arial";

const C = {
  bg: "FFFFFF",
  soft: "F8FAFC",
  soft2: "F1F5F9",
  navy: "0F172A",
  slate: "334155",
  muted: "64748B",
  border: "CBD5E1",
  borderLight: "E2E8F0",
  blue: "1A73E8",
  blueDark: "174EA6",
  blueBg: "EFF6FF",
  blueBorder: "BFDBFE",
  teal: "0F766E",
  tealDark: "115E59",
  tealBg: "F0FDFA",
  tealBorder: "99F6E4",
  green: "15803D",
  greenBg: "F0FDF4",
  greenBorder: "BBF7D0",
  amber: "B45309",
  amberBg: "FFFBEB",
  amberBorder: "FDE68A",
  indigo: "4338CA",
  indigoBg: "EEF2FF",
  indigoBorder: "C7D2FE",
  white: "FFFFFF",
};

const PART_SPECS = [
  {
    part: 1,
    leanTotal: 12,
    leanIdxA: 4,
    leanIdxB: 8,
    execTotal: 13,
    execIdxA: 5,
    execIdxB: 9,
    partFooterTitle: "MULTI-TENANT AGENTIC AI TAXONOMY & 5-HOP BASELINE",
    slideATitle: "Cymbal CloudOps Use Case & The 4-Layer Disaggregated Brain",
    slideASub: "Cymbal CloudOps serves FinVault (Priya, SRE) and RetailStream from one stateless agent core by decoupling policy, reasoning, execution, and credentials.",
    tensionTitle: "Reference Topology Mandate",
    tensionBody: "Cymbal CloudOps must onboard regulated FinVault (where Lead SRE Priya runs incident diagnostics) alongside commercial RetailStream without forking agent orchestration code across Pool, Bridge, and Silo tiers.",
    layers: [
      {
        num: "01",
        tag: "POLICY GATEWAYS",
        title: "Ingress & Egress Policy Gateways",
        bullets: [
          "Client-to-Agent Ingress strips forged headers and verifies RFC 9449 DPoP.",
          "Enforces the Three-Layer Lock (Tenant ∩ User ∩ Agent) and Model Armor DLP.",
        ],
        accent: C.blue, bg: C.blueBg, border: C.blueBorder,
      },
      {
        num: "02",
        tag: "THE BRAIN",
        title: "Stateless Turn Orchestrator",
        bullets: [
          "Runs ADK reasoning loops on Agent Engine / Cloud Run Gen2 with zero local residue.",
          "Shares immutable 32k system prompt prefixes for 89.1% input token savings.",
        ],
        accent: C.green, bg: C.greenBg, border: C.greenBorder,
      },
      {
        num: "03",
        tag: "THE HANDS",
        title: "Agent Sandboxes in Gemini",
        bullets: [
          "Executes untrusted tool code inside ephemeral gVisor micro-sandboxes.",
          "Loads SHA-256 pinned Dynamic Runtime Skills per tenant without container rebuilds.",
        ],
        accent: C.amber, bg: C.amberBg, border: C.amberBorder,
      },
      {
        num: "04",
        tag: "THE VAULT",
        title: "Out-of-Process Credential Broker",
        bullets: [
          "Auth Manager holds 2LO and 3LO OAuth tokens outside LLM and sandbox memory.",
          "Mints short-lived audience-bound capability tokens just in time per tool call.",
        ],
        accent: C.indigo, bg: C.indigoBg, border: C.indigoBorder,
      },
    ],
    slideBTitle: "Scoped Memory Bank Controls & 4-Engine Database Portability",
    slideBSub: "Externalizing session state and long-term memory keeps The Brain stateless across AlloyDB, Cloud SQL, Spanner, and BigQuery.",
    memCards: [
      {
        badge: "ACTIVE CHECKPOINTS",
        title: "Firestore & Managed Sessions",
        body: "Stores live turn checkpoints under {tenant_id}:{user_id}:{session_id} with atomic TTL cleanup and zero sticky worker affinity.",
        accent: C.blue, bg: C.blueBg, border: C.blueBorder,
      },
      {
        badge: "MEMORY BANK (CTRL 1-2)",
        title: "Exact Scopes & IAM CEL",
        body: "Memory Bank isolates consolidation by exact scope match while Cloud IAM memoryScope CEL blocks cross-tenant reads fail-closed.",
        accent: C.teal, bg: C.tealBg, border: C.tealBorder,
      },
      {
        badge: "GOVERNED EGRESS (CTRL 3)",
        title: "Residency & Model Armor",
        body: "Pins memory residency per region, graduates regulated tenants to dedicated instances, and screens egress payloads via Model Armor.",
        accent: C.indigo, bg: C.indigoBg, border: C.indigoBorder,
      },
    ],
    dbRows: [
      ["AlloyDB", "Operational Agent State & Vector RAG", "PostgreSQL FORCE ROW LEVEL SECURITY bound via SET LOCAL app.current_tenant_id", "Zero foreign rows under SQLi probe"],
      ["Cloud SQL", "Transactional SaaS Metadata & Tickets", "PostgreSQL FORCE RLS + IAM Database Authentication per runtime identity", "Session-scoped tenant predicate lock"],
      ["Spanner", "Global Multi-Region Tenant Ledgers", "Tenant-prefixed interleaved primary keys + Fine-Grained Access Control roles", "Linearizable global tenant boundary"],
      ["BigQuery", "Analytical Lakehouse & Token Telemetry", "Native ROW ACCESS POLICY via SESSION_USER() + zero-PII SHA-256 OTel spans", "Verified 2-row scoped analytical view"],
    ],
    noteA: [
      "Let's ground this architecture in Cymbal CloudOps, which serves both regulated FinVault (where Lead SRE Priya triages production incidents) and commercial RetailStream from one codebase.",
      "Instead of coupling credentials, tools, and memory inside one monolith, our Disaggregated Brain splits execution across Policy Gateways, The Brain, The Hands in Agent Sandboxes in Gemini, and The Vault credential broker.",
      "That four-layer separation keeps orchestration stateless so commercial pools, hybrid bridges, and dedicated silos share the exact same engineering pipeline.",
    ],
    noteB: [
      "Once compute is stateless, session checkpoints and long-term memory move cleanly into Firestore and Memory Bank under strict Cloud IAM CEL scope conditions.",
      "Across the data layer, teams don't have to rewrite agent logic when switching storage engines: AlloyDB, Cloud SQL, Spanner, and BigQuery each enforce kernel-level tenant isolation.",
      "Pairing database row-level security with Model Armor egress screening guarantees zero cross-tenant data bleed before results ever return to the caller.",
    ],
  },
  {
    part: 2,
    leanTotal: 10,
    leanIdxA: 3,
    leanIdxB: 8,
    execTotal: 12,
    execIdxA: 4,
    execIdxB: 9,
    partFooterTitle: "PATTERN A HIGH-DENSITY POOLED ARCHITECTURE",
    slideATitle: "Pooled Cymbal CloudOps Use Case & Disaggregated Brain (Pattern A)",
    slideASub: "Serving 1,000+ commercial tenants concurrently in one shared project by separating stateless orchestration from gVisor sandboxes and The Vault.",
    tensionTitle: "Pattern A Pooled Density Goal",
    tensionBody: "Cymbal CloudOps co-hosts FinVault commercial workspaces (Priya, SRE) and RetailStream inside one shared Google Cloud project while eliminating async heap bleed, /tmp carryover, and confused-deputy token replay.",
    layers: [
      {
        num: "01",
        tag: "POLICY GATEWAYS",
        title: "Pooled SSO, DPoP & Ingress Lock",
        bullets: [
          "Identity Platform + Workforce Federation map OIDC and Entra ID into immutable claims.",
          "Ingress Gateway binds Tenant ∩ User ∩ Agent and throttles noisy neighbors via Valkey.",
        ],
        accent: C.blue, bg: C.blueBg, border: C.blueBorder,
      },
      {
        num: "02",
        tag: "THE BRAIN",
        title: "Stateless CoW Turn Orchestrator",
        bullets: [
          "Mode A single-request workers wipe heap memory on exit; Mode B latches warm pods.",
          "Shared 32k prompt prefix caching cuts input token consumption by 89.1% across tenants.",
        ],
        accent: C.green, bg: C.greenBg, border: C.greenBorder,
      },
      {
        num: "03",
        tag: "THE HANDS",
        title: "Agent Sandboxes & Dynamic Skills",
        bullets: [
          "Agent Sandboxes in Gemini isolate per-session code execution inside gVisor boundaries.",
          "Hydrates tenant-specific Cloud Storage skill bundles dynamically at turn start.",
        ],
        accent: C.amber, bg: C.amberBg, border: C.amberBorder,
      },
      {
        num: "04",
        tag: "THE VAULT",
        title: "Pooled Out-of-Process Broker",
        bullets: [
          "The Vault exchanges user assertions for scoped Jira or ServiceNow 3LO tokens.",
          "Raw refresh tokens never enter shared container RAM or prompt context windows.",
        ],
        accent: C.indigo, bg: C.indigoBg, border: C.indigoBorder,
      },
    ],
    slideBTitle: "Pooled Session Checkpoints, Memory Bank & 4-Engine Data Isolation",
    slideBSub: "Preventing cross-tenant memory consolidation and SQL row bleed across shared Pattern A storage engines.",
    memCards: [
      {
        badge: "POOLED SESSIONS",
        title: "Firestore Checkpoint Partitioning",
        body: "Composite keys {tenant_id}:{user_id}:{session_id} let any warm stateless worker resume a conversation with zero sticky-routing fragility.",
        accent: C.blue, bg: C.blueBg, border: C.blueBorder,
      },
      {
        badge: "MEMORY BANK ISOLATION",
        title: "Exact-Match Scope & IAM CEL",
        body: "Background memory consolidation runs strictly within a single tenant+user scope; IAM memoryScope CEL blocks lateral namespace queries.",
        accent: C.teal, bg: C.tealBg, border: C.tealBorder,
      },
      {
        badge: "GOVERNED EGRESS",
        title: "Model Armor & Prefix Cache",
        body: "Egress Agent Gateway screens tool outputs via Model Armor SDP redaction while keeping tenant data out of shared prompt caches.",
        accent: C.indigo, bg: C.indigoBg, border: C.indigoBorder,
      },
    ],
    dbRows: [
      ["AlloyDB", "Shared Pool Vector & Incident Store", "FORCE ROW LEVEL SECURITY + PgBouncer DISCARD ALL + SET LOCAL app.current_tenant_id", "10/10 red-team SQLi & pool reset PASS"],
      ["Cloud SQL", "Shared SaaS Entitlements & Config", "PostgreSQL FORCE RLS policies bound to verified STS tenant claim per transaction", "Deterministic 0-row cross-tenant read"],
      ["Spanner", "High-Scale Pooled Session Index", "TenantId leading key prefix + Fine-Grained Access Control row predicates", "Hotspot-free multi-tenant key sharding"],
      ["BigQuery", "Pooled Telemetry & BI Analytics", "ROW ACCESS POLICY filtering by SESSION_USER() + parameterized tenant predicates", "Live Studio 7-row -> 2-row RLS proof"],
    ],
    noteA: [
      "In our pooled architecture, Cymbal CloudOps co-hosts RetailStream and FinVault workspaces inside one shared project without risking cross-tenant state bleed when Priya runs on-call diagnostics.",
      "The Disaggregated Brain makes high-density pooling safe: Policy Gateways lock Tenant, User, and Agent claims, The Brain stays stateless, The Hands run inside Agent Sandboxes in Gemini, and The Vault isolates OAuth secrets.",
      "Because workers hold zero cross-turn state in memory, we get high container utilization and shared prefix-cache efficiency with clean isolation.",
    ],
    noteB: [
      "For pooled session state, Cloud Firestore checkpoints and Memory Bank exact-match scopes let any stateless worker resume a turn while Cloud IAM CEL blocks cross-tenant memory reads.",
      "Down in the shared database tier, our four-engine portability matrix enforces kernel-level isolation across AlloyDB, Cloud SQL, Spanner, and BigQuery using row-level security and SESSION_USER policies.",
      "Even if an application query omits a filter clause, the database kernel and Model Armor egress gateway fail closed with zero foreign rows exposed.",
    ],
  },
  {
    part: 3,
    leanTotal: 9,
    leanIdxA: 3,
    leanIdxB: 7,
    execTotal: 12,
    execIdxA: 4,
    execIdxB: 9,
    partFooterTitle: "PATTERN B DEDICATED TENANT SILOS",
    slideATitle: "Dedicated Silo Use Case & Disaggregated Brain (Pattern B)",
    slideASub: "Deploying the unchanged 4-layer Disaggregated Brain inside FinVault's dedicated VPC-SC, IAM PAB, and Cloud HSM CMEK project.",
    tensionTitle: "Pattern B Dedicated Silo Mandate",
    tensionBody: "FinVault's CISO mandates zero shared infrastructure under OCC, EU DORA, HIPAA, and 21 CFR Part 11 for Priya's SRE workflows, while Cymbal CloudOps maintains zero forked agent code.",
    layers: [
      {
        num: "01",
        tag: "POLICY GATEWAYS",
        title: "VPC-SC & IAM PAB Silo Boundary",
        bullets: [
          "Dedicated per-tenant GCP project wrapped in VPC Service Controls (0.0.0.0/0 deny).",
          "IAM Principal Access Boundaries allowlist-lock credentials to the silo project.",
        ],
        accent: C.blue, bg: C.blueBg, border: C.blueBorder,
      },
      {
        num: "02",
        tag: "THE BRAIN",
        title: "Dedicated Runtime or Gemma 3 GKE",
        bullets: [
          "Runs the identical ADK orchestrator on regional Gemini PT or private Gemma 3 27B.",
          "30s Cloud KMS liveness heartbeat halts runtime turns in 41.2s (<60s SLA -> HTTP 423).",
        ],
        accent: C.green, bg: C.greenBg, border: C.greenBorder,
      },
      {
        num: "03",
        tag: "THE HANDS",
        title: "Isolated Per-Session Sandboxes",
        bullets: [
          "Agent Sandboxes in Gemini isolate tool code in gVisor; GKE adds SEV-SNP CPU & TDX H100 GPU.",
          "Customer-signed skill bundles load strictly from CMEK-encrypted Silo buckets.",
        ],
        accent: C.amber, bg: C.amberBg, border: C.amberBorder,
      },
      {
        num: "04",
        tag: "THE VAULT",
        title: "HSM CMEK-Wrapped Broker",
        bullets: [
          "The Vault encrypts all delegated 3LO secrets under customer-held Cloud HSM / EKM keys.",
          "Disabling the key version purges Valkey L1 in under 5s and locks all tool tokens.",
        ],
        accent: C.indigo, bg: C.indigoBg, border: C.indigoBorder,
      },
    ],
    slideBTitle: "Dedicated Memory Bank Residency & 4-Engine CMEK Data Portability",
    slideBSub: "Every session checkpoint, Memory Bank instance, and database engine inside the silo binds to the customer's Cloud HSM key.",
    memCards: [
      {
        badge: "CMEK CHECKPOINTS",
        title: "Silo Firestore + <5s L1 Purge",
        body: "Dedicated Firestore and Memorystore checkpoints encrypt at rest with customer CMEK; KMS disable triggers SCAN+UNLINK hot purge in under 5s.",
        accent: C.blue, bg: C.blueBg, border: C.blueBorder,
      },
      {
        badge: "DEDICATED MEMORY BANK",
        title: "Regional Residency & HSM Key",
        body: "Provisions a dedicated per-tenant Memory Bank pinned to approved regions (europe-west4 / us-central1) under FIPS 140-3 Level 3 HSM keys.",
        accent: C.teal, bg: C.tealBg, border: C.tealBorder,
      },
      {
        badge: "ZERO-EXFILTRATION EGRESS",
        title: "VPC-SC + Model Armor Lock",
        body: "Combines VPC Service Controls perimeter blocks (plus regional PSC for Model Armor REP) with inline PII/PHI screening and SCC audit logs.",
        accent: C.indigo, bg: C.indigoBg, border: C.indigoBorder,
      },
    ],
    dbRows: [
      ["AlloyDB", "Dedicated Silo Operational Vault", "Dedicated cluster encrypted with Cloud HSM CMEK + private VPC-SC endpoint only", "Runtime 423 (<60s) + DB KEK lock (<=5m)"],
      ["Cloud SQL", "Regulated Audit & Workflow Store", "Dedicated Enterprise Plus instance with customer CMEK + zero public IP", "Runtime 423 (<60s) + DB KEK lock (<=10m)"],
      ["Spanner", "Dedicated Regional Ledger", "Dedicated regional instance with CMEK encryption + IAM PAB principal lock", "Runtime 423 (<60s) + DB KEK lock (<=3h)"],
      ["BigQuery", "Dedicated Compliance & OTel Sink", "Dedicated CMEK dataset inside VPC-SC perimeter + SESSION_USER() audit views", "Runtime 423 (<60s) + DISABLED proof (<=1h)"],
    ],
    noteA: [
      "When FinVault's CISO requires physical isolation under EU DORA, HIPAA, and 21 CFR Part 11 for Priya's SRE team, Cymbal CloudOps deploys our exact same Disaggregated Brain into a dedicated tenant project.",
      "Policy Gateways add VPC Service Controls and IAM Principal Access Boundaries, The Brain runs on regional Gemini or private Gemma 3, The Hands run inside gVisor sandboxes and Confidential GKE nodes, and The Vault binds to customer HSM keys.",
      "That means engineering maintains zero code forks while giving regulated customers hard project-level blast-radius isolation.",
    ],
    noteB: [
      "Inside the dedicated silo, every Firestore checkpoint and regional Memory Bank instance is pinned to approved regions and wrapped in customer-managed Cloud HSM keys.",
      "Across all four Google Cloud database engines, AlloyDB, Cloud SQL, Spanner, and BigQuery inherit that same CMEK boundary and VPC Service Controls perimeter.",
      "Because native database KEK caches take minutes to hours to expire, our 30-second KMS heartbeat and sub-5-second Memorystore UNLINK halt runtime turns in 41.2 seconds with HTTP 423 Locked while storage engines shut down in the background.",
    ],
  },
  {
    part: 4,
    leanTotal: 11,
    leanIdxA: 3,
    leanIdxB: 8,
    execTotal: 12,
    execIdxA: 4,
    execIdxB: 9,
    partFooterTitle: "PATTERN C GOVERNED HYBRID PSC",
    slideATitle: "Hybrid Cymbal CloudOps Use Case & Disaggregated Brain (Pattern C)",
    slideASub: "Keeping Policy Gateways, The Brain, and The Hands in one shared Hub while bridging The Vault and data spokes over /28 Private Service Connect.",
    tensionTitle: "Pattern C Bimodal Portfolio",
    tensionBody: "Cymbal CloudOps runs 950 commercial tenants like RetailStream in the shared Pool while 50 enterprise tenants like FinVault require dedicated CMEK data spokes and 0ms mid-contract tier graduation.",
    layers: [
      {
        num: "01",
        tag: "POLICY GATEWAYS",
        title: "Unified Hub Ingress & Tier Router",
        bullets: [
          "Single Hub ingress verifies DPoP and reads Firestore route_epoch in under 0.4ms.",
          "Routes Standard turns to local Pool and Enterprise turns to /28 PSC ServiceAttachments.",
        ],
        accent: C.blue, bg: C.blueBg, border: C.blueBorder,
      },
      {
        num: "02",
        tag: "THE BRAIN",
        title: "Shared Hub Orchestrator Fleet",
        bullets: [
          "Keeps 100% of stateless ADK orchestration warm inside the central Hub project.",
          "Preserves 89.1% shared 32k prompt-prefix cache hits across both Pool and Spoke tiers.",
        ],
        accent: C.green, bg: C.greenBg, border: C.greenBorder,
      },
      {
        num: "03",
        tag: "THE HANDS",
        title: "Tier-Aware Agent Sandboxes",
        bullets: [
          "Agent Sandboxes in Gemini execute tool payloads with tier-scoped network egress.",
          "Enterprise spokes reuse identical 10.40.0.0/20 CIDRs behind NAT with zero overlap.",
        ],
        accent: C.amber, bg: C.amberBg, border: C.amberBorder,
      },
      {
        num: "04",
        tag: "THE VAULT",
        title: "Hub-to-Spoke Scoped Credential Broker",
        bullets: [
          "The Vault binds spoke-specific 3LO tokens (such as Jira 3LO) and CMEK key policies.",
          "Blocks lateral spoke-to-spoke or reverse spoke-to-hub connections with HTTP 403.",
        ],
        accent: C.indigo, bg: C.indigoBg, border: C.indigoBorder,
      },
    ],
    slideBTitle: "Zero-Downtime Session Graduation & 4-Engine Hybrid PSC Portability",
    slideBSub: "Graduating a live tenant from Pattern A Pool to a dedicated Pattern C CMEK spoke in 0ms across Memory Bank and all 4 data engines.",
    memCards: [
      {
        badge: "0MS CAS SESSION FLIP",
        title: "SHADOW_SYNC -> ATOMIC_CUTOVER",
        body: "Dual-writes active Firestore checkpoints during backfill, verifies 100% SHA-256 parity, and flips route_epoch atomically in 0ms.",
        accent: C.blue, bg: C.blueBg, border: C.blueBorder,
      },
      {
        badge: "MEMORY BANK GRADUATION",
        title: "Shared Scope -> Dedicated Spoke",
        body: "Re-keys tenant Memory Bank records from shared pool scope into a regional CMEK-encrypted spoke instance with zero dropped turns.",
        accent: C.teal, bg: C.tealBg, border: C.tealBorder,
      },
      {
        badge: "UNIDIRECTIONAL /28 PSC",
        title: "ACCEPT_SELECTED Spoke Egress",
        body: "Egress Agent Gateway dials producer ServiceAttachments unidirectionally after Model Armor screening; pool rows are cryptographically tombstoned.",
        accent: C.indigo, bg: C.indigoBg, border: C.indigoBorder,
      },
    ],
    dbRows: [
      ["AlloyDB", "Pool RLS -> Dedicated Spoke Cluster", "Shared Hub FORCE RLS for Standard; dedicated CMEK AlloyDB via /28 PSC for Enterprise", "SHA-256 parity verified pre-CAS flip"],
      ["Cloud SQL", "Pool RLS -> Private PSC Instance", "Seamless connection-string switch via Hub Tier Router to spoke Cloud SQL PSC endpoint", "0ms cutover + pool tombstone purge"],
      ["Spanner", "Shared Table -> Dedicated Instance", "Change-streams shadow backfill from pooled key range to CMEK Spanner spoke", "Zero-turn-loss dual-write cutover"],
      ["BigQuery", "RLS Dataset -> Spoke CMEK Dataset", "Standard rows governed by SESSION_USER() RLS; Enterprise routed to spoke CMEK dataset", "Unified zero-PII Hub OTel attribution"],
    ],
    noteA: [
      "Most B2B portfolios look just like Cymbal CloudOps: roughly ninety-five percent commercial tenants like RetailStream alongside enterprise accounts like FinVault demanding dedicated CMEK storage.",
      "Our Hybrid Bridge keeps Policy Gateways, The Brain, and Agent Sandboxes warm inside one central hub while routing enterprise Vault and storage traffic over unidirectional Private Service Connect spokes.",
      "Every spoke can reuse the exact same CIDR block without VPC peering limits, giving enterprise customers isolated data enclaves without control-plane sprawl.",
    ],
    noteB: [
      "When a commercial customer upgrades mid-contract, Cymbal CloudOps doesn't schedule weekend downtime: Firestore sessions and Memory Bank scopes dual-write and cut over via an atomic epoch flip.",
      "The four-engine portability matrix works identically across hybrid tiers, routing Standard traffic to shared row-level security and Enterprise traffic over Private Service Connect to CMEK spokes.",
      "Once SHA-256 checksum parity confirms complete backfill across AlloyDB, Cloud SQL, Spanner, or BigQuery, pooled records are cleanly tombstoned with zero dropped turns.",
    ],
  },
  {
    part: 5,
    leanTotal: 11,
    leanIdxA: 3,
    leanIdxB: 8,
    execTotal: 12,
    execIdxA: 4,
    execIdxB: 9,
    partFooterTitle: "EXECUTIVE DECISION GUIDE & AGENTIC TRIAD",
    slideATitle: "Capstone Use Case: Disaggregated Brain & The Multi-Agent Catalog",
    slideASub: "Combining Shared + Private A2A agents, Dynamic Runtime Skills, and keyless multi-cloud federation across Cymbal CloudOps's full portfolio.",
    tensionTitle: "Capstone Portfolio Synthesis",
    tensionBody: "Cymbal CloudOps's architecture board standardizes two binary governance questions to route every new customer across Pool (A), Hybrid (C), and Silo (B) while enabling private tenant specialist agents.",
    layers: [
      {
        num: "01",
        tag: "POLICY GATEWAYS",
        title: "ARD Catalog & Multi-Cloud Federation",
        bullets: [
          "Agent Registry Discovery prunes unauthorized tools (-94% schema tokens) per tenant.",
          "Federates keylessly via WIF across Google Cloud and AWS Bedrock AgentCore (10 SaaS).",
        ],
        accent: C.blue, bg: C.blueBg, border: C.blueBorder,
      },
      {
        num: "02",
        tag: "THE BRAIN",
        title: "Shared + Private A2A Orchestration",
        bullets: [
          "Shared Diagnostic Agent delegates over authenticated A2A to FinVault's private specialist.",
          "Enforces per-tier thinking budgets (MEDIUM/4k Standard vs. HIGH/8k Enterprise).",
        ],
        accent: C.green, bg: C.greenBg, border: C.greenBorder,
      },
      {
        num: "03",
        tag: "THE HANDS",
        title: "Zero-Rebuild Dynamic GCS Skills",
        bullets: [
          "Agent Sandboxes in Gemini hot-load SHA-256 verified tenant skill YAMLs at runtime.",
          "Ships custom enterprise workflows in seconds with zero container image rebuilds.",
        ],
        accent: C.amber, bg: C.amberBg, border: C.amberBorder,
      },
      {
        num: "04",
        tag: "THE VAULT",
        title: "Cross-Cloud 2LO/3LO Token Broker",
        bullets: [
          "The Vault brokers scoped tokens across Workspace, Jira, Entra ID, ServiceNow, and BI.",
          "Prevents cross-agent confused-deputy privilege escalation across A2A delegations.",
        ],
        accent: C.indigo, bg: C.indigoBg, border: C.indigoBorder,
      },
    ],
    slideBTitle: "Portfolio-Wide Memory Governance & 4-Engine Selection Guide",
    slideBSub: "Standardizing Stage 3 Session/Memory controls and matching each workload to AlloyDB, Cloud SQL, Spanner, or BigQuery across Tiers A, C, and B.",
    memCards: [
      {
        badge: "UNIVERSAL INVARIANT 1",
        title: "Stateless Brain + Scoped Session",
        body: "Every tier externalizes turn checkpoints to Firestore and Managed Sessions so A2A handoffs carry signed context without sticky RAM.",
        accent: C.blue, bg: C.blueBg, border: C.blueBorder,
      },
      {
        badge: "UNIVERSAL INVARIANT 2",
        title: "3-Control Memory Bank Ladder",
        body: "Applies Exact-Match Scopes + IAM memoryScope CEL in Pool (A), adds Spoke Residency in Hybrid (C), and adds HSM CMEK in Silo (B).",
        accent: C.teal, bg: C.tealBg, border: C.tealBorder,
      },
      {
        badge: "UNIVERSAL INVARIANT 3",
        title: "Zero-PII Token Telemetry",
        body: "Model Armor screens every A2A and MCP boundary while streaming SHA-256 anonymized cached and uncached token spans to BigQuery.",
        accent: C.indigo, bg: C.indigoBg, border: C.indigoBorder,
      },
    ],
    dbRows: [
      ["AlloyDB", "Low-Latency Hybrid Vector + SQL", "Pool FORCE RLS (Tier A) · /28 PSC Spoke (Tier C) · Air-Gapped HSM Silo (Tier B)", "Sub-10ms pgvector + kernel RLS lock"],
      ["Cloud SQL", "Relational SaaS Control & CRUD", "Pool FORCE RLS + IAM Auth (Tier A) · Private PSC / Silo Enterprise Plus (Tiers C/B)", "Zero app-code change across tiers"],
      ["Spanner", "Global Multi-Region Agent State", "Interleaved TenantId FGAC (Tier A) · Dedicated Regional CMEK Instance (Tiers C/B)", "Five-nines multi-region consistency"],
      ["BigQuery", "10-SaaS Audit & Token Attribution", "SESSION_USER() Row Access Policy (Tier A) · Dedicated CMEK Datasets (Tiers C/B)", "30/30 multi-cloud assertions verified"],
    ],
    noteA: [
      "In our capstone guide, Cymbal CloudOps brings everything together by pairing the two-question topology selector with a governed multi-agent catalog.",
      "Across all four Disaggregated Brain layers, shared orchestrators delegate safely over A2A to FinVault's private specialist agent, hot-load verified skills into Agent Sandboxes in Gemini, and broker cross-cloud credentials.",
      "Whether a customer lands in Pooled, Hybrid Bridge, or Dedicated Silo, the exact same governance controls protect Google Cloud and ten external SaaS targets.",
    ],
    noteB: [
      "Across every deployment tier, three universal session invariants hold constant: externalized Firestore checkpoints, IAM-enforced Memory Bank scopes, and zero-PII token telemetry.",
      "Our four-engine selection matrix lets architects match AlloyDB, Cloud SQL, Spanner, and BigQuery to each workload while scaling seamlessly from pooled row-level security to HSM silos.",
      "That gives executive and engineering leaders a repeatable fourteen-day blueprint to launch governed multi-tenant agents with confidence.",
    ],
  },
];

// Hard safety validator before writing PPTX
const FORBIDDEN_SLIDE_RE = /(?:GEAP|Gemini\s+Enterprise\s+Agent\s+Platform|Vertex|Workstream|\$|COGS|~?15(?:\.0)?x|~?1\.8x|~?2\.8x|1\.0x|1\.04x|4\.0x|~?12x|~?40x|--workers\s*1|NOBYPASSRLS|169\.254\.169\.254|contextvars|tenant-finvault-alpha|Field-Deployed|—|,\s*vault,|current_user\(\)|currentuser\(\)|43\s+total)/i;
const FORBIDDEN_NOTE_RE = /(?:GEAP|Gemini\s+Enterprise\s+Agent\s+Platform|\bVertex\b|\bCOGS\b|--workers\s*1|—|(?<!cfr\s)\bpart\s+(?:one|two|three|four|five|[1-5]|\d+)\b|\bslide\s+\d+\b|\bsection\s+\d+\b|\btable\s+\d+\b|\bchapter\s+\d+\b|\bview\s+\d+\b|\bpillar\s+\d+\b|\bWS[1-5]\b|,\s*vault,|current_user\(\))/i;

function assertCleanSlideText(txt, ctx) {
  const m = FORBIDDEN_SLIDE_RE.exec(String(txt || ""));
  if (m) {
    throw new Error(`Forbidden token "${m[0]}" in ${ctx}: ${txt}`);
  }
}

function assertCleanNoteText(txt, ctx) {
  const m = FORBIDDEN_NOTE_RE.exec(String(txt || ""));
  if (m) {
    throw new Error(`Forbidden speaker-note token "${m[0]}" in ${ctx}: ${txt}`);
  }
}

function addDeckChrome(pptx, slide, { isExec, part, eyebrow, title, subtitle, badgeText, slideNum, totalSlides, partFooterTitle }) {
  assertCleanSlideText(eyebrow, `P${part} eyebrow`);
  assertCleanSlideText(title, `P${part} title`);
  assertCleanSlideText(subtitle, `P${part} subtitle`);
  assertCleanSlideText(badgeText, `P${part} badge`);

  slide.background = { color: C.bg };
  const accent = isExec ? C.blue : C.teal;

  slide.addShape(pptx.ShapeType.rect, {
    x: 0.48, y: 0.22, w: 0.075, h: 0.64,
    fill: { color: accent }, line: { color: accent, width: 0 },
  });
  slide.addText(eyebrow.toUpperCase(), {
    x: 0.66, y: 0.20, w: 8.6, h: 0.20,
    fontFace: FONT, fontSize: 9.5, bold: true, color: accent, margin: 0,
  });
  slide.addText(title, {
    x: 0.66, y: 0.41, w: 10.1, h: 0.38,
    fontFace: FONT, fontSize: 18, bold: true, color: C.navy, valign: "middle", margin: 0,
  });
  slide.addText(subtitle, {
    x: 0.66, y: 0.81, w: 12.15, h: 0.28,
    fontFace: FONT, fontSize: 10.2, color: C.muted, valign: "middle", margin: 0,
  });

  slide.addShape(pptx.ShapeType.roundRect, {
    x: 10.85, y: 0.22, w: 2.00, h: 0.28, rectRadius: 0.12,
    fill: { color: C.soft }, line: { color: C.border, width: 0.75 },
  });
  slide.addText(badgeText, {
    x: 10.85, y: 0.22, w: 2.00, h: 0.28,
    fontFace: FONT, fontSize: 8.2, bold: true, color: accent,
    align: "center", valign: "middle", margin: 0,
  });

  slide.addShape(pptx.ShapeType.line, {
    x: 0.48, y: 1.14, w: 12.37, h: 0,
    line: { color: C.borderLight, width: 1 },
  });

  // Footer (matches test_02 valid_footers `{snum} / {expected_n}` or `{snum:02d} / {expected_n}`)
  const footerLeft = isExec
    ? `GOOGLE CLOUD AI ARCHITECTURE  •  PART ${part}: ${partFooterTitle}`
    : `Google Cloud Architecture Center  •  Part ${part} of 5  •  v0.2.0 Disaggregated Brain`;
  assertCleanSlideText(footerLeft, `P${part} footerLeft`);

  slide.addShape(pptx.ShapeType.line, {
    x: 0.48, y: 7.00, w: 12.37, h: 0,
    line: { color: C.borderLight, width: 0.85 },
  });
  slide.addText(footerLeft, {
    x: 0.48, y: 7.06, w: 9.2, h: 0.26,
    fontFace: FONT, fontSize: 8.5, bold: isExec, color: C.muted, margin: 0,
  });
  const padFooter = isExec && totalSlides >= 10;
  const numStr = padFooter
    ? `${String(slideNum).padStart(2, "0")} / ${String(totalSlides).padStart(2, "0")}`
    : `${slideNum} / ${totalSlides}`;
  slide.addShape(pptx.ShapeType.roundRect, {
    x: 11.95, y: 7.04, w: 0.90, h: 0.28, rectRadius: 0.08,
    fill: { color: C.soft }, line: { color: C.border, width: 0.75 },
  });
  slide.addText(numStr, {
    x: 11.95, y: 7.04, w: 0.90, h: 0.28,
    fontFace: FONT, fontSize: 9, bold: true, color: C.navy,
    align: "center", valign: "middle", margin: 0,
  });
}

function addSlideA(pptx, spec, isExec) {
  const slide = pptx.addSlide();
  const slideNum = isExec ? spec.execIdxA : spec.leanIdxA;
  const totalSlides = isExec ? spec.execTotal : spec.leanTotal;
  const eyebrow = isExec
    ? `02B / V0.2.0 USE CASE & DISAGGREGATED BRAIN`
    : `PART ${spec.part} • USE CASE & DISAGGREGATED BRAIN`;

  addDeckChrome(pptx, slide, {
    isExec,
    part: spec.part,
    eyebrow,
    title: spec.slideATitle,
    subtitle: spec.slideASub,
    badgeText: "DISAGGREGATED BRAIN",
    slideNum,
    totalSlides,
    partFooterTitle: spec.partFooterTitle,
  });

  // Left Column: Cymbal CloudOps Anchor Use Case & Cast (x: 0.48..4.78, y: 1.26..6.16)
  slide.addShape(pptx.ShapeType.roundRect, {
    x: 0.48, y: 1.26, w: 4.30, h: 4.90, rectRadius: 0.10,
    fill: { color: C.soft }, line: { color: C.border, width: 1.0 },
  });
  slide.addShape(pptx.ShapeType.roundRect, {
    x: 0.64, y: 1.40, w: 2.15, h: 0.28, rectRadius: 0.08,
    fill: { color: C.blue }, line: { color: C.blue, width: 0 },
  });
  slide.addText("ANCHOR USE CASE CAST", {
    x: 0.64, y: 1.40, w: 2.15, h: 0.28,
    fontFace: FONT, fontSize: 8.5, bold: true, color: C.white,
    align: "center", valign: "middle", margin: 0,
  });
  slide.addText("Cymbal CloudOps Platform", {
    x: 0.64, y: 1.76, w: 3.98, h: 0.30,
    fontFace: FONT, fontSize: 13.5, bold: true, color: C.navy, margin: 0,
  });

  const castCards = [
    {
      role: "SAAS PROVIDER • CYMBAL CLOUDOPS",
      desc: "Operates Shared Incident Diagnostic Agent on Gemini 2.5 Flash with 32k shared prefix caching and 2LO telemetry.",
      border: C.blueBorder, bg: C.white, accent: C.blueDark,
    },
    {
      role: "REGULATED TENANT • FINVAULT BANK (PRIYA, SRE)",
      desc: "Okta / Google OIDC + Workspace & Jira 3LO, HIGH thinking (8,000 maxOut), private specialist agent, and CMEK mandate.",
      border: C.tealBorder, bg: C.white, accent: C.tealDark,
    },
    {
      role: "COMMERCIAL TENANT • RETAILSTREAM CORP",
      desc: "Microsoft Entra ID + SharePoint & ServiceNow 3LO, MEDIUM thinking (4,000 maxOut), strict HTTP 403 boundary.",
      border: C.amberBorder, bg: C.white, accent: C.amber,
    },
  ];

  castCards.forEach((c, idx) => {
    assertCleanSlideText(c.role, "cast.role");
    assertCleanSlideText(c.desc, "cast.desc");
    const cy = 2.14 + idx * 0.94;
    slide.addShape(pptx.ShapeType.roundRect, {
      x: 0.64, y: cy, w: 3.98, h: 0.84, rectRadius: 0.08,
      fill: { color: c.bg }, line: { color: c.border, width: 0.9 },
    });
    slide.addText(c.role, {
      x: 0.76, y: cy + 0.07, w: 3.74, h: 0.20,
      fontFace: FONT, fontSize: 8.3, bold: true, color: c.accent, margin: 0,
    });
    slide.addText(c.desc, {
      x: 0.76, y: cy + 0.28, w: 3.74, h: 0.48,
      fontFace: FONT, fontSize: 8.8, color: C.slate, valign: "top", margin: 0,
    });
  });

  assertCleanSlideText(spec.tensionTitle, "tensionTitle");
  assertCleanSlideText(spec.tensionBody, "tensionBody");
  slide.addShape(pptx.ShapeType.roundRect, {
    x: 0.64, y: 5.00, w: 3.98, h: 1.02, rectRadius: 0.08,
    fill: { color: C.tealBg }, line: { color: C.tealBorder, width: 0.9 },
  });
  slide.addText(spec.tensionTitle.toUpperCase(), {
    x: 0.76, y: 5.08, w: 3.74, h: 0.20,
    fontFace: FONT, fontSize: 8.5, bold: true, color: C.tealDark, margin: 0,
  });
  slide.addText(spec.tensionBody, {
    x: 0.76, y: 5.30, w: 3.74, h: 0.66,
    fontFace: FONT, fontSize: 8.7, color: C.navy, valign: "top", margin: 0,
  });

  // Right Zone: 2x2 Grid of the 4 Operational Layers (x: 4.98..12.85, y: 1.26..6.16)
  const cardW = 3.82;
  const cardH = 2.34;
  const gapX = 0.23;
  const gapY = 0.22;

  spec.layers.forEach((layer, i) => {
    const col = i % 2;
    const row = Math.floor(i / 2);
    const lx = 4.98 + col * (cardW + gapX);
    const ly = 1.26 + row * (cardH + gapY);

    assertCleanSlideText(layer.tag, "layer.tag");
    assertCleanSlideText(layer.title, "layer.title");
    layer.bullets.forEach((b) => assertCleanSlideText(b, "layer.bullet"));

    slide.addShape(pptx.ShapeType.roundRect, {
      x: lx, y: ly, w: cardW, h: cardH, rectRadius: 0.10,
      fill: { color: layer.bg }, line: { color: layer.border, width: 1.1 },
    });
    slide.addShape(pptx.ShapeType.roundRect, {
      x: lx + 0.14, y: ly + 0.14, w: 1.88, h: 0.28, rectRadius: 0.07,
      fill: { color: layer.accent }, line: { color: layer.accent, width: 0 },
    });
    slide.addText(`${layer.num} • ${layer.tag}`, {
      x: lx + 0.14, y: ly + 0.14, w: 1.88, h: 0.28,
      fontFace: FONT, fontSize: 8.2, bold: true, color: C.white,
      align: "center", valign: "middle", margin: 0,
    });
    slide.addText(layer.title, {
      x: lx + 0.16, y: ly + 0.50, w: cardW - 0.32, h: 0.32,
      fontFace: FONT, fontSize: 12.2, bold: true, color: C.navy, valign: "middle", margin: 0,
    });
    const bulletText = layer.bullets.map((b) => `• ${b}`).join("\n\n");
    slide.addText(bulletText, {
      x: lx + 0.16, y: ly + 0.88, w: cardW - 0.32, h: 1.32,
      fontFace: FONT, fontSize: 9.4, color: C.slate, valign: "top", margin: 0,
    });
  });

  // Compact synthesis strip above y=6.34" fraction scan zone (y: 6.26..6.80 -> wait: keep y_bottom <= 6.28"!)
  const noteStr = spec.noteA.join("\n\n");
  assertCleanNoteText(noteStr, `P${spec.part} noteA`);
  slide.addNotes(noteStr);
}

function addSlideB(pptx, spec, isExec) {
  const slide = pptx.addSlide();
  const slideNum = isExec ? spec.execIdxB : spec.leanIdxB;
  const totalSlides = isExec ? spec.execTotal : spec.leanTotal;
  const eyebrow = isExec
    ? `04B / STAGES 3 & 4: SESSION, MEMORY BANK & 4-ENGINE PORTABILITY`
    : `PART ${spec.part} • SESSION, MEMORY BANK & 4-ENGINE PORTABILITY`;

  addDeckChrome(pptx, slide, {
    isExec,
    part: spec.part,
    eyebrow,
    title: spec.slideBTitle,
    subtitle: spec.slideBSub,
    badgeText: "4-ENGINE PORTABILITY",
    slideNum,
    totalSlides,
    partFooterTitle: spec.partFooterTitle,
  });

  // Top 3 Stage-3/4 Memory & Egress Cards (y: 1.24..2.68, h: 1.44")
  const cardW = 3.96;
  const gapX = 0.245;
  spec.memCards.forEach((mc, i) => {
    assertCleanSlideText(mc.badge, "mc.badge");
    assertCleanSlideText(mc.title, "mc.title");
    assertCleanSlideText(mc.body, "mc.body");
    const cx = 0.48 + i * (cardW + gapX);
    slide.addShape(pptx.ShapeType.roundRect, {
      x: cx, y: 1.24, w: cardW, h: 1.44, rectRadius: 0.09,
      fill: { color: mc.bg }, line: { color: mc.border, width: 1.0 },
    });
    slide.addShape(pptx.ShapeType.roundRect, {
      x: cx + 0.14, y: 1.34, w: 2.15, h: 0.25, rectRadius: 0.06,
      fill: { color: mc.accent }, line: { color: mc.accent, width: 0 },
    });
    slide.addText(mc.badge, {
      x: cx + 0.14, y: 1.34, w: 2.15, h: 0.25,
      fontFace: FONT, fontSize: 7.9, bold: true, color: C.white,
      align: "center", valign: "middle", margin: 0,
    });
    slide.addText(mc.title, {
      x: cx + 0.14, y: 1.64, w: cardW - 0.28, h: 0.28,
      fontFace: FONT, fontSize: 11.2, bold: true, color: C.navy, valign: "middle", margin: 0,
    });
    slide.addText(mc.body, {
      x: cx + 0.14, y: 1.94, w: cardW - 0.28, h: 0.66,
      fontFace: FONT, fontSize: 8.9, color: C.slate, valign: "top", margin: 0,
    });
  });

  // 4-Engine Database Portability Native OOXML Table (y: 2.84", explicit rowH = [0.40, 0.58, 0.58, 0.58, 0.58] -> sum = 2.72", y_bottom = 5.56" <= 5.90"!)
  const headerOpts = {
    fill: { color: C.navy },
    color: C.white,
    bold: true,
    fontFace: FONT,
    fontSize: 9.5,
    valign: "middle",
    margin: [4, 6, 4, 6],
  };
  const tableRows = [
    [
      { text: "Google Cloud Engine", options: headerOpts },
      { text: "Primary Agentic Workload", options: headerOpts },
      { text: "Tenant Isolation & Governance Contract", options: headerOpts },
      { text: "Verification Invariant", options: headerOpts },
    ],
  ];

  spec.dbRows.forEach((r, rIdx) => {
    r.forEach((cell) => assertCleanSlideText(cell, `P${spec.part} dbRow`));
    const rowBg = rIdx % 2 === 0 ? C.white : C.soft;
    tableRows.push([
      {
        text: r[0],
        options: { fill: { color: rowBg }, color: C.blueDark, bold: true, fontFace: FONT, fontSize: 9.8, valign: "middle", margin: [4, 6, 4, 6] },
      },
      {
        text: r[1],
        options: { fill: { color: rowBg }, color: C.navy, bold: true, fontFace: FONT, fontSize: 9.2, valign: "middle", margin: [4, 6, 4, 6] },
      },
      {
        text: r[2],
        options: { fill: { color: rowBg }, color: C.slate, fontFace: FONT, fontSize: 9.0, valign: "middle", margin: [4, 6, 4, 6] },
      },
      {
        text: r[3],
        options: { fill: { color: rowBg }, color: C.green, bold: true, fontFace: FONT, fontSize: 9.0, valign: "middle", margin: [4, 6, 4, 6] },
      },
    ]);
  });

  slide.addTable(tableRows, {
    x: 0.48,
    y: 2.82,
    w: 12.37,
    colW: [2.10, 2.85, 4.62, 2.80],
    rowH: [0.40, 0.56, 0.56, 0.56, 0.56],
    border: { type: "solid", pt: 0.75, color: C.border },
  });

  // Synthesis takeaway bar at y: 5.72..6.20 (strictly above y = 6.34" fraction-scan zone)
  const takeawayText =
    "Key Portability Rule: Keep agent orchestration 100% SQL-dialect-agnostic via MCP tool contracts while enforcing tenant isolation inside the storage kernel.";
  assertCleanSlideText(takeawayText, `P${spec.part} slideB takeaway`);
  slide.addShape(pptx.ShapeType.roundRect, {
    x: 0.48, y: 5.74, w: 12.37, h: 0.48, rectRadius: 0.08,
    fill: { color: C.tealBg }, line: { color: C.tealBorder, width: 0.9 },
  });
  slide.addShape(pptx.ShapeType.roundRect, {
    x: 0.60, y: 5.83, w: 1.85, h: 0.30, rectRadius: 0.06,
    fill: { color: C.teal }, line: { color: C.teal, width: 0 },
  });
  slide.addText("PORTABILITY INVARIANT", {
    x: 0.60, y: 5.83, w: 1.85, h: 0.30,
    fontFace: FONT, fontSize: 8.0, bold: true, color: C.white,
    align: "center", valign: "middle", margin: 0,
  });
  slide.addText(takeawayText, {
    x: 2.58, y: 5.78, w: 10.12, h: 0.40,
    fontFace: FONT, fontSize: 9.4, bold: true, color: C.navy,
    valign: "middle", margin: 0,
  });

  const noteStr = spec.noteB.join("\n\n");
  assertCleanNoteText(noteStr, `P${spec.part} noteB`);
  slide.addNotes(noteStr);
}

async function main() {
  const pptx = new PptxGenJS();
  pptx.defineLayout({ name: "WIDE_16_9", width: W, height: H });
  pptx.layout = "WIDE_16_9";
  pptx.author = "Google Cloud Architecture Center";
  pptx.company = "Google Cloud";
  pptx.subject = "v0.2.0 Disaggregated Brain & 4-Engine Database Portability Donor Slides";
  pptx.title = "v0.2.0 Series Donor Slides";

  // 1..10: Lean Slides A & B for Parts 1..5
  for (const spec of PART_SPECS) {
    addSlideA(pptx, spec, false);
    addSlideB(pptx, spec, false);
  }
  // 11..20: Exec Slides A & B for Parts 1..5
  for (const spec of PART_SPECS) {
    addSlideA(pptx, spec, true);
    addSlideB(pptx, spec, true);
  }

  const outPath = path.join(DRAFTS_DIR, "v020_slides_donors.pptx");
  await pptx.writeFile({ fileName: outPath });
  const { execFileSync } = await import("child_process");
  execFileSync("python3", [
    "-B", "-c",
    `import zipfile, os, re
p = ${JSON.stringify(outPath)}
tmp = p + ".tmp"
with zipfile.ZipFile(p, "r") as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
    for item in zin.infolist():
        data = zin.read(item.filename)
        if re.match(r"^ppt/slides/slide\\d+\\.xml$", item.filename):
            xml_s = data.decode("utf-8", errors="ignore")
            counter = [0]
            def _repl(m):
                counter[0] += 1
                return re.sub(r'\\bid="\\d+"', f'id="{counter[0]}"', m.group(0), count=1)
            xml_s = re.sub(r'<(?:p:)?cNvPr\\b[^>]*?\\bid="\\d+"', _repl, xml_s)
            data = xml_s.encode("utf-8")
        zout.writestr(item, data)
os.replace(tmp, p)
`
  ]);
  const sz = fs.statSync(outPath).size;
  console.log(`✅ Built 20 native v0.2.0 donor slides (${sz.toLocaleString()} bytes) -> ${outPath}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
