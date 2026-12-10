import { execFileSync, spawn } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  BEAT_SLIP_FAIL_MS,
  CAPTURE_LOCK_PATH,
  EXTERNAL_HOST_DENYLIST_PATTERNS,
  EXTERNAL_TEXT_LEAK_PATTERNS
} from "./assetConfig.mjs";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
export const X11_POINTER_HELPER_PATH = path.join(__dirname, "x11_pointer_helper.py");

export function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

export function acquireCaptureLock(ownerLabel = "demo-video-engine", lockPath = CAPTURE_LOCK_PATH) {
  const payload = JSON.stringify({
    pid: process.pid,
    owner: ownerLabel,
    acquiredAt: new Date().toISOString()
  });

  const tryCreate = () => {
    const fd = fs.openSync(lockPath, fs.constants.O_CREAT | fs.constants.O_EXCL | fs.constants.O_WRONLY, 0o600);
    fs.writeSync(fd, payload);
    fs.closeSync(fd);
  };

  try {
    tryCreate();
  } catch (err) {
    if (err.code !== "EEXIST") throw err;
    let existing = null;
    try {
      existing = JSON.parse(fs.readFileSync(lockPath, "utf8"));
    } catch {}
    if (existing?.pid && Number.isInteger(existing.pid)) {
      let alive = false;
      try {
        process.kill(existing.pid, 0);
        alive = true;
      } catch {
        alive = false;
      }
      if (alive && existing.pid !== process.pid) {
        throw new Error(
          `Exclusive capture lock ${lockPath} is held by live PID ${existing.pid} (${existing.owner || "unknown"} since ${existing.acquiredAt || "?"}). Refusing concurrent X11 capture.`
        );
      }
    }
    try {
      fs.unlinkSync(lockPath);
    } catch {}
    tryCreate();
  }

  let released = false;
  const release = () => {
    if (released) return;
    released = true;
    try {
      const cur = JSON.parse(fs.readFileSync(lockPath, "utf8"));
      if (cur.pid === process.pid) {
        fs.unlinkSync(lockPath);
      }
    } catch {}
  };

  return { lockPath, pid: process.pid, release };
}

