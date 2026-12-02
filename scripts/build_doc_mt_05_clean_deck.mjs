#!/usr/bin/env node
/**
 * Builds the clean 6-slide Cloudstyle 2.0 native editable summary deck
 * `slides/doc-mt-05-editable-slides.pptx` for Part 3 (Pattern B: Dedicated Silo Architecture, v0.2.0).
 *
 * Replaces legacy `Part 5 of 6 / DOC-MT-05 / Proprietary + Confidential` chrome with:
 *   - Slide 1: Cover & Executive Thesis (Part 3 of 5 · Pattern B Dedicated Silos)
 *   - Slide 2: Use Case (FinVault Lead SRE Priya) & 4-Layer Disaggregated Brain in a Silo
 *   - Slide 3: 4 Physical & Cryptographic Silo Boundaries (PAB, VPC-SC + REP PSC, Confidential GKE, HSM CMEK)
 *   - Slide 4: Runtime (<60s / 41.2s) vs. Native Storage CMEK Revocation Physics
 *   - Slide 5: Dedicated Memory Bank Residency & 4-Engine CMEK Database Portability Matrix
 *   - Slide 6: Validated Terraform Blueprint (3.6), 6-Check Policy Suite & Next Steps (Hybrid Bridge)
 */
import fs from "fs";
import path from "path";
import { execFileSync } from "child_process";
import { createRequire } from "module";
import { fileURLToPath } from "url";

const require = createRequire(import.meta.url);
const PptxGenJS = require("pptxgenjs");

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT_DIR = path.resolve(__dirname, "..");

const W = 13.333;
const H = 7.5;
const FONT = "Arial";

