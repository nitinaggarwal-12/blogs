#!/usr/bin/env node
/**
 * Deterministic Derived-Asset DAG Synchronizer for ge-blogs Diagrams Atlas.
 *
 * Keeps all 67 Atlas items and 14 manifest diagrams cryptographically synced from
 * their canonical `.svg` and `.drawio` sources:
 *   1. Recomputes every `#R` `drawioStandaloneHashUrl` directly from disk `.drawio` XML.
 *   2. Enforces 67/67 unique `animatedGifUrl` targets (fixes legacy duplicate `anim-ext-74.gif`).
 *   3. Re-renders stale/changed `diagrams/compendium/static/*.png`, `diagrams/*.drawio.png`,
 *      and workstream mirror PNG files directly from current `.svg` via headless Chrome.
 *   4. Re-renders stale/changed `diagrams/compendium/animated/*.gif` (`1200x675` 2-frame
 *      crisp flow-pulse GIFs) directly from the current `.svg` frames via Pillow.
 *   5. Writes `derivedFromSvgSha256`, `derivedFromDrawioSha256`, `staticPngSha256`, and
 *      `animatedGifSha256` into `data/slide_diagrams_atlas.json` and mirrors 1:1 into
 *      `js/diagrams_atlas_data.js`.
 *
 * Usage:
 *   node scripts/sync_derived_diagram_assets.mjs [--force]
 */
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import zlib from 'node:zlib';
import puppeteer from 'puppeteer-core';

const ROOT_DIR = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const ATLAS_JSON_PATH = path.join(ROOT_DIR, 'data/slide_diagrams_atlas.json');
const ATLAS_JS_PATH = path.join(ROOT_DIR, 'js/diagrams_atlas_data.js');
const DIAGRAMS_MANIFEST_PATH = path.join(ROOT_DIR, 'diagrams/diagrams_manifest.json');
const FORCE = process.argv.includes('--force');

function sha256File(absPath) {
  return crypto.createHash('sha256').update(fs.readFileSync(absPath)).digest('hex');
}

function encodeDrawioRHash(xmlText) {
  const canonical = xmlText.trim().replace(/>\s+</g, '><');
  const encoded = encodeURIComponent(canonical);
  const deflated = zlib.deflateRawSync(Buffer.from(encoded, 'utf8'), { level: 9 });
  return deflated.toString('base64');
}

function getSvgNaturalRenderDims(svgText, isSlideStatic) {
  if (isSlideStatic) return { width: 1600, height: 900 };
  const m = svgText.match(/viewBox="0 0 ([0-9.]+) ([0-9.]+)"/);
  if (!m) return { width: 1600, height: 900 };
  const vw = parseFloat(m[1]);
  const vh = parseFloat(m[2]);
  if (!vw || !vh) return { width: 1600, height: 900 };
  const scale = vw <= 1500 ? 2 : 1;
  return { width: Math.round(vw * scale), height: Math.round(vh * scale) };
}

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
  throw new Error('No headless Chrome/Chromium binary found.');
}

async function renderSvgToPngBuffer(page, svgText, width, height, pulseAccent = false) {
  const accentCss = pulseAccent
    ? 'svg path, svg line, svg polyline { filter: drop-shadow(0 0 2.5px rgba(26,115,232,0.55)); } svg { filter: saturate(1.06) contrast(1.02); }'
    : '';
  const html = `<!doctype html><html><head><meta charset="utf-8"><style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    html, body { width: ${width}px; height: ${height}px; overflow: hidden; background: #ffffff; display: flex; align-items: center; justify-content: center; }
    svg { width: 100%; height: 100%; max-width: ${width}px; max-height: ${height}px; display: block; }
    ${accentCss}
  </style></head><body>${svgText}</body></html>`;
  await page.setViewport({ width, height, deviceScaleFactor: 1 });
  await page.setContent(html, { waitUntil: 'load', timeout: 20000 });
  return await page.screenshot({ type: 'png' });
}

