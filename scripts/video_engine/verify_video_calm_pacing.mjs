#!/usr/bin/env node
/**
 * Pixel-level Calm-Pacing & Anti-Fidgeting (A->B->A->B Yo-Yo Oscillation) Verifier.
 *
 * Catches motion-farming loops (`continuousWave`, repeated sidebar flapping, rapid up/down
 * yo-yo scrolling) that previously slipped past Gate 4 because Gate 4 only checked a lower bound
 * (`>= 5%` macro-block mutation).
 *
 * Usage:
 *   node verify_video_calm_pacing.mjs --video <mp4> [--chapters <start-end,...>] [--max-reversals 2] [--max-churn-pct 65]
 */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';

const args = process.argv.slice(2);
const opts = { video: '', chapters: '', maxReversals: 2, maxChurnPct: 70, sampleW: 160, sampleH: 90, json: false };
for (let i = 0; i < args.length; i++) {
  const a = args[i];
  const next = () => {
    if (i + 1 >= args.length) { console.error(`Missing value for ${a}`); process.exit(2); }
    return args[++i];
  };
  if (a === '--video') opts.video = next();
  else if (a === '--chapters') opts.chapters = next();
  else if (a === '--max-reversals') opts.maxReversals = parseInt(next(), 10);
  else if (a === '--max-churn-pct') opts.maxChurnPct = parseFloat(next());
  else if (a === '--json') opts.json = true;
  else { console.error(`Unknown flag: ${a}`); process.exit(2); }
}

if (!opts.video || !fs.existsSync(opts.video)) {
  console.error('Missing or invalid --video <mp4>');
  process.exit(2);
}

const dur = parseFloat(
  execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', opts.video], { encoding: 'utf8' }).trim()
);
if (!Number.isFinite(dur) || dur <= 0) {
  console.error(`Invalid duration for ${opts.video}`);
  process.exit(1);
}

// Extract 1fps grayscale raw frames (160x90) via ffmpeg directly to Buffer
const raw = execFileSync(
  'ffmpeg',
  ['-nostdin', '-hide_banner', '-loglevel', 'error', '-i', opts.video, '-vf', `fps=1,scale=${opts.sampleW}:${opts.sampleH},format=gray`, '-f', 'rawvideo', 'pipe:1'],
  { maxBuffer: 256 * 1024 * 1024 }
);
const frameSize = opts.sampleW * opts.sampleH;
const nFrames = Math.floor(raw.length / frameSize);
const frames = [];
for (let i = 0; i < nFrames; i++) {
  frames.push(raw.subarray(i * frameSize, (i + 1) * frameSize));
}

function mad(f1, f2) {
  let sum = 0;
  for (let i = 0; i < frameSize; i++) sum += Math.abs(f1[i] - f2[i]);
  return sum / frameSize;
}

let ranges = [];
if (opts.chapters) {
  ranges = opts.chapters.split(',').map((tok, idx) => {
    const [s, e] = tok.split('-').map(Number);
    if (!Number.isFinite(s) || !Number.isFinite(e) || e <= s) {
      console.error(`Invalid chapter range: ${tok}`);
      process.exit(2);
    }
    return { ch: idx + 1, start: s, end: e };
  });
} else {
  ranges = [{ ch: 1, start: 0, end: dur }];
}

const reports = [];
let failed = 0;

for (const r of ranges) {
  const s = Math.max(0, Math.floor(r.start) + (r.end - r.start >= 5 ? 1 : 0));
  const e = Math.min(nFrames - 1, Math.floor(r.end) - (r.end - r.start >= 5 ? 1 : 0));
  const span = Math.max(1, e - s);

  // 1. High-churn transitions per second (large full-screen jumps MAD >= 3.0)
  let bigJumps = 0;
  for (let t = s; t < e; t++) {
    if (mad(frames[t], frames[t + 1]) >= 3.0) bigJumps++;
  }
  const churnPct = Number(((bigJumps / span) * 100).toFixed(1));

  // 2. Yo-yo state oscillation detection (A -> B -> A return cycles)
  // Cluster frames sequentially into distinct visual states (threshold MAD >= 2.8 = new state)
  const states = []; // representative frame buffer
  const seq = [];    // state ID sequence (collapsed consecutive duplicates)
  for (let t = s; t <= e; t++) {
    let bestId = -1;
    let bestD = Infinity;
    for (let k = 0; k < states.length; k++) {
      const d = mad(frames[t], states[k]);
      if (d < bestD) { bestD = d; bestId = k; }
    }
    let id;
    if (bestD < 2.8) {
      id = bestId;
    } else {
      id = states.length;
      states.push(frames[t]);
    }
    if (seq.length === 0 || seq[seq.length - 1] !== id) seq.push(id);
  }
  // Count returns to a previously visited state (e.g. A->B->A is 1 reversal; A->B->A->B->A is 3!)
  const seen = new Set();
  let reversals = 0;
  for (const id of seq) {
    if (seen.has(id)) reversals++;
    else seen.add(id);
  }

  const ok = reversals <= opts.maxReversals && churnPct <= opts.maxChurnPct;
  if (!ok) failed++;
  reports.push({
    chapter: r.ch,
    rangeSec: `${r.start.toFixed(1)}-${r.end.toFixed(1)}`,
    uniqueStates: states.length,
    transitions: Math.max(0, seq.length - 1),
    reversals,
    bigJumps,
    churnPct,
    sequence: seq.slice(0, 16).join('->'),
    status: ok ? 'PASS' : 'FAIL',
  });
}

if (opts.json) {
  console.log(JSON.stringify({ video: path.basename(opts.video), passed: failed === 0, failed, reports }, null, 2));
} else {
  console.log(`Calm-Pacing Audit: ${path.basename(opts.video)} (${dur.toFixed(2)}s, maxReversals=${opts.maxReversals}, maxChurnPct=${opts.maxChurnPct}%)`);
  for (const rep of reports) {
    console.log(`  Ch ${rep.chapter} [${rep.rangeSec}s] ${rep.status} | states=${rep.uniqueStates} transitions=${rep.transitions} reversals=${rep.reversals} bigJumps=${rep.bigJumps} (${rep.churnPct}%) | seq=${rep.sequence}`);
  }
}
process.exit(failed === 0 ? 0 : 1);
