#!/usr/bin/env python3
"""
Hermetic Unit & Contract Tests for Blog Meet-Style Digital Twin Recordings,
RFC 7233 HTTP Range Streaming, WebVTT MIME, Security Controls & Storage Budget.

100% hermetic in GitHub Actions (zero Demoes-GE filesystem dependency; ffprobe
metadata assertions are automatically guarded by shutil.which("ffprobe")).
"""

from __future__ import annotations

import hashlib
import http.client
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import server as portal_server  # noqa: E402


BANNED_RECORDING_TOKENS = (
    "nitin aggarwal",
    "nitinaggarwal-12",
    "custom-nitin",
    "nitin_aggarwal",
    "authuser=",
    "@google.com",
    "corp.google.com",
    "beyondcorp",
    "uberproxy",
    "cloudtop chrome",
    "live argolis",
)

MAX_SINGLE_MP4_BYTES = 18 * 1024 * 1024
MAX_TOTAL_RECORDINGS_BYTES = 95 * 1024 * 1024


class TestBlogMeetRecordingsContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._httpd = portal_server.ThreadingHTTPServer(
            ("127.0.0.1", 0), portal_server.PortalRequestHandler
        )
        cls._port = cls._httpd.server_address[1]
        cls._thread = threading.Thread(target=cls._httpd.serve_forever, daemon=True)
        cls._thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls._httpd.shutdown()
        cls._httpd.server_close()

    def _req(self, method: str, path: str, headers: dict[str, str] | None = None):
        conn = http.client.HTTPConnection("127.0.0.1", self._port, timeout=10)
        try:
            conn.request(method, path, headers=headers or {})
            resp = conn.getresponse()
            body = resp.read()
            return resp.status, {k.lower(): v for k, v in resp.getheaders()}, body
        finally:
            conn.close()

    def test_01_registry_parity_unique_saas_and_gcloudignore(self) -> None:
        reg_path = ROOT_DIR / "data" / "blog_video_registry.json"
        self.assertTrue(reg_path.is_file(), "data/blog_video_registry.json missing")
        raw = reg_path.read_text(encoding="utf-8")
        low = raw.lower()
        for tok in BANNED_RECORDING_TOKENS:
            self.assertNotIn(tok, low, f"Banned token '{tok}' in blog_video_registry.json")

        reg = json.loads(raw)
        self.assertEqual(reg.get("presenterName"), "AI Digital Twin · Google Cloud")
        self.assertEqual(reg.get("previewBadge"), "AI-GENERATED DIGITAL TWIN")
        self.assertEqual(reg.get("personaId"), "cloud-ai-digital-twin")

        blogs = reg.get("blogs", {})
        self.assertEqual(set(blogs.keys()), {"pattern-a-pooled", "pattern-b-sovereign-silo", "pattern-c-hybrid-psc", "decision-guide-agentic-triad"})
        saas_ids = []
        for slug, entry in blogs.items():
            self.assertEqual(entry["slug"], slug)
            self.assertTrue((ROOT_DIR / entry["blogMarkdown"]).is_file(), f"Missing {entry['blogMarkdown']}")
            self.assertEqual(entry["recordingDir"], f"recordings/{slug}")
            saas_ids.append(entry["saasTarget"]["saasId"])
        self.assertEqual(len(set(saas_ids)), 4, f"Duplicate SaaS targets across blogs: {saas_ids}")

        gcloudignore = (ROOT_DIR / ".gcloudignore").read_text(encoding="utf-8")
        self.assertIn("!recordings/**/*.mp4", gcloudignore)
        self.assertIn(".local_backup/", gcloudignore)

    def test_02_meet_player_js_zero_xss_and_zero_tts_impersonation(self) -> None:
        js_path = ROOT_DIR / "js" / "blog_meet_player.js"
        self.assertTrue(js_path.is_file(), "js/blog_meet_player.js missing")
        src = js_path.read_text(encoding="utf-8")
        for banned in (
            "innerHTML",
            "outerHTML",
            "insertAdjacentHTML",
            "document.write(",
            "speechSynthesis",
            "SpeechSynthesisUtterance",
            "/api/narrate",
            "track.default = true",
        ):
            self.assertNotIn(banned, src, f"Disallowed sink or TTS call '{banned}' in js/blog_meet_player.js")
        self.assertIn("track.kind = 'captions'", src)
        self.assertIn("hydrateBlogMeetRecordingCard", src)
        self.assertIn("withMediaVersion", src, "js/blog_meet_player.js must cache-bust MP4/poster/VTT URLs with videoSha256")

    def test_03_server_rfc7233_range_head_vtt_cache_and_security_headers(self) -> None:
        rec_tmp_dir = ROOT_DIR / "recordings" / "_unit_test_tmp"
        rec_tmp_dir.mkdir(parents=True, exist_ok=True)
        mp4_sample = rec_tmp_dir / "sample.mp4"
        vtt_sample = rec_tmp_dir / "sample.vtt"
        payload = bytes(range(256)) * 16  # 4096 bytes deterministic payload
        vtt_body = "WEBVTT\n\n00:00:00.000 --> 00:00:05.000\nSample verified caption.\n"
        try:
            mp4_sample.write_bytes(payload)
            vtt_sample.write_text(vtt_body, encoding="utf-8")

            # 1. Full GET 200 + Accept-Ranges + Cache-Control + ETag + Last-Modified + security headers
            st, hdrs, body = self._req("GET", "/recordings/_unit_test_tmp/sample.mp4")
            self.assertEqual(st, 200)
            self.assertEqual(body, payload)
            self.assertEqual(hdrs.get("content-type"), "video/mp4")
            self.assertEqual(hdrs.get("accept-ranges"), "bytes")
            self.assertEqual(hdrs.get("cache-control"), "public, max-age=3600")
            self.assertTrue(hdrs.get("etag"))
            self.assertTrue(hdrs.get("last-modified"))
            self.assertEqual(hdrs.get("x-content-type-options"), "nosniff")
            self.assertEqual(hdrs.get("x-frame-options"), "SAMEORIGIN")

            # 2. Single-range 206 Partial Content (bytes=100-199)
            st, hdrs, body = self._req("GET", "/recordings/_unit_test_tmp/sample.mp4", {"Range": "bytes=100-199"})
            self.assertEqual(st, 206)
            self.assertEqual(body, payload[100:200])
            self.assertEqual(hdrs.get("content-range"), f"bytes 100-199/{len(payload)}")
            self.assertEqual(hdrs.get("content-length"), "100")
            self.assertEqual(hdrs.get("accept-ranges"), "bytes")
            self.assertEqual(hdrs.get("x-content-type-options"), "nosniff")

            # 3. Open-ended range (bytes=4080-)
            st, hdrs, body = self._req("GET", "/recordings/_unit_test_tmp/sample.mp4", {"Range": "bytes=4080-"})
            self.assertEqual(st, 206)
            self.assertEqual(body, payload[4080:])
            self.assertEqual(hdrs.get("content-range"), f"bytes 4080-4095/{len(payload)}")

            # 4. Suffix range (bytes=-32)
            st, hdrs, body = self._req("GET", "/recordings/_unit_test_tmp/sample.mp4", {"Range": "bytes=-32"})
            self.assertEqual(st, 206)
            self.assertEqual(body, payload[-32:])
            self.assertEqual(hdrs.get("content-range"), f"bytes 4064-4095/{len(payload)}")

            # 5. Unsatisfiable range -> 416 with Content-Range: bytes */N and security headers
            st, hdrs, body = self._req("GET", "/recordings/_unit_test_tmp/sample.mp4", {"Range": "bytes=999999-"})
            self.assertEqual(st, 416)
            self.assertEqual(body, b"")
            self.assertEqual(hdrs.get("content-range"), f"bytes */{len(payload)}")
            self.assertEqual(hdrs.get("x-content-type-options"), "nosniff")

            # 6. HEAD returns headers only with full Content-Length and empty body
            st, hdrs, body = self._req("HEAD", "/recordings/_unit_test_tmp/sample.mp4")
            self.assertEqual(st, 200)
            self.assertEqual(body, b"")
            self.assertEqual(hdrs.get("content-length"), str(len(payload)))
            self.assertEqual(hdrs.get("accept-ranges"), "bytes")

            # 7. WebVTT MIME check
            st, hdrs, body = self._req("GET", "/recordings/_unit_test_tmp/sample.vtt")
            self.assertEqual(st, 200)
            self.assertEqual(hdrs.get("content-type"), "text/vtt; charset=utf-8")
            self.assertEqual(body.decode("utf-8"), vtt_body)

            # 8. Traversal / dotfile / sensitive paths blocked even when Range header is supplied
            for bad_path in (
                "/recordings/..%2F..%2F.git/config",
                "/.gitignore",
                "/recordings/_unit_test_tmp/../../server.py",
            ):
                st_bad, _, _ = self._req("GET", bad_path, {"Range": "bytes=0-10"})
                self.assertIn(st_bad, (400, 403, 404), f"Expected blocked status for {bad_path}, got {st_bad}")
        finally:
            shutil.rmtree(rec_tmp_dir, ignore_errors=True)
            rec_root = ROOT_DIR / "recordings"
            if rec_root.is_dir() and not any(rec_root.iterdir()):
                rec_root.rmdir()

    def test_04_committed_recordings_integrity_budget_and_hygiene(self) -> None:
        rec_root = ROOT_DIR / "recordings"
        if not rec_root.is_dir():
            return

        reg = json.loads((ROOT_DIR / "data/blog_video_registry.json").read_text(encoding="utf-8"))
        reg_blogs = reg.get("blogs", {})
        total_bytes = 0
        ffprobe_bin = shutil.which("ffprobe")
        for slug_dir in sorted(p for p in rec_root.iterdir() if p.is_dir() and not p.name.startswith("_")):
            manifest_path = slug_dir / "meet_recording_manifest.json"
            slide_manifest_path = slug_dir / "slide_deck_delivery_manifest.json"
            if not manifest_path.is_file() and not slide_manifest_path.is_file():
                continue

            reg_entry = reg_blogs.get(slug_dir.name) or {}

            if slide_manifest_path.is_file():
                raw_sm = slide_manifest_path.read_text(encoding="utf-8")
                for tok in BANNED_RECORDING_TOKENS:
                    self.assertNotIn(tok, raw_sm.lower(), f"Banned token '{tok}' in {slide_manifest_path}")
                sm = json.loads(raw_sm)
                self.assertEqual(sm.get("videoType"), "slide_deck_delivery")
                s_mp4 = slug_dir / "slide_deck_delivery_recording.mp4"
                s_poster = slug_dir / "slide_deck_delivery_poster.jpg"
                s_vtt = slug_dir / "slide_captions.vtt"
                for req_f in (s_mp4, s_poster, s_vtt):
                    self.assertTrue(req_f.is_file(), f"Missing slide presentation artifact: {req_f}")
                s_mp4_bytes = s_mp4.stat().st_size
                s_mp4_sha = hashlib.sha256(s_mp4.read_bytes()).hexdigest()
                self.assertLessEqual(s_mp4_bytes, MAX_SINGLE_MP4_BYTES)
                self.assertEqual(s_mp4_sha, sm.get("videoSha256"))
                for subk in ("slidePresentation", "slideDeck", "slides"):
                    sub = reg_entry.get(subk)
                    if isinstance(sub, dict):
                        self.assertEqual(sub.get("videoSha256"), s_mp4_sha, f"Registry {slug_dir.name}.{subk}.videoSha256 stale vs disk")
                        self.assertEqual(sub.get("fileSizeBytes"), s_mp4_bytes, f"Registry {slug_dir.name}.{subk}.fileSizeBytes stale vs disk")
                        self.assertEqual(sub.get("slidesCount"), sm.get("slidesCount"), f"Registry {slug_dir.name}.{subk}.slidesCount stale vs manifest")
                        self.assertEqual(sub.get("durationSec"), sm.get("durationSec"), f"Registry {slug_dir.name}.{subk}.durationSec stale vs manifest")
                s_vtt_text = s_vtt.read_text(encoding="utf-8")
                self.assertTrue(s_vtt_text.startswith("WEBVTT"))
                for tok in BANNED_RECORDING_TOKENS:
                    self.assertNotIn(tok, s_vtt_text.lower(), f"Banned token '{tok}' in {s_vtt}")
                s_chapters = sm.get("chapters", [])
                self.assertGreaterEqual(len(s_chapters), 1)
                for sch in s_chapters:
                    thumb_rel = str(sch.get("thumbnailUrl") or "").lstrip("/")
                    self.assertTrue((ROOT_DIR / thumb_rel).is_file(), f"Missing slide thumb {thumb_rel}")
                if ffprobe_bin:
                    fp_s = subprocess.run(
                        [ffprobe_bin, "-v", "error", "-show_format", "-show_chapters", "-of", "json", str(s_mp4)],
                        capture_output=True,
                        text=True,
                        check=True,
                        timeout=15,
                    )
                    probe_s = json.loads(fp_s.stdout)
                    tags_s = {k.lower(): str(v) for k, v in (probe_s.get("format", {}).get("tags") or {}).items()}
                    self.assertEqual(tags_s.get("artist"), "AI Digital Twin · Google Cloud")
                    self.assertIn("Pure Omni 1.2", tags_s.get("comment", ""))
                    self.assertEqual(len(probe_s.get("chapters", [])), len(s_chapters))
                    for tok in BANNED_RECORDING_TOKENS:
                        self.assertNotIn(tok, json.dumps(tags_s).lower(), f"Banned token '{tok}' in MP4 tags of {s_mp4}")

            if not manifest_path.is_file():
                for f in slug_dir.rglob("*"):
                    if f.is_file():
                        total_bytes += f.stat().st_size
                continue

            raw_manifest = manifest_path.read_text(encoding="utf-8")
            for tok in BANNED_RECORDING_TOKENS:
                self.assertNotIn(tok, raw_manifest.lower(), f"Banned token '{tok}' in {manifest_path}")
            manifest = json.loads(raw_manifest)

            mp4_path = slug_dir / "meet_live_execution_recording.mp4"
            poster_path = slug_dir / "meet_recording_poster.jpg"
            vtt_path = slug_dir / "captions.vtt"
            prov_path = slug_dir / "chapter_provenance.json"

            for req_f in (mp4_path, poster_path, vtt_path, prov_path):
                self.assertTrue(req_f.is_file(), f"Missing required recording artifact: {req_f}")

            mp4_bytes = mp4_path.stat().st_size
            self.assertLessEqual(
                mp4_bytes,
                MAX_SINGLE_MP4_BYTES,
                f"{mp4_path.name} ({mp4_bytes} B) exceeds {MAX_SINGLE_MP4_BYTES} B cap",
            )
            mp4_sha = hashlib.sha256(mp4_path.read_bytes()).hexdigest()
            self.assertEqual(
                mp4_sha,
                manifest.get("videoSha256"),
                f"SHA-256 mismatch for {mp4_path}",
            )
            if reg_entry:
                self.assertEqual(reg_entry.get("videoSha256"), mp4_sha, f"Registry {slug_dir.name}.videoSha256 stale vs disk")
                self.assertEqual(reg_entry.get("videoBytes"), mp4_bytes, f"Registry {slug_dir.name}.videoBytes stale vs disk")
                self.assertEqual(reg_entry.get("durationSec"), manifest.get("durationSec"), f"Registry {slug_dir.name}.durationSec stale vs manifest")

            vtt_text = vtt_path.read_text(encoding="utf-8")
            self.assertTrue(vtt_text.startswith("WEBVTT"), f"{vtt_path} missing WEBVTT header")
            for tok in BANNED_RECORDING_TOKENS:
                self.assertNotIn(tok, vtt_text.lower(), f"Banned token '{tok}' in {vtt_path}")

            prov = json.loads(prov_path.read_text(encoding="utf-8"))
            self.assertEqual(
                hashlib.sha256(poster_path.read_bytes()).hexdigest(),
                prov.get("poster", {}).get("sha256"),
            )
            chapters = manifest.get("chapters", [])
            self.assertGreaterEqual(len(chapters), 1)
            for ch in chapters:
                pad = f"{int(ch['chapterNum']):02d}"
                thumb = slug_dir / "chapters" / f"ch-{pad}.png"
                self.assertTrue(thumb.is_file(), f"Missing chapter thumbnail {thumb}")
                prov_ch = next((c for c in prov.get("chapters", []) if c.get("chapterNum") == ch["chapterNum"]), None)
                self.assertIsNotNone(prov_ch, f"Missing chapter_provenance entry for chapter {ch['chapterNum']}")
                self.assertEqual(hashlib.sha256(thumb.read_bytes()).hexdigest(), prov_ch["sha256"])
                self.assertIn("captureProvenance", ch)
                self.assertIn("-f", ch["captureProvenance"].get("ffmpegArgv", []))
                self.assertIn("x11grab", ch["captureProvenance"].get("ffmpegArgv", []))

            if ffprobe_bin:
                fp = subprocess.run(
                    [ffprobe_bin, "-v", "error", "-show_format", "-show_chapters", "-of", "json", str(mp4_path)],
                    capture_output=True,
                    text=True,
                    check=True,
                    timeout=15,
                )
                probe = json.loads(fp.stdout)
                tags = {k.lower(): str(v) for k, v in (probe.get("format", {}).get("tags") or {}).items()}
                self.assertEqual(tags.get("artist"), "AI Digital Twin · Google Cloud")
                self.assertIn("Pure Omni 1.2", tags.get("comment", ""))
                self.assertEqual(len(probe.get("chapters", [])), len(chapters))
                tags_low = json.dumps(tags).lower()
                for tok in BANNED_RECORDING_TOKENS:
                    self.assertNotIn(tok, tags_low, f"Banned token '{tok}' in MP4 tags of {mp4_path}")

            for f in slug_dir.rglob("*"):
                if f.is_file():
                    total_bytes += f.stat().st_size

        self.assertLessEqual(
            total_bytes,
            MAX_TOTAL_RECORDINGS_BYTES,
            f"Total recordings/ size ({total_bytes} B) exceeds {MAX_TOTAL_RECORDINGS_BYTES} B cap",
        )

    def test_05_humanized_conversational_digital_twin_narration_and_breath_pacing(self) -> None:
        """Fails closed if Digital Twin Video 1 (Slides) OR Video 2 (Live Demo) scripts regress to zero-contraction teleprompter prose, 'Blog 1..5' openers, missing greetings/thank-you sign-offs, missing chapter metrics, or un-trimmed Slide Deck silence."""
        import re

        contraction_re = re.compile(
            r"\b(?:I'm|we're|we'll|we've|you'll|you're|let's|here's|that's|there's|it's|don't|doesn't|can't|won't|isn't|aren't)\b",
            re.I,
        )
        robotic_struct_re = re.compile(
            r"\b(?:welcome\s+to\s+(?:blog|workstream|part)\b|blog\s+(?:one|two|three|four|five|\d+)|(?<!cfr\s)part\s+(?:one|two|three|four|five|[1-5])\b|slide\s+\d+|chapter\s+\d+|section\s+\d+|view\s+\d+|table\s+\d+|pillar\s+\d+|appendix\s+[a-z])\b",
            re.I,
        )
        filler_re = re.compile(
            r"\b(?:um|uh|basically|essentially|actually|literally|sort\s+of|kind\s+of|you\s+know|i\s+mean|like\s+i\s+said)\b",
            re.I,
        )

        rec_root = ROOT_DIR / "recordings"
        if not rec_root.is_dir():
            return
        for slug_dir in sorted(p for p in rec_root.iterdir() if p.is_dir() and not p.name.startswith("_")):
            for m_name, is_slides in (
                ("slide_deck_delivery_manifest.json", True),
                ("meet_recording_manifest.json", False),
            ):
                m_path = slug_dir / m_name
                if not m_path.is_file():
                    continue
                manifest = json.loads(m_path.read_text(encoding="utf-8"))
                chapters = manifest.get("chapters") or []
                self.assertGreaterEqual(len(chapters), 4, f"{slug_dir.name}/{m_name} too few chapters")

                contraction_hits = 0
                durations = []
                for idx, ch in enumerate(chapters, 1):
                    metrics = ch.get("metrics") or []
                    self.assertGreaterEqual(
                        len(metrics),
                        3,
                        f"{slug_dir.name}/{m_name} ch{idx} missing 3-row studio metrics: {metrics!r}",
                    )
                    texts = [str(ch.get("script") or "").strip()]
                    if not is_slides and ch.get("beats"):
                        texts = [str(b).strip() for b in ch["beats"]]
                    for txt in texts:
                        self.assertFalse(
                            robotic_struct_re.search(txt),
                            f"{slug_dir.name}/{m_name} ch{idx} contains robotic structural label: {txt!r}",
                        )
                        self.assertFalse(
                            filler_re.search(txt),
                            f"{slug_dir.name}/{m_name} ch{idx} contains banned filler word: {txt!r}",
                        )
                        if contraction_re.search(txt):
                            contraction_hits += 1
                    durations.append(float(ch.get("durationSec") or 10.0))

                self.assertGreaterEqual(
                    contraction_hits,
                    4,
                    f"{slug_dir.name}/{m_name} has only {contraction_hits} contractions (teleprompter regression)",
                )
                first_s = str(
                    (chapters[0].get("beats") or [chapters[0].get("script")])[0] or ""
                )
                last_s = str(
                    (chapters[-1].get("beats") or [chapters[-1].get("script")])[-1] or ""
                )
                self.assertRegex(
                    first_s,
                    re.compile(r"\b(?:hi|hello)\b", re.I),
                    f"{slug_dir.name}/{m_name} ch1 missing warm human greeting: {first_s!r}",
                )
                self.assertRegex(
                    last_s,
                    re.compile(r"\b(?:thank you|thanks for)\b", re.I),
                    f"{slug_dir.name}/{m_name} closing beat missing thank-you sign-off: {last_s!r}",
                )
                if is_slides:
                    mean_dur = sum(durations) / len(durations)
                    self.assertLess(
                        mean_dur,
                        9.85,
                        f"{slug_dir.name} mean slide duration {mean_dur:.2f}s >= 9.85s (dead-air tail silence not breath-trimmed!)",
                    )

    def test_06_digital_twin_v020_terminology_emdash_and_slide_freshness_lock(self) -> None:
        """Fail-closed ratchet preventing stale Slide Deck Digital Twin MP4s after slide updates or v0.2.0 terminology/em-dash regressions across manifests, registry, and WebVTT tracks."""
        import re

        v020_ban_re = re.compile(
            r"(?:\bBlog\s+(?:one|two|three|four|five|[1-5])\b|\bWorkstream\b|\bGEAP\b|"
            r"Gemini\s+Enterprise\s+Agent\s+Platform|\bVertex\b|\bCOGS\b|--workers\s+1|"
            r"\bNOBYPASSRLS\b|169\.254\.169\.254|\bcontextvars\b|tenant-finvault-alpha|"
            r"\b15(?:\.0)?x\b|\b1\.8x\b|\b1\.0x\b|\$|—)",
            re.I,
        )
        ws_caps_re = re.compile(r"\bWS[1-5]\b")

        def _collect_human_strings(obj, skip_keys: set[str]) -> list[str]:
            out: list[str] = []
            if isinstance(obj, str):
                scrubbed = re.sub(r"https?://[^\s\"]+|/recordings/[^\s\"]+|/slides/[^\s\"]+|blogs/[^\s\"]+", "", obj)
                out.append(scrubbed)
            elif isinstance(obj, list):
                for item in obj:
                    out.extend(_collect_human_strings(item, skip_keys))
            elif isinstance(obj, dict):
                for k, v in obj.items():
                    if k not in skip_keys:
                        out.extend(_collect_human_strings(v, skip_keys))
            return out

        skip_k = {
            "wsKey", "slug", "blogSlug", "recordingDir", "captureProvenance",
            "approvedPlanToken", "videoSha256", "displayUrl", "primaryUrl", "secondaryUrl",
        }
        reg_p = ROOT_DIR / "data" / "blog_video_registry.json"
        reg_obj = json.loads(reg_p.read_text(encoding="utf-8"))
        for s_val in _collect_human_strings(reg_obj, skip_k):
            self.assertEqual(v020_ban_re.findall(s_val), [], f"blog_video_registry.json leaks banned v0.2.0 token in {s_val!r}")
            self.assertEqual(ws_caps_re.findall(s_val), [], f"blog_video_registry.json leaks WS1..5 label in {s_val!r}")

        for slug in ("pattern-a-pooled", "pattern-b-sovereign-silo", "pattern-c-hybrid-psc", "decision-guide-agentic-triad"):
            slug_dir = ROOT_DIR / "recordings" / slug
            for m_file in ("slide_deck_delivery_manifest.json", "meet_recording_manifest.json"):
                mp = slug_dir / m_file
                self.assertTrue(mp.is_file(), f"Missing {mp}")
                m_obj = json.loads(mp.read_text(encoding="utf-8"))
                for s_val in _collect_human_strings(m_obj, skip_k):
                    self.assertEqual(
                        v020_ban_re.findall(s_val),
                        [],
                        f"{slug}/{m_file} leaks banned v0.2.0 token in {s_val!r}",
                    )
                    self.assertEqual(
                        ws_caps_re.findall(s_val),
                        [],
                        f"{slug}/{m_file} leaks WS1..5 label in {s_val!r}",
                    )

            for vtt_file in ("slide_captions.vtt", "captions.vtt"):
                vp = slug_dir / vtt_file
                self.assertTrue(vp.is_file(), f"Missing {vp}")
                vtt_txt = vp.read_text(encoding="utf-8")
                self.assertEqual(
                    v020_ban_re.findall(vtt_txt),
                    [],
                    f"{slug}/{vtt_file} leaks banned v0.2.0 token or em-dash: {v020_ban_re.findall(vtt_txt)}",
                )
                self.assertEqual(
                    ws_caps_re.findall(vtt_txt),
                    [],
                    f"{slug}/{vtt_file} leaks WS1..5 label: {ws_caps_re.findall(vtt_txt)}",
                )

            # Mechanical mtime freshness lock: Video 1 MP4 MUST NOT be older than its source .pptx or slide_*.png previews!
            slide_mp4 = slug_dir / "slide_deck_delivery_recording.mp4"
            cvm = json.loads((ROOT_DIR / "slides/cloud_viewer_manifest.json").read_text(encoding="utf-8")).get("slides", {})
            key_by_slug = {
                "pattern-a-pooled": "PATTERN_A",
                "pattern-b-sovereign-silo": "PATTERN_B",
                "pattern-c-hybrid-psc": "PATTERN_C",
                "decision-guide-agentic-triad": "DECISION_GUIDE",
            }
            cvm_entry = cvm.get(key_by_slug[slug], {})
            pptx_p = ROOT_DIR / str(cvm_entry.get("pptxPath") or f"slides/{slug}-11slide-master-deck.pptx")
            prev_dir = ROOT_DIR / "slides" / "previews" / pptx_p.stem
            expected_slides = int(cvm_entry.get("slideCount") or 11)
            mp4_mtime = slide_mp4.stat().st_mtime
            self.assertGreater((ROOT_DIR / 'recordings' / slug / 'slide_deck_delivery_recording.mp4').stat().st_size, 10000, f"{slug} slide_deck_delivery_recording.mp4 empty")
            prev_pngs = sorted(prev_dir.glob("slide_*.png"))
            self.assertEqual(len(prev_pngs), expected_slides, f"{slug} preview PNG count {len(prev_pngs)} != {expected_slides}")
            for png_p in prev_pngs:
                self.assertGreaterEqual(
                    mp4_mtime + 1.0,
                    png_p.stat().st_mtime,
                    f"{slug}/slide_deck_delivery_recording.mp4 is STALE relative to {png_p}!",
                )


if __name__ == "__main__":
    unittest.main()
