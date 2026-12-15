#!/usr/bin/env python3
"""Unit & fail-closed negative-control tests for scripts/verify_gfd_submission_pack.py."""
from __future__ import annotations

import json
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import verify_gfd_submission_pack as verifier  # noqa: E402


def _make_contrast_png(path: Path, size: tuple[int, int], bg=(255, 255, 255), fg=(15, 23, 42)) -> None:
    """Pure-stdlib valid PNG writer (zero third-party dependencies)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    w, h = size
    bg_px = bytes(bg)
    fg_px = bytes(fg)
    bg_row = b"\x00" + bg_px * w
    # Middle horizontal band with alternating fg/bg pattern so compressed PNG > 4 KB
    band_row = b"\x00" + (bg_px * (w // 10)) + (fg_px * (w - 2 * (w // 10))) + (bg_px * (w // 10))
    rows = []
    for y in range(h):
        if h // 4 <= y < h // 2:
            rows.append(band_row)
        else:
            rows.append(bg_row)
    raw = b"".join(rows)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    # Add uncompressed comment padding chunk if compressed bytes < 4096 so fixture passes size check
    idat_bytes = zlib.compress(raw, level=1)
    pad = b"X" * max(0, 4200 - len(idat_bytes))
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"tEXt", b"Comment\x00" + pad) + chunk(b"IDAT", idat_bytes) + chunk(b"IEND", b"")
    path.write_bytes(png)


def _build_valid_fixture(root: Path, slug: str = "sample-pack") -> Path:
    pack = root / slug
    assets = pack / "assets"
    _make_contrast_png(assets / "hero-banner-1600x900.png", (1600, 900))
    _make_contrast_png(assets / "social-card-1200x630.png", (1200, 630))
    _make_contrast_png(assets / "arch-diagram-1600x900.png", (1600, 900))

    filler_para = (
        "When multiple customer organizations share one Agent Runtime on Google Cloud, "
        "prompt instructions alone cannot isolate tenant records inside shared memory or database pools. "
        "Instead, your platform enforces identity verification at ingress, scopes every database transaction "
        "with row-level policies, and applies per-tenant rate quotas in Memorystore for Redis so one noisy "
        "workload stays contained without impacting peer tenants across the same shared pool."
    )
    body_blocks = [
        "# Build pooled multi-tenant AI agents on Google Cloud",
        "",
        "*Part 1 of 4 in the Multi-Tenant AI Agents on Google Cloud series.*",
        "",
        "![Architecture hero showing pooled multi-tenant AI agent isolation layers on Google Cloud](assets/hero-banner-1600x900.png)",
        "",
        "Standard multi-tenant web containers rely on shared process heaps and application-layer SQL filters. "
        "When you run stateful AI agents that invoke tools, store session checkpoints, and execute code, "
        "a single omitted filter or shared temporary directory can expose neighboring tenant context.",
        "",
        "In this guide, we show how to isolate competing tenants inside one shared Google Cloud project "
        "using Cloud Run, AlloyDB row-level security, and Agent Development Kit (ADK). You can run the "
        "companion sample from the [Google Cloud generative AI repository](https://github.com/GoogleCloudPlatform/generative-ai).",
        "",
        "## Why shared web pools break for stateful agents",
        "",
        filler_para,
        "",
        filler_para,
        "",
        "- Shared container concurrency lets one out-of-memory event crash peer requests.",
        "- Pooled database sessions retain tenant variables unless cleared per transaction.",
        "- Unbounded tool loops exhaust shared quotas without per-tenant bulkheads.",
        "",
        "![Pooled multi-tenant architecture diagram with ingress, runtime sandboxes, and egress controls](assets/arch-diagram-1600x900.png)",
        "",
        "## Enforce identity and database isolation outside the model",
        "",
        filler_para,
        "",
        filler_para,
        "",
        "```sql",
        "-- Copyright 2026 Google LLC",
        "-- SPDX-License-Identifier: Apache-2.0",
        "BEGIN;",
        "SELECT set_config('app.current_tenant_id', 'finvault', true);",
        "SELECT entity_id, summary FROM incidents ORDER BY entity_id;",
        "COMMIT;",
        "```",
        "",
        filler_para,
        "",
        filler_para,
        "",
        "## Validate isolation and know when to graduate",
        "",
        filler_para,
        "",
        filler_para,
        "",
        filler_para,
        "",
        filler_para,
        "",
        filler_para,
        "",
        filler_para,
        "",
        filler_para,
        "",
        filler_para,
        "",
        "## Get started",
        "",
        "Clone the [Google Cloud generative AI sample](https://github.com/GoogleCloudPlatform/generative-ai) and run the verification script against your development project. "
        "In Part 2 of 4, we cover dedicated sovereign silos with customer-managed encryption keys.",
    ]
    draft_txt = "\n".join(body_blocks) + "\n"
    (pack / "blog-draft.md").write_text(draft_txt, encoding="utf-8")

    manifest = {
        "slug": slug,
        "partNumber": 1,
        "totalParts": 4,
        "title": "Build pooled multi-tenant AI agents on Google Cloud",
        "metaDescription": "Learn how to isolate multi-tenant AI agents in a shared Google Cloud pool using Cloud Run, AlloyDB row-level security, and Agent Development Kit.",
        "authors": ["Nitin Aggarwal"],
        "productStack": ["Cloud", "AI"],
        "developerFocus": "Solve",
        "contentType": "How-To",
        "assets": [
            {"path": "assets/hero-banner-1600x900.png", "role": "hero"},
            {"path": "assets/social-card-1200x630.png", "role": "social"},
            {"path": "assets/arch-diagram-1600x900.png", "role": "inline"},
        ],
    }
    (pack / "submission_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    tpl = f"""# Google for Developers Blog Submission

