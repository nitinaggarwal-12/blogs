#!/usr/bin/env node
/**
 * Combinatorial UI, Interactive Control, Network/CSP, Security-Header & Multi-Viewport Gate.
 *
 * Designed to run fast (~15-25s) in BOTH GitHub Actions CI (.github/workflows/ci.yml)
 * and pre-deploy (scripts/deploy_ge_blogs_cloudrun.py) so runtime JS crashes,
 * blank views, HTTP 404/500s, CSP console errors, and mobile/tablet overflows can
 * NEVER reach production.
 */
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import puppeteer from 'puppeteer-core';

const ROOT_DIR = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const PORT = Number(process.env.GATE_PORT || (18220 + Math.floor(Math.random() * 500)));
const BASE_URL = `http://127.0.0.1:${PORT}`;

function findChromeExecutable() {
  const candidates = [
    process.env.CHROME_PATH,
    '/usr/bin/google-chrome',
    '/usr/bin/google-chrome-stable',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
  ].filter(Boolean);
  for (const c of candidates) {
    if (fs.existsSync(c)) return c;
  }
  throw new Error('No headless Chrome/Chromium executable found (set CHROME_PATH if custom).');
}

async function waitForServer(url, timeoutMs = 20000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const res = await fetch(`${url}/api/health`);
      if (res.ok) return;
    } catch (_) {}
    await new Promise((r) => setTimeout(r, 250));
  }
  throw new Error(`Timed out waiting for ${url}/api/health`);
}

