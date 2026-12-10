#!/usr/bin/env node
/**
 * Gate 6b — Headless Puppeteer E2E Playback Verification for Blog Meet Recordings.
 *
 * Spawns local server.py on an ephemeral loopback port, loads each specified blog
 * page (/?tab=patterns&ws=WSN) AND dedicated screenshots page (/blogs/wsN/screenshots),
 * and fails closed unless:
 *  1. #blog-meet-recording-card mounts cleanly with truthful composite disclosure.
 *  2. <video> loads (readyState >= 1, 1920x1080) and chapter-click seek triggers HTTP 206 Partial Content.
 *  3. Opt-in <track kind="captions"> is present (NOT default) and serves HTTP 200 text/vtt.
 *  4. Fullscreen button, Download MP4 link, and all chapter thumbnail PNGs load (naturalWidth > 0).
 *  5. Strict 0 calls to window.speechSynthesis.speak, SpeechSynthesisUtterance, or /api/narrate.
 */

import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, "..");

const require = createRequire(import.meta.url);
let puppeteer;
try {
  puppeteer = require(path.join(REPO_ROOT, "node_modules/puppeteer-core"));
} catch {
  puppeteer = require("puppeteer-core");
}

const CANONICAL_SLUGS = [
  "pattern-a-pooled",
  "pattern-b-sovereign-silo",
  "pattern-c-hybrid-psc",
  "decision-guide-agentic-triad",
];

const SLUG_TO_WS = {
  "pattern-a-pooled": "PATTERN_A",
  "pattern-b-sovereign-silo": "PATTERN_B",
  "pattern-c-hybrid-psc": "PATTERN_C",
  "decision-guide-agentic-triad": "DECISION_GUIDE",
};

function parseArgs(argv) {
  const out = { slugs: [], port: 18940 + Math.floor(Math.random() * 400), baseUrl: "" };
  for (let i = 2; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--slugs" && argv[i + 1]) {
      out.slugs = argv[++i].split(",").map(s => s.trim().toLowerCase()).filter(Boolean);
    } else if (a === "--all") {
      out.slugs = [...CANONICAL_SLUGS];
    } else if (a === "--port" && argv[i + 1]) {
      out.port = Number(argv[++i]);
    } else if (a === "--base-url" && argv[i + 1]) {
      out.baseUrl = argv[++i].replace(/\/+$/, "");
    }
  }
  if (out.slugs.length === 0) {
    const recRoot = path.join(REPO_ROOT, "recordings");
    if (fs.existsSync(recRoot)) {
      for (const s of CANONICAL_SLUGS) {
        if (
          fs.existsSync(path.join(recRoot, s, "meet_recording_manifest.json")) ||
          fs.existsSync(path.join(recRoot, s, "slide_deck_delivery_manifest.json"))
        ) {
          out.slugs.push(s);
        }
      }
    }
  }
  return out;
}

async function waitForHealth(baseUrl, timeoutMs = 15000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const r = await fetch(`${baseUrl}/api/health`, { signal: AbortSignal.timeout(1500) });
      if (r.ok) return;
    } catch {}
    await new Promise(r => setTimeout(r, 250));
  }
  throw new Error(`Timed out waiting for ${baseUrl}/api/health`);
}

