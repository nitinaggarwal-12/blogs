#!/usr/bin/env python3
"""Fail-closed verifier for Google for Developers Blog (developers.googleblog.com) submission packs.

Enforces Wagtail CMS structural rules, Google Cloud North Star Legal & Brand policies,
Open Source / Snippet licensing (SPDX-License-Identifier: Apache-2.0), WCAG accessibility
(alt text <=125 chars, >=4.5:1 hero contrast, captioned MP4 <32 MB), anti-AI-slop rules,
and 4-section go/devblog-template completeness.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SUBMISSION_ROOT = REPO_ROOT / "gfd-submission"

CODE_FENCE_RE = re.compile(r"```([a-zA-Z0-9_+-]*)\n(.*?)```", re.DOTALL)
IMAGE_MD_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
LINK_MD_RE = re.compile(r"(?<!!)\[([^\]]+)\]\(([^)]+)\)")

# Banned brand / retired / internal / OSS-AI terms in public blog body prose
PROSE_REDLINES: list[tuple[str, re.Pattern[str], str]] = [
    ("brand_gcp_acronym", re.compile(r"\bGCP\b"), "Write 'Google Cloud' instead of 'GCP'."),
    ("brand_gcp_legacy_name", re.compile(r"\bGoogle Cloud Platform\b", re.I), "Write 'Google Cloud' instead of 'Google Cloud Platform'."),
    ("brand_gcs_acronym", re.compile(r"\bGCS\b"), "Write 'Cloud Storage' instead of 'GCS'."),
    ("brand_retired_agent_engine", re.compile(r"\bVertex AI Agent Engine\b", re.I), "Retired product name; use Agent Runtime / Agent Development Kit (ADK)."),
    ("brand_retired_duet_ai", re.compile(r"\bDuet AI\b", re.I), "Retired product name; use Gemini."),
    ("brand_retired_vertex_search", re.compile(r"\bVertex AI Search\b", re.I), "Retired product name; use Agent Search or Vertex AI RAG Engine."),
    ("brand_internal_geap", re.compile(r"\bGEAP\b"), "Internal/legacy acronym GEAP is banned in public posts."),
    ("oss_ai_policy", re.compile(r"\bopen[- ]source\s+(?:AI|models?|LLMs?|weights)\b", re.I), "Per go/oss-ai-policy, write 'open models' (not 'open source AI/models')."),
    ("launch_stage_deprecated", re.compile(r"\b(?:Private|Public)?\s*(?:Alpha|Beta)\b"), "Use Private Preview, Public Preview, or GA instead of Alpha/Beta."),
    ("confidential_private_repo", re.compile(r"cloud-ai-fde/ge-blogs", re.I), "Private internal repo URL leaked into public draft."),
    ("confidential_personal_github", re.compile(r"nitinaggarwal-12|\bnitinagga\b", re.I), "Personal handle/LDAP leaked into public draft."),
    ("confidential_demo_project", re.compile(r"cymbal-ge-hub-2026|bbar-138hf0", re.I), "Internal demo project ID leaked into public draft."),
    ("confidential_corp_domain", re.compile(r"corp\.google\.com|googleplex\.com|@google\.com", re.I), "Internal Google domain or email leaked into public draft."),
    ("confidential_internal_shortlink", re.compile(r"(?:^|[\s(\[])(?:go|b|cl|t)/[a-zA-Z0-9_-]+"), "Internal shortlink (go/, b/, cl/) leaked into public draft."),
    ("confidential_drive_edit_url", re.compile(r"docs\.google\.com/(?:document|presentation|spreadsheets)/d/|drive\.google\.com/drive/folders/", re.I), "Internal Google Docs/Drive URL leaked into public blog body."),
    ("legacy_workstream_label", re.compile(r"\b(?:WS[1-5]|Workstream\s+[1-5])\b", re.I), "Legacy internal WS/Workstream nomenclature leaked into public draft."),
    ("legal_superlative", re.compile(r"\b(?:guaranteed|guarantee(?:s|d)?|seamless(?:ly)?|effortless(?:ly)?|frictionless(?:ly)?|best-in-class|impenetrable|unbreakable|coming soon)\b", re.I), "Legal North Star prohibits guarantee/superlative claims."),
    ("legal_absolute_percent", re.compile(r"\b100%(?!\w)"), "Legal North Star prohibits '100%' absolute claims in public prose."),
    ("legal_unqualified_compliance", re.compile(r"\b(?:HIPAA|GDPR|SOC\s*2|PCI[- ]DSS|DORA)\s+compliant\b", re.I), "Use shared-responsibility phrasing ('supports ... compliance') instead of '<reg> compliant'."),
    ("legal_unqualified_secure_safe", re.compile(r"\b(?:is|are|makes?\s+it|keeps?\s+(?:it|tenants?))\s+(?:completely\s+|fully\s+)?(?:secure|safe)\b", re.I), "Use 'helps protect' or 'more secure' instead of unqualified 'is secure/safe'."),
    ("legal_determination", re.compile(r"\b(?:data\s+breach|breach(?:es)?|regulatory\s+violation|legal\s+violation|illegal)\b", re.I), "Avoid legal determinations ('breach', 'violation', 'illegal') in public copy."),
    ("legal_pricing_or_discount", re.compile(r"\$\d+|\b(?:up to\s+\d+%\s+off|discount(?:ed|s)?|free\s+tier)\b", re.I), "Avoid pricing, dollar figures, or discount claims in GfD developer posts."),
    ("inclusive_language", re.compile(r"\b(?:whitelist|blacklist|master/slave|sanity\s+check)\b", re.I), "Use inclusive terminology (allowlist/blocklist, primary/replica, quick check)."),
    ("ai_trope_lexicon", re.compile(r"\b(?:delve(?:s|d|ing)?|tapestry|landscape|leverage(?:s|d|ing)?|utilize(?:s|d|ing)?|robust|game[- ]changer|paradigm\s+shift|harness\s+the\s+power)\b", re.I), "Eliminate AI-slop cliché terms."),
    ("ai_trope_setup_reveal", re.compile(r"\bThe result\?|\bIt(?:'s| is) not\b[^.\n]{1,60}(?:—|--|;)\s*it(?:'s| is)\b", re.I), "Eliminate AI setup-and-reveal or negative-parallelism tropes."),
    ("prose_em_dash", re.compile(r"—"), "Avoid prose em-dashes in GfD body; use commas, colons, or separate sentences."),
    ("prose_ampersand", re.compile(r"(?<!\w)&(?!\w|#|[a-z]+;)"), "Spell out 'and' instead of '&' in body prose."),
    ("a11y_click_here", re.compile(r"\bclick\s+here\b", re.I), "Use descriptive link text instead of 'click here'."),
    ("a11y_sensory_cue", re.compile(r"\bclick\s+the\s+(?:green|red|blue|yellow)\s+button\b", re.I), "Avoid color-only UI cues."),
]

EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FAFF\U00002702-\U000027B0\U00002600-\U000026FF]",
    flags=re.UNICODE,
)


def strip_code_fences(md: str) -> str:
    return CODE_FENCE_RE.sub("\n", md)


def strip_inline_code_and_urls(text: str) -> str:
    # Remove inline backtick code spans and markdown URLs so code identifiers / query strings aren't falsely flagged
    t = re.sub(r"`[^`\n]+`", " ", text)
    t = re.sub(r"https?://[^\s)>]+", " ", t)
    return t


def count_words(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'._/-]*", text))


def rel_luminance(rgb: tuple[int, int, int]) -> float:
    def ch(c: int) -> float:
        v = c / 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    return 0.2126 * ch(rgb[0]) + 0.7152 * ch(rgb[1]) + 0.0722 * ch(rgb[2])


def contrast_ratio(c1: tuple[int, int, int], c2: tuple[int, int, int]) -> float:
    l1 = rel_luminance(c1)
    l2 = rel_luminance(c2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def _read_image_dims_and_rgb_sample(img_path: Path) -> tuple[int, int, list[tuple[int, int, int]]]:
    """Pure stdlib + ffmpeg image dimension & 160x90 RGB pixel sampler (works for PNG & JPG without Pillow)."""
    w = h = 0
    raw_head = img_path.read_bytes()[:32]
    if raw_head[:8] == b"\x89PNG\r\n\x1a\n" and len(raw_head) >= 24:
        w, h = struct.unpack(">II", raw_head[16:24])
    if w == 0 or h == 0:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height",
                "-of",
                "csv=p=0:s=x",
                str(img_path),
            ],
            text=True,
            timeout=15,
        ).strip()
        parts = out.split("x")
        if len(parts) == 2:
            w, h = int(parts[0]), int(parts[1])
    raw_rgb = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(img_path),
            "-vf",
            "scale=160:90:flags=area",
            "-frames:v",
            "1",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ],
        timeout=15,
    )
    pixels = [(raw_rgb[i], raw_rgb[i + 1], raw_rgb[i + 2]) for i in range(0, len(raw_rgb) - 2, 3)]
    return w, h, pixels


def check_image_file(
    img_path: Path,
    *,
    exact_size: tuple[int, int] | None = None,
    min_width: int = 1000,
    check_contrast: bool = False,
) -> list[str]:
    errs: list[str] = []
    if not img_path.is_file():
        return [f"Missing required image asset: {img_path}"]
    if img_path.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
        return [f"Wagtail requires PNG/JPG (got {img_path.suffix}): {img_path.name}"]
    if img_path.stat().st_size < 4096:
        errs.append(f"Image asset appears corrupt or empty (<4 KB): {img_path.name}")
    try:
        w, h, pixels = _read_image_dims_and_rgb_sample(img_path)
    except Exception as exc:
        return errs + [f"{img_path.name}: failed to decode image dimensions/pixels: {exc}"]
    if exact_size is not None and (w, h) != exact_size:
        errs.append(f"{img_path.name}: expected exact {exact_size[0]}x{exact_size[1]}, got {w}x{h}")
    elif exact_size is None and w < min_width:
        errs.append(f"{img_path.name}: width {w}px < {min_width}px Wagtail minimum")
    if pixels:
        lums = sorted(rel_luminance(p) for p in pixels)
        if lums[-1] - lums[0] < 0.05:
            errs.append(f"{img_path.name}: image appears blank/flat (luminance delta < 0.05)")
        if check_contrast:
            lo_lum = lums[int(len(lums) * 0.02)]
            hi_lum = lums[int(len(lums) * 0.98)]
            ratio = (hi_lum + 0.05) / (lo_lum + 0.05)
            if ratio < 4.5:
                errs.append(f"{img_path.name}: foreground/background contrast ratio {ratio:.2f}:1 < 4.5:1 WCAG AA minimum")
    return errs


def check_video_file(mp4_path: Path) -> list[str]:
    errs: list[str] = []
    if not mp4_path.is_file():
        return [f"Missing video asset: {mp4_path}"]
    size = mp4_path.stat().st_size
    max_bytes = 32 * 1024 * 1024
    if size <= 0 or size >= max_bytes:
        errs.append(f"{mp4_path.name}: size {size} bytes must be >0 and <32 MB ({max_bytes} bytes)")
    srt_path = mp4_path.with_suffix(".srt")
    if not srt_path.is_file() or srt_path.stat().st_size < 20:
        errs.append(f"{mp4_path.name}: missing or empty companion .srt captions file ({srt_path.name})")
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration,size:format_tags=comment,artist:stream=codec_type,codec_name,width,height",
                "-of",
                "json",
                str(mp4_path),
            ],
            text=True,
            timeout=15,
        )
        probe = json.loads(out)
        v_streams = [s for s in probe.get("streams", []) if s.get("codec_type") == "video"]
        if not v_streams:
            errs.append(f"{mp4_path.name}: no video stream found via ffprobe")
        else:
            vw = int(v_streams[0].get("width", 0) or 0)
            vh = int(v_streams[0].get("height", 0) or 0)
            if vw < 1280 or vh < 720:
                errs.append(f"{mp4_path.name}: video resolution {vw}x{vh} < 1280x720")
        dur = float(probe.get("format", {}).get("duration", 0) or 0)
        if dur < 10.0 or dur > 90.0:
            errs.append(f"{mp4_path.name}: duration {dur:.1f}s outside crisp GfD demo range (10s..90s)")
        tags_blob = json.dumps(probe.get("format", {}).get("tags", {})).lower()
        if any(tok in tags_blob for tok in ("digital twin", "omni_1p2", "talking head", "avatar")):
            errs.append(f"{mp4_path.name}: AI talking-head/Digital Twin video is prohibited on GfD blog (use crisp UI/terminal demo)")
    except Exception as exc:
        errs.append(f"{mp4_path.name}: ffprobe verification failed: {exc}")
    return errs


def verify_blog_draft(pack_dir: Path, manifest: dict[str, Any]) -> tuple[list[str], list[str], dict[str, Any]]:
    errors: list[str] = []
    warnings: list[str] = []
    draft_path = pack_dir / "blog-draft.md"
    if not draft_path.is_file():
        return [f"Missing required file: {draft_path}"], [], {}

    raw = draft_path.read_text(encoding="utf-8")
    no_code = strip_code_fences(raw)
    prose_only = strip_inline_code_and_urls(no_code)

    total_words = count_words(raw)
    body_words = count_words(no_code)

    if total_words < 1000:
        errors.append(f"Word count too low: {total_words} words (minimum 1,000 for technical How-To / Deep Dive).")
    elif total_words > 2000:
        errors.append(f"Word count exceeds GfD hard cap: {total_words} words (max 2,000).")
    elif total_words > 1550:
        warnings.append(f"Word count {total_words} is above 1,500 ideal sweet spot (still under 2,000 hard cap).")

    # Series framing check (Part N of M or explicit seriesLabel within first 250 words)
    part_num = manifest.get("partNumber")
    total_parts = manifest.get("totalParts", 4)
    lead_250 = " ".join(no_code.split()[:250])
    expected_series = str(manifest.get("seriesLabel") or f"Part {part_num} of {total_parts}")
    if expected_series.lower() not in lead_250.lower():
        errors.append(f"Missing series framing '{expected_series}' within the first 250 words.")

    # Problem-first opening check
    non_empty_paras = [p.strip() for p in re.split(r"\n\s*\n", no_code) if p.strip() and not p.strip().startswith("#") and not p.strip().startswith("![")]
    first_two = " ".join(non_empty_paras[:2])
    if re.search(r"\b(?:Today we(?:'re| are) announcing|In this blog post,?\s+we will)\b", first_two, re.I):
        errors.append("Opening must be problem-first (do not open with 'Today we're announcing' or 'In this blog post, we will').")

    # H2 structure check
    h2s = re.findall(r"^##\s+.+$", no_code, flags=re.M)
    if len(h2s) < 3:
        errors.append(f"Expected >= 3 H2 subheadings for scannability, found {len(h2s)}.")

    # Wagtail structural hard bans (outside code blocks)
    lines = no_code.splitlines()
    for idx, ln in enumerate(lines, 1):
        # 1. Markdown tables
        if re.match(r"^\s*\|.+\|\s*$", ln) and idx < len(lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[idx]):
            errors.append(f"Wagtail hard ban (line {idx}): Markdown tables are not supported natively; use flat lists or high-contrast PNGs.")
        # 2. Nested sub-lists
        if re.match(r"^(?: {2,}|\t+)(?:[-*+]|\d+\.)\s+", ln):
            errors.append(f"Wagtail hard ban (line {idx}): nested sub-lists are flattened by Wagtail; use flat lists only: {ln.strip()[:80]}")
        # 3. HTML tables / side-by-side / custom styles
        if re.search(r"<table\b|display:\s*(?:flex|grid)|font-family:|background-color:|float:\s*(?:left|right)", ln, re.I):
            errors.append(f"Wagtail hard ban (line {idx}): unsupported HTML table or custom inline layout/style: {ln.strip()[:80]}")
        # 4. Emoji in headings or bullet starts
        if re.match(r"^(?:#{1,6}\s+|[-*+]\s+|\d+\.\s+)", ln) and EMOJI_RE.search(ln):
            errors.append(f"Accessibility rule (line {idx}): no emojis in headings or bullet points.")

    emoji_count = len(EMOJI_RE.findall(no_code))
    if emoji_count > 2:
        errors.append(f"Accessibility rule: found {emoji_count} emojis in body (max 2).")

    prose_no_imgs = IMAGE_MD_RE.sub(" ", prose_only)
    excl_count = prose_no_imgs.count("!")
    if excl_count > 1:
        errors.append(f"Editorial voice rule: found {excl_count} exclamation marks in body prose (max 1).")

    # Code blocks: language tag, <100 lines, SPDX Apache-2.0 header
    code_blocks = list(CODE_FENCE_RE.finditer(raw))
    if not code_blocks:
        errors.append("Expected at least 1 runnable inline code snippet in blog-draft.md.")
    for c_idx, m in enumerate(code_blocks, 1):
        lang = m.group(1).strip()
        body = m.group(2)
        c_lines = [x for x in body.splitlines()]
        if not lang:
            errors.append(f"Code block #{c_idx}: missing language tag (e.g. ```python, ```sql, ```bash).")
        if len(c_lines) >= 100:
            errors.append(f"Code block #{c_idx}: {len(c_lines)} lines (>=100 lines requires GitHub repo/PR instead of inline snippet).")
        if "Copyright 2026 Google LLC" not in body or "SPDX-License-Identifier: Apache-2.0" not in body:
            errors.append(f"Code block #{c_idx}: missing mandatory 'Copyright 2026 Google LLC' and 'SPDX-License-Identifier: Apache-2.0' header per go/patching#snippets.")
        # Check for internal private paths or project IDs inside code blocks too
        for bad_re, desc in [
            (re.compile(r"cloud-ai-fde/ge-blogs|nitinaggarwal-12|cymbal-ge-hub-2026|bbar-138hf0|\bnitinagga\b", re.I), "internal project/repo/handle"),
            (re.compile(r"@google\.com|corp\.google\.com", re.I), "internal Google email/domain"),
        ]:
            if bad_re.search(body):
                errors.append(f"Code block #{c_idx}: contains banned {desc}.")

    # Images & Alt text checks
    imgs = list(IMAGE_MD_RE.finditer(no_code))
    if len(imgs) < 2:
        errors.append(f"Expected >= 2 inline images (hero + diagrams/proofs), found {len(imgs)}.")
    for im in imgs:
        alt = im.group(1).strip()
        src = im.group(2).strip()
        if src.lower().endswith(".gif"):
            errors.append(f"Wagtail hard ban: GIF image prohibited ({src}); convert to MP4 <32 MB.")
        if src.lower().endswith(".svg"):
            errors.append(f"Wagtail hard ban: raw SVG image prohibited ({src}); render high-res PNG >=1000px wide.")
        if not alt:
            errors.append(f"Accessibility hard gate: empty alt text on image {src}.")
        elif len(alt) > 125:
            errors.append(f"Accessibility hard gate: alt text on {src} is {len(alt)} chars (max 125).")
        elif re.search(r"\.(?:png|jpe?g|svg|gif)\b", alt, re.I):
            errors.append(f"Accessibility hard gate: alt text on {src} looks like a filename: '{alt}'.")
        # Resolve local asset
        if not src.startswith(("http://", "https://")):
            img_abs = (pack_dir / src).resolve()
            if not str(img_abs).startswith(str(pack_dir.resolve())):
                errors.append(f"Image path escapes submission pack: {src}")
            else:
                is_hero = img_abs.name == "hero-banner-1600x900.png"
                errors.extend(
                    check_image_file(
                        img_abs,
                        exact_size=(1600, 900) if is_hero else None,
                        min_width=1000,
                        check_contrast=is_hero,
                    )
                )

    # Check raw prose + URLs for confidential/redline hits
    for rule_id, pat, msg in PROSE_REDLINES:
        target_text = no_code if rule_id.startswith("confidential_") else prose_only
        m = pat.search(target_text)
        if m:
            snippet = target_text[max(0, m.start() - 25): min(len(target_text), m.end() + 25)].replace("\n", " ")
            errors.append(f"[{rule_id}] {msg} Match: '{m.group(0)}' in '...{snippet}...'")

    # Verify links have descriptive text (not raw URLs or "here")
    for lm in LINK_MD_RE.finditer(no_code):
        anchor, url = lm.group(1).strip(), lm.group(2).strip()
        if anchor.lower() in {"here", "link", "this", "click here"}:
            errors.append(f"Accessibility: non-descriptive link anchor '[{anchor}]({url})'.")
        if len(url) > 100 and "developers.googleblog.com" not in url and "github.com" in url:
            warnings.append(f"GA4 link_url truncates at 100 chars ({len(url)} chars): {url}")

    metrics = {
        "totalWords": total_words,
        "bodyWordsExCode": body_words,
        "h2Count": len(h2s),
        "codeBlockCount": len(code_blocks),
        "inlineImageCount": len(imgs),
        "emojiCount": emoji_count,
        "exclamationCount": excl_count,
    }
    return errors, warnings, metrics


def verify_template_submission(pack_dir: Path, manifest: dict[str, Any]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    tpl_path = pack_dir / "gfd-template-submission.md"
    if not tpl_path.is_file():
        return [f"Missing required template file: {tpl_path}"], []

    txt = tpl_path.read_text(encoding="utf-8")
    for sec in [
        "## Section 1: Approvals",
        "## Section 2: Metadata and Assets",
        "## Section 3: Blog Post Body",
        "## Section 4: Social Copy",
    ]:
        if sec not in txt:
            errors.append(f"gfd-template-submission.md missing required heading: '{sec}'")

    # Section 1 required review tracks
    s1_m = re.search(r"## Section 1: Approvals(.*?)## Section 2:", txt, re.S)
    if s1_m:
        s1 = s1_m.group(1)
        for req in ["Engineering / PM", "Marketing", "Legal", "PR"]:
            if req.lower() not in s1.lower():
                errors.append(f"Section 1 Approvals missing required sign-off row: {req}")

    # Section 2 Metadata checks
    s2_m = re.search(r"## Section 2: Metadata and Assets(.*?)## Section 3:", txt, re.S)
    if s2_m:
        s2 = s2_m.group(1)
        for grp in ["googlefordevelopers-all@google.com", "gds-dml@google.com"]:
            if grp not in s2:
                errors.append(f"Section 2 Metadata must document required Drive sharing group: {grp}")
        for field in ["Title:", "Authors:", "Product Stack:", "Developer Focus:", "Content Type:", "Meta Description:", "Word Count:", "Drive Assets Folder:"]:
            if field not in s2:
                errors.append(f"Section 2 Metadata missing required field: {field}")

    title = str(manifest.get("title", "")).strip()
    if not title:
        errors.append("manifest.title is empty.")
    elif len(title) > 85:
        errors.append(f"Title length {len(title)} exceeds 85-char limit: '{title}'")
    elif len(title) > 70:
        warnings.append(f"Title length {len(title)} is above 70-char SEO sweet spot (under 85 hard cap).")
    # Check sentence case (do not allow Title Case across >=5 consecutive capitalized content words)
    words_in_title = [w.strip(":,-") for w in title.split() if len(w.strip(":,-")) >= 4 and w[0].isalpha()]
    proper_allow = {"Google", "Cloud", "AlloyDB", "BigQuery", "Firestore", "Spanner", "Gemini", "Pattern", "Part", "Agent", "Agents", "Kubernetes", "Databricks", "Private", "Service", "Connect", "Model", "Armor", "Redis", "Memorystore", "Vault", "CloudOps"}
    non_proper_caps = [w for w in words_in_title[1:] if w[0].isupper() and w not in proper_allow and not w.isupper()]
    if len(non_proper_caps) >= 3:
        errors.append(f"Title appears to use Title Case instead of GfD sentence case (capitalized words: {non_proper_caps}): '{title}'")

    meta_desc = str(manifest.get("metaDescription", "")).strip()
    if not (140 <= len(meta_desc) <= 160):
        errors.append(f"Meta Description must be 140–160 chars (got {len(meta_desc)}): '{meta_desc}'")

    authors = manifest.get("authors", [])
    if not isinstance(authors, list) or not (1 <= len(authors) <= 2):
        errors.append(f"Authors must contain 1–2 entries (max 2 per GfD template; got {authors}).")

    # Section 4 Social Copy: X post <= 280 chars (t.co URLs count as 23 chars) + CamelCase hashtags
    s4_m = re.search(r"## Section 4: Social Copy(.*)\Z", txt, re.S)
    if s4_m:
        s4 = s4_m.group(1)
        x_m = re.search(r"### X \(Twitter\).*?\n(.*?)(?:\n### |\Z)", s4, re.S)
        if not x_m:
            errors.append("Section 4 missing '### X (Twitter)' social copy block.")
        else:
            x_copy = x_m.group(1).strip()
            # Count effective length with 23-char t.co URLs
            x_eff = re.sub(r"https?://\S+", "x" * 23, x_copy)
            if len(x_eff) > 280:
                errors.append(f"X social copy exceeds 280 chars (effective length {len(x_eff)}).")
            tags = re.findall(r"#([A-Za-z0-9_]+)", x_copy)
            if not tags:
                errors.append("X social copy must include CamelCase hashtags (e.g., #GoogleCloud #AIAgents).")
            for t in tags:
                if len(t) > 10 and t.islower():
                    errors.append(f"Accessibility: multi-word hashtag '#{t}' must use CamelCase.")
        if "### LinkedIn" not in s4:
            errors.append("Section 4 missing '### LinkedIn' social copy block.")
        # Also run legal/redline checks on Section 4 social copy!
        s4_prose = strip_inline_code_and_urls(s4)
        for rule_id, pat, msg in PROSE_REDLINES:
            if rule_id in {"prose_ampersand", "prose_em_dash"}:
                continue
            m = pat.search(s4_prose)
            if m:
                errors.append(f"[social:{rule_id}] {msg} Match: '{m.group(0)}'")

    return errors, warnings


def verify_pack(pack_dir: Path) -> tuple[bool, dict[str, Any]]:
    errors: list[str] = []
    warnings: list[str] = []

    manifest_path = pack_dir / "submission_manifest.json"
    if not manifest_path.is_file():
        return False, {"slug": pack_dir.name, "errors": [f"Missing {manifest_path}"], "warnings": [], "metrics": {}}

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    # Required brand assets
    assets_dir = pack_dir / "assets"
    errors.extend(check_image_file(assets_dir / "hero-banner-1600x900.png", exact_size=(1600, 900), check_contrast=True))
    errors.extend(check_image_file(assets_dir / "social-card-1200x630.png", exact_size=(1200, 630), check_contrast=True))

    # Optional MP4 video verification
    for mp4 in sorted(assets_dir.glob("*.mp4")) if assets_dir.is_dir() else []:
        errors.extend(check_video_file(mp4))

    # Verify manifest-listed assets exist
    for asset in manifest.get("assets", []):
        rel = asset.get("path", "")
        if not rel or not (pack_dir / rel).is_file():
            errors.append(f"Manifest asset missing on disk: {rel}")

    # Verify blog-draft.md & gfd-template-submission.md
    d_errs, d_warns, metrics = verify_blog_draft(pack_dir, manifest)
    t_errs, t_warns = verify_template_submission(pack_dir, manifest)
    errors.extend(d_errs)
    errors.extend(t_errs)
    warnings.extend(d_warns)
    warnings.extend(t_warns)

    # Check body sync between blog-draft.md and Section 3 of gfd-template-submission.md
    draft_path = pack_dir / "blog-draft.md"
    tpl_path = pack_dir / "gfd-template-submission.md"
    if draft_path.is_file() and tpl_path.is_file():
        draft_txt = draft_path.read_text(encoding="utf-8").strip()
        tpl_txt = tpl_path.read_text(encoding="utf-8")
        if draft_txt not in tpl_txt:
            errors.append("Section 3 of gfd-template-submission.md is out of sync with blog-draft.md (must embed verbatim).")

    return len(errors) == 0, {
        "slug": pack_dir.name,
        "pass": len(errors) == 0,
        "errorCount": len(errors),
        "warningCount": len(warnings),
        "errors": errors,
        "warnings": warnings,
        "metrics": metrics,
        "googleDocUrl": manifest.get("googleDocUrl", ""),
        "driveFolderUrl": manifest.get("driveFolderUrl", ""),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fail-closed verifier for Google for Developers Blog (Wagtail CMS) submission packs."
    )
    parser.add_argument("--slug", help="Verify a single submission pack under gfd-submission/<slug>.")
    parser.add_argument("--all", action="store_true", help="Verify all submission packs under gfd-submission/.")
    parser.add_argument("--root", type=Path, default=DEFAULT_SUBMISSION_ROOT, help="Override gfd-submission root directory.")
    parser.add_argument("--json", action="store_true", help="Emit JSON summary.")
    args = parser.parse_args(argv)

    if not args.slug and not args.all:
        parser.error("Specify --slug <slug> or --all.")
    if args.slug and args.all:
        parser.error("Specify either --slug or --all, not both.")

    targets: list[Path] = []
    if args.slug:
        target = args.root / args.slug
        if not target.is_dir():
            print(f"ERROR: Submission pack directory not found: {target}", file=sys.stderr)
            return 1
        targets = [target]
    else:
        if not args.root.is_dir():
            print(f"ERROR: Submission root directory not found: {args.root}", file=sys.stderr)
            return 1
        targets = sorted(p for p in args.root.iterdir() if p.is_dir() and not p.name.startswith("."))
        if not targets:
            print(f"ERROR: No submission packs found under {args.root}", file=sys.stderr)
            return 1

    reports = []
    all_ok = True
    for pack_dir in targets:
        ok, rep = verify_pack(pack_dir)
        reports.append(rep)
        if not ok:
            all_ok = False

    if args.json:
        print(json.dumps({"pass": all_ok, "packs": reports}, indent=2))
    else:
        for rep in reports:
            status = "PASS" if rep["pass"] else "FAIL"
            m = rep.get("metrics", {})
            print(
                f"[{status}] gfd-submission/{rep['slug']} "
                f"(words={m.get('totalWords', 0)}, h2={m.get('h2Count', 0)}, "
                f"imgs={m.get('inlineImageCount', 0)}, code={m.get('codeBlockCount', 0)}, "
                f"errors={rep['errorCount']}, warnings={rep['warningCount']})"
            )
            for w in rep["warnings"]:
                print(f"  WARN: {w}")
            for e in rep["errors"]:
                print(f"  FAIL: {e}")

    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
