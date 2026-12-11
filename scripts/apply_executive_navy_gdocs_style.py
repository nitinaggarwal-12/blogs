#!/usr/bin/env python3
"""
Canonical Executive Navy Slate Native Google Docs Styler.

Reads `docs/word/canonical_executive_navy_style.json` and applies the exact
Executive Navy Slate visual design system directly onto live Google Docs tabs
(t.0 + Tab 2 + Tab 3) using Google Docs API batchUpdate via `gdocs mutate batch`:
  - Montserrat headings (#1B365D Title/H1/H2 with bottom rules, #334E68 H3, #475569 H4)
  - Roboto 10pt body (#2D3748, 118% line spacing) & #1D4ED8 royal blue links
  - Roboto Mono 9pt inline code pills (#EEF2F7 background, #0F172A ink)
  - Chroma syntax-highlighted code cards upgraded to #F1F3F4 fill + 2.5pt #1B365D left bar (preserving syntax colors)
  - Callouts & top metadata banners styled with #F1F5F9 / #EFF6FF fill + 3.0-3.5pt left accent bar
  - Data tables styled with #1B365D Executive Navy header row + bold #FFFFFF Montserrat text,
    alternating #FFFFFF / #F8FAFC zebra rows, #E2E8F0 horizontal rules, 0pt vertical borders,
    repeating header rows & preventOverflow, and generous 6-8pt cell padding
  - Tab icons preserved (📝 Tab 1, 🏗️ Tab 2, 📖 Tab 3)

Usage:
  python3 -B scripts/apply_executive_navy_gdocs_style.py --doc-id <DOC_ID> [--all-tabs]
  python3 -B scripts/apply_executive_navy_gdocs_style.py --all-master-docs
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.dont_write_bytecode = True

ROOT_DIR = Path(__file__).resolve().parent.parent
STYLE_SPEC_PATH = ROOT_DIR / "docs" / "word" / "canonical_executive_navy_style.json"
GDOCS_BIN = "/google/bin/releases/gemini-agents-gdocs/gdocs"

MONO_FONT_HINTS = ("mono", "courier", "consolas", "menlo", "code")
META_PREFIXES = (
    "series:",
    "contributors:",
    "authors:",
    "target audience:",
    "published:",
    "updated:",
    "architecture:",
    "scope:",
    "companion assets:",
    "interactive portal:",
    "live demo:",
)
IMPORTANT_PREFIXES = (
    "important:",
    "warning:",
    "security:",
    "caution:",
    "key takeaway:",
    "note:",
    "tip:",
)


def hex_to_rgb(hex_str: str) -> Dict[str, float]:
    h = hex_str.lstrip("#")
    return {
        "red": round(int(h[0:2], 16) / 255.0, 4),
        "green": round(int(h[2:4], 16) / 255.0, 4),
        "blue": round(int(h[4:6], 16) / 255.0, 4),
    }


def opt_color(hex_str: str) -> Dict[str, Any]:
    return {"color": {"rgbColor": hex_to_rgb(hex_str)}}


def border_spec(hex_str: str, width_pt: float, padding_pt: Optional[float] = None) -> Dict[str, Any]:
    b: Dict[str, Any] = {
        "color": opt_color(hex_str),
        "width": {"magnitude": float(width_pt), "unit": "PT"},
        "dashStyle": "SOLID",
    }
    if padding_pt is not None:
        b["padding"] = {"magnitude": float(padding_pt), "unit": "PT"}
    return b


def load_spec() -> Dict[str, Any]:
    return json.loads(STYLE_SPEC_PATH.read_text(encoding="utf-8"))


def run_gdocs(args: List[str], timeout_s: int = 120, attempts: int = 3) -> subprocess.CompletedProcess:
    last_err: Optional[Exception] = None
    for attempt in range(1, attempts + 1):
        try:
            return subprocess.run(
                [GDOCS_BIN, *args],
                check=True,
                capture_output=True,
                text=True,
                timeout=timeout_s,
            )
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as exc:
            last_err = exc
            err_tail = ""
            if isinstance(exc, subprocess.CalledProcessError) and exc.stderr:
                err_tail = f" stderr={exc.stderr.strip()[-220:]!r}"
            print(f"[navy-gdocs] retry {attempt}/{attempts}: {type(exc).__name__}{err_tail}", flush=True)
            if attempt < attempts:
                time.sleep(2.0 * attempt)
    assert last_err is not None
    raise last_err


def is_mono_font(ts: Dict[str, Any]) -> bool:
    fam = str(ts.get("weightedFontFamily", {}).get("fontFamily", "")).lower()
    return any(h in fam for h in MONO_FONT_HINTS)


def para_text(p: Dict[str, Any]) -> str:
    return "".join(el.get("textRun", {}).get("content", "") for el in p.get("elements", []))


def is_image_only_para(p: Dict[str, Any]) -> bool:
    has_img = any("inlineObjectElement" in el for el in p.get("elements", []))
    return has_img and not para_text(p).strip()


def is_code_block_para(p: Dict[str, Any]) -> bool:
    ps = p.get("paragraphStyle", {})
    return bool(ps.get("borderLeft") and ps.get("borderRight") and ps.get("shading"))


def is_blockquote_para(p: Dict[str, Any]) -> bool:
    ps = p.get("paragraphStyle", {})
    return bool(ps.get("borderLeft") and not ps.get("borderRight"))


def is_italic_caption_para(p: Dict[str, Any]) -> bool:
    """Returns True when every non-whitespace, non-inline-code run in the paragraph is italic."""
    has_text = False
    for el in p.get("elements", []):
        tr = el.get("textRun")
        if not tr:
            continue
        t = tr.get("content", "")
        if not t.strip():
            continue
        has_text = True
        ts = tr.get("textStyle", {})
        if is_mono_font(ts):
            continue
        if not ts.get("italic"):
            return False
    return has_text


def next_nonempty_element(content: List[Dict[str, Any]], idx: int) -> Optional[Dict[str, Any]]:
    for nxt in content[idx + 1 :]:
        if "table" in nxt:
            return nxt
        if "paragraph" in nxt:
            np = nxt["paragraph"]
            if is_image_only_para(np) or is_code_block_para(np) or para_text(np).strip():
                return nxt
    return None


def build_tab_style_requests(body: Dict[str, Any], tab_id: str, spec: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    colors = spec["colors"]
    typo = spec["typography"]
    tbl_spec = spec["tables"]
    callouts = spec["callouts"]

    reqs: List[Dict[str, Any]] = []
    stats = {"headings": 0, "paragraphs": 0, "codeLines": 0, "callouts": 0, "inlineCode": 0, "links": 0, "tables": 0}

    def r_range(s: int, e: int) -> Dict[str, Any]:
        return {"startIndex": int(s), "endIndex": int(e), "tabId": tab_id}

    def add_pstyle(s: int, e: int, pstyle: Dict[str, Any], fields: List[str]) -> None:
        if e <= s:
            return
        reqs.append({
            "op": "raw",
            "raw_request": {
                "updateParagraphStyle": {
                    "range": r_range(s, e),
                    "paragraphStyle": pstyle,
                    "fields": ",".join(fields),
                }
            },
        })

    def add_tstyle(s: int, e: int, tstyle: Dict[str, Any], fields: List[str]) -> None:
        if e <= s:
            return
        reqs.append({
            "op": "raw",
            "raw_request": {
                "updateTextStyle": {
                    "range": r_range(s, e),
                    "textStyle": tstyle,
                    "fields": ",".join(fields),
                }
            },
        })

    def style_runs_in_paragraph(
        p: Dict[str, Any],
        *,
        base_font: str,
        base_size: float,
        base_color: str,
        force_bold: Optional[bool] = None,
        force_italic: Optional[bool] = None,
        preserve_fg_colors: bool = False,
        inline_code_size: float = 9.0,
        is_table_header: bool = False,
        is_table_body: bool = False,
    ) -> None:
        for el in p.get("elements", []):
            tr = el.get("textRun")
            if not tr:
                continue
            content = tr.get("content", "")
            if not content or content == "\n":
                continue
            rs = int(el["startIndex"])
            re_idx = int(el["endIndex"])
            # Avoid styling trailing newline alone unnecessarily, though including it is fine
            if content.endswith("\n") and re_idx - rs > 1:
                re_idx -= 1
            if re_idx <= rs:
                continue

            ts = tr.get("textStyle", {})
            has_link = bool(ts.get("link"))
            mono = is_mono_font(ts)

            if is_table_header:
                tstyle: Dict[str, Any] = {
                    "weightedFontFamily": {"fontFamily": base_font, "weight": 700},
                    "fontSize": {"magnitude": float(base_size), "unit": "PT"},
                    "bold": True,
                    "foregroundColor": opt_color(colors["tableHeaderText"]),
                    "backgroundColor": {},
                }
                add_tstyle(rs, re_idx, tstyle, ["weightedFontFamily", "fontSize", "bold", "foregroundColor", "backgroundColor"])
                continue

            if preserve_fg_colors:
                # Code block line: enforce Roboto Mono + size, preserve Chroma syntax foreground colors!
                tstyle = {
                    "weightedFontFamily": {"fontFamily": typo["codeBlock"]["font"], "weight": 400},
                    "fontSize": {"magnitude": float(typo["codeBlock"]["sizePt"]), "unit": "PT"},
                }
                add_tstyle(rs, re_idx, tstyle, ["weightedFontFamily", "fontSize"])
                continue

            if mono:
                stats["inlineCode"] += 1
                fg = colors["linkBlue"] if has_link else colors["inlineCodeText"]
                tstyle = {
                    "weightedFontFamily": {"fontFamily": typo["inlineCode"]["font"], "weight": 400},
                    "fontSize": {"magnitude": float(inline_code_size), "unit": "PT"},
                    "foregroundColor": opt_color(fg),
                    "backgroundColor": opt_color(colors["inlineCodeBg"]),
                }
                fields = ["weightedFontFamily", "fontSize", "foregroundColor", "backgroundColor"]
                if has_link:
                    stats["links"] += 1
                    tstyle["underline"] = True
                    fields.append("underline")
                add_tstyle(rs, re_idx, tstyle, fields)
                continue

            fg = colors["linkBlue"] if has_link else base_color
            if is_table_body and not has_link and ts.get("bold"):
                fg = colors["inkDark"]

            weight = 700 if (force_bold is True or ts.get("bold")) else 400
            tstyle = {
                "weightedFontFamily": {"fontFamily": base_font, "weight": weight},
                "fontSize": {"magnitude": float(base_size), "unit": "PT"},
                "foregroundColor": opt_color(fg),
            }
            fields = ["weightedFontFamily", "fontSize", "foregroundColor"]
            if force_bold is not None:
                tstyle["bold"] = force_bold
                fields.append("bold")
            if force_italic is not None:
                tstyle["italic"] = force_italic
                fields.append("italic")
            if has_link:
                stats["links"] += 1
                tstyle["underline"] = True
                fields.append("underline")
            add_tstyle(rs, re_idx, tstyle, fields)

    content = body.get("content", [])
    seen_h1 = False
    after_h1_idx = -1
    prev_was_image = False

    for idx, el in enumerate(content):
        if "paragraph" in el:
            p = el["paragraph"]
            s_idx = int(el.get("startIndex", 0))
            e_idx = int(el.get("endIndex", 0))
            if e_idx <= s_idx or s_idx < 1:
                continue
            ps = p.get("paragraphStyle", {})
            nst = ps.get("namedStyleType", "NORMAL_TEXT")
            raw_txt = para_text(p)
            txt = raw_txt.strip()
            txt_low = txt.lower()
            nxt_el = next_nonempty_element(content, idx)
            nxt_p = nxt_el.get("paragraph") if (nxt_el and "paragraph" in nxt_el) else None
            nxt_is_image = bool(nxt_p and is_image_only_para(nxt_p))
            nxt_is_table_or_code = bool(nxt_el and ("table" in nxt_el or (nxt_p and is_code_block_para(nxt_p))))

            if is_image_only_para(p):
                nxt_is_caption = bool(
                    nxt_p
                    and not is_image_only_para(nxt_p)
                    and not is_code_block_para(nxt_p)
                    and (
                        re.match(r"^figure\s+\d+[a-z]?[\.:]", para_text(nxt_p).strip().lower())
                        or is_italic_caption_para(nxt_p)
                    )
                )
                img_ps: Dict[str, Any] = {
                    "spaceAbove": {"magnitude": 6.0, "unit": "PT"},
                    "spaceBelow": {"magnitude": 4.0, "unit": "PT"},
                    "alignment": "CENTER",
                }
                img_fields = ["spaceAbove", "spaceBelow", "alignment"]
                if nxt_is_caption:
                    img_ps["keepWithNext"] = True
                    img_fields.append("keepWithNext")
                add_pstyle(s_idx, e_idx, img_ps, img_fields)
                prev_was_image = True
                continue

            # Code block paragraph FIRST (including empty blank lines so the Navy left bar stays 100% continuous!)
            if is_code_block_para(p):
                prev_was_image = False
                stats["codeLines"] += 1
                pstyle_upd: Dict[str, Any] = {
                    "shading": {"backgroundColor": opt_color(colors["codeCardBg"])},
                    "borderLeft": border_spec(colors["primaryNavy"], 2.5, padding_pt=8.0),
                    "borderRight": border_spec(colors["h2Border"], 0.75, padding_pt=6.0),
                    "lineSpacing": float(typo["codeBlock"]["lineSpacingPct"]),
                }
                pfields = ["shading", "borderLeft", "borderRight", "lineSpacing"]
                if ps.get("borderTop"):
                    pstyle_upd["borderTop"] = border_spec(colors["h2Border"], 0.75, padding_pt=6.0)
                    pfields.append("borderTop")
                if ps.get("borderBottom"):
                    pstyle_upd["borderBottom"] = border_spec(colors["h2Border"], 0.75, padding_pt=6.0)
                    pfields.append("borderBottom")
                add_pstyle(s_idx, e_idx, pstyle_upd, pfields)
                if txt:
                    style_runs_in_paragraph(
                        p,
                        base_font=typo["codeBlock"]["font"],
                        base_size=typo["codeBlock"]["sizePt"],
                        base_color=typo["codeBlock"]["color"],
                        preserve_fg_colors=True,
                    )
                continue

            if not txt:
                continue

            was_after_image = prev_was_image
            prev_was_image = False

            if nst in ("TITLE", "HEADING_1"):
                stats["headings"] += 1
                seen_h1 = True
                after_h1_idx = idx
                h_cfg = typo["title"] if idx <= 3 else typo["heading1"]
                add_pstyle(s_idx, e_idx, {
                    "spaceAbove": {"magnitude": float(h_cfg["spaceBeforePt"]), "unit": "PT"},
                    "spaceBelow": {"magnitude": float(h_cfg["spaceAfterPt"]), "unit": "PT"},
                    "lineSpacing": float(h_cfg["lineSpacingPct"]),
                    "borderBottom": border_spec(h_cfg["bottomBorderColor"], h_cfg["bottomBorderPt"], padding_pt=4.0),
                    "keepWithNext": True,
                }, ["spaceAbove", "spaceBelow", "lineSpacing", "borderBottom", "keepWithNext"])
                style_runs_in_paragraph(
                    p,
                    base_font=h_cfg["font"],
                    base_size=h_cfg["sizePt"],
                    base_color=h_cfg["color"],
                    force_bold=True,
                    inline_code_size=h_cfg["sizePt"] - 2.0,
                )
                continue

            if nst == "HEADING_2":
                stats["headings"] += 1
                h_cfg = typo["heading2"]
                add_pstyle(s_idx, e_idx, {
                    "spaceAbove": {"magnitude": float(h_cfg["spaceBeforePt"]), "unit": "PT"},
                    "spaceBelow": {"magnitude": float(h_cfg["spaceAfterPt"]), "unit": "PT"},
                    "lineSpacing": float(h_cfg["lineSpacingPct"]),
                    "borderBottom": border_spec(h_cfg["bottomBorderColor"], h_cfg["bottomBorderPt"], padding_pt=3.0),
                    "keepWithNext": True,
                }, ["spaceAbove", "spaceBelow", "lineSpacing", "borderBottom", "keepWithNext"])
                style_runs_in_paragraph(
                    p,
                    base_font=h_cfg["font"],
                    base_size=h_cfg["sizePt"],
                    base_color=h_cfg["color"],
                    force_bold=True,
                    inline_code_size=h_cfg["sizePt"] - 1.5,
                )
                continue

            if nst == "HEADING_3":
                stats["headings"] += 1
                h_cfg = typo["heading3"]
                add_pstyle(s_idx, e_idx, {
                    "spaceAbove": {"magnitude": float(h_cfg["spaceBeforePt"]), "unit": "PT"},
                    "spaceBelow": {"magnitude": float(h_cfg["spaceAfterPt"]), "unit": "PT"},
                    "lineSpacing": float(h_cfg["lineSpacingPct"]),
                    "keepWithNext": True,
                }, ["spaceAbove", "spaceBelow", "lineSpacing", "keepWithNext"])
                style_runs_in_paragraph(
                    p,
                    base_font=h_cfg["font"],
                    base_size=h_cfg["sizePt"],
                    base_color=h_cfg["color"],
                    force_bold=True,
                    inline_code_size=h_cfg["sizePt"] - 1.0,
                )
                continue

            if nst in ("HEADING_4", "HEADING_5", "HEADING_6"):
                stats["headings"] += 1
                h_cfg = typo["heading4"]
                add_pstyle(s_idx, e_idx, {
                    "spaceAbove": {"magnitude": float(h_cfg["spaceBeforePt"]), "unit": "PT"},
                    "spaceBelow": {"magnitude": float(h_cfg["spaceAfterPt"]), "unit": "PT"},
                    "lineSpacing": float(h_cfg["lineSpacingPct"]),
                    "keepWithNext": True,
                }, ["spaceAbove", "spaceBelow", "lineSpacing", "keepWithNext"])
                style_runs_in_paragraph(
                    p,
                    base_font=h_cfg["font"],
                    base_size=h_cfg["sizePt"],
                    base_color=h_cfg["color"],
                    force_bold=True,
                    inline_code_size=h_cfg["sizePt"] - 1.0,
                )
                continue

            # Subtitle immediately after H1
            if seen_h1 and idx == after_h1_idx + 1 and len(txt) < 280 and not any(txt_low.startswith(mp) for mp in META_PREFIXES):
                sub_cfg = typo["subtitle"]
                add_pstyle(s_idx, e_idx, {
                    "spaceAbove": {"magnitude": 2.0, "unit": "PT"},
                    "spaceBelow": {"magnitude": float(sub_cfg["spaceAfterPt"]), "unit": "PT"},
                    "lineSpacing": float(sub_cfg["lineSpacingPct"]),
                }, ["spaceAbove", "spaceBelow", "lineSpacing"])
                style_runs_in_paragraph(
                    p,
                    base_font=sub_cfg["font"],
                    base_size=sub_cfg["sizePt"],
                    base_color=sub_cfg["color"],
                    force_italic=True,
                )
                continue

            # Meta banner lines at top of doc or blockquote callouts
            is_top_meta = idx <= 9 and any(txt_low.startswith(mp) for mp in META_PREFIXES)
            is_quote = is_blockquote_para(p)
            if is_top_meta or is_quote:
                stats["callouts"] += 1
                is_imp = any(txt_low.startswith(ip) for ip in IMPORTANT_PREFIXES)
                c_cfg = callouts["important"] if is_imp else callouts["metaBanner"]
                nxt_is_top_meta = bool(
                    is_top_meta
                    and nxt_p
                    and any(para_text(nxt_p).strip().lower().startswith(mp) for mp in META_PREFIXES)
                )
                meta_space_below = 3.0 if nxt_is_top_meta else 10.0
                add_pstyle(s_idx, e_idx, {
                    "shading": {"backgroundColor": opt_color(c_cfg["bg"])},
                    "borderLeft": border_spec(c_cfg["leftBorderColor"], c_cfg["leftBorderPt"], padding_pt=8.0),
                    "spaceAbove": {"magnitude": 3.0 if is_top_meta else 6.0, "unit": "PT"},
                    "spaceBelow": {"magnitude": meta_space_below if is_top_meta else 6.0, "unit": "PT"},
                    "lineSpacing": 118.0,
                }, ["shading", "borderLeft", "spaceAbove", "spaceBelow", "lineSpacing"])
                style_runs_in_paragraph(
                    p,
                    base_font=typo["normal"]["font"],
                    base_size=9.5 if is_top_meta else typo["normal"]["sizePt"],
                    base_color=colors["inkDark"] if is_top_meta else typo["normal"]["color"],
                )
                continue

            # Figure & live screenshot captions (*Figure 1/1B/1C/2...* or italic caption immediately after image)
            if re.match(r"^figure\s+\d+[a-z]?[\.:]", txt_low) or (was_after_image and is_italic_caption_para(p)):
                stats["paragraphs"] += 1
                add_pstyle(s_idx, e_idx, {
                    "spaceAbove": {"magnitude": 2.0, "unit": "PT"},
                    "spaceBelow": {"magnitude": 10.0, "unit": "PT"},
                    "lineSpacing": 115.0,
                    "alignment": "CENTER",
                    "keepLinesTogether": True,
                }, ["spaceAbove", "spaceBelow", "lineSpacing", "alignment", "keepLinesTogether"])
                style_runs_in_paragraph(
                    p,
                    base_font=typo["normal"]["font"],
                    base_size=9.0,
                    base_color=colors["h4SubtitleSlate"],
                    force_italic=True,
                    inline_code_size=8.5,
                )
                continue

            # Standard body / list item paragraph (glue Provider: lines & short intro lines to following visual/table)
            stats["paragraphs"] += 1
            is_bullet = bool(p.get("bullet"))
            is_provider_meta = (not is_bullet) and txt_low.startswith("provider:") and nxt_is_image
            is_visual_intro = (
                (not is_bullet)
                and len(txt) <= 260
                and txt.endswith(":")
                and (nxt_is_image or nxt_is_table_or_code)
            )
            body_ps: Dict[str, Any] = {
                "spaceBelow": {
                    "magnitude": 3.0 if is_provider_meta else (3.5 if is_bullet else float(typo["normal"]["spaceAfterPt"])),
                    "unit": "PT",
                },
                "lineSpacing": float(typo["normal"]["lineSpacingPct"]),
            }
            body_fields = ["spaceBelow", "lineSpacing"]
            if is_provider_meta or is_visual_intro:
                body_ps["keepWithNext"] = True
                body_ps["keepLinesTogether"] = True
                body_fields.extend(["keepWithNext", "keepLinesTogether"])
            add_pstyle(s_idx, e_idx, body_ps, body_fields)
            style_runs_in_paragraph(
                p,
                base_font=typo["normal"]["font"],
                base_size=typo["normal"]["sizePt"],
                base_color=typo["normal"]["color"],
                inline_code_size=typo["inlineCode"]["sizePt"],
            )

        elif "table" in el:
            prev_was_image = False
            stats["tables"] += 1
            t = el["table"]
            t_start = int(el["startIndex"])
            rows = t.get("tableRows", [])
            n_rows = len(rows)
            n_cols = len(rows[0].get("tableCells", [])) if rows else 0
            if n_rows == 0 or n_cols == 0:
                continue

            # 1x1 callout/card table
            if n_rows == 1 and n_cols == 1:
                cell = rows[0]["tableCells"][0]
                c_txt = " ".join(para_text(ce["paragraph"]) for ce in cell.get("content", []) if "paragraph" in ce).strip().lower()
                is_imp = any(c_txt.startswith(ip) for ip in IMPORTANT_PREFIXES)
                c_cfg = callouts["important"] if is_imp else callouts["metaBanner"]
                reqs.append({
                    "op": "raw",
                    "raw_request": {
                        "updateTableCellStyle": {
                            "tableRange": {
                                "tableCellLocation": {"tableStartLocation": {"index": t_start, "tabId": tab_id}, "rowIndex": 0, "columnIndex": 0},
                                "rowSpan": 1,
                                "columnSpan": 1,
                            },
                            "tableCellStyle": {
                                "backgroundColor": opt_color(c_cfg["bg"]),
                                "borderLeft": border_spec(c_cfg["leftBorderColor"], c_cfg["leftBorderPt"]),
                                "borderTop": border_spec(colors["tableRowBorder"], 0.5),
                                "borderRight": border_spec(colors["tableRowBorder"], 0.5),
                                "borderBottom": border_spec(colors["tableRowBorder"], 0.5),
                                "paddingTop": {"magnitude": 8.0, "unit": "PT"},
                                "paddingBottom": {"magnitude": 8.0, "unit": "PT"},
                                "paddingLeft": {"magnitude": 10.0, "unit": "PT"},
                                "paddingRight": {"magnitude": 10.0, "unit": "PT"},
                            },
                            "fields": "backgroundColor,borderLeft,borderTop,borderRight,borderBottom,paddingTop,paddingBottom,paddingLeft,paddingRight",
                        }
                    },
                })
                for ce in cell.get("content", []):
                    if "paragraph" in ce:
                        style_runs_in_paragraph(
                            ce["paragraph"],
                            base_font=typo["normal"]["font"],
                            base_size=typo["normal"]["sizePt"],
                            base_color=typo["normal"]["color"],
                        )
                continue

            # Multi-row data table: Row 0 Executive Navy header + alternating white/#F8FAFC body rows + 0pt vertical borders
            h_pad = tbl_spec["headerPaddingPt"]
            b_pad = tbl_spec["bodyPaddingPt"]

            # Row 0 header cell style (note: pageless tabs disallow tableHeader in updateTableRowStyle)
            reqs.append({
                "op": "raw",
                "raw_request": {
                    "updateTableCellStyle": {
                        "tableRange": {
                            "tableCellLocation": {"tableStartLocation": {"index": t_start, "tabId": tab_id}, "rowIndex": 0, "columnIndex": 0},
                            "rowSpan": 1,
                            "columnSpan": n_cols,
                        },
                        "tableCellStyle": {
                            "backgroundColor": opt_color(colors["tableHeaderBg"]),
                            "borderTop": border_spec(colors["tableHeaderBg"], tbl_spec["headerBottomBorderPt"]),
                            "borderBottom": border_spec(colors["tableHeaderBg"], tbl_spec["headerBottomBorderPt"]),
                            "borderLeft": border_spec("#FFFFFF", 0.0),
                            "borderRight": border_spec("#FFFFFF", 0.0),
                            "paddingTop": {"magnitude": float(h_pad["top"]), "unit": "PT"},
                            "paddingBottom": {"magnitude": float(h_pad["bottom"]), "unit": "PT"},
                            "paddingLeft": {"magnitude": float(h_pad["left"]), "unit": "PT"},
                            "paddingRight": {"magnitude": float(h_pad["right"]), "unit": "PT"},
                            "contentAlignment": "MIDDLE",
                        },
                        "fields": "backgroundColor,borderTop,borderBottom,borderLeft,borderRight,paddingTop,paddingBottom,paddingLeft,paddingRight,contentAlignment",
                    }
                },
            })

            # Body rows (1..n_rows-1)
            if n_rows > 1:
                for r_idx in range(1, n_rows):
                    bg_hex = colors["tableZebraOddBg"] if (r_idx % 2 == 1) else colors["tableZebraEvenBg"]
                    is_last = r_idx == n_rows - 1
                    bot_col = colors["h2Border"] if is_last else colors["tableRowBorder"]
                    bot_w = tbl_spec["outerBottomBorderPt"] if is_last else tbl_spec["rowBottomBorderPt"]
                    reqs.append({
                        "op": "raw",
                        "raw_request": {
                            "updateTableCellStyle": {
                                "tableRange": {
                                    "tableCellLocation": {"tableStartLocation": {"index": t_start, "tabId": tab_id}, "rowIndex": r_idx, "columnIndex": 0},
                                    "rowSpan": 1,
                                    "columnSpan": n_cols,
                                },
                                "tableCellStyle": {
                                    "backgroundColor": opt_color(bg_hex),
                                    "borderTop": border_spec(colors["tableRowBorder"], tbl_spec["rowBottomBorderPt"]),
                                    "borderBottom": border_spec(bot_col, bot_w),
                                    "borderLeft": border_spec("#FFFFFF", 0.0),
                                    "borderRight": border_spec("#FFFFFF", 0.0),
                                    "paddingTop": {"magnitude": float(b_pad["top"]), "unit": "PT"},
                                    "paddingBottom": {"magnitude": float(b_pad["bottom"]), "unit": "PT"},
                                    "paddingLeft": {"magnitude": float(b_pad["left"]), "unit": "PT"},
                                    "paddingRight": {"magnitude": float(b_pad["right"]), "unit": "PT"},
                                    "contentAlignment": "TOP",
                                },
                                "fields": "backgroundColor,borderTop,borderBottom,borderLeft,borderRight,paddingTop,paddingBottom,paddingLeft,paddingRight,contentAlignment",
                            }
                        },
                    })

            # Text styling inside all table cells
            for r_idx, row in enumerate(rows):
                is_hdr = r_idx == 0
                for cell in row.get("tableCells", []):
                    for ce in cell.get("content", []):
                        if "paragraph" not in ce:
                            continue
                        cp = ce["paragraph"]
                        cs_i = int(ce.get("startIndex", 0))
                        ce_i = int(ce.get("endIndex", 0))
                        if ce_i > cs_i:
                            add_pstyle(cs_i, ce_i, {
                                "spaceAbove": {"magnitude": 0.0, "unit": "PT"},
                                "spaceBelow": {"magnitude": 0.0 if is_hdr else 2.0, "unit": "PT"},
                                "lineSpacing": 115.0,
                            }, ["spaceAbove", "spaceBelow", "lineSpacing"])
                        style_runs_in_paragraph(
                            cp,
                            base_font=typo["heading2"]["font"] if is_hdr else typo["normal"]["font"],
                            base_size=9.5,
                            base_color=colors["tableHeaderText"] if is_hdr else typo["normal"]["color"],
                            force_bold=True if is_hdr else None,
                            inline_code_size=8.5,
                            is_table_header=is_hdr,
                            is_table_body=not is_hdr,
                        )

    return reqs, stats


def apply_executive_navy_to_gdoc_tab(doc_id: str, tab_id: str, spec: Optional[Dict[str, Any]] = None) -> Dict[str, int]:
    spec = spec or load_spec()
    typo = spec["typography"]

    # 1. Update document-wide Named Styles on this tab so future user edits inherit Executive Navy Slate
    named_targets = [
        ("TITLE", typo["title"]["font"], typo["title"]["sizePt"], typo["title"]["color"], 700),
        ("HEADING_1", typo["heading1"]["font"], typo["heading1"]["sizePt"], typo["heading1"]["color"], 700),
        ("HEADING_2", typo["heading2"]["font"], typo["heading2"]["sizePt"], typo["heading2"]["color"], 700),
        ("HEADING_3", typo["heading3"]["font"], typo["heading3"]["sizePt"], typo["heading3"]["color"], 700),
        ("HEADING_4", typo["heading4"]["font"], typo["heading4"]["sizePt"], typo["heading4"]["color"], 700),
        ("NORMAL_TEXT", typo["normal"]["font"], typo["normal"]["sizePt"], typo["normal"]["color"], 400),
    ]
    for st_name, font_fam, sz_pt, col_hex, wt in named_targets:
        run_gdocs([
            "mutate", "format-named-styles", doc_id,
            "--tab", tab_id,
            "--style-type", st_name,
            "--font-family", font_fam,
            "--font-size", str(sz_pt),
            "--text-color", col_hex,
            "--weight", str(wt),
            "--direct",
            "--ignore-sharing-checks",
        ], timeout_s=90)

    # 2. Dump tab body & build chunked raw Google Docs batchUpdate ops
    dump = run_gdocs(["readonly", "dump-body", doc_id, "--tab", tab_id, "--ignore-sharing-checks"], timeout_s=120)
    body = json.loads(dump.stdout)
    reqs, stats = build_tab_style_requests(body, tab_id, spec)

    chunk_size = 350
    with tempfile.TemporaryDirectory(prefix="navy_gdoc_ops_") as td:
        for i in range(0, len(reqs), chunk_size):
            chunk = reqs[i : i + chunk_size]
            op_file = Path(td) / f"ops_{i}.json"
            op_file.write_text(json.dumps(chunk), encoding="utf-8")
            run_gdocs([
                "mutate", "batch", doc_id,
                "--tab", tab_id,
                "--direct",
                "--auto-fit-tables=false",
                "-f", str(op_file),
                "--ignore-sharing-checks",
            ], timeout_s=180)
    stats["rawRequests"] = len(reqs)
    # 3. Snap all data tables cleanly to the 540pt (7.5") Google Docs Pageless Medium prose column width
    # (measured directly against the blue Pageless ruler & code-block margins: 536-540pt).
    if stats["tables"] > 0:
        run_gdocs([
            "mutate", "optimize-table-widths", doc_id,
            "--tab", tab_id,
            "--width-budget", "540",
            "--ignore-sharing-checks",
        ], timeout_s=120)
    return stats


def apply_executive_navy_to_gdoc(doc_id: str, all_tabs: bool = True) -> Dict[str, Dict[str, int]]:
    spec = load_spec()
    tabs_res = run_gdocs(["readonly", "list-tabs", doc_id, "--json", "--ignore-sharing-checks"], timeout_s=90)
    tabs_raw = json.loads(tabs_res.stdout) if tabs_res.stdout.strip() else []
    tab_ids: List[Tuple[str, str]] = []
    for t in tabs_raw:
        if isinstance(t, dict) and t.get("tabId"):
            tab_ids.append((str(t["tabId"]), str(t.get("title", ""))))
    if not tab_ids:
        tab_ids = [("t.0", "1. Customer-Facing Blog")]
    if not all_tabs:
        tab_ids = [tab_ids[0]]

    # Restore tab icon emojis matching canonical spec
    icons = spec.get("tabIcons", {})
    for idx, (tid, ttitle) in enumerate(tab_ids):
        emoji = (
            icons.get("tab1_customer_blog", "📝") if idx == 0
            else icons.get("tab2_internal_guide", "🏗️") if idx == 1
            else icons.get("tab3_terminology_bible", "📖") if idx == 2
            else ""
        )
        if emoji:
            try:
                run_gdocs(["mutate", "rename-tab", doc_id, tid, "--emoji", emoji, "--ignore-sharing-checks"], timeout_s=60, attempts=2)
            except Exception:
                pass

    results: Dict[str, Dict[str, int]] = {}
    for tid, ttitle in tab_ids:
        st = apply_executive_navy_to_gdoc_tab(doc_id, tid, spec=spec)
        results[tid] = st
        print(
            f"   🎨 [gdocs:{doc_id[:8]}:{tid}] Executive Navy Slate applied "
            f"(hdrs={st['headings']}, tbls={st['tables']}, code={st['codeLines']}, "
            f"callouts={st['callouts']}, inlineCode={st['inlineCode']}, reqs={st['rawRequests']})",
            flush=True,
        )
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Apply Canonical Executive Navy Slate styling natively to Google Docs.")
    parser.add_argument("--doc-id", default="", help="Single Google Doc ID to style")
    parser.add_argument("--tab", default="", help="Single tab ID (default: all tabs)")
    parser.add_argument("--all-master-docs", action="store_true", help="Apply to all 6 DOC_SPECS in build_gcp_branded_blog_docs.py")
    parser.add_argument("--widths-only", action="store_true", help="Only run 540pt table width alignment across tabs")
    args = parser.parse_args()

    if args.all_master_docs:
        sys.path.insert(0, str(ROOT_DIR))
        from scripts.build_gcp_branded_blog_docs import DOC_SPECS
        for sp in DOC_SPECS:
            print(f"==> Styling {sp['key']} ({sp['doc_id']})...", flush=True)
            if args.widths_only:
                tabs_res = run_gdocs(["readonly", "list-tabs", sp["doc_id"], "--json", "--ignore-sharing-checks"], timeout_s=90)
                tabs_raw = json.loads(tabs_res.stdout) if tabs_res.stdout.strip() else []
                tids = [str(t["tabId"]) for t in tabs_raw if isinstance(t, dict) and t.get("tabId")] or ["t.0"]
                for tid in tids:
                    run_gdocs(["mutate", "optimize-table-widths", sp["doc_id"], "--tab", tid, "--width-budget", "540", "--ignore-sharing-checks"], timeout_s=120)
                    print(f"   📐 [gdocs:{sp['key']}:{tid}] Snapped all tables to 540pt Pageless prose width", flush=True)
            else:
                apply_executive_navy_to_gdoc(sp["doc_id"], all_tabs=True)
    elif args.doc_id:
        if args.tab:
            apply_executive_navy_to_gdoc_tab(args.doc_id, args.tab)
        else:
            apply_executive_navy_to_gdoc(args.doc_id, all_tabs=True)
    else:
        parser.error("Provide --doc-id or --all-master-docs")


if __name__ == "__main__":
    main()
