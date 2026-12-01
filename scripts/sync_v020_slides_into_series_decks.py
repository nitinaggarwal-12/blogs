#!/usr/bin/env python3
"""
Deterministic, idempotent Pure-Stdlib OOXML splicer that adds the 2 new v0.2.0 native
architecture slides (Slide A: Use Case & 4-Layer Disaggregated Brain; Slide B: Session,
Memory Bank & 4-Engine Database Portability Matrix) across ALL 10 Series Slide Decks:

  - Lean Visual Decks (`slides/ws{1..5}-12slide-visual-deck.pptx`):
      WS1: 10 -> 12 slides (A=S04, B=S08; diagrams at S05, S06)
      WS2:  8 -> 10 slides (A=S03, B=S08; diagrams at S04, S05, S06)
      WS3:  7 ->  9 slides (A=S03, B=S07; diagrams at S04, S05)
      WS4:  9 -> 11 slides (A=S03, B=S08; diagrams at S04, S05, S06)
      WS5:  9 -> 11 slides (A=S03, B=S08; diagrams at S04, S05, S06)

  - Executive Narrative Decks (`slides/ws1-executive-architecture-11slide-deck.pptx`,
    `slides/ws{2..5}-executive-architecture-10slide-deck.pptx`):
      WS1_EXEC: 11 -> 13 slides (A=S05, B=S09; diagrams at S06, S07)
      WS2_EXEC: 10 -> 12 slides (A=S04, B=S09; diagrams at S05, S06, S07)
      WS3_EXEC: 10 -> 12 slides (A=S04, B=S09; diagrams at S05, S06)
      WS4_EXEC: 10 -> 12 slides (A=S04, B=S09; diagrams at S05, S06)
      WS5_EXEC: 10 -> 12 slides (A=S04, B=S09; diagrams at S05, S06, S07)

Uses 100% pure Python stdlib `xml.etree.ElementTree` (zero external pip dependencies).
"""
from __future__ import annotations

import os
import posixpath
import re
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
SLIDES_DIR = ROOT_DIR / "slides"
DONOR_PPTX = SLIDES_DIR / "_v020_drafts" / "v020_slides_donors.pptx"
BACKUP_DIR = Path(
    str(Path.home() / ".gemini/jetski/brain")
    + "/2c7fde92-72d4-42ed-90f2-9fb2672c3870/scratch/pre_v020_slide_expansion_backups"
)

NS = {
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
    "ct": "http://schemas.openxmlformats.org/package/2006/content-types",
    "ep": "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties",
    "vt": "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes",
}

for _pfx, _uri in (
    ("p", NS["p"]),
    ("a", NS["a"]),
    ("r", NS["r"]),
    ("ep", NS["ep"]),
    ("vt", NS["vt"]),
):
    ET.register_namespace(_pfx, _uri)

REL_SLIDE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide"
REL_NOTES = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide"
REL_LAYOUT = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout"
REL_NOTES_MASTER = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesMaster"
CT_SLIDE = "application/vnd.openxmlformats-officedocument.presentationml.slide+xml"
CT_NOTES = "application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"


def _xml_bytes(root: ET.Element, default_ns: Optional[str] = None) -> bytes:
    if default_ns:
        ET.register_namespace("", default_ns)
    out = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    if default_ns:
        ET.register_namespace("p", NS["p"])
    return out


def _norm_target(base_part: str, rel_target: str) -> str:
    return posixpath.normpath(posixpath.join(posixpath.dirname(base_part), rel_target))


def _slide_count(pptx_path: Path) -> int:
    with zipfile.ZipFile(pptx_path, "r") as zf:
        return sum(1 for n in zf.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n))


