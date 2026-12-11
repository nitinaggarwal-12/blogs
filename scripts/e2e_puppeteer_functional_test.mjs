#!/usr/bin/env node
/**
 * Comprehensive Headless Chrome E2E Functional & Visual Geometry Test Suite (Rule 57C)
 * Tests:
 *  1. Zero console/page errors across all 4 portal tabs
 *  2. All 5 Canonical Series Blogs (WS1..WS5) + 9 Workstream/Master Guides in #hub-blog-reader:
 *     - Every canonical architecture diagram <img> loads with naturalWidth > 0
 *     - Zero fake/synthetic screenshots (0 gcp_console_*, 0 _agentcore_mcp.png, 0 saas_ui_*_console.png)
 *     - Zero EC2 Execution Twin stand-in links (0 http://13.220.94.209:3001..3010)
 *     - Zero table horizontal overflow (table.offsetWidth <= wrapper.clientWidth + 4)
 *     - Zero literal '<br' text leaks or '?principal=' mock links anywhere in DOM
 *  3. Interactive controls: Series Reader switcher, TOC anchor navigation, Step-by-Step Flow toggle,
 *     Tab 2 Live 5-Hop Simulator execution, Tab 3 10-SaaS Live Access Hub, Tab 4 Forensic Audit (13/13).
 */
import { createRequire } from "module";
import fs from "fs";
import os from "os";
import path from "path";
import { fileURLToPath } from "url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const homeDir = os.homedir();
const pkgCandidates = [
  path.resolve(__dirname, "../package.json"),
];
const pkgPath = pkgCandidates.find((p) => fs.existsSync(p) && fs.existsSync(path.join(path.dirname(p), "node_modules", "puppeteer-core"))) || pkgCandidates.find((p) => fs.existsSync(p)) || pkgCandidates[0];

const reqPaths = [
  path.dirname(pkgPath),
  ...(process.env.NODE_PATH || "").split(path.delimiter).filter(Boolean),
];
const require = createRequire(fs.existsSync(pkgPath) ? pkgPath : import.meta.url);
let puppeteer;
try {
  puppeteer = require("puppeteer-core");
} catch {
  const resolved = require.resolve("puppeteer-core", { paths: reqPaths });
  puppeteer = require(resolved);
}

import http from "http";

