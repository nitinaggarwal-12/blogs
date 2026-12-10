/**
 * Seamless Live Meet Video Assembler v2 (`tools/demo-video-engine/seamlessMeetAssembler.mjs`)
 * =========================================================================================
 * Eliminates 2.0-3.5s dead-silence pauses, abrupt hard jump cuts, A/V lip-sync drift,
 * and caption cue desync across decoupled Dual-Stream Meet recordings while preserving
 * 100% authentic real-time 24fps X11 footage and leaving raw Pure Omni 1.2 `twin_clips/`
 * and `omni-video/` source files completely untouched.
 *
 * Key Invariants:
 *  - Exact frame quantization at 24fps (k/24) + exact 48kHz audio sample count (durFrames * 2000).
 *  - Per-beat unit check asserting audioSamples === durFrames * 2000 (0.000ms internal drift).
 *  - Lossless ffv1 + pcm_s16le intermediates in `recordings/work/seamless/` (ZERO `.qa.json`).
 *  - Pairwise chunk folding when N > 10 beats to bound filtergraph depth with zero generational loss.
 *  - Explicit VBV `-maxrate X -bufsize 2X` ladder enforcing <= 27 MiB on every output MP4.
 *  - Atomic backup -> `.staging/` -> full verification -> rename swap protocol (P0-1).
 */