export function assertUrlAllowedForAudience(
  urlStr,
  { audience = "external", allowedOrigins = [], allowOriginOverrides = [] } = {}
) {
  const raw = String(urlStr || "").trim();
  if (!raw || raw === "about:blank") return { ok: true, url: raw };

  if (audience === "external") {
    if (/^(?:file|data|chrome|devtools):/i.test(raw)) {
      throw new Error(`External audience violation: disallowed protocol in URL "${raw}"`);
    }
    let parsed;
    try {
      parsed = new URL(raw);
    } catch {
      throw new Error(`Invalid URL "${raw}"`);
    }
    const host = parsed.hostname.toLowerCase();
    const overrideSet = new Set(allowOriginOverrides.map(o => o.toLowerCase().replace(/^https?:\/\//, "").replace(/\/.*$/, "")));
    if (!overrideSet.has(host)) {
      for (const re of EXTERNAL_HOST_DENYLIST_PATTERNS) {
        if (re.test(host)) {
          throw new Error(
            `External audience violation: URL "${raw}" matches banned internal/ephemeral host pattern ${re}`
          );
        }
      }
    }
  }

  if (Array.isArray(allowedOrigins) && allowedOrigins.length > 0) {
    let parsed;
    try {
      parsed = new URL(raw);
    } catch {
      throw new Error(`Invalid URL "${raw}"`);
    }
    const origin = parsed.origin.toLowerCase();
    const host = parsed.hostname.toLowerCase();
    const matched = allowedOrigins.some(allowed => {
      const norm = String(allowed).toLowerCase().replace(/\/$/, "");
      return origin === norm || host === norm.replace(/^https?:\/\//, "");
    });
    if (!matched) {
      throw new Error(`URL "${raw}" is not in allowedOrigins (${JSON.stringify(allowedOrigins)})`);
    }
  }

  return { ok: true, url: raw };
}

export function getX11ScreenSize(display = ":99", env = process.env) {
  const out = execFileSync("python3", [X11_POINTER_HELPER_PATH, display, "screen_size"], {
    encoding: "utf8",
    env,
    timeout: 5000
  });
  return JSON.parse(out.trim());
}

export function queryVisibleWindows(display = ":99", minW = 200, minH = 200, env = process.env) {
  const out = execFileSync(
    "python3",
    [X11_POINTER_HELPER_PATH, display, "query_tree", String(minW), String(minH)],
    { encoding: "utf8", env, timeout: 5000 }
  );
  return JSON.parse(out.trim());
}

export function getWindowTitleX11(display, xid, env = process.env) {
  const out = execFileSync("python3", [X11_POINTER_HELPER_PATH, display, "wm_name", String(xid)], {
    encoding: "utf8",
    env,
    timeout: 5000
  });
  return JSON.parse(out.trim()).title || "";
}

export function raiseAndFocusWindow(display, xid, env = process.env) {
  const out = execFileSync("python3", [X11_POINTER_HELPER_PATH, display, "raise", String(xid)], {
    encoding: "utf8",
    env,
    timeout: 5000
  });
  return JSON.parse(out.trim());
}

export function assertWindowTopmostAndSized(display, xid, expectedW, expectedH, env = process.env) {
  const tree = queryVisibleWindows(display, 200, 200, env);
  if (tree.length === 0) {
    throw new Error(`XQueryTree on ${display} returned 0 visible windows (>=200x200).`);
  }
  const normTarget = String(xid).toLowerCase();
  const topWin = tree[tree.length - 1];
  if (String(topWin.xid).toLowerCase() !== normTarget) {
    throw new Error(
      `Stacking guard failed on ${display}: expected XID ${normTarget} topmost, but topmost is ${topWin.xid} ("${topWin.title}").`
    );
  }
  // Chrome sizes top-level windows to (screenW - 1) x (screenH - 1) under X11 without a window manager
  if (topWin.width < expectedW - 2 || topWin.height < expectedH - 2) {
    throw new Error(
      `Window geometry guard failed for ${normTarget} on ${display}: got ${topWin.width}x${topWin.height}, required >= ${expectedW - 2}x${expectedH - 2}.`
    );
  }
  return topWin;
}

export class X11Pointer {
  constructor(display = ":99", env = process.env) {
    this.display = display;
    this.proc = spawn("python3", ["-u", X11_POINTER_HELPER_PATH, display], {
      env,
      stdio: ["pipe", "pipe", "pipe"]
    });
    this.proc.on("error", () => {});
  }

  writeCmd(line) {
    if (this.proc && !this.proc.killed && this.proc.stdin && !this.proc.stdin.destroyed) {
      this.proc.stdin.write(`${line}\n`);
    }
  }

  warp(x, y) {
    this.writeCmd(`move ${Math.round(x)} ${Math.round(y)}`);
  }

  move(x, y) {
    this.writeCmd(`move ${Math.round(x)} ${Math.round(y)}`);
  }

  click(x, y, button = 1) {
    this.writeCmd(`click ${Math.round(x)} ${Math.round(y)} ${button}`);
  }

  wheel(x, y, direction = "down", clicks = 3) {
    const btn = direction === "up" ? 4 : 5;
    this.writeCmd(`wheel ${Math.round(x)} ${Math.round(y)} ${btn} ${Math.max(1, Math.round(clicks))}`);
  }

  raise(xid) {
    this.writeCmd(`raise ${xid}`);
  }

  close() {
    try {
      if (this.proc && this.proc.stdin && !this.proc.stdin.destroyed) {
        this.proc.stdin.end();
      }
      if (this.proc && !this.proc.killed) {
        this.proc.kill("SIGTERM");
      }
    } catch {}
  }
}

export class CdpWsConnection {
  constructor(ws) {
    this.ws = ws;
    this.nextId = 1;
    this.pending = new Map();
    this.eventListeners = new Map();

    this.ws.addEventListener("message", ev => {
      let msg;
      try {
        msg = JSON.parse(typeof ev.data === "string" ? ev.data : ev.data.toString());
      } catch {
        return;
      }
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) reject(new Error(msg.error.message || JSON.stringify(msg.error)));
        else resolve(msg.result);
      } else if (msg.method) {
        const list = this.eventListeners.get(msg.method) || [];
        for (const fn of list) {
          try {
            fn(msg.params || {}, msg.sessionId);
          } catch {}
        }
      }
    });
  }

  static async connect(wsUrl, timeoutMs = 10000) {
    const ws = new WebSocket(wsUrl);
    await new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error(`CDP WebSocket connect timeout: ${wsUrl}`)), timeoutMs);
      ws.addEventListener("open", () => {
        clearTimeout(timer);
        resolve();
      });
      ws.addEventListener("error", err => {
        clearTimeout(timer);
        reject(new Error(`CDP WebSocket error: ${err?.message || wsUrl}`));
      });
    });
    return new CdpWsConnection(ws);
  }

  on(method, fn) {
    const list = this.eventListeners.get(method) || [];
    list.push(fn);
    this.eventListeners.set(method, list);
  }

  send(method, params = {}, sessionId = undefined, timeoutMs = 30000) {
    const id = this.nextId++;
    const payload = { id, method, params };
    if (sessionId) payload.sessionId = sessionId;
    return new Promise((resolve, reject) => {
      const timer = timeoutMs > 0
        ? setTimeout(() => {
            if (this.pending.has(id)) {
              this.pending.delete(id);
              reject(new Error(`CDP send timeout (${timeoutMs}ms): ${method}`));
            }
          }, timeoutMs)
        : null;
      this.pending.set(id, {
        resolve: val => {
          if (timer) clearTimeout(timer);
          resolve(val);
        },
        reject: err => {
          if (timer) clearTimeout(timer);
          reject(err);
        }
      });
      try {
        this.ws.send(JSON.stringify(payload));
      } catch (err) {
        if (timer) clearTimeout(timer);
        this.pending.delete(id);
        reject(err);
      }
    });
  }

  close() {
    try {
      this.ws.close();
    } catch {}
  }
}

