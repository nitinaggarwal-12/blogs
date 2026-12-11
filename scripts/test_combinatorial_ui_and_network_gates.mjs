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
      '/hub',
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
      '/landing',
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
          if (rt === '/hub' && sel.id === 'ov-workstream-select' && val.startsWith('VIEW:')) {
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
      '/drawio/pattern-b-sovereign-silo?mode=hybrid',
      '/drawio/pattern-b-sovereign-silo?mode=anim',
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
        const badDrawioOpts = await page.evaluate(() => {
          const sel = document.getElementById('all50Select');
          if (!sel) return [];
          return [...sel.options].map((o) => o.textContent || '').filter((t) => /Ext #-/.test(t) || /\/28\]/.test(t));
        });
        if (badDrawioOpts.length) failures.push(`Invalid Ext badge(s) in /drawio dropdown: ${JSON.stringify(badDrawioOpts.slice(0, 5))}`);
      }
      if (drawioRt.includes('mode=anim')) {
        const imgOk = await page.evaluate(() => {
          const img = document.getElementById('animStageImg');
          return Boolean(img && img.complete && img.naturalWidth >= 400);
        });
        if (!imgOk) failures.push(`Animated GIF did not load cleanly on ${drawioRt}`);
      }
    }

    // 3A. Verify deep-link & non-negative Ext #01/29..29/29 badges on extended diagram sharing core slideNumber=30
    ctx = 'atlas:ext-deeplink-ws4-swimlane';
    await page.goto(`${BASE_URL}/?tab=diagrams&diagram=pattern-c-live-tier-promotion-swimlane`, { waitUntil: 'networkidle2', timeout: 25000 });
    await new Promise((r) => setTimeout(r, 250));
    const atlasExtCheck = await page.evaluate(() => {
      const stage = document.getElementById('atlas-single-slide-stage');
      const sel = document.getElementById('atlas-slide-select');
      const opts = sel ? [...sel.options].map((o) => o.textContent || '') : [];
      const badOpts = opts.filter((t) => /Ext #-/.test(t) || /\/28\]/.test(t));
      return {
        diagramId: stage ? stage.getAttribute('data-diagram-id') : '',
        optCount: opts.length,
        badOpts: badOpts.slice(0, 5),
      };
    });
    if (atlasExtCheck.diagramId !== 'pattern-c-live-tier-promotion-swimlane' || atlasExtCheck.badOpts.length > 0) {
      failures.push(`Atlas extended diagram deep-link / badge invariant failed: ${JSON.stringify(atlasExtCheck)}`);
    }

    // 3B. Verify 3-Mode /create-blog UX:
    //   (a) Bare /create-blog -> Create Mode (composer visible + Outline & Diagram Planner visible)
    //   (b) ?slug=<dmta> -> Read Mode (composer auto-collapsed full-width + vN History pill visible)
    //   (c) ?slug=<dmta>&edit=1 -> Edit Mode (unified 2-tab Edit & Save v(N+1) panel open)
    ctx = 'create-blog:bare-planner-default';
    await page.goto(`${BASE_URL}/create-blog`, { waitUntil: 'networkidle2', timeout: 25000 });
    await new Promise((r) => setTimeout(r, 350));
    const cbState = await page.evaluate(() => {
      const empty = document.getElementById('empty-state');
      const active = document.getElementById('active-blog-view');
      const shell = document.querySelector('main.shell');
      const catOpts = document.querySelectorAll('#inp-category option').length;
      return {
        url: window.location.href,
        catOpts,
        sidebarVisible: Boolean(shell && !shell.classList.contains('shell-collapsed')),
        plannerVisible: Boolean(empty && !empty.classList.contains('hidden')),
        activeHidden: Boolean(active && active.classList.contains('hidden')),
        brandTitle: document.getElementById('studio-brand-title')?.textContent?.trim() || '',
        brandBadge: document.getElementById('studio-brand-badge')?.textContent?.trim() || '',
      };
    });
    if (!cbState.plannerVisible || !cbState.activeHidden || !cbState.sidebarVisible || cbState.url.includes('slug=') || cbState.catOpts !== 13 || cbState.brandTitle !== 'Create Blog' || cbState.brandBadge !== 'Live Gemini Studio') {
      failures.push(`Bare /create-blog Create Mode invariant failed: ${JSON.stringify(cbState)}`);
    }

    const catApi = await (await fetch(`${BASE_URL}/api/create-blog/blogs`)).json();
    const firstSlug = (catApi.blogs || [])[0]?.slug;
    if (firstSlug) {
      ctx = `create-blog:read-mode:${firstSlug}`;
      await page.goto(`${BASE_URL}/create-blog?slug=${encodeURIComponent(firstSlug)}`, { waitUntil: 'networkidle2', timeout: 25000 });
      await page.waitForSelector('#active-blog-view:not(.hidden) #hero-version-menu', { timeout: 10000 });
      const readState = await page.evaluate(() => {
        const shell = document.querySelector('main.shell');
        const active = document.getElementById('active-blog-view');
        const verMenu = document.getElementById('hero-version-menu');
        const brandTitle = document.getElementById('studio-brand-title')?.textContent?.trim() || '';
        const brandMark = document.getElementById('studio-brand-mark')?.textContent?.trim() || '';
        const sbLabel = document.getElementById('btn-toggle-sidebar')?.textContent?.trim() || '';
        const docTitle = document.title || '';
        return {
          sidebarCollapsed: Boolean(shell && shell.classList.contains('shell-collapsed')),
          activeVisible: Boolean(active && !active.classList.contains('hidden')),
          hasVersionMenu: Boolean(verMenu),
          brandTitle,
          brandMark,
          sbLabel,
          docTitleHasSuffix: docTitle.includes('Google Cloud Architecture Guides') && !docTitle.startsWith('Create Blog'),
        };
      });
      if (!readState.sidebarCollapsed || !readState.activeVisible || !readState.hasVersionMenu || readState.brandTitle !== 'Architecture Blog' || readState.brandMark !== 'GC' || readState.sbLabel !== 'Show Library' || !readState.docTitleHasSuffix) {
        failures.push(`Read Mode invariant failed for ${firstSlug}: ${JSON.stringify(readState)}`);
      }

      ctx = `create-blog:edit-mode:${firstSlug}`;
      await page.goto(`${BASE_URL}/create-blog?slug=${encodeURIComponent(firstSlug)}&edit=1`, { waitUntil: 'networkidle2', timeout: 25000 });
      await page.waitForSelector('#iterate-drawer:not(.hidden) #btn-edit-tab-direct', { timeout: 10000 });
      const editState = await page.evaluate(() => {
        const drawer = document.getElementById('iterate-drawer');
        return {
          drawerOpen: Boolean(drawer && !drawer.classList.contains('hidden')),
          hasAiTab: Boolean(document.getElementById('btn-edit-tab-ai')),
          hasDirectTab: Boolean(document.getElementById('btn-edit-tab-direct')),
          brandTitle: document.getElementById('studio-brand-title')?.textContent?.trim() || '',
          brandMark: document.getElementById('studio-brand-mark')?.textContent?.trim() || '',
          docTitleStartsEditing: (document.title || '').startsWith('Editing: '),
        };
      });
      if (!editState.drawerOpen || !editState.hasAiTab || !editState.hasDirectTab || editState.brandTitle !== 'Edit Blog' || editState.brandMark !== 'ED' || !editState.docTitleStartsEditing) {
        failures.push(`Edit Mode invariant failed for ${firstSlug}: ${JSON.stringify(editState)}`);
      }
      await page.click('#btn-edit-tab-direct');
      await new Promise((r) => setTimeout(r, 120));
      const directState = await page.evaluate(() => ({
        hasSaveBtn: Boolean(document.getElementById('btn-save-direct-version')),
        titleLen: (document.getElementById('direct-edit-title')?.value || '').trim().length,
        summaryLen: (document.getElementById('direct-edit-summary')?.value || '').trim().length,
      }));
      if (!directState.hasSaveBtn || directState.titleLen < 5 || directState.summaryLen < 20) {
        failures.push(`Direct Content Edit tab failed to pre-fill fields for ${firstSlug}: ${JSON.stringify(directState)}`);
      }
      // No-op save guard: clicking Save without editing should show hint and NOT fire mutation POST
      await page.click('#btn-save-direct-version');
      await new Promise((r) => setTimeout(r, 100));
      const noopMsg = await page.evaluate(() => document.getElementById('iterate-drawer')?.textContent || '');
      if (!noopMsg.includes('No changes detected')) {
        failures.push(`Direct Content Edit no-op guard missing for ${firstSlug}`);
      }
      // Closing Edit drawer must strip ?edit=1 from URL & flip header back to Architecture Blog
      await page.click('#btn-toggle-iterate');
      await new Promise((r) => setTimeout(r, 120));
      const closedState = await page.evaluate(() => ({
        url: window.location.href,
        brandTitle: document.getElementById('studio-brand-title')?.textContent?.trim() || '',
      }));
      if (closedState.url.includes('edit=1') || closedState.brandTitle !== 'Architecture Blog') {
        failures.push(`Closing Edit drawer failed URL/header sync: ${JSON.stringify(closedState)}`);
      }
      // SSR initial-paint header must match Read / Edit mode (zero Create Blog flash)
      const ssrRead = await (await fetch(`${BASE_URL}/create-blog?slug=${encodeURIComponent(firstSlug)}`)).text();
      const ssrEdit = await (await fetch(`${BASE_URL}/create-blog?slug=${encodeURIComponent(firstSlug)}&edit=1`)).text();
      if (!ssrRead.includes('<span id="studio-brand-title">Architecture Blog</span>')) {
        failures.push(`SSR ?slug= flashed static Create Blog header`);
      }
      if (!ssrEdit.includes('<span id="studio-brand-title">Edit Blog</span>')) {
        failures.push(`SSR ?slug=&edit=1 did not pre-render Edit Blog header`);
      }
      // + New Blog pushes history and browser Back restores the blog via popstate
      await page.click('#btn-new-blog-planner');
      await new Promise((r) => setTimeout(r, 150));
      await page.goBack();
      await page.waitForSelector('#active-blog-view:not(.hidden)', { timeout: 10000 });
      const backState = await page.evaluate(() => ({
        url: window.location.href,
        brandTitle: document.getElementById('studio-brand-title')?.textContent?.trim() || '',
        activeVisible: Boolean(document.getElementById('active-blog-view') && !document.getElementById('active-blog-view').classList.contains('hidden')),
      }));
      if (!backState.url.includes('slug=') || !backState.activeVisible || backState.brandTitle !== 'Architecture Blog') {
        failures.push(`Browser Back popstate failed on /create-blog: ${JSON.stringify(backState)}`);
      }
      // Missing/deleted ?slug= must show clear notice banner instead of silent drop
      ctx = 'create-blog:missing-slug-notice';
      await page.goto(`${BASE_URL}/create-blog?slug=missing-deleted-slug-999`, { waitUntil: 'networkidle2', timeout: 25000 });
      await page.waitForFunction(() => (document.getElementById('composer-msg')?.textContent || '').includes('missing-deleted-slug-999'), { timeout: 10000 });
      const missingBanner = await page.evaluate(() => document.getElementById('composer-msg')?.textContent?.trim() || '');
      if (!missingBanner.includes('missing-deleted-slug-999') || !missingBanner.toLowerCase().includes('not found')) {
        failures.push(`Missing ?slug= did not display not-found banner: ${JSON.stringify(missingBanner)}`);
      }
    }

    // 4. Multi-Viewport Responsive Gate (Mobile 390x844 + Tablet 834x1194) across all 7 primary routes
    const responsiveRoutes = [
      '/',
      '/hub',
      '/?tab=patterns&ws=WS3',
      '/?tab=diagrams',
      '/?tab=screenshots',
      '/blogs/ws3/diagrams',
      '/blogs/ws3/screenshots',
      '/landing',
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
          `${responsiveRoutes.length * 2} mobile/tablet viewports, 6/6 security headers, 0 pageerror, 0 console.error, 0 HTTP>=400.`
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