async function verifySlugOnUrl(browser, baseUrl, slug, urlPath, label) {
  const page = await browser.newPage();
  const ttsCalls = [];
  const narrateCalls = [];
  const mp4Statuses = [];
  const vttStatuses = [];
  const pageErrors = [];

  await page.evaluateOnNewDocument(() => {
    window.__ttsAuditCalls = [];
    if (window.speechSynthesis && typeof window.speechSynthesis.speak === "function") {
      const origSpeak = window.speechSynthesis.speak.bind(window.speechSynthesis);
      window.speechSynthesis.speak = function (...args) {
        window.__ttsAuditCalls.push("speechSynthesis.speak");
        return origSpeak(...args);
      };
    }
    if (typeof window.SpeechSynthesisUtterance === "function") {
      const OrigUtt = window.SpeechSynthesisUtterance;
      window.SpeechSynthesisUtterance = function (...args) {
        window.__ttsAuditCalls.push("SpeechSynthesisUtterance");
        return new OrigUtt(...args);
      };
    }
  });

  page.on("pageerror", err => pageErrors.push(String(err.message || err)));
  page.on("response", resp => {
    const u = resp.url();
    if (u.includes("/api/narrate")) narrateCalls.push({ url: u, status: resp.status() });
    if (u.includes(`/recordings/${slug}/meet_live_execution_recording.mp4`)) {
      mp4Statuses.push({
        status: resp.status(),
        contentRange: resp.headers()["content-range"] || "",
        acceptRanges: resp.headers()["accept-ranges"] || ""
      });
    }
    if (u.includes(`/recordings/${slug}/captions.vtt`)) {
      vttStatuses.push({
        status: resp.status(),
        contentType: resp.headers()["content-type"] || ""
      });
    }
  });

  try {
    await page.setViewport({ width: 1440, height: 900 });
    await page.goto(`${baseUrl}${urlPath}`, { waitUntil: "networkidle2", timeout: 30000 });
    await page.waitForSelector("#blog-meet-recording-card", { timeout: 15000 });

    const verifyCurrentTrack = async () => {
      return page.evaluate(async () => {
        const card = document.querySelector("#blog-meet-recording-card");
        const activeTrack = card.getAttribute("data-active-track") || "live";
        const video = card.querySelector("video[data-testid='blog-meet-video-player']");
        const srcEl = video.querySelector("source");
        const videoSrc = srcEl?.getAttribute("src") || "";
        const track = video.querySelector("track[kind='captions']");
        const fsBtn = card.querySelector("[data-testid='blog-meet-fullscreen-btn']");
        const dlLink = card.querySelector("[data-testid='blog-meet-download-link']");
        const disclosure = card.querySelector("[data-testid='blog-meet-composite-disclosure']");
        const chBtns = Array.from(card.querySelectorAll("[data-testid^='blog-meet-chapter-btn-']"));

        if (video.readyState < 1) {
          await new Promise((resolve, reject) => {
            const t = setTimeout(() => reject(new Error("video loadedmetadata timeout")), 12000);
            video.addEventListener("loadedmetadata", () => { clearTimeout(t); resolve(); }, { once: true });
            video.addEventListener("error", () => { clearTimeout(t); reject(new Error("video error event")); }, { once: true });
            video.load();
          });
        }

        const targetBtn = chBtns[chBtns.length - 1] || chBtns[0];
        const expectedSeek = Number(targetBtn?.getAttribute("data-start-sec") || "0");
        if (targetBtn) targetBtn.click();
        await new Promise(r => setTimeout(r, 600));

        const vttResp = await fetch(track.getAttribute("src"));
        const vttText = await vttResp.text();
        const rangeResp = await fetch(videoSrc, { headers: { Range: "bytes=0-1023" } });

        const thumbs = Array.from(card.querySelectorAll("img.blog-meet-ch-thumb"));
        await Promise.all(
          thumbs.map(img =>
            img.complete
              ? Promise.resolve()
              : new Promise(resolve => {
                  img.addEventListener("load", resolve, { once: true });
                  img.addEventListener("error", resolve, { once: true });
                  setTimeout(resolve, 4000);
                })
          )
        );

        const slidesTabEnabled = !document.querySelector("#btnVideoSlideDeck")?.disabled;
        const liveTabEnabled = !document.querySelector("#btnVideoLiveDemo")?.disabled;

        return {
          slugAttr: card.getAttribute("data-blog-slug"),
          activeTrack,
          slidesTabEnabled,
          liveTabEnabled,
          videoWidth: video.videoWidth,
          videoHeight: video.videoHeight,
          readyState: video.readyState,
          duration: video.duration,
          currentTime: video.currentTime,
          expectedSeek,
          hasTrack: Boolean(track),
          trackDefault: Boolean(track?.default || track?.hasAttribute("default")),
          vttStatus: vttResp.status,
          vttContentType: vttResp.headers.get("content-type") || "",
          vttStartsWebvtt: vttText.startsWith("WEBVTT"),
          rangeStatus: rangeResp.status,
          rangeHeader: rangeResp.headers.get("content-range") || "",
          hasFsBtn: Boolean(fsBtn),
          hasDlLink: Boolean(dlLink),
          disclosureText: disclosure?.textContent || "",
          chapterCount: chBtns.length,
          thumbsLoaded: thumbs.filter(i => i.naturalWidth > 0).length,
          thumbsTotal: thumbs.length,
          ttsAuditCalls: window.__ttsAuditCalls || []
        };
      });
    };

    const checkedTracks = [];
    const firstState = await verifyCurrentTrack();
    checkedTracks.push(firstState);

    // If BOTH Video 1 (Slides) & Video 2 (Live Demo) are enabled, click the alternate tab and verify track switching!
    if (firstState.slidesTabEnabled && firstState.liveTabEnabled) {
      const altBtn = firstState.activeTrack === "live" ? "#btnVideoSlideDeck" : "#btnVideoLiveDemo";
      await page.click(altBtn);
      await new Promise(r => setTimeout(r, 400));
      const secondState = await verifyCurrentTrack();
      if (secondState.activeTrack === firstState.activeTrack) {
        throw new Error(`[${slug} ${label}] Track toggle failed to switch from ${firstState.activeTrack}`);
      }
      checkedTracks.push(secondState);
    }

    for (const state of checkedTracks) {
      ttsCalls.push(...(state.ttsAuditCalls || []));
      const errs = [];
      if (state.slugAttr !== slug) errs.push(`slug mismatch: ${state.slugAttr} !== ${slug}`);
      if (state.videoWidth !== 1920 || state.videoHeight !== 1080) {
        errs.push(`expected 1920x1080 video, got ${state.videoWidth}x${state.videoHeight}`);
      }
      if (state.readyState < 1 || !(state.duration > 5)) {
        errs.push(`video metadata not loaded: readyState=${state.readyState}, duration=${state.duration}`);
      }
      if (Math.abs(state.currentTime - state.expectedSeek) > 1.5) {
        errs.push(`chapter seek failed: currentTime=${state.currentTime}, expected=${state.expectedSeek}`);
      }
      if (!state.hasTrack) errs.push("missing <track kind='captions'>");
      if (state.trackDefault) errs.push("<track> must be opt-in (must NOT have default attribute)");
      if (state.vttStatus !== 200 || !state.vttContentType.includes("text/vtt") || !state.vttStartsWebvtt) {
        errs.push(`invalid VTT response: status=${state.vttStatus}, type=${state.vttContentType}`);
      }
      if (state.rangeStatus !== 206 || !state.rangeHeader.startsWith("bytes 0-1023/")) {
        errs.push(`Range 206 failed: status=${state.rangeStatus}, content-range=${state.rangeHeader}`);
      }
      if (!state.hasFsBtn || !state.hasDlLink) errs.push("missing fullscreen button or download MP4 link");
      if (!state.disclosureText.includes("Pure Omni 1.2")) errs.push("missing composite disclosure label");
      if (state.chapterCount < 1 || state.thumbsLoaded !== state.thumbsTotal) {
        errs.push(`thumbnails incomplete: ${state.thumbsLoaded}/${state.thumbsTotal}`);
      }
      if (ttsCalls.length > 0 || narrateCalls.length > 0) {
        errs.push(`TTS impersonation detected: tts=${JSON.stringify(ttsCalls)} narrate=${JSON.stringify(narrateCalls)}`);
      }
      if (pageErrors.length > 0) {
        errs.push(`page errors: ${pageErrors.join("; ")}`);
      }
      if (errs.length > 0) {
        throw new Error(`[${slug} ${label} track=${state.activeTrack}] Gate 6b FAIL:\n - ${errs.join("\n - ")}`);
      }
      console.log(
        `✅ [Gate 6b PASS] ${slug} (${label} · track=${state.activeTrack}): ${state.videoWidth}x${state.videoHeight}, dur=${state.duration.toFixed(1)}s, seek=${state.currentTime.toFixed(1)}s (HTTP 206), VTT=200 opt-in, thumbs=${state.thumbsLoaded}/${state.thumbsTotal}, ttsCalls=0`
      );
    }
  } finally {
    await page.close();
  }
}