export async function dispatchCdpKey(cdpSend, key, sessionId = undefined) {
  const keyMap = {
    Enter: { key: "Enter", code: "Enter", windowsVirtualKeyCode: 13, text: "\r" },
    Tab: { key: "Tab", code: "Tab", windowsVirtualKeyCode: 9 },
    Escape: { key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 },
    Backspace: { key: "Backspace", code: "Backspace", windowsVirtualKeyCode: 8 },
    ArrowDown: { key: "ArrowDown", code: "ArrowDown", windowsVirtualKeyCode: 40 },
    ArrowUp: { key: "ArrowUp", code: "ArrowUp", windowsVirtualKeyCode: 38 }
  };
  const spec = keyMap[key] || {
    key,
    code: `Key${String(key).toUpperCase()}`,
    windowsVirtualKeyCode: String(key).toUpperCase().charCodeAt(0)
  };
  await cdpSend(
    "Input.dispatchKeyEvent",
    {
      type: spec.text ? "rawKeyDown" : "keyDown",
      key: spec.key,
      code: spec.code,
      windowsVirtualKeyCode: spec.windowsVirtualKeyCode,
      nativeVirtualKeyCode: spec.windowsVirtualKeyCode
    },
    sessionId
  );
  if (spec.text) {
    await cdpSend("Input.dispatchKeyEvent", { type: "char", text: spec.text }, sessionId);
  }
  await cdpSend(
    "Input.dispatchKeyEvent",
    {
      type: "keyUp",
      key: spec.key,
      code: spec.code,
      windowsVirtualKeyCode: spec.windowsVirtualKeyCode,
      nativeVirtualKeyCode: spec.windowsVirtualKeyCode
    },
    sessionId
  );
}

export async function dispatchCdpText(cdpSend, text, { delayMs = 24, sessionId = undefined } = {}) {
  for (const ch of String(text || "")) {
    if (ch === "\n" || ch === "\r") {
      await dispatchCdpKey(cdpSend, "Enter", sessionId);
    } else {
      const vk = ch.toUpperCase().charCodeAt(0);
      await cdpSend(
        "Input.dispatchKeyEvent",
        {
          type: "keyDown",
          key: ch,
          text: ch,
          unmodifiedText: ch,
          windowsVirtualKeyCode: vk,
          nativeVirtualKeyCode: vk
        },
        sessionId
      );
      await cdpSend(
        "Input.dispatchKeyEvent",
        {
          type: "keyUp",
          key: ch,
          windowsVirtualKeyCode: vk,
          nativeVirtualKeyCode: vk
        },
        sessionId
      );
    }
    if (delayMs > 0) await sleep(delayMs);
  }
}

export async function createDedicatedDemoWindow({
  cdp,
  display = ":99",
  width = 1280,
  height = 800,
  env = process.env
}) {
  const preWindows = queryVisibleWindows(display, 200, 200, env);
  const preXids = new Set(preWindows.map(w => w.xid));
  const nonce = `__demo_win_${process.pid}_${Date.now().toString(36)}__`;

  const { targetId } = await cdp.send("Target.createTarget", {
    url: "about:blank",
    newWindow: true,
    width,
    height
  });
  const { windowId } = await cdp.send("Browser.getWindowForTarget", { targetId });
  await cdp.send("Browser.setWindowBounds", {
    windowId,
    bounds: { left: 0, top: 0, width, height, windowState: "normal" }
  });

  const { sessionId } = await cdp.send("Target.attachToTarget", { targetId, flatten: true });
  await cdp.send("Page.enable", {}, sessionId);
  await cdp.send("Runtime.enable", {}, sessionId);
  await cdp.send(
    "Runtime.evaluate",
    { expression: `document.title = ${JSON.stringify(nonce)};` },
    sessionId
  );

  // Poll up to 2000ms (every 100ms) for X11 window mapping + WM_NAME/_NET_WM_NAME propagation
  let matchedWin = null;
  const deadline = Date.now() + 2000;
  while (Date.now() < deadline) {
    const postWindows = queryVisibleWindows(display, 200, 200, env);
    const newlyMapped = postWindows.filter(w => !preXids.has(w.xid));
    const titleMatched = newlyMapped.find(w => (w.title || "").includes(nonce));
    if (titleMatched) {
      matchedWin = titleMatched;
      break;
    }
    if (newlyMapped.length === 1 && Date.now() + 300 >= deadline) {
      const freshTitle = getWindowTitleX11(display, newlyMapped[0].xid, env);
      if (freshTitle.includes(nonce) || newlyMapped[0].width >= width - 2) {
        matchedWin = { ...newlyMapped[0], title: freshTitle || newlyMapped[0].title };
        break;
      }
    }
    await sleep(100);
  }

  if (!matchedWin) {
    throw new Error(
      `Failed to deterministically resolve X11 XID for new Chrome window (nonce=${nonce}) on ${display}.`
    );
  }

  raiseAndFocusWindow(display, matchedWin.xid, env);
  const verifiedTop = assertWindowTopmostAndSized(display, matchedWin.xid, width, height, env);

  return {
    targetId,
    sessionId,
    windowId,
    xid: verifiedTop.xid,
    nonce,
    bounds: { width: verifiedTop.width, height: verifiedTop.height }
  };
}