async function main() {
  const srv = spawn('python3', ['-B', 'server.py', '--port', String(PORT)], {
    cwd: ROOT_DIR,
    env: { ...process.env, GEAP_DISABLE_GCS_SYNC: '1', PYTHONDONTWRITEBYTECODE: '1' },
    stdio: 'ignore',
  });

  let browser;
  const failures = [];
  const pageErrors = [];
  const consoleErrors = [];
  const httpErrors = [];

  try {
    await waitForServer(BASE_URL);

    // 1. Verify all 6 mandatory HTTP security headers on `/`
    const rootRes = await fetch(`${BASE_URL}/`);
    const requiredHeaders = [
      'x-content-type-options',
      'x-frame-options',
      'referrer-policy',
      'permissions-policy',
      'strict-transport-security',
      'content-security-policy',
    ];
    for (const h of requiredHeaders) {
      if (!rootRes.headers.get(h)) {
        failures.push(`Missing HTTP security header on /: ${h}`);
      }
    }

    browser = await puppeteer.launch({
      executablePath: findChromeExecutable(),
      headless: 'new',
      args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage'],
    });
    const page = await browser.newPage();
    await page.setViewport({ width: 1440, height: 900 });

    let ctx = 'init';
    page.on('pageerror', (err) => {
      pageErrors.push({ ctx, message: err.message, stack: (err.stack || '').split('\n').slice(0, 4).join(' | ') });
    });
    page.on('console', (msg) => {
      if (msg.type() === 'error') {
        const txt = msg.text();
        // External third-party iframe embeds (embed.diagrams.net / docs.google.com) can fail in offline sandboxes
        if (txt.includes('embed.diagrams.net') || txt.includes('docs.google.com') || txt.includes('accounts.google.com')) {
          return;
        }
        consoleErrors.push({ ctx, text: txt });
      }
    });
    page.on('response', (res) => {
      const url = res.url();
      if (url.startsWith(BASE_URL) && res.status() >= 400) {
        httpErrors.push({ ctx, status: res.status(), url });
      }
    });

    // 2. Combinatorial route + every visible <select> <option> sweep
    const desktopRoutes = [
      '/',
      '/?tab=patterns&ws=WS1',
      '/?tab=patterns&ws=WS2',
      '/?tab=patterns&ws=WS3',
      '/?tab=patterns&ws=WS4',
      '/?tab=patterns&ws=WS5',
      '/?tab=diagrams',
      '/?tab=screenshots',
      '/?tab=changelog',
      '/?tab=decision',
      '/blogs/ws1/diagrams',
      '/blogs/ws3/diagrams',
      '/blogs/ws3/screenshots',
      '/catalog',
      '/create-blog',
    ];

    let totalOptionsChecked = 0;
    for (const rt of desktopRoutes) {
      ctx = `desktop:${rt}`;
      await page.goto(`${BASE_URL}${rt}`, { waitUntil: 'networkidle2', timeout: 25000 });
      await new Promise((r) => setTimeout(r, 200));

      const selects = await page.evaluate(() => {
        return Array.from(document.querySelectorAll('select')).map((s) => ({
          id: s.id,
          visible: s.offsetParent !== null,
          options: Array.from(s.options).map((o) => o.value),
        }));
      });

      for (const sel of selects) {
        if (!sel.id || !sel.visible) continue;
        // Skip selecting all 67 diagram IDs if an atlas dropdown has >35 options; sample 12 + first/last
        const opts = sel.options.length > 35
          ? [...sel.options.slice(0, 6), ...sel.options.slice(-6)]
          : sel.options;
        for (const val of opts) {
          ctx = `desktop:${rt} select:#${sel.id} val:${val}`;
          totalOptionsChecked++;
          await page.select(`#${sel.id}`, val);
          await new Promise((r) => setTimeout(r, 80));

          // Overview VIEW:* non-blank stage invariant
          if (rt === '/' && sel.id === 'ov-workstream-select' && val.startsWith('VIEW:')) {
            const st = await page.evaluate(() => {
              const el = document.getElementById('ov-stage-canvas');
              return {
                h: el ? Math.round(el.getBoundingClientRect().height) : 0,
                txtLen: el ? (el.innerText || '').trim().length : 0,
              };
            });
            if (st.h < 200 || st.txtLen < 80) {
              failures.push(`Blank overview stage on ${val}: height=${st.h}, textLen=${st.txtLen}`);
            }
          }
        }
      }
    }

    // 3. Dedicated `/drawio/<id>` Hybrid, Edit & Animated GIF runtime verification
    for (const drawioRt of [
      '/drawio/s00-compendium-master-cover?compSlide=1&mode=edit',
      '/drawio/ws3-pattern-b-silo?mode=hybrid',
      '/drawio/ws3-pattern-b-silo?mode=anim',
    ]) {
      ctx = `drawio:${drawioRt}`;
      await page.goto(`${BASE_URL}${drawioRt}`, { waitUntil: 'networkidle2', timeout: 25000 });
      await new Promise((r) => setTimeout(r, 250));
      if (drawioRt.includes('mode=hybrid')) {
        for (const sid of ['hSt0', 'hSt1', 'hSt2', 'hSt3']) {
          ctx = `drawio:${drawioRt} click:#${sid}`;
          await page.click(`#${sid}`);
          await new Promise((r) => setTimeout(r, 80));
        }
        const svgCount = await page.evaluate(() => document.querySelectorAll('#hybridStage svg').length);
        if (svgCount < 1) failures.push(`Missing rendered SVG in #hybridStage on ${drawioRt}`);
      }
      if (drawioRt.includes('mode=anim')) {
        const imgOk = await page.evaluate(() => {
          const img = document.getElementById('animStageImg');
          return Boolean(img && img.complete && img.naturalWidth >= 400);
        });
        if (!imgOk) failures.push(`Animated GIF did not load cleanly on ${drawioRt}`);
      }
    }

    // 3B. Verify bare /create-blog shows the Interactive Outline & Diagram Planner (not auto-selected saved blog)
    ctx = 'create-blog:bare-planner-default';
    await page.goto(`${BASE_URL}/create-blog`, { waitUntil: 'networkidle2', timeout: 25000 });
    await new Promise((r) => setTimeout(r, 350));
    const cbState = await page.evaluate(() => {
      const empty = document.getElementById('empty-state');
      const active = document.getElementById('active-blog-view');
      return {
        url: window.location.href,
        plannerVisible: Boolean(empty && !empty.classList.contains('hidden')),
        activeHidden: Boolean(active && active.classList.contains('hidden')),
      };
    });
    if (!cbState.plannerVisible || !cbState.activeHidden || cbState.url.includes('slug=')) {
      failures.push(`Bare /create-blog did not stay on Outline Planner: ${JSON.stringify(cbState)}`);
    }

    // 4. Multi-Viewport Responsive Gate (Mobile 390x844 + Tablet 834x1194) across all 7 primary routes
    const responsiveRoutes = [
      '/',
      '/?tab=patterns&ws=WS3',
      '/?tab=diagrams',
      '/?tab=screenshots',
      '/blogs/ws3/diagrams',
      '/blogs/ws3/screenshots',
      '/catalog',
      '/create-blog',
    ];
    for (const vp of [
      { name: 'mobile-390', width: 390, height: 844 },
      { name: 'tablet-834', width: 834, height: 1194 },
    ]) {
      await page.setViewport({ width: vp.width, height: vp.height });
      for (const rt of responsiveRoutes) {
        ctx = `${vp.name}:${rt}`;
        await page.goto(`${BASE_URL}${rt}`, { waitUntil: 'networkidle2', timeout: 25000 });
        await new Promise((r) => setTimeout(r, 150));
        const docOverflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
        if (docOverflow > 4) {
          failures.push(`Horizontal viewport overflow on ${vp.name} ${rt}: +${docOverflow}px`);
        }
      }
    }

    if (pageErrors.length > 0) {
      failures.push(`Uncaught pageerror(s): ${JSON.stringify(pageErrors)}`);
    }
    if (consoleErrors.length > 0) {
      failures.push(`Console error(s): ${JSON.stringify(consoleErrors)}`);
    }
    if (httpErrors.length > 0) {
      failures.push(`First-party HTTP >= 400 error(s): ${JSON.stringify(httpErrors)}`);
    }

    if (failures.length > 0) {
      console.error('❌ COMBINATORIAL UI, NETWORK & RESPONSIVE GATE FAILED:');
      for (const f of failures) console.error('  -', f);
      process.exitCode = 1;
    } else {
      console.log(
        `✅ COMBINATORIAL UI, NETWORK & RESPONSIVE GATE PASSED: ` +
          `${desktopRoutes.length} routes, ${totalOptionsChecked} <select> options, 3 /drawio/* modes, ` +
          `14 mobile/tablet viewports, 6/6 security headers, 0 pageerror, 0 console.error, 0 HTTP>=400.`
      );
    }
  } finally {
    if (browser) await browser.close().catch(() => {});
    srv.kill('SIGTERM');
  }
}

main().catch((err) => {
  console.error('❌ Gate runner crashed:', err);
  process.exit(1);
});
