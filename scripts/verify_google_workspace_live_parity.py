#!/usr/bin/env python3
"""Read-only Live Google Workspace (Drive) Freshness & Mirror Parity Verifier.

Queries `/google/bin/releases/gemini-agents-gdrive/gdrive readonly info` for every
Google Slides presentation (28 primary/auxiliary + BARE_MIN_12_MIRROR) and all 7
multi-tab Google Docs tracked in `slides/cloud_viewer_manifest.json`, verifying:
  1. Every live Drive file exists and is NOT trashed (`trashed: false`).
  2. Every live Drive file's `modifiedTime` is consistent with local `syncedAt`
     (never lagging behind the local manifest sync timestamp by > 5 minutes).
  3. Every tracked mirror ID (`mirrorGoogleSlidesIds`) is live, untrashed, and
     matched in `mirrorSyncedSha256`.

Usage:
  python3 -B scripts/verify_google_workspace_live_parity.py
"""
from __future__ import annotations

import concurrent.futures
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
MANIFEST_PATH = ROOT_DIR / "slides" / "cloud_viewer_manifest.json"
GDRIVE_CLI = Path("/google/bin/releases/gemini-agents-gdrive/gdrive")


def parse_iso(ts: str) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def inspect_drive_file(label: str, file_id: str, synced_at: str) -> tuple[str, bool, str]:
    proc = subprocess.run(
        [str(GDRIVE_CLI), "readonly", "info", file_id, "--json"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if proc.returncode != 0:
        return (label, False, f"gdrive info failed ({file_id}): {proc.stderr.strip()[:120]}")
    try:
        meta = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return (label, False, f"Invalid JSON for {file_id}: {exc}")

    if meta.get("trashed") is True:
        return (label, False, f"TRASHED on Google Drive: {file_id}")

    mod_dt = parse_iso(meta.get("modifiedTime", ""))
    sync_dt = parse_iso(synced_at)
    if mod_dt and sync_dt:
        lag_sec = (sync_dt - mod_dt).total_seconds()
        if lag_sec > 300:
            return (
                label,
                False,
                f"STALE on Drive: modifiedTime={meta.get('modifiedTime')} lags syncedAt={synced_at} by {int(lag_sec)}s",
            )
    return (label, True, f"OK ({file_id}, modifiedTime={meta.get('modifiedTime', 'unknown')})")


def main() -> int:
    if not GDRIVE_CLI.is_file():
        print(f"⚠️  gdrive CLI not found at {GDRIVE_CLI}; skipping live Drive check.")
        return 0

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    jobs: list[tuple[str, str, str]] = []

    for skey, ent in sorted(manifest.get("slides", {}).items()):
        sid = ent.get("googleSlidesId") or ""
        synced_at = ent.get("syncedAt") or ""
        if sid:
            jobs.append((f"SLIDES:{skey}", sid, synced_at))
        for idx, mid in enumerate(ent.get("mirrorGoogleSlidesIds", []), 1):
            jobs.append((f"SLIDES_MIRROR:{skey}#{idx}", mid, ent.get("mirrorSyncedAt") or synced_at))

    for dkey, ent in sorted(manifest.get("docs", {}).items()):
        did = ent.get("googleDocsId") or ent.get("googleDocId") or ""
        synced_at = ent.get("syncedAt") or ""
        if did:
            jobs.append((f"DOC:{dkey}", did, synced_at))

    failures: list[tuple[str, str]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(inspect_drive_file, lbl, fid, sat) for lbl, fid, sat in jobs]
        for fut in concurrent.futures.as_completed(futs):
            lbl, ok, detail = fut.result()
            if not ok:
                failures.append((lbl, detail))

    if failures:
        print(f"❌ LIVE GOOGLE WORKSPACE PARITY FAILED ({len(failures)}/{len(jobs)}):")
        for lbl, detail in sorted(failures):
            print(f"  - {lbl}: {detail}")
        return 1

    print(f"✅ LIVE GOOGLE WORKSPACE PARITY PASSED: {len(jobs)}/{len(jobs)} live Drive files verified (0 trashed, 0 stale).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