export async function verifyModeAPreflight({
  display = ":99",
  cdpPort = 9222,
  viewerPort = 8080
} = {}) {
  const screen = getX11ScreenSize(display);
  if (screen.width !== 1280 || screen.height !== 800) {
    throw new Error(`Mode A display ${display} must be 1280x800; got ${screen.width}x${screen.height}`);
  }
  const vResp = await fetch(`http://127.0.0.1:${cdpPort}/json/version`, {
    signal: AbortSignal.timeout(5000)
  });
  if (!vResp.ok) {
    throw new Error(`CDP endpoint http://127.0.0.1:${cdpPort}/json/version returned ${vResp.status}`);
  }
  const versionInfo = await vResp.json();

  const viewerResp = await fetch(`http://127.0.0.1:${viewerPort}/`, {
    signal: AbortSignal.timeout(5000)
  });
  if (!viewerResp.ok) {
    throw new Error(`chrome_use viewer http://127.0.0.1:${viewerPort}/ returned ${viewerResp.status}`);
  }
  return {
    ok: true,
    display,
    screen,
    webSocketDebuggerUrl: versionInfo.webSocketDebuggerUrl,
    browser: versionInfo.Browser,
    viewerUrl: `http://${os.hostname()}:${viewerPort}/`
  };
}