const C = {
  bg: "FFFFFF",
  soft: "F8FAFC",
  navy: "0F172A",
  slate: "334155",
  muted: "64748B",
  border: "CBD5E1",
  blue: "1A73E8",
  blueDark: "174EA6",
  blueBg: "EFF6FF",
  blueBorder: "BFDBFE",
  teal: "0F766E",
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

function addChrome(pptx, slide, { eyebrow, title, subtitle, slideNum, total = 6 }) {
  slide.background = { color: C.bg };
  const segW = W / 4;
  ["4285F4", "EA4335", "FBBC04", "34A853"].forEach((col, i) => {
    slide.addShape(pptx.ShapeType.rect, {
      x: i * segW, y: 0, w: segW + 0.01, h: 0.07,
      fill: { color: col }, line: { color: col, width: 0 },
    });
  });
  slide.addText(eyebrow, {
    x: 0.48, y: 0.22, w: 9.5, h: 0.22,
    fontFace: FONT, fontSize: 8.5, bold: true, color: C.blue, margin: 0,
  });
  slide.addText(title, {
    x: 0.48, y: 0.46, w: 12.2, h: 0.38,
    fontFace: FONT, fontSize: 19, bold: true, color: C.navy, margin: 0,
  });
  slide.addText(subtitle, {
    x: 0.48, y: 0.86, w: 12.2, h: 0.28,
    fontFace: FONT, fontSize: 10.2, color: C.slate, margin: 0,
  });
  slide.addShape(pptx.ShapeType.line, {
    x: 0.48, y: 6.96, w: 12.37, h: 0,
    line: { color: "E2E8F0", width: 0.8 },
  });
  slide.addText("Google Cloud Architecture Center  •  Part 3 of 5  •  Pattern B: Dedicated Silo Architecture (v0.2.0)", {
    x: 0.48, y: 7.06, w: 10.6, h: 0.26,
    fontFace: FONT, fontSize: 8.5, color: C.muted, margin: 0,
  });
  slide.addText(`${slideNum} / ${total}`, {
    x: 11.6, y: 7.06, w: 1.25, h: 0.26,
    fontFace: FONT, fontSize: 8.8, bold: true, color: C.navy, align: "right", margin: 0,
  });
}

async function main() {
  const pptx = new PptxGenJS();
  pptx.defineLayout({ name: "WIDE_16_9", width: W, height: H });
  pptx.layout = "WIDE_16_9";
  pptx.author = "Google Cloud Architecture Center";
  pptx.company = "Google Cloud";
  pptx.title = "Part 3: Pattern B Dedicated Silo Architecture (6-Slide Executive Summary)";

  // SLIDE 1: Cover & Executive Thesis
  {
    const s = pptx.addSlide();
    addChrome(pptx, s, {
      eyebrow: "GOOGLE CLOUD ARCHITECTURE CENTER  •  PART 3 OF 5 (V0.2.0)",
      title: "Pattern B: Dedicated Silo Architecture for Regulated Workloads",
      subtitle: "Physical per-tenant Google Cloud project isolation, VPC Service Controls, Cloud HSM CMEK, and private GKE Gemma 3 with 80% shared code.",
      slideNum: 1,
    });
    const kpis = [
      { v: "0 Shared", l: "Dedicated Project, VPC & DB", bg: C.blueBg, b: C.blueBorder, c: C.blueDark },
      { v: "41.2 s (<60 s)", l: "Runtime CMEK Halt (HTTP 423)", bg: C.greenBg, b: C.greenBorder, c: C.green },
      { v: "80% / 20%", l: "Shared ADK Core vs. Silo IaC", bg: C.tealBg, b: C.tealBorder, c: C.teal },
      { v: "1.6x - 1.8x", l: "Operational Overhead vs. Pool", bg: C.amberBg, b: C.amberBorder, c: C.amber },
    ];
    kpis.forEach((k, i) => {
      const kx = 0.48 + i * 3.14;
      s.addShape(pptx.ShapeType.roundRect, { x: kx, y: 1.38, w: 2.95, h: 1.15, rectRadius: 0.09, fill: { color: k.bg }, line: { color: k.b, width: 1 } });
      s.addText(k.v, { x: kx + 0.14, y: 1.52, w: 2.67, h: 0.44, fontFace: FONT, fontSize: 18, bold: true, color: k.c, align: "center", margin: 0 });
      s.addText(k.l, { x: kx + 0.14, y: 2.00, w: 2.67, h: 0.34, fontFace: FONT, fontSize: 9.2, bold: true, color: C.navy, align: "center", margin: 0 });
    });
    const pillars = [
      { t: "1. Physical Project & Perimeter Isolation", d: "Each regulated customer (such as FinVault Bank) receives an isolated GCP project enclosed in VPC Service Controls (21 restricted APIs) and an Org IAM Principal Access Boundary allowlist." },
      { t: "2. Customer-Controlled CMEK Kill-Switch", d: "Separates GKE etcd encryption from the data-plane Cloud HSM / EKM key; a <=30s KMS heartbeat + <5s Memorystore UNLINK halts runtime turns in 41.2s (<60s SLA -> HTTP 423)." },
      { t: "3. Confidential CPU & GPU Inference", d: "Runs ADK orchestration on n2d AMD SEV-SNP CPU nodes and air-gapped Gemma 3 (27B IT) on a3-highgpu-1g (Intel TDX + NVIDIA H100 80GB Confidential GPU) or regional Gemini Provisioned Throughput." },
    ];
    pillars.forEach((p, i) => {
      const py = 2.82 + i * 1.25;
      s.addShape(pptx.ShapeType.roundRect, { x: 0.48, y: py, w: 12.37, h: 1.08, rectRadius: 0.08, fill: { color: C.soft }, line: { color: C.border, width: 0.9 } });
      s.addText(p.t, { x: 0.68, y: py + 0.14, w: 11.9, h: 0.28, fontFace: FONT, fontSize: 12.2, bold: true, color: C.navy, margin: 0 });
      s.addText(p.d, { x: 0.68, y: py + 0.46, w: 11.9, h: 0.50, fontFace: FONT, fontSize: 9.8, color: C.slate, valign: "top", margin: 0 });
    });
    s.addNotes(
      "Hi everyone, let's walk through our executive architecture summary for Pattern B, the dedicated silo model on Google Cloud.\n\n" +
      "When regulated banking, healthcare, and public-sector buyers evaluate multi-tenant AI platforms, shared runtime pools often fall short of statutory mandates. Each customer needs an isolated Google Cloud project, VPC Service Controls, and customer-held encryption keys.\n\n" +
      "Here's the good news: we don't fork our codebase. We reuse eighty percent of our core ADK runtime while stamping out dedicated per-tenant enclaves with Terraform."
    );
  }

  // SLIDE 2: Use Case & Disaggregated Brain
  {
    const s = pptx.addSlide();
    addChrome(pptx, s, {
      eyebrow: "01 / ANCHOR USE CASE & 4-LAYER DISAGGREGATED BRAIN",
      title: "Serving FinVault SRE (Priya) Without Forking Agent Code",
      subtitle: "Cymbal CloudOps stamps out the identical 4-layer Disaggregated Brain inside FinVault's dedicated project via Terraform.",
      slideNum: 2,
    });
    const cards = [
      { tag: "01 • POLICY GATEWAYS", t: "VPC-SC, IAM PAB & SPIFFE mTLS", b: "Enforces client mTLS certificate pinning, Org IAM PAB allowlists, and VPC-SC (restricted.googleapis.com + regional PSC for Model Armor REP).", bg: C.blueBg, br: C.blueBorder, ac: C.blue },
      { tag: "02 • THE BRAIN", t: "Dedicated ADK Orchestrator", b: "Runs stateless ADK turns on n2d AMD SEV-SNP CPU nodes calling regional Gemini Provisioned Throughput or air-gapped Gemma 3 27B IT.", bg: C.greenBg, br: C.greenBorder, ac: C.green },
      { tag: "03 • THE HANDS", t: "Per-Session Sandboxes & Confidential GPU", b: "Isolates tool code inside gVisor Agent Sandboxes while serving BF16 Gemma 3 27B on a3-highgpu-1g (Intel TDX + H100 80GB) + Filestore ROX.", bg: C.amberBg, br: C.amberBorder, ac: C.amber },
      { tag: "04 • THE VAULT", t: "HSM CMEK Credential Broker", b: "Wraps FinVault's Okta OIDC, Jira 3LO, and Workspace 3LO tokens under customer-held Cloud HSM keys outside LLM memory.", bg: C.indigoBg, br: C.indigoBorder, ac: C.indigo },
    ];
    cards.forEach((c, i) => {
      const cx = 0.48 + (i % 2) * 6.28;
      const cy = 1.40 + Math.floor(i / 2) * 2.62;
      s.addShape(pptx.ShapeType.roundRect, { x: cx, y: cy, w: 6.08, h: 2.38, rectRadius: 0.10, fill: { color: c.bg }, line: { color: c.br, width: 1.1 } });
      s.addShape(pptx.ShapeType.roundRect, { x: cx + 0.16, y: cy + 0.16, w: 2.25, h: 0.28, rectRadius: 0.06, fill: { color: c.ac }, line: { color: c.ac, width: 0 } });
      s.addText(c.tag, { x: cx + 0.16, y: cy + 0.16, w: 2.25, h: 0.28, fontFace: FONT, fontSize: 8.2, bold: true, color: C.white, align: "center", valign: "middle", margin: 0 });
      s.addText(c.t, { x: cx + 0.18, y: cy + 0.56, w: 5.7, h: 0.34, fontFace: FONT, fontSize: 13, bold: true, color: C.navy, margin: 0 });
      s.addText(c.b, { x: cx + 0.18, y: cy + 0.98, w: 5.7, h: 1.2, fontFace: FONT, fontSize: 10, color: C.slate, valign: "top", margin: 0 });
    });
    s.addNotes(
      "When FinVault's Lead SRE Priya investigates a core-ledger incident under OCC, HIPAA, 21 CFR Part 11, and EU DORA mandates, Cymbal CloudOps doesn't maintain a separate repository.\n\n" +
      "Instead, all four Disaggregated Brain layers deploy unchanged inside FinVault's dedicated Google Cloud project: Policy Gateways enforce mTLS and VPC-SC, while stateless ADK pods run on Intel TDX + H100 Confidential GPUs.\n\n" +
      "Tool execution stays isolated inside per-session gVisor Agent Sandboxes, and The Vault wraps every delegated OAuth token under FinVault's own Cloud HSM key."
    );
  }

  // SLIDE 3: 4 Physical & Cryptographic Boundaries
  {
    const s = pptx.addSlide();
    addChrome(pptx, s, {
      eyebrow: "02 / PERIMETER & CONFIDENTIAL COMPUTE PHYSICS",
      title: "Four Orthogonal Silo Walls: Identity, Network, Silicon & Keys",
      subtitle: "Verified Google Cloud engineering rules preventing cross-project lateral movement, TLS pitfalls, and GPU OOMs.",
      slideNum: 3,
    });
    const rows = [
      ["1. IAM Principal Access Boundary", "Organization allowlist policy (--details-rules JSON, effect: ALLOW)", "Binds workload and workforce principals strictly to cymbal-finvault-silo-prod (HTTP 403 outside)"],
      ["2. VPC-SC + Regional REP PSC", "restricted.googleapis.com (199.36.153.4/30) + regional PSC endpoint", "Solves *.googleapis.com wildcard TLS mismatch on modelarmor.<region>.rep.googleapis.com"],
      ["3. Confidential CPU + GPU Split", "n2d SEV-SNP (CPU) + a3-highgpu-1g Intel TDX / H100 80GB (GPU)", "Fits ~54 GB BF16 Gemma 3 27B weights + 32k KV cache in encrypted VRAM (or 4x L4 non-conf)"],
      ["4. Separated Cloud HSM CMEK", "finvault-silo-cmek (data kill-switch) vs. finvault-gke-etcd-cmek", "Lets CISOs test data-plane revocation without bricking the GKE control-plane API server"],
    ];
    const hdr = { fill: { color: C.navy }, color: C.white, bold: true, fontFace: FONT, fontSize: 9.8, valign: "middle", margin: [5, 7, 5, 7] };
    const tbl = [[
      { text: "Silo Perimeter Layer", options: hdr },
      { text: "Production Google Cloud Configuration", options: hdr },
      { text: "Why It Matters in Regulated Audits", options: hdr },
    ]];
    rows.forEach((r, idx) => {
      const bg = idx % 2 === 0 ? C.white : C.soft;
      tbl.push([
        { text: r[0], options: { fill: { color: bg }, color: C.blueDark, bold: true, fontFace: FONT, fontSize: 9.6, valign: "middle", margin: [4, 7, 4, 7] } },
        { text: r[1], options: { fill: { color: bg }, color: C.navy, fontFace: FONT, fontSize: 9.2, valign: "middle", margin: [4, 7, 4, 7] } },
        { text: r[2], options: { fill: { color: bg }, color: C.slate, fontFace: FONT, fontSize: 9.2, valign: "middle", margin: [4, 7, 4, 7] } },
      ]);
    });
    s.addTable(tbl, { x: 0.48, y: 1.48, w: 12.37, h: 3.82, colW: [3.1, 4.47, 4.8], rowH: [0.46, 0.84, 0.84, 0.84, 0.84], border: { type: "solid", pt: 0.8, color: C.border } });
    s.addShape(pptx.ShapeType.roundRect, { x: 0.48, y: 5.46, w: 12.37, h: 1.16, rectRadius: 0.08, fill: { color: C.blueBg }, line: { color: C.blueBorder, width: 1 } });
    s.addText("Engineering Synthesis: Separating finvault-gke-etcd-cmek from finvault-silo-cmek and pairing Filestore ReadOnlyMany PVCs with Intel TDX H100 80GB Confidential GPUs eliminates control-plane lockouts and multi-replica volume mount failures.", {
      x: 0.68, y: 5.58, w: 11.97, h: 0.92, fontFace: FONT, fontSize: 9.6, bold: true, color: C.navy, valign: "middle", margin: 0,
    });
    s.addNotes(
      "Let's highlight four subtle Google Cloud details that matter in real regulated deployments. First, IAM Principal Access Boundaries define an explicit ALLOW boundary for principals so stolen credentials can't authenticate to peer projects.\n\n" +
      "Second, regional Model Armor endpoints use a two-level hostname that doesn't match the single-level wildcard certificate on restricted.googleapis.com, so we provision a dedicated regional Private Service Connect endpoint.\n\n" +
      "Third, Confidential GPU serving pairs AMD SEV-SNP CPU nodes with Intel TDX and H100 80GB GPUs, and fourth, we separate the GKE etcd key from the data-plane kill-switch key."
    );
  }

  // SLIDE 4: Runtime vs Storage CMEK Revocation Physics
  {
    const s = pptx.addSlide();
    addChrome(pptx, s, {
      eyebrow: "03 / CRYPTOGRAPHIC KILL-SWITCH TIMELINE",
      title: "Closing the Cached-DEK Window: 41.2s Runtime Halt vs. Storage Shutdown",
      subtitle: "Why Pattern B pairs a <=30s Cloud KMS heartbeat and <5s Memorystore UNLINK with native GCP storage CMEK.",
      slideNum: 4,
    });
    const steps = [
      { t: "T + 0.5 s", h: "1. CISO Disables Key", d: "DisableCryptoKeyVersion flips finvault-silo-cmek to DISABLED in Cloud HSM; new KMS unwrap calls fail immediately.", bg: C.blueBg, br: C.blueBorder, ac: C.blueDark },
      { t: "T <= 30.5 s", h: "2. KMS Heartbeat Fails", d: "Every runtime pod executes kms.encrypt(ping) every <=30s (never 60s), catching FAILED_PRECONDITION within half a minute.", bg: C.tealBg, br: C.tealBorder, ac: C.teal },
      { t: "T <= 35.5 s", h: "3. <5s Valkey UNLINK", d: "Targeted SCAN + UNLINK evicts hot session and prompt caches in Memorystore RAM (where mounted disks do zero runtime KMS checks).", bg: C.amberBg, br: C.amberBorder, ac: C.amber },
      { t: "T = 41.2 s", h: "4. HTTP 423 + Async DB", d: "Runtime turns fail closed with HTTP 423 (<60s SLA) while AlloyDB (<=5m), Cloud SQL (<=10m), BQ (<=1h), and Spanner (<=3h) lock async.", bg: C.greenBg, br: C.greenBorder, ac: C.green },
    ];
    steps.forEach((st, i) => {
      const sx = 0.48 + i * 3.14;
      s.addShape(pptx.ShapeType.roundRect, { x: sx, y: 1.48, w: 2.95, h: 4.85, rectRadius: 0.10, fill: { color: st.bg }, line: { color: st.br, width: 1.1 } });
      s.addShape(pptx.ShapeType.roundRect, { x: sx + 0.16, y: 1.66, w: 1.45, h: 0.30, rectRadius: 0.06, fill: { color: st.ac }, line: { color: st.ac, width: 0 } });
      s.addText(st.t, { x: sx + 0.16, y: 1.66, w: 1.45, h: 0.30, fontFace: FONT, fontSize: 8.6, bold: true, color: C.white, align: "center", valign: "middle", margin: 0 });
      s.addText(st.h, { x: sx + 0.16, y: 2.14, w: 2.63, h: 0.36, fontFace: FONT, fontSize: 12.2, bold: true, color: C.navy, margin: 0 });
      s.addText(st.d, { x: sx + 0.16, y: 2.62, w: 2.63, h: 3.4, fontFace: FONT, fontSize: 9.8, color: C.slate, valign: "top", margin: 0 });
    });
    s.addNotes(
      "Here's why native storage CMEK alone isn't an instant runtime kill-switch: managed databases cache unwrapped data encryption keys in memory, taking up to five minutes in AlloyDB, an hour in BigQuery, and three hours in Spanner.\n\n" +
      "Even more importantly, Memorystore and mounted persistent disks don't re-poll Cloud KMS during ordinary reads and writes.\n\n" +
      "By running a thirty-second Cloud KMS encrypt heartbeat inside every runtime pod and executing a sub-five-second Memorystore SCAN and UNLINK on failure, active agent turns halt deterministically in forty-one point two seconds with HTTP 423 Locked."
    );
  }

  // SLIDE 5: 4-Engine CMEK Portability
  {
    const s = pptx.addSlide();
    addChrome(pptx, s, {
      eyebrow: "04 / MEMORY BANK RESIDENCY & 4-ENGINE CMEK PORTABILITY",
      title: "Regional Memory Bank & 4-Engine CMEK Storage Matrix",
      subtitle: "Independent regional KMS keyrings (never cross-region replicated) govern all four Google Cloud data engines.",
      slideNum: 5,
    });
    const hdr = { fill: { color: C.navy }, color: C.white, bold: true, fontFace: FONT, fontSize: 9.6, valign: "middle", margin: [5, 7, 5, 7] };
    const rows = [
      ["AlloyDB", "Operational Agent State & pgvector", "Dedicated VPC-SC cluster + regional HSM CMEK", "Runtime 423 (<60s) + native KEK lock (<=5 min)"],
      ["Cloud SQL", "Transactional Audit & Workflows", "Enterprise Plus private IP + regional HSM CMEK", "Runtime 423 (<60s) + native KEK lock (<=10 min)"],
      ["Spanner", "Dedicated Regional Ledger", "Dedicated regional instance + HSM CMEK + PAB", "Runtime 423 (<60s) + native KEK lock (<=3 hr)"],
      ["BigQuery", "Compliance & Zero-PII OTel Sink", "Dedicated CMEK dataset inside VPC-SC perimeter", "Runtime 423 (<60s) + DISABLED proof (<=1 hr)"],
    ];
    const tbl = [[
      { text: "Storage Engine", options: hdr },
      { text: "Silo Workload Role", options: hdr },
      { text: "Encryption & Network Posture", options: hdr },
      { text: "Revocation Convergence Window", options: hdr },
    ]];
    rows.forEach((r, idx) => {
      const bg = idx % 2 === 0 ? C.white : C.soft;
      tbl.push([
        { text: r[0], options: { fill: { color: bg }, color: C.blueDark, bold: true, fontFace: FONT, fontSize: 9.6, valign: "middle", margin: [4, 7, 4, 7] } },
        { text: r[1], options: { fill: { color: bg }, color: C.navy, bold: true, fontFace: FONT, fontSize: 9.2, valign: "middle", margin: [4, 7, 4, 7] } },
        { text: r[2], options: { fill: { color: bg }, color: C.slate, fontFace: FONT, fontSize: 9.0, valign: "middle", margin: [4, 7, 4, 7] } },
        { text: r[3], options: { fill: { color: bg }, color: C.green, bold: true, fontFace: FONT, fontSize: 9.0, valign: "middle", margin: [4, 7, 4, 7] } },
      ]);
    });
    s.addTable(tbl, { x: 0.48, y: 1.48, w: 12.37, h: 3.82, colW: [2.0, 3.1, 3.87, 3.4], rowH: [0.46, 0.84, 0.84, 0.84, 0.84], border: { type: "solid", pt: 0.8, color: C.border } });
    s.addShape(pptx.ShapeType.roundRect, { x: 0.48, y: 5.46, w: 12.37, h: 1.16, rectRadius: 0.08, fill: { color: C.tealBg }, line: { color: C.tealBorder, width: 1 } });
    s.addText("Multi-Region DR Rule: Regional Cloud KMS keys are never replicated across regions; standby regions provision independent regional KMS keyrings and re-encrypt cross-region AlloyDB read pools under the standby regional key.", {
      x: 0.68, y: 5.58, w: 11.97, h: 0.92, fontFace: FONT, fontSize: 9.5, bold: true, color: C.navy, valign: "middle", margin: 0,
    });
    s.addNotes(
      "Across AlloyDB, Cloud SQL, Spanner, and BigQuery, our MCP tool contracts stay one hundred percent SQL-dialect-agnostic while each storage engine binds directly to FinVault's regional Cloud HSM key.\n\n" +
      "That gives security teams two independent layers of protection: an immediate forty-one-second application circuit breaker at the runtime tier plus asynchronous storage KEK cache expiration.\n\n" +
      "For multi-region disaster recovery, remember that regional Cloud KMS keys aren't replicated across regions, so standby regions maintain independent regional keyrings."
    );
  }

  // SLIDE 6: Deployment, Verification & Next Steps
  {
    const s = pptx.addSlide();
    addChrome(pptx, s, {
      eyebrow: "05 / TERRAFORM AUTOMATION, VERIFICATION & WHAT'S NEXT",
      title: "Deploy Pattern B in Minutes & Preview Hybrid Bridge",
      subtitle: "Validated Terraform HCL stacks, 6-check policy suite, live Cloud KMS verification, and portfolio tiering.",
      slideNum: 6,
    });
    const boxes = [
      { badge: "TERRAFORM BLUEPRINT (3.6)", t: "workstream-3-pattern-b-siloed/3.6-terraform-silo-blueprint/", d: "terraform validate passed: provisions separated HSM keys, service agent IAM, 21-API VPC-SC perimeter, private DNS, and Standard Private GKE (SEV-SNP + TDX H100).", bg: C.blueBg, br: C.blueBorder, ac: C.blue },
      { badge: "LIVE CLOUD SHELL LAB", t: "examples/blog-03-pattern-b-siloed/ (./deploy.sh && ./verify.sh)", d: "Deploys a runnable Direct-VPC Cloud Run Gen2 silo vault (Software starter CMEK) proving HTTP 200 decrypt -> KMS disable -> HTTP 423 Locked.", bg: C.greenBg, br: C.greenBorder, ac: C.green },
      { badge: "UP NEXT: HYBRID BRIDGE", t: "Pattern C: Hybrid Bridge & 0ms Live Tier Graduation", d: "Combine Pattern A's shared Hub efficiency with Pattern B's dedicated CMEK data spokes over unidirectional /28 Private Service Connect.", bg: C.indigoBg, br: C.indigoBorder, ac: C.indigo },
    ];
    boxes.forEach((b, i) => {
      const by = 1.46 + i * 1.72;
      s.addShape(pptx.ShapeType.roundRect, { x: 0.48, y: by, w: 12.37, h: 1.50, rectRadius: 0.09, fill: { color: b.bg }, line: { color: b.br, width: 1.0 } });
      s.addShape(pptx.ShapeType.roundRect, { x: 0.66, y: by + 0.16, w: 2.55, h: 0.28, rectRadius: 0.06, fill: { color: b.ac }, line: { color: b.ac, width: 0 } });
      s.addText(b.badge, { x: 0.66, y: by + 0.16, w: 2.55, h: 0.28, fontFace: FONT, fontSize: 8.1, bold: true, color: C.white, align: "center", valign: "middle", margin: 0 });
      s.addText(b.t, { x: 3.36, y: by + 0.14, w: 9.2, h: 0.32, fontFace: FONT, fontSize: 12.2, bold: true, color: C.navy, valign: "middle", margin: 0 });
      s.addText(b.d, { x: 0.66, y: by + 0.58, w: 11.95, h: 0.76, fontFace: FONT, fontSize: 9.8, color: C.slate, valign: "top", margin: 0 });
    });
    s.addNotes(
      "You're ready to validate and deploy the complete silo enclave using our Terraform blueprint, which provisions separated HSM keys, service agent IAM bindings, VPC-SC, and Standard Private GKE.\n\n" +
      "If you'd like to test the live HTTP 423 kill-switch in three minutes, launch our self-contained Cloud Shell lab and run deploy.sh followed by verify.sh.\n\n" +
      "Next up in our hybrid architecture guide, we'll connect a shared stateless hub to dedicated enterprise data spokes over Private Service Connect. Thanks for watching."
    );
  }

  const outPath = path.join(ROOT_DIR, "slides", "doc-mt-05-editable-slides.pptx");
  await pptx.writeFile({ fileName: outPath });
  execFileSync("python3", [
    "-B", "-c",
    `import zipfile, os, re, xml.etree.ElementTree as ET
p = ${JSON.stringify(outPath)}
tmp = p + ".tmp"
ns = {"p": "http://schemas.openxmlformats.org/presentationml/2006/main", "a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
for k, v in ns.items(): ET.register_namespace(k, v)
with zipfile.ZipFile(p, "r") as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
    for item in zin.infolist():
        data = zin.read(item.filename)
        if re.match(r"ppt/slides/slide\\d+\\.xml$", item.filename):
            root = ET.fromstring(data)
            for gf in root.findall(".//p:graphicFrame", ns):
                trs = gf.findall(".//a:tbl/a:tr", ns)
                if trs:
                    total_h = sum(int(tr.get("h", "0")) for tr in trs)
                    ext = gf.find("./p:xfrm/a:ext", ns)
                    if ext is not None:
                        ext.set("cy", str(total_h))
            next_id = 1
            for cnv in root.findall(".//p:cNvPr", ns):
                cnv.set("id", str(next_id))
                next_id += 1
            data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        elif re.match(r"ppt/notesSlides/notesSlide\\d+\\.xml$", item.filename):
            root = ET.fromstring(data)
            for sp in root.findall(".//p:sp", ns):
                ph = sp.find(".//p:nvPr/p:ph", ns)
                if ph is not None and ph.get("type") == "body":
                    tx = sp.find("p:txBody", ns)
                    full_txt = "\\n".join(t.text or "" for t in tx.findall(".//a:t", ns)).strip()
                    paras = [x.strip() for x in re.split(r"\\n\\s*\\n", full_txt) if x.strip()]
                    for pel in list(tx.findall("a:p", ns)): tx.remove(pel)
                    for para in paras:
                        pel = ET.SubElement(tx, f"{{{ns['a']}}}p")
                        rel = ET.SubElement(pel, f"{{{ns['a']}}}r")
                        ET.SubElement(rel, f"{{{ns['a']}}}rPr", {"lang": "en-US", "sz": "1100", "dirty": "0"})
                        tel = ET.SubElement(rel, f"{{{ns['a']}}}t")
                        tel.text = para
            data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        zout.writestr(item, data)
os.replace(tmp, p)
`
  ]);
  console.log(`✅ Rebuilt clean 6-slide Cloudstyle 2.0 deck -> ${outPath} (${fs.statSync(outPath).size.toLocaleString()} B)`);
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
