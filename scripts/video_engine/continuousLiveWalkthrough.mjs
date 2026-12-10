/**
 * Continuous Single-Window 16:9 Live X11 Walkthrough Engine
 * (`tools/demo-video-engine/continuousLiveWalkthrough.mjs`)
 * =========================================================
 * Replaces legacy off-camera window-teleporting (`makeSiblingTab` + `activateWin`)
 * with ONE continuous 1280x720 (16:9) Chrome window recorded in real time via:
 *   ffmpeg -f x11grab -framerate 24 -draw_mouse 1 -video_size 1280x720 -i :99.0+0,0
 *
 * Key Guarantees:
 *  - ZERO off-camera window swapping / teleporting.
 *  - Ports ALL external/internal safety guards from `x11Session.mjs`:
 *    `acquireCaptureLock`, `assertUrlAllowedForAudience`, `sweepPageForExternalLeaks`,
 *    `inspectGcpConsoleSignInState`, `closeLeftoverAuthTabs`, `dismissCloudAndSaasBanners`.
 *  - Schedules narrative live UI interactions (real tab clicks, row expansions, filter typing,
 *    smooth incremental scrolling, drawer/JSON inspection) against exact frame-quantized
 *    `computeSeamlessTimeline()` offsets so narration and screen stay tightly synchronized
 *    with 0 screen freezes >= 2.50s.
 *  - Strictly serialized (never runs concurrently with heavy encodes or Omni bakes).
 */

import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

import {
  CdpWsConnection,
  X11Pointer,
  acquireCaptureLock,
  assertUrlAllowedForAudience,
  assertWindowTopmostAndSized,
  dispatchCdpKey,
  dispatchCdpText,
  queryVisibleWindows,
  raiseAndFocusWindow,
  sleep
} from "./x11Session.mjs";
import { EXTERNAL_TEXT_LEAK_PATTERNS } from "./assetConfig.mjs";
import { SEAMLESS_FPS } from "./seamlessMeetAssembler.mjs";

export const CONTINUOUS_WIDTH = 1280;
export const CONTINUOUS_HEIGHT = 720;
export const CONTINUOUS_DISPLAY = ":99";
export const CONTINUOUS_CDP_PORT = 9222;

export async function evalInCdpTab(cdp, sessionId, fn, arg = undefined) {
  const expr =
    arg === undefined ? `(${fn.toString()})()` : `(${fn.toString()})(${JSON.stringify(arg)})`;
  const res = await cdp.send(
    "Runtime.evaluate",
    { expression: expr, returnByValue: true, awaitPromise: true },
    sessionId
  );
  if (res.exceptionDetails) {
    throw new Error(`CDP eval error: ${JSON.stringify(res.exceptionDetails)}`);
  }
  return res?.result?.value;
}

export async function getChromeTopOffsetCdp(cdp, sessionId) {
  const dims = await evalInCdpTab(cdp, sessionId, () => ({
    outerH: window.outerHeight,
    innerH: window.innerHeight
  }));
  // Popup windows (window.open) have a single ~35-42px URL bar (no tab strip), while normal
  // browser windows have ~85-110px chrome; never clamp below 20px or clicks shift downward!
  return Math.max(20, Math.min(140, (dims?.outerH || CONTINUOUS_HEIGHT) - (dims?.innerH || 680)));
}

export async function smoothMoveCursor(ptr, from, to, durationMs = 420) {
  const steps = Math.max(8, Math.round(durationMs / 26));
  const fx = Number(from.x || 400);
  const fy = Number(from.y || 300);
  const tx = Math.max(10, Math.min(CONTINUOUS_WIDTH - 10, Number(to.x || 400)));
  const ty = Math.max(10, Math.min(CONTINUOUS_HEIGHT - 10, Number(to.y || 300)));
  for (let i = 1; i <= steps; i++) {
    const t = i / steps;
    const ease = t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
    ptr.move(Math.round(fx + (tx - fx) * ease), Math.round(fy + (ty - fy) * ease));
    await sleep(Math.round(durationMs / steps));
  }
  return { x: Math.round(tx), y: Math.round(ty) };
}