export async function inspectGcpConsoleSignInState(
  pageOrEval,
  { allowedAccountDomains = [], allowPublicMarketplaceCatalog = false } = {}
) {
  const evalFn =
    typeof pageOrEval.evaluate === "function"
      ? fn => pageOrEval.evaluate(fn)
      : async fn => {
          const res = await pageOrEval("Runtime.evaluate", {
            expression: `(${fn.toString()})()`,
            returnByValue: true
          });
          return res?.result?.value;
        };

  const state = await evalFn(() => {
    function collectAllElements(root, list = []) {
      for (const el of root.querySelectorAll("*")) {
        list.push(el);
        if (el.shadowRoot) {
          collectAllElements(el.shadowRoot, list);
        }
      }
      return list;
    }
    const allEls = collectAllElements(document);
    const url = window.location.href;
    const title = document.title || "";
    const bodyText = (document.body?.innerText || "").slice(0, 8000);
    const signInLinks = allEls.filter(el => {
      const r = el.getBoundingClientRect();
      if (r.width < 16 || r.height < 12 || r.top > 260) return false;
      const txt = (el.innerText || el.textContent || el.getAttribute("aria-label") || "").trim();
      const href = el.getAttribute("href") || "";
      return /^sign\s*in$/i.test(txt) || /^start\s*free$/i.test(txt) || /accounts\.google\.com\/ServiceLogin/i.test(href);
    });
    const attrText = allEls
      .map(el => `${el.getAttribute("aria-label") || ""} ${el.getAttribute("title") || ""}`)
      .join(" ");
    const emailMatches = `${bodyText} ${attrText}`.match(/[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/g);
    const detectedEmails = [...new Set((emailMatches || []).map(e => e.toLowerCase()))];
    const hasProfileButton = allEls.some(el => {
      const al = `${el.getAttribute("aria-label") || ""} ${el.getAttribute("title") || ""}`;
      const href = el.getAttribute("href") || "";
      return /Google Account:/i.test(al) || /SignOutOptions/i.test(href);
    });
    const hasFreeTrialBanner = /Start your Free Trial with \$300/i.test(bodyText);
    const hasSignInBannerOrText = /\bSIGN\s+IN\b/.test(bodyText) || hasFreeTrialBanner;
    return {
      url,
      title,
      hasFreeTrialBanner,
      hasSignInButton:
        signInLinks.length > 0 ||
        hasSignInBannerOrText ||
        /accounts\.google\.com\/(v3\/signin|ServiceLogin)/i.test(url),
      hasProfileButton,
      detectedEmails
    };
  });

  const nonGoogleAllowed = allowedAccountDomains
    .map(d => d.toLowerCase().replace(/^@/, ""))
    .filter(d => d && d !== "google.com");
  const hasGoogleCorpEmail = (state?.detectedEmails || []).some(
    e => e.endsWith("@google.com") || e.endsWith(".google.com")
  );
  const hasExternalEmail = (state?.detectedEmails || []).some(
    e => !e.endsWith("@google.com") && !e.endsWith(".google.com")
  );
  const domainMatched =
    nonGoogleAllowed.length === 0
      ? hasExternalEmail || Boolean(state?.hasProfileButton)
      : (state?.detectedEmails || []).some(e => nonGoogleAllowed.some(d => e.endsWith(`@${d}`)));

  const isPublicMarketplaceCatalog = /^https:\/\/console\.cloud\.google\.com\/marketplace\/(browse|product\/)/i.test(
    state?.url || ""
  );
  const publicCatalogCleanOk = Boolean(
    allowPublicMarketplaceCatalog &&
      isPublicMarketplaceCatalog &&
      !state?.hasFreeTrialBanner &&
      !hasGoogleCorpEmail
  );

  const signedInExternalOk =
    Boolean(state) && !state.hasSignInButton && !hasGoogleCorpEmail && domainMatched;

  return {
    ...state,
    isPublicMarketplaceCatalog,
    publicCatalogCleanOk,
    hasGoogleCorpEmail,
    domainMatched,
    signedInExternalOk
  };
}

export async function sweepPageForExternalLeaks(page, { audience = "external", allowedOrigins = [], allowOriginOverrides = [] } = {}) {
  const url = page.url();
  assertUrlAllowedForAudience(url, { audience, allowedOrigins, allowOriginOverrides });
  if (audience !== "external") return { ok: true, leaks: [] };

  const snap = await page.evaluate(() => ({
    url: window.location.href,
    title: document.title || "",
    text: (document.body?.innerText || "").slice(0, 20000)
  }));

  const leaks = [];
  for (const re of EXTERNAL_TEXT_LEAK_PATTERNS) {
    const mTitle = re.exec(snap.title);
    if (mTitle) leaks.push({ field: "title", match: mTitle[0] });
    const mText = re.exec(snap.text);
    if (mText) leaks.push({ field: "innerText", match: mText[0] });
  }

  if (leaks.length > 0) {
    throw new Error(`External audience leak detected on ${snap.url}: ${JSON.stringify(leaks)}`);
  }
  return { ok: true, leaks: [] };
}

export async function triggerConsolidatedHitlPause({
  workDir,
  hitlWindowId,
  hitlXid,
  hitlTabs = [],
  chaptersNeedingSignIn = [],
  reason = "Interactive sign-in required",
  releaseLockFn = null,
  exitProcess = true
}) {
  fs.mkdirSync(workDir, { recursive: true });
  const pendingPath = path.join(workDir, "hitl_pending.json");
  const viewerUrl = `http://${os.hostname()}:8080/`;
  const sidecarUrl = "sidecar://chrome_use/chrome_use/";
  const activeTabs = hitlTabs.length > 0 ? hitlTabs : chaptersNeedingSignIn;

  const record = {
    status: "HITL_PAUSE_REQUIRED",
    exitCode: 20,
    reason,
    pausedAt: new Date().toISOString(),
    hitlWindowId,
    hitlXid,
    hitlTabTargetIds: activeTabs.map(t => t.targetId).filter(Boolean),
    hitlTabs: activeTabs.map((t, idx) => ({
      tabNumber: idx + 1,
      title: t.title || `Auth Tab ${idx + 1}`,
      url: t.url || "",
      targetId: t.targetId || null
    })),
    viewerUrl,
    sidecarUrl
  };

  fs.writeFileSync(pendingPath, JSON.stringify(record, null, 2));
  if (typeof releaseLockFn === "function") {
    releaseLockFn();
  }

  console.log("\n================================================================================");
  console.log("⏸️  CONSOLIDATED UPFRONT HITL SIGN-IN CHECKPOINT (EXIT 20)");
  console.log("================================================================================");
  console.log(`Reason: ${reason}`);
  console.log(`Open Chrome Viewer: ${viewerUrl}  (or ${sidecarUrl})`);
  console.log("Numbered Tabs in #tabBar:");
  for (const t of record.hitlTabs) {
    console.log(`  [${t.tabNumber}] ${t.title} — ${t.url}`);
  }
  console.log(`Saved checkpoint state: ${pendingPath}`);
  console.log("Re-run with --resume once sign-in is complete.");
  console.log("================================================================================\n");

  if (exitProcess) {
    process.exit(20);
  }
  return record;
}

export function createBeatClock({ chapterDurationSec, beatSlipFailMs = BEAT_SLIP_FAIL_MS }) {
  let grabStartMs = null;

  return {
    anchorNow() {
      if (grabStartMs === null) {
        grabStartMs = Date.now();
      }
      return grabStartMs;
    },
    getElapsedMs() {
      if (grabStartMs === null) return 0;
      return Date.now() - grabStartMs;
    },
    async waitUntilSec(targetSec, beatLabel = "beat") {
      if (grabStartMs === null) grabStartMs = Date.now();
      const targetMs = targetSec * 1000;
      const nowElapsed = Date.now() - grabStartMs;
      const lateByMs = nowElapsed - targetMs;
      if (lateByMs > beatSlipFailMs) {
        throw new Error(
          `Beat clock slip exceeded ${beatSlipFailMs}ms at "${beatLabel}" (target=${targetSec}s, actual=${(nowElapsed / 1000).toFixed(2)}s, lateBy=${lateByMs}ms).`
        );
      }
      if (nowElapsed > chapterDurationSec * 1000 + 500) {
        throw new Error(
          `Chapter overrun at "${beatLabel}": elapsed ${(nowElapsed / 1000).toFixed(2)}s > budget ${chapterDurationSec}s + 0.5s.`
        );
      }
      if (targetMs > nowElapsed) {
        await sleep(targetMs - nowElapsed);
      }
      return Date.now() - grabStartMs;
    }
  };
}

export async function resolveAndInteractDomTarget(
  page,
  x11Ptr,
  geom,
  spec,
  { ledgerPath = "", optional = false } = {}
) {
  const hit = await page.evaluate(targetSpec => {
    function collectAllElements(root, list = []) {
      for (const el of root.querySelectorAll("*")) {
        list.push(el);
        if (el.shadowRoot) {
          collectAllElements(el.shadowRoot, list);
        }
      }
      return list;
    }

    function deepestPointElement(x, y) {
      let cur = document.elementFromPoint(x, y);
      while (cur && cur.shadowRoot) {
        const inner = cur.shadowRoot.elementFromPoint(x, y);
        if (!inner || inner === cur) break;
        cur = inner;
      }
      return cur;
    }

    const all = collectAllElements(document);
    let matchedEl = null;
    let matchedStrategy = null;

    // Strategy 1: aria-label + role
    if (targetSpec.ariaLabel) {
      const targetAria = String(targetSpec.ariaLabel).toLowerCase();
      matchedEl = all.find(el => {
        const al = (el.getAttribute("aria-label") || "").toLowerCase();
        const roleOk = !targetSpec.role || (el.getAttribute("role") || el.tagName.toLowerCase()) === targetSpec.role.toLowerCase();
        return al.includes(targetAria) && roleOk;
      });
      if (matchedEl) matchedStrategy = "aria-label";
    }

    // Strategy 2: data-testid
    if (!matchedEl && targetSpec.testId) {
      matchedEl = all.find(el => el.getAttribute("data-testid") === targetSpec.testId);
      if (matchedEl) matchedStrategy = "data-testid";
    }

    // Strategy 3: visible text regex across Light + Shadow DOM
    if (!matchedEl && targetSpec.textPattern) {
      const re = new RegExp(targetSpec.textPattern, targetSpec.textFlags || "i");
      const candidates = all.filter(el => {
        const r = el.getBoundingClientRect();
        if (r.width < 12 || r.height < 12 || r.width > 700 || r.height > 140) return false;
        const txt = (el.innerText || el.textContent || "").replace(/\s+/g, " ").trim();
        return txt.length > 0 && txt.length <= 100 && re.test(txt);
      });
      candidates.sort((a, b) => (a.innerText || "").length - (b.innerText || "").length);
      matchedEl = candidates[0] || null;
      if (matchedEl) matchedStrategy = "visible-text";
    }

    // Strategy 4: structural CSS selector
    if (!matchedEl && targetSpec.selector) {
      matchedEl = all.find(el => {
        try {
          return el.matches(targetSpec.selector);
        } catch {
          return false;
        }
      });
      if (matchedEl) matchedStrategy = "css-selector";
    }

    if (!matchedEl) return { ok: false, reason: "NO_MATCH" };

    matchedEl.scrollIntoView({ block: "center", inline: "center" });
    const r = matchedEl.getBoundingClientRect();
    if (r.width < 4 || r.height < 4) {
      return { ok: false, reason: "ZERO_BOUNDS", strategy: matchedStrategy };
    }
    const cx = Math.round(r.left + r.width / 2);
    const cy = Math.round(r.top + r.height / 2);
    const topEl = deepestPointElement(cx, cy);
    const occluded =
      topEl &&
      topEl !== matchedEl &&
      !matchedEl.contains(topEl) &&
      !topEl.contains(matchedEl) &&
      matchedEl.getRootNode() === topEl.getRootNode();

    return {
      ok: !occluded,
      reason: occluded ? "OCCLUDED" : null,
      strategy: matchedStrategy,
      x: cx,
      y: cy,
      tag: matchedEl.tagName,
      text: (matchedEl.innerText || matchedEl.getAttribute("aria-label") || "").replace(/\s+/g, " ").trim().slice(0, 80)
    };
  }, spec);

  if (!hit || !hit.ok) {
    if (optional || spec.optional) return null;
    throw new Error(`Fail-closed DOM locator failed for ${JSON.stringify(spec)}: ${JSON.stringify(hit)}`);
  }

  const absX = (geom?.screenX || 0) + hit.x;
  const absY = (geom?.screenY || 0) + (geom?.topOffset || 0) + hit.y;
  x11Ptr.click(absX, absY, 1);

  const entry = {
    ts: new Date().toISOString(),
    spec,
    strategy: hit.strategy,
    viewportXY: [hit.x, hit.y],
    x11XY: [absX, absY],
    tag: hit.tag,
    text: hit.text
  };
  if (ledgerPath) {
    let list = [];
    if (fs.existsSync(ledgerPath)) {
      try {
        list = JSON.parse(fs.readFileSync(ledgerPath, "utf8"));
      } catch {}
    }
    list.push(entry);
    fs.writeFileSync(ledgerPath, JSON.stringify(list, null, 2));
  }
  return entry;
}

export async function startIsolatedX11Session({
  displayNum = 140 + Math.floor(Math.random() * 50),
  width = 1408,
  height = 792,
  slug = "isolated-test"
} = {}) {
  const display = `:${displayNum}`;
  if (display === ":99") {
    throw new Error("startIsolatedX11Session must never target shared display :99");
  }
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), `lean_v1_xvfb_${slug}_`));
  fs.chmodSync(tmpDir, 0o700);
  const xauthFile = path.join(tmpDir, "Xauthority");
  const profileDir = path.join(tmpDir, "chrome-profile");
  fs.mkdirSync(profileDir, { mode: 0o700, recursive: true });

  const cookie = crypto.randomBytes(16).toString("hex");
  execFileSync("xauth", ["-f", xauthFile, "add", display, ".", cookie], { stdio: "ignore" });
  fs.chmodSync(xauthFile, 0o600);

  const env = {
    ...process.env,
    DISPLAY: display,
    XAUTHORITY: xauthFile
  };

  const xvfbProc = spawn(
    "Xvfb",
    [display, "-screen", "0", `${width}x${height}x24`, "-auth", xauthFile, "-nolisten", "tcp"],
    { env, stdio: "ignore" }
  );

  await sleep(350);

  const cdpPort = 19200 + (displayNum % 400);
  const chromeProc = spawn(
    "google-chrome",
    [
      "--ozone-platform=x11",
      "--force-device-scale-factor=1",
      `--user-data-dir=${profileDir}`,
      "--no-first-run",
      "--no-default-browser-check",
      "--disable-sync",
      "--disable-extensions",
      "--hide-crash-restore-bubble",
      "--password-store=basic",
      `--window-position=0,0`,
      `--window-size=${width},${height}`,
      `--remote-debugging-address=127.0.0.1`,
      `--remote-debugging-port=${cdpPort}`,
      "about:blank"
    ],
    { env, stdio: "ignore" }
  );

  let versionInfo = null;
  const deadline = Date.now() + 10000;
  while (Date.now() < deadline) {
    try {
      const r = await fetch(`http://127.0.0.1:${cdpPort}/json/version`, {
        signal: AbortSignal.timeout(1000)
      });
      if (r.ok) {
        versionInfo = await r.json();
        break;
      }
    } catch {}
    await sleep(150);
  }

  if (!versionInfo) {
    try {
      chromeProc.kill("SIGKILL");
      xvfbProc.kill("SIGKILL");
    } catch {}
    throw new Error(`Failed to start isolated Chrome on ${display} (port ${cdpPort})`);
  }

  const cdp = await CdpWsConnection.connect(versionInfo.webSocketDebuggerUrl);
  const ptr = new X11Pointer(display, env);

  const close = async () => {
    ptr.close();
    cdp.close();
    try {
      chromeProc.kill("SIGTERM");
    } catch {}
    try {
      xvfbProc.kill("SIGTERM");
    } catch {}
    await sleep(150);
    try {
      fs.rmSync(tmpDir, { recursive: true, force: true });
    } catch {}
  };

  return {
    display,
    env,
    xauthFile,
    profileDir,
    cdpPort,
    webSocketDebuggerUrl: versionInfo.webSocketDebuggerUrl,
    cdp,
    ptr,
    close
  };
}


