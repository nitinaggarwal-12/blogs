#!/usr/bin/env python3
"""
Fail-closed v0.2.0 Canonical Template & Terminology Bible Compliance Suite.

Mechanically enforces:
  1. WS1–WS5 customer-facing blogs (`blogs/ws1..ws5-*.md`) follow the exact v0.2.0
     Disaggregated Brain + 4-stage request-flow structure, role-neutral attribution,
     4-engine DB portability matrix, and zero October 2026 Terminology Bible red-lines.
  2. Companion Internal Implementation Guides (`docs/internal-guides/part1..5-*.md`)
     and `docs/internal-guides/terminology-bible.md` are complete and structured.
  3. Tab-1-scoped `.docx` exports (`docs/word/ws1..ws5-*.docx`) contain zero Tab-2
     internal guide or Tab-3 Terminology Bible leakage, and `cloud_viewer_manifest.json`
     pins `&tab=t.0` on export URLs.
  4. All 10 customer-facing WS1–WS5 Lean + Executive `.pptx` slide decks contain zero
     deprecated brand names (`GEAP`, `Vertex`), zero `Workstream` labels, zero `$` or
     `COGS` / `15x` / `1.8x` / `1.0x` multipliers, zero `--workers 1` / `contextvars`
     anti-patterns, and zero visible canvas em-dashes (`—`).
  5. `/create-blog` Studio `sanitize_v020_customer_prose()` and Gate `D-14` enforce
     v0.2.0 terminology & `## Use Case` while preserving standalone GA GCP products
     (`Vertex AI Vector Search`, `Vertex AI Custom Jobs`, `Vertex AI Workbench`),
     FinOps `$` claims, inline code, and LaTeX math (including negative-control proof).
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

sys.dont_write_bytecode = True

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from scripts import create_blog1_engine as cb1  # noqa: E402


class TestV020TemplateCompliance(unittest.TestCase):
    SERIES_BLOGS = (
        "blogs/ws1-reference-architecture-taxonomy-and-5hop-baseline.md",
        "blogs/ws2-pattern-a-pooled-architecture.md",
        "blogs/ws3-pattern-b-sovereign-silos.md",
        "blogs/ws4-pattern-c-hybrid-dynamic-tiering.md",
        "blogs/ws5-decision-guide-and-agentic-triad.md",
    )

    INTERNAL_GUIDES = (
        "docs/internal-guides/part1-overview-internal-guide.md",
        "docs/internal-guides/part2-pooled-internal-guide.md",
        "docs/internal-guides/part3-siloed-internal-guide.md",
        "docs/internal-guides/part4-hybrid-internal-guide.md",
        "docs/internal-guides/part5-triad-internal-guide.md",
    )

    SERIES_DOCX = (
        "docs/word/ws1-reference-architecture-taxonomy-and-5hop-baseline.docx",
        "docs/word/ws2-pattern-a-pooled-architecture.docx",
        "docs/word/ws3-pattern-b-sovereign-silos.docx",
        "docs/word/ws4-pattern-c-hybrid-dynamic-tiering.docx",
        "docs/word/ws5-decision-guide-and-agentic-triad.docx",
    )

    SERIES_SLIDE_DECKS = (
        "slides/ws1-12slide-visual-deck.pptx",
        "slides/ws2-12slide-visual-deck.pptx",
        "slides/ws3-12slide-visual-deck.pptx",
        "slides/ws4-12slide-visual-deck.pptx",
        "slides/ws5-12slide-visual-deck.pptx",
        "slides/ws1-executive-architecture-11slide-deck.pptx",
        "slides/ws2-executive-architecture-10slide-deck.pptx",
        "slides/ws3-executive-architecture-10slide-deck.pptx",
        "slides/ws4-executive-architecture-10slide-deck.pptx",
        "slides/ws5-executive-architecture-10slide-deck.pptx",
    )

    def test_01_ws1_to_ws5_customer_blogs_v020_section_flow_and_redlines(self) -> None:
        banned_re = re.compile(
            r"(?:\bGEAP\b|Gemini\s+Enterprise\s+Agent\s+Platform|\bVertex\s+AI\b|"
            r"\bWorkstream\s+[1-5]\b|\$|\bCOGS\b|~?15(?:\.0)?x\b|~?1\.8x\b|~?2\.8x\b|"
            r"\b1\.0x\b|--workers\s+1\b|\bNOBYPASSRLS\b|169\.254\.169\.254|"
            r"\bcontextvars\b|tenant-finvault-alpha)",
            re.IGNORECASE,
        )

        for idx, rel in enumerate(self.SERIES_BLOGS, 1):
            p = ROOT_DIR / rel
            self.assertTrue(p.is_file(), f"Missing {rel}")
            raw = p.read_text(encoding="utf-8")
            self.assertIn('status: "PUBLISH_READY"', raw[:1200], f"{rel} missing PUBLISH_READY frontmatter")
            self.assertIn("<!-- E2E_FLOW_START -->", raw, f"{rel} missing E2E_FLOW_START footer")

            fm_end = raw.find("\n---", 3)
            body = raw[fm_end + 4 :] if fm_end > 0 else raw
            body_before_e2e = body.split("<!-- E2E_FLOW_START -->", 1)[0]

            # Ordered v0.2.0 narrative landmarks
            landmarks = [
                f"# Building Multi-Tenant AI Agents on Google Cloud, Part {idx}:",
                "**Series:**",
                "**Contributors:** Google Cloud Forward Deployed Engineering & AI Architecture Team",
                "## Use Case",
                "## Disaggregated Brain",
                "## 1. Identity",
                "## 2. Compute",
                "## 3. Session",
                "## 4. Governed Egress",
                "## 5. Key Takeaways",
                "## References",
                "## What's next",
            ]
            last_pos = -1
            for lm in landmarks:
                pos = body_before_e2e.find(lm)
                self.assertNotEqual(pos, -1, f"{rel} missing required v0.2.0 landmark {lm!r}")
                self.assertGreater(pos, last_pos, f"{rel} landmark {lm!r} out of v0.2.0 order")
                last_pos = pos

            for persona_tok in ("Cymbal CloudOps", "Priya", "FinVault", "RetailStream", "Policy Gateways", "The Brain", "The Hands", "The Vault"):
                self.assertIn(persona_tok, body_before_e2e, f"{rel} missing canonical cast/layer token {persona_tok!r}")

            for db_eng in ("AlloyDB", "Cloud SQL", "Spanner", "BigQuery"):
                self.assertIn(db_eng, body_before_e2e, f"{rel} missing 4-engine DB portability entry {db_eng!r}")

            hits = banned_re.findall(body_before_e2e)
            self.assertEqual(hits, [], f"{rel} contains banned v0.2.0 red-line tokens: {hits}")

            # Zero em-dashes outside the single '**Series:**' navigation line
            non_series_emdashes = [
                ln for ln in body_before_e2e.splitlines()
                if "—" in ln and not ln.strip().startswith("**Series:**")
            ]
            self.assertEqual(
                non_series_emdashes,
                [],
                f"{rel} contains prose em-dashes outside **Series:** line: {non_series_emdashes[:3]}",
            )

    def test_02_internal_implementation_guides_and_terminology_bible_complete(self) -> None:
        tb_p = ROOT_DIR / "docs/internal-guides/terminology-bible.md"
        self.assertTrue(tb_p.is_file(), "Missing docs/internal-guides/terminology-bible.md")
        tb_txt = tb_p.read_text(encoding="utf-8")
        self.assertGreaterEqual(len(tb_txt), 4000)
        for req in ("Agent Sandboxes in Gemini", "Memory Bank", "Model Armor", "Cymbal CloudOps", "Priya", "Disaggregated Brain", "October 2026 Gemini Brand Unification"):
            self.assertIn(req, tb_txt)

        data_js_txt = (ROOT_DIR / "js/data.js").read_text(encoding="utf-8")
        for rel in (*self.INTERNAL_GUIDES, "docs/internal-guides/terminology-bible.md"):
            self.assertIn(rel, data_js_txt, f"Portal js/data.js missing wired v0.2.0 doc path {rel}")
        for rel in self.INTERNAL_GUIDES:
            gp = ROOT_DIR / rel
            self.assertTrue(gp.is_file(), f"Missing {rel}")
            gtxt = gp.read_text(encoding="utf-8")
            self.assertGreaterEqual(len(gtxt), 3500, f"{rel} too short ({len(gtxt)} chars)")
            for sec_n in range(1, 6):
                self.assertIn(f"## {sec_n}.", gtxt, f"{rel} missing section ## {sec_n}.")

    def test_03_tab1_exported_word_docx_zero_tab2_or_tab3_leakage(self) -> None:
        manifest = json.loads((ROOT_DIR / "slides/cloud_viewer_manifest.json").read_text(encoding="utf-8"))
        docs_map = manifest.get("docs", {})
        for key in ("WS1", "WS2", "WS3", "WS4", "WS5"):
            dentry = docs_map.get(key, {})
            self.assertIn("tab=t.0", str(dentry.get("googleDocsDocxUrl") or ""), f"{key} docx URL missing tab=t.0")
            self.assertIn("tab=t.0", str(dentry.get("googleDocsPdfUrl") or ""), f"{key} pdf URL missing tab=t.0")

        self.assertIn("13-Slide", str((manifest.get("slides") or {}).get("WS1_EXEC", {}).get("title") or ""))
        self.assertNotIn("GEAP", str((manifest.get("verifiedProofs") or {}).get("folderName") or ""))

        for rel in self.SERIES_DOCX:
            dp = ROOT_DIR / rel
            self.assertTrue(dp.is_file(), f"Missing {rel}")
            self.assertGreater(dp.stat().st_size, 500_000, f"{rel} unexpectedly small")
            with zipfile.ZipFile(dp, "r") as zf:
                media_files = [n for n in zf.namelist() if n.startswith("word/media/")]
                self.assertGreaterEqual(len(media_files), 4, f"{rel} missing inline diagram/proof media")
                doc_xml = zf.read("word/document.xml").decode("utf-8", errors="ignore")
                plain = "".join(ET.fromstring(doc_xml.encode("utf-8")).itertext())
                self.assertIn("Use Case", plain, f"{rel} missing Use Case section")
                self.assertIn("Disaggregated Brain", plain, f"{rel} missing Disaggregated Brain section")
                for leaked_tab_marker in (
                    "1. What We Built",
                    "2. Architecture Walkthrough Across the Four Planes",
                    "HXGGFMZBKE",
                    "TL;DR Quick-Swap Cheat Sheet",
                    "Retire / Avoid in Customer Prose",
                    "Retire / NEVER Write",
                    "1. Series Topologies, Operational Planes & Core Invariant",
                ):
                    self.assertNotIn(
                        leaked_tab_marker,
                        plain,
                        f"{rel} leaked multi-tab internal content ({leaked_tab_marker!r}) into customer .docx!",
                    )

    def test_04_ws1_to_ws5_lean_and_exec_slide_decks_v020_terminology_and_emdash_free(self) -> None:
        ns = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
        slide_ban_re = re.compile(
            r"(?:GEAP|Gemini\s+Enterprise\s+Agent\s+Platform|Vertex|Workstream|"
            r"\$|COGS|~?15(?:\.0)?x|~?1\.8x|~?2\.8x|1\.0x|1\.04x|4\.0x|~?12x|~?40x|--workers\s*1|"
            r"NOBYPASSRLS|169\.254\.169\.254|contextvars|tenant-finvault-alpha|Field-Deployed|—)",
            re.IGNORECASE,
        )
        note_ban_re = re.compile(
            r"(?:GEAP|Gemini\s+Enterprise\s+Agent\s+Platform|\bVertex\b|\bCOGS\b|--workers\s*1|12-this slide%)",
            re.IGNORECASE,
        )

        for rel in self.SERIES_SLIDE_DECKS:
            pp = ROOT_DIR / rel
            self.assertTrue(pp.is_file(), f"Missing {rel}")
            with zipfile.ZipFile(pp, "r") as zf:
                slide_names = sorted(
                    [n for n in zf.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)],
                    key=lambda s: int(re.search(r"(\d+)", s).group(1)),
                )
                note_names = sorted(
                    [n for n in zf.namelist() if re.match(r"ppt/notesSlides/notesSlide\d+\.xml$", n)],
                    key=lambda s: int(re.search(r"(\d+)", s).group(1)),
                )
                deck_all_text_parts = []
                for sname in slide_names:
                    root = ET.fromstring(zf.read(sname))
                    for t_el in root.findall(".//a:t", ns):
                        txt = t_el.text or ""
                        deck_all_text_parts.append(txt)
                        scrubbed = re.sub(
                            r"/blogs/ws[1-5]/screenshots|ge-ws1-before-unprotected-baseline|cymbal-ws1-before-open-edge",
                            "",
                            txt,
                        )
                        hits = slide_ban_re.findall(scrubbed)
                        self.assertEqual(
                            hits,
                            [],
                            f"{pp.name} {sname} contains banned v0.2.0 token(s) {hits} in run {txt!r}",
                        )
                        self.assertNotRegex(
                            txt,
                            re.compile(r"\bBLOG\s+[1-5]\s*(?:OF\s*5|:)", re.I),
                            f"{pp.name} {sname} still contains legacy 'BLOG N' eyebrow/footer: {txt!r}",
                        )
                deck_joined = " ".join(deck_all_text_parts)
                deck_joined_low = deck_joined.lower()
                for req_v020_tok in (
                    "Disaggregated Brain",
                    "Cymbal CloudOps",
                    "Priya",
                    "Policy Gateways",
                    "The Brain",
                    "The Hands",
                    "The Vault",
                    "Memory Bank",
                    "AlloyDB",
                    "Cloud SQL",
                    "Spanner",
                    "BigQuery",
                ):
                    self.assertIn(
                        req_v020_tok.lower(),
                        deck_joined_low,
                        f"{pp.name} missing required v0.2.0 slide section landmark {req_v020_tok!r}",
                    )
                for nname in note_names:
                    root_n = ET.fromstring(zf.read(nname))
                    paras = [t_el.text or "" for t_el in root_n.findall(".//a:t", ns) if (t_el.text or "").strip()]
                    for p_idx, p_txt in enumerate(paras):
                        hits_n = note_ban_re.findall(p_txt)
                        self.assertEqual(
                            hits_n,
                            [],
                            f"{pp.name} {nname} p{p_idx} contains banned token(s) {hits_n}: {p_txt[:140]!r}",
                        )
                        self.assertNotIn(
                            "—",
                            p_txt,
                            f"{pp.name} {nname} p{p_idx} contains em-dash in speaker note: {p_txt[:140]!r}",
                        )

    def test_05_create_blog_studio_domain_safe_v020_sanitizer_and_gate_d14(self) -> None:
        raw_prose = (
            "Deploy on GEAP and Vertex AI Agent Engine with Vertex AI Memory Bank and Vertex AI Model Armor — "
            "while indexing embeddings in Vertex AI Vector Search, running Vertex AI Custom Jobs from Vertex AI Workbench "
            "at $3,657/mo ($930k–$1.86M savings) with `roles/aiplatform.user` and $\\Delta G = R T \\ln K_D$ in Workstream 2."
        )
        cleaned = cb1.sanitize_v020_customer_prose(raw_prose)
        self.assertNotIn("GEAP", cleaned)
        self.assertNotIn("Vertex AI Agent Engine", cleaned)
        self.assertNotIn("Vertex AI Memory Bank", cleaned)
        self.assertNotIn("Vertex AI Model Armor", cleaned)
        self.assertNotIn("Workstream 2", cleaned)
        self.assertNotIn("—", cleaned)
        # Domain-safe preservation of standalone GA GCP products, $, code, and math
        self.assertIn("Agent Engine", cleaned)
        self.assertIn("Memory Bank", cleaned)
        self.assertIn("Model Armor", cleaned)
        self.assertIn("Part 2", cleaned)
        self.assertIn("Vertex AI Vector Search", cleaned)
        self.assertIn("Vertex AI Custom Jobs", cleaned)
        self.assertIn("Vertex AI Workbench", cleaned)
        self.assertIn("$3,657/mo", cleaned)
        self.assertIn("$930k–$1.86M", cleaned)
        self.assertIn("`roles/aiplatform.user`", cleaned)
        self.assertIn("$\\Delta G = R T \\ln K_D$", cleaned)

        # Multi-$ FinOps line & Markdown URL preservation (P0-2 & P2-2 regression ratchets)
        multi_finops = "At $12,400/mo on GEAP Sandboxes — versus $3,657/mo on Vertex AI Agent Engine Sessions — see [GEAP Repo — v1](https://github.com/example/GEAP-reference—v1) and Gemini model garden."
        cleaned_finops = cb1.sanitize_v020_customer_prose(multi_finops)
        self.assertIn("$12,400/mo", cleaned_finops)
        self.assertIn("$3,657/mo", cleaned_finops)
        self.assertIn("Agent Sandboxes in Gemini", cleaned_finops)
        self.assertIn("sessions in Gemini", cleaned_finops)
        self.assertIn("Model Garden", cleaned_finops)
        self.assertIn("https://github.com/example/GEAP-reference—v1", cleaned_finops)
        self.assertIn("[Agent Engine Repo · v1]", cleaned_finops)
        prose_without_url = cleaned_finops.replace("https://github.com/example/GEAP-reference—v1", "")
        self.assertNotIn("GEAP", prose_without_url)
        self.assertNotIn("—", prose_without_url)

        # Negative-control & positive-control proof on Gate D-14
        with tempfile.TemporaryDirectory(prefix="v020_d14_test_") as td:
            old_env = {
                "GEAP_CREATE_BLOG1_DIR": cb1.os.environ.get("GEAP_CREATE_BLOG1_DIR"),
                "GEAP_DISABLE_GCS_SYNC": cb1.os.environ.get("GEAP_DISABLE_GCS_SYNC"),
                "CREATE_BLOG1_DISABLE_GDRIVE_CLI": cb1.os.environ.get("CREATE_BLOG1_DISABLE_GDRIVE_CLI"),
                "GEAP_FAST_TEST_MODE": cb1.os.environ.get("GEAP_FAST_TEST_MODE"),
            }
            cb1.os.environ["GEAP_CREATE_BLOG1_DIR"] = td
            cb1.os.environ["GEAP_DISABLE_GCS_SYNC"] = "1"
            cb1.os.environ["CREATE_BLOG1_DISABLE_GDRIVE_CLI"] = "1"
            cb1.os.environ["GEAP_FAST_TEST_MODE"] = "1"
            try:
                bp = {
                    "title": "Governed RAG with Vertex AI Vector Search and GEAP",
                    "subtitle": "Zero-downtime migration — verified with Model Armor.",
                    "summary": "This guide pairs Vertex AI Agent Engine with Vertex AI Vector Search.",
                    "domain": "Enterprise Search",
                    "audience": "Cloud Architects",
                    "category": "reference_architecture",
                    "estimatedReadMinutes": 12,
                    "keyTakeaways": ["Use Vertex AI Vector Search for ANN indexing — zero downtime."],
                    "sections": [
                        {
                            "heading": "1. Identity & Policy Gateways",
                            "paragraphs": [" Enforce caller scopes at the edge before invoking Vertex AI Agent Engine."],
                            "bullets": ["Bind `roles/aiplatform.user` least-privilege IAM."],
                            "codeBlocks": [{"language": "python", "caption": "Handler", "code": "x = 1\n"}],
                            "table": {"headers": ["Layer", "Control"], "rows": [["Edge", "Model Armor"]]},
                        },
                        {
                            "heading": "2. Vector Retrieval",
                            "paragraphs": ["Query Vertex AI Vector Search dual-index endpoints safely."],
                            "bullets": ["Maintain recall parity across index swaps."],
                            "codeBlocks": [],
                            "table": None,
                        },
                        {
                            "heading": "3. Verification",
                            "paragraphs": ["Verify fail-closed behavior across tenant boundaries."],
                            "bullets": ["Zero cross-tenant leakage."],
                            "codeBlocks": [],
                            "table": None,
                        },
                    ],
                    "slides": [{"title": f"Slide {i}", "bullets": ["Clean bullet"]} for i in range(1, 13)],
                    "claimLedger": [{"id": "CLM-01", "claim": "Read time", "value": "12 min", "provenance": "EXAMPLE_TARGET", "basis": "Doc"}],
                    "faq": [],
                    "references": [
                        {"title": "Google Cloud Docs", "url": "https://cloud.google.com/docs", "note": "Official guide"},
                        {"title": "Vertex AI Vector Search", "url": "https://cloud.google.com/vertex-ai/docs/vector-search/overview", "note": "ANN retrieval"},
                    ],
                }
                bp = cb1.normalize_blueprint(
                    bp,
                    "Governed RAG with Vertex AI Vector Search",
                    "Enterprise Search",
                    "Cloud Architects",
                )
                man = cb1.compile_and_save_blog(
                    blueprint=bp,
                    slug="v020-d14-positive-test",
                    model_used="gemini-2.5-flash",
                    auth_mode="unit_test_fixture",
                    actor_email="unit-test",
                    enable_tts=False,
                    enable_judge=False,
                )
                det = man["quality"]["deterministic"]
                self.assertEqual(det["total"], 14)
                self.assertEqual(det["passed"], 14, det)
                d14_pos = next(c for c in det["checks"] if c["id"] == "D-14")
                self.assertEqual(d14_pos["status"], "PASS")

                # Adversarial negative control: strip '## Use Case' and inject retired 'Vertex AI Agent Engine' + em-dash
                blog_dir = Path(td) / "v020-d14-positive-test"
                good_md = (blog_dir / "blog.md").read_text(encoding="utf-8")
                self.assertIn("## Use Case", good_md)
                self.assertIn("Vertex AI Vector Search", good_md)
                bad_md = good_md.replace("## Use Case", "## Legacy Intro") + "\nWe deploy on Vertex AI Agent Engine — fast.\n"
                pptx_b = (blog_dir / "slides/v020-d14-positive-test-deck.pptx").read_bytes()
                docx_b = (blog_dir / "docs/v020-d14-positive-test-whitepaper.docx").read_bytes()
                det_neg = cb1.run_deterministic_quality_gate(
                    bp=man["blueprint"],
                    md_text=bad_md,
                    pptx_bytes=pptx_b,
                    docx_bytes=docx_b,
                    py_ast_ok=True,
                    py_ast_err="",
                    starter_files=man["starterMeta"]["files"],
                )
                d14_neg = next(c for c in det_neg["checks"] if c["id"] == "D-14")
                self.assertEqual(d14_neg["status"], "FAIL", "Gate D-14 must FAIL on adversarial input!")

                # Multi-$ FinOps negative control on Gate D-14 (must NOT treat two '$' amounts as LaTeX math)
                bad_multi_dollar_md = good_md + "\nAt $12,400/mo on GEAP — versus $3,657/mo on Agent Engine.\n"
                det_neg_dollar = cb1.run_deterministic_quality_gate(
                    bp=man["blueprint"],
                    md_text=bad_multi_dollar_md,
                    pptx_bytes=pptx_b,
                    docx_bytes=docx_b,
                    py_ast_ok=True,
                    py_ast_err="",
                    starter_files=man["starterMeta"]["files"],
                )
                d14_neg_dollar = next(c for c in det_neg_dollar["checks"] if c["id"] == "D-14")
                self.assertEqual(d14_neg_dollar["status"], "FAIL", "Gate D-14 must FAIL when GEAP/em-dash sits between two '$' currency figures!")
            finally:
                for k_e, v_e in old_env.items():
                    if v_e is None:
                        cb1.os.environ.pop(k_e, None)
                    else:
                        cb1.os.environ[k_e] = v_e

    def test_06_all_12_inline_diagrams_e2e_flows_portal_and_deck_json_v020_clean(self) -> None:
        all_12_ids = (
            "ws1-5hop-governance-baseline",
            "ws2-pattern-a-pooled",
            "ws3-pattern-b-silo",
            "ws4-pattern-c-hybrid",
            "ws5-decision-tree-and-triad",
            "ws1-c4-l3-process-sequence-swimlane",
            "ws2-c4-l3-mode-a-cow-prefork-heap-wipe-swimlane",
            "ws2-c4-l3-mode-b-session-sandbox-sticky-latch-swimlane",
            "ws3-c4-l3-cmek-killswitch-swimlane",
            "ws4-c4-l3-live-tier-promotion-swimlane",
            "ws5-c4-l3-dynamic-skill-delegation-swimlane",
            "saas10-multicloud-a2a-mcp-bridge",
        )
        diag_ban_re = re.compile(
            r"(?:\bGEAP\b|Gemini\s+Enterprise\s+Agent\s+Platform|\bVertex\b|\bWorkstream\b|\bWS[1-5]\b|"
            r"\$\d|\bCOGS\b|~?15(?:\.0)?x|1\.8|2\.8x|1\.0x|--workers\s*1|\bNOBYPASSRLS\b|"
            r"169\.254\.169\.254|\bcontextvars\b|tenant-finvault-alpha|—)",
            re.IGNORECASE,
        )
        for did in all_12_ids:
            drawio_p = ROOT_DIR / "diagrams" / f"{did}.drawio"
            svg_p = ROOT_DIR / "diagrams" / f"{did}.svg"
            png_p = ROOT_DIR / "diagrams" / f"{did}.drawio.png"
            self.assertTrue(drawio_p.is_file(), f"Missing {drawio_p}")
            self.assertTrue(svg_p.is_file(), f"Missing {svg_p}")
            self.assertTrue(png_p.is_file(), f"Missing {png_p}")
            drawio_root = ET.fromstring(drawio_p.read_text(encoding="utf-8"))
            for cell in drawio_root.findall(".//mxCell"):
                raw_v = cell.attrib.get("value", "")
                if not raw_v:
                    continue
                import html as _h
                plain_v = _h.unescape(re.sub(r"<[^>]+>", " ", raw_v)).strip()
                if plain_v:
                    hits_d = diag_ban_re.findall(plain_v)
                    self.assertEqual(hits_d, [], f"{did}.drawio cell {cell.attrib.get('id')} contains banned v0.2.0 token {hits_d} in {plain_v!r}")
            svg_root = ET.fromstring(svg_p.read_text(encoding="utf-8"))
            for t_node in svg_root.itertext():
                ts = (t_node or "").strip()
                if not ts:
                    continue
                hits = diag_ban_re.findall(ts)
                self.assertEqual(hits, [], f"{did}.svg contains banned v0.2.0 token {hits} in {ts!r}")

        # Verify diagrams/diagram_e2e_flows.json & blogs/ws1..ws5-*.deck.json
        json_ban_re = re.compile(
            r"(?:\bGEAP\b|Gemini\s+Enterprise\s+Agent\s+Platform|\bVertex\b|\bWorkstream\s+[1-5]\b|"
            r"\$\d|\bCOGS\b|~?15(?:\.0)?x|\b1\.8x\b|\b2\.8x\b|\b1\.0x\b|--workers\s*1|"
            r"\bNOBYPASSRLS\b|169\.254\.169\.254|\bcontextvars\b|tenant-finvault-alpha|—)",
            re.IGNORECASE,
        )
        skip_keys = {"id", "workstream", "gcpProject", "runtimeTarget", "codeModules", "generatedAt", "layout", "file", "image", "svg", "drawio"}

        def _collect_strings(obj) -> list[str]:
            out: list[str] = []
            if isinstance(obj, str):
                scrubbed = re.sub(r"https?://[^\s)\]]+|workstream-[1-5]-[A-Za-z0-9_./-]+", "", obj)
                out.append(scrubbed)
            elif isinstance(obj, list):
                for item in obj:
                    out.extend(_collect_strings(item))
            elif isinstance(obj, dict):
                for k, v in obj.items():
                    if k not in skip_keys:
                        out.extend(_collect_strings(v))
            return out

        ef_data = json.loads((ROOT_DIR / "diagrams/diagram_e2e_flows.json").read_text(encoding="utf-8"))
        for s_val in _collect_strings(ef_data):
            hits = json_ban_re.findall(s_val)
            self.assertEqual(hits, [], f"diagram_e2e_flows.json contains banned token {hits} in {s_val[:120]!r}")

        for dj_p in sorted((ROOT_DIR / "blogs").glob("ws[1-5]-*.deck.json")):
            dj_data = json.loads(dj_p.read_text(encoding="utf-8"))
            for s_val in _collect_strings(dj_data):
                hits = json_ban_re.findall(s_val)
                self.assertEqual(hits, [], f"{dj_p.name} contains banned token {hits} in {s_val[:120]!r}")

        idx_head = "\n".join((ROOT_DIR / "index.html").read_text(encoding="utf-8").splitlines()[:165])
        for bad_idx in ("Gemini Enterprise Agent Platform", "Vertex AI Gemini", "1.0x COGS", "Vertex AI 32k", "Dedicated Vertex AI", "Tiered Vertex AI"):
            self.assertNotIn(bad_idx, idx_head, f"index.html header/summary leaks {bad_idx!r}")

    def test_07_overview_patterns_video_resourcekeys_and_e2e_guide_v020_parity(self) -> None:
        """Fail-closed ratchet locking Overview & Patterns slide-count buttons, Google Slides resourcekeys in Video 1 manifests/registry, and Appendix B v0.2.0 deck coverage in END-TO-END-WORKSTREAM-AND-DIAGRAM-GUIDE.md."""
        ov_txt = (ROOT_DIR / "templates/tab_overview.html").read_text(encoding="utf-8")
        for req_ov in (
            "Part 1 Executive Narrative Deck (13 Slides)",
            "Part 2 Executive Narrative Deck (12 Slides)",
            "Part 3 Executive Narrative Deck (12 Slides)",
            "Part 4 Executive Narrative Deck (12 Slides)",
            "Part 5 Executive Narrative Deck (12 Slides)",
            "Part 1 Companion Slides (12 Slides)",
            "Part 2 Companion Slides (10 Slides)",
            "Part 3 Companion Slides (9 Slides)",
            "Part 4 Companion Slides (11 Slides)",
            "Part 5 Companion Slides (11 Slides)",
        ):
            self.assertIn(req_ov, ov_txt, f"tab_overview.html missing updated button label {req_ov!r}")
        for banned_ov in (
            "Executive Narrative Deck (11 Slides)",
            "Executive Narrative Deck (10 Slides)",
            "BLOG 1 (WS1)",
            "BLOG 2 (WS2",
            "BLOG 3 (WS3",
            "BLOG 4 (WS4",
            "BLOG 5 (WS5",
            "Vertex AI Agent Engine",
            "Vertex AI Provisioned Throughput",
            "Vertex AI prompt-cache",
            "Input-Token COGS",
            "90% COGS",
        ):
            self.assertNotIn(banned_ov, ov_txt, f"tab_overview.html still contains stale string {banned_ov!r}")

        pat_txt = (ROOT_DIR / "templates/tab_patterns.html").read_text(encoding="utf-8")
        self.assertIn("Download Editable .pptx (WS1 &bull; 12 Slides)", pat_txt)
        self.assertIn("WS1 • Part 1 of 5 • 12 Lean Slides", pat_txt)
        self.assertNotIn("WS1 &bull; 10 Slides", pat_txt)
        self.assertNotIn("10 Lean Slides", pat_txt)

        reg = json.loads((ROOT_DIR / "data/blog_video_registry.json").read_text(encoding="utf-8"))
        self.assertIn("resourcekey=0-77zXQOQhM63BNHXHkhxpjA", reg["blogs"]["ws1"]["slidePresentation"]["googleSlidesUrl"])
        self.assertIn("resourcekey=0-nfE6x8lGqVjWoF7MRHA2IQ", reg["blogs"]["ws4"]["slidePresentation"]["googleSlidesUrl"])
        ws1_sm = json.loads((ROOT_DIR / "recordings/ws1/slide_deck_delivery_manifest.json").read_text(encoding="utf-8"))
        ws4_sm = json.loads((ROOT_DIR / "recordings/ws4/slide_deck_delivery_manifest.json").read_text(encoding="utf-8"))
        self.assertIn("resourcekey=0-77zXQOQhM63BNHXHkhxpjA", ws1_sm["googleSlidesUrl"])
        self.assertIn("resourcekey=0-nfE6x8lGqVjWoF7MRHA2IQ", ws4_sm["googleSlidesUrl"])

        e2e_md = (ROOT_DIR / "docs/END-TO-END-WORKSTREAM-AND-DIAGRAM-GUIDE.md").read_text(encoding="utf-8")
        for req_e2e in (
            "ws1-12slide-visual-deck.pptx",
            "ws1-executive-architecture-11slide-deck.pptx",
            "[12, 10, 9, 11, 11]",
            "[13, 12, 12, 12, 12]",
            "terminology-bible.md",
        ):
            self.assertIn(req_e2e, e2e_md, f"END-TO-END guide missing {req_e2e!r}")
        for banned_e2e in ("Vertex AI PT", "Vertex AI Model Garden", "Vertex AI dual-model", "Workstreams 1–5"):
            self.assertNotIn(banned_e2e, e2e_md, f"END-TO-END guide still contains {banned_e2e!r}")

    def test_08_auxiliary_decks_ui_and_workstream_docs_zero_v01_redlines(self) -> None:
        """All 27 local .pptx decks, secondary UI templates, JS data, and workstream-*.md must have 0 v0.1 redlines or cloud pricing."""
        banned_rx = re.compile(
            r"Vertex AI Agent Engine|Vertex AI Memory Bank|Vertex AI Model Armor|"
            r"\bCOGS\b|\bBLOG\s+[1-5]\b|\bBlog\s+[1-5]\b|\bWorkstreams?\s+[1-5]\b|"
            r"\$(?:4,100|15,800|6,200|15\.8M|15\.8k|4\.1k)",
            re.I,
        )
        for pptx_path in sorted((ROOT_DIR / "slides").glob("*.pptx")):
            with zipfile.ZipFile(pptx_path, "r") as zf:
                for member in zf.namelist():
                    if re.match(r"^ppt/(?:slides/slide|notesSlides/notesSlide)\d+\.xml$", member):
                        root = ET.fromstring(zf.read(member))
                        txt = " ".join(
                            t.text
                            for t in root.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}t")
                            if t.text
                        )
                        m = banned_rx.search(txt)
                        self.assertIsNone(
                            m,
                            f"{pptx_path.name} ({member}) still contains legacy v0.1 redline or pricing: {m.group(0) if m else ''!r}",
                        )

        text_files = [
            ROOT_DIR / "templates/tab_patterns.html",
            ROOT_DIR / "templates/tab_screenshots.html",
            ROOT_DIR / "js/diagrams_atlas_data.js",
            ROOT_DIR / "js/data.js",
            ROOT_DIR / "blogs/ws1-reference-architecture-taxonomy-and-5hop-baseline.deck.json",
        ]
        for ws_dir in (
            "workstream-1-reference-architecture",
            "workstream-2-pattern-a-pooled",
            "workstream-3-pattern-b-siloed",
            "workstream-4-pattern-c-hybrid",
            "workstream-5-wrap-up-and-backlog",
        ):
            text_files.extend(sorted((ROOT_DIR / ws_dir).rglob("*.md")))

        for tf in text_files:
            txt = tf.read_text(encoding="utf-8")
            m = banned_rx.search(txt)
            self.assertIsNone(
                m,
                f"{tf.relative_to(ROOT_DIR)} still contains legacy v0.1 redline: {m.group(0) if m else ''!r}",
            )

    def test_09_ws3_deep_proofread_ground_truth_invariants(self) -> None:
        """Fail-closed ratchet locking WS3 deep proofreading fixes across server aliases, IAM PAB CLI flags, GKE Confidential GPU/Filestore ROX manifests, Terraform silo stacks, Cloud Shell starter, and repo-wide hallucination purges."""
        srv_txt = (ROOT_DIR / "server.py").read_text(encoding="utf-8")
        self.assertNotIn("siloed_agent_service.py", srv_txt, "Broken 404 alias siloed_agent_service.py regressed in server.py")
        self.assertIn("pattern_b_siloed_service.py", srv_txt)

        # Repo-wide purge of hallucinated model/CLI/header strings across runtime, docs, diagrams & slides
        for banned_global, paths in (
            (
                "X-Gemini-AI-LLM-Request-Type",
                list((ROOT_DIR / "blogs").glob("*.md"))
                + list((ROOT_DIR / "docs").rglob("*.md"))
                + list((ROOT_DIR / "workstream-3-pattern-b-siloed").rglob("*.md")),
            ),
            (
                "gcloud alpha agents",
                list((ROOT_DIR / "diagrams").glob("*.json"))
                + list((ROOT_DIR / "diagrams").glob("*.drawio"))
                + list((ROOT_DIR / "scripts").glob("*.mjs")),
            ),
            (
                "gemini-3.8-flash",
                list((ROOT_DIR / "diagrams").glob("*.json"))
                + list((ROOT_DIR / "diagrams").glob("*.drawio"))
                + list((ROOT_DIR / "diagrams").glob("*.svg")),
            ),
        ):
            for p in paths:
                self.assertNotIn(banned_global, p.read_text(encoding="utf-8"), f"{p.relative_to(ROOT_DIR)} still contains {banned_global!r}")

        for pptx_p in sorted((ROOT_DIR / "slides").glob("*.pptx")):
            with zipfile.ZipFile(pptx_p, "r") as zf:
                for member in zf.namelist():
                    if re.match(r"^ppt/(?:slides/slide|notesSlides/notesSlide)\d+\.xml$", member):
                        txt = zf.read(member).decode("utf-8", errors="ignore")
                        self.assertNotIn("gemini-3.8-flash", txt, f"{pptx_p.name}:{member} still contains gemini-3.8-flash")
                        self.assertNotIn("$19,500", txt, f"{pptx_p.name}:{member} still contains $19,500")

        # IAM PAB CLI flag ground truth (--details-rules= + policy-bindings create, zero --file=)
        for md_p in (
            ROOT_DIR / "blogs/ws3-pattern-b-sovereign-silos.md",
            ROOT_DIR / "docs/internal-guides/part3-siloed-internal-guide.md",
            *sorted((ROOT_DIR / "workstream-3-pattern-b-siloed").rglob("*.md")),
        ):
            md_t = md_p.read_text(encoding="utf-8")
            if "gcloud iam principal-access-boundary-policies" in md_t:
                self.assertNotIn("--file=", md_t, f"{md_p.relative_to(ROOT_DIR)} uses invalid --file= on principal-access-boundary-policies")
                self.assertIn("--details-rules=", md_t, f"{md_p.relative_to(ROOT_DIR)} missing --details-rules=")

        # GKE air-gapped Gemma 3 manifest ground truth (ReadOnlyMany PVC + TDX H100 80GB)
        gke_yaml = (ROOT_DIR / "workstream-3-pattern-b-siloed/3.3-solution-implementation/gke_gemma3_airgapped_manifest.yaml").read_text(encoding="utf-8")
        for req_y in ("ReadOnlyMany", "filestore.csi.storage.gke.io", "a3-highgpu-1g", "TDX", "nvidia-h100-80gb", "--tensor-parallel-size=1"):
            self.assertIn(req_y, gke_yaml, f"gke_gemma3_airgapped_manifest.yaml missing {req_y!r}")

        # Terraform 3.6 silo blueprint ground truth (separated gke-etcd-cmek, Standard Private GKE, restricted VIP DNS + REP PSC + project-parented PAB binding)
        tf36 = (ROOT_DIR / "workstream-3-pattern-b-siloed/3.6-terraform-silo-blueprint/main.tf").read_text(encoding="utf-8")
        for req_tf in (
            "gke-etcd-cmek",
            "SEV_SNP",
            "199.36.153.4/30",
            "principal_access_boundary_policy_id",
            "google_iam_projects_policy_binding",
            "google_network_connectivity_regional_endpoint",
            'purpose      = "GCE_ENDPOINT"',
            'name         = "modelarmor.${var.region}.rep.googleapis.com."',
            "google_project_service_identity",
        ):
            self.assertIn(req_tf, tf36, f"3.6/main.tf missing {req_tf!r}")
        self.assertNotIn("enable_autopilot", tf36, "3.6/main.tf regressed to Autopilot combined with node_pool")

        setup32 = (ROOT_DIR / "workstream-3-pattern-b-siloed/3.2-multi-project-silo-and-cmek-setup.md").read_text(encoding="utf-8")
        self.assertIn('--project="${FINVAULT_PROJECT}"', setup32)
        self.assertNotIn("policy-bindings create finvault-silo-pab-binding \\\n  --organization=", setup32)

        # Regional KMS non-replication DR rule present in both customer blog & internal guide
        for dr_doc in (
            ROOT_DIR / "blogs/ws3-pattern-b-sovereign-silos.md",
            ROOT_DIR / "docs/internal-guides/part3-siloed-internal-guide.md",
        ):
            dr_txt = dr_doc.read_text(encoding="utf-8")
            self.assertIn("never replicated across", dr_txt, f"{dr_doc.name} missing regional KMS non-replication DR rule")
            self.assertIn("standby", dr_txt, f"{dr_doc.name} missing standby regional keyring DR rule")

        # Internal GKE Service FQDN parity & PDF attachment prefix
        silo_svc_py = (ROOT_DIR / "workstream-3-pattern-b-siloed/3.3-solution-implementation/pattern_b_siloed_service.py").read_text(encoding="utf-8")
        self.assertIn("gemma3-internal-svc.finvault-sovereign-agents.svc.cluster.local:8000/v1", silo_svc_py)
        self.assertNotIn("silo-inference.svc.cluster.local", silo_svc_py)
        self.assertNotIn('filename="GEAP-', srv_txt)

        # Secondary diagrams & E2E flows ground truth
        e2e_raw = (ROOT_DIR / "diagrams/diagram_e2e_flows.json").read_text(encoding="utf-8")
        for banned_e2e in ("Sovereign Agent Engine", "60-second", "cryptoKeyDecrypter", "immediately renders"):
            self.assertNotIn(banned_e2e, e2e_raw)
        self.assertNotIn("Vertex AI Agent Engine", (ROOT_DIR / "diagrams/ws3-pattern-b-sovereign-silos-architecture.drawio").read_text(encoding="utf-8"))
        s16_txt = (ROOT_DIR / "diagrams/s16-ws3-confidential-gke-sev-snp-enclave.drawio").read_text(encoding="utf-8")
        self.assertIn("Intel TDX + H100 80GB Confidential GPU", s16_txt)
        self.assertNotIn("AMD EPYC SEV-SNP encrypts model weights", s16_txt)

        # Cloud Shell starter ground truth (vpc_access + dynamic primary key check + zero x-cloud-trace-context auth bypass)
        ex_tf = (ROOT_DIR / "examples/blog-03-pattern-b-siloed/terraform/main.tf").read_text(encoding="utf-8")
        self.assertIn("vpc_access", ex_tf)
        self.assertIn('"run.googleapis.com"', ex_tf)
        ex_py = (ROOT_DIR / "examples/blog-03-pattern-b-siloed/app/main.py").read_text(encoding="utf-8")
        self.assertIn("CMEK_KEY_NAME", ex_py)
        self.assertIn("crypto_key.primary", ex_py)
        self.assertNotIn("x-cloud-trace-context", ex_py, "Spoofable x-cloud-trace-context auth bypass regressed in starter app/main.py")

        # WS3 Slide 2 TDX H100 GPU attribution, Slide 8 Blue ACTIVE wrapper & Slide 9 regional KMS non-replication DR
        with zipfile.ZipFile(ROOT_DIR / "slides/ws3-12slide-visual-deck.pptx", "r") as zf:
            s2_xml = zf.read("ppt/slides/slide2.xml").decode("utf-8")
            self.assertIn("Intel TDX + H100 Confidential GPUs", s2_xml)
            self.assertNotIn("AMD SEV-SNP Confidential VMs", s2_xml)
            s8_xml = zf.read("ppt/slides/slide8.xml").decode("utf-8")
            self.assertIn('val="1A73E8"', s8_xml)
            self.assertNotIn('val="B91C1C"', s8_xml, "WS3 Slide 8 regressed to crimson ACTIVE (BEFORE) wrapper")
            s9_xml = zf.read("ppt/slides/slide9.xml").decode("utf-8")
            self.assertIn("never replicated cross-region", s9_xml)
            self.assertNotIn("Hop 4 trap", s9_xml)


if __name__ == "__main__":
    unittest.main()