def _ensure_pre_expansion_backup(live_path: Path, expected_pre_n: int, expected_post_n: int) -> Path:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    bak = BACKUP_DIR / live_path.name
    if bak.is_file() and _slide_count(bak) == expected_pre_n:
        return bak
    cur_n = _slide_count(live_path)
    if cur_n != expected_pre_n:
        raise RuntimeError(
            f"Cannot snapshot pre-expansion backup of {live_path.name}: "
            f"expected {expected_pre_n} slides (or existing backup), found {cur_n} (post={expected_post_n})"
        )
    shutil.copy2(live_path, bak)
    return bak


def _patch_slide_xml(
    xml_bytes: bytes,
    new_idx: int,
    total: int,
    pad_footer: bool,
    replacements: Dict[str, str],
) -> bytes:
    root = ET.fromstring(xml_bytes)

    # 1. Text replacements
    for el in root.findall(".//a:t", NS):
        txt = el.text
        if not txt:
            continue
        if txt in replacements:
            txt = replacements[txt]
            el.text = txt
        else:
            for k, v in replacements.items():
                if k in txt:
                    txt = txt.replace(k, v)
                    el.text = txt

    # 2. Unique cNvPr IDs >= 1 across the slide XML
    next_id = 1
    for el in root.iter():
        if el.tag.endswith("}cNvPr") or el.tag == "cNvPr":
            el.set("id", str(next_id))
            for attr in ("descr", "name", "title"):
                val = el.get(attr)
                if val and ("/usr/local/google/home/" in val or "nitinagga" in val.lower()):
                    el.set(attr, "Verified commercial SaaS UI capture")
            next_id += 1

    # 3. Ensure strictly positive OOXML table row heights (zero h="0")
    for tr in root.findall(".//a:tbl/a:tr", NS):
        h_val = int(tr.get("h", "0") or "0")
        if h_val <= 0:
            tr.set("h", "457200")

    # 4. Rewrite diagram `[Slide XX/YY` and bottom `X / Y` footers
    for sp in root.findall(".//p:sp", NS):
        off = sp.find(".//a:xfrm/a:off", NS)
        y_emu = int(off.get("y", "0")) if off is not None else 0
        for t_el in sp.findall(".//a:t", NS):
            tv = t_el.text or ""
            if not tv:
                continue
            if "[Slide " in tv and re.search(r"\[Slide\s+\d+/\d+", tv):
                t_el.text = re.sub(
                    r"\[Slide\s+\d+/\d+",
                    f"[Slide {new_idx:02d}/{total:02d}",
                    tv,
                )
            elif y_emu >= 5800000 and re.fullmatch(r"\d{1,2}\s*/\s*\d{1,2}", tv.strip()):
                t_el.text = (
                    f"{new_idx:02d} / {total:02d}"
                    if (pad_footer and total >= 10)
                    else f"{new_idx} / {total}"
                )

    return _xml_bytes(root)


def _patch_notes_xml(xml_bytes: bytes, new_idx: int, total: int) -> bytes:
    root = ET.fromstring(xml_bytes)
    next_id = 1
    for el in root.iter():
        if el.tag.endswith("}cNvPr") or el.tag == "cNvPr":
            el.set("id", str(next_id))
            for attr in ("descr", "name", "title"):
                val = el.get(attr)
                if val and ("/usr/local/google/home/" in val or "nitinagga" in val.lower()):
                    el.set(attr, "Verified commercial SaaS UI capture")
            next_id += 1
    for el in root.findall(".//a:t", NS):
        if el.text and "[Slide " in el.text:
            el.text = re.sub(r"\[Slide\s+\d+/\d+", f"[Slide {new_idx:02d}/{total:02d}", el.text)
    return _xml_bytes(root)