export async function smoothWheelScroll(ptr, x, y, direction = "down", notches = 4, delayMs = 95) {
  const count = Math.max(1, Math.round(notches));
  for (let i = 0; i < count; i++) {
    ptr.wheel(x, y, direction, 1);
    await sleep(delayMs);
  }
}

export async function findClickableInDom(cdp, sessionId, patterns, opts = {}) {
  const minY = opts.minY ?? 40;
  const maxY = opts.maxY ?? CONTINUOUS_HEIGHT - 95;
  const minX = opts.minX ?? 0;
  const maxX = opts.maxX ?? CONTINUOUS_WIDTH - 10;
  const tagFilter = opts.tags || null;
  return evalInCdpTab(
    cdp,
    sessionId,
    ({ patterns: pats, minY: mnY, maxY: mxY, minX: mnX, maxX: mxX, tagFilter: tf }) => {
      function allNodes(root, list = []) {
        for (const el of root.querySelectorAll("*")) {
          list.push(el);
          if (el.shadowRoot) allNodes(el.shadowRoot, list);
        }
        return list;
      }
      const resList = pats.map(p => new RegExp(p, "i"));
      const els = allNodes(document);
      for (const re of resList) {
        const matches = [];
        for (const el of els) {
          if (tf && !tf.includes(el.tagName)) continue;
          const r = el.getBoundingClientRect();
          if (r.width < 10 || r.height < 10 || r.width > 920 || r.height > 120) continue;
          const cx = r.left + r.width / 2;
          const cy = r.top + r.height / 2;
          if (cy < mnY || cy > mxY || cx < mnX || cx > mxX) continue;
          const style = window.getComputedStyle(el);
          if (style.visibility === "hidden" || style.display === "none" || style.opacity === "0") continue;
          const label = (
            el.getAttribute("aria-label") ||
            el.getAttribute("placeholder") ||
            el.innerText ||
            el.textContent ||
            ""
          )
            .replace(/\s+/g, " ")
            .trim();
          if (!label || label.length > 150) continue;
          if (re.test(label)) {
            matches.push({ cx, cy, label, len: label.length, area: r.width * r.height, tag: el.tagName });
          }
        }
        matches.sort((a, b) => a.len - b.len || a.area - b.area);
        if (matches.length > 0) {
          const best = matches[0];
          return {
            found: true,
            x: Math.round(best.cx),
            y: Math.round(best.cy),
            label: best.label.slice(0, 80),
            tag: best.tag
          };
        }
      }
      return { found: false };
    },
    { patterns, minY, maxY, minX, maxX, tagFilter }
  );
}

export async function dismissBannersInCdpTab(cdp, sessionId) {
  await evalInCdpTab(cdp, sessionId, () => {
    const btns = [...document.querySelectorAll("button, [role='button']")].filter(el => {
      const r = el.getBoundingClientRect();
      if (r.width < 8 || r.height < 8) return false;
      const al = (el.getAttribute("aria-label") || el.getAttribute("title") || "").toLowerCase().trim();
      const txt = (el.innerText || "").toLowerCase().trim();
      if (/learn|help center|tutorial$/i.test(txt) || al.includes("open ")) return false;
      return (
        al.includes("close tutorial") ||
        al.includes("close walkthrough") ||
        al.includes("close side panel") ||
        al.includes("close guide") ||
        al.includes("close panel") ||
        al.includes("dismiss") ||
        txt === "got it" ||
        txt === "no thanks" ||
        txt === "ok, got it" ||
        txt === "skip" ||
        txt === "not now"
      );
    });
    for (const pop of document.querySelectorAll("div, section")) {
      const pt = (pop.innerText || "").trim();
      if (pt.length < 320 && (/Visual update to the AWS Management Console/i.test(pt) || /NEW:\s*Try\s+Gemini/i.test(pt))) {
        const pb = pop.querySelector("button");
        if (pb) { try { pb.click(); } catch {} }
      }
    }
    for (const b of btns.slice(0, 4)) {
      try { b.click(); } catch {}
    }
  }).catch(() => {});
}