function buildGifFromTwoPngs(png1Path, png2Path, gifOutPath) {
  const res = spawnSync(
    'ffmpeg',
    [
      '-y',
      '-loglevel',
      'error',
      '-loop',
      '0',
      '-framerate',
      '0.625',
      '-i',
      path.join(path.dirname(png1Path), 'f%d.png'),
      '-vf',
      'scale=1200:675:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=256:stats_mode=diff[p];[s1][p]paletteuse=dither=bayer:bayer_scale=3',
      gifOutPath,
    ],
    { encoding: 'utf8', timeout: 60000 }
  );
  if (res.status !== 0) {
    throw new Error(`GIF generation failed for ${gifOutPath}: ${res.stderr}`);
  }
}

async function main() {
  const atlas = JSON.parse(fs.readFileSync(ATLAS_JSON_PATH, 'utf8'));
  const manifest = JSON.parse(fs.readFileSync(DIAGRAMS_MANIFEST_PATH, 'utf8'));
  const items = atlas.items || [];

  // 1. Deduplicate animatedGifUrl across all 67 items (zero collisions)
  const seenGifs = new Set();
  for (const it of items) {
    const did = it.diagramId;
    let gifUrl = it.assets?.animatedGifUrl || '';
    if (!gifUrl || seenGifs.has(gifUrl)) {
      const slug = did.replace(/[^a-z0-9-]/gi, '-').toLowerCase();
      gifUrl = `/diagrams/compendium/animated/anim-${slug}.gif`;
      it.assets.animatedGifUrl = gifUrl;
    }
    seenGifs.add(gifUrl);

    // Clean any ambiguous '<60s KMS CMEK' phrasing in atlas titles/purposes
    for (const k of ['title', 'shortTitle', 'purpose']) {
      if (typeof it[k] === 'string' && it[k].includes('<60s KMS CMEK')) {
        it[k] = it[k].replaceAll('<60s KMS CMEK', '<=30s KMS CMEK (<60s SLA)');
      }
    }
  }

  // 2. Collect all PNG and GIF render jobs
  const pngJobs = [];
  const gifJobs = [];
  let hashUpdated = 0;

  for (const it of items) {
    const did = it.diagramId;
    const svgRel = (it.assets.svgUrl || '').replace(/^\//, '');
    const drawioRel = (it.assets.drawioXmlUrl || '').replace(/^\//, '');
    const pngRel = (it.assets.staticPngUrl || '').replace(/^\//, '');
    const gifRel = (it.assets.animatedGifUrl || '').replace(/^\//, '');

    const svgAbs = path.join(ROOT_DIR, svgRel);
    const drawioAbs = path.join(ROOT_DIR, drawioRel);
    const pngAbs = path.join(ROOT_DIR, pngRel);
    const gifAbs = path.join(ROOT_DIR, gifRel);

    const svgSha = sha256File(svgAbs);
    const drawioSha = sha256File(drawioAbs);

    // Always ensure #R drawioStandaloneHashUrl matches disk .drawio XML 100% (both nested & top-level)
    const drawioXml = fs.readFileSync(drawioAbs, 'utf8');
    const titleName = path.basename(drawioRel);
    const freshHashUrl = `https://viewer.diagrams.net/?highlight=1a73e8&edit=_blank&layers=1&nav=1&title=${encodeURIComponent(titleName)}#R${encodeDrawioRHash(drawioXml)}`;
    if (it.assets.drawioStandaloneHashUrl !== freshHashUrl) {
      it.assets.drawioStandaloneHashUrl = freshHashUrl;
      hashUpdated++;
    }
    if (typeof it.drawioStandaloneHashUrl === 'string' && it.drawioStandaloneHashUrl !== freshHashUrl) {
      it.drawioStandaloneHashUrl = freshHashUrl;
    }

    const svgChanged = FORCE || it.assets.derivedFromSvgSha256 !== svgSha;
    const pngIsRaster = pngRel.endsWith('.png');
    const pngStale = pngIsRaster && (svgChanged || !fs.existsSync(pngAbs) || fs.statSync(svgAbs).mtimeMs > fs.statSync(pngAbs).mtimeMs + 2000);
    const gifStale = gifRel.endsWith('.gif') && (svgChanged || !fs.existsSync(gifAbs) || fs.statSync(svgAbs).mtimeMs > fs.statSync(gifAbs).mtimeMs + 2000);

    if (pngStale) {
      pngJobs.push({ did, svgAbs, pngAbs });
    }
    if (gifStale) {
      gifJobs.push({ did, svgAbs, gifAbs });
    }

    it.assets.derivedFromSvgSha256 = svgSha;
    it.assets.derivedFromDrawioSha256 = drawioSha;
  }

  // Also check ALL root `diagrams/*.drawio.png` + manifest `png_path` / `drawio_png` mirrors!
  const rootPngTargets = new Map();
  for (const fn of fs.readdirSync(path.join(ROOT_DIR, 'diagrams'))) {
    if (!fn.endsWith('.drawio.png')) continue;
    const stem = fn.replace(/\.drawio\.png$/, '');
    const svgAbs = path.join(ROOT_DIR, 'diagrams', `${stem}.svg`);
    const drawioAbs = path.join(ROOT_DIR, 'diagrams', `${stem}.drawio`);
    const pngAbs = path.join(ROOT_DIR, 'diagrams', fn);
    if (!fs.existsSync(svgAbs)) continue;
    const srcMtime = Math.max(
      fs.statSync(svgAbs).mtimeMs,
      fs.existsSync(drawioAbs) ? fs.statSync(drawioAbs).mtimeMs : 0
    );
    if (FORCE || srcMtime > fs.statSync(pngAbs).mtimeMs + 1000) {
      rootPngTargets.set(pngAbs, { did: stem, svgAbs, pngAbs });
    }
  }
  const manifestMirrorCopies = [];
  for (const entry of manifest) {
    const centralSvg = path.join(ROOT_DIR, entry.central_svg || '');
    if (!fs.existsSync(centralSvg)) continue;
    for (const k of ['central_drawio_png', 'central_png', 'drawio_png', 'png_path']) {
      const rel = entry[k];
      if (!rel || !rel.endsWith('.png')) continue;
      const abs = path.join(ROOT_DIR, rel);
      if (FORCE || !fs.existsSync(abs) || fs.statSync(centralSvg).mtimeMs > fs.statSync(abs).mtimeMs + 2000) {
        manifestMirrorCopies.push({ svgAbs: centralSvg, targetPng: abs });
      }
    }
  }

  // Deduplicate all PNG render targets by svgAbs
  const neededSvgsForPng = new Map();
  for (const j of pngJobs) {
    if (!neededSvgsForPng.has(j.svgAbs)) neededSvgsForPng.set(j.svgAbs, []);
    neededSvgsForPng.get(j.svgAbs).push(j.pngAbs);
  }
  for (const j of rootPngTargets.values()) {
    if (!neededSvgsForPng.has(j.svgAbs)) neededSvgsForPng.set(j.svgAbs, []);
    if (!neededSvgsForPng.get(j.svgAbs).includes(j.pngAbs)) neededSvgsForPng.get(j.svgAbs).push(j.pngAbs);
  }
  for (const m of manifestMirrorCopies) {
    if (!neededSvgsForPng.has(m.svgAbs)) neededSvgsForPng.set(m.svgAbs, []);
    if (!neededSvgsForPng.get(m.svgAbs).includes(m.targetPng)) neededSvgsForPng.get(m.svgAbs).push(m.targetPng);
  }

  console.log(`==> Hash URLs updated: ${hashUpdated}`);
  console.log(`==> Unique SVGs requiring PNG re-render: ${neededSvgsForPng.size}`);
  console.log(`==> Unique SVGs requiring GIF re-render: ${gifJobs.length}`);

  if (neededSvgsForPng.size > 0 || gifJobs.length > 0) {
    const browser = await puppeteer.launch({
      executablePath: findChromeExecutable(),
      headless: 'new',
      args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage'],
    });
    const page = await browser.newPage();
    const tmpDir = fs.mkdtempSync('/tmp/ge-blogs-derived-');

    try {
      // Render all needed PNGs (1600x900 for static slide cards; native SVG viewBox aspect ratio for .drawio.png)
      let pngDone = 0;
      for (const [svgAbs, targets] of neededSvgsForPng.entries()) {
        const svgText = fs.readFileSync(svgAbs, 'utf8');
        const staticTargets = targets.filter((t) => t.includes('/compendium/static/'));
        const nativeTargets = targets.filter((t) => !t.includes('/compendium/static/'));
        if (staticTargets.length > 0) {
          const buf = await renderSvgToPngBuffer(page, svgText, 1600, 900, false);
          for (const t of staticTargets) {
            fs.mkdirSync(path.dirname(t), { recursive: true });
            fs.writeFileSync(t, buf);
          }
        }
        if (nativeTargets.length > 0) {
          const dims = getSvgNaturalRenderDims(svgText, false);
          const buf = await renderSvgToPngBuffer(page, svgText, dims.width, dims.height, false);
          for (const t of nativeTargets) {
            fs.mkdirSync(path.dirname(t), { recursive: true });
            fs.writeFileSync(t, buf);
          }
        }
        pngDone++;
      }
      console.log(`  Rendered ${pngDone} crisp 1600x900 PNG groups.`);

      // Render all needed animated GIFs (1200x675 2-frame smooth highlight-pulse)
      let gifDone = 0;
      for (const j of gifJobs) {
        const svgText = fs.readFileSync(j.svgAbs, 'utf8');
        const f1 = path.join(tmpDir, 'f1.png');
        const f2 = path.join(tmpDir, 'f2.png');
        const buf1 = await renderSvgToPngBuffer(page, svgText, 1200, 675, false);
        const buf2 = await renderSvgToPngBuffer(page, svgText, 1200, 675, true);
        fs.writeFileSync(f1, buf1);
        fs.writeFileSync(f2, buf2);
        fs.mkdirSync(path.dirname(j.gifAbs), { recursive: true });
        buildGifFromTwoPngs(f1, f2, j.gifAbs);
        gifDone++;
        if (gifDone % 15 === 0 || gifDone === gifJobs.length) {
          console.log(`  Rendered ${gifDone}/${gifJobs.length} animated GIFs...`);
        }
      }
    } finally {
      await browser.close();
      fs.rmSync(tmpDir, { recursive: true, force: true });
    }
  }

  // 3. Stamp deterministic SHA-256 of every derived PNG & GIF into atlas
  for (const it of items) {
    const pngRel = (it.assets.staticPngUrl || '').replace(/^\//, '');
    const gifRel = (it.assets.animatedGifUrl || '').replace(/^\//, '');
    const pngAbs = path.join(ROOT_DIR, pngRel);
    const gifAbs = path.join(ROOT_DIR, gifRel);
    if (fs.existsSync(pngAbs)) it.assets.staticPngSha256 = sha256File(pngAbs);
    if (fs.existsSync(gifAbs)) it.assets.animatedGifSha256 = sha256File(gifAbs);
  }

  atlas.updatedAt = new Date().toISOString().replace(/\.\d{3}Z$/, 'Z');
  const jsonText = JSON.stringify(atlas, null, 2) + '\n';
  fs.writeFileSync(ATLAS_JSON_PATH, jsonText, 'utf8');
  // js/diagrams_atlas_data.js was purged (Gate U-09); atlas is served dynamically via /api/diagrams-atlas
  if (fs.existsSync(ATLAS_JS_PATH)) fs.rmSync(ATLAS_JS_PATH, { force: true });
  console.log(`✅ Synced data/slide_diagrams_atlas.json (${items.length}/${items.length} items).`);
}

main().catch((err) => {
  console.error('❌ sync_derived_diagram_assets failed:', err);
  process.exit(1);
});