import { execFile, execFileSync, spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { promisify } from "node:util";

import { CANONICAL_VERIFIER_PATH, DEFAULT_TWIN_DISPLAY_NAME } from "./assetConfig.mjs";

const execFileAsync = promisify(execFile);

export const SEAMLESS_FPS = 24;
export const SEAMLESS_SAMPLE_RATE = 48000;
export const SEAMLESS_SAMPLES_PER_FRAME = SEAMLESS_SAMPLE_RATE / SEAMLESS_FPS; // 2000
export const SEAMLESS_XFADE_FRAMES = 4; // 0.166667s exact
export const SEAMLESS_XFADE_SEC = SEAMLESS_XFADE_FRAMES / SEAMLESS_FPS;
export const SEAMLESS_PRE_ROLL_SEC = 0.22; // > 0.1667s xfade to prevent speech onset clipping
export const SEAMLESS_TAIL_SEC = 0.35; // crisp natural breath
export const SEAMLESS_MIN_BEAT_FRAMES = Math.ceil(4.3 * SEAMLESS_FPS); // 104 frames (4.333s -> 4.167s >= 4.0s chapter min)
export const SEAMLESS_MAX_MP4_BYTES = 27 * 1024 * 1024; // 27 MiB safety ceiling for standard short MP4s
export const SEAMLESS_MAX_LONGFORM_MP4_BYTES = 82 * 1024 * 1024; // 82 MiB Studio-HD ceiling for 10-min _deepdive MP4s (< 100 MiB GitHub limit; streamed chunked/ranged on Cloud Run)
export const SEAMLESS_ENGINE_VERSION = "v2";

/**
 * Legacy manifest overwrite guard (R2 P2-5 / P2-10): prevents legacy Atelier recorders
 * from silently overwriting a Meet v2 seamless recording or flipping externalReady in place.
 */
export function assertNotProtectedByMeetV2(manifestPath, argv = process.argv) {
  if (!manifestPath || !fs.existsSync(manifestPath)) return;
  if (Array.isArray(argv) && argv.includes("--force-overwrite-v2")) return;
  try {
    const prev = JSON.parse(fs.readFileSync(manifestPath, "utf8"));
    if (prev?.protectedByMeetV2 === true || prev?.seamlessEngineVersion === SEAMLESS_ENGINE_VERSION) {
      throw new Error(
        `Refusing to overwrite Meet v2 protected manifest ${manifestPath}. Use retime_meet_seamless.mjs / continuousLiveWalkthrough.mjs or pass --force-overwrite-v2 explicitly.`
      );
    }
  } catch (err) {
    if (String(err?.message || "").includes("Refusing to overwrite Meet v2")) throw err;
  }
}

const SCRATCH_BACKUP_ROOT = path.join(
  os.homedir(),
  ".cache",
  "ge_blogs_meet_work",
  "meet_v2_backups"
);

export function probeStreamsSync(filePath) {
  const raw = execFileSync(
    "ffprobe",
    [
      "-v",
      "error",
      "-show_entries",
      "format=duration,size:stream=index,codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,nb_frames,duration,sample_rate,channels",
      "-of",
      "json",
      filePath
    ],
    { encoding: "utf8", maxBuffer: 8 * 1024 * 1024 }
  );
  const data = JSON.parse(raw);
  const streams = data.streams || [];
  const v = streams.find(s => s.codec_type === "video") || null;
  const a = streams.find(s => s.codec_type === "audio") || null;
  const formatDur = Number(data.format?.duration || 0);
  const vDur = Number(v?.duration || formatDur || 0);
  const aDur = Number(a?.duration || formatDur || 0);
  const vFrames = Number(v?.nb_frames || 0) || Math.round(vDur * SEAMLESS_FPS);
  const aSamples = a ? Math.round(aDur * Number(a.sample_rate || SEAMLESS_SAMPLE_RATE)) : 0;
  return {
    durationSec: formatDur,
    sizeBytes: Number(data.format?.size || (fs.existsSync(filePath) ? fs.statSync(filePath).size : 0)),
    video: v
      ? {
          codec: v.codec_name,
          width: Number(v.width || 0),
          height: Number(v.height || 0),
          durationSec: vDur,
          nbFrames: vFrames
        }
      : null,
    audio: a
      ? {
          codec: a.codec_name,
          sampleRate: Number(a.sample_rate || 0),
          channels: Number(a.channels || 0),
          durationSec: aDur,
          nbSamples: aSamples
        }
      : null
  };
}

/**
 * Runs ffmpeg silencedetect and merges micro-blips (gaps < mergeGapSec) so trailing clicks
 * (e.g. a 0.01s click at t=9.80s) never leave 1.4s+ of dead air.
 */
export function detectMergedSilences(filePath, { noiseDb = -30, minDurSec = 0.18, mergeGapSec = 0.15 } = {}) {
  const probe = probeStreamsSync(filePath);
  const totalDur = probe.audio?.durationSec || probe.durationSec || 0;
  const res = spawnSync(
    "ffmpeg",
    ["-hide_banner", "-i", filePath, "-af", `silencedetect=noise=${noiseDb}dB:d=${minDurSec}`, "-f", "null", "-"],
    { encoding: "utf8", maxBuffer: 16 * 1024 * 1024 }
  );
  const stderr = res.stderr || "";
  const raw = [];
  let curStart = null;
  for (const line of stderr.split(/\r?\n/)) {
    const ms = /silence_start:\s*([\d.]+)/.exec(line);
    if (ms) {
      curStart = parseFloat(ms[1]);
      continue;
    }
    const me = /silence_end:\s*([\d.]+)/.exec(line);
    if (me) {
      const end = parseFloat(me[1]);
      const start = curStart !== null ? curStart : Math.max(0, end - minDurSec);
      raw.push({ start, end });
      curStart = null;
    }
  }
  if (curStart !== null && totalDur > curStart) {
    raw.push({ start: curStart, end: totalDur });
  }
  raw.sort((a, b) => a.start - b.start);
  const merged = [];
  for (const seg of raw) {
    if (merged.length > 0 && seg.start - merged[merged.length - 1].end < mergeGapSec) {
      merged[merged.length - 1].end = Math.max(merged[merged.length - 1].end, seg.end);
    } else {
      merged.push({ ...seg });
    }
  }
  return { probe, silences: merged };
}

/**
 * Detects exact frame-quantized active speech trim window [startFrame, endFrame] on one raw Omni clip.
 */
export function detectActiveSpeechBounds(
  clipPath,
  {
    fps = SEAMLESS_FPS,
    preRollSec = SEAMLESS_PRE_ROLL_SEC,
    tailSec = SEAMLESS_TAIL_SEC,
    minFrames = SEAMLESS_MIN_BEAT_FRAMES
  } = {}
) {
  const { probe, silences } = detectMergedSilences(clipPath, {
    noiseDb: -30,
    minDurSec: 0.18,
    mergeGapSec: 0.15
  });
  const totalVideoFrames = probe.video?.nbFrames || Math.round((probe.durationSec || 10) * fps);
  const videoDur = totalVideoFrames / fps;

  // Leading silence starts near t=0 (<= 0.15s)
  let firstSpeechStart = 0;
  if (silences.length > 0 && silences[0].start <= 0.15 && silences[0].end < videoDur - 1.0) {
    firstSpeechStart = silences[0].end;
  }

  // Trailing silence reaches near end of audio/video (within 0.35s of video end)
  let lastSpeechEnd = videoDur;
  for (let i = silences.length - 1; i >= 0; i--) {
    const s = silences[i];
    if (s.end >= videoDur - 0.35 && s.start >= Math.max(1.5, firstSpeechStart + 0.8)) {
      lastSpeechEnd = s.start;
      break;
    }
  }

  const rawStart = Math.max(0, firstSpeechStart - preRollSec);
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

  const durFrames = endFrame - startFrame;
  return {
    clipPath,
    totalVideoFrames,
    firstSpeechStart: Number(firstSpeechStart.toFixed(3)),
    lastSpeechEnd: Number(lastSpeechEnd.toFixed(3)),
    startFrame,
    endFrame,
    durFrames,
    startSec: Number((startFrame / fps).toFixed(6)),
    endSec: Number((endFrame / fps).toFixed(6)),
    durSec: Number((durFrames / fps).toFixed(6)),
    silences
  };
}

/**
 * Single canonical frame-quantized timeline model (P1-2, P1-3, P1-4, P2-3).
 * Computes exact S_i, E_i, effectiveDurSec, chapter bounds, and service-segment frame targets.
 */
export function computeSeamlessTimeline(chaptersWithBeats, { fps = SEAMLESS_FPS, xfadeFrames = SEAMLESS_XFADE_FRAMES } = {}) {
  const flatBeats = [];
  let cursorFrames = 0;

  for (let cIdx = 0; cIdx < chaptersWithBeats.length; cIdx++) {
    const ch = chaptersWithBeats[cIdx];
    const beats = Array.isArray(ch.beats) && ch.beats.length > 0 ? ch.beats : [ch];
    for (let bIdx = 0; bIdx < beats.length; bIdx++) {
      const b = beats[bIdx];
      const bounds = b.bounds || detectActiveSpeechBounds(b.clipPath, { fps });
      flatBeats.push({
        globalIdx: flatBeats.length,
        chapterIdx: cIdx,
        chapterNum: ch.chapterNum || cIdx + 1,
        beatIdxInChapter: bIdx,
        beatNum: b.beatNum || bIdx + 1,
        clipPath: b.clipPath,
        script: String(b.script || b.transcript || ch.script || "").trim(),
        trimStartFrame: bounds.startFrame,
        trimEndFrame: bounds.endFrame,
        durFrames: bounds.durFrames,
        durSec: bounds.durFrames / fps,
        bounds
      });
    }
  }

  const N = flatBeats.length;
  for (let i = 0; i < N; i++) {
    const b = flatBeats[i];
    const isLast = i === N - 1;
    b.startFrame = cursorFrames;
    b.endFrame = cursorFrames + b.durFrames;
    b.effectiveDurFrames = isLast ? b.durFrames : b.durFrames - xfadeFrames;
    b.effectiveEndFrame = b.startFrame + b.effectiveDurFrames;
    b.startSec = Number((b.startFrame / fps).toFixed(4));
    b.endSec = Number((b.effectiveEndFrame / fps).toFixed(4));
    b.rawEndSec = Number((b.endFrame / fps).toFixed(4));
    b.effectiveDurSec = Number((b.effectiveDurFrames / fps).toFixed(4));
    cursorFrames += b.effectiveDurFrames;
  }

  const totalFrames = cursorFrames;
  const totalSec = Number((totalFrames / fps).toFixed(4));

  const chapters = chaptersWithBeats.map((ch, cIdx) => {
    const chBeats = flatBeats.filter(b => b.chapterIdx === cIdx);
    const first = chBeats[0];
    const last = chBeats[chBeats.length - 1];
    const startFrame = first.startFrame;
    const endFrame = last.effectiveEndFrame;
    const startSec = Number((startFrame / fps).toFixed(3));
    const endSec = Number((endFrame / fps).toFixed(3));
    const durationSec = Number(((endFrame - startFrame) / fps).toFixed(3));
    return {
      ...ch,
      chapterNum: ch.chapterNum || cIdx + 1,
      startFrame,
      endFrame,
      durFrames: endFrame - startFrame,
      startSec,
      endSec,
      durationSec,
      beats: chBeats.map(b => ({
        beatNum: b.beatNum,
        startSec: Number(b.startSec.toFixed(3)),
        endSec: Number(b.endSec.toFixed(3)),
        durationSec: Number(b.effectiveDurSec.toFixed(3)),
        script: b.script,
        clipPath: b.clipPath
      }))
    };
  });

  return {
    fps,
    xfadeFrames,
    xfadeSec: xfadeFrames / fps,
    totalFrames,
    totalSec,
    flatBeats,
    chapters
  };
}

/**
 * Given K contiguous chapter-index groups (service segments), returns exact target frames
 * for each segment so joining them with `xfadeFrames` yields exact `timeline.totalFrames`!
 */
export function computeServiceSegmentFrameTargets(timeline, chapterGroups) {
  const { fps, xfadeFrames, chapters } = timeline;
  return chapterGroups.map((chIndices, segIdx) => {
    const isLast = segIdx === chapterGroups.length - 1;
    const firstCh = chapters[chIndices[0]];
    const lastCh = chapters[chIndices[chIndices.length - 1]];
    const effectiveFrames = lastCh.endFrame - firstCh.startFrame;
    const recordFrames = isLast ? effectiveFrames : effectiveFrames + xfadeFrames;
    return {
      segmentIdx: segIdx,
      chapterIndices: chIndices,
      startFrame: firstCh.startFrame,
      effectiveFrames,
      recordFrames,
      recordSec: Number((recordFrames / fps).toFixed(4)),
      effectiveSec: Number((effectiveFrames / fps).toFixed(4))
    };
  });
}

/**
 * Extracts one trimmed beat to lossless `.mkv` (ffv1 + pcm_s16le) with exact frame count
 * and exact 48kHz audio sample count (durFrames * 2000), then hard-asserts exact parity!
 */
export async function extractExactLosslessBeat(beat, outMkvPath, { width = 1280, height = 720, fps = SEAMLESS_FPS } = {}) {
  const sf = beat.trimStartFrame;
  const ef = beat.trimEndFrame;
  const durFrames = beat.durFrames;
  const samplesPerFrame = SEAMLESS_SAMPLE_RATE / fps;
  const startSample = sf * samplesPerFrame;
  const endSample = ef * samplesPerFrame;
  const expectedSamples = durFrames * samplesPerFrame;
  const padWholeDur = ((ef / fps) + 0.5).toFixed(3);

  const vf = [
    `fps=${fps}`,
    `trim=start_frame=${sf}:end_frame=${ef}`,
    "setpts=PTS-STARTPTS",
    `scale=${width}:${height}:force_original_aspect_ratio=decrease`,
    `pad=${width}:${height}:(ow-iw)/2:(oh-ih)/2:color=black`,
    "format=yuv420p",
    "setsar=1",
    "settb=1/24000"
  ].join(",");

  const af = [
    `aformat=sample_fmts=fltp:sample_rates=${SEAMLESS_SAMPLE_RATE}:channel_layouts=stereo`,
    `apad=whole_dur=${padWholeDur}`,
    `atrim=start_sample=${startSample}:end_sample=${endSample}`,
    "asetpts=PTS-STARTPTS"
  ].join(",");

  fs.mkdirSync(path.dirname(outMkvPath), { recursive: true });
  await execFileAsync(
    "ffmpeg",
    [
      "-y",
      "-hide_banner",
      "-loglevel",
      "error",
      "-i",
      beat.clipPath,
      "-vf",
      vf,
      "-af",
      af,
      "-c:v",
      "ffv1",
      "-level",
      "3",
      "-c:a",
      "pcm_s16le",
      "-ar",
      String(SEAMLESS_SAMPLE_RATE),
      "-ac",
      "2",
      outMkvPath
    ],
    { timeout: 120000 }
  );

  // Per-beat exact A/V unit check (P2-2): count exact decoded video frames & exact 48kHz stereo PCM samples!
  const vCountRaw = execFileSync(
    "ffprobe",
    ["-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", outMkvPath],
    { encoding: "utf8" }
  ).trim();
  const actualVFrames = Number.parseInt(vCountRaw, 10) || 0;
  const pcmBytes = execFileSync(
    "ffmpeg",
    ["-v", "error", "-i", outMkvPath, "-vn", "-f", "s16le", "-ac", "2", "-ar", String(SEAMLESS_SAMPLE_RATE), "pipe:1"],
    { maxBuffer: 64 * 1024 * 1024 }
  ).length;
  const actualASamples = pcmBytes / 4;
  if (actualVFrames !== durFrames) {
    throw new Error(`Beat frame mismatch on ${path.basename(outMkvPath)}: expected ${durFrames}, got ${actualVFrames}`);
  }
  if (actualASamples !== expectedSamples) {
    throw new Error(
      `Beat audio sample mismatch on ${path.basename(outMkvPath)}: expected ${expectedSamples}, got ${actualASamples}`
    );
  }
  return { outMkvPath, durFrames, actualASamples, expectedSamples };
}

/**
 * Joins an array of lossless `.mkv` segments (with video + optional audio) via exact frame-offset
 * `xfade=transition=fade` (+ `acrossfade` when `hasAudio: true`), folding in lossless chunks of <= 8
 * when `segments.length > 10` so filtergraphs never explode and generational loss is zero!
 */
export async function xfadeJoinLosslessSegments(
  segments,
  outLosslessMkv,
  {
    hasAudio = true,
    xfadeFrames = SEAMLESS_XFADE_FRAMES,
    hardCut = false,
    fps = SEAMLESS_FPS,
    workDir
  } = {}
) {
  if (segments.length === 0) throw new Error("xfadeJoinLosslessSegments requires >= 1 segment");
  if (segments.length === 1) {
    fs.copyFileSync(segments[0].path, outLosslessMkv);
    return { path: outLosslessMkv, durFrames: segments[0].durFrames };
  }

  const xfadeSec = (xfadeFrames / fps).toFixed(6);

  const joinDirect = async (segs, targetPath, { trimOverlapOnLast = false } = {}) => {
    const args = ["-y", "-hide_banner", "-loglevel", "error"];
    for (const s of segs) args.push("-i", s.path);

    const filterParts = [];
    if (hardCut) {
      let accFrames = 0;
      const concatInputs = [];
      for (let i = 0; i < segs.length; i++) {
        const isLast = i === segs.length - 1;
        const keepFrames = (!isLast || trimOverlapOnLast)
          ? Math.max(1, segs[i].durFrames - xfadeFrames)
          : segs[i].durFrames;
        filterParts.push(
          `[${i}:v]trim=start_frame=0:end_frame=${keepFrames},setpts=PTS-STARTPTS,fps=${fps},format=yuv420p,setsar=1,settb=1/24000[v${i}]`
        );
        concatInputs.push(`[v${i}]`);
        accFrames += keepFrames;
      }
      filterParts.push(`${concatInputs.join("")}concat=n=${segs.length}:v=1:a=0[vout]`);
      if (hasAudio) {
        const trimDurSec = (xfadeFrames / fps).toFixed(6);
        for (let i = 0; i < segs.length; i++) {
          const isLast = i === segs.length - 1;
          const baseA = `[${i}:a]aformat=sample_fmts=fltp:sample_rates=${SEAMLESS_SAMPLE_RATE}:channel_layouts=stereo,asetpts=PTS-STARTPTS`;
          if (isLast && trimOverlapOnLast && xfadeFrames > 0) {
            const keepSec = (Math.max(1, segs[i].durFrames - xfadeFrames) / fps).toFixed(6);
            filterParts.push(`${baseA},atrim=0:${keepSec},asetpts=PTS-STARTPTS[a${i}]`);
          } else {
            filterParts.push(`${baseA}[a${i}]`);
          }
        }
        let curA = "a0";
        if (xfadeFrames > 0 && segs.length > 1) {
          for (let i = 1; i < segs.length; i++) {
            const nextA = i === segs.length - 1 ? "aout" : `ax${i}`;
            filterParts.push(`[${curA}][a${i}]acrossfade=d=${trimDurSec}:c1=tri:c2=tri[${nextA}]`);
            curA = nextA;
          }
        } else if (segs.length > 1) {
          const aIns = segs.map((_, i) => `[a${i}]`).join("");
          filterParts.push(`${aIns}concat=n=${segs.length}:v=0:a=1[aout]`);
          curA = "aout";
        }
        args.push("-filter_complex", filterParts.join(";"), "-map", "[vout]", "-map", `[${curA}]`, "-c:a", "pcm_s16le", "-ar", String(SEAMLESS_SAMPLE_RATE), "-ac", "2", "-c:v", "ffv1", "-level", "3", targetPath);
      } else {
        args.push("-filter_complex", filterParts.join(";"), "-map", "[vout]", "-an", "-c:v", "ffv1", "-level", "3", targetPath);
      }
      await execFileAsync("ffmpeg", args, { timeout: 600000, maxBuffer: 16 * 1024 * 1024 });
      return { path: targetPath, durFrames: accFrames };
    }

    for (let i = 0; i < segs.length; i++) {
      filterParts.push(`[${i}:v]fps=${fps},format=yuv420p,setsar=1,settb=1/24000,setpts=PTS-STARTPTS[v${i}]`);
      if (hasAudio) {
        filterParts.push(
          `[${i}:a]aformat=sample_fmts=fltp:sample_rates=${SEAMLESS_SAMPLE_RATE}:channel_layouts=stereo,asetpts=PTS-STARTPTS[a${i}]`
        );
      }
    }

    let curV = "v0";
    let curA = "a0";
    let accFrames = segs[0].durFrames;

    for (let i = 1; i < segs.length; i++) {
      const offsetFrames = accFrames - xfadeFrames;
      const offsetSec = (offsetFrames / fps).toFixed(6);
      const nextV = i === segs.length - 1 ? "vout" : `vx${i}`;
      filterParts.push(`[${curV}][v${i}]xfade=transition=fade:duration=${xfadeSec}:offset=${offsetSec}[${nextV}]`);
      curV = nextV;
      if (hasAudio) {
        const nextA = i === segs.length - 1 ? "aout" : `ax${i}`;
        filterParts.push(`[${curA}][a${i}]acrossfade=d=${xfadeSec}:c1=tri:c2=tri[${nextA}]`);
        curA = nextA;
      }
      accFrames = offsetFrames + segs[i].durFrames;
    }

    args.push("-filter_complex", filterParts.join(";"), "-map", `[${curV}]`);
    if (hasAudio) args.push("-map", `[${curA}]`, "-c:a", "pcm_s16le", "-ar", String(SEAMLESS_SAMPLE_RATE), "-ac", "2");
    else args.push("-an");
    args.push("-c:v", "ffv1", "-level", "3", targetPath);

    await execFileAsync("ffmpeg", args, { timeout: 600000, maxBuffer: 16 * 1024 * 1024 });
    return { path: targetPath, durFrames: accFrames };
  };

  if (segments.length <= 10) {
    return joinDirect(segments, outLosslessMkv);
  }

  // Pairwise lossless chunk folding (chunks of 8)
  const chunkSize = 8;
  const chunks = [];
  for (let i = 0; i < segments.length; i += chunkSize) {
    const slice = segments.slice(i, i + chunkSize);
    const isLastChunk = i + chunkSize >= segments.length;
    const chunkPath = path.join(workDir, `fold_chunk_${String(chunks.length).padStart(2, "0")}.mkv`);
    if (slice.length === 1) {
      if (hardCut && !isLastChunk) {
        const joined = await joinDirect(slice, chunkPath, { trimOverlapOnLast: true });
        chunks.push(joined);
      } else {
        chunks.push(slice[0]);
      }
    } else {
      const joined = await joinDirect(slice, chunkPath, { trimOverlapOnLast: hardCut && !isLastChunk });
      chunks.push(joined);
    }
  }
  if (hardCut) {
    // All non-final boundaries already trimmed exactly once; concatenate chunks cleanly with xfadeFrames=0
    return xfadeJoinLosslessSegments(chunks, outLosslessMkv, { hasAudio, xfadeFrames: 0, hardCut: true, fps, workDir });
  }
  return xfadeJoinLosslessSegments(chunks, outLosslessMkv, { hasAudio, xfadeFrames, hardCut, fps, workDir });
}

/**
 * Encodes a lossless `.mkv` (or MP4) to a web-ready H.264/AAC MP4 strictly <= maxBytes
 * using explicit VBV `-maxrate Xk -bufsize 2Xk` (never downscaling screen below 1280x720!).
 */
export async function encodeConstrainedVbrMp4(
  inputPath,
  outMp4Path,
  {
    hasAudio = true,
    maxBytes = SEAMLESS_MAX_MP4_BYTES,
    audioKbps = 128,
    minWidth = 0,
    minHeight = 0,
    ffmetaPath = null,
    fps = SEAMLESS_FPS
  } = {}
) {
  const probe = probeStreamsSync(inputPath);
  const dur = Math.max(1, probe.durationSec || 10);
  const isLongForm = dur > 240;
  const effMaxBytes = isLongForm ? Math.max(maxBytes, SEAMLESS_MAX_LONGFORM_MP4_BYTES) : maxBytes;
  const effAudioKbps = hasAudio ? audioKbps : 0;
  // Target bitrate with container headroom below cap (Studio-HD ~950-1050 kbps for 10m long-form!)
  const headroom = isLongForm ? 0.9 : 0.92;
  const maxTotalKbps = Math.floor(((effMaxBytes * headroom * 8) / 1000) / dur);
  const minVideoFloor = isLongForm ? 600 : 350;
  const targetVideoKbps = Math.max(minVideoFloor, Math.min(2600, maxTotalKbps - effAudioKbps));

  const ladder = isLongForm
    ? [
        { crf: 19, maxrate: targetVideoKbps, preset: "medium" },
        { crf: 21, maxrate: Math.max(650, Math.floor(targetVideoKbps * 0.88)), preset: "medium" },
        { crf: 23, maxrate: Math.max(550, Math.floor(targetVideoKbps * 0.76)), preset: "medium" },
        { crf: 25, maxrate: Math.max(450, Math.floor(targetVideoKbps * 0.64)), preset: "slow" }
      ]
    : [
        { crf: 23, maxrate: targetVideoKbps, preset: "medium" },
        { crf: 26, maxrate: Math.max(320, Math.floor(targetVideoKbps * 0.85)), preset: "medium" },
        { crf: 29, maxrate: Math.max(280, Math.floor(targetVideoKbps * 0.7)), preset: "medium" },
        { crf: 32, maxrate: Math.max(240, Math.floor(targetVideoKbps * 0.55)), preset: "medium" }
      ];

  const tmpOut = `${outMp4Path}.tmp.mp4`;
  for (const tier of ladder) {
    const bufsize = tier.maxrate * 2;
    const args = ["-nostdin", "-y", "-hide_banner", "-loglevel", "error", "-i", inputPath];
    if (ffmetaPath && fs.existsSync(ffmetaPath)) {
      args.push("-i", ffmetaPath, "-map", "0:v:0");
      if (hasAudio) args.push("-map", "0:a:0");
      args.push("-map_metadata", "1", "-map_chapters", "1");
    } else {
      args.push("-map", "0:v:0");
      if (hasAudio) args.push("-map", "0:a:0");
    }
    args.push(
      "-c:v",
      "libx264",
      "-preset",
      tier.preset || "medium",
      "-crf",
      String(tier.crf),
      "-maxrate",
      `${tier.maxrate}k`,
      "-bufsize",
      `${bufsize}k`,
      "-pix_fmt",
      "yuv420p",
      "-r",
      String(fps),
      "-g",
      String(fps * 2)
    );
    if (hasAudio) {
      args.push("-c:a", "aac", "-b:a", `${effAudioKbps}k`, "-ar", String(SEAMLESS_SAMPLE_RATE), "-ac", "2");
    } else {
      args.push("-an");
    }
    args.push("-movflags", "+faststart", tmpOut);

    await execFileAsync("ffmpeg", args, { timeout: 900000 });
    const sz = fs.statSync(tmpOut).size;
    if (sz <= effMaxBytes) {
      const outProbe = probeStreamsSync(tmpOut);
      if (minWidth > 0 && (outProbe.video?.width || 0) < minWidth) {
        throw new Error(`Encoded width ${outProbe.video?.width} < required minWidth ${minWidth}`);
      }
      if (minHeight > 0 && (outProbe.video?.height || 0) < minHeight) {
        throw new Error(`Encoded height ${outProbe.video?.height} < required minHeight ${minHeight}`);
      }
      fs.renameSync(tmpOut, outMp4Path);
      fs.chmodSync(outMp4Path, 0o644);
      return { outMp4Path, sizeBytes: sz, tier, probe: outProbe };
    }
  }
  if (fs.existsSync(tmpOut)) fs.unlinkSync(tmpOut);
  throw new Error(`Failed to encode ${outMp4Path} within ${maxBytes} bytes limit.`);
}

/**
 * Mode 2A active-slice selector: scans a raw chapter screen MP4 with freezedetect and picks
 * the contiguous real-time 1.0x window of exact `targetFrames` maximizing non-frozen frames!
 * Never speeds up video or duplicates/drops frames.
 */
export function selectBestActiveScreenSlice(screenMp4Path, targetFrames, { fps = SEAMLESS_FPS } = {}) {
  const probe = probeStreamsSync(screenMp4Path);
  const totalFrames = probe.video?.nbFrames || Math.round((probe.durationSec || 10) * fps);
  if (totalFrames <= targetFrames) {
    return {
      screenMp4Path,
      totalFrames,
      startFrame: 0,
      endFrame: totalFrames,
      padTailFrames: Math.max(0, targetFrames - totalFrames),
      targetFrames
    };
  }

  // Score every frame by real visual UI mutation energy (`lavfi.scene_score` at 2Hz) so we always
  // retain the genuine UI change inside the active slice rather than tiny cursor jitter.
  const energy = new Float64Array(totalFrames);
  const metaRes = spawnSync(
    "ffmpeg",
    ["-hide_banner", "-i", screenMp4Path, "-vf", "fps=2,select='gte(scene,0)',metadata=print:file=-", "-f", "null", "-"],
    { encoding: "utf8", maxBuffer: 16 * 1024 * 1024 }
  );
  let curPtsSec = 0;
  for (const line of (metaRes.stdout || "").split(/\r?\n/)) {
    const mp = /pts_time:([\d.]+)/.exec(line);
    if (mp) {
      curPtsSec = parseFloat(mp[1]);
      continue;
    }
    const ms = /lavfi\.scene_score=([\d.]+)/.exec(line);
    if (ms) {
      const sc = parseFloat(ms[1]);
      const fIdx = Math.min(totalFrames - 1, Math.max(0, Math.round(curPtsSec * fps)));
      if (Number.isFinite(sc) && sc > 0) energy[fIdx] += sc;
    }
  }

  const prefix = new Float64Array(totalFrames + 1);
  for (let i = 0; i < totalFrames; i++) {
    prefix[i + 1] = prefix[i] + energy[i];
  }

  // Keep peak motion >= 0.75s into the slice so cut-transition skips never clip the main UI mutation
  const safeLead = Math.min(Math.round(0.75 * fps), Math.floor(targetFrames * 0.2));
  const safeTail = Math.min(Math.round(0.4 * fps), Math.floor(targetFrames * 0.1));
  let bestStart = 0;
  let bestScore = -1;
  for (let s = 0; s <= totalFrames - targetFrames; s++) {
    const fullScore = prefix[s + targetFrames] - prefix[s];
    const innerScore = prefix[s + targetFrames - safeTail] - prefix[s + safeLead];
    const score = innerScore * 3.0 + fullScore;
    if (score > bestScore + 1e-9) {
      bestScore = score;
      bestStart = s;
    }
  }
  return {
    screenMp4Path,
    totalFrames,
    startFrame: bestStart,
    endFrame: bestStart + targetFrames,
    padTailFrames: 0,
    targetFrames,
    activeScore: Number(bestScore.toFixed(6))
  };
}

/**
 * Extracts a frame-exact silent lossless screen slice (optional stop-pad only if raw clip is shorter by a few frames).
 */
export async function extractExactLosslessScreenSlice(
  screenMp4Path,
  { startFrame, endFrame, targetFrames, width, height, fps = SEAMLESS_FPS },
  outMkvPath
) {
  const actualSpan = Math.max(1, endFrame - startFrame);
  const padFrames = Math.max(0, targetFrames - actualSpan);
  const filters = [
    `fps=${fps}`,
    `trim=start_frame=${startFrame}:end_frame=${endFrame}`,
    "setpts=PTS-STARTPTS"
  ];
  if (padFrames > 0) {
    filters.push(`tpad=stop_mode=clone:stop=${padFrames}`);
  }
  filters.push(
    `scale=${width}:${height}:force_original_aspect_ratio=decrease`,
    `pad=${width}:${height}:(ow-iw)/2:(oh-ih)/2:color=black`,
    "format=yuv420p",
    "setsar=1",
    "settb=1/24000"
  );
  fs.mkdirSync(path.dirname(outMkvPath), { recursive: true });
  await execFileAsync(
    "ffmpeg",
    [
      "-y",
      "-hide_banner",
      "-loglevel",
      "error",
      "-i",
      screenMp4Path,
      "-vf",
      filters.join(","),
      "-an",
      "-c:v",
      "ffv1",
      "-level",
      "3",
      outMkvPath
    ],
    { timeout: 180000 }
  );
  const vCountRaw = execFileSync(
    "ffprobe",
    ["-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", outMkvPath],
    { encoding: "utf8" }
  ).trim();
  const got = Number.parseInt(vCountRaw, 10) || 0;
  if (got !== targetFrames) {
    throw new Error(`Screen slice frame mismatch on ${path.basename(outMkvPath)}: expected ${targetFrames}, got ${got}`);
  }
  return { path: outMkvPath, durFrames: got };
}

/**
 * Composites 1920x1080 side-by-side Meet MP4 with ffmeta container chapters (`-map_metadata 1 -map_chapters 1`)
 * strictly <= 27 MiB with explicit VBV `-maxrate/-bufsize`.
 */
export async function buildSeamlessComposite1080p({
  screenMp4,
  presenterMp4,
  chapters,
  demoTitle = "Google Cloud Live Demo",
  presenterName = DEFAULT_TWIN_DISPLAY_NAME,
  outMp4,
  outPosterJpg,
  workDir
}) {
  fs.mkdirSync(workDir, { recursive: true });
  const ffmetaPath = path.join(workDir, "seamless_chapters.ffmeta");
  const metaLines = [";FFMETADATA1", `title=${demoTitle}`, `artist=${presenterName}`];
  for (const ch of chapters) {
    metaLines.push(
      "[CHAPTER]",
      "TIMEBASE=1/1000",
      `START=${Math.round(ch.startSec * 1000)}`,
      `END=${Math.round(ch.endSec * 1000)}`,
      `title=${ch.chapterNum}. ${ch.shortTitle || ch.title || `Chapter ${ch.chapterNum}`}`
    );
  }
  fs.writeFileSync(ffmetaPath, metaLines.join("\n") + "\n", "utf8");

  const scrProbe = probeStreamsSync(screenMp4);
  const preProbe = probeStreamsSync(presenterMp4);
  const targetDur = Math.min(scrProbe.durationSec, preProbe.durationSec);
  const isLongForm = targetDur > 240;
  const maxBytes = isLongForm ? SEAMLESS_MAX_LONGFORM_MP4_BYTES : SEAMLESS_MAX_MP4_BYTES;
  const audioKbps = 128;
  const headroom = isLongForm ? 0.9 : 0.9;
  const minVideoFloor = isLongForm ? 600 : 450;
  const targetVideoKbps = Math.max(
    minVideoFloor,
    Math.min(2400, Math.floor(((maxBytes * headroom * 8) / 1000) / Math.max(1, targetDur) - audioKbps))
  );

  // Side-by-side 1920x1080 layout matching canonical verifier side-by-side geometry:
  // Screen occupies left 1408x792 at (24, 144); presenter occupies right 444x250 at (1452, 415).
  // Use Lanczos scaling so both crisp UI text and the talking presenter face stay razor sharp.
  const fc = [
    `color=c=#0F172A:s=1920x1080:r=${SEAMLESS_FPS}:d=${targetDur.toFixed(4)}[bg]`,
    `[0:v]fps=${SEAMLESS_FPS},scale=1408:792:flags=lanczos:force_original_aspect_ratio=decrease,pad=1408:792:(ow-iw)/2:(oh-ih)/2:color=#0B0D10,format=yuv420p[scr]`,
    `[1:v]fps=${SEAMLESS_FPS},scale=444:250:flags=lanczos:force_original_aspect_ratio=increase,crop=444:250,format=yuv420p[pre]`,
    `[bg][scr]overlay=24:144:shortest=1[b1]`,
    `[b1][pre]overlay=1452:415:shortest=1,format=yuv420p[vout]`
  ].join(";");

  const tmpOut = `${outMp4}.tmp.mp4`;
  const ladder = isLongForm
    ? [
        { crf: 19, maxrate: targetVideoKbps, preset: "medium" },
        { crf: 21, maxrate: Math.max(650, Math.floor(targetVideoKbps * 0.88)), preset: "medium" },
        { crf: 23, maxrate: Math.max(550, Math.floor(targetVideoKbps * 0.76)), preset: "medium" },
        { crf: 25, maxrate: Math.max(450, Math.floor(targetVideoKbps * 0.64)), preset: "slow" }
      ]
    : [
        { crf: 23, maxrate: targetVideoKbps, preset: "medium" },
        { crf: 26, maxrate: Math.max(380, Math.floor(targetVideoKbps * 0.82)), preset: "medium" },
        { crf: 29, maxrate: Math.max(320, Math.floor(targetVideoKbps * 0.65)), preset: "medium" }
      ];

  let finalProbe = null;
  for (const tier of ladder) {
    await execFileAsync(
      "ffmpeg",
      [
        "-nostdin",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        screenMp4,
        "-i",
        presenterMp4,
        "-i",
        ffmetaPath,
        "-filter_complex",
        fc,
        "-map",
        "[vout]",
        "-map",
        "1:a:0",
        "-map_metadata",
        "2",
        "-map_chapters",
        "2",
        "-shortest",
        "-c:v",
        "libx264",
        "-preset",
        tier.preset || "medium",
        "-crf",
        String(tier.crf),
        "-maxrate",
        `${tier.maxrate}k`,
        "-bufsize",
        `${tier.maxrate * 2}k`,
        "-pix_fmt",
        "yuv420p",
        "-r",
        String(SEAMLESS_FPS),
        "-g",
        String(SEAMLESS_FPS * 2),
        "-c:a",
        "aac",
        "-b:a",
        `${audioKbps}k`,
        "-ar",
        String(SEAMLESS_SAMPLE_RATE),
        "-ac",
        "2",
        "-movflags",
        "+faststart",
        tmpOut
      ],
      { timeout: 900000 }
    );
    const sz = fs.statSync(tmpOut).size;
    if (sz <= maxBytes) {
      fs.renameSync(tmpOut, outMp4);
      fs.chmodSync(outMp4, 0o644);
      finalProbe = probeStreamsSync(outMp4);
      break;
    }
  }
  if (!finalProbe) {
    if (fs.existsSync(tmpOut)) fs.unlinkSync(tmpOut);
    throw new Error(`Composite ${outMp4} exceeded ${(maxBytes / 1048576).toFixed(0)} MiB ceiling across all VBV tiers.`);
  }

  if (outPosterJpg) {
    const posterSec = Math.min(Math.max(1.5, (chapters[0]?.endSec || 6) * 0.45), Math.max(1.0, finalProbe.durationSec - 1.0));
    await execFileAsync(
      "ffmpeg",
      ["-nostdin", "-y", "-hide_banner", "-loglevel", "error", "-ss", posterSec.toFixed(2), "-i", outMp4, "-frames:v", "1", "-q:v", "3", outPosterJpg],
      { timeout: 20000 }
    );
    fs.chmodSync(outPosterJpg, 0o644);
  }

  return finalProbe;
}

/**
 * Mode 2B: Monolith silence excision for demos without `twin_clips/` or `work/` (e.g. Sobi).
 * Cuts presenter silences >= 1.20s down to 0.35s (8 frames) in exact lockstep on BOTH
 * `meet_clean_presenter.mp4` and `meet_clean_screen.mp4`, remapping chapter timestamps cleanly!
 */
export async function exciseMonolithSilencesLockstep({
  srcScreenMp4,
  srcPresenterMp4,
  chapters,
  outScreenMp4,
  outPresenterMp4,
  workDir,
  fps = SEAMLESS_FPS,
  xfadeFrames = SEAMLESS_XFADE_FRAMES
}) {
  fs.mkdirSync(workDir, { recursive: true });
  const { probe: preProbe, silences } = detectMergedSilences(srcPresenterMp4, {
    noiseDb: -30,
    minDurSec: 0.25,
    mergeGapSec: 0.15
  });
  const scrProbe = probeStreamsSync(srcScreenMp4);
  const totalFrames = Math.min(
    preProbe.video?.nbFrames || Math.round(preProbe.durationSec * fps),
    scrProbe.video?.nbFrames || Math.round(scrProbe.durationSec * fps)
  );
  const totalDur = totalFrames / fps;

  // Find every silence >= 1.15s and keep only 0.22s before speech resumes + 0.16s after speech ends
  const cuts = [];
  for (const s of silences) {
    const dur = s.end - s.start;
    if (dur < 1.15) continue;
    const isLeading = s.start <= 0.15;
    const isTrailing = s.end >= totalDur - 0.35;
    const cutStart = isLeading ? 0 : s.start + 0.18;
    const cutEnd = isTrailing ? totalDur : s.end - 0.22;
    if (cutEnd - cutStart >= 0.25) {
      cuts.push({
        startFrame: Math.max(0, Math.floor(cutStart * fps)),
        endFrame: Math.min(totalFrames, Math.ceil(cutEnd * fps))
      });
    }
  }

  // Build keep frame ranges
  const keepRanges = [];
  let cur = 0;
  for (const c of cuts) {
    if (c.startFrame - cur >= 12) {
      keepRanges.push({ startFrame: cur, endFrame: c.startFrame });
    }
    cur = Math.max(cur, c.endFrame);
  }
  if (totalFrames - cur >= 12) {
    keepRanges.push({ startFrame: cur, endFrame: totalFrames });
  }
  if (keepRanges.length === 0) {
    keepRanges.push({ startFrame: 0, endFrame: totalFrames });
  }

  const preW = preProbe.video?.width || 1280;
  const preH = preProbe.video?.height || 720;
  const scrW = scrProbe.video?.width || 1280;
  const scrH = scrProbe.video?.height || 800;

  const preSegs = [];
  const scrSegs = [];
  let outCursor = 0;
  const rangeMap = [];
  for (let i = 0; i < keepRanges.length; i++) {
    const r = keepRanges[i];
    const durFrames = r.endFrame - r.startFrame;
    const preMkv = path.join(workDir, `excise_pre_${String(i).padStart(2, "0")}.mkv`);
    const scrMkv = path.join(workDir, `excise_scr_${String(i).padStart(2, "0")}.mkv`);
    await extractExactLosslessBeat(
      { clipPath: srcPresenterMp4, trimStartFrame: r.startFrame, trimEndFrame: r.endFrame, durFrames },
      preMkv,
      { width: preW, height: preH, fps }
    );
    await extractExactLosslessScreenSlice(
      srcScreenMp4,
      { startFrame: r.startFrame, endFrame: r.endFrame, targetFrames: durFrames, width: scrW, height: scrH, fps },
      scrMkv
    );
    preSegs.push({ path: preMkv, durFrames });
    scrSegs.push({ path: scrMkv, durFrames });
    const eff = i === keepRanges.length - 1 ? durFrames : durFrames - xfadeFrames;
    rangeMap.push({ inStart: r.startFrame, inEnd: r.endFrame, outStart: outCursor, outEnd: outCursor + eff });
    outCursor += eff;
  }

  const joinedPreMkv = path.join(workDir, "excise_pre_joined.mkv");
  const joinedScrMkv = path.join(workDir, "excise_scr_joined.mkv");
  await xfadeJoinLosslessSegments(preSegs, joinedPreMkv, { hasAudio: true, xfadeFrames, fps, workDir });
  await xfadeJoinLosslessSegments(scrSegs, joinedScrMkv, { hasAudio: false, xfadeFrames, fps, workDir });

  const preEnc = await encodeConstrainedVbrMp4(joinedPreMkv, outPresenterMp4, { hasAudio: true, fps });
  const scrEnc = await encodeConstrainedVbrMp4(joinedScrMkv, outScreenMp4, {
    hasAudio: false,
    fps,
    minWidth: Math.min(1280, scrW),
    minHeight: Math.min(720, scrH)
  });

  // Remap chapter startSec/endSec through rangeMap
  const mapInFrameToOutSec = inFrame => {
    for (const rm of rangeMap) {
      if (inFrame <= rm.inStart) return Number((rm.outStart / fps).toFixed(3));
      if (inFrame <= rm.inEnd) {
        const rel = Math.min(rm.outEnd - rm.outStart, inFrame - rm.inStart);
        return Number(((rm.outStart + rel) / fps).toFixed(3));
      }
    }
    return Number((outCursor / fps).toFixed(3));
  };

  const finalDurSec = Number((outCursor / fps).toFixed(3));
  const remappedChapters = chapters.map((ch, idx) => {
    const startSec = idx === 0 ? 0 : mapInFrameToOutSec(Math.round((ch.startSec || 0) * fps));
    const endSec = idx === chapters.length - 1 ? finalDurSec : mapInFrameToOutSec(Math.round((ch.endSec || 0) * fps));
    return {
      ...ch,
      startSec,
      endSec,
      durationSec: Number(Math.max(0, endSec - startSec).toFixed(3))
    };
  });

  return {
    totalFrames: outCursor,
    totalSec: finalDurSec,
    cutsCount: cuts.length,
    preProbe: preEnc.probe,
    scrProbe: scrEnc.probe,
    chapters: remappedChapters
  };
}

/**
 * P0-1 Off-data timestamped backup of `recordings/`, `chapters/` (if present), and external receipt (if present).
 */
export function backupDemoMediaBeforeMutation(repoRoot, slug) {
  const ts = new Date().toISOString().replace(/[:.]/g, "-").slice(0, 19);
  const backupDir = path.join(SCRATCH_BACKUP_ROOT, `${ts}_${slug}`);
  fs.mkdirSync(backupDir, { recursive: true });
  const demoDir = path.join(repoRoot, "data", "generated_assets", slug);
  const recDir = path.join(demoDir, "recordings");
  const chDir = path.join(demoDir, "chapters");
  const receiptPath = path.join(repoRoot, "data", "external_receipts", `${slug}.json`);

  const copyFlatFiles = (srcDir, dstDir) => {
    if (!fs.existsSync(srcDir)) return;
    fs.mkdirSync(dstDir, { recursive: true });
    for (const entry of fs.readdirSync(srcDir, { withFileTypes: true })) {
      if (entry.isFile()) {
        fs.copyFileSync(path.join(srcDir, entry.name), path.join(dstDir, entry.name));
      }
    }
  };
  copyFlatFiles(recDir, path.join(backupDir, "recordings"));
  copyFlatFiles(chDir, path.join(backupDir, "chapters"));
  if (fs.existsSync(receiptPath)) {
    fs.copyFileSync(receiptPath, path.join(backupDir, `${slug}.receipt.json`));
  }
  return backupDir;
}

/**
 * Verifies a staged Meet bundle BEFORE atomic swap (P0-1, P1-3, P1-4, P1-5, S23).
 */
export function verifyStagedMeetBundle({
  stagingDir,
  verifierSources = [],
  expectedScreenMode = "active-slice-retime",
  checkFreezesOnContinuous = true,
  variantSuffix = ""
}) {
  const suf = variantSuffix ? String(variantSuffix) : "";
  const scrMp4 = path.join(stagingDir, `meet_clean_screen${suf}.mp4`);
  const preMp4 = path.join(stagingDir, `meet_clean_presenter${suf}.mp4`);
  const compMp4 = path.join(stagingDir, `meet_live_execution_recording${suf}.mp4`);
  const manPath = path.join(stagingDir, `meet_recording_manifest${suf}.json`);

  for (const p of [scrMp4, preMp4, compMp4, manPath]) {
    if (!fs.existsSync(p)) throw new Error(`Staged file missing: ${p}`);
  }
  const manifest = JSON.parse(fs.readFileSync(manPath, "utf8"));
  const scrP = probeStreamsSync(scrMp4);
  const preP = probeStreamsSync(preMp4);
  const compP = probeStreamsSync(compMp4);

  const failures = [];
  const isLongFormVariant = suf === "_deepdive" || suf === "_tech5m";
  const sizeCapBytes = isLongFormVariant ? SEAMLESS_MAX_LONGFORM_MP4_BYTES : SEAMLESS_MAX_MP4_BYTES;
  for (const [label, pr] of [
    [`meet_clean_screen${suf}.mp4`, scrP],
    [`meet_clean_presenter${suf}.mp4`, preP],
    [`meet_live_execution_recording${suf}.mp4`, compP]
  ]) {
    if (pr.sizeBytes > sizeCapBytes) {
      failures.push(`${label} size ${(pr.sizeBytes / 1048576).toFixed(2)} MiB > ${(sizeCapBytes / 1048576).toFixed(0)} MiB`);
    }
  }
  if ((scrP.video?.width || 0) < 1280 || (scrP.video?.height || 0) < 720) {
    failures.push(`meet_clean_screen${suf} resolution ${scrP.video?.width}x${scrP.video?.height} < 1280x720`);
  }
  if ((compP.video?.width || 0) !== 1920 || (compP.video?.height || 0) !== 1080) {
    failures.push(`composite resolution ${compP.video?.width}x${compP.video?.height} !== 1920x1080`);
  }

  // A/V lip-sync check <= 40ms (P1-3)
  const preAvDiff = Math.abs((preP.video?.durationSec || 0) - (preP.audio?.durationSec || 0));
  if (preAvDiff > 0.04) failures.push(`presenter A/V diff ${(preAvDiff * 1000).toFixed(1)}ms > 40ms`);
  const compAvDiff = Math.abs((compP.video?.durationSec || 0) - (compP.audio?.durationSec || 0));
  if (compAvDiff > 0.04) failures.push(`composite A/V diff ${(compAvDiff * 1000).toFixed(1)}ms > 40ms`);

  // Screen <-> Presenter duration drift <= 0.10s (P1-5)
  const scrPreDrift = Math.abs((scrP.durationSec || 0) - (preP.durationSec || 0));
  if (scrPreDrift > 0.1) failures.push(`screen-presenter drift ${scrPreDrift.toFixed(3)}s > 0.10s`);

  // Zero internal presenter silences >= 1.20s (S23)
  const { silences } = detectMergedSilences(preMp4, { noiseDb: -30, minDurSec: 1.2, mergeGapSec: 0.05 });
  const internalLongPauses = silences.filter(s => s.end - s.start >= 1.2 && s.start > 0.15 && s.end < preP.durationSec - 0.15);
  if (internalLongPauses.length > 0) {
    failures.push(`presenter has ${internalLongPauses.length} internal pauses >= 1.20s: ${JSON.stringify(internalLongPauses)}`);
  }

  // Continuous 16:9 calm-pacing freeze check: uniform 20.0s reading dwell ceiling across primary, _deepdive, and _tech5m
  // (paired with Gate 4 >= 5% per-chapter spatial UI mutation & verify_video_calm_pacing.mjs 0-oscillation check).
  if (expectedScreenMode === "continuous-16x9" && checkFreezesOnContinuous) {
    if (scrP.video?.width !== 1280 || scrP.video?.height !== 720) {
      failures.push(`continuous-16x9 requires 1280x720, got ${scrP.video?.width}x${scrP.video?.height}`);
    }
    const maxFreezeSec = 20.0;
    const fz = spawnSync(
      "ffmpeg",
      ["-nostdin", "-hide_banner", "-i", scrMp4, "-vf", `freezedetect=n=-50dB:d=${maxFreezeSec}`, "-f", "null", "-"],
      { encoding: "utf8", maxBuffer: 16 * 1024 * 1024 }
    );
    const freezeStarts = [...(fz.stderr || "").matchAll(/freeze_start:\s*([\d.]+)/g)].map(m => parseFloat(m[1]));
    const freezeDurs = [...(fz.stderr || "").matchAll(/freeze_duration:\s*([\d.]+)/g)].map(m => parseFloat(m[1]));
    if (freezeDurs.length > 0) {
      const detail = freezeDurs.map((d, i) => `@${(freezeStarts[i] ?? 0).toFixed(2)}s(${d.toFixed(2)}s)`).join(", ");
      failures.push(`continuous-16x9 screen has ${freezeDurs.length} freezes >= ${maxFreezeSec.toFixed(2)}s (max=${Math.max(...freezeDurs).toFixed(2)}s) [${detail}]`);
    }
  }

  // Run canonical 5-Gate Real Video Recording Authenticity Verifier on BOTH screen & composite!
  const chTimesPath = path.join(stagingDir, "_verify_chapters.json");
  fs.writeFileSync(
    chTimesPath,
    JSON.stringify(
      (manifest.chapters || []).map(c => ({
        chapterNum: c.chapterNum,
        title: c.title,
        startSec: c.startSec,
        endSec: c.endSec
      })),
      null,
      2
    )
  );
  try {
    const srcArg = verifierSources.length > 0 ? ["--source", verifierSources.join(",")] : [];
    const runV = (vid, extraArgs) => {
      const r = spawnSync(
        "node",
        [
          CANONICAL_VERIFIER_PATH,
          "--video",
          vid,
          ...srcArg,
          "--chapters",
          String((manifest.chapters || []).length),
          "--chapter-times",
          chTimesPath,
          ...extraArgs
        ],
        { encoding: "utf8", maxBuffer: 16 * 1024 * 1024, timeout: 420000 }
      );
      if (r.status !== 0) {
        failures.push(`authenticity verifier failed on ${path.basename(vid)}: ${(r.stdout || r.stderr || "").slice(-500)}`);
      }
    };
    runV(scrMp4, ["--layout", "fullscreen", "--allow-silent"]);
    runV(compMp4, ["--layout", "side-by-side"]);
  } finally {
    try { fs.unlinkSync(chTimesPath); } catch {}
  }

  if (failures.length > 0) {
    throw new Error(`Staged Meet verification FAILED:\n  - ${failures.join("\n  - ")}`);
  }
  return {
    ok: true,
    scrProbe: scrP,
    preProbe: preP,
    compProbe: compP,
    preAvDiffMs: Number((preAvDiff * 1000).toFixed(1)),
    scrPreDriftSec: Number(scrPreDrift.toFixed(3)),
    longPauses: 0
  };
}

/**
 * Atomically swaps verified `.staging/` deliverables into `recordings/` and removes `.staging/`.
 */
export function commitStagedMeetBundle(stagingDir, recordingsDir, { variantSuffix = "" } = {}) {
  const suf = variantSuffix ? String(variantSuffix) : "";
  const deliverables = [
    `meet_clean_screen${suf}.mp4`,
    `meet_clean_presenter${suf}.mp4`,
    `meet_live_execution_recording${suf}.mp4`,
    `meet_recording_poster${suf}.jpg`,
    `meet_recording_manifest${suf}.json`
  ];
  for (const name of deliverables) {
    const src = path.join(stagingDir, name);
    if (fs.existsSync(src)) {
      fs.chmodSync(src, 0o644);
      fs.renameSync(src, path.join(recordingsDir, name));
    }
  }
  fs.rmSync(stagingDir, { recursive: true, force: true });
}
