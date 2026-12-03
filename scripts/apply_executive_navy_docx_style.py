#!/usr/bin/env python3
"""
Canonical Executive Navy Slate Word (.docx) OOXML Styler.

Applies the exact visual design system saved in
`docs/word/canonical_executive_navy_style.json` (captured from the styled WS4
Google Doc `1T-2w2EYTgIJx195EmXvwt5Qg0UiK90ZsjoXcNbrMl0I`) losslessly to any
Microsoft Word (.docx) file while preserving 100% of text, images (including
lossless 2880x1620 Retina PNGs), hyperlinks, numbering, bookmarks, and XML rels.

Usage:
  python3 -B scripts/apply_executive_navy_docx_style.py --all
  python3 -B scripts/apply_executive_navy_docx_style.py docs/word/foo.docx [...]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
STYLE_SPEC_PATH = ROOT_DIR / "docs/word/canonical_executive_navy_style.json"
WORD_DIR = ROOT_DIR / "docs/word"

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
XML_NS = "http://www.w3.org/XML/1998/namespace"

W = f"{{{W_NS}}}"
A = f"{{{A_NS}}}"

LEGACY_BODY_FONTS = {
    "arial",
    "calibri",
    "google sans",
    "google sans text",
    "helvetica",
    "helvetica neue",
    "inter",
    "open sans",
    "lato",
    "georgia",
    "times new roman",
    "aptos",
    "cambria",
    "trebuchet ms",
    "verdana",
}
LEGACY_MONO_FONTS = {
    "consolas",
    "courier new",
    "courier",
    "menlo",
    "monaco",
    "dejavu sans mono",
    "liberation mono",
    "source code pro",
    "jetbrains mono",
    "fira code",
    "nova mono",
    "roboto mono",
}
LEGACY_CODE_BGS = {
    "f1f3f4",
    "edf2f7",
    "e8eaed",
    "f3f4f6",
    "f4f6f8",
    "eef2f7",
    "e2e8f0",
}
LEGACY_CALLOUT_BGS = {
    "e8f0fe",
    "eff6ff",
    "f1f5f9",
    "f4f7fa",
    "f8f9fa",
    "f8fafc",
    "fef7e0",
}


def load_style_spec() -> Dict:
    return json.loads(STYLE_SPEC_PATH.read_text(encoding="utf-8"))


def _hex(val: str) -> str:
    return val.lstrip("#").upper()


def _pt_to_eights(pt: float) -> str:
    return str(max(1, int(round(pt * 8))))


def _pt_to_twips(pt: float) -> str:
    return str(int(round(pt * 20)))


def _pt_to_halfpt(pt: float) -> str:
    return str(int(round(pt * 2)))


def _register_all_namespaces(xml_bytes: bytes) -> None:
    """Register every xmlns declaration in the input document so ET preserves exact prefixes."""
    txt = xml_bytes.decode("utf-8", errors="replace")
    seen = set()
    for m in re.finditer(r'xmlns(?::([A-Za-z0-9_.-]+))?="([^"]+)"', txt[:8192]):
        prefix = m.group(1) or ""
        uri = m.group(2)
        if (prefix, uri) not in seen:
            seen.add((prefix, uri))
            try:
                ET.register_namespace(prefix, uri)
            except ValueError:
                pass


def _get_or_create(parent: ET.Element, tag: str, insert_first: bool = False) -> ET.Element:
    child = parent.find(tag)
    if child is None:
        child = ET.Element(tag)
        if insert_first:
            parent.insert(0, child)
        else:
            parent.append(child)
    return child


def _set_rfonts(rpr: ET.Element, font_name: str) -> None:
    rf = _get_or_create(rpr, f"{W}rFonts", insert_first=True)
    for attr in ("ascii", "hAnsi", "cs", "eastAsia"):
        rf.set(f"{W}{attr}", font_name)
    for theme_attr in ("asciiTheme", "hAnsiTheme", "csTheme", "eastAsiaTheme"):
        rf.attrib.pop(f"{W}{theme_attr}", None)


def _set_color(rpr: ET.Element, hex_color: str) -> None:
    c = _get_or_create(rpr, f"{W}color")
    c.set(f"{W}val", _hex(hex_color))
    for k in list(c.attrib):
        if k.endswith("themeColor") or k.endswith("themeTint") or k.endswith("themeShade"):
            c.attrib.pop(k, None)


def _set_sz(rpr: ET.Element, size_pt: float) -> None:
    hp = _pt_to_halfpt(size_pt)
    sz = _get_or_create(rpr, f"{W}sz")
    sz.set(f"{W}val", hp)
    szcs = _get_or_create(rpr, f"{W}szCs")
    szcs.set(f"{W}val", hp)


def _set_bold(rpr: ET.Element, enabled: bool = True) -> None:
    for tag in (f"{W}b", f"{W}bCs"):
        el = rpr.find(tag)
        if enabled:
            if el is None:
                el = ET.SubElement(rpr, tag)
            el.attrib.pop(f"{W}val", None)
        else:
            if el is not None:
                el.set(f"{W}val", "0")


def _set_italic(rpr: ET.Element, enabled: bool = True) -> None:
    for tag in (f"{W}i", f"{W}iCs"):
        el = rpr.find(tag)
        if enabled:
            if el is None:
                el = ET.SubElement(rpr, tag)
            el.attrib.pop(f"{W}val", None)
        else:
            if el is not None:
                el.set(f"{W}val", "0")


def _set_shading(pr: ET.Element, fill_hex: str) -> None:
    shd = _get_or_create(pr, f"{W}shd")
    shd.set(f"{W}val", "clear")
    shd.set(f"{W}color", "auto")
    shd.set(f"{W}fill", _hex(fill_hex))
    for k in list(shd.attrib):
        if "theme" in k.lower():
            shd.attrib.pop(k, None)


def _set_pbdr_bottom(ppr: ET.Element, width_pt: float, color_hex: str, space_pt: int = 4) -> None:
    pbdr = _get_or_create(ppr, f"{W}pBdr")
    bot = _get_or_create(pbdr, f"{W}bottom")
    bot.set(f"{W}val", "single")
    bot.set(f"{W}sz", _pt_to_eights(width_pt))
    bot.set(f"{W}space", str(space_pt))
    bot.set(f"{W}color", _hex(color_hex))


def _set_pbdr_left(ppr: ET.Element, width_pt: float, color_hex: str, space_pt: int = 10) -> None:
    pbdr = _get_or_create(ppr, f"{W}pBdr")
    left = _get_or_create(pbdr, f"{W}left")
    left.set(f"{W}val", "single")
    left.set(f"{W}sz", _pt_to_eights(width_pt))
    left.set(f"{W}space", str(space_pt))
    left.set(f"{W}color", _hex(color_hex))


def _para_plain_text(p: ET.Element) -> str:
    return "".join(t.text or "" for t in p.iter(f"{W}t")).strip()


def _is_mono_run(rpr: Optional[ET.Element]) -> bool:
    if rpr is None:
        return False
    rf = rpr.find(f"{W}rFonts")
    if rf is None:
        return False
    for attr in (f"{W}ascii", f"{W}hAnsi", f"{W}cs"):
        val = (rf.get(attr) or "").strip().lower()
        if val in LEGACY_MONO_FONTS or "mono" in val:
            return True
    return False


def _style_styles_xml(xml_bytes: bytes, spec: Dict) -> bytes:
    _register_all_namespaces(xml_bytes)
    root = ET.fromstring(xml_bytes)

    fonts = spec["fonts"]
    typo = spec["typography"]
    colors = spec["colors"]

    # Update docDefaults
    doc_def = root.find(f"{W}docDefaults")
    if doc_def is not None:
        rpr_def = doc_def.find(f"{W}rPrDefault/{W}rPr")
        if rpr_def is not None:
            _set_rfonts(rpr_def, fonts["body"])
            _set_color(rpr_def, colors["bodyText"])
            _set_sz(rpr_def, typo["normal"]["sizePt"])
        ppr_def = doc_def.find(f"{W}pPrDefault/{W}pPr")
        if ppr_def is not None:
            sp = _get_or_create(ppr_def, f"{W}spacing")
            sp.set(f"{W}line", str(int(round(240 * typo["normal"]["lineSpacingPct"] / 100.0))))
            sp.set(f"{W}lineRule", "auto")

    style_map = {
        "normal": ("normal", False),
        "title": ("title", True),
        "subtitle": ("subtitle", False),
        "heading1": ("heading1", True),
        "heading 1": ("heading1", True),
        "heading2": ("heading2", True),
        "heading 2": ("heading2", True),
        "heading3": ("heading3", True),
        "heading 3": ("heading3", True),
        "heading4": ("heading4", True),
        "heading 4": ("heading4", True),
        "codeblock": ("codeBlock", False),
    }

    for st in root.findall(f"{W}style"):
        sid = (st.get(f"{W}styleId") or "").strip().lower()
        nm_el = st.find(f"{W}name")
        nm = (nm_el.get(f"{W}val") or "").strip().lower() if nm_el is not None else ""
        key_pair = style_map.get(sid) or style_map.get(nm)
        if not key_pair:
            if sid == "hyperlink" or nm == "hyperlink":
                rpr = _get_or_create(st, f"{W}rPr")
                _set_color(rpr, colors["linkBlue"])
            continue
        tkey, is_heading = key_pair
        cfg = typo[tkey]
        rpr = _get_or_create(st, f"{W}rPr")
        ppr = _get_or_create(st, f"{W}pPr")
        _set_rfonts(rpr, cfg["font"])
        _set_sz(rpr, cfg["sizePt"])
        _set_color(rpr, cfg["color"])
        if "bold" in cfg:
            _set_bold(rpr, bool(cfg["bold"]))
        if "italic" in cfg:
            _set_italic(rpr, bool(cfg["italic"]))
        sp = _get_or_create(ppr, f"{W}spacing")
        if "spaceBeforePt" in cfg:
            sp.set(f"{W}before", _pt_to_twips(cfg["spaceBeforePt"]))
        if "spaceAfterPt" in cfg:
            sp.set(f"{W}after", _pt_to_twips(cfg["spaceAfterPt"]))
        if "lineSpacingPct" in cfg:
            sp.set(f"{W}line", str(int(round(240 * cfg["lineSpacingPct"] / 100.0))))
            sp.set(f"{W}lineRule", "auto")
        if is_heading:
            _get_or_create(ppr, f"{W}keepNext")
            _get_or_create(ppr, f"{W}keepLines")
        if "bottomBorderPt" in cfg:
            _set_pbdr_bottom(ppr, cfg["bottomBorderPt"], cfg["bottomBorderColor"], space_pt=5)

    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def _style_theme_xml(xml_bytes: bytes, spec: Dict) -> bytes:
    _register_all_namespaces(xml_bytes)
    root = ET.fromstring(xml_bytes)
    fonts = spec["fonts"]
    for mj in root.iter(f"{A}majorFont"):
        lat = mj.find(f"{A}latin")
        if lat is not None:
            lat.set("typeface", fonts["heading"])
    for mn in root.iter(f"{A}minorFont"):
        lat = mn.find(f"{A}latin")
        if lat is not None:
            lat.set("typeface", fonts["body"])
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def _set_cell_borders(
    tcpr: ET.Element,
    *,
    top: Optional[Tuple[float, str]] = None,
    bottom: Optional[Tuple[float, str]] = None,
    left: Optional[Tuple[float, str]] = None,
    right: Optional[Tuple[float, str]] = None,
) -> None:
    tcb = _get_or_create(tcpr, f"{W}tcBorders")
    for side, spec_pair in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        el = _get_or_create(tcb, f"{W}{side}")
        if spec_pair is None:
            el.set(f"{W}val", "none")
            el.set(f"{W}sz", "0")
            el.set(f"{W}space", "0")
            el.set(f"{W}color", "auto")
        else:
            w_pt, col = spec_pair
            el.set(f"{W}val", "single")
            el.set(f"{W}sz", _pt_to_eights(w_pt))
            el.set(f"{W}space", "0")
            el.set(f"{W}color", _hex(col))


def _set_cell_margins(tcpr: ET.Element, pad: Dict[str, float]) -> None:
    tcm = _get_or_create(tcpr, f"{W}tcMar")
    for side in ("top", "bottom", "left", "right"):
        el = _get_or_create(tcm, f"{W}{side}")
        el.set(f"{W}w", _pt_to_twips(pad[side]))
        el.set(f"{W}type", "dxa")


def _style_paragraph_runs(
    p: ET.Element,
    spec: Dict,
    *,
    heading_key: Optional[str] = None,
    in_table_header: bool = False,
    in_table_body: bool = False,
    in_code_box: bool = False,
) -> None:
    fonts = spec["fonts"]
    colors = spec["colors"]
    typo = spec["typography"]

    # Track hyperlink runs so we force canonical linkBlue
    hyperlink_runs = set()
    for hl in p.iter(f"{W}hyperlink"):
        for r in hl.iter(f"{W}r"):
            hyperlink_runs.add(id(r))

    for r in p.iter(f"{W}r"):
        rpr = _get_or_create(r, f"{W}rPr", insert_first=True)
        is_link = id(r) in hyperlink_runs
        is_mono = _is_mono_run(rpr) or in_code_box

        if in_table_header:
            _set_rfonts(rpr, fonts["mono"] if is_mono else fonts["heading"])
            _set_color(rpr, colors["tableHeaderText"])
            _set_bold(rpr, True)
            _set_sz(rpr, 9.5)
            # Clear distracting text highlight inside dark navy header
            shd = rpr.find(f"{W}shd")
            if shd is not None:
                rpr.remove(shd)
            continue

        if heading_key:
            cfg = typo[heading_key]
            _set_rfonts(rpr, fonts["mono"] if is_mono else cfg["font"])
            _set_sz(rpr, cfg["sizePt"] if not is_mono else max(9.5, cfg["sizePt"] - 1.0))
            if not is_link:
                _set_color(rpr, cfg["color"])
            else:
                _set_color(rpr, colors["linkBlue"])
            if cfg.get("bold") and not is_mono:
                _set_bold(rpr, True)
            elif cfg.get("bold") and is_mono:
                _set_bold(rpr, True)
            continue

        if in_code_box:
            _set_rfonts(rpr, fonts["mono"])
            continue

        if is_mono:
            _set_rfonts(rpr, fonts["mono"])
            run_txt = "".join(t.text or "" for t in r.iter(f"{W}t"))
            shd = rpr.find(f"{W}shd")
            if shd is not None:
                fv = (shd.get(f"{W}fill") or "").lower()
                if fv in LEGACY_CODE_BGS:
                    shd.set(f"{W}fill", _hex(colors["inlineCodeBg"]))
            elif not in_table_body and run_txt.strip() and len(run_txt) <= 80:
                # Apply canonical #EEF2F7 pill fill to inline code tokens (matching styled WS4)
                p_all_mono = all(
                    _is_mono_run(pr.find(f"{W}rPr"))
                    for pr in p.iter(f"{W}r")
                    if "".join(t.text or "" for t in pr.iter(f"{W}t")).strip()
                )
                if not p_all_mono:
                    _set_shading(rpr, colors["inlineCodeBg"])
            if is_link:
                _set_color(rpr, colors["linkBlue"])
            else:
                cur_c = rpr.find(f"{W}color")
                cur_val = (cur_c.get(f"{W}val") or "").lower() if cur_c is not None else ""
                # Preserve syntax-highlighted runs (green/blue/magenta/red/purple)
                if cur_val in ("", "000000", "202124", "1e293b", "333333", "111827", "0f172a", "222222"):
                    _set_color(rpr, colors["inlineCodeText"])
            continue

        # Standard prose run
        rf = rpr.find(f"{W}rFonts")
        cur_f = (rf.get(f"{W}ascii") or "").strip().lower() if rf is not None else ""
        if not cur_f or cur_f in LEGACY_BODY_FONTS or cur_f == "roboto":
            _set_rfonts(rpr, fonts["body"])
        if is_link:
            _set_color(rpr, colors["linkBlue"])
        else:
            cur_c = rpr.find(f"{W}color")
            cur_val = (cur_c.get(f"{W}val") or "").lower() if cur_c is not None else ""
            if cur_val in ("000000", "202124", "1e293b", "333333", "222222"):
                _set_color(rpr, colors["bodyText"])
            elif cur_val in ("1155cc", "1a73e8", "1967d2"):
                # Legacy bluedoc blue accent -> executive linkBlue or navy
                _set_color(rpr, colors["linkBlue"])


def _is_code_table(tbl: ET.Element) -> bool:
    rows = tbl.findall(f"{W}tr")
    if len(rows) != 1:
        return False
    cells = rows[0].findall(f"{W}tc")
    if len(cells) != 1:
        return False
    runs = list(cells[0].iter(f"{W}r"))
    if not runs:
        return False
    mono_chars = 0
    total_chars = 0
    for r in runs:
        txt = "".join(t.text or "" for t in r.iter(f"{W}t")).strip()
        if not txt:
            continue
        total_chars += len(txt)
        if _is_mono_run(r.find(f"{W}rPr")):
            mono_chars += len(txt)
    return total_chars > 20 and (mono_chars / total_chars) >= 0.70


def _style_table(tbl: ET.Element, spec: Dict) -> None:
    colors = spec["colors"]
    tcfg = spec["tables"]
    rows = tbl.findall(f"{W}tr")
    if not rows:
        return

    # 1x1 table -> either a code card or a callout card
    if len(rows) == 1 and len(rows[0].findall(f"{W}tc")) == 1:
        cell = rows[0].findall(f"{W}tc")[0]
        tcpr = _get_or_create(cell, f"{W}tcPr", insert_first=True)
        txt_lower = "".join(t.text or "" for t in cell.iter(f"{W}t")).strip().lower()
        if _is_code_table(tbl):
            _set_shading(tcpr, colors["codeCardBg"])
            _set_cell_borders(
                tcpr,
                top=(0.5, colors["tableRowBorder"]),
                bottom=(0.5, colors["tableRowBorder"]),
                left=(0.5, colors["tableRowBorder"]),
                right=(0.5, colors["tableRowBorder"]),
            )
            _set_cell_margins(tcpr, {"top": 8, "bottom": 8, "left": 10, "right": 10})
            for p in cell.findall(f"{W}p"):
                _style_paragraph_runs(p, spec, in_code_box=True)
            return

        # Callout box styling
        is_important = txt_lower.startswith(("important", "tip:", "warning:", "caution:"))
        ccfg = spec["callouts"]["important" if is_important else "scopeNote"]
        _set_shading(tcpr, ccfg["bg"])
        _set_cell_borders(
            tcpr,
            top=None,
            bottom=None,
            left=(ccfg["leftBorderPt"], ccfg["leftBorderColor"]),
            right=None,
        )
        _set_cell_margins(tcpr, {"top": 8, "bottom": 8, "left": 12, "right": 10})
        for p in cell.findall(f"{W}p"):
            _style_paragraph_runs(p, spec, in_table_body=True)
        return

    # 1-row, 2-col Executive Header Banner (from create_blog_docx_gdocs.py)
    if len(rows) == 1 and len(rows[0].findall(f"{W}tc")) == 2:
        for cell in rows[0].findall(f"{W}tc"):
            tcpr = _get_or_create(cell, f"{W}tcPr", insert_first=True)
            _set_shading(tcpr, colors["metaBannerBg"])
            _set_cell_borders(
                tcpr,
                top=(3.0, colors["primaryNavy"]),
                bottom=(1.0, colors["h2Border"]),
                left=None,
                right=None,
            )
            for p in cell.findall(f"{W}p"):
                _style_paragraph_runs(p, spec, in_table_body=True)
        return

    # Multi-row executive data table
    tbl_pr = _get_or_create(tbl, f"{W}tblPr", insert_first=True)
    tbl_b = _get_or_create(tbl_pr, f"{W}tblBorders")
    for side, val in (
        ("top", (1.5, colors["primaryNavy"])),
        ("bottom", (tcfg["outerBottomBorderPt"], colors["primaryNavy"])),
        ("left", None),
        ("right", None),
        ("insideH", (tcfg["rowBottomBorderPt"], colors["tableRowBorder"])),
        ("insideV", None),
    ):
        el = _get_or_create(tbl_b, f"{W}{side}")
        if val is None:
            el.set(f"{W}val", "none")
            el.set(f"{W}sz", "0")
            el.set(f"{W}color", "auto")
        else:
            el.set(f"{W}val", "single")
            el.set(f"{W}sz", _pt_to_eights(val[0]))
            el.set(f"{W}color", _hex(val[1]))

    n_rows = len(rows)
    for ri, tr in enumerate(rows):
        trpr = _get_or_create(tr, f"{W}trPr", insert_first=True)
        _get_or_create(trpr, f"{W}cantSplit")
        is_hdr = ri == 0
        if is_hdr:
            _get_or_create(trpr, f"{W}tblHeader")
        row_bg = (
            colors["tableHeaderBg"]
            if is_hdr
            else (colors["tableZebraOddBg"] if ri % 2 == 1 else colors["tableZebraEvenBg"])
        )
        bot_b = (
            (tcfg["headerBottomBorderPt"], colors["primaryNavy"])
            if is_hdr
            else (
                (tcfg["outerBottomBorderPt"], colors["primaryNavy"])
                if ri == n_rows - 1
                else (tcfg["rowBottomBorderPt"], colors["tableRowBorder"])
            )
        )
        pad = tcfg["headerPaddingPt"] if is_hdr else tcfg["bodyPaddingPt"]
        for cell in tr.findall(f"{W}tc"):
            tcpr = _get_or_create(cell, f"{W}tcPr", insert_first=True)
            _set_shading(tcpr, row_bg)
            _set_cell_borders(tcpr, top=None, bottom=bot_b, left=None, right=None)
            _set_cell_margins(tcpr, pad)
            for p in cell.findall(f"{W}p"):
                _style_paragraph_runs(p, spec, in_table_header=is_hdr, in_table_body=not is_hdr)


def _style_document_xml(xml_bytes: bytes, spec: Dict) -> bytes:
    _register_all_namespaces(xml_bytes)
    root = ET.fromstring(xml_bytes)
    body = root.find(f"{W}body")
    if body is None:
        return xml_bytes

    typo = spec["typography"]
    colors = spec["colors"]
    pstyle_to_hkey = {
        "title": "title",
        "subtitle": "subtitle",
        "heading1": "heading1",
        "heading2": "heading2",
        "heading3": "heading3",
        "heading4": "heading4",
    }

    for child in list(body):
        if child.tag == f"{W}tbl":
            _style_table(child, spec)
        elif child.tag == f"{W}p":
            ppr = child.find(f"{W}pPr")
            ps_val = ""
            if ppr is not None:
                ps_el = ppr.find(f"{W}pStyle")
                if ps_el is not None:
                    ps_val = (ps_el.get(f"{W}val") or "").strip().lower()
            hkey = pstyle_to_hkey.get(ps_val)
            txt = _para_plain_text(child)

            if hkey:
                ppr = _get_or_create(child, f"{W}pPr", insert_first=True)
                cfg = typo[hkey]
                if hkey in ("title", "heading1", "heading2", "heading3", "heading4"):
                    _get_or_create(ppr, f"{W}keepNext")
                    _get_or_create(ppr, f"{W}keepLines")
                if "bottomBorderPt" in cfg:
                    _set_pbdr_bottom(ppr, cfg["bottomBorderPt"], cfg["bottomBorderColor"], space_pt=5)
                _style_paragraph_runs(child, spec, heading_key=hkey)
            elif txt.startswith(("Series:", "Contributors:")):
                ppr = _get_or_create(child, f"{W}pPr", insert_first=True)
                mb = spec["callouts"]["metaBanner"]
                _set_shading(ppr, mb["bg"])
                _set_pbdr_left(ppr, mb["leftBorderPt"], mb["leftBorderColor"], space_pt=10)
                _style_paragraph_runs(child, spec)
            elif ppr is not None and ppr.find(f"{W}shd") is not None:
                # Paragraph-level shaded callout (like WS4 Important/Scope note)
                fv = (ppr.find(f"{W}shd").get(f"{W}fill") or "").lower()
                if fv in LEGACY_CALLOUT_BGS:
                    is_imp = txt.lower().startswith(("important:", "tip:", "warning:", "caution:"))
                    ccfg = spec["callouts"]["important" if is_imp else "scopeNote"]
                    _set_shading(ppr, ccfg["bg"])
                    _set_pbdr_left(ppr, ccfg["leftBorderPt"], ccfg["leftBorderColor"], space_pt=10)
                _style_paragraph_runs(child, spec)
            else:
                _style_paragraph_runs(child, spec)

    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def apply_executive_navy_style(docx_path: Path, spec: Optional[Dict] = None) -> Dict[str, int]:
    """Losslessly apply canonical Executive Navy Slate styling to `docx_path` in place."""
    docx_path = Path(docx_path)
    if not docx_path.is_file():
        raise FileNotFoundError(f"Missing DOCX file: {docx_path}")
    if spec is None:
        spec = load_style_spec()

    fd, tmp_name = tempfile.mkstemp(suffix=".docx", dir="/tmp")
    os.close(fd)
    stats = {"tables": 0, "media": 0, "stylesUpdated": 0}
    try:
        with zipfile.ZipFile(docx_path, "r") as zin, zipfile.ZipFile(
            tmp_name, "w", compression=zipfile.ZIP_DEFLATED
        ) as zout:
            for info in zin.infolist():
                data = zin.read(info.filename)
                if info.filename.startswith("word/media/"):
                    stats["media"] += 1
                elif info.filename == "word/styles.xml":
                    data = _style_styles_xml(data, spec)
                    stats["stylesUpdated"] = 1
                elif info.filename == "word/theme/theme1.xml":
                    data = _style_theme_xml(data, spec)
                elif info.filename == "word/document.xml":
                    data = _style_document_xml(data, spec)
                    stats["tables"] = data.count(b"<w:tbl>") + data.count(b"<w:tbl ")
                zout.writestr(info, data)
        # Validate resulting archive XML before replacing
        with zipfile.ZipFile(tmp_name, "r") as zchk:
            ET.fromstring(zchk.read("word/document.xml"))
            if "word/styles.xml" in zchk.namelist():
                ET.fromstring(zchk.read("word/styles.xml"))
        shutil.move(tmp_name, str(docx_path))
    finally:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)
    return stats


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Apply canonical Executive Navy Slate style to Word (.docx) files.")
    ap.add_argument("paths", nargs="*", help="Specific .docx files to style")
    ap.add_argument("--all", action="store_true", help="Style all docs/word/*.docx files")
    args = ap.parse_args(argv)

    targets: List[Path] = []
    if args.all:
        targets.extend(sorted(WORD_DIR.glob("*.docx")))
    targets.extend(Path(p) for p in args.paths)
    if not targets:
        ap.error("Specify --all or at least one .docx path.")

    spec = load_style_spec()
    for p in targets:
        st = apply_executive_navy_style(p, spec=spec)
        print(f"Styled {p.name:62s} | {p.stat().st_size:,} B | media={st['media']:2d} | tbls={st['tables']:2d}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