async function main() {
  const { slugs, port, baseUrl: cliBaseUrl } = parseArgs(process.argv);
  if (slugs.length === 0) {
    console.error("No recorded blog slugs found under recordings/. Pass --slugs pattern-a-pooled or record first.");
    process.exit(1);
  }

  const baseUrl = cliBaseUrl || `http://127.0.0.1:${port}`;
  const srv = cliBaseUrl
    ? null
    : spawn("python3", ["-B", path.join(REPO_ROOT, "server.py"), "--port", String(port)], {
        cwd: REPO_ROOT,
        env: { ...process.env, GEAP_DISABLE_GCS_SYNC: "1", PORT: String(port) },
        stdio: ["ignore", "pipe", "pipe"]
      });

  let browser;
  try {
    await waitForHealth(baseUrl);
    browser = await puppeteer.launch({
      executablePath: "/usr/bin/google-chrome",
      headless: "new",
      args: ["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"]
    });

    for (const slug of slugs) {
      const wsKey = SLUG_TO_WS[slug] || slug.toUpperCase();
      await verifySlugOnUrl(browser, baseUrl, slug, `/?tab=patterns&ws=${wsKey}`, "Blog Reader Page");
      await verifySlugOnUrl(browser, baseUrl, slug, `/blogs/${slug}/screenshots`, "Dedicated Screenshots Page");
    }
    console.log(`🎉 Gate 6b E2E Playback Verification PASSED for: ${slugs.join(", ")}`);
  } finally {
    if (browser) await browser.close().catch(() => {});
    if (srv) srv.kill("SIGTERM");
  }
}

main().catch(err => {
  console.error(err.message || err);
  process.exit(1);
});