def assemble_deck_stdlib(
    base_pptx: Path,
    out_pptx: Path,
    donors: Dict[str, Path],
    slot_plan: List[Tuple[str, int]],
    pad_footer: bool,
    global_replacements: Optional[Dict[str, str]] = None,
    per_slide_replacements: Optional[Dict[int, Dict[str, str]]] = None,
) -> Tuple[int, int]:
    total = len(slot_plan)
    zips: Dict[str, zipfile.ZipFile] = {"BASE": zipfile.ZipFile(base_pptx, "r")}
    try:
        for dkey, dpath in donors.items():
            zips[dkey] = zipfile.ZipFile(dpath, "r")
        base_z = zips["BASE"]

        out_parts: Dict[str, bytes] = {}
        media_needed: set[str] = set()
        extra_media: Dict[str, bytes] = {}

        skip_pats = (
            r"^ppt/slides/slide\d+\.xml$",
            r"^ppt/slides/_rels/slide\d+\.xml\.rels$",
            r"^ppt/notesSlides/notesSlide\d+\.xml$",
            r"^ppt/notesSlides/_rels/notesSlide\d+\.xml\.rels$",
            r"^ppt/media/",
            r"^ppt/presentation\.xml$",
            r"^ppt/_rels/presentation\.xml\.rels$",
            r"^\[Content_Types\]\.xml$",
            r"^docProps/app\.xml$",
        )
        for name in base_z.namelist():
            if any(re.match(p, name) for p in skip_pats):
                continue
            data = base_z.read(name)
            out_parts[name] = data
            if name.endswith(".rels"):
                try:
                    rr = ET.fromstring(data)
                    owner = name.replace("/_rels/", "/").removesuffix(".rels")
                    for rel in rr.findall("rel:Relationship", NS):
                        if rel.get("TargetMode") == "External":
                            continue
                        t = rel.get("Target", "")
                        if "media/" in t:
                            media_needed.add(_norm_target(owner, t))
                except Exception:
                    pass

        existing_media = {posixpath.basename(n) for n in base_z.namelist() if n.startswith("ppt/media/")}

        base_layout_target = "../slideLayouts/slideLayout1.xml"
        if "ppt/slides/_rels/slide1.xml.rels" in base_z.namelist():
            r1 = ET.fromstring(base_z.read("ppt/slides/_rels/slide1.xml.rels"))
            for rel in r1.findall("rel:Relationship", NS):
                if rel.get("Type") == REL_LAYOUT:
                    base_layout_target = rel.get("Target", base_layout_target)
                    break

        base_notes_master_target: Optional[str] = None
        if "ppt/notesSlides/_rels/notesSlide1.xml.rels" in base_z.namelist():
            nr1 = ET.fromstring(base_z.read("ppt/notesSlides/_rels/notesSlide1.xml.rels"))
            for rel in nr1.findall("rel:Relationship", NS):
                if rel.get("Type") == REL_NOTES_MASTER:
                    base_notes_master_target = rel.get("Target")
                    break

        for new_i, (src_key, old_i) in enumerate(slot_plan, 1):
            dz = zips[src_key]
            is_donor = src_key != "BASE"
            s_old = f"ppt/slides/slide{old_i}.xml"
            s_old_rels = f"ppt/slides/_rels/slide{old_i}.xml.rels"

            repls = dict(global_replacements or {})
            if per_slide_replacements and new_i in per_slide_replacements:
                repls.update(per_slide_replacements[new_i])

            out_parts[f"ppt/slides/slide{new_i}.xml"] = _patch_slide_xml(
                dz.read(s_old), new_i, total, pad_footer, repls
            )

            old_notes: Optional[str] = None
            rels_root = ET.fromstring(dz.read(s_old_rels))
            for rel in list(rels_root.findall("rel:Relationship", NS)):
                rtype = rel.get("Type", "")
                tmode = rel.get("TargetMode", "")
                target = rel.get("Target", "")
                if tmode == "External":
                    continue
                if rtype == REL_LAYOUT:
                    rel.set("Target", base_layout_target)
                elif rtype == REL_NOTES or "notesSlides/" in target:
                    old_notes = _norm_target(s_old, target)
                    rel.set("Target", f"../notesSlides/notesSlide{new_i}.xml")
                elif "media/" in target:
                    full_m = _norm_target(s_old, target)
                    if is_donor:
                        base_m = f"spliced_{src_key.lower()}_s{old_i}_{posixpath.basename(full_m)}"
                        while base_m in existing_media:
                            base_m = f"x_{base_m}"
                        existing_media.add(base_m)
                        dest_m = f"ppt/media/{base_m}"
                        extra_media[dest_m] = dz.read(full_m)
                        rel.set("Target", f"../media/{base_m}")
                    else:
                        media_needed.add(full_m)

            out_parts[f"ppt/slides/_rels/slide{new_i}.xml.rels"] = _xml_bytes(rels_root, NS["rel"])

            if old_notes is None:
                old_notes = f"ppt/notesSlides/notesSlide{old_i}.xml"
            old_notes_rels = f"ppt/notesSlides/_rels/{posixpath.basename(old_notes)}.rels"
            if old_notes in dz.namelist():
                out_parts[f"ppt/notesSlides/notesSlide{new_i}.xml"] = _patch_notes_xml(
                    dz.read(old_notes), new_i, total
                )
            if old_notes_rels in dz.namelist():
                nrr = ET.fromstring(dz.read(old_notes_rels))
                for rel in list(nrr.findall("rel:Relationship", NS)):
                    if rel.get("Type") == REL_SLIDE or "slides/slide" in rel.get("Target", ""):
                        rel.set("Target", f"../slides/slide{new_i}.xml")
                    elif rel.get("Type") == REL_NOTES_MASTER:
                        if base_notes_master_target:
                            rel.set("Target", base_notes_master_target)
                        else:
                            nrr.remove(rel)
                out_parts[f"ppt/notesSlides/_rels/notesSlide{new_i}.xml.rels"] = _xml_bytes(nrr, NS["rel"])

        for mp in sorted(media_needed):
            if mp in base_z.namelist():
                out_parts[mp] = base_z.read(mp)
        for mp, mb in extra_media.items():
            out_parts[mp] = mb

        # Rebuild presentation.xml.rels + presentation.xml
        pres_rels = ET.fromstring(base_z.read("ppt/_rels/presentation.xml.rels"))
        used_rids: set[int] = set()
        for rel in list(pres_rels.findall("rel:Relationship", NS)):
            if rel.get("Type") == REL_SLIDE or re.match(r"^slides/slide\d+\.xml$", rel.get("Target", "")):
                pres_rels.remove(rel)
            else:
                m = re.fullmatch(r"rId(\d+)", rel.get("Id", ""))
                if m:
                    used_rids.add(int(m.group(1)))
        next_rid = max(used_rids, default=0) + 1
        slide_rids: List[str] = []
        for new_i in range(1, total + 1):
            rid = f"rId{next_rid}"
            next_rid += 1
            slide_rids.append(rid)
            ET.SubElement(
                pres_rels,
                f"{{{NS['rel']}}}Relationship",
                Id=rid,
                Type=REL_SLIDE,
                Target=f"slides/slide{new_i}.xml",
            )
        out_parts["ppt/_rels/presentation.xml.rels"] = _xml_bytes(pres_rels, NS["rel"])

        pres_root = ET.fromstring(base_z.read("ppt/presentation.xml"))
        sld_id_lst = pres_root.find("p:sldIdLst", NS)
        assert sld_id_lst is not None
        for ch in list(sld_id_lst):
            sld_id_lst.remove(ch)
        for offset, rid in enumerate(slide_rids):
            el = ET.SubElement(sld_id_lst, f"{{{NS['p']}}}sldId")
            el.set("id", str(256 + offset))
            el.set(f"{{{NS['r']}}}id", rid)
        out_parts["ppt/presentation.xml"] = _xml_bytes(pres_root)

        # Rebuild [Content_Types].xml
        ct_root = ET.fromstring(base_z.read("[Content_Types].xml"))
        for ov in list(ct_root.findall("ct:Override", NS)):
            pn = ov.get("PartName", "")
            if re.match(r"^/ppt/slides/slide\d+\.xml$", pn) or re.match(r"^/ppt/notesSlides/notesSlide\d+\.xml$", pn):
                ct_root.remove(ov)
        existing_exts = {d.get("Extension", "").lower() for d in ct_root.findall("ct:Default", NS)}
        for ext, ctype in (("png", "image/png"), ("jpg", "image/jpeg"), ("jpeg", "image/jpeg")):
            if ext not in existing_exts and any(k.lower().endswith(f".{ext}") for k in out_parts):
                ET.SubElement(ct_root, f"{{{NS['ct']}}}Default", Extension=ext, ContentType=ctype)
        for new_i in range(1, total + 1):
            ET.SubElement(ct_root, f"{{{NS['ct']}}}Override", PartName=f"/ppt/slides/slide{new_i}.xml", ContentType=CT_SLIDE)
            if f"ppt/notesSlides/notesSlide{new_i}.xml" in out_parts:
                ET.SubElement(ct_root, f"{{{NS['ct']}}}Override", PartName=f"/ppt/notesSlides/notesSlide{new_i}.xml", ContentType=CT_NOTES)
        out_parts["[Content_Types].xml"] = _xml_bytes(ct_root, NS["ct"])

        if "docProps/app.xml" in base_z.namelist():
            app_root = ET.fromstring(base_z.read("docProps/app.xml"))
            for tag in ("ep:Slides", "ep:Notes"):
                el = app_root.find(tag, NS)
                if el is not None:
                    el.text = str(total)
            out_parts["docProps/app.xml"] = _xml_bytes(app_root)

        tmp = out_pptx.with_suffix(".pptx.tmp")
        with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as oz:
            for k in sorted(out_parts.keys()):
                oz.writestr(k, out_parts[k])
        os.replace(tmp, out_pptx)
        return total, out_pptx.stat().st_size
    finally:
        for z in zips.values():
            z.close()


