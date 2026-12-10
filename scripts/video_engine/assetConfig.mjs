/**
 * Canonical Constants & Asset Configuration for ge-blogs Standalone Video Engine.
 * Self-contained inside blogs/scripts/video_engine/ (decoupled from Demoes-GE).
 */

import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
export const REPO_ROOT = path.resolve(__dirname, "..", "..");
export const CACHE_ROOT = path.join(os.homedir(), ".cache", "ge_blogs_meet_work");
export const ATELIER_ROOT = CACHE_ROOT;
export const ATELIER_DATA_DIR = CACHE_ROOT;
export const SCREENSHOTS_ROOT = path.join(REPO_ROOT, "screenshots");
export const GENERATED_ASSETS_DIR = path.join(CACHE_ROOT, "generated_assets");
export const GENERATED_ASSET_REL_ALLOWLIST_RE = /^[a-z0-9/_-]+\.(?:mp4|png|jpg|jpeg|vtt|json)$/i;

export const OMNI_GENERATE_BIN = "/google/bin/releases/gemini-agents-generate/generate";
export const OMNI_ENGINE_MODEL = "models/omni_1p2";

export const OMNI_PROMPT_PACING_TARGET = "before t=8.5s";
export const OMNI_PROMPT_PACING_SHORT = "before t=6.8s";

export const OMNI_PREBAKE_CEILING = Object.freeze({
  maxWords: 25,
  maxChars: 180,
  warnWords: 22,
  warnChars: 160,
  shortMaxWords: 15,
  shortMaxChars: 115
});

export const MAX_OMNI_ATTEMPTS = 3;
export const MIN_TRANSCRIPT_COVERAGE = 0.85;
export const AUDIO_TAIL_WINDOW_SEC = 0.25;
export const AUDIO_TAIL_REL_DELTA_DB = -12.0;
export const AUDIO_TAIL_ABS_MAX_DB = -32.0;
export const AUDIO_TAIL_ABS_MAX_PEAK_DB = -18.0;

export const MAX_CAPTURE_RETRIES = 2;
export const BEAT_SLIP_FAIL_MS = 1500;
export const MIN_CHAPTER_DURATION_SEC = 4.0;
export const GATE4_MIN_BLOCK_PCT = 5.0;
export const SIDE_BY_SIDE_CROP_EXPR = "iw*11/15:ih*11/15:iw/80:ih/15";

export const BOUNDARY_FRAME_OFFSETS = Object.freeze({
  earlySec: 1.5,
  midRatio: 0.5,
  lateFromEndSec: 2.0,
  endFromEndSec: 0.5
});

export const VERDICT_APPROVED_TOKEN = "VERDICT: APPROVED (BULLETPROOF)";

export const CANONICAL_VERIFIER_PATH = path.join(
  os.homedir(),
  ".gemini/config/plugins/real-video-authenticity-guard/scripts/verify_real_video_recording_authenticity.mjs"
);

export const CAPTURE_LOCK_PATH = "/tmp/chrome_use_capture.lock";

export const EXTERNAL_HOST_DENYLIST_PATTERNS = Object.freeze([
  /\.corp\.google\.com$/i,
  /\.googleplex\.com$/i,
  /\.c\.googlers\.com$/i,
  /^localhost$/i,
  /^127\.0\.0\.1$/i,
  /\.run\.app$/i,
  /\.cr\.gclb\.goog$/i,
  /\.on\.aws$/i,
  /\.lambda-url\./i,
  /\.execute-api\.[a-z0-9-]+\.amazonaws\.com$/i,
  /\.cloudfront\.net$/i,
  /^\d{1,3}(\.\d{1,3}){3}$/,
  /^\[.*\]$/,
  /\.googlers\.com$/i
]);

export const EXTERNAL_TEXT_LEAK_PATTERNS = Object.freeze([
  /@google\.com\b/i,
  /\b[a-z0-9.-]+\.corp\.google\.com\b/i,
  /\b[a-z0-9.-]+\.googleplex\.com\b/i,
  /\b[a-z0-9.-]+\.c\.googlers\.com\b/i,
  /\bpantheon\.corp\.google\.com\b/i
]);

export const DEFAULT_TWIN_ID = "cloud-ai-digital-twin";
export const DEFAULT_TWIN_DISPLAY_NAME = "AI Digital Twin · Google Cloud";
export const DEFAULT_TWIN_AVATAR =
  process.env.GE_BLOGS_TWIN_AVATAR ||
  path.join(CACHE_ROOT, "persona", "twin_avatar.jpg");
export const DEFAULT_TWIN_VOICE =
  process.env.GE_BLOGS_TWIN_VOICE ||
  path.join(CACHE_ROOT, "persona", "twin_voice.wav");

export const MODEL_ARMOR_24_SCRIPTS = Object.freeze({});