const LEFTOVER_SSO_AUTH_HOST_PATTERNS = [
  /^accounts\.google\.com$/i,
  /^login\.microsoftonline\.com$/i,
  /^login\.live\.com$/i,
  /^login\.salesforce\.com$/i,
  /\.okta\.com$/i,
  /\.oktapreview\.com$/i,
  /^auth0\.com$/i,
  /\.auth0\.com$/i
];

export function isLeftoverAuthUrl(rawUrl) {
  try {
    const u = new URL(String(rawUrl || ""));
    if (LEFTOVER_SSO_AUTH_HOST_PATTERNS.some(re => re.test(u.hostname))) {
      return true;
    }
    if (/\/(ServiceLogin|confirmidentifier|oauth2\/v\d+\/authorize|saml2\/sso)\b/i.test(u.pathname)) {
      return true;
    }
    return false;
  } catch {
    return false;
  }
}

export async function closeLeftoverAuthTabs(browser, { audience = "external" } = {}) {
  if (!browser || typeof browser.pages !== "function") return { closedUrls: [] };
  const pages = await browser.pages();
  const closedUrls = [];
  if (audience !== "external") return { closedUrls };

  for (const p of pages) {
    const u = typeof p.url === "function" ? p.url() : "";
    if (isLeftoverAuthUrl(u)) {
      // Ensure at least one tab remains open in Chrome so the browser session stays alive
      const remaining = (await browser.pages()).length;
      if (remaining <= 1) {
        if (typeof p.goto === "function") {
          await p.goto("about:blank").catch(() => {});
        }
        closedUrls.push(u);
        break;
      }
      await p.close().catch(() => {});
      closedUrls.push(u);
    }
  }
  return { closedUrls };
}