DECK_PLANS: List[Dict] = [
    # --- 5 Lean Visual Decks ---
    {
        "key": "WS1",
        "path": SLIDES_DIR / "ws1-12slide-visual-deck.pptx",
        "pre_n": 10,
        "post_n": 12,
        "pad_footer": False,
        "slot_plan": [
            ("BASE", 1), ("BASE", 2), ("BASE", 3),
            ("V020", 1),  # S04: Slide A
            ("BASE", 4), ("BASE", 5), ("BASE", 6),
            ("V020", 2),  # S08: Slide B
            ("BASE", 7), ("BASE", 8), ("BASE", 9), ("BASE", 10),
        ],
        "global_repls": {},
        "per_slide_repls": {},
    },
    {
        "key": "WS2",
        "path": SLIDES_DIR / "ws2-12slide-visual-deck.pptx",
        "pre_n": 8,
        "post_n": 10,
        "pad_footer": False,
        "slot_plan": [
            ("BASE", 1), ("BASE", 2),
            ("V020", 3),  # S03: Slide A
            ("BASE", 3), ("BASE", 4), ("BASE", 5), ("BASE", 6),
            ("V020", 4),  # S08: Slide B
            ("BASE", 7), ("BASE", 8),
        ],
        "global_repls": {},
        "per_slide_repls": {},
    },
    {
        "key": "WS3",
        "path": SLIDES_DIR / "ws3-12slide-visual-deck.pptx",
        "pre_n": 7,
        "post_n": 9,
        "pad_footer": False,
        "slot_plan": [
            ("BASE", 1), ("BASE", 2),
            ("V020", 5),  # S03: Slide A
            ("BASE", 3), ("BASE", 4), ("BASE", 5),
            ("V020", 6),  # S07: Slide B
            ("BASE", 6), ("BASE", 7),
        ],
        "global_repls": {},
        "per_slide_repls": {},
    },
    {
        "key": "WS4",
        "path": SLIDES_DIR / "ws4-12slide-visual-deck.pptx",
        "pre_n": 9,
        "post_n": 11,
        "pad_footer": False,
        "slot_plan": [
            ("BASE", 1), ("BASE", 2),
            ("V020", 7),  # S03: Slide A
            ("BASE", 3), ("BASE", 4), ("BASE", 5), ("BASE", 6),
            ("V020", 8),  # S08: Slide B
            ("BASE", 7), ("BASE", 8), ("BASE", 9),
        ],
        "global_repls": {},
        "per_slide_repls": {},
    },
    {
        "key": "WS5",
        "path": SLIDES_DIR / "ws5-12slide-visual-deck.pptx",
        "pre_n": 9,
        "post_n": 11,
        "pad_footer": False,
        "slot_plan": [
            ("BASE", 1), ("BASE", 2),
            ("V020", 9),   # S03: Slide A
            ("BASE", 3), ("BASE", 4), ("BASE", 5), ("BASE", 6),
            ("V020", 10),  # S08: Slide B
            ("BASE", 7), ("BASE", 8), ("BASE", 9),
        ],
        "global_repls": {},
        "per_slide_repls": {},
    },
    # --- 5 Executive Narrative Decks ---
    {
        "key": "WS1_EXEC",
        "path": SLIDES_DIR / "ws1-executive-architecture-11slide-deck.pptx",
        "pre_n": 11,
        "post_n": 13,
        "pad_footer": True,
        "slot_plan": [
            ("BASE", 1), ("BASE", 2), ("BASE", 3), ("BASE", 4),
            ("V020", 11),  # S05: Slide A
            ("BASE", 5), ("BASE", 6), ("BASE", 7),
            ("V020", 12),  # S09: Slide B
            ("BASE", 8), ("BASE", 9), ("BASE", 10), ("BASE", 11),
        ],
        "global_repls": {
            "BLOG 1 OF 5": "PART 1 OF 5",
            "BLOG 1:": "PART 1:",
        },
        "per_slide_repls": {
            1: {
                "SLIDES 09–11": "SLIDES 11–13",
                "SLIDES 07–08": "SLIDES 08–10",
                "SLIDES 05–06": "SLIDES 06–07",
                "(Slides 05–06)": "(Slides 06–07)",
                "SLIDES 03–04": "SLIDES 03–05",
            },
        },
    },
    {
        "key": "WS2_EXEC",
        "path": SLIDES_DIR / "ws2-executive-architecture-10slide-deck.pptx",
        "pre_n": 10,
        "post_n": 12,
        "pad_footer": True,
        "slot_plan": [
            ("BASE", 1), ("BASE", 2), ("BASE", 3),
            ("V020", 13),  # S04: Slide A
            ("BASE", 4), ("BASE", 5), ("BASE", 6), ("BASE", 7),
            ("V020", 14),  # S09: Slide B
            ("BASE", 8), ("BASE", 9), ("BASE", 10),
        ],
        "global_repls": {
            "BLOG 2 OF 5": "PART 2 OF 5",
            "BLOG 2:": "PART 2:",
        },
        "per_slide_repls": {
            1: {
                "SLIDES 09–10": "SLIDES 11–12",
                "SLIDES 07–08": "SLIDES 08–10",
                "SLIDES 04–06": "SLIDES 05–07",
                "SLIDE 03": "SLIDES 03–04",
            },
        },
    },
    {
        "key": "WS3_EXEC",
        "path": SLIDES_DIR / "ws3-executive-architecture-10slide-deck.pptx",
        "pre_n": 10,
        "post_n": 12,
        "pad_footer": True,
        "slot_plan": [
            ("BASE", 1), ("BASE", 2), ("BASE", 3),
            ("V020", 15),  # S04: Slide A
            ("BASE", 4), ("BASE", 5), ("BASE", 6), ("BASE", 7),
            ("V020", 16),  # S09: Slide B
            ("BASE", 8), ("BASE", 9), ("BASE", 10),
        ],
        "global_repls": {
            "BLOG 3 OF 5": "PART 3 OF 5",
            "BLOG 3:": "PART 3:",
        },
        "per_slide_repls": {
            1: {
                "SLIDES 08–10": "SLIDES 10–12",
                "SLIDES 06–07": "SLIDES 07–09",
                "SLIDES 04–05": "SLIDES 05–06",
                "SLIDE 03": "SLIDES 03–04",
            },
        },
    },
    {
        "key": "WS4_EXEC",
        "path": SLIDES_DIR / "ws4-executive-architecture-10slide-deck.pptx",
        "pre_n": 10,
        "post_n": 12,
        "pad_footer": True,
        "slot_plan": [
            ("BASE", 1), ("BASE", 2), ("BASE", 3),
            ("V020", 17),  # S04: Slide A
            ("BASE", 4), ("BASE", 5), ("BASE", 6), ("BASE", 7),
            ("V020", 18),  # S09: Slide B
            ("BASE", 8), ("BASE", 9), ("BASE", 10),
        ],
        "global_repls": {
            "BLOG 4 OF 5": "PART 4 OF 5",
            "BLOG 4:": "PART 4:",
        },
        "per_slide_repls": {
            1: {
                "SLIDES 08–10": "SLIDES 10–12",
                "SLIDES 06–07": "SLIDES 07–09",
                "SLIDES 04–05": "SLIDES 05–06",
                "SLIDE 03": "SLIDES 03–04",
            },
        },
    },
    {
        "key": "WS5_EXEC",
        "path": SLIDES_DIR / "ws5-executive-architecture-10slide-deck.pptx",
        "pre_n": 10,
        "post_n": 12,
        "pad_footer": True,
        "slot_plan": [
            ("BASE", 1), ("BASE", 2), ("BASE", 3),
            ("V020", 19),  # S04: Slide A
            ("BASE", 4), ("BASE", 5), ("BASE", 6), ("BASE", 7),
            ("V020", 20),  # S09: Slide B
            ("BASE", 8), ("BASE", 9), ("BASE", 10),
        ],
        "global_repls": {
            "BLOG 5 OF 5": "PART 5 OF 5",
            "BLOG 5:": "PART 5:",
        },
        "per_slide_repls": {
            1: {
                "SLIDES 09–10": "SLIDES 11–12",
                "SLIDE 08": "SLIDE 10",
                "SLIDE 07": "SLIDES 08–09",
                "SLIDES 04–06": "SLIDES 05–07",
                "SLIDES 02–03": "SLIDES 02–04",
            },
        },
    },
]