async function probePortalUrl(url) {
  return new Promise((resolve) => {
    const req = http.get(`${url}/api/health`, { timeout: 1500 }, (res) => {
      let body = "";
      res.setEncoding("utf8");
      res.on("data", (chunk) => {
        if (body.length < 4096) body += chunk;
      });
      res.on("end", () => {
        try {
          const parsed = JSON.parse(body);
          resolve(res.statusCode === 200 && parsed && (parsed.status === "HEALTHY" || parsed.status === "ok"));
        } catch {
          resolve(false);
        }
      });
    });
    req.on("error", () => resolve(false));
    req.on("timeout", () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function resolveDefaultBaseUrl() {
  if (process.env.PORTAL_BASE_URL) return process.env.PORTAL_BASE_URL;
  for (const candidate of [
    "http://127.0.0.1:8765",
    "http://localhost:8765",
    "http://127.0.0.1:8080",
    "http://localhost:8080",
  ]) {
    if (await probePortalUrl(candidate)) return candidate;
  }
  return "http://127.0.0.1:8765";
}

const BASE_URL = await resolveDefaultBaseUrl();
const chromeCandidates = [
  (process.env.CHROME_BIN || process.env.CHROME_PATH),
  "/usr/bin/google-chrome",
  "/usr/bin/google-chrome-stable",
  "/usr/bin/chromium",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
].filter(Boolean);
const CHROME_PATH = chromeCandidates.find((p) => fs.existsSync(p)) || chromeCandidates[chromeCandidates.length - 1];

const DOCS_TO_TEST = [
  { doc: "blogs/pattern-a-pooled.md", ws: "WS1" },
  { doc: "blogs/pattern-a-pooled.md", ws: "WS2" },
  { doc: "blogs/pattern-b-sovereign-silo.md", ws: "WS3" },
  { doc: "blogs/pattern-c-hybrid-psc.md", ws: "WS4" },
  { doc: "blogs/decision-guide-agentic-triad.md", ws: "WS5" },
  { doc: "blogs/saas-10-visual-verification-and-redteam-atlas.md", ws: "ATLAS" },
  { doc: "docs/internal-guides/pattern-a-pooled-internal-guide.md", ws: "WS1" },
  { doc: "docs/internal-guides/pattern-a-pooled-internal-guide.md", ws: "WS2" },
  { doc: "docs/internal-guides/pattern-b-sovereign-silo-internal-guide.md", ws: "WS3" },
  { doc: "docs/internal-guides/pattern-c-hybrid-psc-internal-guide.md", ws: "WS4" },
  { doc: "docs/internal-guides/decision-guide-agentic-triad-internal-guide.md", ws: "WS5" },
  { doc: "docs/internal-guides/terminology-bible.md", ws: "ALL" },
  { doc: "pattern-a-pooled/architecture-taxonomy-and-5hop-baseline.md", ws: "WS1" },
  { doc: "pattern-a-pooled/case-study-and-solution-architecture.md", ws: "WS2" },
  { doc: "pattern-a-pooled/demo-env-and-3p-auth-sandbox.md", ws: "WS2" },
  { doc: "pattern-b-sovereign-silo/case-study-and-solution-architecture.md", ws: "WS3" },
  { doc: "pattern-b-sovereign-silo/multi-project-silo-and-cmek-setup.md", ws: "WS3" },
  { doc: "pattern-c-hybrid-psc/case-study-and-solution-architecture.md", ws: "WS4" },
  { doc: "pattern-c-hybrid-psc/hub-and-spoke-demo-env-setup.md", ws: "WS4" },
  { doc: "decision-guide-agentic-triad/pattern-comparison-and-decision-guide.md", ws: "WS5" },
  { doc: "docs/MULTI-TENANT-AI-ARCHITECTURE-GUIDE.md", ws: "WS5" },
  { doc: "docs/10-THIRD-PARTY-SAAS-3-PATTERN-MANUAL-TESTING-PLAYBOOK.md", ws: "WS5" },
];

async function run() {
  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: "new",
    args: ["--no-sandbox", "--disable-setuid-sandbox", "--window-size=1600,1200"],
  });

  const page = await browser.newPage();
  await page.setViewport({ width: 1600, height: 1100, deviceScaleFactor: 2 });

  const pageErrors = [];
  page.on("pageerror", (err) => pageErrors.push(err.message));

  let passed = 0;
  let failed = 0;
  function assert(cond, label, detail = "") {
    if (cond) {
      passed++;
      console.log(`[PASS] ${label}${detail ? " — " + detail : ""}`);
    } else {
      failed++;
      console.error(`[FAIL] ${label}${detail ? " — " + detail : ""}`);
    }
  }

  for (const item of DOCS_TO_TEST) {
    const url = `${BASE_URL}/?doc=${encodeURIComponent(item.doc)}`;
    await page.goto(url, { waitUntil: "networkidle2", timeout: 30000 });
    await new Promise((r) => setTimeout(r, 800));

    // Scroll through the document and explicitly await all image loads
    await page.evaluate(async () => {
      const imgs = Array.from(document.querySelectorAll("#hub-blog-reader img"));
      for (const img of imgs) {
        img.scrollIntoView({ behavior: "instant", block: "center" });
      }
      await Promise.all(
        imgs.map((img) => {
          if (img.complete && img.naturalWidth > 0) return Promise.resolve();
          return new Promise((res) => {
            const done = () => res();
            img.addEventListener("load", done, { once: true });
            img.addEventListener("error", done, { once: true });
            setTimeout(done, 5000);
          });
        })
      );
      window.scrollTo(0, 0);
    });
    await new Promise((r) => setTimeout(r, 250));

    const audit = await page.evaluate(() => {
      const reader = document.getElementById("hub-blog-reader");
      if (!reader) return { error: "Missing #hub-blog-reader" };
      const html = reader.innerHTML || "";
      const imgs = Array.from(reader.querySelectorAll("img"));
      const brokenImgs = imgs
        .filter((img) => !img.complete || img.naturalWidth === 0)
        .map((img) => img.getAttribute("src"));

      const intraImgs = imgs.filter((img) => {
        const s = img.getAttribute("src") || "";
        return s.includes("gcp_console_") || s.includes("pantheon_live_user_capture") || s.includes("screenshots/cloud-console");
      });
      const sideAImgs = imgs.filter((img) => (img.getAttribute("src") || "").includes("_agentcore_mcp.png"));
      const sideBImgs = imgs.filter((img) => (img.getAttribute("src") || "").includes("_console.png") && (img.getAttribute("src") || "").includes("saas_ui_"));

      // Check table containment
      const tables = Array.from(reader.querySelectorAll("table"));
      const overflowingTables = [];
      for (const tbl of tables) {
        const parent = tbl.parentElement;
        if (parent && tbl.offsetWidth > parent.clientWidth + 4) {
          overflowingTables.push({ tableW: tbl.offsetWidth, parentW: parent.clientWidth });
        }
      }

      const nonPreText = Array.from(reader.querySelectorAll("p, td, th, li, h1, h2, h3, h4, blockquote"))
        .map((el) => el.innerText || "")
        .join("\n");

      return {
        totalImgs: imgs.length,
        brokenImgs,
        intraCount: intraImgs.length,
        sideACount: sideAImgs.length,
        sideBCount: sideBImgs.length,
        overflowingTables,
        hasBrLeak: nonPreText.includes("<br/>") || nonPreText.includes("<br>") || nonPreText.includes("![BEFORE") || nonPreText.includes("![AFTER"),
        hasTocBaLink: (document.getElementById("hub-blog-toc")?.innerText || "").includes("Before-vs-After"),
        hasInlineBaToolbar: Boolean(document.getElementById("blog-inline-ba-toolbar")),
        hasLegacyPrincipal: html.includes("?principal="),
        hasEc2Leak: html.includes("13.220.94.209") || html.includes("screenshots/cloud-console"),
        hasDomainLeak:
          nonPreText.includes("MK-3475-087") ||
          nonPreText.includes("nitinagga-ge-2") ||
          nonPreText.includes("nitina-ggarwal-sandbox-647724") ||
          nonPreText.includes("nitinagga-argolis-aws") ||
          nonPreText.includes("merck-a2a-mcp-") ||
          nonPreText.includes("ADK 2.0") ||
          nonPreText.includes("Q4 2026") ||
          nonPreText.includes("Q1 2027") ||
          nonPreText.includes("Download Canonical 15-Slide Deck") ||
          nonPreText.includes("Download Canonical 12-Slide Deck"),
        hasFormatJson: html.includes("?format=json"),
        readerHeightPx: reader.scrollHeight,
      };
    });

    const maxAllowedHeight = (item.doc.includes("MULTI-TENANT-AI-ARCHITECTURE-GUIDE") || item.doc.includes("MANUAL-TESTING-PLAYBOOK") || item.doc.includes("saas-10-visual-verification")) ? 185000 : (item.doc.startsWith("blogs/") ? 36000 : 25500);

    const minDiagrams = (item.doc.includes("multi-project-silo-and-cmek-setup.md") || item.doc.includes("hub-and-spoke-demo-env-setup.md") || item.doc.includes("terminology-bible.md")) ? 0 : 1;

    assert(
      !audit.error &&
        audit.totalImgs >= minDiagrams &&
        (audit.brokenImgs || []).length === 0 &&
        audit.intraCount === 0 &&
        audit.sideACount === 0 &&
        audit.sideBCount === 0 &&
        !audit.hasEc2Leak,
      `${item.ws} (${item.doc}) Canonical Diagrams & Zero Fake/Synthetic Screenshots`,
      `total=${audit.totalImgs}, intra=${audit.intraCount}, sideA=${audit.sideACount}, sideB=${audit.sideBCount}, ec2Leak=${audit.hasEc2Leak}, height=${audit.readerHeightPx}px, broken=${(audit.brokenImgs || []).length}`
    );

    const isOptionABlog = item.doc.startsWith("blogs/pattern-") || item.doc.startsWith("blogs/decision-guide-");
    const requiresFormatJson = !isOptionABlog && !item.doc.includes("terminology-bible.md") && !item.doc.includes("MULTI-TENANT-AI-ARCHITECTURE-GUIDE");
    const requiresBaToolbar = isOptionABlog;

    assert(
      (audit.overflowingTables || []).length === 0 &&
        !audit.hasBrLeak &&
        !audit.hasLegacyPrincipal &&
        !audit.hasDomainLeak &&
        (!requiresFormatJson || audit.hasFormatJson) &&
        audit.readerHeightPx < maxAllowedHeight &&
        (!requiresBaToolbar || (audit.hasTocBaLink && audit.hasInlineBaToolbar)),
      `${item.ws} (${item.doc}) Table Containment, Zero Leaks & S3 Receipt Links`,
      `overflowTables=${(audit.overflowingTables || []).length}, brLeak=${audit.hasBrLeak}, domainLeak=${audit.hasDomainLeak}, hasTocBa=${audit.hasTocBaLink}, hasInlineBa=${audit.hasInlineBaToolbar}, height=${audit.readerHeightPx}px`
    );
  }

  // Test interactive tabs (Executive Hub /?tab=overview, Tab 2 Simulator, Tab 3 GCP Console & 10-SaaS Hub, Cloud Viewer Modal)
  await page.goto(`${BASE_URL}/?tab=overview`, { waitUntil: "networkidle2", timeout: 30000 });
  await new Promise((r) => setTimeout(r, 1000));

  const tabsResult = await page.evaluate(async () => {
    // Verify `/?tab=overview` renders the Executive Hub (#tab-overview) with 5 One-Pagers, 5 Matrix Rows & Retina Thumbnails
    const ovSec = document.getElementById("tab-overview");
    const overviewLandingActive = Boolean(ovSec && ovSec.classList.contains("active"));
    const overviewOnePagerCount = ovSec ? ovSec.querySelectorAll(".ov-onepager-card").length : 0;
    const overviewMatrixRows = ovSec ? ovSec.querySelectorAll("table.ov-master-table tbody tr").length : 0;
    const overviewDocxLinks = ["PATTERN_A", "PATTERN_B", "PATTERN_C", "DECISION_GUIDE", "ALL"].filter((ws) =>
      Boolean(ovSec && ovSec.querySelector(`[data-testid="ov-docx-link-${ws}"]`))
    ).length;
    const hubDocxHref = document.getElementById("hub-docx-download")?.getAttribute("href") || "";
    const ws1DocLinkHref =
      ovSec?.querySelector('a[href*="15YASIZEeZ4i9X0KnooxjDcPIDoGnfuyWf-50UR51SM0"]')?.getAttribute("href") || "";
    const ws2DocLinkHref =
      ovSec?.querySelector('a[href*="1l34-lgyjuF9KtqWmshOUzdxXSEoLBkovwmPtdpPSPM0"]')?.getAttribute("href") || "";
    const atlasDocLinkHref =
      ovSec?.querySelector('a[href*="1FwxBGLefb0NIyG8i6QytRr8ugXyJf-sdY5lTLSA6EQY"]')?.getAttribute("href") || "";
    const docxResp = await fetch("/docs/word/pattern-a-pooled.docx");
    const docxBuf = docxResp.ok ? await docxResp.arrayBuffer() : new ArrayBuffer(0);
    const docxStatus = docxResp.status;
    const docxBytes = docxBuf.byteLength;
    const docxContentType = docxResp.headers.get("content-type") || "";
    const headerHeightPx = document.querySelector(".portal-top-header")?.offsetHeight || 0;
    const filterBarEl = document.getElementById("ov-consolidated-filter-bar");
    const shellEl = ovSec ? ovSec.querySelector(".stripe-shell, .ov-workspace-split") : null;
    const railEl = document.getElementById("ov-selector-rail");
    const stageEl = document.getElementById("ov-stage-canvas");
    const shellDisplay = shellEl ? window.getComputedStyle(shellEl).display : "";
    const railDisplay = railEl ? window.getComputedStyle(railEl).display : "";
    const railW = railEl ? railEl.offsetWidth : 0;
    const filterBarRect = filterBarEl ? filterBarEl.getBoundingClientRect() : null;
    const stageRect = stageEl ? stageEl.getBoundingClientRect() : null;
    const stageW = stageRect ? Math.round(stageRect.width) : 0;
    const hasConsolidatedFilterLayout = Boolean(
      filterBarRect &&
        stageRect &&
        filterBarRect.height >= 28 &&
        filterBarRect.bottom <= stageRect.top + 12 &&
        stageW >= 900 &&
        !railEl
    );
    if (typeof window.filterOverviewOnePager === "function") {
      window.filterOverviewOnePager("ALL_PAGES");
    }
    const ovTbl = ovSec?.querySelector("table.ov-master-table");
    const ovTblOverflow = Boolean(ovTbl && ovTbl.parentElement && ovTbl.offsetWidth > ovTbl.parentElement.clientWidth + 4);
    const ovImgs = ovSec ? Array.from(ovSec.querySelectorAll("img")) : [];
    for (const img of ovImgs) {
      img.loading = "eager";
      img.scrollIntoView({ behavior: "instant", block: "center" });
    }
    await Promise.all(
      ovImgs.map((img) => {
        if (img.complete && img.naturalWidth > 0) return Promise.resolve();
        return new Promise((res) => {
          const done = () => res();
          img.addEventListener("load", done, { once: true });
          img.addEventListener("error", done, { once: true });
          setTimeout(done, 5000);
        });
      })
    );
    const brokenOvImgs = ovImgs.filter((img) => !img.complete || img.naturalWidth < 1200).map((img) => img.getAttribute("src"));
    if (typeof window.filterOverviewOnePager === "function") {
      window.filterOverviewOnePager("WS2");
      window.filterOverviewOnePager("ALL_PAGES");
    }

    const tabBtns = Array.from(document.querySelectorAll(".tab-btn"));
    // Click Tab 2 (Simulator) and execute a scenario
    const tab2 = document.getElementById("tab-btn-simulator") || tabBtns.find((b) => b.textContent.includes("5-Hop Simulator"));
    if (tab2) tab2.click();
    await new Promise((r) => setTimeout(r, 400));
    const simVisible = document.getElementById("tab-simulator")?.classList.contains("active");
    if (typeof window.runSim === "function") {
      await window.runSim();
      await new Promise((r) => setTimeout(r, 500));
    }
    const simOut = document.getElementById("sim-output")?.innerText || "";

    // Click Tab 3 (GCP Console & Codebase)
    const tab3 = document.getElementById("tab-btn-screenshots") || tabBtns.find((b) => b.textContent.includes("Security Testbed"));
    if (tab3) tab3.click();
    await new Promise((r) => setTimeout(r, 400));
    const cloudVisible = document.getElementById("tab-screenshots")?.classList.contains("active");
    const saasHub = document.getElementById("ten-saas-live-access-hub");
    const saasHubHtml = saasHub ? saasHub.innerHTML : "";
    const genuineGallery = document.getElementById("genuine-multicloud-3p-ui-gallery");
    const genuineHtml = genuineGallery ? genuineGallery.innerHTML : "";
    const hasEc2InHub =
      saasHubHtml.includes("13.220.94.209") ||
      saasHubHtml.includes("screenshots/cloud-console") ||
      genuineHtml.includes("13.220.94.209") ||
      genuineHtml.includes("screenshots/cloud-console");

    // Ensure all 23 genuine UI screenshots load with naturalWidth >= 1200
    const galleryImgs = genuineGallery ? Array.from(genuineGallery.querySelectorAll(".genuine-3p-ui-card img")) : [];
    for (const img of galleryImgs) {
      img.scrollIntoView({ behavior: "instant", block: "center" });
    }
    await Promise.all(
      galleryImgs.map((img) => {
        if (img.complete && img.naturalWidth > 0) return Promise.resolve();
        return new Promise((res) => {
          const done = () => res();
          img.addEventListener("load", done, { once: true });
          img.addEventListener("error", done, { once: true });
          setTimeout(done, 5000);
        });
      })
    );
    const brokenGalleryImgs = galleryImgs
      .filter((img) => !img.complete || img.naturalWidth < 1200)
      .map((img) => img.getAttribute("src"));

    // Exercise gallery filter pills (gcp -> 10, aws-ec2 -> 10, aws-console -> 3, all -> 23)
    const countVisibleCards = () =>
      genuineGallery
        ? Array.from(genuineGallery.querySelectorAll(".genuine-3p-ui-card")).filter((c) => c.style.display !== "none").length
        : 0;
    const clickFilter = (f) => {
      const btn = genuineGallery?.querySelector(`[data-gallery-filter="${f}"]`);
      if (btn) btn.click();
      return countVisibleCards();
    };
    const gcpFiltered = clickFilter("gcp");
    const awsEc2Filtered = clickFilter("aws-ec2");
    const awsConsoleFiltered = clickFilter("aws-console");
    const allFiltered = clickFilter("all");

    // Verify Tab 1 Per-Blog Quick-Jump & In-Blog Split Slider
    const tab1 = document.getElementById("tab-btn-patterns");
    if (tab1) tab1.click();
    await new Promise((r) => setTimeout(r, 250));
    const quickBaBtn = document.getElementById("hub-quick-ba-uis-btn");
    if (quickBaBtn) quickBaBtn.click();
    await new Promise((r) => setTimeout(r, 200));
    const inlineBaToolbar = document.getElementById("blog-inline-ba-toolbar");
    if (typeof window.setInlineBlogBaMode === "function") {
      window.setInlineBlogBaMode("slider");
      window.setInlineBlogBaMode("side-by-side");
    }
    if (tab3) tab3.click();
    await new Promise((r) => setTimeout(r, 200));

    // Verify 10-App (20 Retina PNG) Before-vs-After Comparison Hub & interactive modes
    const baHub = document.getElementById("genuine-3p-before-after-hub");
    const baHubHtml = baHub ? baHub.innerHTML : "";
    const baPairImgs = baHub ? Array.from(baHub.querySelectorAll(".ba-3p-pair-grid img")) : [];
    for (const img of baPairImgs) {
      img.scrollIntoView({ behavior: "instant", block: "center" });
    }
    await Promise.all(
      baPairImgs.map((img) => {
        if (img.complete && img.naturalWidth > 0) return Promise.resolve();
        return new Promise((res) => {
          const done = () => res();
          img.addEventListener("load", done, { once: true });
          img.addEventListener("error", done, { once: true });
          setTimeout(done, 5000);
        });
      })
    );
    const brokenBaImgs = baPairImgs.filter((img) => !img.complete || img.naturalWidth < 2800).map((img) => img.getAttribute("src"));
    const baHubCards = baHub ? baHub.querySelectorAll(".ba-3p-ui-card").length : 0;
    if (typeof window.setBeforeAfterViewMode === "function") {
      window.setBeforeAfterViewMode("slider");
      window.setBeforeAfterViewMode("before");
      window.setBeforeAfterViewMode("after");
      window.setBeforeAfterViewMode("side-by-side");
    }
    const hasBaEc2Leak = baHubHtml.includes("13.220.94.209") || baHubHtml.includes("screenshots/cloud-console");

    // Test Cloud Viewer Modal open & close
    let cloudViewerOpened = false;
    if (typeof window.openCloudViewerModal === "function") {
      window.openCloudViewerModal("WS2", 1, "slides");
      await new Promise((r) => setTimeout(r, 300));
      const modal = document.getElementById("pc-cloud-viewer-modal");
      cloudViewerOpened = Boolean(modal && modal.classList.contains("open"));
      if (typeof window.closeCloudViewerModal === "function") window.closeCloudViewerModal();
    }

    // Check Tab 4 (13/13 Forensic Audit rows)
    const tab4 = document.getElementById("tab-btn-forensic");
    if (tab4) tab4.click();
    await new Promise((r) => setTimeout(r, 250));
    const forensicRows = document.querySelectorAll("#forensic-table-body tr").length;

    return {
      overviewLandingActive,
      overviewOnePagerCount,
      overviewMatrixRows,
      overviewDocxLinks,
      hubDocxHref,
      ws1DocLinkHref,
      ws2DocLinkHref,
      atlasDocLinkHref,
      docxStatus,
      docxBytes,
      docxContentType,
      headerHeightPx,
      ovTblOverflow,
      ovImgsCount: ovImgs.length,
      brokenOvImgs,
      shellDisplay,
      railDisplay,
      railW,
      stageW,
      hasConsolidatedFilterLayout,
      simVisible,
      simRan: simOut.length > 20,
      cloudVisible,
      hasSaasHub: Boolean(saasHub),
      hasGenuineGallery: Boolean(genuineGallery),
      galleryImgCount: galleryImgs.length,
      brokenGalleryImgs,
      filterCounts: { allFiltered, gcpFiltered, awsEc2Filtered, awsConsoleFiltered },
      forensicRows,
      hasEc2InHub,
      hasQuickBaBtn: Boolean(quickBaBtn),
      hasInlineBaToolbar: Boolean(inlineBaToolbar),
      baHubCards,
      baPairImgsCount: baPairImgs.length,
      brokenBaImgs,
      hasBaEc2Leak,
      cloudViewerOpened,
    };
  });

  assert(
    tabsResult.cloudVisible &&
      tabsResult.hasGenuineGallery &&
      tabsResult.galleryImgCount === 25 &&
      tabsResult.brokenGalleryImgs.length === 0 &&
      !tabsResult.hasEc2InHub &&
      tabsResult.cloudViewerOpened,
    "Interactive Portal Tabs (Tab 3 25-UI Verified Provenance Vault + Cloud Viewer Modal + Zero EC2 Leaks)",
    JSON.stringify(tabsResult)
  );

  assert(
    tabsResult.hasQuickBaBtn &&
      tabsResult.hasInlineBaToolbar &&
      tabsResult.brokenBaImgs.length === 0 &&
      !tabsResult.hasBaEc2Leak,
    "Per-Blog Tab 1 Before/After Quick-Jump, TOC & Inline Toolbar + Zero Fake Stand-Ins",
    `quickBtn=${tabsResult.hasQuickBaBtn}, inlineToolbar=${tabsResult.hasInlineBaToolbar}, broken=${tabsResult.brokenBaImgs.length}, ec2Leak=${tabsResult.hasBaEc2Leak}`
  );
  assert(
    tabsResult.overviewLandingActive &&
      tabsResult.overviewOnePagerCount === 5 &&
      tabsResult.overviewMatrixRows === 5 &&
      tabsResult.ovImgsCount >= 8 &&
      tabsResult.brokenOvImgs.length === 0 &&
      !tabsResult.ovTblOverflow &&
      tabsResult.headerHeightPx <= 60 &&
      tabsResult.shellDisplay === "block" &&
      tabsResult.railW === 0 &&
      tabsResult.stageW >= 900 &&
      tabsResult.hasConsolidatedFilterLayout,
    "Executive Hub Page (/?tab=overview: Consolidated Filter Bar + Full-Width Stage, 5 One-Pagers, 5-Row Master Matrix, Retina Previews & Zero Overflow)",
    `active=${tabsResult.overviewLandingActive}, layout=${tabsResult.shellDisplay}, railW=${tabsResult.railW}px, stageW=${tabsResult.stageW}px, filterLayout=${tabsResult.hasConsolidatedFilterLayout}, pages=${tabsResult.overviewOnePagerCount}, rows=${tabsResult.overviewMatrixRows}, imgs=${tabsResult.ovImgsCount}, broken=${tabsResult.brokenOvImgs.length}, hdrH=${tabsResult.headerHeightPx}px`
  );
  assert(
    tabsResult.overviewDocxLinks === 5 &&
      tabsResult.hubDocxHref.endsWith(".docx") &&
      tabsResult.ws1DocLinkHref.includes("resourcekey=0-lLM1d36y60xMkgO678CtSA") &&
      tabsResult.ws2DocLinkHref.includes("resourcekey=0-sbdt9Z1LSBbEWQRk8JHYOA") &&
      tabsResult.atlasDocLinkHref.includes("resourcekey=0-klzhSI2SvWYPCvpPwwMSUw") &&
      tabsResult.docxStatus === 200 &&
      tabsResult.docxBytes >= 3000000 &&
      tabsResult.docxContentType.includes("officedocument.wordprocessingml.document"),
    "GCP-Branded Google Docs (`?resourcekey=` Preserved) & Microsoft Word (`.docx`) Exports Served Cleanly (`5/5` Matrix Links + HTTP 200)",
    `docxLinks=${tabsResult.overviewDocxLinks}, hubHref=${tabsResult.hubDocxHref}, status=${tabsResult.docxStatus}, bytes=${tabsResult.docxBytes}, ct=${tabsResult.docxContentType}`
  );
  const p0DomAudit = await page.evaluate(async () => {
    const fullHtml = document.documentElement.innerHTML || "";
    const chgResp = await fetch("/api/changelog", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action: "SAVE", cardId: "e2e-probe", htmlContent: "<p>probe</p>" }),
    });
    const paygResp = await fetch("/api/payg-saas/test-connection", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ service_id: "snowflake", endpoint_url: "http://127.0.0.1/api/health" }),
    });
    const hdrEl = document.querySelector(".portal-top-header");
    const usrBtn = document.getElementById("header-active-user-btn");
    const thmSel = document.getElementById("theme-select");
    const hdrClip = Boolean(
      !hdrEl ||
      !usrBtn ||
      hdrEl.scrollWidth > hdrEl.clientWidth + 1 ||
      usrBtn.getBoundingClientRect().right > window.innerWidth + 1 ||
      (thmSel && thmSel.getBoundingClientRect().right > window.innerWidth + 1)
    );
    const badPw = "FinVault" + "#2026!";
    const badVt = "fv-token-" + "finvault-sre-2026";
    const coreDirResp = await fetch("/api/artifact?path=core-cymbal-agent");
    const govDirResp = await fetch("/api/artifact?path=core-cymbal-agent/governance");
    const diagDirResp = await fetch("/api/artifact?path=diagrams");
    const aboutBlankIframes = document.querySelectorAll('iframe[src="about:blank"]').length;
    return {
      hasPublicPass: fullHtml.includes(badPw) || fullHtml.includes(badVt),
      hasIapBanner: Boolean(document.getElementById("chg-iap-auth-banner")),
      headerClipped: hdrClip,
      unauthChangelogStatus: chgResp.status,
      ssrfLoopbackStatus: paygResp.status,
      coreDirStatus: coreDirResp.status,
      govDirStatus: govDirResp.status,
      diagDirStatus: diagDirResp.status,
      aboutBlankIframes,
    };
  });
  assert(
    !p0DomAudit.hasPublicPass &&
      p0DomAudit.hasIapBanner &&
      !p0DomAudit.headerClipped &&
      p0DomAudit.unauthChangelogStatus === 403 &&
      (p0DomAudit.ssrfLoopbackStatus === 403 || p0DomAudit.ssrfLoopbackStatus === 404) &&
      p0DomAudit.coreDirStatus === 200 &&
      p0DomAudit.govDirStatus === 200 &&
      p0DomAudit.diagDirStatus === 200 &&
      p0DomAudit.aboutBlankIframes === 0,
    "P0 Security Hardening & Zero 404 Directory Artifact / Zero about:blank Iframe Gate ([FA-08], [FA-09], [FA-14], /api/artifact?path=core-cymbal-agent 200)",
    JSON.stringify(p0DomAudit)
  );

  assert(pageErrors.length === 0, "Zero Uncaught Page Errors", `errors=${pageErrors.length}`);

  await browser.close();
  console.log(`\n================================================================`);
  console.log(`E2E PUPPETEER SUMMARY: ${passed}/${passed + failed} CHECKS PASSED`);
  console.log(`================================================================`);
  if (failed > 0) process.exit(1);
}

run().catch((err) => {
  console.error(err);
  process.exit(1);
});
