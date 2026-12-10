/**
 * Public Facade for Lean v1 Demo Video Engine (`tools/demo-video-engine/index.mjs`)
 * Exports all canonical engine modules plus the 11-symbol legacy compatibility surface.
 */

export * from "./assetConfig.mjs";
export * from "./omniTwinBaker.mjs";
export * from "./x11Session.mjs";
export * from "./meetCompositor.mjs";
export * from "./seamlessMeetAssembler.mjs";
export * from "./continuousLiveWalkthrough.mjs";
export * from "./chapterAssetSync.mjs";

export const REAL_CAPTURE_PRIMITIVE = "ffmpeg -f x11grab -framerate 24 -draw_mouse 1";
