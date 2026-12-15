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
        "blogs/pattern-a-pooled.md",
        "blogs/pattern-b-sovereign-silo.md",
        "blogs/pattern-c-hybrid-psc.md",
        "blogs/decision-guide-agentic-triad.md",
    )

    INTERNAL_GUIDES = (
        "docs/internal-guides/pattern-a-pooled-internal-guide.md",
        "docs/internal-guides/pattern-b-sovereign-silo-internal-guide.md",
        "docs/internal-guides/pattern-c-hybrid-psc-internal-guide.md",
        "docs/internal-guides/decision-guide-agentic-triad-internal-guide.md",
    )

    SERIES_DOCX = (
        "docs/word/pattern-a-pooled.docx",
        "docs/word/pattern-b-sovereign-silo.docx",
        "docs/word/pattern-c-hybrid-psc.docx",
        "docs/word/decision-guide-agentic-triad.docx",
    )

    SERIES_SLIDE_DECKS = (
        "slides/pattern-a-pooled-11slide-master-deck.pptx",
        "slides/pattern-b-sovereign-silo-13slide-master-deck.pptx",
        "slides/pattern-c-hybrid-psc-14slide-master-deck.pptx",
        "slides/decision-guide-agentic-triad-15slide-master-deck.pptx",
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
        for key in ("PATTERN_A", "PATTERN_B", "PATTERN_C", "DECISION_GUIDE"):
            dentry = docs_map.get(key, {})
            self.assertIn("tab=t.0", str(dentry.get("googleDocsDocxUrl") or ""), f"{key} docx URL missing tab=t.0")
            self.assertIn("tab=t.0", str(dentry.get("googleDocsPdfUrl") or ""), f"{key} pdf URL missing tab=t.0")

        self.assertIn("11-Slide", str((manifest.get("slides") or {}).get("PATTERN_A", {}).get("title") or ""))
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
                note_all_text_parts = []
                for nname in note_names:
                    root_n_pre = ET.fromstring(zf.read(nname))
                    note_all_text_parts.extend((t_el.text or "") for t_el in root_n_pre.findall(".//a:t", ns))
                deck_joined = " ".join(deck_all_text_parts + note_all_text_parts)
                deck_joined_low = deck_joined.lower()
                for landmark_label, landmark_alts in (
                    ("Disaggregated Brain", ("disaggregated brain", "stateless brain & hands", "stateless brain and hands")),
                    ("Cymbal CloudOps", ("cymbal cloudops",)),
                    ("Anchor Tenant/Persona", ("priya", "finvault", "retailstream")),
                    ("Policy / Agent Gateways", ("policy gateways", "agent gateway")),
                    ("The Brain", ("the brain", "cloud run gen2")),
                    ("The Hands", ("the hands", "gvisor")),
                    ("The Vault", ("the vault",)),
                    ("Memory Bank", ("memory bank",)),
                    ("AlloyDB", ("alloydb",)),
                    ("Cloud SQL", ("cloud sql",)),
                    ("Spanner", ("spanner",)),
                    ("BigQuery", ("bigquery",)),
                ):
                    self.assertTrue(
                        any(alt in deck_joined_low for alt in landmark_alts),
                        f"{pp.name} missing required v0.2.0 slide section landmark {landmark_label!r} (checked {landmark_alts})",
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
            "pattern-a-5hop-governance-baseline",
            "pattern-a-pooled",
            "pattern-b-sovereign-silo",
            "pattern-c-hybrid-psc",
            "decision-guide-pattern-selector",
            "pattern-a-5hop-process-swimlane",
            "pattern-a-cow-prefork-swimlane",
            "pattern-a-session-sandbox-swimlane",
            "pattern-b-cmek-killswitch-swimlane",
            "pattern-c-live-tier-promotion-swimlane",
            "decision-guide-dynamic-skill-delegation-swimlane",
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

        for dj_p in sorted((ROOT_DIR / "blogs").glob("*.deck.json")):
            dj_data = json.loads(dj_p.read_text(encoding="utf-8"))
            for s_val in _collect_strings(dj_data):
                hits = json_ban_re.findall(s_val)
                self.assertEqual(hits, [], f"{dj_p.name} contains banned token {hits} in {s_val[:120]!r}")

        idx_head = "\n".join((ROOT_DIR / "index.html").read_text(encoding="utf-8").splitlines()[:165])
        for bad_idx in ("Gemini Enterprise Agent Platform", "Vertex AI Gemini", "1.0x COGS", "Vertex AI 32k", "Dedicated Vertex AI", "Tiered Vertex AI"):
            self.assertNotIn(bad_idx, idx_head, f"index.html header/summary leaks {bad_idx!r}")

    def test_07_overview_patterns_video_resourcekeys_and_e2e_guide_v020_parity(self) -> None:
        """Fail-closed ratchet locking Overview & Patterns slide-count buttons, Google Slides resourcekeys in Video 1 manifests/registry, and Appendix B v0.2.0 deck coverage in MULTI-TENANT-AI-ARCHITECTURE-GUIDE.md."""
        ov_txt = (ROOT_DIR / "templates/tab_overview.html").read_text(encoding="utf-8")
        for req_ov in (
            "Part 1 · Pattern A",
            "Part 2 · Pattern B",
            "Part 3 · Pattern C",
            "Part 4 · Decision Guide",
            "11-Slide Unified Master",
            "22-Slide Live Runbook",
        ):
            self.assertIn(req_ov, ov_txt, f"tab_overview.html missing updated Option A label {req_ov!r}")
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
        self.assertIn("Part 1 · Pattern A", pat_txt)
        self.assertNotIn("WS1 &bull; 10 Slides", pat_txt)
        self.assertNotIn("10 Lean Slides", pat_txt)

        reg = json.loads((ROOT_DIR / "data/blog_video_registry.json").read_text(encoding="utf-8"))
        self.assertIn("1iDisKsFsqbgxX5lFh3KHd4vI7fWQlRDf8iph74kJdRQ", reg["blogs"]["pattern-a-pooled"]["slidePresentation"]["googleSlidesUrl"])
        self.assertIn("resourcekey=0-nfE6x8lGqVjWoF7MRHA2IQ", reg["blogs"]["pattern-c-hybrid-psc"]["slidePresentation"]["googleSlidesUrl"])
        pa_sm = json.loads((ROOT_DIR / "recordings/pattern-a-pooled/slide_deck_delivery_manifest.json").read_text(encoding="utf-8"))
        pc_sm = json.loads((ROOT_DIR / "recordings/pattern-c-hybrid-psc/slide_deck_delivery_manifest.json").read_text(encoding="utf-8"))
        self.assertIn("1iDisKsFsqbgxX5lFh3KHd4vI7fWQlRDf8iph74kJdRQ", pa_sm["googleSlidesUrl"])
        self.assertIn("resourcekey=0-nfE6x8lGqVjWoF7MRHA2IQ", pc_sm["googleSlidesUrl"])

        e2e_md = (ROOT_DIR / "docs/MULTI-TENANT-AI-ARCHITECTURE-GUIDE.md").read_text(encoding="utf-8")
        for req_e2e in (
            "pattern-a-pooled-11slide-master-deck.pptx",
            "pattern-b-sovereign-silo-13slide-master-deck.pptx",
            "pattern-c-hybrid-psc-14slide-master-deck.pptx",
            "decision-guide-agentic-triad-15slide-master-deck.pptx",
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
            ROOT_DIR / "js/data.js",
            ROOT_DIR / "blogs/pattern-a-pooled.deck.json",
        ]
        for ws_dir in (
            "pattern-a-pooled",
            "pattern-a-pooled",
            "pattern-b-sovereign-silo",
            "pattern-c-hybrid-psc",
            "decision-guide-agentic-triad",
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
                + list((ROOT_DIR / "pattern-b-sovereign-silo").rglob("*.md")),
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
            ROOT_DIR / "blogs/pattern-b-sovereign-silo.md",
            ROOT_DIR / "docs/internal-guides/pattern-b-sovereign-silo-internal-guide.md",
            *sorted((ROOT_DIR / "pattern-b-sovereign-silo").rglob("*.md")),
        ):
            md_t = md_p.read_text(encoding="utf-8")
            if "gcloud iam principal-access-boundary-policies" in md_t:
                self.assertNotIn("--file=", md_t, f"{md_p.relative_to(ROOT_DIR)} uses invalid --file= on principal-access-boundary-policies")
                self.assertIn("--details-rules=", md_t, f"{md_p.relative_to(ROOT_DIR)} missing --details-rules=")

        # GKE air-gapped Gemma 3 manifest ground truth (ReadOnlyMany PVC + TDX H100 80GB)
        gke_yaml = (ROOT_DIR / "pattern-b-sovereign-silo/solution-implementation/gke_gemma3_airgapped_manifest.yaml").read_text(encoding="utf-8")
        for req_y in ("ReadOnlyMany", "filestore.csi.storage.gke.io", "a3-highgpu-1g", "TDX", "nvidia-h100-80gb", "--tensor-parallel-size=1"):
            self.assertIn(req_y, gke_yaml, f"gke_gemma3_airgapped_manifest.yaml missing {req_y!r}")

        # Terraform 3.6 silo blueprint ground truth (separated gke-etcd-cmek, Standard Private GKE, restricted VIP DNS + REP PSC + project-parented PAB binding)
        tf36 = (ROOT_DIR / "pattern-b-sovereign-silo/terraform-silo-blueprint/main.tf").read_text(encoding="utf-8")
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

        setup32 = (ROOT_DIR / "pattern-b-sovereign-silo/multi-project-silo-and-cmek-setup.md").read_text(encoding="utf-8")
        self.assertIn('--project="${FINVAULT_PROJECT}"', setup32)
        self.assertNotIn("policy-bindings create finvault-silo-pab-binding \\\n  --organization=", setup32)

        # Regional KMS non-replication DR rule present in both customer blog & internal guide
        for dr_doc in (
            ROOT_DIR / "blogs/pattern-b-sovereign-silo.md",
            ROOT_DIR / "docs/internal-guides/pattern-b-sovereign-silo-internal-guide.md",
        ):
            dr_txt = dr_doc.read_text(encoding="utf-8")
            self.assertIn("never replicated across", dr_txt, f"{dr_doc.name} missing regional KMS non-replication DR rule")
            self.assertIn("standby", dr_txt, f"{dr_doc.name} missing standby regional keyring DR rule")

        # Internal GKE Service FQDN parity & PDF attachment prefix
        silo_svc_py = (ROOT_DIR / "pattern-b-sovereign-silo/solution-implementation/pattern_b_siloed_service.py").read_text(encoding="utf-8")
        self.assertIn("gemma3-internal-svc.finvault-sovereign-agents.svc.cluster.local:8000/v1", silo_svc_py)
        self.assertNotIn("silo-inference.svc.cluster.local", silo_svc_py)
        self.assertNotIn('filename="GEAP-', srv_txt)

        # Secondary diagrams & E2E flows ground truth
        e2e_raw = (ROOT_DIR / "diagrams/diagram_e2e_flows.json").read_text(encoding="utf-8")
        for banned_e2e in ("Sovereign Agent Engine", "60-second", "cryptoKeyDecrypter", "immediately renders"):
            self.assertNotIn(banned_e2e, e2e_raw)
        self.assertNotIn("Vertex AI Agent Engine", (ROOT_DIR / "diagrams/pattern-b-sovereign-silos-architecture.drawio").read_text(encoding="utf-8"))
        pb_v7_txt = (ROOT_DIR / "diagrams/pattern-b-sovereign-silo-v7-topology.drawio").read_text(encoding="utf-8")
        self.assertIn("TDX/H100", pb_v7_txt)
        self.assertNotIn("AMD EPYC SEV-SNP encrypts model weights", pb_v7_txt)

        # Cloud Shell starter ground truth (vpc_access + dynamic primary key check + zero x-cloud-trace-context auth bypass)
        ex_tf = (ROOT_DIR / "examples/pattern-b-sovereign-silo/terraform/main.tf").read_text(encoding="utf-8")
        self.assertIn("vpc_access", ex_tf)
        self.assertIn('"run.googleapis.com"', ex_tf)
        ex_py = (ROOT_DIR / "examples/pattern-b-sovereign-silo/app/main.py").read_text(encoding="utf-8")
        self.assertIn("CMEK_KEY_NAME", ex_py)
        self.assertIn("crypto_key.primary", ex_py)
        self.assertNotIn("x-cloud-trace-context", ex_py, "Spoofable x-cloud-trace-context auth bypass regressed in starter app/main.py")

        # Pattern B 13-Slide Master Deck: TDX H100 GPU attribution (S02 + S06), Blue/Green active proof (S04/S10), regional KMS non-replication DR (S12)
        with zipfile.ZipFile(ROOT_DIR / "slides/pattern-b-sovereign-silo-13slide-master-deck.pptx", "r") as zf:
            s2_xml = zf.read("ppt/slides/slide2.xml").decode("utf-8")
            s6_xml = zf.read("ppt/slides/slide6.xml").decode("utf-8")
            self.assertIn("Intel TDX", s2_xml)
            self.assertIn("Intel Xeon TDX", s6_xml)
            self.assertIn("H100", s6_xml)
            self.assertNotIn("AMD SEV-SNP Confidential VMs", s2_xml)
            s10_xml = zf.read("ppt/slides/slide10.xml").decode("utf-8")
            self.assertNotIn('val="B91C1C"', s10_xml, "Pattern B Slide 10 regressed to crimson ACTIVE wrapper")
            s12_xml = zf.read("ppt/slides/slide12.xml").decode("utf-8")
            self.assertIn("never replicates", s12_xml.lower())
            self.assertNotIn("Hop 4 trap", s12_xml)

    def test_10_executive_navy_gdocs_styler_wired_and_valid(self) -> None:
        from scripts import apply_executive_navy_gdocs_style as gdoc_navy

        pub_src = (ROOT_DIR / "scripts/build_gcp_branded_blog_docs.py").read_text(encoding="utf-8")
        self.assertIn("apply_executive_navy_to_gdoc_tab", pub_src, "build_gcp_branded_blog_docs.py must apply Executive Navy Slate natively to live Google Docs")
        self.assertIn('"--target-width",\n                "540"', pub_src, "build_gcp_branded_blog_docs.py must lock table width to 540pt Pageless prose column")
        styler_src = (ROOT_DIR / "scripts/apply_executive_navy_gdocs_style.py").read_text(encoding="utf-8")
        self.assertIn('"--width-budget", "540"', styler_src, "apply_executive_navy_gdocs_style.py must snap tables to 540pt Pageless prose column")

        spec = gdoc_navy.load_spec()
        sample_body = {
            "content": [
                {
                    "startIndex": 1, "endIndex": 20,
                    "paragraph": {
                        "paragraphStyle": {"namedStyleType": "HEADING_2"},
                        "elements": [{"startIndex": 1, "endIndex": 20, "textRun": {"content": "3. Session & Memory\n", "textStyle": {}}}],
                    },
                },
                {
                    "startIndex": 20, "endIndex": 21,
                    "paragraph": {
                        "paragraphStyle": {
                            "namedStyleType": "NORMAL_TEXT",
                            "borderLeft": {"dashStyle": "SOLID"},
                            "borderRight": {"dashStyle": "SOLID"},
                            "shading": {"backgroundColor": {}},
                        },
                        "elements": [{"startIndex": 20, "endIndex": 21, "textRun": {"content": "\n", "textStyle": {}}}],
                    },
                },
                {
                    "startIndex": 25, "endIndex": 80,
                    "table": {
                        "tableRows": [
                            {"tableCells": [{"content": [{"startIndex": 28, "endIndex": 36, "paragraph": {"elements": [{"startIndex": 28, "endIndex": 36, "textRun": {"content": "Header\n", "textStyle": {}}}]}}]}]},
                            {"tableCells": [{"content": [{"startIndex": 40, "endIndex": 48, "paragraph": {"elements": [{"startIndex": 40, "endIndex": 48, "textRun": {"content": "Row 1\n", "textStyle": {}}}]}}]}]},
                        ]
                    },
                },
            ]
        }
        reqs, stats = gdoc_navy.build_tab_style_requests(sample_body, "t.0", spec)
        self.assertEqual(stats["headings"], 1)
        self.assertEqual(stats["codeLines"], 1, "Blank code-block lines must retain continuous Navy left accent bar")
        self.assertEqual(stats["tables"], 1)
        raw_dump = json.dumps(reqs)
        self.assertNotIn("tableHeader", raw_dump, "Pageless tabs disallow tableHeader in updateTableRowStyle")
        self.assertIn("0.1059", raw_dump, "Executive Navy #1B365D RGB missing from generated Google Docs requests")

    def test_11_part1_doc_formatting_figures_and_diagram_terms_ratchet(self) -> None:
        """Fail-closed ratchet locking Part 1 Google Doc visual audit fixes across blogs, diagrams, and native Google Docs styler."""
        from scripts import apply_executive_navy_gdocs_style as gdoc_navy

        # 1. Zero raw Google Docs italic-bold collisions *(...**...)* or **: ** double-bold colons across all 4 blog markdowns
        for blog_slug in ("pattern-a-pooled.md", "pattern-b-sovereign-silo.md", "pattern-c-hybrid-psc.md", "decision-guide-agentic-triad.md"):
            md_txt = (ROOT_DIR / "blogs" / blog_slug).read_text(encoding="utf-8")
            self.assertIsNone(
                re.search(r"\*\([^\n]*(?:\*\*|`)[^\n]*\)\*", md_txt),
                f"blogs/{blog_slug} contains *(`...`/**...**)* wrapper that renders literal asterisks in Google Docs",
            )
            self.assertNotIn("**: **", md_txt, f"blogs/{blog_slug} contains double-bold '**: **' colon spacing bug")
            self.assertIsNone(
                re.search(r"^\*\*Series:\*\*[^\n]*—", md_txt, re.M),
                f"blogs/{blog_slug} Series banner still contains em-dash",
            )

        # 2. Zero em-dashes in Tab 2 internal guides
        for ig in sorted((ROOT_DIR / "docs/internal-guides").glob("*.md")):
            self.assertNotIn("—", ig.read_text(encoding="utf-8"), f"{ig.name} still contains prose em-dash")

        # 3. Part 1 strictly sequential Figure 1..5 order (redundant 5-hop baseline Figure 2 dropped) and concise Figure 2 caption
        pa_md = (ROOT_DIR / "blogs/pattern-a-pooled.md").read_text(encoding="utf-8")
        self.assertNotIn("pattern-a-5hop-governance-baseline", pa_md, "Part 1 blog must not embed the dropped redundant 5-hop baseline diagram alongside Figure 1")
        figs = re.findall(r"^\*(Figure\s+\d+):", pa_md, re.M)
        self.assertEqual(figs, ["Figure 1", "Figure 2", "Figure 3", "Figure 4", "Figure 5"])
        fig2_cap = re.search(r"^\*Figure 2:([^\n]+)\*$", pa_md, re.M)
        self.assertIsNotNone(fig2_cap)
        self.assertLessEqual(len(fig2_cap.group(1)), 340, "Figure 2 caption must stay concise (<= 3 lines, not a 9-line wall)")

        # 4. Zero retired Valkey or ARD strings inside Figure 2 and Figure 6 diagrams + compendium mirrors
        for base in ("pattern-a-5hop-governance-baseline", "pattern-a-5hop-process-swimlane"):
            for ddir in (ROOT_DIR / "diagrams", ROOT_DIR / "diagrams/compendium/drawio"):
                for ext in (".drawio", ".svg"):
                    dtxt = (ddir / f"{base}{ext}").read_text(encoding="utf-8")
                    self.assertNotIn("Valkey", dtxt, f"{ddir / (base + ext)} still contains retired Valkey")
                    self.assertNotIn("ARD", dtxt, f"{ddir / (base + ext)} still contains retired ARD")

        # 5. Native Google Docs styler: last meta line spacing, keepWithNext on Provider+Image, centered Figure 1C & screenshot captions
        spec = gdoc_navy.load_spec()
        body = {
            "content": [
                {"startIndex": 1, "endIndex": 20, "paragraph": {"paragraphStyle": {"namedStyleType": "NORMAL_TEXT"}, "elements": [{"startIndex": 1, "endIndex": 20, "textRun": {"content": "Series: Part 1\n", "textStyle": {}}}]}},
                {"startIndex": 20, "endIndex": 40, "paragraph": {"paragraphStyle": {"namedStyleType": "NORMAL_TEXT"}, "elements": [{"startIndex": 20, "endIndex": 40, "textRun": {"content": "Contributors: Team\n", "textStyle": {}}}]}},
                {"startIndex": 40, "endIndex": 65, "paragraph": {"paragraphStyle": {"namedStyleType": "NORMAL_TEXT"}, "elements": [{"startIndex": 40, "endIndex": 65, "textRun": {"content": "Provider: Google Cloud\n", "textStyle": {}}}]}},
                {"startIndex": 65, "endIndex": 67, "paragraph": {"paragraphStyle": {"namedStyleType": "NORMAL_TEXT"}, "elements": [{"startIndex": 65, "endIndex": 66, "inlineObjectElement": {"inlineObjectId": "kix.1"}}, {"startIndex": 66, "endIndex": 67, "textRun": {"content": "\n", "textStyle": {}}}]}},
                {"startIndex": 67, "endIndex": 100, "paragraph": {"paragraphStyle": {"namedStyleType": "NORMAL_TEXT"}, "elements": [{"startIndex": 67, "endIndex": 100, "textRun": {"content": "PA-BA-01 BEFORE: Scoped proof.\n", "textStyle": {"italic": True}}}]}},
                {"startIndex": 100, "endIndex": 128, "paragraph": {"paragraphStyle": {"namedStyleType": "NORMAL_TEXT"}, "elements": [{"startIndex": 100, "endIndex": 128, "textRun": {"content": "Figure 1C: Hybrid bridge.\n", "textStyle": {"italic": True}}}]}},
            ]
        }
        reqs, _ = gdoc_navy.build_tab_style_requests(body, "t.0", spec)
        pstyles = {
            r["raw_request"]["updateParagraphStyle"]["range"]["startIndex"]: r["raw_request"]["updateParagraphStyle"]["paragraphStyle"]
            for r in reqs
            if "updateParagraphStyle" in r.get("raw_request", {})
        }
        self.assertEqual(pstyles[1]["spaceBelow"]["magnitude"], 3.0)
        self.assertEqual(pstyles[20]["spaceBelow"]["magnitude"], 10.0, "Final meta banner line must have 10pt bottom separation")
        self.assertTrue(pstyles[40].get("keepWithNext"), "Provider: line before screenshot must set keepWithNext=True")
        self.assertTrue(pstyles[65].get("keepWithNext"), "Screenshot paragraph before caption must set keepWithNext=True")
        self.assertEqual(pstyles[67].get("alignment"), "CENTER", "Italic screenshot caption after image must be centered")
        self.assertEqual(pstyles[100].get("alignment"), "CENTER", "Figure 1C caption must be centered")

    def test_12_option1_repo_hygiene_and_cve_pins_ratchet(self) -> None:
        """Fail-closed ratchet locking Option 1 repo purge: zero personal home paths in scripts/tests, zero dead WS1..WS5 builders or vendor/drawio, slides/previews included in Docker image, and patched Starlette>=0.49.1 pins."""
        banned_home_prefix = "/usr/local/google/home/" + "nitinagga"
        for p in list((ROOT_DIR / "scripts").rglob("*")) + list((ROOT_DIR / "tests").rglob("*.py")):
            if p.is_file() and p.suffix in (".py", ".mjs", ".js", ".ts", ".sh"):
                txt = p.read_text(encoding="utf-8", errors="ignore")
                self.assertNotIn(banned_home_prefix, txt, f"{p.relative_to(ROOT_DIR)} leaks personal Cloudtop home path")

        for purged in (
            "scripts/build_ws1_12slide_visual_deck.ts",
            "scripts/build_ws2_upgraded_visual_deck.ts",
            "scripts/build_ws3_upgraded_visual_deck.ts",
            "scripts/build_ws4_upgraded_visual_deck.ts",
            "scripts/build_ws5_upgraded_visual_deck.ts",
            "scripts/assemble_exec_narrative_decks.py",
            "scripts/sync_before_after_into_all_decks.py",
            "scripts/run_promptcanvas_vision_pipeline.ts",
            "scripts/blueprints_ext",
            "vendor/drawio/viewer-static.min.js",
        ):
            self.assertFalse((ROOT_DIR / purged).exists(), f"Purged legacy artifact regressed on disk: {purged}")

        dockerignore = (ROOT_DIR / ".dockerignore").read_text(encoding="utf-8")
        self.assertNotIn("slides/previews/", dockerignore, ".dockerignore must not strip slides/previews/ used by live portal filmstrip & Video 1 thumbnails")

        for req_p in sorted((ROOT_DIR / "examples").rglob("requirements.txt")):
            req_txt = req_p.read_text(encoding="utf-8")
            m_st = re.search(r"starlette>=(\d+)\.(\d+)\.(\d+)", req_txt)
            self.assertIsNotNone(m_st, f"{req_p.relative_to(ROOT_DIR)} missing starlette>=X.Y.Z floor pin")
            assert m_st is not None
            st_ver = tuple(int(m_st.group(i)) for i in (1, 2, 3))
            self.assertGreaterEqual(st_ver, (1, 6, 0), f"{req_p.relative_to(ROOT_DIR)} must pin Starlette >=1.6.0 (patches 2025/2026 CVEs), got {st_ver}")
            self.assertNotIn("fastapi==0.115.12", req_txt, f"{req_p.relative_to(ROOT_DIR)} still pins legacy fastapi==0.115.12")

    def test_13_list_blogs_filters_unhydrated_slugs_when_gcs_disabled(self) -> None:
        """Fail-closed regression test: when GEAP_DISABLE_GCS_SYNC=1, list_blogs() must never advertise phantom GCS-only index entries whose local manifest.json is missing (prevents 404 BLOG_NOT_FOUND in offline/CI runs)."""
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            hydrated_dir = root / "hydrated-local-blog"
            hydrated_dir.mkdir(parents=True, exist_ok=True)
            (hydrated_dir / "manifest.json").write_text('{"slug":"hydrated-local-blog","title":"Hydrated"}', encoding="utf-8")
            (root / "index.json").write_text(
                json.dumps({
                    "schemaVersion": "1.0",
                    "updatedAt": "2026-12-11T00:00:00Z",
                    "blogs": [
                        {"slug": "phantom-gcs-only-blog", "title": "Not Downloaded Locally"},
                        {"slug": "hydrated-local-blog", "title": "Hydrated Local Blog"},
                    ],
                }),
                encoding="utf-8",
            )
            prev_dir = os.environ.get("GEAP_CREATE_BLOG1_DIR")
            prev_gcs = os.environ.get("GEAP_DISABLE_GCS_SYNC")
            try:
                os.environ["GEAP_CREATE_BLOG1_DIR"] = tmpdir
                os.environ["GEAP_DISABLE_GCS_SYNC"] = "1"
                blogs = cb1.list_blogs(refresh_gcs=False)
                slugs = [b["slug"] for b in blogs]
                self.assertEqual(slugs, ["hydrated-local-blog"])
            finally:
                if prev_dir is None:
                    os.environ.pop("GEAP_CREATE_BLOG1_DIR", None)
                else:
                    os.environ["GEAP_CREATE_BLOG1_DIR"] = prev_dir
                if prev_gcs is None:
                    os.environ.pop("GEAP_DISABLE_GCS_SYNC", None)
                else:
                    os.environ["GEAP_DISABLE_GCS_SYNC"] = prev_gcs

    def test_14_p0_p1_technical_accuracy_audit_ratchet(self) -> None:
        """Fail-closed regression test locking every P0/P1 technical-accuracy fix across Terraform, SQL RLS, ES256/3LO crypto, A2A Agent Card v0.3, blogs, diagrams, and master slides."""
        # 1. Pattern A Terraform: valid Memory Bank IAM CEL (zero illegal .exists()), GCS-only CAB, fixed SQL path + WAF X-Tenant-ID rule
        tf_a_cel = (ROOT_DIR / "pattern-a-pooled/terraform-starter/wif_and_memory_cel.tf").read_text(encoding="utf-8")
        self.assertNotIn(".exists(", tf_a_cel, "wif_and_memory_cel.tf regressed to invalid IAM CEL .exists() macro")
        self.assertIn("'tenant_id' in api.getAttribute('aiplatform.googleapis.com/memoryScope'", tf_a_cel)
        self.assertIn("'agent_id' in api.getAttribute('aiplatform.googleapis.com/memoryScope'", tf_a_cel)
        self.assertIn("storage.googleapis.com", tf_a_cel)
        tf_a_main = (ROOT_DIR / "pattern-a-pooled/terraform-starter/main.tf").read_text(encoding="utf-8")
        self.assertNotIn("2.3-solution-implementation", tf_a_main)
        self.assertIn("../solution-implementation/pooled_gateway_and_rls.sql", tf_a_main)
        self.assertIn("x-tenant-id", tf_a_main.lower())

        # 2. Pattern B & C Terraform: per-agent 2LO SAs (no IAM OR-union bypass), array google.groups mapping, standardized agent ID, valid GKE/HSM
        for rel_cel in (
            "pattern-b-sovereign-silo/terraform-silo-blueprint/wif_and_memory_cel.tf",
            "pattern-c-hybrid-psc/terraform-hybrid-psc-blueprint/wif_and_memory_cel.tf",
        ):
            cel_txt = (ROOT_DIR / rel_cel).read_text(encoding="utf-8")
            self.assertIn("for_each = toset(", cel_txt, f"{rel_cel} must provision 1 dedicated SA per entitled agent")
            self.assertIn('"google.groups"', cel_txt, f"{rel_cel} missing google.groups array mapping")
            self.assertNotIn("finvault_regulatory_escalation_agent", cel_txt)
        tf_b_main = (ROOT_DIR / "pattern-b-sovereign-silo/terraform-silo-blueprint/main.tf").read_text(encoding="utf-8")
        self.assertNotIn("FIPS 140-3", tf_b_main)
        self.assertRegex(tf_b_main, r"remove_default_node_pool\s*=\s*true")
        self.assertRegex(tf_b_main, r"spot\s*=\s*true")

        # 3. All 3 PostgreSQL / AlloyDB RLS DDL files: pgvector extension, LOGIN role, PERMISSIVE + AS RESTRICTIVE INSERT/UPDATE/DELETE
        for rel_sql in (
            "pattern-a-pooled/solution-implementation/pooled_gateway_and_rls.sql",
            "pattern-b-sovereign-silo/solution-implementation/silo_intra_tenant_rbac_rls.sql",
            "pattern-c-hybrid-psc/solution-implementation/hybrid_spoke_rbac_rls.sql",
        ):
            sql_txt = (ROOT_DIR / rel_sql).read_text(encoding="utf-8")
            self.assertIn("CREATE EXTENSION IF NOT EXISTS vector;", sql_txt, f"{rel_sql} missing pgvector extension")
            self.assertNotRegex(sql_txt, r"CREATE\s+ROLE\s+\S+\s+NOLOGIN", f"{rel_sql} creates unconnectable NOLOGIN app role")
            self.assertRegex(sql_txt, r"AS\s+RESTRICTIVE\s+FOR\s+INSERT", f"{rel_sql} missing AS RESTRICTIVE FOR INSERT")
            self.assertRegex(sql_txt, r"AS\s+RESTRICTIVE\s+FOR\s+UPDATE", f"{rel_sql} missing AS RESTRICTIVE FOR UPDATE")
            self.assertRegex(sql_txt, r"AS\s+RESTRICTIVE\s+FOR\s+DELETE", f"{rel_sql} missing AS RESTRICTIVE FOR DELETE")
            # PostgreSQL rejects a second CREATE POLICY with the same name on the same table, so a repeated
            # block makes the DDL file fail partway through when it is applied.
            created_policies = re.findall(r"^CREATE POLICY\s+(\S+)\s+ON\s+(\S+)", sql_txt, flags=re.M)
            repeated_policies = sorted(
                {f"{name} ON {table}" for name, table in created_policies if created_policies.count((name, table)) > 1}
            )
            self.assertEqual(repeated_policies, [], f"{rel_sql} creates the same policy more than once: {repeated_policies}")
            self.assertNotIn("finvault_regulatory_escalation_agent", sql_txt)

        # 4. Baseline 5-Hop Starter: RFC 7515 ES256 DER -> 64-byte IEEE P1363 converter + cryptographic OIDC verify_oauth2_token
        b5_py = (ROOT_DIR / "examples/pattern-a-pooled/baseline-5hop/app/main.py").read_text(encoding="utf-8")
        self.assertIn("def _der_to_p1363_es256(", b5_py)
        self.assertIn("verify_oauth2_token", b5_py)
        # Unit-verify DER -> 64-byte P1363 helper with a canonical 33-byte leading-zero r and 31-byte short s
        ns_helper: dict = {}
        m_fn = re.search(r"(def _der_to_p1363_es256\(.*?\n)(?=\ndef |\nclass |\Z)", b5_py, re.S)
        self.assertIsNotNone(m_fn)
        exec(m_fn.group(1), ns_helper)
        r_33 = b"\x00" + b"\x80" + b"\x11" * 31
        s_31 = b"\x22" * 31
        seq = b"\x02" + bytes([len(r_33)]) + r_33 + b"\x02" + bytes([len(s_31)]) + s_31
        der_sig = b"\x30" + bytes([len(seq)]) + seq
        raw_p1363 = ns_helper["_der_to_p1363_es256"](der_sig)
        self.assertEqual(len(raw_p1363), 64)
        self.assertEqual(raw_p1363[:32], r_33[1:])
        self.assertEqual(raw_p1363[32:], b"\x00" + s_31)

        # 5. Live functional test: Hop 5 3LO Vault MUST reject same-tenant coworker borrowing another user's 3LO token
        import importlib
        hop5_mod = importlib.import_module("core-cymbal-agent.governance.hop5_data_rls_and_otel")
        models_mod = importlib.import_module("core-cymbal-agent.models")
        vault = hop5_mod.DataPlaneRLSAndOTel()
        with self.assertRaises(ValueError):
            vault.grant_inline_3lo_consent("finvault", "mcp://jira.finvault.example.com", "tok_shared_bad", user_principal="")
        vault.grant_inline_3lo_consent(
            "finvault", "mcp://jira.finvault.example.com", "tok_priya_only", user_principal="priya@finvault.example.com"
        )
        coworker_ctx = models_mod.CryptographicContext(
            tenant_id="finvault",
            user_principal="alex@finvault.example.com",
            tier=models_mod.TenantTier.ENTERPRISE,
            idp=models_mod.IdentityProvider.GOOGLE_WORKSPACE_OIDC,
            obo_access_token_hash="hash-alex",
            dpop_jkt_thumbprint="jkt-alex",
            session_id="sess-alex-1",
            active_topology=models_mod.IsolationTopology.PATTERN_A_POOLED,
        )
        payload_borrow, audit_borrow = vault.invoke_mcp_connector(coworker_ctx, "mcp://jira.finvault.example.com")
        self.assertEqual(audit_borrow.status_code, 401, "3LO Vault allowed same-tenant coworker to borrow Priya's personal OAuth token!")
        self.assertEqual(audit_borrow.decision, "CHALLENGE_3LO_OAUTH")
        self.assertEqual(payload_borrow.get("status"), "OAUTH_CONSENT_REQUIRED")

        # 6. Blogs, examples, v7 topology SVGs, and master 12-slide PPTX decks: A2A v0.3 agent-card.json + zero retired/inaccurate claims
        for blog_name in ("pattern-a-pooled.md", "pattern-b-sovereign-silo.md", "pattern-c-hybrid-psc.md", "decision-guide-agentic-triad.md"):
            btxt = (ROOT_DIR / "blogs" / blog_name).read_text(encoding="utf-8")
            for bad in (
                "/.well-known/agent.json",
                "Managed Agent Gateway",
                "ai.google.dev/gemini-api/docs/caching",
                "Identity Platform + WIF",
                "cloud-ai-fde/ge-blogs.git",
                "project=cymbal-ge-hub-2026",
            ):
                self.assertNotIn(bad, btxt, f"blogs/{blog_name} regressed with inaccurate/private string {bad!r}")

        a2a_app = (ROOT_DIR / "examples/decision-guide-agentic-triad/app/main.py").read_text(encoding="utf-8")
        self.assertIn("/.well-known/agent-card.json", a2a_app)
        self.assertNotIn("/.well-known/agent.json", a2a_app)
        self.assertIn("/v1/a2a/extended-card", a2a_app)
        self.assertIn("verify_oauth2_token", a2a_app)

        # 7. Part 3 & Part 4 technical accuracy ratchets (3-Axis Decision Model, A2A spec, Agent Registry SkillRevision, PSC URIs, CMEK consistency)
        p3_md = (ROOT_DIR / "blogs/pattern-c-hybrid-psc.md").read_text(encoding="utf-8")
        for bad_p3 in (
            "blocks uncached reads immediately",
            "routing metadata in Agent Registry",
            "psc://",
            "cymbal-ge-silo-2026",
            "egress_psc_target",
            "/28 consumer",
            "DPoP thumbprint",
            "PC-BA-01",
            "PC-BA-02",
            "textfields",
            "10.240.10.0",
            "10.10.0.50",
            "docs/internal-guides/",
            "Memory Bank in Gemini",
            "gemini-enterprise-agent-platform/scale/sandbox",
            "/memoryBanks/",
            "`GSU`",
            "REPO_URL",
            "org-only",
            "repo draft",
            "companion draft",
        ):
            self.assertNotIn(bad_p3, p3_md, f"blogs/pattern-c-hybrid-psc.md regressed with {bad_p3!r}")
        for req_p3 in (
            "pattern-c-tenant-journey-v7.svg",
            "Gemini platform Sessions",
            "Gemini platform Memory Bank",
            "PSC for Google APIs",
            "vpc-sc",
            "--nat-ips-per-endpoint=2",
            'headerName: "X-Client-Cert-SPIFFE"',
            'headerValue: "{client_cert_spiffe_id}"',
            "REJECT_INVALID",
            "reasoningEngines/1234567890",
            "epoch N + 2",
            "12 usable IPs; 4 are reserved",
            "expected_spoke_tenant",
            "app.current_tenant_id",
            "app.current_user_id",
            "GenerateMemories",
            "ListMemories",
            "CreateMemory",
            "PC-LIVE-01",
            "PC-LIVE-02",
            "PC-LIVE-03",
        ):
            self.assertIn(req_p3, p3_md, f"blogs/pattern-c-hybrid-psc.md missing required fix {req_p3!r}")
        p3_sql = (ROOT_DIR / "pattern-c-hybrid-psc/solution-implementation/hybrid_spoke_rbac_rls.sql").read_text(encoding="utf-8")
        self.assertIn("user_id VARCHAR(128) NOT NULL", p3_sql)
        self.assertIn("app.current_user_id", p3_sql)
        self.assertIn("app.current_tenant_id", p3_sql)
        # Prevent nested **bold** inside *italic* captions (gdocs import-md emits literal asterisks)
        self.assertIsNone(
            re.search(r"^\*[^*\n][^\n]*\*\*[^\n]*\*$", p3_md, flags=re.M),
            "blogs/pattern-c-hybrid-psc.md contains nested **bold** inside an *italic* caption line",
        )

        p4_md = (ROOT_DIR / "blogs/decision-guide-agentic-triad.md").read_text(encoding="utf-8")
        for bad_p4 in (
            "entitlement_policy",
            "execution_boundary: agent-sandbox-gvisor",
            "Question 1 (Full Silo",
            "Question 2 (Data & Network",
            '"allowed_tenants"',
            "CloudRunOIDC",
        ):
            self.assertNotIn(bad_p4, p4_md, f"blogs/decision-guide-agentic-triad.md regressed with {bad_p4!r}")
        self.assertIn("securitySchemes", p4_md)
        self.assertIn("extendedAgentCard", p4_md)
        self.assertIn("SkillRevision", p4_md)

        for svg_name in (
            "pattern-a-pooled-v7-topology.svg",
            "pattern-b-sovereign-silo-v7-topology.svg",
            "pattern-c1-layer-hybrid-v7-topology.svg",
            "pattern-c2-tier-hybrid-v7-topology.svg",
            "decision-guide-a2a-v7-topology.svg",
            "decision-guide-quick-ref-matrix-v7-topology.svg",
        ):
            stxt = (ROOT_DIR / "diagrams" / svg_name).read_text(encoding="utf-8")
            for bad in ("ADK 2.0", "CAB (ABAC)", "ABAC/CAB", "BQ lookup RAP", "/.well-known/agent.json", "skill.yaml", "Question 1", "Q1 = NO"):
                self.assertNotIn(bad, stxt, f"diagrams/{svg_name} regressed with {bad!r}")

        for deck_name in (
            "pattern-a-pooled-11slide-master-deck.pptx",
            "pattern-b-sovereign-silo-13slide-master-deck.pptx",
            "pattern-c-hybrid-psc-14slide-master-deck.pptx",
            "decision-guide-agentic-triad-15slide-master-deck.pptx",
        ):
            with zipfile.ZipFile(ROOT_DIR / "slides" / deck_name) as zf:
                joined_slides = "\n".join(
                    zf.read(n).decode("utf-8", errors="ignore")
                    for n in zf.namelist()
                    if re.match(r"^ppt/slides/slide\d+\.xml$", n)
                )
                for bad in (
                    "ADK 2.0",
                    "CAB (ABAC)",
                    "ABAC/CAB",
                    "BQ lookup RAP",
                    "/.well-known/agent.json",
                    "STEP 1 · ~0.5s",
                    "blocks all new DEK unwraps instantly",
                    "<= 10 min native KEK poll",
                    "entitlement_policy",
                    "skill.yaml",
                    "psc://",
                    "egress_psc_target",
                    "q_silo",
                ):
                    self.assertNotIn(bad, joined_slides, f"slides/{deck_name} regressed with {bad!r}")


        # 8. Bucket 1+2+3 purge ratchet: zero internal sandbox project IDs or internal Google Docs/Slides links in customer-facing blogs, zero legacy filenames/dead scripts
        for blog_name in (
            "pattern-a-pooled.md",
            "pattern-b-sovereign-silo.md",
            "pattern-c-hybrid-psc.md",
            "decision-guide-agentic-triad.md",
            "saas-10-visual-verification-and-redteam-atlas.md",
        ):
            btxt = (ROOT_DIR / "blogs" / blog_name).read_text(encoding="utf-8")
            for bad_ext in (
                "cymbal-ge-hub-2026",
                "cymbal-ge-silo-2026",
                "ramp-portal-dev",
                "docs.google.com/presentation/d/",
                "docs.google.com/document/d/",
                "finvault_agent_alpha.py",
            ):
                self.assertNotIn(bad_ext, btxt, f"blogs/{blog_name} leaked internal/legacy string {bad_ext!r}")
        for purged_rel in (
            "scripts/lib/ws1_to_ws5_specs.mjs",
            "core-cymbal-agent/agents/finvault_agent_alpha.py",
            "scripts/build_all_workstream_diagrams.mjs",
            "scripts/build_diagram_e2e_flows.mjs",
            "scripts/run_all_repeatable_e2e_verifications.py",
            "scripts/run_multi_model_llm_judge_blogs.py",
        ):
            self.assertFalse((ROOT_DIR / purged_rel).exists(), f"Purged legacy file returned: {purged_rel}")


if __name__ == "__main__":
    unittest.main()
