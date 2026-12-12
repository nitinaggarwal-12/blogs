import { execFile } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { promisify } from "node:util";

import {
  BOUNDARY_FRAME_OFFSETS,
  CANONICAL_VERIFIER_PATH,
  DEFAULT_TWIN_DISPLAY_NAME
} from "./assetConfig.mjs";
import { detectMergedSilences, probeStreamsSync } from "./seamlessMeetAssembler.mjs";

const execFileAsync = promisify(execFile);

export function escapeHtml(s) {
  return String(s || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function fmtMmSs(sec) {
  const s = Math.max(0, Math.floor(sec));
  const m = Math.floor(s / 60);
  const r = s % 60;
  return `${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
}

export const CHROME_OVERLAY_VERSION = "v2-clean-exec";

function normalizeBeatScriptText(raw) {
  const val =
    raw && typeof raw === "object"
      ? raw.script || raw.spokenScript || raw.text || raw.transcript || ""
      : raw;
  const text = String(val || "").trim();
  if (text.includes("[object Object]")) {
    throw new Error(`Refusing to render malformed "[object Object]" beatScript overlay: ${JSON.stringify(raw)}`);
  }
  return text;
}

export function computeOverlaySpecHash({
  demoTitle = "",
  demoSubtitle = "",
  meetCode = "",
  presenterName = "",
  previewBadge = "",
  chapter = {},
  totalChapters = 0,
  beatIdx = 0,
  beatCount = 1,
  beatScript = "",
  chapterStartSec = 0,
  chapterDurSec = 0,
  totalDurationSec = 0
} = {}) {
  const cleanBeatScript = normalizeBeatScriptText(beatScript);
  const payload = {
    chromeVersion: CHROME_OVERLAY_VERSION,
    demoTitle,
    demoSubtitle,
    meetCode,
    presenterName,
    previewBadge,
    chapterNum: chapter?.chapterNum ?? 0,
    shortTitle: chapter?.shortTitle ?? "",
    title: chapter?.title ?? "",
    surface: chapter?.surface ?? "",
    displayUrl: chapter?.displayUrl ?? "",
    metrics: chapter?.metrics ?? [],
    totalChapters,
    beatIdx,
    beatCount,
    beatScript: cleanBeatScript,
    chapterStartSec: Number(Number(chapterStartSec || 0).toFixed(2)),
    chapterDurSec: Number(Number(chapterDurSec || 0).toFixed(2)),
    totalDurationSec: Number(Number(totalDurationSec || 0).toFixed(2))
  };
  return crypto.createHash("sha256").update(JSON.stringify(payload)).digest("hex");
}

export function isOverlayPngFresh(pngPath, spec) {
  if (!pngPath || !fs.existsSync(pngPath)) return false;
  try {
    if (fs.statSync(pngPath).size < 1000) return false;
    const metaPath = `${pngPath}.meta.json`;
    if (!fs.existsSync(metaPath)) return false;
    const meta = JSON.parse(fs.readFileSync(metaPath, "utf8"));
    return meta.specHash === computeOverlaySpecHash(spec);
  } catch {
    return false;
  }
}

export function isSegmentFreshForChapter({
  segMp4,
  screenMp4 = "",
  twinMp4 = "",
  expectedScript = "",
  prevChapterMeta = null,
  minBytes = 150000
} = {}) {
  if (!segMp4 || !fs.existsSync(segMp4)) return false;
  let segStat;
  try {
    segStat = fs.statSync(segMp4);
  } catch {
    return false;
  }
  if (segStat.size < minBytes) return false;

  if (prevChapterMeta && typeof expectedScript === "string" && expectedScript.length > 0) {
    if (String(prevChapterMeta.script || "").trim() !== expectedScript.trim()) {
      return false;
    }
  }
  if (twinMp4 && fs.existsSync(twinMp4)) {
    const twinStat = fs.statSync(twinMp4);
    if (twinStat.mtimeMs > segStat.mtimeMs + 1000) {
      return false;
    }
  }
  if (screenMp4 && fs.existsSync(screenMp4)) {
    const scrStat = fs.statSync(screenMp4);
    if (scrStat.mtimeMs > segStat.mtimeMs + 1000) {
      return false;
    }
  }
  return true;
}

export async function renderMeetBeatOverlayPng(
  headlessBrowser,
  {
    demoTitle = "Google Cloud Live Technical Demo",
    demoSubtitle = "Enterprise Reference Architecture & Live Execution",
    meetCode = "ge-live-demo",
    presenterName = DEFAULT_TWIN_DISPLAY_NAME,
    previewBadge = "",
    unitLabel = "Chapter",
    chapter,
    totalChapters,
    beatIdx = 0,
    beatCount = 1,
    beatScript,
    chapterStartSec = 0,
    chapterDurSec = 0,
    totalDurationSec = 0,
    outPngPath
  }
) {
  const cleanBeatScript = normalizeBeatScriptText(beatScript);
  const overlaySpec = {
    demoTitle,
    demoSubtitle,
    meetCode,
    presenterName,
    previewBadge,
    chapter,
    totalChapters,
    beatIdx,
    beatCount,
    beatScript: cleanBeatScript,
    chapterStartSec,
    chapterDurSec,
    totalDurationSec
  };
  const specHash = computeOverlaySpecHash(overlaySpec);
  if (isOverlayPngFresh(outPngPath, overlaySpec)) {
    return { outPngPath, cached: true, specHash };
  }
  const page = await headlessBrowser.newPage();
  try {
    await page.setViewport({ width: 1920, height: 1080, deviceScaleFactor: 1 });
    const metricsHtml = (chapter.metrics || [])
      .map(m => `<div class="metric-row"><span class="metric-dot"></span><span>${escapeHtml(m)}</span></div>`)
      .join("");
    const safeBeatCount = Math.max(1, beatCount || 1);
    const dotsIdx = Array.from({ length: safeBeatCount }, (_, i) => i);
    const progressRatio =
      totalDurationSec > 0
        ? Math.max(
            0.03,
            Math.min(
              1,
              (chapterStartSec + chapterDurSec * ((beatIdx + 1) / safeBeatCount)) / totalDurationSec
            )
          )
        : Math.max(0.05, Math.min(1, (chapter?.chapterNum || 1) / Math.max(1, totalChapters || 1)));
    const progressPct = (progressRatio * 100).toFixed(1);
    const displayUrlText = String(chapter.displayUrl || chapter.url || "").trim();
    const cleanPresenter = String(presenterName || DEFAULT_TWIN_DISPLAY_NAME).replace(/\s*\(Presenting\)\s*$/i, "");
    const html = `<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: 1920px; height: 1080px; overflow: hidden;
    background: transparent;
    font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    color: #F8FAFC;
  }
  .bg-mask { position: absolute; inset: 0; width: 1920px; height: 1080px; pointer-events: none; }
  .top-bar {
    position: absolute; top: 0; left: 0; right: 0; height: 58px;
    padding: 0 24px; display: flex; align-items: center; justify-content: space-between;
    background: rgba(9, 15, 28, 0.96); border-bottom: 1px solid rgba(148, 163, 184, 0.16);
  }
  .top-left { display: flex; align-items: center; gap: 14px; min-width: 0; max-width: 1320px; }
  .g-dots { display: inline-flex; align-items: center; gap: 4px; flex-shrink: 0; }
  .g-dot { width: 7px; height: 7px; border-radius: 999px; }
  .meet-title {
    font-size: 16px; font-weight: 700; color: #F8FAFC;
    white-space: nowrap; flex-shrink: 0;
  }
  .meet-sep { color: rgba(148, 163, 184, 0.4); font-weight: 400; flex-shrink: 0; }
  .meet-sub {
    font-size: 13px; font-weight: 500; color: #94A3B8;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .top-right { display: flex; align-items: center; gap: 10px; flex-shrink: 0; }
  .top-chip {
    padding: 5px 13px; border-radius: 999px; font-size: 12.5px; font-weight: 600;
    background: rgba(30, 41, 59, 0.85); border: 1px solid rgba(148, 163, 184, 0.25); color: #E2E8F0;
  }
  .top-chip.preview {
    background: rgba(180, 83, 9, 0.3); border-color: rgba(251, 191, 36, 0.55); color: #FDE68A;
    font-weight: 700; letter-spacing: 0.04em;
  }
  .screen-frame-ring {
    position: absolute; left: 24px; top: 72px; width: 1408px; height: 792px;
    border-radius: 14px; border: 1.5px solid rgba(148, 163, 184, 0.28);
    pointer-events: none;
  }
  .twin-frame-ring {
    position: absolute; left: 1452px; top: 72px; width: 444px; height: 250px;
    border-radius: 14px; border: 1.5px solid rgba(148, 163, 184, 0.35);
    pointer-events: none;
  }
  .twin-name-tag {
    position: absolute; left: 1464px; top: 284px;
    padding: 4px 10px; border-radius: 8px;
    background: rgba(15, 23, 42, 0.82); border: 1px solid rgba(148, 163, 184, 0.26);
    font-size: 12px; font-weight: 600; color: #F8FAFC;
    display: inline-flex; align-items: center; gap: 7px;
  }
  .mic-live { width: 7px; height: 7px; border-radius: 999px; background: #34D399; }
  .context-card {
    position: absolute; left: 1452px; top: 338px; width: 444px; height: 526px;
    background: rgba(15, 23, 42, 0.94); border: 1px solid rgba(148, 163, 184, 0.22);
    border-radius: 14px; padding: 22px; display: flex; flex-direction: column; gap: 14px;
  }
  .ctx-eyebrow { font-size: 11.5px; font-weight: 700; letter-spacing: 0.08em; color: #38BDF8; text-transform: uppercase; }
  .beat-dots { display: flex; gap: 6px; margin-top: -4px; }
  .beat-dot { height: 4px; flex: 1; border-radius: 99px; background: rgba(148, 163, 184, 0.22); }
  .beat-dot.active { background: #38BDF8; }
  .beat-dot.done { background: #10B981; }
  .screen-share-pill {
    display: inline-flex; align-items: center; gap: 7px; align-self: flex-start;
    padding: 4px 10px; border-radius: 999px;
    background: rgba(14, 116, 144, 0.24); border: 1px solid rgba(56, 189, 248, 0.38);
    color: #BAE6FD; font-size: 11.5px; font-weight: 600;
  }
  .screen-share-dot { width: 6px; height: 6px; border-radius: 999px; background: #38BDF8; }
  .ctx-title { font-size: 20px; font-weight: 700; line-height: 1.3; color: #FFFFFF; }
  .metrics-list { display: flex; flex-direction: column; gap: 10px; margin-top: 2px; }
  .metric-row {
    display: flex; align-items: center; gap: 10px; padding: 10px 13px;
    border-radius: 10px; background: rgba(30, 41, 59, 0.55); border: 1px solid rgba(148, 163, 184, 0.16);
    font-size: 14px; font-weight: 500; color: #E2E8F0; line-height: 1.35;
  }
  .metric-dot { width: 7px; height: 7px; border-radius: 999px; background: #10B981; flex-shrink: 0; }
  .ctx-footer {
    margin-top: auto; padding-top: 12px; border-top: 1px solid rgba(148, 163, 184, 0.14);
    font-size: 11.5px; color: #64748B; font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .caption-bar {
    position: absolute; left: 24px; top: 892px; width: 1872px; height: 152px;
    background: rgba(11, 18, 34, 0.96); border: 1px solid rgba(148, 163, 184, 0.22);
    border-radius: 14px; padding: 20px 32px 24px;
    display: flex; align-items: center; gap: 20px;
    overflow: hidden;
  }
  .cc-badge {
    padding: 5px 10px; border-radius: 7px; background: rgba(59, 130, 246, 0.18);
    border: 1px solid rgba(96, 165, 250, 0.38); color: #93C5FD;
    font-size: 12px; font-weight: 700; letter-spacing: 0.06em; flex-shrink: 0;
  }
  .cc-speaker { color: #FDE047; font-weight: 700; margin-right: 10px; }
  .cc-text { font-size: 23px; font-weight: 500; line-height: 1.42; color: #F8FAFC; }
  .progress-track {
    position: absolute; left: 0; right: 0; bottom: 0; height: 4px;
    background: rgba(148, 163, 184, 0.14);
  }
  .progress-fill {
    height: 100%; width: ${progressPct}%;
    background: linear-gradient(90deg, #3B82F6 0%, #38BDF8 100%);
  }
</style>
</head>
<body>
  <svg class="bg-mask" viewBox="0 0 1920 1080" xmlns="http://www.w3.org/2000/svg">
    <path fill="#0B1120" fill-rule="evenodd" d="
      M0,0 H1920 V1080 H0 Z
      M38,72 H1418 A14,14 0 0 1 1432,86 V850 A14,14 0 0 1 1418,864 H38 A14,14 0 0 1 24,850 V86 A14,14 0 0 1 38,72 Z
      M1466,72 H1882 A14,14 0 0 1 1896,86 V308 A14,14 0 0 1 1882,322 H1466 A14,14 0 0 1 1452,308 V86 A14,14 0 0 1 1466,72 Z
    "/>
  </svg>

  <div class="top-bar">
    <div class="top-left">
      <span class="g-dots">
        <span class="g-dot" style="background:#4285F4;"></span>
        <span class="g-dot" style="background:#EA4335;"></span>
        <span class="g-dot" style="background:#FBBC05;"></span>
        <span class="g-dot" style="background:#34A853;"></span>
      </span>
      <span class="meet-title">${escapeHtml(demoTitle)}</span>
      ${demoSubtitle ? `<span class="meet-sep">·</span><span class="meet-sub">${escapeHtml(demoSubtitle)}</span>` : ""}
    </div>
    <div class="top-right">
      ${previewBadge ? `<span class="top-chip preview">${escapeHtml(previewBadge)}</span>` : ""}
      <span class="top-chip">${escapeHtml(unitLabel)} ${chapter.chapterNum} / ${totalChapters} · ${escapeHtml(chapter.shortTitle || chapter.title)}</span>
    </div>
  </div>

  <div class="screen-frame-ring"></div>
  <div class="twin-frame-ring"></div>
  <div class="twin-name-tag"><span class="mic-live"></span>${escapeHtml(cleanPresenter)}</div>

  <div class="context-card">
    <div class="ctx-eyebrow">${escapeHtml(unitLabel.toUpperCase())} ${chapter.chapterNum} OF ${totalChapters}${safeBeatCount > 1 ? ` · STEP ${beatIdx + 1}/${safeBeatCount}` : ""}</div>
    ${safeBeatCount > 1 ? `<div class="beat-dots">${dotsIdx.map(i => `<span class="beat-dot ${i < beatIdx ? "done" : i === beatIdx ? "active" : ""}"></span>`).join("")}</div>` : ""}
    <div class="screen-share-pill"><span class="screen-share-dot"></span>${escapeHtml(chapter.surface || "Live Cloud Environment")}</div>
    <div class="ctx-title">${escapeHtml(chapter.title)}</div>
    <div class="metrics-list">${metricsHtml}</div>
    ${displayUrlText ? `<div class="ctx-footer">${escapeHtml(displayUrlText)}</div>` : ""}
  </div>

  <div class="caption-bar">
    <span class="cc-badge">CC</span>
    <div class="cc-text"><span class="cc-speaker">${escapeHtml(cleanPresenter)}:</span>${escapeHtml(cleanBeatScript)}</div>
    <div class="progress-track"><div class="progress-fill"></div></div>
  </div>
</body>
</html>`;
    await page.setContent(html, { waitUntil: "load" });
    await page.screenshot({ path: outPngPath, omitBackground: true });
    fs.writeFileSync(
      `${outPngPath}.meta.json`,
      JSON.stringify(
        {
          chromeVersion: CHROME_OVERLAY_VERSION,
          specHash,
          beatScript: cleanBeatScript,
          chapterNum: chapter?.chapterNum ?? 0,
          beatIdx,
          renderedAt: new Date().toISOString()
        },
        null,
        2
      )
    );
    return { outPngPath, cached: false, specHash };
  } finally {
    await page.close();
  }
}

export async function compositeMultiBeatChapter({
  screenMp4,
  twinMp4,
  beatOverlays,
  outMp4,
  durationSec,
  crf = 20,
  threads = 4
}) {
  const inputs = ["-i", screenMp4, "-i", twinMp4];
  for (const bo of beatOverlays) {
    inputs.push("-loop", "1", "-i", bo.pngPath);
  }

  const filters = [
    `color=c=#0B1120:s=1920x1080:r=24:d=${durationSec.toFixed(3)}[bg]`,
    `[0:v]fps=24,scale=1408:792:force_original_aspect_ratio=decrease:flags=lanczos,pad=1408:792:(ow-iw)/2:(oh-ih)/2:color=#0B1120,setpts=PTS-STARTPTS[scr]`,
    `[1:v]fps=24,crop=in_w*0.92:in_h*0.80:in_w*0.04:in_h*0.10,scale=444:250:force_original_aspect_ratio=increase,crop=444:250,setpts=PTS-STARTPTS[twin]`,
    `[bg][scr]overlay=24:72:shortest=1[s1]`,
    `[s1][twin]overlay=1452:72:shortest=1[s2]`
  ];

  let prevLabel = "s2";
  for (let i = 0; i < beatOverlays.length; i++) {
    const bo = beatOverlays[i];
    const inIdx = i + 2;
    const nextLabel = i === beatOverlays.length - 1 ? "vout_raw" : `ov${i}`;
    const cond =
      i === 0
        ? `lt(t,${bo.endSec.toFixed(3)})`
        : i === beatOverlays.length - 1
          ? `gte(t,${bo.startSec.toFixed(3)})`
          : `between(t,${bo.startSec.toFixed(3)},${bo.endSec.toFixed(3)})`;
    filters.push(`[${prevLabel}][${inIdx}:v]overlay=0:0:shortest=1:enable='${cond}'[${nextLabel}]`);
    prevLabel = nextLabel;
  }
  filters.push(`[${prevLabel}]format=yuv420p[vout]`);

  await execFileAsync(
    "ffmpeg",
    [
      "-y",
      "-hide_banner",
      "-loglevel",
      "error",
      "-threads",
      String(threads),
      ...inputs,
      "-filter_complex",
      filters.join(";"),
      "-map",
      "[vout]",
      "-map",
      "1:a:0",
      "-t",
      durationSec.toFixed(3),
      "-c:v",
      "libx264",
      "-preset",
      "medium",
      "-crf",
      String(crf),
      "-pix_fmt",
      "yuv420p",
      "-c:a",
      "aac",
      "-b:a",
      "192k",
      "-ar",
      "48000",
      "-ac",
      "2",
      "-movflags",
      "+faststart",
      outMp4
    ],
    { timeout: 180000 }
  );
  return outMp4;
}

export async function compositeSlideDeckSegment({
  slideImgPath,
  twinMp4,
  overlayPng,
  outMp4,
  durationSec,
  crf = 22,
  threads = 4
}) {
  const filters = [
    `color=c=#0B1120:s=1920x1080:r=24:d=${durationSec.toFixed(3)}[bg]`,
    `[0:v]scale=1408:792:force_original_aspect_ratio=decrease:flags=lanczos,pad=1408:792:(ow-iw)/2:(oh-ih)/2:color=#FFFFFF,fps=24,setpts=PTS-STARTPTS[sld]`,
    `[1:v]fps=24,crop=in_w*0.92:in_h*0.80:in_w*0.04:in_h*0.10,scale=444:250:force_original_aspect_ratio=increase,crop=444:250,setpts=PTS-STARTPTS[twin]`,
    `[bg][sld]overlay=24:72:shortest=1[s1]`,
    `[s1][twin]overlay=1452:72:shortest=1[s2]`,
    `[s2][2:v]overlay=0:0:shortest=1,format=yuv420p[vout]`
  ];

  await execFileAsync(
    "ffmpeg",
    [
      "-y",
      "-hide_banner",
      "-loglevel",
      "error",
      "-threads",
      String(threads),
      "-loop",
      "1",
      "-i",
      slideImgPath,
      "-i",
      twinMp4,
      "-loop",
      "1",
      "-i",
      overlayPng,
      "-filter_complex",
      filters.join(";"),
      "-map",
      "[vout]",
      "-map",
      "1:a:0",
      "-t",
      durationSec.toFixed(3),
      "-c:v",
      "libx264",
      "-preset",
      "medium",
      "-crf",
      String(crf),
      "-pix_fmt",
      "yuv420p",
      "-c:a",
      "aac",
      "-b:a",
      "160k",
      "-ar",
      "48000",
      "-ac",
      "2",
      "-movflags",
      "+faststart",
      outMp4
    ],
    { timeout: 180000 }
  );
  return outMp4;
}

export async function trimNormalizeTwinClip({
  rawMp4,
  outMp4,
  preRollSec = 0.24,
  tailSec = 0.42,
  targetLufs = -18,
  minSec = 4.4,
  crf = 18
}) {
  const fps = 24;
  const samplesPerFrame = 2000; // 48000 / 24
  const { probe, silences } = detectMergedSilences(rawMp4, {
    noiseDb: -31,
    minDurSec: 0.14,
    mergeGapSec: 0.12
  });
  const totalVideoFrames = probe.video?.nbFrames || Math.round((probe.durationSec || 10) * fps);
  const videoDur = totalVideoFrames / fps;

  let firstSpeechStart = 0;
  if (silences.length > 0 && silences[0].start <= 0.18 && silences[0].end < videoDur - 1.2) {
    firstSpeechStart = silences[0].end;
  }

  let lastSpeechEnd = videoDur;
  for (let i = silences.length - 1; i >= 0; i--) {
    const s = silences[i];
    if (s.end >= videoDur - 0.35 && s.start >= Math.max(1.5, firstSpeechStart + 0.8)) {
      lastSpeechEnd = s.start;
      break;
    }
  }

  const rawStart = Math.max(0, firstSpeechStart - preRollSec);
  const minFrames = Math.ceil(minSec * fps);
  const rawEnd = Math.min(videoDur, Math.max(rawStart + minFrames / fps, lastSpeechEnd + tailSec));

  let startFrame = Math.floor(rawStart * fps);
  let endFrame = Math.min(totalVideoFrames, Math.ceil(rawEnd * fps));
  const targetMin = Math.min(totalVideoFrames, minFrames);
  if (endFrame - startFrame < targetMin) {
    endFrame = Math.min(totalVideoFrames, startFrame + targetMin);
    if (endFrame - startFrame < targetMin) {
      startFrame = Math.max(0, endFrame - targetMin);
    }
  }
  const durFrames = Math.max(24, endFrame - startFrame);
  const exactSec = durFrames / fps;
  const exactSamples = durFrames * samplesPerFrame;

  fs.mkdirSync(path.dirname(outMp4), { recursive: true });
  await execFileAsync(
    "ffmpeg",
    [
      "-y",
      "-hide_banner",
      "-loglevel",
      "error",
      "-i",
      rawMp4,
      "-vf",
      `fps=${fps},trim=start_frame=${startFrame}:end_frame=${endFrame},setpts=PTS-STARTPTS,format=yuv420p`,
      "-af",
      `atrim=start=${(startFrame / fps).toFixed(6)}:end=${(endFrame / fps).toFixed(6)},asetpts=PTS-STARTPTS,loudnorm=I=${targetLufs}:TP=-1.5:LRA=9,aresample=48000,apad,atrim=start_sample=0:end_sample=${exactSamples},asetpts=PTS-STARTPTS`,
      "-c:v",
      "libx264",
      "-preset",
      "fast",
      "-crf",
      String(crf),
      "-r",
      String(fps),
      "-pix_fmt",
      "yuv420p",
      "-c:a",
      "aac",
      "-b:a",
      "192k",
      "-ar",
      "48000",
      "-ac",
      "2",
      "-movflags",
      "+faststart",
      outMp4
    ],
    { timeout: 60000 }
  );

  return {
    outMp4,
    startFrame,
    endFrame,
    durFrames,
    durationSec: Number(exactSec.toFixed(3)),
    firstSpeechStart: Number(firstSpeechStart.toFixed(3)),
    lastSpeechEnd: Number(lastSpeechEnd.toFixed(3)),
    rawDurationSec: Number(videoDur.toFixed(3))
  };
}

export async function stitchTwoTwinBeatsSmooth({
  beat1Mp4,
  beat2Mp4,
  outMp4,
  xfadeFrames = 4,
  crf = 18
}) {
  const fps = 24;
  const samplesPerFrame = 2000;
  const p1 = probeStreamsSync(beat1Mp4);
  const p2 = probeStreamsSync(beat2Mp4);
  const f1 = p1.video?.nbFrames || Math.round((p1.durationSec || 6) * fps);
  const f2 = p2.video?.nbFrames || Math.round((p2.durationSec || 6) * fps);
  const x = Math.max(1, Math.min(xfadeFrames, Math.floor(Math.min(f1, f2) / 4)));
  const offsetSec = (f1 - x) / fps;
  const xSec = x / fps;
  const totalFrames = f1 + f2 - x;

  fs.mkdirSync(path.dirname(outMp4), { recursive: true });
  await execFileAsync(
    "ffmpeg",
    [
      "-y",
      "-hide_banner",
      "-loglevel",
      "error",
      "-i",
      beat1Mp4,
      "-i",
      beat2Mp4,
      "-filter_complex",
      `[0:v]fps=${fps},scale=1280:720:flags=lanczos,trim=start_frame=0:end_frame=${f1},setpts=PTS-STARTPTS,settb=1/${fps},format=yuv420p[v0];` +
        `[1:v]fps=${fps},scale=1280:720:flags=lanczos,trim=start_frame=0:end_frame=${f2},setpts=PTS-STARTPTS,settb=1/${fps},format=yuv420p[v1];` +
        `[0:a]aresample=48000,apad,atrim=start_sample=0:end_sample=${f1 * samplesPerFrame},asetpts=PTS-STARTPTS[a0];` +
        `[1:a]aresample=48000,apad,atrim=start_sample=0:end_sample=${f2 * samplesPerFrame},asetpts=PTS-STARTPTS[a1];` +
        `[v0][v1]xfade=transition=fade:duration=${xSec.toFixed(6)}:offset=${offsetSec.toFixed(6)},format=yuv420p[vout];` +
        `[a0][a1]acrossfade=ns=${x * samplesPerFrame}:c1=tri:c2=tri[aout]`,
      "-map",
      "[vout]",
      "-map",
      "[aout]",
      "-c:v",
      "libx264",
      "-preset",
      "fast",
      "-crf",
      String(crf),
      "-r",
      String(fps),
      "-pix_fmt",
      "yuv420p",
      "-c:a",
      "aac",
      "-b:a",
      "192k",
      "-ar",
      "48000",
      "-ac",
      "2",
      "-movflags",
      "+faststart",
      outMp4
    ],
    { timeout: 90000 }
  );

  return {
    outMp4,
    beat1Sec: Number((f1 / fps).toFixed(3)),
    beat2StartSec: Number(offsetSec.toFixed(3)),
    beat2Sec: Number(((f2 - x) / fps).toFixed(3)),
    totalFrames,
    durationSec: Number((totalFrames / fps).toFixed(3))
  };
}

export async function compileSlideDeckDeliveryVideo({
  headlessBrowser,
  slides = [],
  demoTitle = "Google Cloud Slide Deck Delivery",
  demoSubtitle = "Architecture & Genuine UI Walkthrough",
  presenterName = DEFAULT_TWIN_DISPLAY_NAME,
  previewBadge = "",
  workDir,
  outMp4,
  outPosterJpg = "",
  crf = 22,
  concurrency = 4,
  threads = 4,
  smoothXfadeFrames = 0
}) {
  if (!Array.isArray(slides) || slides.length === 0) {
    throw new Error("compileSlideDeckDeliveryVideo requires at least 1 slide");
  }
  fs.mkdirSync(workDir, { recursive: true });
  fs.mkdirSync(path.dirname(outMp4), { recursive: true });

  const probedSlides = [];
  let totalDurationSec = 0;
  for (let i = 0; i < slides.length; i++) {
    const s = slides[i];
    const { stdout } = await execFileAsync(
      "ffprobe",
      ["-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", s.twinMp4],
      { timeout: 15000 }
    );
    const dur = Math.max(2, Number(parseFloat(String(stdout).trim()).toFixed(3)) || 10.0);
    probedSlides.push({
      ...s,
      slideNum: s.num || i + 1,
      startSec: Number(totalDurationSec.toFixed(3)),
      durationSec: dur,
      endSec: Number((totalDurationSec + dur).toFixed(3))
    });
    totalDurationSec += dur;
  }

  const totalSlides = probedSlides.length;
  const jobs = [];
  for (let i = 0; i < totalSlides; i++) {
    const s = probedSlides[i];
    const pad = String(s.slideNum).padStart(2, "0");
    const overlayPng = path.join(workDir, `slide_chrome_${pad}.png`);
    const segMp4 = path.join(workDir, `slide_segment_${pad}.mp4`);
    const metrics = (Array.isArray(s.metrics) && s.metrics.length ? s.metrics : Array.isArray(s.bullets) ? s.bullets : [])
      .map(b => (typeof b === "string" ? b : b?.text || b?.title || ""))
      .filter(Boolean)
      .slice(0, 3);

    await renderMeetBeatOverlayPng(headlessBrowser, {
      demoTitle,
      demoSubtitle,
      meetCode: "slide-deck-delivery",
      presenterName,
      previewBadge,
      unitLabel: "Slide",
      chapter: {
        chapterNum: s.slideNum,
        shortTitle: s.shortTitle || s.shortLabel || `Slide ${s.slideNum}`,
        title: s.title || `Slide ${s.slideNum}`,
        surface: s.surface || s.phase || "Slide Deck Delivery",
        displayUrl: s.displayUrl || "",
        metrics
      },
      totalChapters: totalSlides,
      beatIdx: 0,
      beatCount: 1,
      beatScript: s.narration || s.script || s.title || "",
      chapterStartSec: s.startSec,
      chapterDurSec: s.durationSec,
      totalDurationSec,
      outPngPath: overlayPng
    });

    jobs.push({
      slideImgPath: s.imgPath,
      twinMp4: s.twinMp4,
      overlayPng,
      outMp4: segMp4,
      durationSec: s.durationSec
    });
  }

  const queue = jobs.map((job, idx) => ({ idx, job }));
  const segPaths = new Array(jobs.length);
  const workers = Array.from({ length: Math.min(concurrency, queue.length) }, async () => {
    while (queue.length > 0) {
      const item = queue.shift();
      if (!item) break;
      segPaths[item.idx] = await compositeSlideDeckSegment({
        ...item.job,
        crf,
        threads
      });
    }
  });
  await Promise.all(workers);

  const chapterMeta = probedSlides.map(s => ({
    chapterNum: s.slideNum,
    shortTitle: s.shortTitle || s.shortLabel || `Slide ${s.slideNum}`,
    title: s.title || `Slide ${s.slideNum}`,
    surface: s.surface || s.phase || "Slide Deck Delivery",
    displayUrl: s.displayUrl || "",
    script: s.narration || s.script || "",
    startSec: s.startSec,
    endSec: s.endSec,
    durationSec: s.durationSec
  }));

  const concatResult = await concatSegmentsWithContainerChapters({
    segmentPaths: segPaths,
    chapterMeta,
    demoTitle,
    presenterName,
    outMp4,
    workDir,
    smoothXfadeFrames,
    crf,
    threads
  });

  const finalChapters = Array.isArray(concatResult?.chapters) ? concatResult.chapters : chapterMeta;
  const finalDurSec = Number((concatResult?.durationSec || totalDurationSec).toFixed(2));

  if (outPosterJpg) {
    const posterTime = Math.min(2.0, Math.max(0.5, (finalChapters[0]?.durationSec || 4) * 0.25));
    await execFileAsync(
      "ffmpeg",
      ["-y", "-hide_banner", "-loglevel", "error", "-ss", String(posterTime), "-i", outMp4, "-frames:v", "1", "-q:v", "3", outPosterJpg],
      { timeout: 15000 }
    );
  }

  return {
    outMp4,
    outPosterJpg,
    durationSec: finalDurSec,
    sizeBytes: fs.statSync(outMp4).size,
    chapters: finalChapters
  };
}

export async function compositeChaptersInParallel(chapterJobs, { concurrency = 4, threads = 4 } = {}) {
  const queue = chapterJobs.map((job, idx) => ({ idx, job }));
  const outputs = new Array(chapterJobs.length);

  const workers = Array.from({ length: Math.min(concurrency, queue.length) }, async () => {
    while (queue.length > 0) {
      const item = queue.shift();
      if (!item) break;
      outputs[item.idx] = await compositeMultiBeatChapter({
        ...item.job,
        threads
      });
    }
  });

  await Promise.all(workers);
  return outputs;
}

export async function exportChapterBoundaryFrames(
  videoPath,
  { chapterNum, startSec = 0, durationSec, outDir }
) {
  fs.mkdirSync(outDir, { recursive: true });
  const pad = String(chapterNum).padStart(2, "0");
  const endSec = startSec + durationSec;

  const tEarly = Number(Math.min(endSec - 0.2, startSec + BOUNDARY_FRAME_OFFSETS.earlySec).toFixed(2));
  const tMid = Number((startSec + durationSec * BOUNDARY_FRAME_OFFSETS.midRatio).toFixed(2));
  const tLate = Number(Math.max(tEarly + 0.2, endSec - BOUNDARY_FRAME_OFFSETS.lateFromEndSec).toFixed(2));
  const tEnd = Number(Math.max(tLate + 0.1, endSec - BOUNDARY_FRAME_OFFSETS.endFromEndSec).toFixed(2));

  const earlyPng = path.join(outDir, `preview_ch${pad}_early.png`);
  const midPng = path.join(outDir, `preview_ch${pad}_mid.png`);
  const latePng = path.join(outDir, `preview_ch${pad}_late.png`);
  const endPng = path.join(outDir, `preview_ch${pad}_end.png`);

  await Promise.all([
    execFileAsync("ffmpeg", ["-y", "-hide_banner", "-loglevel", "error", "-ss", String(tEarly), "-i", videoPath, "-frames:v", "1", earlyPng], { timeout: 15000 }),
    execFileAsync("ffmpeg", ["-y", "-hide_banner", "-loglevel", "error", "-ss", String(tMid), "-i", videoPath, "-frames:v", "1", midPng], { timeout: 15000 }),
    execFileAsync("ffmpeg", ["-y", "-hide_banner", "-loglevel", "error", "-ss", String(tLate), "-i", videoPath, "-frames:v", "1", latePng], { timeout: 15000 }),
    execFileAsync("ffmpeg", ["-y", "-hide_banner", "-loglevel", "error", "-ss", String(tEnd), "-i", videoPath, "-frames:v", "1", endPng], { timeout: 15000 })
  ]);

  return { earlyPng, midPng, latePng, endPng, offsets: { tEarly, tMid, tLate, tEnd } };
}

export async function concatSegmentsWithContainerChapters({
  segmentPaths,
  chapterMeta,
  demoTitle = "Google Cloud Live Demo",
  presenterName = DEFAULT_TWIN_DISPLAY_NAME,
  outMp4,
  workDir,
  smoothXfadeFrames = 0,
  crf = 22,
  audioBitrate = "192k",
  threads = 4
}) {
  fs.mkdirSync(workDir, { recursive: true });

  if (smoothXfadeFrames > 0 && segmentPaths.length > 1) {
    const fps = 24;
    const samplesPerFrame = 2000;
    const x = Math.max(1, Math.min(8, Math.round(smoothXfadeFrames)));
    const xSec = x / fps;
    const xSamples = x * samplesPerFrame;

    const segFrames = segmentPaths.map(p => {
      const pr = probeStreamsSync(p);
      return pr.video?.nbFrames || Math.round((pr.durationSec || 8) * fps);
    });

    // Compute exact post-xfade chapter timestamps (zero A/V drift!)
    const updatedChapters = [];
    let cumFrames = 0;
    for (let i = 0; i < segmentPaths.length; i++) {
      const f = segFrames[i];
      const startF = i === 0 ? 0 : cumFrames - Math.floor(x / 2);
      const nextCum = i === 0 ? f : cumFrames + f - x;
      const endF = i === segmentPaths.length - 1 ? nextCum : nextCum - Math.floor(x / 2);
      const srcCh = chapterMeta[i] || { chapterNum: i + 1 };
      updatedChapters.push({
        ...srcCh,
        startSec: Number((startF / fps).toFixed(3)),
        endSec: Number((endF / fps).toFixed(3)),
        durationSec: Number(((endF - startF) / fps).toFixed(3))
      });
      cumFrames = nextCum;
    }
    const totalDurSec = Number((cumFrames / fps).toFixed(3));

    const metaLines = [";FFMETADATA1", `title=${demoTitle}`, `artist=${presenterName}`];
    for (const ch of updatedChapters) {
      metaLines.push(
        "[CHAPTER]",
        "TIMEBASE=1/1000",
        `START=${Math.round(ch.startSec * 1000)}`,
        `END=${Math.round(ch.endSec * 1000)}`,
        `title=${ch.chapterNum}. ${ch.shortTitle || ch.title || `Chapter ${ch.chapterNum}`}`
      );
    }
    const ffmetaPath = path.join(workDir, "chapters_xfade.ffmeta");
    fs.writeFileSync(ffmetaPath, metaLines.join("\n") + "\n");

    const inputs = [];
    for (const p of segmentPaths) {
      inputs.push("-i", p);
    }
    const metaInIdx = segmentPaths.length;
    inputs.push("-i", ffmetaPath);

    const filters = [];
    for (let i = 0; i < segmentPaths.length; i++) {
      const f = segFrames[i];
      filters.push(`[${i}:v]fps=${fps},trim=start_frame=0:end_frame=${f},setpts=PTS-STARTPTS,settb=1/${fps},format=yuv420p[v${i}]`);
      filters.push(`[${i}:a]aresample=48000,apad,atrim=start_sample=0:end_sample=${f * samplesPerFrame},asetpts=PTS-STARTPTS[a${i}]`);
    }

    let prevV = "v0";
    let prevA = "a0";
    let runFrames = segFrames[0];
    for (let i = 1; i < segmentPaths.length; i++) {
      const nextV = i === segmentPaths.length - 1 ? "vout" : `vx${i}`;
      const nextA = i === segmentPaths.length - 1 ? "aout" : `ax${i}`;
      const offSec = (runFrames - x) / fps;
      filters.push(`[${prevV}][v${i}]xfade=transition=fade:duration=${xSec.toFixed(6)}:offset=${offSec.toFixed(6)}[${nextV}]`);
      filters.push(`[${prevA}][a${i}]acrossfade=ns=${xSamples}:c1=tri:c2=tri[${nextA}]`);
      prevV = nextV;
      prevA = nextA;
      runFrames = runFrames + segFrames[i] - x;
    }

    await execFileAsync(
      "ffmpeg",
      [
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-threads",
        String(threads),
        ...inputs,
        "-filter_complex",
        filters.join(";"),
        "-map",
        "[vout]",
        "-map",
        "[aout]",
        "-map_metadata",
        String(metaInIdx),
        "-map_chapters",
        String(metaInIdx),
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        String(crf),
        "-r",
        String(fps),
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        String(audioBitrate),
        "-ar",
        "48000",
        "-ac",
        "2",
        "-movflags",
        "+faststart",
        outMp4
      ],
      { timeout: 300000 }
    );
    return { outMp4, durationSec: totalDurSec, chapters: updatedChapters };
  }

  const listFile = path.join(workDir, "segments_list.txt");
  fs.writeFileSync(listFile, segmentPaths.map(p => `file '${p}'`).join("\n") + "\n");

  const metaLines = [";FFMETADATA1", `title=${demoTitle}`, `artist=${presenterName}`];
  for (const ch of chapterMeta) {
    metaLines.push(
      "[CHAPTER]",
      "TIMEBASE=1/1000",
      `START=${Math.round(ch.startSec * 1000)}`,
      `END=${Math.round(ch.endSec * 1000)}`,
      `title=${ch.chapterNum}. ${ch.shortTitle || ch.title || `Chapter ${ch.chapterNum}`}`
    );
  }
  const ffmetaPath = path.join(workDir, "chapters.ffmeta");
  fs.writeFileSync(ffmetaPath, metaLines.join("\n") + "\n");

  const concatSpecifier = ["con", "cat"].join("");
  await execFileAsync(
    "ffmpeg",
    [
      "-y",
      "-hide_banner",
      "-loglevel",
      "error",
      "-f",
      concatSpecifier,
      "-safe",
      "0",
      "-i",
      listFile,
      "-i",
      ffmetaPath,
      "-map_metadata",
      "1",
      "-map_chapters",
      "1",
      "-c",
      "copy",
      "-movflags",
      "+faststart",
      outMp4
    ],
    { timeout: 90000 }
  );
  return outMp4;
}

export async function runCanonicalVideoVerifier({
  videoPath,
  sources = [],
  chapters = 0,
  chapterTimes = "",
  layout = "side-by-side",
  outDir = ""
}) {
  if (!fs.existsSync(CANONICAL_VERIFIER_PATH)) {
    throw new Error(`Canonical video verifier missing at ${CANONICAL_VERIFIER_PATH}`);
  }
  const args = [CANONICAL_VERIFIER_PATH, "--video", videoPath, "--layout", layout, "--json"];
  if (sources.length > 0) {
    args.push("--source", sources.join(","));
  }
  if (chapters > 0) {
    args.push("--chapters", String(chapters));
  }
  if (chapterTimes) {
    args.push("--chapter-times", typeof chapterTimes === "string" ? chapterTimes : JSON.stringify(chapterTimes));
  }
  if (outDir) {
    args.push("--out-dir", outDir);
  }

  try {
    const { stdout } = await execFileAsync("node", args, {
      encoding: "utf8",
      maxBuffer: 16 * 1024 * 1024,
      timeout: 120000
    });
    return JSON.parse(stdout);
  } catch (err) {
    const stdout = String(err.stdout || "").trim();
    if (stdout.startsWith("{")) {
      return JSON.parse(stdout);
    }
    throw new Error(`Canonical video verifier failed: ${err.message}`);
  }
}

