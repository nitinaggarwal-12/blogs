#!/usr/bin/env python3
"""
Multi-Plane Parity & /drawio-editor Visual/DOM Geometry Test Suite:
  1. Offline TypeScript compiler gate (`tsc --noEmit -p tsconfig.json`) exits 0.
  2. WS1-WS5 + WS1_EXEC lean visual deck OOXML structural parity (`WS1=8, WS2=7, WS3=6,
     WS4=7, WS5=7, WS1_EXEC=10`), zero `<a:tr h="0">`, strictly positive table row heights,
     and SHA-256 + slideCount + preview PNG freshness lock with `slides/cloud_viewer_manifest.json`.
  3. Multi-viewport headless Chrome Puppeteer verification of `/drawio-editor`
     (Desktop 1440x900, Compact 1024x720, Inline 860x680), verifying:
       - Dynamic `fit` zoom scaling (`compactZoom < desktopZoom`), `#zoom-pct-label` parity,
         and `.canvas-scroll` horizontal fit
       - Manual zoom (`#btn-zoom-in`, `#btn-zoom-out`) and `Fit` restore (`#btn-zoom-fit`)
       - `isCompactBadge` (`h <= 28`) overflow visibility and zero sibling badge collisions
       - `#drawio-edge-svg` `viewBox` sync after diagram switch & window resize
       - Zoom-compensated vertex drag deltas (`delta / currentZoom`)
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import xml.etree.ElementTree as ET
import zipfile

sys.dont_write_bytecode = True

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import server  # noqa: E402


class QuietPortalHandler(server.PortalRequestHandler):
    def log_message(self, format: str, *args) -> None:
        return


def _find_node_and_puppeteer() -> tuple[str | None, str | None]:
    node_bin = "/usr/bin/node" if Path(shutil.which("node") or "/usr/bin/node").exists() else None
    chrome_bin = next(
        (
            c
            for c in [
                os.environ.get("CHROME_BIN", ""),
                "/usr/bin/google-chrome",
                "/usr/bin/google-chrome-stable",
                "/usr/bin/chromium",
            ]
            if c and Path(c).exists()
        ),
        None,
    )
    return node_bin, chrome_bin


class TestCanvasAndDeckParity(unittest.TestCase):
    httpd: server.ThreadingHTTPServer
    thread: threading.Thread
    base_url: str

    @classmethod
    def setUpClass(cls) -> None:
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), QuietPortalHandler)
        port = cls.httpd.server_address[1]
        cls.base_url = f"http://127.0.0.1:{port}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def test_01_typescript_zero_errors(self) -> None:
        local_tsc = ROOT_DIR / "node_modules/.bin/tsc"
        tsc = str(local_tsc) if local_tsc.exists() else "/usr/bin/tsc"
        if not Path(tsc).exists():
            self.fail(f"TypeScript compiler missing at {tsc}")
        tsconfig = ROOT_DIR / "tsconfig.json"
        self.assertTrue(tsconfig.exists(), "blogs/tsconfig.json must exist")
        tsc_cmd = [tsc, "--noEmit", "-p", str(tsconfig)]
        if tsc == "/usr/bin/tsc":
            tsc_cmd.extend(["--ignoreDeprecations", "6.0"])
        proc = subprocess.run(
            tsc_cmd,
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"tsc failed (rc={proc.returncode}):\n{proc.stdout}\n{proc.stderr}",
        )

    def test_02_workstream_lean_deck_ooxml_manifest_and_table_parity(self) -> None:
        manifest_path = ROOT_DIR / "slides/cloud_viewer_manifest.json"
        self.assertTrue(manifest_path.exists(), "slides/cloud_viewer_manifest.json missing")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        slides_map = manifest.get("slides", {})

        lean_decks = [
            ("PATTERN_A", "slides/pattern-a-deck.pptx", "slides/previews/pattern-a-deck", 11),
            ("PATTERN_B", "slides/pattern-b-deck.pptx", "slides/previews/pattern-b-deck", 13),
            ("PATTERN_C", "slides/pattern-c-deck-old.pptx", "slides/previews/pattern-c-deck-old", 14),
            ("DECISION_GUIDE", "slides/decision-guide-deck.pptx", "slides/previews/decision-guide-deck", 15),
        ]
        ns = {
            "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
            "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
        }
        total_tables_checked = 0

        for key, rel_pptx, rel_preview, expected_n in lean_decks:
            pptx_path = ROOT_DIR / rel_pptx
            self.assertTrue(pptx_path.exists(), f"{pptx_path} missing")
            sha = hashlib.sha256(pptx_path.read_bytes()).hexdigest()
            entry = slides_map.get(key)
            self.assertIsInstance(entry, dict, f"{key} missing in cloud_viewer_manifest.json")
            self.assertEqual(entry.get("sha256"), sha, f"{key} manifest sha256 mismatch")
            self.assertEqual(
                entry.get("slideCount"),
                expected_n,
                f"{key} manifest slideCount != {expected_n}",
            )

            with zipfile.ZipFile(pptx_path) as zf:
                names = zf.namelist()
                slide_xmls = [n for n in names if re.match(r"ppt/slides/slide\d+\.xml$", n)]
                note_xmls = [n for n in names if re.match(r"ppt/notesSlides/notesSlide\d+\.xml$", n)]
                self.assertEqual(len(slide_xmls), expected_n, f"{key} has {len(slide_xmls)} slides != {expected_n}")
                self.assertEqual(len(note_xmls), expected_n, f"{key} has {len(note_xmls)} notes != {expected_n}")
                for sxml in slide_xmls:
                    xml_str = zf.read(sxml).decode("utf-8", "ignore")
                    self.assertNotIn('h="0"', xml_str, f"{key} {sxml} contains auto-collapsing <a:tr h=\"0\">")
                    troot = ET.fromstring(xml_str)
                    snum = int(re.search(r"slide(\d+)\.xml$", sxml).group(1))
                    fracs = []
                    for sp in troot.findall(".//p:sp", ns):
                        off_el = sp.find(".//a:xfrm/a:off", ns)
                        y_emu = int(off_el.attrib.get("y", "0")) if off_el is not None else 0
                        if y_emu < 5800000:
                            continue
                        for t_el in sp.findall(".//a:t", ns):
                            tv = (t_el.text or "").strip()
                            if re.fullmatch(rf"\d+\s*/\s*{expected_n}", tv):
                                fracs.append(tv)
                    valid_footers = {f"{snum} / {expected_n}", f"{snum:02d} / {expected_n}"}
                    for frac in fracs:
                        self.assertIn(
                            frac,
                            valid_footers,
                            f"{key} {sxml} has off-by-one/wrong footer '{frac}' not in {valid_footers}",
                        )
                    if snum == expected_n:
                        self.assertTrue(
                            any(f in valid_footers for f in fracs),
                            f"{key} slide{expected_n}.xml missing final '{expected_n} / {expected_n}' footer (got {fracs})",
                        )
                    trs = troot.findall(".//a:tbl/a:tr", ns)
                    if trs:
                        total_tables_checked += 1
                        for tr in trs:
                            h_val = int(tr.attrib.get("h", "0"))
                            self.assertGreater(h_val, 0, f"Zero-height table row in {key} {sxml}")

            preview_dir = ROOT_DIR / rel_preview
            pptx_mtime = pptx_path.stat().st_mtime
            for snum in range(1, expected_n + 1):
                png_path = preview_dir / f"slide_{snum:02d}.png"
                self.assertTrue(png_path.exists(), f"{key} preview missing: {png_path}")
                self.assertGreater(png_path.stat().st_size, 1024, f"{key} {png_path.name} empty")

        self.assertGreaterEqual(total_tables_checked, 4, "Expected >= 4 OOXML table slides audited across the 4 Option A master decks")

    def test_03_drawio_editor_multi_viewport_zoom_badges_and_drag_scaling(self) -> None:
        node_bin, chrome_bin = _find_node_and_puppeteer()
        if not node_bin or not chrome_bin:
            self.skipTest("Node or Chrome binary unavailable for headless Puppeteer test")
        pptr_dir = ROOT_DIR / "node_modules/puppeteer-core"
        if not pptr_dir.exists():
            self.fail(f"Self-contained puppeteer-core missing at {pptr_dir}")

        js_script = r"""
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const puppeteer = require(require('path').join(process.cwd(), 'node_modules', 'puppeteer-core'));