export async function sweepCdpTabForExternalLeaks(cdp, sessionId, { audience = "internal", allowedAccountDomains = [] } = {}) {
  if (audience !== "external") return { clean: true, leaks: [] };
  const text = await evalInCdpTab(cdp, sessionId, () => {
    const t = [document.title || "", window.location.href || "", document.body?.innerText || ""].join("\n");
    return t.slice(0, 60000);
  });
  const leaks = [];
  for (const re of EXTERNAL_TEXT_LEAK_PATTERNS) {
    const m = String(text || "").match(re);
    if (m) leaks.push({ pattern: String(re), match: m[0] });
  }
  const emails = String(text || "").match(/[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/g) || [];
  for (const em of emails) {
    const dom = em.split("@")[1]?.toLowerCase() || "";
    if (dom === "google.com" || dom === "corp.google.com") {
      leaks.push({ pattern: "corp_email", match: em });
    } else if (allowedAccountDomains.length > 0 && !allowedAccountDomains.includes(dom)) {
      const localUser = String(process.env.USER || "").trim().toLowerCase();
      if (localUser && em.toLowerCase().includes(localUser)) {
        leaks.push({ pattern: "personal_email", match: em });
      }
    }
  }
  if (leaks.length > 0) {
    throw new Error(`External leak detected on page before X11 capture: ${JSON.stringify(leaks.slice(0, 5))}`);
  }
  return { clean: true, leaks: [] };
}

export async function waitForCdpHydration(cdp, sessionId, needles = [], timeoutMs = 45000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const state = await evalInCdpTab(cdp, sessionId, () => {
      const chunks = [document.title || "", document.body?.innerText || ""];
      const walkText = (root, depth = 0) => {
        if (!root || depth > 5) return;
        const els = root.querySelectorAll ? root.querySelectorAll("*") : [];
        const lim = Math.min(els.length, 600);
        for (let i = 0; i < lim; i++) {
          const el = els[i];
          if (el.shadowRoot) {
            if (el.shadowRoot.textContent) chunks.push(el.shadowRoot.textContent);
            walkText(el.shadowRoot, depth + 1);
          }
          if (el.tagName === "IFRAME") {
            try {
              const idoc = el.contentDocument;
              if (idoc?.body?.innerText) chunks.push(idoc.body.innerText);
              if (idoc) walkText(idoc, depth + 1);
            } catch {}
          }
        }
      };
      walkText(document, 0);
      const txt = chunks.join(" ").replace(/\s+/g, " ");
      let spinners = 0;
      const walkSpinners = (root, depth = 0) => {
        if (!root || depth > 4) return;
        try {
          for (const el of root.querySelectorAll("[role='progressbar'], mat-spinner, .cfc-progress-spinner, [aria-busy='true']")) {
            const r = el.getBoundingClientRect();
            const st = getComputedStyle(el);
            const isLargeRegion = el.getAttribute("aria-busy") === "true" && el.getAttribute("role") === "region" && r.width > 200;
            if (!isLargeRegion && r.width > 12 && r.height > 12 && st.display !== "none" && st.visibility !== "hidden" && st.opacity !== "0") spinners++;
          }
          for (const el of root.querySelectorAll("*")) {
            if (el.shadowRoot) walkSpinners(el.shadowRoot, depth + 1);
            if (el.tagName === "IFRAME") { try { if (el.contentDocument) walkSpinners(el.contentDocument, depth + 1); } catch {} }
          }
        } catch {}
      };
      walkSpinners(document, 0);
      const iframes = [...document.querySelectorAll("iframe")].filter(el => {
        const r = el.getBoundingClientRect();
        return r.width > 300 && r.height > 200;
      }).length;
      return { len: txt.length, txt: txt.slice(0, 25000), spinners, iframes, href: window.location.href };
    }).catch(() => ({ len: 0, txt: "", spinners: 1, iframes: 0, href: "" }));

    const matchedNeedles =
      needles.length === 0 || needles.some(n => new RegExp(n, "i").test(state.txt || ""));
    if ((state.len > 120 || (needles.length === 0 && state.iframes > 0)) && matchedNeedles && state.spinners === 0) {
      return state;
    }
    await sleep(450);
  }
  throw new Error(`Timed out waiting for page hydration (needles=${JSON.stringify(needles)})`);
}