export async function findPageByTargetUrl(
  browserOrPages,
  targetUrl,
  { matchByOriginAndPrefix = false } = {}
) {
  let target;
  try {
    target = new URL(String(targetUrl || ""));
  } catch {
    return null;
  }
  const pages = Array.isArray(browserOrPages)
    ? browserOrPages
    : browserOrPages && typeof browserOrPages.pages === "function"
      ? await browserOrPages.pages()
      : [];

  // Pass 1: exact origin + pathname match (ignores query-string instances inside SSO ?continue= URLs!)
  for (const p of pages) {
    try {
      const pu = new URL(typeof p.url === "function" ? p.url() : "");
      if (pu.origin === target.origin && pu.pathname === target.pathname) {
        return p;
      }
    } catch {}
  }

  // Pass 2: exact origin + first path segment prefix (e.g. /marketplace/*) or same origin
  for (const p of pages) {
    try {
      const pu = new URL(typeof p.url === "function" ? p.url() : "");
      if (pu.origin !== target.origin) continue;
      if (!matchByOriginAndPrefix) return p;
      const targetSeg = target.pathname.split("/").filter(Boolean)[0] || "";
      const pageSeg = pu.pathname.split("/").filter(Boolean)[0] || "";
      if (!targetSeg || targetSeg === pageSeg) {
        return p;
      }
    } catch {}
  }
  return null;
}