def main() -> int:
    if not DONOR_PPTX.is_file():
        raise FileNotFoundError(
            f"Run `node scripts/build_v020_new_slides_donors.mjs` first; missing {DONOR_PPTX}"
        )
    proto_only = "--prototype-ws2-only" in sys.argv[1:]
    keep_drafts = "--keep-drafts" in sys.argv[1:] or proto_only

    # Snapshot ALL 10 pre-expansion backups upfront before mutating any file
    for spec in DECK_PLANS:
        _ensure_pre_expansion_backup(spec["path"], spec["pre_n"], spec["post_n"])

    targets = [s for s in DECK_PLANS if s["key"] in ("WS2", "WS2_EXEC")] if proto_only else DECK_PLANS
    for spec in targets:
        bak_p = BACKUP_DIR / spec["path"].name
        n, sz = assemble_deck_stdlib(
            base_pptx=bak_p,
            out_pptx=spec["path"],
            donors={"V020": DONOR_PPTX},
            slot_plan=spec["slot_plan"],
            pad_footer=spec["pad_footer"],
            global_replacements=spec["global_repls"],
            per_slide_replacements=spec["per_slide_repls"],
        )
        assert n == spec["post_n"], f"{spec['key']} produced {n} slides != {spec['post_n']}"
        print(
            f"✅ Synced {spec['key']:8s} ({spec['pre_n']} -> {n} slides, {sz:,} B) -> {spec['path'].name}"
        )

    if not keep_drafts and DONOR_PPTX.parent.exists():
        shutil.rmtree(DONOR_PPTX.parent)
        print("🧹 Removed temporary slides/_v020_drafts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