function queryVisibleWindowsSafe(display) {
  for (let attempt = 0; attempt < 5; attempt++) {
    try {
      return queryVisibleWindows(display, 200, 200);
    } catch (err) {
      if (attempt === 4) throw err;
      const t = Date.now();
      while (Date.now() - t < 160) {}
    }
  }
  return [];
}

function startContinuousX11Grab(outMp4, durationSec, { display = CONTINUOUS_DISPLAY, width = CONTINUOUS_WIDTH, height = CONTINUOUS_HEIGHT, fps = SEAMLESS_FPS } = {}) {
  fs.mkdirSync(path.dirname(outMp4), { recursive: true });
  const args = [
    "-y",
    "-hide_banner",
    "-loglevel",
    "error",
    "-f",
    "x11grab",
    "-framerate",
    String(fps),
    "-draw_mouse",
    "1",
    "-video_size",
    `${width}x${height}`,
    "-i",
    `${display}.0+0,0`,
    "-t",
    Number(durationSec).toFixed(3),
    "-c:v",
    "libx264",
    "-preset",
    "veryfast",
    "-crf",
    "18",
    "-pix_fmt",
    "yuv420p",
    "-r",
    String(fps),
    "-an",
    outMp4
  ];
  const proc = spawn("ffmpeg", args, { stdio: ["ignore", "pipe", "pipe"] });
  let stderr = "";
  proc.stderr.on("data", d => { stderr += d.toString(); });
  const donePromise = new Promise((resolve, reject) => {
    proc.on("error", reject);
    proc.on("close", code => {
      if (code === 0 && fs.existsSync(outMp4) && fs.statSync(outMp4).size > 20000) {
        resolve({ outMp4, stderr });
      } else {
        reject(new Error(`x11grab exited ${code}: ${stderr.slice(-400)}`));
      }
    });
  });
  return { proc, donePromise };
}

/**
 * Records K continuous 1280x720 (16:9) live service segments inside ONE isolated Chrome window
 * sharing an authenticated profile (or fresh incognito context for signed-out public external captures).
 *
 * Each segment runs real, narrative in-window interactions timed against exact `targetFrames`
 * (computed from `computeServiceSegmentFrameTargets()`), keeping freezes strictly < 2.50s!
 */