export async function dismissCloudAndSaasBanners(pageOrEval, { maxPasses = 4, settleMs = 350 } = {}) {
  if (!pageOrEval) return { clickedCount: 0 };
  let totalClicked = 0;
  const makeEvalForTarget = target => {
    if (!target) return null;
    if (typeof target.evaluate === "function") return fn => target.evaluate(fn);
    if (typeof target === "function") {
      return async fn => {
        const res = await target("Runtime.evaluate", {
          expression: `(${fn.toString()})()`,
          returnByValue: true
        });
        return res?.result?.value;
      };
    }
    return null;
  };
  const framesGetter =
    typeof pageOrEval.frames === "function"
      ? () => pageOrEval.frames()
      : () => [pageOrEval];

  for (let pass = 0; pass < maxPasses; pass++) {
    let passClicked = 0;
    const frames = framesGetter();
    for (const f of frames) {
      const evalFn = makeEvalForTarget(f);
      if (!evalFn) continue;
      const count = await evalFn(() => {
          function collectAll(root, list = []) {
            for (const el of root.querySelectorAll("*")) {
              list.push(el);
              if (el.shadowRoot) collectAll(el.shadowRoot, list);
            }
            return list;
          }
          const all = collectAll(document);
          let clicked = 0;

          // 1. Standard non-destructive banner / cookie / promo dismiss buttons across Cloud & SaaS UIs
          for (const el of all) {
            if (!/^(BUTTON|A)$/i.test(el.tagName || "")) continue;
            const r = el.getBoundingClientRect();
            if (r.width < 14 || r.height < 12 || r.width > 220 || r.height > 72) continue;
            const txt = (el.innerText || el.textContent || el.getAttribute("aria-label") || "")
              .replace(/\s+/g, " ")
              .trim();
            if (/^(Dismiss|OK,\s*got it|Got it|No thanks|Not now|Accept all|Accept cookies)$/i.test(txt)) {
              try {
                el.click();
                clicked++;
              } catch {}
            }
          }

          // 2. Pendo / Intercom / onboarding close icons inside floating tooltips
          for (const el of all) {
            if (!/^(BUTTON|SPAN|DIV)$/i.test(el.tagName || "")) continue;
            const idCls = `${el.id || ""} ${typeof el.className === "string" ? el.className : ""}`;
            if (/pendo-close-guide|intercom-post-close|onetrust-close-btn/i.test(idCls)) {
              try {
                el.click();
                clicked++;
              } catch {}
            }
          }
          return clicked;
        })
        .catch(() => 0);
      passClicked += Number(count || 0);
    }
    totalClicked += passClicked;
    if (passClicked === 0) break;
    await sleep(settleMs);
  }
  return { clickedCount: totalClicked };
}

export async function navigateOrReusePageCleanly(
  browser,
  targetUrl,
  {
    audience = "external",
    reuseExistingTab = true,
    matchByOriginAndPrefix = false,
    dismissBanners = true,
    waitAfterNavMs = 1200
  } = {}
) {
  await closeLeftoverAuthTabs(browser, { audience });
  let page = reuseExistingTab
    ? await findPageByTargetUrl(browser, targetUrl, { matchByOriginAndPrefix })
    : null;
  let ownsTab = false;

  if (!page) {
    page = await browser.newPage();
    ownsTab = true;
  }

  const currentUrl = typeof page.url === "function" ? page.url() : "";
  if (currentUrl === targetUrl) {
    if (typeof page.bringToFront === "function") await page.bringToFront().catch(() => {});
    if (typeof page.evaluate === "function") {
      await page.evaluate(() => window.scrollTo(0, 0)).catch(() => {});
    }
  } else {
    await page.goto(targetUrl, { waitUntil: "domcontentloaded", timeout: 45000 });
    if (typeof page.bringToFront === "function") await page.bringToFront().catch(() => {});
    if (waitAfterNavMs > 0) await sleep(waitAfterNavMs);
  }

  if (dismissBanners) {
    await dismissCloudAndSaasBanners(page);
  }
  return { page, ownsTab, reusedInPlace: currentUrl === targetUrl };
}