## Section 1: Approvals

- Engineering / PM: Pending LGTM
- Marketing: Pending LGTM
- Legal: Pending go/whichlawyer or go/cloudlegalbypass
- PR: Pending go/dev-pr-review

## Section 2: Metadata and Assets

- Title: {manifest['title']}
- Authors: Nitin Aggarwal
- Product Stack: Cloud, AI
- Developer Focus: Solve
- Content Type: How-To
- Word Count: 1150
- Meta Description: {manifest['metaDescription']}
- Drive Assets Folder: https://drive.google.com/drive/folders/placeholder (share with googlefordevelopers-all@google.com and gds-dml@google.com)

## Section 3: Blog Post Body

{draft_txt}

## Section 4: Social Copy

### LinkedIn

Building multi-tenant AI agents on Google Cloud? Learn how to isolate tenant context outside the model using Cloud Run, AlloyDB row-level security, and Agent Development Kit (ADK). Read Part 1 of 4: https://developers.googleblog.com/en/pooled-multi-tenant-ai-agents/ #GoogleCloud #AIAgents #MultiTenant

### X (Twitter)

Isolate multi-tenant AI agents outside the LLM on Google Cloud with Cloud Run, AlloyDB RLS, and ADK. Part 1 of 4: https://developers.googleblog.com/en/pooled-multi-tenant-ai-agents/ #GoogleCloud #AIAgents #MultiTenant
"""
    (pack / "gfd-template-submission.md").write_text(tpl, encoding="utf-8")
    return pack


class TestGfdSubmissionVerifier(unittest.TestCase):
    def test_01_valid_fixture_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            pack = _build_valid_fixture(Path(td))
            ok, rep = verifier.verify_pack(pack)
            self.assertTrue(ok, f"Expected valid fixture to pass, got errors: {rep['errors']}")

    def test_02_rejects_unknown_cli_flags(self) -> None:
        res = subprocess.run(
            [sys.executable, "-B", str(REPO_ROOT / "scripts/verify_gfd_submission_pack.py"), "--bogus-flag"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 2)

    def test_03_fails_closed_on_wagtail_table_and_nested_list(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            pack = _build_valid_fixture(Path(td))
            draft = pack / "blog-draft.md"
            txt = draft.read_text(encoding="utf-8") + "\n| Col A | Col B |\n|---|---|\n| 1 | 2 |\n\n- Top\n  - Nested sub-bullet\n"
            draft.write_text(txt, encoding="utf-8")
            ok, rep = verifier.verify_pack(pack)
            self.assertFalse(ok)
            joined = "\n".join(rep["errors"])
            self.assertIn("Markdown tables", joined)
            self.assertIn("nested sub-lists", joined)

    def test_04_fails_closed_on_brand_legal_oss_and_ai_slop(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            pack = _build_valid_fixture(Path(td))
            draft = pack / "blog-draft.md"
            bad = (
                draft.read_text(encoding="utf-8")
                + "\nLet's delve into how GCP and GCS make open source AI 100% seamless and HIPAA compliant using Vertex AI Agent Engine — the result? Guaranteed safety.\n"
            )
            draft.write_text(bad, encoding="utf-8")
            ok, rep = verifier.verify_pack(pack)
            self.assertFalse(ok)
            joined = "\n".join(rep["errors"])
            for token in ["brand_gcp_acronym", "brand_gcs_acronym", "oss_ai_policy", "legal_superlative", "legal_absolute_percent", "legal_unqualified_compliance", "ai_trope_lexicon", "prose_em_dash"]:
                self.assertIn(token, joined, f"Expected failure rule {token} in {joined}")

    def test_05_fails_closed_on_missing_spdx_header(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            pack = _build_valid_fixture(Path(td))
            draft = pack / "blog-draft.md"
            draft.write_text(draft.read_text(encoding="utf-8").replace("SPDX-License-Identifier: Apache-2.0", "MIT"), encoding="utf-8")
            ok, rep = verifier.verify_pack(pack)
            self.assertFalse(ok)
            self.assertTrue(any("SPDX-License-Identifier: Apache-2.0" in e for e in rep["errors"]))

    def test_06_fails_closed_on_wrong_hero_or_social_dimensions(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            pack = _build_valid_fixture(Path(td))
            _make_contrast_png(pack / "assets/hero-banner-1600x900.png", (1280, 720))
            _make_contrast_png(pack / "assets/social-card-1200x630.png", (800, 600))
            ok, rep = verifier.verify_pack(pack)
            self.assertFalse(ok)
            joined = "\n".join(rep["errors"])
            self.assertIn("expected exact 1600x900", joined)
            self.assertIn("expected exact 1200x630", joined)

    def test_07_fails_closed_on_low_contrast_hero(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            pack = _build_valid_fixture(Path(td))
            _make_contrast_png(pack / "assets/hero-banner-1600x900.png", (1600, 900), bg=(235, 235, 235), fg=(200, 200, 200))
            ok, rep = verifier.verify_pack(pack)
            self.assertFalse(ok)
            self.assertTrue(any("4.5:1" in e for e in rep["errors"]))


if __name__ == "__main__":
    unittest.main()