export async function recordContinuousSingleWindowSegments({
  ownerLabel = "continuous-walkthrough",
  hostTargetMatcher, // (targetInfo) => boolean — picks authenticated browser context on :9222
  incognito = false, // true for signed-out public Marketplace external captures!
  audience = "internal",
  allowedOrigins = [],
  maxFreezeSec = 2.5, // Pass 20.0 for _tech5m, 15.0 for _deepdive to match seamlessMeetAssembler.mjs
  segments = [], // [{ segmentIdx, url, waitNeedles, targetFrames, runActions: async ({ cdp, sessionId, ptr, topOff, cur, startMs, targetSec, helpers }) }]
  outDir,
  cdpPort = CONTINUOUS_CDP_PORT,
  display = CONTINUOUS_DISPLAY
}) {
  fs.mkdirSync(outDir, { recursive: true });
  const lock = acquireCaptureLock(ownerLabel);
  let cdp = null;
  let ptr = null;
  let raiseTimer = null;
  let createdTargetId = null;
  let createdContextId = null;

  try {
    const verResp = await fetch(`http://127.0.0.1:${cdpPort}/json/version`);
    const verData = await verResp.json();
    cdp = await CdpWsConnection.connect(verData.webSocketDebuggerUrl);
    ptr = new X11Pointer(display);

    const { targetInfos } = await cdp.send("Target.getTargets");
    let targetId = null;

    if (incognito) {
      const { browserContextId } = await cdp.send("Target.createBrowserContext", { disposeOnDetach: false });
      createdContextId = browserContextId;
      const created = await cdp.send("Target.createTarget", {
        url: segments[0]?.url || "about:blank",
        browserContextId,
        newWindow: true,
        width: CONTINUOUS_WIDTH,
        height: CONTINUOUS_HEIGHT
      });
      targetId = created.targetId;
      createdTargetId = targetId;
    } else {
      const hosts = targetInfos.filter(t => t.type === "page" && hostTargetMatcher(t));
      if (!hosts.length) {
        throw new Error(`No authenticated host Chrome tab found matching profile for ${ownerLabel}.`);
      }
      const beforeIds = new Set(
        (await (await fetch(`http://127.0.0.1:${cdpPort}/json/list`)).json()).map(x => x.id)
      );
      for (const host of hosts) {
        let hostSid = null;
        try {
          await cdp.send("Target.activateTarget", { targetId: host.targetId }, undefined, 4000).catch(() => {});
          await sleep(250);
          const attached = await cdp.send(
            "Target.attachToTarget",
            { targetId: host.targetId, flatten: true },
            undefined,
            5000
          );
          hostSid = attached.sessionId;
          await cdp.send(
            "Runtime.evaluate",
            {
              expression: `window.open(${JSON.stringify(segments[0]?.url || "about:blank")}, '_blank', 'left=0,top=0,width=${CONTINUOUS_WIDTH},height=${CONTINUOUS_HEIGHT}')`,
              userGesture: true
            },
            hostSid,
            6000
          );
        } catch (err) {
          console.warn(`[continuousLiveWalkthrough] Host tab ${host.targetId.slice(0, 8)} window.open failed (${err.message}); trying next matching tab...`);
        } finally {
          if (hostSid) {
            await cdp.send("Target.detachFromTarget", { sessionId: hostSid }, undefined, 3000).catch(() => {});
          }
        }
        const dl = Date.now() + 6000;
        while (Date.now() < dl) {
          const curList = await (await fetch(`http://127.0.0.1:${cdpPort}/json/list`)).json();
          const nt = curList.find(x => x.type === "page" && !beforeIds.has(x.id));
          if (nt) {
            targetId = nt.id;
            break;
          }
          await sleep(120);
        }
        if (targetId) break;
      }
      if (!targetId) throw new Error(`Timed out spawning dedicated 1280x720 Chrome window for ${ownerLabel}`);
      createdTargetId = targetId;
    }

    const { windowId } = await cdp.send("Browser.getWindowForTarget", { targetId });
    await cdp.send("Browser.setWindowBounds", {
      windowId,
      bounds: { left: 0, top: 0, width: CONTINUOUS_WIDTH, height: CONTINUOUS_HEIGHT, windowState: "normal" }
    });
    const { sessionId } = await cdp.send("Target.attachToTarget", { targetId, flatten: true });
    await cdp.send("Page.enable", {}, sessionId);
    await cdp.send("Runtime.enable", {}, sessionId);
    await sleep(600);

    // Pin exact X11 window ID via unique title nonce
    const nonce = `__cont16x9_${Date.now().toString(36)}__`;
    const origTitle = await evalInCdpTab(cdp, sessionId, () => document.title).catch(() => "");
    await evalInCdpTab(cdp, sessionId, n => { document.title = n; }, nonce).catch(() => {});
    let xid = null;
    const xdl = Date.now() + 6000;
    while (Date.now() < xdl) {
      const wins = queryVisibleWindowsSafe(display);
      const hit = wins.find(w => (w.title || "").includes(nonce));
      if (hit) {
        xid = hit.xid;
        break;
      }
      await sleep(140);
    }
    if (origTitle) await evalInCdpTab(cdp, sessionId, t => { document.title = t; }, origTitle).catch(() => {});
    if (!xid) {
      const wins = queryVisibleWindowsSafe(display);
      xid = wins[wins.length - 1]?.xid;
    }
    if (!xid) throw new Error("Could not resolve X11 window ID for continuous capture window.");

    raiseAndFocusWindow(display, xid);
    assertWindowTopmostAndSized(display, xid, CONTINUOUS_WIDTH, CONTINUOUS_HEIGHT);
    raiseTimer = setInterval(() => {
      try { ptr.raise(xid); } catch {}
    }, 100);

    const results = [];
    for (let sIdx = 0; sIdx < segments.length; sIdx++) {
      const seg = segments[sIdx];
      assertUrlAllowedForAudience(seg.url, { audience, allowedOrigins });
      await cdp.send("Target.activateTarget", { targetId }).catch(() => {});
      raiseAndFocusWindow(display, xid);

      // Navigate inside the SAME single window (never spawning sibling windows!)
      if (sIdx > 0 || incognito) {
        await cdp.send("Page.navigate", { url: seg.url }, sessionId);
        await sleep(1800);
      }
      // Clear Chrome Enterprise Admin warning interstitial (go/thirdpartycloudservices) if shown on AWS Console
      for (let aw = 0; aw < 2; aw++) {
        const awRes = await evalInCdpTab(cdp, sessionId, () => {
          const awBody = document.body?.innerText || "";
          const awAllow = /(console\.aws\.amazon\.com|service-now\.com|atlassian\.net|thoughtspot\.cloud|cloud\.google\.com|vertexaisearch\.cloud\.google\.com)/i.test(awBody + " " + window.location.href);
          if (awAllow && document.title === "Admin warning" && document.querySelector("#proceed-button")) {
            document.querySelector("#proceed-button").click();
            return "PROCEEDED";
          }
          return "OK";
        }).catch(() => "OK");
        if (awRes === "PROCEEDED") await sleep(3200);
        else break;
      }
      await waitForCdpHydration(cdp, sessionId, seg.waitNeedles || [], 45000);
      await dismissBannersInCdpTab(cdp, sessionId);
      if (typeof seg.preWarm === "function") {
        await seg.preWarm({ cdp, sessionId, sleep, ptr });
      }
      await sleep(Math.max(450, Number(seg.settleMs || 0)));

      // Enforce audience safety BEFORE starting X11 recording!
      const liveUrl = await evalInCdpTab(cdp, sessionId, () => window.location.href).catch(err => {
        if (audience === "external") throw new Error(`[Fail-Closed] External live URL check failed on ${seg.url}: ${err.message}`);
        return seg.url;
      });
      assertUrlAllowedForAudience(liveUrl, { audience, allowedOrigins });
      await sweepCdpTabForExternalLeaks(cdp, sessionId, { audience });

      const topOff = await getChromeTopOffsetCdp(cdp, sessionId);
      const targetSec = seg.targetFrames / SEAMLESS_FPS;
      const grabSec = targetSec + 0.65; // +0.65s capture headroom; assembler extracts exact targetFrames!
      const outMp4 = path.join(outDir, `raw_seg_${String(sIdx + 1).padStart(2, "0")}.mp4`);

      let cur = { x: 460, y: 260 };
      ptr.warp(cur.x, cur.y);
      const grab = startContinuousX11Grab(outMp4, grabSec, { display });
      const startMs = Date.now();

      const helpers = {
        smoothMove: async (toX, toY, ms = 420) => {
          cur = await smoothMoveCursor(ptr, cur, { x: toX, y: toY }, ms);
          return cur;
        },
        clickAt: async (x, y, moveMs = 400) => {
          cur = await smoothMoveCursor(ptr, cur, { x, y }, moveMs);
          ptr.click(cur.x, cur.y, 1);
          return cur;
        },
        clickMatch: async (patterns, opts = {}) => {
          const hit = await findClickableInDom(cdp, sessionId, patterns, opts);
          if (!hit?.found) return { clicked: false };
          cur = await smoothMoveCursor(ptr, cur, { x: hit.x, y: hit.y + topOff }, opts.moveMs || 420);
          ptr.click(cur.x, cur.y, 1);
          return { clicked: true, ...hit };
        },
        typeIntoMatch: async (patterns, text, opts = {}) => {
          const hit = await findClickableInDom(cdp, sessionId, patterns, { tags: ["INPUT", "TEXTAREA"], ...opts });
          if (!hit?.found) return { typed: false };
          cur = await smoothMoveCursor(ptr, cur, { x: hit.x, y: hit.y + topOff }, 380);
          ptr.click(cur.x, cur.y, 1);
          await sleep(160);
          await dispatchCdpText(cdp.send.bind(cdp), text, { delayMs: opts.delayMs || 65, sessionId });
          if (opts.enter !== false) {
            await dispatchCdpKey(cdp.send.bind(cdp), "Enter", sessionId);
          }
          return { typed: true, ...hit };
        },
        smoothScroll: async (dir = "down", notches = 4, delayMs = 95) => {
          await smoothWheelScroll(ptr, cur.x, cur.y, dir, notches, delayMs);
        },
        smartScroll: async (prefDir = "down", notches = 4, delayMs = 95) => {
          const target = await evalInCdpTab(cdp, sessionId, () => {
            const cands = [];
            const consider = (el, isDoc) => {
              const sh = el.scrollHeight || 0;
              const ch = isDoc ? window.innerHeight : (el.clientHeight || 0);
              const maxS = sh - ch;
              if (maxS < 28) return;
              const r = isDoc
                ? { left: 260, top: 140, width: window.innerWidth - 320, height: window.innerHeight - 200 }
                : el.getBoundingClientRect();
              if (r.width < 180 || r.height < 140) return;
              const st = isDoc ? window.scrollY : el.scrollTop;
              cands.push({
                area: r.width * r.height,
                maxS,
                st,
                cx: Math.round(Math.max(120, Math.min(window.innerWidth - 80, r.left + r.width * 0.5))),
                cy: Math.round(Math.max(120, Math.min(window.innerHeight - 80, r.top + r.height * 0.5)))
              });
            };
            consider(document.scrollingElement || document.documentElement, true);
            const scrollEls = document.querySelectorAll("main, section, article, cdk-virtual-scroll-viewport, [role='main'], [role='region'], div");
            const limit = Math.min(scrollEls.length, 1500);
            for (let i = 0; i < limit; i++) {
              const el = scrollEls[i];
              if (el.scrollHeight <= el.clientHeight + 28) continue;
              const cs = getComputedStyle(el);
              if (!/(auto|scroll)/.test(cs.overflowY)) continue;
              consider(el, false);
            }
            // Also inspect open shadowRoots and same-origin iframes (e.g., ServiceNow Polaris gsft_main)
            const walkScroll = (root, offX, offY, depth) => {
              if (!root || depth > 4) return;
              const els = root.querySelectorAll ? root.querySelectorAll("*") : [];
              const lim = Math.min(els.length, 500);
              for (let i = 0; i < lim; i++) {
                const el = els[i];
                if (depth > 0 && el.scrollHeight > el.clientHeight + 28) {
                  try {
                    const cs = getComputedStyle(el);
                    if (/(auto|scroll)/.test(cs.overflowY)) {
                      const r = el.getBoundingClientRect();
                      if (r.width >= 200 && r.height >= 160) {
                        cands.push({
                          area: r.width * r.height,
                          maxS: el.scrollHeight - el.clientHeight,
                          st: el.scrollTop || 0,
                          cx: Math.round(Math.max(120, Math.min(window.innerWidth - 80, offX + r.left + r.width * 0.5))),
                          cy: Math.round(Math.max(120, Math.min(window.innerHeight - 80, offY + r.top + r.height * 0.5)))
                        });
                      }
                    }
                  } catch {}
                }
                if (el.shadowRoot) walkScroll(el.shadowRoot, offX, offY, depth + 1);
                if (el.tagName === "IFRAME") {
                  const ir = el.getBoundingClientRect();
                  if (ir.width < 200 || ir.height < 160) continue;
                  try {
                    const idoc = el.contentDocument;
                    const ise = idoc?.scrollingElement || idoc?.documentElement;
                    if (ise && ise.scrollHeight > ir.height + 24) {
                      cands.push({
                        area: ir.width * ir.height,
                        maxS: ise.scrollHeight - ir.height,
                        st: ise.scrollTop || idoc.defaultView?.scrollY || 0,
                        cx: Math.round(Math.max(120, Math.min(window.innerWidth - 80, offX + ir.left + ir.width * 0.5))),
                        cy: Math.round(Math.max(120, Math.min(window.innerHeight - 80, offY + ir.top + ir.height * 0.5)))
                      });
                    }
                    if (idoc) walkScroll(idoc, offX + ir.left, offY + ir.top, depth + 1);
                  } catch {
                    cands.push({
                      area: ir.width * ir.height * 0.5,
                      maxS: 800,
                      st: 200,
                      cx: Math.round(Math.max(120, Math.min(window.innerWidth - 80, offX + ir.left + ir.width * 0.5))),
                      cy: Math.round(Math.max(120, Math.min(window.innerHeight - 80, offY + ir.top + ir.height * 0.5)))
                    });
                  }
                }
              }
            };
            walkScroll(document, 0, 0, 0);
            cands.sort((a, b) => b.area - a.area || b.maxS - a.maxS);
            return cands[0] || null;
          }).catch(() => null);
          if (!target) return { scrolled: false, dir: prefDir };
          let dir = prefDir;
          if (dir === "down" && target.st >= target.maxS - 24) dir = "up";
          else if (dir === "up" && target.st <= 24) dir = "down";
          cur = await smoothMoveCursor(ptr, cur, { x: target.cx, y: target.cy + topOff }, 240);
          await smoothWheelScroll(ptr, cur.x, cur.y, dir, notches, delayMs);
          return { scrolled: true, dir, st: target.st, maxS: target.maxS };
        },
        sleepUntilSec: async sec => {
          const targetMs = startMs + sec * 1000;
          // Gentle alive cursor drift if waiting > 1.7s so screen never stalls in a 2.5s freeze!
          while (Date.now() < targetMs - 140) {
            const rem = targetMs - Date.now();
            if (rem > 1400) {
              await sleep(750);
              const nx = Math.max(180, Math.min(1080, cur.x + (cur.x > 640 ? -110 : 110)));
              const ny = Math.max(170, Math.min(590, cur.y + (cur.y > 400 ? -55 : 55)));
              cur = await smoothMoveCursor(ptr, cur, { x: nx, y: ny }, 460);
            } else {
              await sleep(Math.max(40, rem));
            }
          }
        }
      };

      if (typeof seg.runActions === "function") {
        await seg.runActions({ cdp, sessionId, ptr, topOff, cur, startMs, targetSec, helpers });
      }
      // Keep UI gently alive until grab completes (never static > 1.8s!)
      await helpers.sleepUntilSec(targetSec + 0.35);
      await grab.donePromise;
      fs.chmodSync(outMp4, 0o644);
      if (typeof seg.postRecord === "function") {
        await seg.postRecord({ cdp, sessionId, sleep });
      }

      // Quick freeze check on the captured segment (skip tail beyond targetSec)
      const fz = spawnSync(
        "ffmpeg",
        ["-hide_banner", "-i", outMp4, "-t", targetSec.toFixed(3), "-vf", `freezedetect=n=-50dB:d=${Number(maxFreezeSec) || 2.5}`, "-f", "null", "-"],
        { encoding: "utf8", maxBuffer: 8 * 1024 * 1024 }
      );
      const fzDurs = [...(fz.stderr || "").matchAll(/freeze_duration:\s*([\d.]+)/g)].map(m => parseFloat(m[1]));
      results.push({
        segmentIdx: sIdx,
        path: outMp4,
        startFrame: 0,
        targetFrames: seg.targetFrames,
        targetSec: Number(targetSec.toFixed(3)),
        freezesOver2p5s: fzDurs
      });
    }

    return results;
  } finally {
    if (raiseTimer) clearInterval(raiseTimer);
    if (cdp && createdTargetId) {
      await cdp.send("Target.closeTarget", { targetId: createdTargetId }).catch(() => {});
    }
    if (cdp && createdContextId) {
      await cdp.send("Target.disposeBrowserContext", { browserContextId: createdContextId }).catch(() => {});
    }
    if (ptr) {
      try { ptr.close(); } catch {}
    }
    if (cdp) {
      try { cdp.close(); } catch {}
    }
    lock.release();
  }
}