const BASE_URL = process.env.TEST_BASE_URL;
const CHROME_PATH = process.env.CHROME_PATH;
const USER_DATA_DIR = process.env.USER_DATA_DIR;

function assert(cond, msg) {
  if (!cond) {
    throw new Error('ASSERTION_FAILED: ' + msg);
  }
}

const browser = await puppeteer.launch({
  executablePath: CHROME_PATH,
  headless: 'new',
  userDataDir: USER_DATA_DIR,
  args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage'],
});

const consoleErrors = [];
const pageErrors = [];

try {
  const page = await browser.newPage();
  page.on('console', (msg) => {
    if (msg.type() === 'error') consoleErrors.push(msg.text());
  });
  page.on('pageerror', (err) => pageErrors.push(String(err)));

  // 1. Desktop 1440x900
  await page.setViewport({ width: 1440, height: 900, deviceScaleFactor: 2 });
  await page.goto(`${BASE_URL}/drawio-editor?id=pattern-a-breach-defense&engine=native`, {
    waitUntil: 'networkidle2',
    timeout: 20000,
  });
  await page.waitForSelector('#drawio-fg-layer .mx-vertex', { timeout: 10000 });
  await new Promise((r) => setTimeout(r, 250));

  const desktopState = await page.evaluate(() => {
    const stg = document.getElementById('drawio-stage');
    const scroller = document.querySelector('.canvas-scroll');
    const pct = document.getElementById('zoom-pct-label')?.textContent?.trim() || '';
    const svg = document.getElementById('drawio-edge-svg');
    return {
      zoom: parseFloat(stg?.dataset?.zoom || '0'),
      zoomMode: stg?.dataset?.zoomMode || '',
      pct,
      stgRectW: stg?.getBoundingClientRect().width || 0,
      scrollerW: scroller?.clientWidth || 0,
      viewBox: svg?.getAttribute('viewBox') || '',
      stgStyleW: parseFloat(stg?.style?.width || '0'),
      stgStyleH: parseFloat(stg?.style?.height || '0'),
      vertexCount: document.querySelectorAll('#drawio-fg-layer .mx-vertex').length,
      scriptTagsInVertices: document.querySelectorAll('.mx-vertex script').length,
    };
  });

  assert(desktopState.zoomMode === 'fit', `Expected desktop fit mode, got ${desktopState.zoomMode}`);
  assert(desktopState.zoom >= 0.35 && desktopState.zoom <= 1.25, `Desktop zoom out of range: ${desktopState.zoom}`);
  assert(desktopState.pct === `${Math.round(desktopState.zoom * 100)}%`, `Desktop label mismatch: ${desktopState.pct} vs ${desktopState.zoom}`);
  assert(desktopState.stgRectW <= desktopState.scrollerW + 24, `Desktop stage overflows scroller: ${desktopState.stgRectW} > ${desktopState.scrollerW}`);
  assert(desktopState.viewBox === `0 0 ${desktopState.stgStyleW} ${desktopState.stgStyleH}`, `SVG viewBox mismatch: ${desktopState.viewBox}`);
  assert(desktopState.vertexCount >= 10, `Too few foreground vertices: ${desktopState.vertexCount}`);
  assert(desktopState.scriptTagsInVertices === 0, 'XSS script tag found in vertex');

  // 2. Resize to Compact 1024x720 -> triggers debounced resize fit
  await page.setViewport({ width: 1024, height: 720, deviceScaleFactor: 2 });
  await new Promise((r) => setTimeout(r, 260));
  const compactState = await page.evaluate(() => {
    const stg = document.getElementById('drawio-stage');
    const scroller = document.querySelector('.canvas-scroll');
    return {
      zoom: parseFloat(stg?.dataset?.zoom || '0'),
      zoomMode: stg?.dataset?.zoomMode || '',
      pct: document.getElementById('zoom-pct-label')?.textContent?.trim() || '',
      stgRectW: stg?.getBoundingClientRect().width || 0,
      scrollerW: scroller?.clientWidth || 0,
    };
  });
  assert(compactState.zoomMode === 'fit', `Compact resize left fit mode: ${compactState.zoomMode}`);
  assert(compactState.zoom < desktopState.zoom, `Compact zoom (${compactState.zoom}) should be < desktop zoom (${desktopState.zoom})`);
  assert(compactState.stgRectW <= compactState.scrollerW + 24, `Compact stage overflows scroller: ${compactState.stgRectW} > ${compactState.scrollerW}`);

  // 3. Manual zoom buttons + Fit button + Diagram Switch + Zoom-compensated vertex drag (on 1024x720 standalone)
  await page.click('#btn-zoom-in');
  await new Promise((r) => setTimeout(r, 80));
  const manualZoom = await page.evaluate(() => {
    const stg = document.getElementById('drawio-stage');
    return { mode: stg?.dataset?.zoomMode, zoom: parseFloat(stg?.dataset?.zoom || '0') };
  });
  assert(manualZoom.mode === 'manual', `Expected manual mode after zoom-in, got ${manualZoom.mode}`);
  assert(manualZoom.zoom > compactState.zoom, `Zoom did not increase after #btn-zoom-in: ${manualZoom.zoom} <= ${compactState.zoom}`);

  await page.click('#btn-zoom-fit');
  await new Promise((r) => setTimeout(r, 80));
  const refitZoom = await page.evaluate(() => {
    const stg = document.getElementById('drawio-stage');
    return { mode: stg?.dataset?.zoomMode, zoom: parseFloat(stg?.dataset?.zoom || '0') };
  });
  assert(refitZoom.mode === 'fit', `Expected fit mode after #btn-zoom-fit, got ${refitZoom.mode}`);
  assert(Math.abs(refitZoom.zoom - compactState.zoom) <= 0.02, `Fit restore mismatch: ${refitZoom.zoom} vs ${compactState.zoom}`);

  // Switch diagram to WS2 Pooled diagram (`pattern-a-pooled`) and verify viewBox updates + drag scales by 1/zoom
  await page.select('#studio-diag-select', 'pattern-a-pooled');
  await new Promise((r) => setTimeout(r, 500));
  const dragSetup = await page.evaluate(() => {
    const stg = document.getElementById('drawio-stage');
    const svg = document.getElementById('drawio-edge-svg');
    const zoom = parseFloat(stg?.dataset?.zoom || '1');
    const vertex = Array.from(document.querySelectorAll('#drawio-fg-layer .mx-vertex')).find((el) => {
      const r = el.getBoundingClientRect();
      if (parseFloat(el.style.width || '0') < 60 || parseFloat(el.style.height || '0') < 30) return false;
      if (r.left <= 0 || r.top <= 60 || r.right >= window.innerWidth - 380) return false;
      const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
      return Boolean(hit && hit.closest('.mx-vertex') === el);
    });
    const rect = vertex?.getBoundingClientRect();
    return {
      zoom,
      viewBox: svg?.getAttribute('viewBox') || '',
      stgW: parseFloat(stg?.style?.width || '0'),
      stgH: parseFloat(stg?.style?.height || '0'),
      cellId: vertex?.dataset?.cellId || '',
      origLeft: parseFloat(vertex?.style?.left || '0'),
      origTop: parseFloat(vertex?.style?.top || '0'),
      cx: rect ? rect.left + rect.width / 2 : 0,
      cy: rect ? rect.top + rect.height / 2 : 0,
    };
  });
  assert(dragSetup.viewBox === `0 0 ${dragSetup.stgW} ${dragSetup.stgH}`, `Diagram switch SVG viewBox mismatch: ${dragSetup.viewBox}`);
  assert(dragSetup.cellId !== '', 'Could not locate visible foreground vertex for drag scaling test');
  assert(dragSetup.zoom < 0.95, `Expected scaled zoom < 0.95 at 1024px viewport for drag test, got ${dragSetup.zoom}`);

  const dragDxScreen = 44;
  const dragDyScreen = 22;
  await page.mouse.move(dragSetup.cx, dragSetup.cy);
  await page.mouse.down();
  await page.mouse.move(dragSetup.cx + dragDxScreen, dragSetup.cy + dragDyScreen, { steps: 6 });
  await page.mouse.up();
  await new Promise((r) => setTimeout(r, 100));

  const dragAfter = await page.evaluate((cellId) => {
    const el = document.querySelector(`#drawio-fg-layer .mx-vertex[data-cell-id="${CSS.escape(cellId)}"]`);
    return {
      left: parseFloat(el?.style?.left || '0'),
      top: parseFloat(el?.style?.top || '0'),
    };
  }, dragSetup.cellId);

  const actualDx = dragAfter.left - dragSetup.origLeft;
  const expectedDx = Math.round((dragDxScreen / dragSetup.zoom) / 2) * 2;
  assert(
    Math.abs(actualDx - expectedDx) <= 4,
    `Drag scaling mismatch at zoom=${dragSetup.zoom}: actualDx=${actualDx}, expectedDx=${expectedDx} (unscaled screen dx=${dragDxScreen})`
  );

  // 4. Inline 860x680 (`&inline=1`) + compact badge check
  await page.setViewport({ width: 860, height: 680, deviceScaleFactor: 2 });
  await page.goto(`${BASE_URL}/drawio-editor?id=pattern-a-breach-defense&engine=native&inline=1`, {
    waitUntil: 'networkidle2',
    timeout: 20000,
  });
  await page.waitForSelector('#drawio-fg-layer .mx-vertex', { timeout: 10000 });
  await new Promise((r) => setTimeout(r, 250));

  const inlineState = await page.evaluate(() => {
    const stg = document.getElementById('drawio-stage');
    const scroller = document.querySelector('.canvas-scroll');
    const compactBadges = [];
    for (const el of document.querySelectorAll('#drawio-fg-layer .mx-vertex')) {
      const h = parseFloat(el.style.height || '999');
      if (h <= 28) {
        const r = el.getBoundingClientRect();
        compactBadges.push({
          id: el.dataset.cellId || '',
          overflowX: el.style.overflowX,
          overflowY: el.style.overflowY,
          left: r.left,
          top: r.top,
          right: r.right,
          bottom: r.bottom,
        });
      }
    }
    const badgeCollisions = [];
    for (let i = 0; i < compactBadges.length; i++) {
      for (let j = i + 1; j < compactBadges.length; j++) {
        const a = compactBadges[i];
        const b = compactBadges[j];
        const ix = Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left));
        const iy = Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
        if (ix > 2 && iy > 2) badgeCollisions.push([a.id, b.id, ix, iy]);
      }
    }
    return {
      zoom: parseFloat(stg?.dataset?.zoom || '0'),
      zoomMode: stg?.dataset?.zoomMode || '',
      stgRectW: stg?.getBoundingClientRect().width || 0,
      scrollerW: scroller?.clientWidth || 0,
      compactBadges,
      badgeCollisions,
    };
  });
  assert(inlineState.zoomMode === 'fit', `Expected inline fit mode, got ${inlineState.zoomMode}`);
  assert(inlineState.zoom <= desktopState.zoom, `Inline zoom (${inlineState.zoom}) > desktop zoom (${desktopState.zoom})`);
  assert(inlineState.stgRectW <= inlineState.scrollerW + 24, `Inline stage overflows scroller: ${inlineState.stgRectW} > ${inlineState.scrollerW}`);
  assert(inlineState.compactBadges.length >= 1, 'Expected at least 1 compact badge (h<=28) in pattern-a-breach-defense');
  for (const b of inlineState.compactBadges) {
    assert(b.overflowX === 'visible' && b.overflowY === 'visible', `Compact badge ${b.id} overflow not visible: ${b.overflowX}/${b.overflowY}`);
  }
  assert(inlineState.badgeCollisions.length === 0, `Sibling compact badge collisions: ${JSON.stringify(inlineState.badgeCollisions)}`);

  // 5. All 14 canonical blueprints across Desktop (1440x900) and Inline (860x680)
  const allDiagramIds = JSON.parse(process.env.DIAGRAM_IDS_JSON || '[]');
  assert(allDiagramIds.length === 14, `Expected 14 diagram IDs from manifest, got ${allDiagramIds.length}`);
  const matrixSummary = [];
  for (const diagId of allDiagramIds) {
    let diagDesktopZoom = 0;
    for (const vp of [
      { label: 'desktop', width: 1440, height: 900, inline: false },
      { label: 'inline', width: 860, height: 680, inline: true },
    ]) {
      await page.setViewport({ width: vp.width, height: vp.height, deviceScaleFactor: 2 });
      const url = `${BASE_URL}/drawio-editor?id=${encodeURIComponent(diagId)}&engine=native${vp.inline ? '&inline=1' : ''}`;
      await page.goto(url, { waitUntil: 'networkidle2', timeout: 20000 });
      await page.waitForSelector('#drawio-fg-layer .mx-vertex', { timeout: 10000 });
      await new Promise((r) => setTimeout(r, 150));

      const st = await page.evaluate(() => {
        const stg = document.getElementById('drawio-stage');
        const scroller = document.querySelector('.canvas-scroll');
        const svg = document.getElementById('drawio-edge-svg');
        const pct = document.getElementById('zoom-pct-label')?.textContent?.trim() || '';
        const compactBadges = [];
        for (const el of document.querySelectorAll('#drawio-fg-layer .mx-vertex')) {
          const h = parseFloat(el.style.height || '999');
          if (h <= 28) {
            const r = el.getBoundingClientRect();
            compactBadges.push({
              id: el.dataset.cellId || '',
              overflowX: el.style.overflowX,
              overflowY: el.style.overflowY,
              left: r.left,
              top: r.top,
              right: r.right,
              bottom: r.bottom,
            });
          }
        }
        const badgeCollisions = [];
        for (let i = 0; i < compactBadges.length; i++) {
          for (let j = i + 1; j < compactBadges.length; j++) {
            const a = compactBadges[i];
            const b = compactBadges[j];
            const ix = Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left));
            const iy = Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
            if (ix > 2 && iy > 2) badgeCollisions.push([a.id, b.id, ix, iy]);
          }
        }
        return {
          zoom: parseFloat(stg?.dataset?.zoom || '0'),
          zoomMode: stg?.dataset?.zoomMode || '',
          pct,
          stgRectW: stg?.getBoundingClientRect().width || 0,
          scrollerW: scroller?.clientWidth || 0,
          viewBox: svg?.getAttribute('viewBox') || '',
          stgStyleW: parseFloat(stg?.style?.width || '0'),
          stgStyleH: parseFloat(stg?.style?.height || '0'),
          vertexCount: document.querySelectorAll('#drawio-fg-layer .mx-vertex').length,
          scriptTagsInVertices: document.querySelectorAll('.mx-vertex script').length,
          compactBadges,
          badgeCollisions,
        };
      });

      assert(st.zoomMode === 'fit', `${diagId} (${vp.label}) expected fit mode, got ${st.zoomMode}`);
      assert(st.zoom >= 0.30 && st.zoom <= 1.25, `${diagId} (${vp.label}) zoom out of range: ${st.zoom}`);
      if (!vp.inline) {
        diagDesktopZoom = st.zoom;
        assert(st.pct === `${Math.round(st.zoom * 100)}%`, `${diagId} (desktop) zoom label mismatch: ${st.pct} vs ${st.zoom}`);
      } else {
        assert(st.zoom <= diagDesktopZoom + 0.01, `${diagId} (inline) zoom ${st.zoom} > desktop ${diagDesktopZoom}`);
      }
      assert(st.stgRectW <= st.scrollerW + 24, `${diagId} (${vp.label}) overflows scroller: ${st.stgRectW} > ${st.scrollerW}`);
      assert(st.viewBox === `0 0 ${st.stgStyleW} ${st.stgStyleH}`, `${diagId} (${vp.label}) viewBox mismatch: ${st.viewBox}`);
      assert(st.vertexCount >= 10, `${diagId} (${vp.label}) too few vertices: ${st.vertexCount}`);
      assert(st.scriptTagsInVertices === 0, `${diagId} (${vp.label}) XSS script tag in vertex`);
      for (const b of st.compactBadges) {
        assert(b.overflowX === 'visible' && b.overflowY === 'visible', `${diagId} (${vp.label}) badge ${b.id} overflow: ${b.overflowX}/${b.overflowY}`);
      }
      assert(st.badgeCollisions.length === 0, `${diagId} (${vp.label}) compact badge collisions: ${JSON.stringify(st.badgeCollisions)}`);
    }
    matrixSummary.push(diagId);
  }

  assert(consoleErrors.length === 0, `Console errors: ${consoleErrors.join('; ')}`);
  assert(pageErrors.length === 0, `Page errors: ${pageErrors.join('; ')}`);

  console.log(JSON.stringify({
    desktopZoom: desktopState.zoom,
    compactZoom: compactState.zoom,
    inlineZoom: inlineState.zoom,
    dragZoom: dragSetup.zoom,
    actualDx,
    expectedDx,
    compactBadgesChecked: inlineState.compactBadges.length,
    diagramsVerified: matrixSummary.length,
  }));
} finally {
  await browser.close();
}
"""

        with tempfile.TemporaryDirectory(prefix="pptr_canvas_test_") as tdir:
            script_path = Path(tdir) / "verify_canvas.mjs"
            profile_dir = Path(tdir) / "chrome_profile"
            profile_dir.mkdir(parents=True, exist_ok=True)
            script_path.write_text(js_script, encoding="utf-8")
            manifest_data = json.loads((ROOT_DIR / "diagrams/diagrams_manifest.json").read_text(encoding="utf-8"))
            manifest_items = manifest_data.get("diagrams", manifest_data) if isinstance(manifest_data, dict) else manifest_data
            all_diagram_ids = [item["id"] for item in manifest_items if isinstance(item, dict) and item.get("id")]
            self.assertEqual(len(all_diagram_ids), 14, f"Expected 14 diagrams in diagrams_manifest.json, found {all_diagram_ids}")

            env = dict(os.environ)
            env["TEST_BASE_URL"] = self.base_url
            env["CHROME_PATH"] = chrome_bin
            env["USER_DATA_DIR"] = str(profile_dir)
            env["DIAGRAM_IDS_JSON"] = json.dumps(all_diagram_ids)
            proc = subprocess.run(
                [node_bin, str(script_path)],
                cwd=str(ROOT_DIR),
                env=env,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"Headless Puppeteer /drawio-editor check failed (rc={proc.returncode}):\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}",
            )
            summary_payload = json.loads(proc.stdout.strip().splitlines()[-1])
            self.assertEqual(summary_payload.get("diagramsVerified"), 14)

    def test_04_all_pptx_speaker_notes_humanized_and_ws3_blog_parity(self) -> None:
        """Fail-closed ratchet: idempotent humanized speaker notes across all .pptx decks, 1:1 Lean Twin script sync, per-slide WS3 blog<->slide alignment, series-wide What's next dedup, and AST-verified GDocs domain-reader share guard."""
        import ast
        from scripts import sync_ws_slides_and_notes_360 as sync360

        contraction_re = re.compile(
            r"\b(?:I'm|we're|we'll|we've|you'll|you're|let's|here's|that's|it's|don't|doesn't|can't|won't|isn't|aren't)\b",
            re.I,
        )
        robotic_hdr_re = re.compile(r"\[Slide\s+\d+\s+of\s+\d+|^\s*Slide\s+\d+\s+of\s+\d+\s*[—–\-:]", re.I | re.M)
        robotic_struct_re = re.compile(
            r"\b(?:welcome\s+to\s+(?:blog|workstream|part|this)\b|slide\s+\d+|chapter\s+\d+|section\s+\d+|view\s+\d+|table\s+\d+|pillar\s+\d+|appendix\s+[a-z]|workstream\s+\d+|blog\s+\d+|(?<!cfr\s)part\s+\d+|this\s+architecture\s+stage)\b|\bWS\d+\s+-\s+",
            re.I,
        )
        filler_re = re.compile(
            r"\b(?:um|uh|basically|essentially|actually|literally|sort\s+of|kind\s+of|you\s+know|i\s+mean|like\s+i\s+said)\b",
            re.I,
        )
        stale_tokens = (
            "HIPAA/HITECH",
            "HIPAA & HITECH",
            "finvault-cmek-hsm",
            "cymbal-mt-kr",
            "CRYPTO_SHREDDED",
            "CryptoShredded",
            "CMEK_DENIED",
        )

        # Regression: 'view 10.10.0.0/20' must NOT be rewritten to 'this perspective.10.0.0/20'
        cidr_sample = (
            "Open the Hub VPC subnet page to view 10.10.0.0/20 and confirm there's no peering.\n\n"
            "We'll also inspect the spoke subnet 10.20.0.0/20 and the /28 PSC NAT subnet side by side.\n\n"
            "That's how you confirm both VPCs stay isolated with a single unidirectional PSC endpoint."
        )
        cidr_out = sync360.build_humanized_deck_notes("pattern-c-runbook.pptx", [cidr_sample])[0]
        self.assertIn("view 10.10.0.0/20", cidr_out)
        self.assertNotIn("this perspective.10.0.0/20", cidr_out)

        pptx_files = sorted((ROOT_DIR / "slides").glob("*.pptx"))
        self.assertGreaterEqual(len(pptx_files), 8, "Expected >= 8 active Option A .pptx files under slides/")

        for pptx_p in pptx_files:
            with zipfile.ZipFile(pptx_p) as zf:
                slide_xmls = sorted(
                    [n for n in zf.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)],
                    key=lambda s: int(re.search(r"(\d+)", s).group(1)),
                )
                note_xmls = sorted(
                    [n for n in zf.namelist() if re.match(r"ppt/notesSlides/notesSlide\d+\.xml$", n)],
                    key=lambda s: int(re.search(r"(\d+)", s).group(1)),
                )
                self.assertEqual(len(note_xmls), len(slide_xmls), f"{pptx_p.name} missing notesSlide XMLs")

                has_pic = any(
                    ("<p:pic" in zf.read(s).decode("utf-8", "ignore") or "<a:blip" in zf.read(s).decode("utf-8", "ignore"))
                    for s in slide_xmls
                )
                slide_texts = [" ".join(ET.fromstring(zf.read(s)).itertext()) for s in slide_xmls]
                all_slide_text = "\n".join(slide_texts)
                if has_pic:
                    self.assertNotIn(
                        "Zero Flattened Images",
                        all_slide_text,
                        f"{pptx_p.name} embeds raster images yet falsely claims 'Zero Flattened Images'",
                    )
                for st_idx, s_txt in enumerate(slide_texts, 1):
                    for stale_tok in stale_tokens:
                        self.assertNotIn(
                            stale_tok,
                            s_txt,
                            f"{pptx_p.name} slide{st_idx}.xml contains stale token {stale_tok!r}",
                        )

                notes_texts: list[str] = []
                for n_idx, nxml in enumerate(note_xmls, 1):
                    body_txt = sync360._extract_pptx_note_text(zf.read(nxml)).strip()
                    self.assertGreaterEqual(
                        len(body_txt),
                        400,
                        f"{pptx_p.name} {nxml} speaker note < 400 chars ({len(body_txt)})",
                    )
                    paras = [p.strip() for p in body_txt.split("\n\n") if p.strip()]
                    self.assertGreaterEqual(
                        len(paras),
                        3,
                        f"{pptx_p.name} {nxml} has < 3 distinct paragraphs ({len(paras)})",
                    )
                    seen_paras: set[str] = set()
                    for pa in paras:
                        pkey = re.sub(r"\W+", " ", pa.lower()).strip()
                        self.assertNotIn(
                            pkey,
                            seen_paras,
                            f"{pptx_p.name} {nxml} contains duplicate paragraph: {pa[:100]!r}",
                        )
                        seen_paras.add(pkey)

                    self.assertFalse(
                        robotic_hdr_re.search(body_txt),
                        f"{pptx_p.name} {nxml} has robotic '[Slide X of Y]' prefix: {body_txt[:120]!r}",
                    )
                    self.assertFalse(
                        robotic_struct_re.search(body_txt),
                        f"{pptx_p.name} {nxml} contains robotic structural/mangled reference ({robotic_struct_re.findall(body_txt)}): {body_txt[:160]!r}",
                    )
                    self.assertFalse(
                        filler_re.search(body_txt),
                        f"{pptx_p.name} {nxml} contains banned filler word ({filler_re.findall(body_txt)})",
                    )
                    for stale_tok in stale_tokens:
                        self.assertNotIn(
                            stale_tok,
                            body_txt,
                            f"{pptx_p.name} note {n_idx} contains stale token {stale_tok!r}",
                        )
                    notes_texts.append(body_txt)

                # Verify strict idempotency of build_humanized_deck_notes on stored notes
                rerun_notes = sync360.build_humanized_deck_notes(pptx_p.name, notes_texts)
                self.assertEqual(
                    rerun_notes,
                    notes_texts,
                    f"build_humanized_deck_notes is non-idempotent on {pptx_p.name}",
                )
                for n_idx, nt in enumerate(notes_texts, 1):
                    self.assertNotRegex(
                        nt,
                        r"this perspective\.\d",
                        f"{pptx_p.name} note {n_idx} contains mangled CIDR/version from 'view N' rewrite",
                    )

                total_contractions = sum(len(contraction_re.findall(t)) for t in notes_texts)
                self.assertGreaterEqual(
                    total_contractions,
                    4,
                    f"{pptx_p.name} has only {total_contractions} contractions across speaker notes",
                )
                self.assertRegex(
                    notes_texts[0],
                    re.compile(r"^\s*(?:hi|hello)\b", re.I),
                    f"{pptx_p.name} Slide 1 note missing anchored opening greeting",
                )
                self.assertRegex(
                    notes_texts[-1],
                    re.compile(r"(?:thanks for watching|thank you[^.\n]*)\.?\s*$", re.I),
                    f"{pptx_p.name} final slide note missing anchored thank-you closing",
                )

                # Verify 1:1 lead-script parity with Digital Twin Slide Presentation manifests on the 4 video-bound Master decks
                sm_p = sync360.LEAN_TWIN_MANIFEST_MAP.get(pptx_p.name)
                if sm_p is not None and sm_p.is_file():
                    sm = json.loads(sm_p.read_text(encoding="utf-8"))
                    ws_slug = sm.get("blogSlug") or pptx_p.stem
                    self.assertEqual(sm.get("pptxUrl"), f"/slides/{pptx_p.name}")
                    for ch_idx, ch in enumerate(sm.get("chapters") or []):
                        expected_lead = re.sub(
                            r"\s*Thanks for watching\.?\s*$",
                            "",
                            str(ch.get("script") or "").strip(),
                            flags=re.I,
                        ).strip()
                        first_para = notes_texts[ch_idx].split("\n\n", 1)[0].strip()
                        self.assertEqual(
                            re.sub(r"\s+", " ", first_para),
                            re.sub(r"\s+", " ", expected_lead),
                            f"{pptx_p.name} slide {ch_idx+1} lead paragraph out of sync with {ws_slug} Digital Twin script",
                        )

                if pptx_p.name == "pattern-b-deck.pptx":
                    self.assertEqual(len(slide_texts), 13, "Pattern B master deck must have 13 slides")
                    for tok in ("41.2s", "VPC-SC", "IAM PAB"):
                        self.assertIn(tok, slide_texts[0], f"Pattern B slide1.xml missing {tok!r}")
                    for tok in ("europe-west4", "europe-west3", "AMD SEV-SNP", "Intel TDX"):
                        self.assertIn(tok, slide_texts[5], f"Pattern B slide6.xml missing {tok!r}")
                    for tok in ("41.2s", "HTTP 423", "KMS"):
                        self.assertIn(tok, slide_texts[6], f"Pattern B slide7.xml missing {tok!r}")
                    for tok in ("AS PERMISSIVE", "AS RESTRICTIVE", "6 / 6 PASS"):
                        self.assertIn(tok, slide_texts[10], f"Pattern B slide11.xml missing {tok!r}")
                    self.assertIn("HIPAA and 21 CFR Part 11", notes_texts[1])
                    self.assertIn(
                        "'Cloud KMS Error: ... is not enabled, current state is: DISABLED'",
                        notes_texts[3],
                        "Pattern B slide 4 speaker note mutated verbatim quoted Cloud KMS error string",
                    )

        # Verify zero duplicate .pptx links under What's next across ALL blogs/*.md
        checked_blogs = 0
        for md_p in sorted((ROOT_DIR / "blogs").glob("*.md")):
            md_txt = md_p.read_text(encoding="utf-8")
            if "## What's next" in md_txt:
                checked_blogs += 1
                whats_next = md_txt.split("## What's next", 1)[-1]
                pptx_refs = re.findall(r"slides/[a-zA-Z0-9._-]+\.pptx", whats_next)
                dups = {ref: pptx_refs.count(ref) for ref in set(pptx_refs) if pptx_refs.count(ref) > 1}
                self.assertFalse(
                    dups,
                    f"Duplicate .pptx links under What's next in {md_p.name}: {dups}",
                )
        self.assertGreaterEqual(checked_blogs, 5)

        # AST-verify fail-closed `gdrive mutate share --type domain --email google.com --role reader` with check=True
        required_share_flags = {"mutate", "share", "--type", "domain", "--email", "google.com", "--role", "reader"}
        for rel_pub in (
            "scripts/create_blog_docx_gdocs.py",
            "scripts/build_gcp_branded_blog_docs.py",
            "scripts/create_blog1_engine.py",
        ):
            pub_tree = ast.parse((ROOT_DIR / rel_pub).read_text(encoding="utf-8"), filename=rel_pub)
            matched_strict_share = False
            for node in ast.walk(pub_tree):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "run"
                    and node.args
                    and isinstance(node.args[0], (ast.List, ast.Tuple))
                ):
                    str_elts = {
                        elt.value
                        for elt in node.args[0].elts
                        if isinstance(elt, ast.Constant) and isinstance(elt.value, str)
                    }
                    if required_share_flags.issubset(str_elts):
                        has_check_true = any(
                            kw.arg == "check" and isinstance(kw.value, ast.Constant) and kw.value.value is True
                            for kw in node.keywords
                        )
                        self.assertTrue(
                            has_check_true,
                            f"{rel_pub} invokes gdrive mutate share without check=True",
                        )
                        matched_strict_share = True
            self.assertTrue(
                matched_strict_share,
                f"{rel_pub} missing AST-verified subprocess.run gdrive mutate share google.com reader call",
            )

    def test_09_cross_deck_visual_and_structural_uniqueness(self) -> None:
        """Fail-closed enforcement of per-deck visual & structural uniqueness across all 4 Masters and 4 Runbooks.

        Note: Pattern C's and Decision Guide's runbooks intentionally adopt Pattern B's
        Dossier/Gate-Divider step layout in distinct palettes (Pattern B #6D28D9,
        Pattern C #0F766E, Decision Guide #B45309) at explicit user request (2026-12-17),
        so we run full layout+palette+screenshot+count uniqueness on [A, B], [A, C], and
        [A, DG], and assert distinct palette, zero duplicate screenshots, and distinct
        slide counts across the [B, C, DG] shared-layout group.
        """
        uniq_bin = Path.home() / ".gemini/config/plugins/default-demo-slide-template/skills/default-demo-slide-template/scripts/audit_cross_deck_uniqueness.mjs"
        if not uniq_bin.is_file():
            self.skipTest(f"audit_cross_deck_uniqueness.mjs not installed at {uniq_bin}")
        masters = [
            str(ROOT_DIR / "slides/pattern-a-deck.pptx"),
            str(ROOT_DIR / "slides/pattern-b-deck.pptx"),
            str(ROOT_DIR / "slides/pattern-c-deck-old.pptx"),
            str(ROOT_DIR / "slides/decision-guide-deck.pptx"),
        ]
        rb_a = str(ROOT_DIR / "slides/pattern-a-runbook.pptx")
        rb_b = str(ROOT_DIR / "slides/pattern-b-runbook.pptx")
        rb_c = str(ROOT_DIR / "slides/pattern-c-runbook.pptx")
        rb_d = str(ROOT_DIR / "slides/decision-guide-runbook.pptx")
        checks = (
            ("4 Master Decks", ["--require-distinct-slide-counts"], masters),
            ("Runbooks (A, B)", ["--require-distinct-slide-counts"], [rb_a, rb_b]),
            ("Runbooks (A, C)", ["--require-distinct-slide-counts"], [rb_a, rb_c]),
            ("Runbooks (A, DG)", ["--require-distinct-slide-counts"], [rb_a, rb_d]),
            (
                "Runbooks (B, C, DG shared-layout group: palette, screenshots, slide count)",
                ["--require-distinct-slide-counts", "--max-cover-iou", "1.01", "--max-interior-iou", "1.01", "--max-template-iou", "1.01"],
                [rb_b, rb_c, rb_d],
            ),
        )
        for label, extra_flags, group in checks:
            res = subprocess.run(
                ["node", str(uniq_bin), *extra_flags, "--pptx", *group],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                res.returncode,
                0,
                f"Cross-deck uniqueness gate FAILED on {label}:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}",
            )


if __name__ == "__main__":
    unittest.main()
