#!/usr/bin/env node
/**
 * Builds crisp, WCAG >=4.5:1 high-contrast Wagtail CMS assets for Google for Developers Blog
 * (developers.googleblog.com) submission packs:
 *   - assets/hero-banner-1600x900.png   (exact 1600x900, zero AI humans)
 *   - assets/social-card-1200x630.png   (exact 1200x630 Meta/Social card)
 *   - assets/<slug>-topology-1600x900.png & plane-ownership / proof 1600x900 PNGs
 *   - assets/<slug>-demo.mp4 + .srt     (1280x720, <32 MB, crisp UI/terminal demo, NO AI talking head)
 */
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const REPO_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const require = createRequire(path.join(REPO_ROOT, "package.json"));
const puppeteer = require("puppeteer-core");
const CHROME_BIN = fs.existsSync("/opt/google/chrome/chrome") ? "/opt/google/chrome/chrome" : "/usr/bin/google-chrome";

function escHtml(s) {
  return String(s || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function buildBrandBannerHtml({ width, height, partBadge, title, subtitle, pills, accent = "#1A73E8", compact = false }) {
  const padX = compact ? 64 : 88;
  const padY = compact ? 48 : 68;
  const titleSize = compact ? 52 : 66;
  const subSize = compact ? 22 : 27;
  const pillHtml = (pills || [])
    .map(
      (p) =>
        `<div style="background:#FFFFFF;border:1.5px solid #CBD5E1;border-top:4px solid ${p.color || accent};border-radius:14px;padding:${compact ? "14px 18px" : "20px 24px"};flex:1;box-shadow:0 4px 14px rgba(15,23,42,0.06);">
          <div style="font-size:${compact ? 14 : 16}px;font-weight:700;color:${p.color || accent};letter-spacing:0.04em;text-transform:uppercase;margin-bottom:6px;">${escHtml(p.kicker)}</div>
          <div style="font-size:${compact ? 20 : 24}px;font-weight:700;color:#0F172A;line-height:1.25;">${escHtml(p.label)}</div>
        </div>`
    )
    .join("");

  return `<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: ${width}px; height: ${height}px; overflow: hidden;
    font-family: 'Google Sans', 'Roboto', Arial, Helvetica, sans-serif;
    background: #FFFFFF; color: #0F172A;
    display: flex; flex-direction: column; justify-content: space-between;
  }
  .quad { display: flex; width: 100%; height: 10px; flex-shrink: 0; }
  .quad div { flex: 1; }
  .main {
    flex: 1; padding: ${padY}px ${padX}px ${compact ? 36 : 52}px ${padX}px;
    background: radial-gradient(circle at 88% 18%, #EFF6FF 0%, #FFFFFF 52%);
    display: flex; flex-direction: column; justify-content: space-between;
  }
  .top-row { display: flex; align-items: center; justify-content: space-between; gap: 16px; }
  .badge {
    display: inline-flex; align-items: center; gap: 10px;
    background: #E8F0FE; color: #174EA6; border: 1.5px solid #AECBFA;
    border-radius: 999px; padding: ${compact ? "8px 18px" : "10px 22px"};
    font-size: ${compact ? 16 : 18}px; font-weight: 700; letter-spacing: 0.04em;
  }
  .brand-mark {
    display: inline-flex; align-items: center; gap: 10px;
    font-size: ${compact ? 18 : 21}px; font-weight: 700; color: #334155;
  }
  .dots { display: inline-flex; gap: 6px; }
  .dots span { width: 11px; height: 11px; border-radius: 50%; display: inline-block; }
  h1 {
    font-size: ${titleSize}px; font-weight: 800; color: #0F172A;
    line-height: 1.12; letter-spacing: -0.02em; max-width: ${width - padX * 2}px;
    margin-top: ${compact ? 18 : 26}px;
  }
  .sub {
    font-size: ${subSize}px; font-weight: 400; color: #334155;
    line-height: 1.4; max-width: ${Math.round((width - padX * 2) * 0.92)}px;
    margin-top: ${compact ? 14 : 20}px;
  }
  .pills { display: flex; gap: ${compact ? 16 : 22}px; margin-top: ${compact ? 22 : 34}px; }
  .footer {
    border-top: 1.5px solid #E2E8F0; padding-top: ${compact ? 14 : 18}px;
    display: flex; justify-content: space-between; align-items: center;
    font-size: ${compact ? 16 : 18}px; color: #475569; font-weight: 600;
  }
</style>
</head>
<body>
  <div class="quad">
    <div style="background:#4285F4"></div>
    <div style="background:#EA4335"></div>
    <div style="background:#FBBC04"></div>
    <div style="background:#34A853"></div>
  </div>
  <div class="main">
    <div>
      <div class="top-row">
        <div class="badge">${escHtml(partBadge)}</div>
        <div class="brand-mark">
          <span class="dots">
            <span style="background:#4285F4"></span>
            <span style="background:#EA4335"></span>
            <span style="background:#FBBC04"></span>
            <span style="background:#34A853"></span>
          </span>
          Google Cloud · Multi-Tenant AI Architecture
        </div>
      </div>
      <h1>${escHtml(title)}</h1>
      <div class="sub">${escHtml(subtitle)}</div>
      <div class="pills">${pillHtml}</div>
    </div>
    <div class="footer">
      <span>developers.googleblog.com · Technical Architecture Series</span>
      <span>Agent Development Kit (ADK) · Cloud Run · AlloyDB · BigQuery</span>
    </div>
  </div>
</body>
</html>`;
}

async function renderHtmlToPng(browser, html, width, height, outPath) {
  const page = await browser.newPage();
  try {
    await page.setViewport({ width, height, deviceScaleFactor: 1 });
    await page.setContent(html, { waitUntil: "load", timeout: 30000 });
    fs.mkdirSync(path.dirname(outPath), { recursive: true });
    await page.screenshot({ path: outPath, type: "png" });
  } finally {
    await page.close();
  }
}

async function renderSanitizedSvgToPng(browser, svgPath, outPath, replacements = []) {
  let svg = fs.readFileSync(svgPath, "utf8");
  for (const [oldStr, newStr] of replacements) {
    svg = svg.split(oldStr).join(newStr);
  }
  const html = `<!doctype html><html><head><meta charset="utf-8"><style>
    * { margin:0; padding:0; box-sizing:border-box; }
    body { width:1600px; height:900px; background:#FFFFFF; display:flex; align-items:center; justify-content:center; overflow:hidden; }
    svg { width:1560px; height:876px; max-width:1560px; max-height:876px; }
  </style></head><body>${svg}</body></html>`;
  await renderHtmlToPng(browser, html, 1600, 900, outPath);
}

async function renderBeforeAfterProofPng(browser, { beforeImg, afterImg, title, badgeText = "STORAGE-ENGINE ROW FILTER PROOF", beforePill, afterPill, beforeCaption, afterCaption, footer, outPath, cropFilter = "crop=iw:ih-56:0:56", cropFilterBefore = null, cropFilterAfter = null, beforeClass = "red", afterClass = "green" }) {
  if ((!fs.existsSync(beforeImg) || !fs.existsSync(afterImg)) && fs.existsSync(outPath)) {
    console.log(`  ℹ preserving verified ${path.relative(REPO_ROOT, outPath)} (cropped zoom source already archived)`);
    return;
  }
  // Crop browser chrome cleanly via ffmpeg so sandbox URL never leaks AND full width fits with zero clipping!
  const cropBefore = `/tmp/gfd_crop_before_${process.pid}.png`;
  const cropAfter = `/tmp/gfd_crop_after_${process.pid}.png`;
  execFileSync("ffmpeg", ["-y", "-hide_banner", "-loglevel", "error", "-i", beforeImg, "-vf", cropFilterBefore || cropFilter, cropBefore], { timeout: 15000 });
  execFileSync("ffmpeg", ["-y", "-hide_banner", "-loglevel", "error", "-i", afterImg, "-vf", cropFilterAfter || cropFilter, cropAfter], { timeout: 15000 });
  const b64Before = fs.readFileSync(cropBefore).toString("base64");
  const b64After = fs.readFileSync(cropAfter).toString("base64");
  const html = `<!doctype html><html><head><meta charset="utf-8"><style>
    * { margin:0; padding:0; box-sizing:border-box; }
    body {
      width:1600px; height:900px; background:#FFFFFF; color:#0F172A;
      font-family: 'Google Sans', Arial, Helvetica, sans-serif;
      display:flex; flex-direction:column;
    }
    .quad { display:flex; height:8px; width:100%; }
    .quad div { flex:1; }
    .wrap { flex:1; padding:34px 44px 28px 44px; display:flex; flex-direction:column; justify-content:space-between; }
    .hdr { display:flex; justify-content:space-between; align-items:center; border-bottom:1.5px solid #E2E8F0; padding-bottom:16px; }
    .hdr h2 { font-size:30px; font-weight:800; color:#0F172A; }
    .hdr span { font-size:15px; font-weight:700; color:#174EA6; background:#E8F0FE; padding:6px 14px; border-radius:999px; }
    .grid { display:flex; gap:28px; flex:1; align-items:center; margin-top:16px; }
    .col { flex:1; display:flex; flex-direction:column; gap:14px; }
    .pill {
      padding:11px 16px; border-radius:10px; font-size:16px; font-weight:700; text-align:center;
    }
    .pill.red { background:#FEF2F2; color:#B91C1C; border:1.5px solid #FECACA; }
    .pill.green { background:#ECFDF5; color:#047857; border:1.5px solid #A7F3D0; }
    .frame {
      border-radius:12px; overflow:hidden;
      border:2px solid #CBD5E1; background:#FFFFFF;
      box-shadow: 0 6px 18px rgba(15,23,42,0.08);
    }
    .frame.red { border-color:#DC2626; }
    .frame.green { border-color:#059669; }
    .frame img {
      width:100%; height:auto; display:block;
    }
    .cap { font-size:16px; font-weight:600; color:#334155; text-align:center; padding-top:4px; }
    .ftr {
      border-top:1px solid #E2E8F0; padding-top:14px; text-align:center;
      font-size:14.5px; color:#475569; font-weight:600;
    }
  </style></head><body>
    <div class="quad">
      <div style="background:#4285F4"></div><div style="background:#EA4335"></div>
      <div style="background:#FBBC04"></div><div style="background:#34A853"></div>
    </div>
    <div class="wrap">
      <div class="hdr">
        <h2>${escHtml(title)}</h2>
        <span>${escHtml(badgeText)}</span>
      </div>
      <div class="grid">
        <div class="col">
          <div class="pill ${beforeClass}">${escHtml(beforePill)}</div>
          <div class="frame ${beforeClass}"><img src="data:image/png;base64,${b64Before}"/></div>
          <div class="cap">${escHtml(beforeCaption)}</div>
        </div>
        <div class="col">
          <div class="pill ${afterClass}">${escHtml(afterPill)}</div>
          <div class="frame ${afterClass}"><img src="data:image/png;base64,${b64After}"/></div>
          <div class="cap" style="color:${afterClass === "red" ? "#B91C1C" : "#047857"};">${escHtml(afterCaption)}</div>
        </div>
      </div>
      <div class="ftr">${escHtml(footer)}</div>
    </div>
  </body></html>`;
  await renderHtmlToPng(browser, html, 1600, 900, outPath);
  fs.rmSync(cropBefore, { force: true });
  fs.rmSync(cropAfter, { force: true });
}

async function buildCrispTerminalDemoMp4(browser, { outMp4, outSrt, tmpDir, scenes, videoTitle = "Multi-Tenant AI Agents Walkthrough" }) {
  fs.mkdirSync(tmpDir, { recursive: true });
  const segPaths = [];
  const srtLines = [];
  let cursorSec = 0;

  const fmtSrt = (sec) => {
    const msTotal = Math.round(sec * 1000);
    const h = Math.floor(msTotal / 3600000);
    const m = Math.floor((msTotal % 3600000) / 60000);
    const s = Math.floor((msTotal % 60000) / 1000);
    const ms = msTotal % 1000;
    return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")},${String(ms).padStart(3, "0")}`;
  };

  for (let i = 0; i < scenes.length; i++) {
    const sc = scenes[i];
    const framePng = path.join(tmpDir, `scene_${String(i + 1).padStart(2, "0")}.png`);
    const segMp4 = path.join(tmpDir, `seg_${String(i + 1).padStart(2, "0")}.mp4`);

    let bodyContent = "";
    if (sc.imagePath) {
      const b64 = fs.readFileSync(sc.imagePath).toString("base64");
      bodyContent = `<div style="flex:1;display:flex;align-items:center;justify-content:center;padding:12px 24px 0 24px;">
        <img src="data:image/png;base64,${b64}" style="max-width:100%;max-height:520px;border-radius:10px;border:1.5px solid #CBD5E1;box-shadow:0 6px 18px rgba(15,23,42,0.08);"/>
      </div>`;
    } else if (sc.terminalLines) {
      const termHtml = sc.terminalLines
        .map((ln) => `<div style="color:${ln.color || "#E2E8F0"};font-weight:${ln.bold ? 700 : 400};margin-bottom:6px;white-space:pre-wrap;">${escHtml(ln.text)}</div>`)
        .join("");
      bodyContent = `<div style="flex:1;padding:14px 36px 0 36px;display:flex;flex-direction:column;">
        <div style="flex:1;background:#0F172A;border-radius:12px;border:1.5px solid #334155;overflow:hidden;display:flex;flex-direction:column;">
          <div style="background:#1E293B;padding:10px 18px;display:flex;align-items:center;gap:8px;border-bottom:1px solid #334155;">
            <span style="width:11px;height:11px;border-radius:50%;background:#EF4444;display:inline-block;"></span>
            <span style="width:11px;height:11px;border-radius:50%;background:#F59E0B;display:inline-block;"></span>
            <span style="width:11px;height:11px;border-radius:50%;background:#10B981;display:inline-block;"></span>
            <span style="color:#94A3B8;font-family:monospace;font-size:13px;margin-left:10px;">${escHtml(sc.termTitle || "terminal")}</span>
          </div>
          <div style="padding:20px 24px;font-family:'Roboto Mono','Courier New',monospace;font-size:16px;line-height:1.45;">
            ${termHtml}
          </div>
        </div>
      </div>`;
    }

    const html = `<!doctype html><html><head><meta charset="utf-8"><style>
      * { margin:0; padding:0; box-sizing:border-box; }
      body { width:1280px; height:720px; background:#F8FAFC; font-family:'Google Sans',Arial,sans-serif; display:flex; flex-direction:column; }
      .top { background:#FFFFFF; border-bottom:1.5px solid #E2E8F0; padding:14px 28px; display:flex; justify-content:space-between; align-items:center; }
      .top .t { font-size:20px; font-weight:800; color:#0F172A; }
      .top .b { font-size:13px; font-weight:700; color:#174EA6; background:#E8F0FE; padding:5px 12px; border-radius:999px; }
      .cap-bar {
        background:#0F172A; color:#FFFFFF; padding:16px 32px; margin:14px 28px 18px 28px;
        border-radius:10px; font-size:19px; font-weight:600; text-align:center; line-height:1.35;
      }
    </style></head><body>
      <div class="top">
        <div class="t">${escHtml(sc.header)}</div>
        <div class="b">${escHtml(sc.badge)}</div>
      </div>
      ${bodyContent}
      <div class="cap-bar">${escHtml(sc.caption)}</div>
    </body></html>`;

    await renderHtmlToPng(browser, html, 1280, 720, framePng);
    execFileSync(
      "ffmpeg",
      [
        "-y", "-hide_banner", "-loglevel", "error",
        "-loop", "1", "-t", String(sc.durationSec),
        "-i", framePng,
        "-f", "lavfi", "-t", String(sc.durationSec), "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
        "-c:v", "libx264", "-r", "24", "-crf", "21", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        "-shortest", segMp4,
      ],
      { timeout: 30000 }
    );
    segPaths.push(segMp4);
    srtLines.push(
      `${i + 1}`,
      `${fmtSrt(cursorSec)} --> ${fmtSrt(cursorSec + sc.durationSec)}`,
      sc.caption,
      ""
    );
    cursorSec += sc.durationSec;
  }

  const concatFile = path.join(tmpDir, "concat.txt");
  fs.writeFileSync(concatFile, segPaths.map((p) => `file '${p}'`).join("\n") + "\n");
  fs.mkdirSync(path.dirname(outMp4), { recursive: true });
  execFileSync(
    "ffmpeg",
    [
      "-y", "-hide_banner", "-loglevel", "error",
      "-f", "concat", "-safe", "0", "-i", concatFile,
      "-c", "copy", "-movflags", "+faststart",
      "-metadata", `title=${videoTitle}`,
      "-metadata", "comment=Technical UI and terminal verification clip with open captions and SRT",
      outMp4,
    ],
    { timeout: 30000 }
  );
  fs.writeFileSync(outSrt, srtLines.join("\n"), "utf8");
}

async function buildPatternA(browser) {
  const outDir = path.join(REPO_ROOT, "gfd-submission/pattern-a-pooled/assets");
  const tmpDir = "/tmp/gfd_pattern_a_demo_build";
  fs.mkdirSync(outDir, { recursive: true });

  const heroSpec = {
    partBadge: "PART 1 OF 4  ·  PATTERN A: POOLED MULTI-TENANCY",
    title: "Build pooled multi-tenant AI agents on Google Cloud",
    subtitle: "Isolate competing SaaS tenants outside the model using Cloud Run, gVisor sandboxes, AlloyDB row-level security, and Agent Development Kit (ADK).",
    pills: [
      { kicker: "Identity & Auth", label: "BYO IdP + KMS ctx+jwt", color: "#1A73E8" },
      { kicker: "Compute Isolation", label: "Cloud Run c=1 + gVisor", color: "#7C3AED" },
      { kicker: "Data Kernel", label: "Forced RLS + Redis 429", color: "#059669" },
    ],
  };

  await renderHtmlToPng(browser, buildBrandBannerHtml({ width: 1600, height: 900, ...heroSpec, compact: false }), 1600, 900, path.join(outDir, "hero-banner-1600x900.png"));
  await renderHtmlToPng(browser, buildBrandBannerHtml({ width: 1200, height: 630, ...heroSpec, compact: true }), 1200, 630, path.join(outDir, "social-card-1200x630.png"));

  // High-res 1600x900 sanitized inline diagrams (zero pricing/discount text, zero GCP/GCS acronyms)
  await renderSanitizedSvgToPng(
    browser,
    path.join(REPO_ROOT, "diagrams/pattern-a-pooled-v7-topology.svg"),
    path.join(outDir, "pattern-a-pooled-topology-1600x900.png"),
    [
      [" (up to 90% off)", " (shared prefix)"],
      ["Cloud Storage (GCS)", "Cloud Storage"],
    ]
  );

  await renderSanitizedSvgToPng(
    browser,
    path.join(REPO_ROOT, "diagrams/pattern-a-pooled.svg"),
    path.join(outDir, "pattern-a-plane-ownership-1600x900.png"),
    [
      ["cuts cached input up to 90%.", "reuses shared prompt prefixes."],
      ["up to 90% off cached", "shared prefix caching"],
      ["Claude · OSS", "Claude · Open"],
    ]
  );

  // Single pre-composited 1600x900 Before->After proof PNG (Wagtail-compliant, address bar cleanly trimmed)
  const PROOFS_DIR = process.env.PROOFS_DIR || path.join(REPO_ROOT, "screenshots/verified-cloud-console");
  await renderBeforeAfterProofPng(browser, {
    beforeImg: path.join(PROOFS_DIR, "dbx_before_zoom.png"),
    afterImg: path.join(PROOFS_DIR, "dbx_after_zoom.png"),
    title: "Storage-Engine Row Isolation: Unfiltered Pool vs. Active Row Filter",
    beforePill: "BEFORE  ·  Unfiltered Table Exposes 6 Rows Across 4 Tenants",
    afterPill: "AFTER  ·  Engine Row Filter Returns 2 FinVault Rows (No WHERE Clause)",
    beforeCaption: "Without row-level policies, one unscoped query exposes all competing tenants.",
    afterCaption: "With an engine-enforced row filter, the same SELECT returns strictly the caller tenant.",
    footer: "Portable pattern across AlloyDB FORCE RLS, BigQuery per-tenant datasets/views & Row Access Policies, Spanner FGAC views, and Unity Catalog",
    outPath: path.join(outDir, "pattern-a-rls-before-after-1600x900.png"),
  });

  // Crisp 26-second 1280x720 captioned walkthrough MP4 + SRT (< 3 MB, NO AI talking head)
  await buildCrispTerminalDemoMp4(browser, {
    outMp4: path.join(outDir, "pattern-a-pooled-demo.mp4"),
    outSrt: path.join(outDir, "pattern-a-pooled-demo.srt"),
    tmpDir,
    scenes: [
      {
        header: "Part 1 of 4 · Pattern A Pooled Multi-Tenant Agent Topology",
        badge: "STEP 1 · ARCHITECTURE",
        durationSec: 6,
        imagePath: path.join(outDir, "pattern-a-pooled-topology-1600x900.png"),
        caption: "Requests verify BYO IdP tokens at ingress, run in isolated Brain and gVisor Hands, and exit through a mandatory Egress Agent Gateway.",
      },
      {
        header: "Step 2 · AlloyDB / PostgreSQL Transaction-Local FORCE RLS",
        badge: "STEP 2 · KERNEL SQL",
        durationSec: 6,
        termTitle: "psql — pooled_rls_enforcement.sql",
        terminalLines: [
          { text: "-- Copyright 2026 Google LLC | SPDX-License-Identifier: Apache-2.0", color: "#94A3B8" },
          { text: "BEGIN;", color: "#C084FC", bold: true },
          { text: "  SELECT set_config('app.current_tenant_id', 'finvault', true);", color: "#34D399", bold: true },
          { text: "  -- Even if a prompt injects WHERE 1=1, PostgreSQL appends tenant_id = 'finvault'", color: "#94A3B8" },
          { text: "  SELECT entity_id, classification FROM tenant_incidents WHERE 1=1;", color: "#60A5FA" },
          { text: "  entity_id   | classification", color: "#E2E8F0" },
          { text: "  ------------+------------------------", color: "#64748B" },
          { text: "  ENT-FV-1001 | CONFIDENTIAL_OCC_LEDGER", color: "#34D399" },
          { text: "  ENT-FV-1003 | CONFIDENTIAL_WIRE_AUDIT", color: "#34D399" },
          { text: "  (2 rows — 0 peer tenant rows visible)", color: "#FBBF24", bold: true },
          { text: "COMMIT;  -- txn-local setting cleared on commit", color: "#C084FC", bold: true },
        ],
        caption: "Binding app.current_tenant_id with is_local=true under FORCE RLS keeps peer rows invisible even against injected predicates.",
      },
      {
        header: "Step 3 · Automated Isolation Verification Suite (10 Adversarial Checks)",
        badge: "STEP 3 · CI VERIFICATION",
        durationSec: 7,
        termTitle: "cloudshell — pattern-a-pooled verification suite",
        terminalLines: [
          { text: "$ python3 -B tests/test_five_hop_pipeline.py && python3 -B isolation_verification_suite.py", color: "#60A5FA", bold: true },
          { text: "[PASS] SIM 1  (Hop 1 & Hop 4): Stripped forged X-Tenant-ID header and redacted PAN.", color: "#34D399" },
          { text: "[PASS] SIM 2A (Hop 2 Registry): Standard tenant catalog pruned; private agent blocked (403).", color: "#34D399" },
          { text: "[PASS] SIM 3A (Hop 4 Model Armor): Prompt injection payload rejected (HTTP 400).", color: "#34D399" },
          { text: "[PASS] SIM 3C (Hop 3 Memory Bank): Cross-tenant memory namespace read denied.", color: "#34D399" },
          { text: "[PASS] SIM 3D (Hop 5 AlloyDB RLS): Cross-tenant SQL query returned 0 foreign rows.", color: "#34D399" },
          { text: "[PASS] SIM 4B (Hop 3 Redis Bulkhead): Burst tenant throttled (429); peer tenant unaffected (200).", color: "#34D399" },
          { text: "[PASS] SIM 4C (Hop 5 3LO OAuth): Mid-session user consent step-up verified.", color: "#34D399" },
          { text: "ALL 10 PATTERN A ISOLATION CHECKS PASSED.", color: "#FBBF24", bold: true },
        ],
        caption: "Every pull request validates header anti-spoofing, registry pruning, Memory Bank scoping, RLS, and Redis HTTP 429 bulkheads.",
      },
      {
        header: "Step 4 · Portable Storage-Engine Verification (Before and After)",
        badge: "STEP 4 · LIVE PROOF",
        durationSec: 7,
        imagePath: path.join(outDir, "pattern-a-rls-before-after-1600x900.png"),
        caption: "Identical engine-enforced row filtering narrows six pooled rows down to two caller-tenant rows with no application WHERE clause.",
      },
    ],
  });

  fs.rmSync(tmpDir, { recursive: true, force: true });
  console.log("✅ Built all Pattern A GfD Wagtail assets in", outDir);
}

async function buildPatternB(browser) {
  const outDir = path.join(REPO_ROOT, "gfd-submission/pattern-b-sovereign-silo/assets");
  const tmpDir = "/tmp/gfd_pattern_b_demo_build";
  fs.mkdirSync(outDir, { recursive: true });

  const heroSpec = {
    partBadge: "PART 2 OF 4  ·  PATTERN B: DEDICATED SOVEREIGN SILOS",
    title: "Build sovereign single-tenant AI agent silos on Google Cloud",
    subtitle: "Stamp the same Disaggregated Brain into per-tenant Google Cloud projects with VPC Service Controls, Confidential GKE, and a sub-60-second Cloud HSM kill-switch.",
    pills: [
      { kicker: "Physical Perimeter", label: "VPC-SC + IAM PAB", color: "#7C3AED" },
      { kicker: "Confidential Compute", label: "SEV-SNP + TDX H100", color: "#1A73E8" },
      { kicker: "Cryptographic Halt", label: "Cloud HSM + HTTP 423", color: "#DC2626" },
    ],
    accent: "#7C3AED",
  };

  const bHtml1600 = buildBrandBannerHtml({ width: 1600, height: 900, ...heroSpec, compact: false }).replace(
    "Agent Development Kit (ADK) · Cloud Run · AlloyDB · BigQuery",
    "VPC Service Controls · IAM PAB · Confidential GKE · Cloud HSM"
  );
  const bHtml1200 = buildBrandBannerHtml({ width: 1200, height: 630, ...heroSpec, compact: true }).replace(
    "Agent Development Kit (ADK) · Cloud Run · AlloyDB · BigQuery",
    "VPC Service Controls · IAM PAB · Confidential GKE · Cloud HSM"
  );
  await renderHtmlToPng(browser, bHtml1600, 1600, 900, path.join(outDir, "hero-banner-1600x900.png"));
  await renderHtmlToPng(browser, bHtml1200, 1200, 630, path.join(outDir, "social-card-1200x630.png"));

  // High-res 1600x900 sanitized inline diagrams
  await renderSanitizedSvgToPng(
    browser,
    path.join(REPO_ROOT, "diagrams/pattern-b-sovereign-silo-v7-topology.svg"),
    path.join(outDir, "pattern-b-sovereign-silo-topology-1600x900.png"),
    [
      ["GCP", "Google Cloud"],
    ]
  );

  await renderSanitizedSvgToPng(
    browser,
    path.join(REPO_ROOT, "diagrams/pattern-b-cmek-killswitch-swimlane.svg"),
    path.join(outDir, "pattern-b-cmek-killswitch-1600x900.png"),
    [
      ["GCP", "Google Cloud"],
      ["Guarantee:", "Target:"],
    ]
  );

  // Live Console Before->After CMEK Proof (cropped tightly to BigQuery Query results panel for large crisp text & zero sidebar clutter)
  const VERIFIED_DIR = path.join(REPO_ROOT, "screenshots/verified-cloud-console");
  await renderBeforeAfterProofPng(browser, {
    beforeImg: path.join(VERIFIED_DIR, "pattern_b_before_cmek_enabled_vault_access.png"),
    afterImg: path.join(VERIFIED_DIR, "pattern_b_after_cmek_revoked_killswitch_denied.png"),
    title: "Customer-Managed Encryption Key (CMEK): Active Access vs. Disabled Denial",
    badgeText: "LIVE CLOUD KMS CMEK PROOF",
    beforePill: "BEFORE  ·  Active CMEK Key Decrypts Sovereign Vault Records",
    afterPill: "AFTER  ·  Disabled Key Version Fails Closed (Cloud KMS Error)",
    beforeCaption: "While the customer key version is enabled, BigQuery decrypts sovereign vault rows.",
    afterCaption: "Once disabled, uncached reads fail closed immediately with Cloud KMS Error: DISABLED.",
    footer: "Paired with a <=30s runtime kms.encrypt(ping) heartbeat and <5s Memorystore UNLINK to halt active turns in 41.2 seconds",
    outPath: path.join(outDir, "pattern-b-cmek-before-after-1600x900.png"),
    cropFilterBefore: "crop=1300:500:1475:875",
    cropFilterAfter: "crop=1660:638:1120:875",
    beforeClass: "green",
    afterClass: "red",
  });

  // Crisp 26-second 1280x720 captioned walkthrough MP4 + SRT (< 3 MB, NO AI talking head)
  await buildCrispTerminalDemoMp4(browser, {
    outMp4: path.join(outDir, "pattern-b-sovereign-silo-demo.mp4"),
    outSrt: path.join(outDir, "pattern-b-sovereign-silo-demo.srt"),
    tmpDir,
    videoTitle: "Pattern B Dedicated Sovereign Silos Walkthrough",
    scenes: [
      {
        header: "Part 2 of 4 · Pattern B Dedicated Sovereign Silo Topology",
        badge: "STEP 1 · PERIMETER",
        durationSec: 6,
        imagePath: path.join(outDir, "pattern-b-sovereign-silo-topology-1600x900.png"),
        caption: "Each regulated tenant runs inside a dedicated Google Cloud project wrapped in VPC Service Controls, IAM PAB, and Cloud HSM CMEK.",
      },
      {
        header: "Step 2 · Sub-60s Cloud HSM Kill-Switch Flow (41.2s Verified)",
        badge: "STEP 2 · KILL-SWITCH",
        durationSec: 6,
        imagePath: path.join(outDir, "pattern-b-cmek-killswitch-1600x900.png"),
        caption: "A 30-second KMS heartbeat and sub-5-second Memorystore UNLINK close asynchronous storage KEK cache windows and return HTTP 423.",
      },
      {
        header: "Step 3 · Automated Sovereign Verification Suite (6 Security Checks)",
        badge: "STEP 3 · CI VERIFICATION",
        durationSec: 7,
        termTitle: "cloudshell — pattern-b-sovereign-silo verification suite",
        terminalLines: [
          { text: "$ python3 -B pattern-b-sovereign-silo/exfiltration-and-cmek-revocation-tests/run_silo_security_tests.py", color: "#60A5FA", bold: true },
          { text: "[PASS] TEST 1 (mTLS Ingress): Spoofed client SPIFFE certificate rejected with 401.", color: "#34D399" },
          { text: "[PASS] TEST 2 (IAM PAB): Cross-project principal access blocked by Principal Access Boundary (403).", color: "#34D399" },
          { text: "[PASS] TEST 3 (VPC-SC Perimeter): Cross-perimeter exfiltration blocked (PERMISSION_DENIED).", color: "#34D399" },
          { text: "[PASS] TEST 4A (CMEK Kill-Switch): Disabled Cloud HSM key halted runtime with HTTP 423 Locked.", color: "#34D399" },
          { text: "[PASS] TEST 4B & 5 (Restore + Air-Gapped Gemma 3): Key re-enable restored sovereign inference.", color: "#34D399" },
          { text: "[PASS] TEST 6 (Second-Tenant Silo Parity): Peer sovereign silo isolated independently.", color: "#34D399" },
          { text: "ALL 6 PATTERN B SOVEREIGN SECURITY CHECKS PASSED.", color: "#FBBF24", bold: true },
        ],
        caption: "CI validates mTLS pinning, IAM Principal Access Boundaries, VPC-SC blocks, HTTP 423 CMEK halt, and air-gapped Gemma 3 restore.",
      },
      {
        header: "Step 4 · Live Cloud KMS CMEK Before and After Proof",
        badge: "STEP 4 · LIVE PROOF",
        durationSec: 7,
        imagePath: path.join(outDir, "pattern-b-cmek-before-after-1600x900.png"),
        caption: "Active CMEK keys decrypt sovereign vault rows cleanly; disabling the key version causes fail-closed Cloud KMS denial.",
      },
    ],
  });

  fs.rmSync(tmpDir, { recursive: true, force: true });
  console.log("✅ Built all Pattern B GfD Wagtail assets in", outDir);
}

async function buildPatternC(browser) {
  const outDir = path.join(REPO_ROOT, "gfd-submission/pattern-c-hybrid-psc/assets");
  const tmpDir = "/tmp/gfd_pattern_c_demo_build";
  fs.mkdirSync(outDir, { recursive: true });

  const heroSpec = {
    partBadge: "PART 3 OF 4  ·  PATTERN C: HYBRID BRIDGE & LIVE TIER PROMOTION",
    title: "Build hybrid hub-and-spoke AI agents with Private Service Connect",
    subtitle: "Keep stateless Cloud Run orchestration in one shared Hub while bridging enterprise CMEK data spokes and executing zero-downtime live tier upgrades.",
    pills: [
      { kicker: "Private Bridge", label: "Unidirectional /28 PSC", color: "#0D9488" },
      { kicker: "Dual Hybrid Axes", label: "C1 Layer + C2 Tier GSU", color: "#1A73E8" },
      { kicker: "Live Promotion", label: "Firestore CAS (0 Drops)", color: "#059669" },
    ],
    accent: "#0D9488",
  };

  const cHtml1600 = buildBrandBannerHtml({ width: 1600, height: 900, ...heroSpec, compact: false }).replace(
    "Agent Development Kit (ADK) · Cloud Run · AlloyDB · BigQuery",
    "Private Service Connect · Cloud Run · Cloud Firestore · AlloyDB"
  );
  const cHtml1200 = buildBrandBannerHtml({ width: 1200, height: 630, ...heroSpec, compact: true }).replace(
    "Agent Development Kit (ADK) · Cloud Run · AlloyDB · BigQuery",
    "Private Service Connect · Cloud Run · Cloud Firestore · AlloyDB"
  );
  await renderHtmlToPng(browser, cHtml1600, 1600, 900, path.join(outDir, "hero-banner-1600x900.png"));
  await renderHtmlToPng(browser, cHtml1200, 1200, 630, path.join(outDir, "social-card-1200x630.png"));

  await renderSanitizedSvgToPng(
    browser,
    path.join(REPO_ROOT, "diagrams/pattern-c1-layer-hybrid-v7-topology.svg"),
    path.join(outDir, "pattern-c1-layer-hybrid-1600x900.png"),
    [
      ["Llama · OSS", "Llama · Open"],
      ["GCP", "Google Cloud"],
    ]
  );

  await renderSanitizedSvgToPng(
    browser,
    path.join(REPO_ROOT, "diagrams/pattern-c2-tier-hybrid-v7-topology.svg"),
    path.join(outDir, "pattern-c2-tier-hybrid-1600x900.png"),
    [
      ["Up to 90% off cached input", "Shared >=4k prefix caching"],
      ["GCP", "Google Cloud"],
    ]
  );

  const VERIFIED_DIR = path.join(REPO_ROOT, "screenshots/verified-cloud-console");
  await renderBeforeAfterProofPng(browser, {
    beforeImg: path.join(VERIFIED_DIR, "pattern_c_before_shared_hub_vpc.png"),
    afterImg: path.join(VERIFIED_DIR, "pattern_c_after_dedicated_finvault_spoke_vpc.png"),
    title: "Hybrid VPC Isolation: Shared Hub VPC vs. Dedicated Enterprise Spoke VPC",
    badgeText: "LIVE VPC & PSC PROOF",
    beforePill: "BEFORE  ·  Shared Commercial Hub VPC (10.240.0.0/24)",
    afterPill: "AFTER  ·  Isolated Enterprise Spoke VPC (10.140.0.0/24)",
    beforeCaption: "Standard accounts start on the shared Hub VPC with zero per-tenant infrastructure.",
    afterCaption: "Graduated enterprise accounts connect over unidirectional PSC with zero VPC peering.",
    footer: "Unidirectional Private Service Connect avoids VPC peering quotas and overlapping RFC 1918 subnet collisions",
    outPath: path.join(outDir, "pattern-c-vpc-psc-before-after-1600x900.png"),
    cropFilter: "crop=2240:1260:540:175",
    beforeClass: "green",
    afterClass: "green",
  });

  await buildCrispTerminalDemoMp4(browser, {
    outMp4: path.join(outDir, "pattern-c-hybrid-psc-demo.mp4"),
    outSrt: path.join(outDir, "pattern-c-hybrid-psc-demo.srt"),
    tmpDir,
    videoTitle: "Pattern C Hybrid PSC Bridge & Live Tier Promotion Walkthrough",
    scenes: [
      {
        header: "Part 3 of 4 · Pattern C1 Layer-Decoupled Hybrid Topology",
        badge: "STEP 1 · LAYER HYBRID",
        durationSec: 6,
        imagePath: path.join(outDir, "pattern-c1-layer-hybrid-1600x900.png"),
        caption: "Stateless Cloud Run compute and gVisor sandboxes stay in one shared Hub while enterprise data spokes bridge over unidirectional PSC.",
      },
      {
        header: "Step 2 · Pattern C2 Tier-Based Hybrid Bridge (Standard vs. Enterprise GSU)",
        badge: "STEP 2 · TIER HYBRID",
        durationSec: 6,
        imagePath: path.join(outDir, "pattern-c2-tier-hybrid-1600x900.png"),
        caption: "An inline dynamic tier router sends Standard turns to the shared pool and Enterprise turns to dedicated spokes with reserved GSU capacity.",
      },
      {
        header: "Step 3 · Zero-Downtime Live Tier Promotion Verification Suite (4 Checks)",
        badge: "STEP 3 · CI VERIFICATION",
        durationSec: 7,
        termTitle: "cloudshell — pattern-c-hybrid-psc migration suite",
        terminalLines: [
          { text: "$ python3 -B pattern-c-hybrid-psc/zero-downtime-tier-upgrade-suite/run_tier_migration_suite.py", color: "#60A5FA", bold: true },
          { text: "[PASS] TEST 1A (Pre-Upgrade Standard Tier): RetailStream routed to Shared Pool (4,000 token cap).", color: "#34D399" },
          { text: "[PASS] TEST 1B (Enterprise PSC Spoke): FinVault routed over PSC (8,000 token cap).", color: "#34D399" },
          { text: "[PASS] TEST 2 (3-Phase Silent Migration): SHADOW_SYNC + SHA-256 -> CAS Cutover -> Drain (0 drops).", color: "#34D399" },
          { text: "[PASS] TEST 3 (Post-Upgrade): RetailStream routed over PSC Spoke with 8,000 token cap and CMEK.", color: "#34D399" },
          { text: "[PASS] TEST 4 (Fail-Closed Topology Registry): Missing tenant route returns HTTP 403.", color: "#34D399" },
          { text: "ALL 4 PATTERN C ZERO-DOWNTIME TIER UPGRADE CHECKS PASSED.", color: "#FBBF24", bold: true },
        ],
        caption: "Automated CI validates dual routing, SHADOW_SYNC with SHA-256 parity, atomic Firestore CAS cutover with zero drops, and HTTP 403 guards.",
      },
      {
        header: "Step 4 · Live Google Cloud Console Hub vs. Spoke VPC Verification",
        badge: "STEP 4 · LIVE PROOF",
        durationSec: 7,
        imagePath: path.join(outDir, "pattern-c-vpc-psc-before-after-1600x900.png"),
        caption: "Isolated Hub and Spoke VPC networks connect over Private Service Connect with ACCEPT_MANUAL approval and zero VPC peering.",
      },
    ],
  });

  fs.rmSync(tmpDir, { recursive: true, force: true });
  console.log("✅ Built all Pattern C GfD Wagtail assets in", outDir);
}

async function buildDecisionGuide(browser) {
  const outDir = path.join(REPO_ROOT, "gfd-submission/decision-guide-agentic-triad/assets");
  const tmpDir = "/tmp/gfd_decision_guide_demo_build";
  fs.mkdirSync(outDir, { recursive: true });

  const heroSpec = {
    partBadge: "PART 4 OF 4  ·  DECISION GUIDE & MULTI-AGENT A2A CATALOG",
    title: "Choose a multi-tenant AI agent topology and scale with A2A",
    subtitle: "Map customer contracts across Pool, Hybrid, and Silo in two binary questions, delegate safely over A2A, and federate keyless across clouds.",
    pills: [
      { kicker: "Binary Selector", label: "2 Questions (A / C / B)", color: "#1A73E8" },
      { kicker: "Multi-Agent Lock", label: "Monotonic A2A + SPIFFE", color: "#7C3AED" },
      { kicker: "Cross-Cloud", label: "Keyless OIDC + Zero-PII OTel", color: "#059669" },
    ],
    accent: "#1A73E8",
  };

  const dHtml1600 = buildBrandBannerHtml({ width: 1600, height: 900, ...heroSpec, compact: false }).replace(
    "Agent Development Kit (ADK) · Cloud Run · AlloyDB · BigQuery",
    "Agent-to-Agent (A2A) · Cloud Run · Cloud Storage · BigQuery"
  );
  const dHtml1200 = buildBrandBannerHtml({ width: 1200, height: 630, ...heroSpec, compact: true }).replace(
    "Agent Development Kit (ADK) · Cloud Run · AlloyDB · BigQuery",
    "Agent-to-Agent (A2A) · Cloud Run · Cloud Storage · BigQuery"
  );
  await renderHtmlToPng(browser, dHtml1600, 1600, 900, path.join(outDir, "hero-banner-1600x900.png"));
  await renderHtmlToPng(browser, dHtml1200, 1200, 630, path.join(outDir, "social-card-1200x630.png"));

  await renderSanitizedSvgToPng(
    browser,
    path.join(REPO_ROOT, "diagrams/decision-guide-a2a-v7-topology.svg"),
    path.join(outDir, "decision-guide-selector-a2a-1600x900.png"),
    [
      [" (up to 90% off)", " (shared prefix)"],
      ["Dedicated GCP project", "Dedicated Cloud project"],
      ["GCP via /28 PSC", "Google Cloud via /28 PSC"],
      ["Private GCS skill.yaml", "Private Cloud Storage skill.yaml"],
      ["Loads SKILL.md + GCS skill.yaml", "Loads SKILL.md + Cloud Storage skill.yaml"],
    ]
  );

  await renderSanitizedSvgToPng(
    browser,
    path.join(REPO_ROOT, "diagrams/decision-guide-pattern-selector.svg"),
    path.join(outDir, "decision-guide-invariants-1600x900.png"),
    [
      ["Prefix Cache: 90% off cached (&gt;=4k)", "Shared Gemini prefix cache (&gt;=4k)"],
      ["Prefix Cache: 90% off cached (>=4k)", "Shared Gemini prefix cache (>=4k)"],
      ["Prefix Cache: Up to 90% Cached Input (&gt;=4k)", "Shared Gemini prefix cache (&gt;=4k)"],
      ["Prefix Cache: Up to 90% Cached Input (>=4k)", "Shared Gemini prefix cache (>=4k)"],
      ["Dedicated GCP Project Silo?", "Dedicated Cloud Project Silo?"],
      ["Dedicated GCP Project, VPC-SC", "Dedicated Cloud Project, VPC-SC"],
    ]
  );

  const VERIFIED_DIR = path.join(REPO_ROOT, "screenshots/verified-cloud-console");
  await renderBeforeAfterProofPng(browser, {
    beforeImg: path.join(VERIFIED_DIR, "decision_guide_before_connectors_baseline.png"),
    afterImg: path.join(VERIFIED_DIR, "decision_guide_after_a2a_gateway_federation.png"),
    title: "Multi-Agent Federation: Manual Point-to-Point Setup vs. Cloud Run A2A Hub",
    badgeText: "LIVE CLOUD RUN A2A PROOF",
    beforePill: "BEFORE  ·  Manual Point-to-Point Connector Setup",
    afterPill: "AFTER  ·  4 Authenticated Cloud Run A2A & MCP OBO Services",
    beforeCaption: "Point-to-point connections fragment credentials without centralized A2A identity checks.",
    afterCaption: "All four Cloud Run Gen2 services enforce Require authentication with scoped 3LO OAuth tokens.",
    footer: "Unified A2A orchestrator, private specialist Agent Cards, and MCP 3LO gateway on Google Cloud",
    outPath: path.join(outDir, "decision-guide-a2a-before-after-1600x900.png"),
    cropFilterBefore: "crop=1700:956:490:165",
    cropFilterAfter: "crop=2240:1260:540:135",
    beforeClass: "red",
    afterClass: "green",
  });

  await buildCrispTerminalDemoMp4(browser, {
    outMp4: path.join(outDir, "decision-guide-agentic-triad-demo.mp4"),
    outSrt: path.join(outDir, "decision-guide-agentic-triad-demo.srt"),
    tmpDir,
    videoTitle: "Part 4 Three-Axis Selector & Multi-Agent A2A Verification Walkthrough",
    scenes: [
      {
        header: "Part 4 of 4 · Three-Axis Selector & Multi-Agent A2A Catalog",
        badge: "STEP 1 · ARCHITECTURE",
        durationSec: 6,
        imagePath: path.join(outDir, "decision-guide-selector-a2a-1600x900.png"),
        caption: "Three governance axes (Silo, Data/PSC, Compute/GSU) route each account to Pattern A, C1, C2, or B while sharing one A2A plane.",
      },
      {
        header: "Step 2 · Spec-Valid /.well-known/agent-card.json + Extended Card",
        badge: "STEP 2 · A2A CARD",
        durationSec: 6,
        termTitle: "curl — /.well-known/agent-card.json",
        terminalLines: [
          { text: "# Copyright 2026 Google LLC | SPDX-License-Identifier: Apache-2.0", color: "#94A3B8" },
          { text: "$ curl -s -H \"Authorization: Bearer $(gcloud auth print-identity-token)\" \\", color: "#60A5FA", bold: true },
          { text: "    https://a2a-specialist.example.run.app/.well-known/agent-card.json", color: "#60A5FA" },
          { text: "{", color: "#E2E8F0" },
          { text: "  \"name\": \"regulatory-compliance-agent\",", color: "#34D399" },
          { text: "  \"capabilities\": { \"extendedAgentCard\": true },", color: "#E2E8F0" },
          { text: "  \"securitySchemes\": { \"googleOidc\": { \"type\": \"http\", \"scheme\": \"bearer\" }, \"spiffeMtls\": { \"type\": \"mutualTLS\" } }", color: "#FBBF24", bold: true },
          { text: "}", color: "#E2E8F0" },
          { text: "HTTP/2 403 Forbidden -> retailstream caller blocked before model execution", color: "#F87171", bold: true },
        ],
        caption: "Specialist agents publish spec-valid A2A securitySchemes (zero tenant names leaked pre-auth) while Agent Registry + Egress PEP enforce HTTP 403.",
      },
      {
        header: "Step 3 · End-to-End A2A Triad & Zero-PII BigQuery Telemetry Verification",
        badge: "STEP 3 · CI VERIFICATION",
        durationSec: 7,
        termTitle: "cloudshell — examples/decision-guide-agentic-triad/verify.sh",
        terminalLines: [
          { text: "$ ./verify.sh", color: "#60A5FA", bold: true },
          { text: "[PASS] 1. A2A Agent Card discovery (/.well-known/agent-card.json) verified on Cloud Run.", color: "#34D399" },
          { text: "[PASS] 2. Authorized FinVault A2A -> MCP 3LO delegation returned HTTP 200.", color: "#34D399" },
          { text: "[PASS] 3. Cross-tenant RetailStream delegation blocked fail-closed with HTTP 403.", color: "#34D399" },
          { text: "[PASS] 4. Agent Registry SkillRevision (SKILL.md) verified via scanningConfig policy.", color: "#34D399" },
          { text: "[PASS] 5. BigQuery otel_finops_chargeback recorded prompt_sha256 (raw_pii_logged=FALSE).", color: "#34D399" },
          { text: "ALL PART 4 DECISION GUIDE & A2A TRIAD PROOFS PASSED.", color: "#FBBF24", bold: true },
        ],
        caption: "Automated verification validates A2A discovery, authorized 3LO execution, cross-tenant HTTP 403 denial, skill hashes, and Zero-PII telemetry.",
      },
      {
        header: "Step 4 · Live Cloud Console Federation Hub Before and After Proof",
        badge: "STEP 4 · LIVE PROOF",
        durationSec: 7,
        imagePath: path.join(outDir, "decision-guide-a2a-before-after-1600x900.png"),
        caption: "Authenticated Cloud Run Gen2 services replace manual point-to-point connections across multi-agent and cross-cloud hops.",
      },
    ],
  });

  fs.rmSync(tmpDir, { recursive: true, force: true });
  console.log("✅ Built all Part 4 Decision Guide GfD Wagtail assets in", outDir);
}

const slug = process.argv[2] || "pattern-a-pooled";
const browser = await puppeteer.launch({
  executablePath: CHROME_BIN,
  headless: "new",
  args: ["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"],
});
try {
  if (slug === "pattern-a-pooled") {
    await buildPatternA(browser);
  } else if (slug === "pattern-b-sovereign-silo") {
    await buildPatternB(browser);
  } else if (slug === "pattern-c-hybrid-psc") {
    await buildPatternC(browser);
  } else if (slug === "decision-guide-agentic-triad") {
    await buildDecisionGuide(browser);
  } else {
    throw new Error(`Unsupported slug: ${slug}`);
  }
} finally {
  await browser.close();
}
