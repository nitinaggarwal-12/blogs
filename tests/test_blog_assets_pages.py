#!/usr/bin/env python3
"""Unit, CRUD & Security Tests for Per-Blog Diagrams & Screenshots Pages."""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.dont_write_bytecode = True

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import server


class _QuietHandler(server.PortalRequestHandler):
    def log_message(self, format: str, *args) -> None:
        return


class TestBlogAssetsPagesAndCrud(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory(prefix="blog_assets_test_")
        cls._prev_runtime_env = os.environ.get("GE_BLOGS_RUNTIME_STATE_DIR")
        os.environ["GE_BLOGS_RUNTIME_STATE_DIR"] = cls._tmpdir.name

        cls._httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), _QuietHandler)
        cls._port = cls._httpd.server_address[1]
        cls._base = f"http://127.0.0.1:{cls._port}"
        cls._thread = threading.Thread(target=cls._httpd.serve_forever, daemon=True)
        cls._thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls._httpd.shutdown()
        cls._httpd.server_close()
        if cls._prev_runtime_env is None:
            os.environ.pop("GE_BLOGS_RUNTIME_STATE_DIR", None)
        else:
            os.environ["GE_BLOGS_RUNTIME_STATE_DIR"] = cls._prev_runtime_env
        cls._tmpdir.cleanup()

    def _get(self, path: str) -> tuple[int, dict[str, str], bytes]:
        req = urllib.request.Request(f"{self._base}{path}", method="GET")
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
        except urllib.error.HTTPError as err:
            return err.code, {k.lower(): v for k, v in err.headers.items()}, err.read()

    def _post_json(
        self,
        path: str,
        payload: dict,
        csrf: str | None = None,
        origin: str | None = None,
    ) -> tuple[int, dict]:
        headers = {"Content-Type": "application/json"}
        if csrf is not None:
            headers["X-Portal-CSRF"] = csrf
        if origin is not None:
            headers["Origin"] = origin
        req = urllib.request.Request(
            f"{self._base}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            raw = err.read().decode("utf-8", errors="replace")
            try:
                return err.code, json.loads(raw)
            except Exception:
                return err.code, {"raw": raw}

    def _extract_csrf(self, slug: str = "pattern-a-pooled") -> str:
        status, _, body = self._get(f"/blogs/{slug}/diagrams")
        self.assertEqual(status, 200)
        text = body.decode("utf-8")
        m = re.search(r'<meta\s+name="csrf-token"\s+content="([a-f0-9]{32,128})"', text)
        self.assertIsNotNone(m, "Missing server-injected csrf-token meta tag")
        return m.group(1)

    def test_01_all_blog_pages_and_counts_exact(self) -> None:
        blog_md_map = {
            "pattern-a-pooled": "blogs/pattern-a-pooled.md",
            "pattern-b-sovereign-silo": "blogs/pattern-b-sovereign-silo.md",
            "pattern-c-hybrid-psc": "blogs/pattern-c-hybrid-psc.md",
            "decision-guide-agentic-triad": "blogs/decision-guide-agentic-triad.md",
            "atlas": "blogs/saas-10-visual-verification-and-redteam-atlas.md",
        }
        expected_diags: dict[str, int] = {}
        all_seen: set[str] = set()
        for slug, rel_md in blog_md_map.items():
            md_txt = (ROOT_DIR / rel_md).read_text(encoding="utf-8")
            svg_refs = list(
                dict.fromkeys(
                    re.findall(
                        r"!\[[^\]]*\]\((?:\.\./)?diagrams/(?:compendium/drawio/)?([A-Za-z0-9_-]+)\.(?:svg|drawio\.png|png)\)",
                        md_txt,
                    )
                )
            )
            self.assertGreaterEqual(len(svg_refs), 1, f"{slug} markdown must reference >=1 diagram")
            expected_diags[slug] = len(svg_refs)
            all_seen.update(svg_refs)
        self.assertGreaterEqual(len(all_seen), 12, "Total canonical blog diagrams must be >=12")
        expected_diags["all"] = len(all_seen)
        prov_file = ROOT_DIR / "screenshots" / "verified-cloud-console" / "screenshot_provenance.json"
        full_verified_installed = False
        if prov_file.is_file():
            try:
                prov_doc = json.loads(prov_file.read_text(encoding="utf-8"))
                full_verified_installed = len(prov_doc.get("entries", [])) >= 16
            except Exception:
                full_verified_installed = False

        expected_shots_full = {
            "pattern-a-pooled": 3,
            "pattern-b-sovereign-silo": 3,
            "pattern-c-hybrid-psc": 3,
            "decision-guide-agentic-triad": 4,
            "atlas": 17,
            "all": 17,
        }

        for slug, exp_diags in expected_diags.items():
            # Diagrams HTML page
            st_d, hdr_d, body_d = self._get(f"/blogs/{slug}/diagrams")
            self.assertEqual(st_d, 200, f"/blogs/{slug}/diagrams failed")
            self.assertEqual(hdr_d.get("x-content-type-options"), "nosniff")
            self.assertEqual(hdr_d.get("x-frame-options"), "SAMEORIGIN")
            html_d = body_d.decode("utf-8")
            self.assertIn(f'name="blog-slug" content="{slug}"', html_d)
            self.assertNotIn("__CSRF_TOKEN__", html_d)

            # Screenshots HTML page
            st_s, hdr_s, body_s = self._get(f"/blogs/{slug}/screenshots")
            self.assertEqual(st_s, 200, f"/blogs/{slug}/screenshots failed")
            self.assertEqual(hdr_s.get("x-content-type-options"), "nosniff")
            html_s = body_s.decode("utf-8")
            self.assertIn(f'name="blog-slug" content="{slug}"', html_s)

            # JSON API
            st_api, _, raw_api = self._get(f"/api/blog-assets/{slug}")
            self.assertEqual(st_api, 200, f"/api/blog-assets/{slug} failed")
            data = json.loads(raw_api.decode("utf-8"))
            self.assertTrue(data.get("ok"))
            self.assertEqual(len(data["diagrams"]), exp_diags, f"{slug} diagram count mismatch")
            if full_verified_installed:
                self.assertGreaterEqual(
                    len(data["screenshots"]),
                    expected_shots_full[slug],
                    f"{slug} verified screenshot count below expected minimum",
                )
            elif slug in ("pattern-a-pooled", "pattern-b-sovereign-silo"):
                # WS1-WS3 must never pad with unrelated ThoughtSpot screenshots; they show either live GCP captures or pending GCP console proof cards
                for sh in data["screenshots"]:
                    self.assertNotIn(
                        "thoughtspot",
                        sh["fileName"].lower(),
                        f"Irrelevant ThoughtSpot screenshot leaked into {slug}: {sh['fileName']}",
                    )
                self.assertGreaterEqual(
                    len(data["screenshots"]) + len(data.get("pendingConsoleProofs", [])),
                    3,
                    f"{slug} must expose >=3 live or pending GCP console proofs",
                )
            else:
                self.assertGreaterEqual(len(data["screenshots"]), 1, f"{slug} must have >=1 verified screenshot")

            # 100% of rendered screenshots must exist, serve valid PNG over HTTP 200, and carry verified v3.0 provenance + live HTTPS origin
            for sh in data["screenshots"]:
                st_img, _, img_bytes = self._get(sh["imageUrl"])
                self.assertEqual(st_img, 200, f"Screenshot HTTP error: {sh['imageUrl']}")
                self.assertTrue(img_bytes.startswith(b"\x89PNG\r\n\x1a\n"), f"Invalid PNG header: {sh['imageUrl']}")
                self.assertTrue(
                    sh["relPath"].startswith(("screenshots/verified-cloud-console/", "screenshots/verified-runbooks/")),
                    f"Non-verified screenshot path served in {slug}: {sh['relPath']}",
                )
                self.assertTrue(sh.get("verifiedProvenance"), f"Missing verified provenance: {sh['relPath']}")
                self.assertTrue(
                    str(sh.get("liveConsoleUrl", "")).startswith("https://"),
                    f"Missing https liveConsoleUrl: {sh['relPath']}",
                )

            # Every diagram carries Slide URL + Draw.io #R URL + Studio URL
            for d in data["diagrams"]:
                self.assertIn("https://docs.google.com/presentation/d/1erUlsPYIcS7-8GntHaj96nsKLZMJuaIesMPkidQgmTk/edit#slide=id.p", d["slideEditUrl"])
                self.assertTrue(d["drawioAppUrl"].startswith("https://app.diagrams.net/?splash=0&ui=kennedy"))
                self.assertIn("#R", d["drawioAppUrl"])
                self.assertTrue(d["drawioStudioUrl"].startswith("/drawio/"))
                self.assertTrue(d["hasXml"])

    def test_01b_legacy_ws_urls_return_301_to_canonical_patterns(self) -> None:
        import http.client
        from urllib.parse import urlparse

        parsed = urlparse(self._base)
        cases = [
            ("/blogs/ws1/diagrams", "/blogs/pattern-a-pooled/diagrams"),
            ("/blogs/ws2/screenshots", "/blogs/pattern-a-pooled/screenshots"),
            ("/blogs/ws3/diagrams", "/blogs/pattern-b-sovereign-silo/diagrams"),
            ("/blogs/ws4/screenshots", "/blogs/pattern-c-hybrid-psc/screenshots"),
            ("/blogs/ws5/diagrams", "/blogs/decision-guide-agentic-triad/diagrams"),
            ("/blog/ws2", "/?tab=patterns&ws=PATTERN_A&doc=blogs%2Fpattern-a-pooled.md"),
            ("/recordings/ws2/meet_recording_manifest.json", "/recordings/pattern-a-pooled/meet_recording_manifest.json"),
        ]
        for old_path, expected_loc in cases:
            conn = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=10)
            try:
                conn.request("GET", old_path)
                resp = conn.getresponse()
                resp.read()
                self.assertEqual(resp.status, 301, f"Expected HTTP 301 for {old_path}, got {resp.status}")
                self.assertEqual(resp.getheader("Location"), expected_loc, f"Redirect mismatch for {old_path}")
            finally:
                conn.close()

    def test_02_clone_edit_save_delete_restore_and_create_blank_lifecycle(self) -> None:
        csrf = self._extract_csrf("pattern-a-pooled")
        clone_id = "pattern-a-pooled-unit-clone"

        # 1. Clone canonical Pattern A diagram
        st, out = self._post_json(
            "/api/blog-diagrams/clone",
            {
                "sourceId": "pattern-a-pooled",
                "newId": clone_id,
                "targetSlug": "pattern-a-pooled",
                "title": "Cloned Pattern A Test",
                "caption": "Unit test clone",
                "slideNumber": 3,
            },
            csrf=csrf,
            origin=self._base,
        )
        self.assertEqual(st, 200, f"Clone failed: {out}")
        self.assertTrue(out.get("ok"))
        self.assertEqual(out["diagram"]["id"], clone_id)
        self.assertTrue(out["diagram"]["isCustom"])

        # 2. Verify custom assets & 2-Way Studio item API work for clone
        st_svg, _, svg_bytes = self._get(f"/api/blog-diagrams/asset/{clone_id}.svg")
        self.assertEqual(st_svg, 200)
        self.assertIn(b"<svg", svg_bytes)

        st_xml, _, xml_bytes = self._get(f"/api/blog-diagrams/asset/{clone_id}.drawio")
        self.assertEqual(st_xml, 200)
        self.assertIn(b"<mxfile", xml_bytes)

        st_studio, _, studio_raw = self._get(f"/api/drawio/item/{clone_id}")
        self.assertEqual(st_studio, 200)
        studio_data = json.loads(studio_raw.decode("utf-8"))
        self.assertEqual(studio_data["status"], "ok")
        self.assertEqual(studio_data["item"]["id"], clone_id)
        self.assertIn("#R", "#" + studio_data["selfContainedHash"])

        # 3. Edit & Save clone (including SVG XSS sanitization check!)
        edited_xml = xml_bytes.decode("utf-8").replace("Pattern A", "Pattern A EDITED")
        dirty_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 50" onload="alert(1)">'
            '<script>alert("xss")</script>'
            '<a href="javascript:alert(2)"><rect width="100" height="50" fill="#ffffff"/></a>'
            '<text x="10" y="25">Safe</text>'
            "</svg>"
        )
        st_save, save_out = self._post_json(
            "/api/blog-diagrams/save",
            {
                "slug": "pattern-a-pooled",
                "id": clone_id,
                "title": "Cloned Pattern A Updated Title",
                "caption": "Updated caption",
                "xml": edited_xml,
                "svg": dirty_svg,
                "syncGoogleSlides": False,
            },
            csrf=csrf,
            origin=self._base,
        )
        self.assertEqual(st_save, 200, f"Save failed: {save_out}")
        self.assertEqual(save_out["diagram"]["title"], "Cloned Pattern A Updated Title")

        # Verify saved SVG was sanitized
        _, _, clean_svg = self._get(f"/api/blog-diagrams/asset/{clone_id}.svg")
        clean_svg_text = clean_svg.decode("utf-8").lower()
        self.assertNotIn("<script", clean_svg_text)
        self.assertNotIn("onload=", clean_svg_text)
        self.assertNotIn("javascript:", clean_svg_text)

        # 4. Delete custom clone (moves to trash)
        st_del, del_out = self._post_json(
            "/api/blog-diagrams/delete",
            {"slug": "pattern-a-pooled", "id": clone_id},
            csrf=csrf,
            origin=self._base,
        )
        self.assertEqual(st_del, 200, f"Delete failed: {del_out}")
        self.assertEqual(del_out["mode"], "custom_moved_to_trash")

        # Confirm clone no longer in active list but present in deletedDiagrams
        _, _, after_del_raw = self._get("/api/blog-assets/pattern-a-pooled")
        after_del = json.loads(after_del_raw.decode("utf-8"))
        self.assertNotIn(clone_id, [d["id"] for d in after_del["diagrams"]])
        self.assertIn(clone_id, [d["id"] for d in after_del["deletedDiagrams"]])

        # 5. Restore deleted clone
        st_res, res_out = self._post_json(
            "/api/blog-diagrams/restore",
            {"slug": "pattern-a-pooled", "id": clone_id},
            csrf=csrf,
            origin=self._base,
        )
        self.assertEqual(st_res, 200, f"Restore failed: {res_out}")
        self.assertEqual(res_out["mode"], "custom_restored")
        self.assertEqual(res_out["diagram"]["id"], clone_id)

        # 6. Create new blank diagram
        blank_id = "pattern-a-blank-canvas-test"
        st_cr, cr_out = self._post_json(
            "/api/blog-diagrams/create",
            {"newId": blank_id, "targetSlug": "pattern-a-pooled", "title": "Blank Canvas Test", "caption": "Fresh"},
            csrf=csrf,
            origin=self._base,
        )
        self.assertEqual(st_cr, 200, f"Create blank failed: {cr_out}")
        self.assertEqual(cr_out["diagram"]["id"], blank_id)

        # Cleanup custom test diagrams
        self._post_json("/api/blog-diagrams/delete", {"slug": "pattern-a-pooled", "id": clone_id}, csrf=csrf, origin=self._base)
        self._post_json("/api/blog-diagrams/delete", {"slug": "pattern-a-pooled", "id": blank_id}, csrf=csrf, origin=self._base)

    def test_03_canonical_soft_delete_and_restore_preserves_disk_baseline(self) -> None:
        csrf = self._extract_csrf("pattern-a-pooled")
        canon_file = ROOT_DIR / "diagrams" / "pattern-a-5hop-governance-baseline.drawio"
        self.assertTrue(canon_file.is_file())

        st_del, del_out = self._post_json(
            "/api/blog-diagrams/delete",
            {"slug": "pattern-a-pooled", "id": "pattern-a-5hop-governance-baseline"},
            csrf=csrf,
            origin=self._base,
        )
        self.assertEqual(st_del, 200)
        self.assertEqual(del_out["mode"], "canonical_soft_deleted")
        # Repo file must stay intact for F-01/F-12 integrity
        self.assertTrue(canon_file.is_file())

        st_res, res_out = self._post_json(
            "/api/blog-diagrams/restore",
            {"slug": "pattern-a-pooled", "id": "pattern-a-5hop-governance-baseline"},
            csrf=csrf,
            origin=self._base,
        )
        self.assertEqual(st_res, 200)
        self.assertEqual(res_out["mode"], "canonical_restored")

    def test_04_security_csrf_origin_traversal_xxe_and_cloudrun_iap_gate(self) -> None:
        csrf = self._extract_csrf("pattern-a-pooled")

        # Missing CSRF -> 403
        st, _ = self._post_json("/api/blog-diagrams/create", {"newId": "bad-no-csrf", "targetSlug": "pattern-a-pooled"})
        self.assertEqual(st, 403)

        # Bad CSRF -> 403
        st, _ = self._post_json("/api/blog-diagrams/create", {"newId": "bad-csrf", "targetSlug": "pattern-a-pooled"}, csrf="deadbeef")
        self.assertEqual(st, 403)

        # Cross-origin Origin header -> 403
        st, _ = self._post_json(
            "/api/blog-diagrams/create",
            {"newId": "bad-origin", "targetSlug": "pattern-a-pooled"},
            csrf=csrf,
            origin="https://evil.example.com",
        )
        self.assertEqual(st, 403)

        # Path traversal in slug / asset id -> 400/404
        st_t1, _, _ = self._get("/api/blog-assets/..%2Fserver")
        self.assertIn(st_t1, (400, 404))
        st_t2, _, _ = self._get("/api/blog-diagrams/asset/..%2F..%2Fserver.py")
        self.assertIn(st_t2, (400, 404))

        # XXE payload blocked -> 400
        xxe_xml = '<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><mxfile>&xxe;</mxfile>'
        st_xxe, xxe_out = self._post_json(
            "/api/blog-diagrams/save",
            {"slug": "pattern-a-pooled", "id": "pattern-a-pooled", "xml": xxe_xml},
            csrf=csrf,
            origin=self._base,
        )
        self.assertEqual(st_xxe, 400)
        self.assertIn("DTD", str(xxe_out.get("error", "")))

        # Cloud Run mode (K_SERVICE set) enforces strict Admin IAP JWT
        prev_ks = os.environ.get("K_SERVICE")
        os.environ["K_SERVICE"] = "ge-blogs"
        try:
            st_iap, iap_out = self._post_json(
                "/api/blog-diagrams/create",
                {"newId": "cloudrun-blocked-test", "targetSlug": "pattern-a-pooled"},
                csrf=csrf,
                origin=self._base,
            )
            self.assertEqual(st_iap, 403)
            self.assertEqual(iap_out.get("code"), "ADMIN_IAP_REQUIRED")
        finally:
            if prev_ks is None:
                os.environ.pop("K_SERVICE", None)
            else:
                os.environ["K_SERVICE"] = prev_ks

    def test_05_templates_dom_xss_and_top_of_blog_links_hygiene(self) -> None:
        banned_patterns = [
            "innerHTML",
            "outerHTML",
            "insertAdjacentHTML",
            "document.write(",
            "window.alert(",
            "window.confirm(",
            "window.prompt(",
        ]
        for tpl_name in ("blog_diagrams_page.html", "blog_screenshots_page.html"):
            tpl_text = (ROOT_DIR / "templates" / tpl_name).read_text(encoding="utf-8")
            for pat in banned_patterns:
                self.assertNotIn(pat, tpl_text, f"Banned sink/dialog '{pat}' found in {tpl_name}")
            # Ensure no duplicate class= attribute on any element (test_p2_06 parity)
            self.assertIsNone(
                re.search(r"<[a-zA-Z][^>]*\bclass=\"[^\"]*\"[^>]*\bclass=\"", tpl_text),
                f"Duplicate class attribute found in {tpl_name}",
            )

        index_text = (ROOT_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn("blog-dedicated-assets-bar", index_text)
        self.assertIn("/blogs/${blogSlugKey}/diagrams", index_text)
        self.assertIn("/blogs/${blogSlugKey}/screenshots", index_text)

    def test_06_zero_legacy_standin_screenshots_in_portal_and_disk(self) -> None:
        """Single-source-of-truth delegation to authoritative F-13 gate (680-line copy-paste purged)."""
        import importlib.util
        spec = importlib.util.spec_from_file_location("run_deep_forensic_audit", str(ROOT_DIR / "scripts" / "run_deep_forensic_audit.py"))
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        f13_list = [r for r in mod.run_all_forensic_checks() if r.get("id") == "F-13"]
        self.assertEqual(len(f13_list), 1, "F-13 result missing from run_deep_forensic_audit")
        self.assertEqual(f13_list[0]["status"], "PASS", f13_list[0].get("details", ""))

    def test_10_two_way_slides_sync_preserves_typography_and_secondary_bare_min_12_targets(self) -> None:
        from scripts.slide_drawio_2way_registry import (
            BARE_MIN_12_PRES_ID,
            SECONDARY_BARE_MIN_12_PRES_IDS,
            _build_style_preserving_text_replace_requests,
            _resolve_target_slides,
        )

        # 1. Both 1erUlsPY... and 1K7Xrzuh... (WS1-5: All Patterns) must be targeted for every Bare-Min 12 diagram
        targets = _resolve_target_slides("pattern-a-5hop-governance-baseline")
        self.assertIn((BARE_MIN_12_PRES_ID, 1), targets)
        for sec_id in SECONDARY_BARE_MIN_12_PRES_IDS:
            self.assertIn((sec_id, 1), targets)

        # 2. Multi-line emoji/header shape replacement must emit updateTextStyle + updateParagraphStyle (never naked deleteText+insertText)
        fake_pe = {
            "objectId": "p1_i40",
            "size": {"width": {"magnitude": 1371600}, "height": {"magnitude": 1447800}},
            "transform": {"scaleX": 1.0, "scaleY": 1.0},
            "shape": {
                "text": {
                    "textElements": [
                        {"paragraphMarker": {"style": {"alignment": "START", "lineSpacing": 108}}},
                        {
                            "textRun": {
                                "content": "✦ Hop 3 FinOps &\n",
                                "style": {
                                    "fontFamily": "Arial",
                                    "fontSize": {"magnitude": 9.88, "unit": "PT"},
                                    "bold": True,
                                    "foregroundColor": {"opaqueColor": {"rgbColor": {"red": 0.075, "green": 0.451, "blue": 0.2}}},
                                },
                            }
                        },
                        {"paragraphMarker": {"style": {"alignment": "START", "lineSpacing": 108}}},
                        {
                            "textRun": {
                                "content": "• ~85% Token Savings\n",
                                "style": {
                                    "fontFamily": "Calibri",
                                    "fontSize": {"magnitude": 8.14, "unit": "PT"},
                                    "bold": False,
                                    "foregroundColor": {"opaqueColor": {"rgbColor": {"red": 0.235, "green": 0.251, "blue": 0.263}}},
                                },
                            }
                        },
                    ]
                }
            },
        }
        reqs = _build_style_preserving_text_replace_requests(
            "p1_i40",
            fake_pe,
            ["✦ Hop 3 FinOps &", "• 89.1% Net Input Savings"],
        )
        text_style_reqs = [r["updateTextStyle"] for r in reqs if "updateTextStyle" in r]
        para_style_reqs = [r["updateParagraphStyle"] for r in reqs if "updateParagraphStyle" in r]
        self.assertEqual(len(text_style_reqs), 2)
        self.assertEqual(len(para_style_reqs), 2)
        self.assertTrue(text_style_reqs[0]["style"]["bold"])
        self.assertAlmostEqual(text_style_reqs[0]["style"]["fontSize"]["magnitude"], 9.88, places=2)
        self.assertFalse(text_style_reqs[1]["style"]["bold"])
        # Calibri must be normalized to Google Sans
        self.assertEqual(text_style_reqs[1]["style"]["fontFamily"], "Google Sans")

        # 3. Inline 2-run prefix badge ("COMPUTE  ...") must preserve bold badge run + regular body run
        badge_pe = {
            "objectId": "p12_i24609",
            "size": {"width": {"magnitude": 3740000}, "height": {"magnitude": 143000}},
            "transform": {"scaleX": 1.0, "scaleY": 1.0},
            "shape": {
                "text": {
                    "textElements": [
                        {"paragraphMarker": {"style": {"alignment": "START", "lineSpacing": 100}}},
                        {
                            "textRun": {
                                "content": "COMPUTE  ",
                                "style": {
                                    "fontFamily": "Google Sans",
                                    "fontSize": {"magnitude": 6.3, "unit": "PT"},
                                    "bold": True,
                                    "foregroundColor": {"opaqueColor": {"rgbColor": {"red": 0.016, "green": 0.471, "blue": 0.341}}},
                                },
                            }
                        },
                        {
                            "textRun": {
                                "content": "Shared Diagnostic (~85% hit)\n",
                                "style": {
                                    "fontFamily": "Google Sans",
                                    "fontSize": {"magnitude": 6.3, "unit": "PT"},
                                    "bold": False,
                                    "foregroundColor": {"opaqueColor": {"rgbColor": {"red": 0.122, "green": 0.161, "blue": 0.216}}},
                                },
                            }
                        },
                    ]
                }
            },
        }
        badge_reqs = _build_style_preserving_text_replace_requests(
            "p12_i24609",
            badge_pe,
            ["COMPUTE  Shared Diagnostic (89.1% 32k hit)"],
        )
        badge_ts = [r["updateTextStyle"] for r in badge_reqs if "updateTextStyle" in r]
        self.assertEqual(len(badge_ts), 2)
        self.assertTrue(badge_ts[0]["style"]["bold"])
        self.assertFalse(badge_ts[1]["style"]["bold"])

    def test_11_verified_runbook_screenshots_exposed_per_blog(self) -> None:
        """Every pattern blog's /api/blog-assets/<slug> must expose all verified step-by-step runbook screenshots."""
        pattern_slugs = (
            "pattern-a-pooled",
            "pattern-b-sovereign-silo",
            "pattern-c-hybrid-psc",
            "decision-guide-agentic-triad",
        )
        total_expected = 0
        for slug in pattern_slugs:
            st, _, raw = self._get(f"/api/blog-assets/{slug}")
            self.assertEqual(st, 200)
            data = json.loads(raw.decode("utf-8"))
            rb_shots = data.get("runbookScreenshots") or []
            self.assertGreaterEqual(len(rb_shots), 21, f"{slug} must expose >=21 step-by-step runbook screenshots")
            step_nums = [int(sh.get("stepNumber", 0)) for sh in rb_shots]
            self.assertEqual(step_nums, list(range(1, 22)), f"{slug} runbook screenshots must cover Steps 01..21 in order, got {step_nums}")
            self.assertTrue(
                str(data.get("runbookSlidesEditUrl", "")).startswith("https://docs.google.com/presentation/d/"),
                f"{slug} missing canonical runbookSlidesEditUrl",
            )
            total_expected += len(rb_shots)
            for sh in rb_shots:
                self.assertTrue(sh.get("verifiedProvenance"), f"Unverified runbook shot: {sh.get('relPath')}")
                self.assertTrue(str(sh.get("liveConsoleUrl", "")).startswith("https://"))
                st_img, _, img_bytes = self._get(sh["imageUrl"])
                self.assertEqual(st_img, 200, f"Runbook shot HTTP error: {sh['imageUrl']}")
                self.assertTrue(img_bytes.startswith(b"\x89PNG\r\n\x1a\n"))

        st_all, _, raw_all = self._get("/api/blog-assets/all")
        self.assertEqual(st_all, 200)
        all_data = json.loads(raw_all.decode("utf-8"))
        self.assertEqual(len(all_data.get("runbookScreenshots") or []), total_expected)


if __name__ == "__main__":
    unittest.main()
