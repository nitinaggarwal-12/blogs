#!/usr/bin/env python3
"""
Unified 3-Target Canonical Diagram Compiler for Create Blog1 (1600x900 @ 7620 EMU/px).

Direct pure-stdlib Python 3.11+ port of `scripts/lib/diagram_spec_compiler.mjs` so every
generated Create Blog1 diagram shares the EXACT visual language, typography, airy Google
Cloudstyle palette, subtle shadows, orthogonal elbow routing, official multi-color GCP SVG
icons, and native DrawingML editable PPTX slides as `WS1`–`WS5`.

Emits from a SINGLE declarative `spec` dict:
  1. Validated Draw.io `.drawio` XML (`parent="1"`, absolute coords, `pic_icon_*` vector SVGs,
     `container=1;collapsible=0;pointerEvents=0`, `#595959` orthogonal elbows, zero `flowAnimation=1`)
  2. Standalone Vector `.svg` (`viewBox="0 0 1600 900"`, `#FFFFFF` airy background, `feDropShadow`,
     embedded inline multi-color GCP SVG `<svg>` vectors, deterministic pixel-width wrapping)
  3. Native Editable DrawingML `ppt/slides/slideN.xml` (`12192000x6858000 EMU`, `pic=0`,
     zero `h="0"`, real vector connectors + clickable `Edit in Draw.io ↗` footer)
  4. Fail-closed geometry validator (`validate_spec_geometry`) checking bounds, bbox overlap,
     text horizontal fit, missing edge endpoints, and vertex/edge/icon metrics.
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import re
import urllib.parse
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as _sax_escape

CANVAS_W = 1600
CANVAS_H = 900
EMU_PER_PX = 7620       # 12,192,000 / 1600 = 7620; 6,858,000 / 900 = 7620
MIN_CUSTGEOM_EMU = 91440

PLANE_PALETTE: Dict[str, Dict[str, str]] = {
    "CONTROL": {"bg": "#E8F0FE", "border": "#8AB4F8", "text": "#174EA6", "zoneStroke": "#93C5FD"},
    "COMPUTE": {"bg": "#E6F4EA", "border": "#81C995", "text": "#137333", "zoneStroke": "#6EE7B7"},
    "DATA":    {"bg": "#FEF7E0", "border": "#FCD34D", "text": "#B06000", "zoneStroke": "#FCD34D"},
    "SECURITY":{"bg": "#FCE8E6", "border": "#F28B82", "text": "#A50E0E", "zoneStroke": "#F28B82"},
    "ASYNC":   {"bg": "#F3E8FD", "border": "#C4B5FD", "text": "#6B21A8", "zoneStroke": "#C4B5FD"},
}

ROOT_DIR = Path(__file__).resolve().parent.parent
ICONS_JSON_PATH = ROOT_DIR / "data" / "gcp_svg_icons.json"
_ICONS_CACHE: Optional[Dict[str, Dict[str, str]]] = None


def load_gcp_icons() -> Dict[str, Dict[str, str]]:
    global _ICONS_CACHE
    if _ICONS_CACHE is None:
        if ICONS_JSON_PATH.is_file():
            raw = json.loads(ICONS_JSON_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                _ICONS_CACHE = raw
            else:
                _ICONS_CACHE = {}
        else:
            _ICONS_CACHE = {}
    return _ICONS_CACHE


def esc_xml(s: Any) -> str:
    return _sax_escape(str(s if s is not None else ""), {'"': "&quot;", "'": "&apos;"})


def esc_html(s: Any) -> str:
    return (
        str(s if s is not None else "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def strip_md(text: Any) -> str:
    s = str(text if text is not None else "")
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
    s = re.sub(r"__([^_]+)__", r"\1", s)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    # Remove literal emoji surrogates / glyphs matching WS1 zero-emoji policy
    s = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u26FF\u2700-\u27BF\uFE0F]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def hex6(color: Optional[str], fallback: str = "202124") -> str:
    c = str(color or "").strip().lstrip("#")
    if len(c) == 3 and re.fullmatch(r"[0-9a-fA-F]{3}", c):
        return (c[0] * 2 + c[1] * 2 + c[2] * 2).upper()
    if re.fullmatch(r"[0-9a-fA-F]{6}", c):
        return c.upper()
    return fallback


def est_text_width_px(text: str, font_size: float, bold: bool = False, mono: bool = False) -> float:
    """Deterministic Arial / Roboto Mono average pixel-width estimator (zero silent slicing)."""
    if not text:
        return 0.0
    if mono:
        return len(text) * font_size * 0.61
    # Weighted char table approximates Arial/Helvetica width far closer than flat constant
    narrow = sum(1 for c in text if c in "ijlI1.,;:'|!()[] ")
    wide = sum(1 for c in text if c in "MWmw@#%&")
    caps = sum(1 for c in text if c.isupper() and c not in "IJMW")
    other = len(text) - narrow - wide - caps
    base = narrow * 0.31 + other * 0.53 + caps * 0.69 + wide * 0.82
    return base * font_size * (1.07 if bold else 1.0)


def _break_long_token_px(tok: str, max_width_px: float, font_size: float, *, bold: bool, mono: bool) -> List[str]:
    """Splits an ultra-long identifier/URL at `_`, `/`, `-`, `.`, `:` so no line overflows its box."""
    parts: List[str] = []
    rem = tok
    while rem and est_text_width_px(rem, font_size, bold=bold, mono=mono) > max_width_px and len(rem) > 4:
        est = max(1.0, est_text_width_px(rem, font_size, bold=bold, mono=mono))
        guess = max(3, min(len(rem) - 1, int(len(rem) * (max_width_px / est))))
        while guess > 3 and est_text_width_px(rem[:guess], font_size, bold=bold, mono=mono) > max_width_px:
            guess -= 1
        while guess < len(rem) - 1 and est_text_width_px(rem[: guess + 1], font_size, bold=bold, mono=mono) <= max_width_px:
            guess += 1
        # Prefer natural identifier break near right margin (_, /, -, ., :, =)
        best_sep = -1
        for k in range(guess, max(2, int(guess * 0.45)), -1):
            if rem[k - 1] in "_/-.:=,&?":
                best_sep = k
                break
        cut = best_sep if best_sep > 0 else guess
        parts.append(rem[:cut])
        rem = rem[cut:]
    if rem:
        parts.append(rem)
    return parts


def wrap_px(
    text: str,
    max_width_px: float,
    font_size: float,
    bold: bool = False,
    mono: bool = False,
    max_lines: int = 8,
    ellipsis_last: bool = True,
) -> List[str]:
    """Word-wrap text strictly to `max_width_px`, breaking long identifiers safely at delimiters."""
    clean = strip_md(text)
    if not clean:
        return []
    raw_words = clean.split()
    # Keep a leading bullet/sign attached to the following token so `•` is never orphaned alone on line 1
    words: List[str] = []
    i = 0
    while i < len(raw_words):
        if raw_words[i] in ("•", "-", "+") and i + 1 < len(raw_words) and i == 0:
            words.append(f"{raw_words[i]} {raw_words[i + 1]}")
            i += 2
        else:
            words.append(raw_words[i])
            i += 1
    # Expand any single word wider than max_width_px into clean delimiter-broken pieces
    tokens: List[Tuple[str, bool]] = []
    for w in words:
        if est_text_width_px(w, font_size, bold=bold, mono=mono) > max_width_px:
            for pi, piece in enumerate(_break_long_token_px(w, max_width_px, font_size, bold=bold, mono=mono)):
                tokens.append((piece, pi > 0))
        else:
            tokens.append((w, False))

    out: List[str] = []
    cur = ""
    overflowed = False
    for tok, is_cont in tokens:
        if not cur:
            cur = tok
            continue
        sep = "" if is_cont else " "
        trial = f"{cur}{sep}{tok}"
        if est_text_width_px(trial, font_size, bold=bold, mono=mono) <= max_width_px:
            cur = trial
        else:
            out.append(cur)
            if len(out) >= max_lines:
                cur = ""
                overflowed = True
                break
            cur = tok
    if cur:
        if len(out) < max_lines:
            out.append(cur)
        else:
            overflowed = True
    if overflowed and out and ellipsis_last:
        last = out[-1].rstrip(".,;: ")
        while len(last) > 4 and est_text_width_px(last + "…", font_size, bold=bold, mono=mono) > max_width_px:
            last = last[:-1].rstrip(".,;: ")
        out[-1] = last + "…"
    return out[:max_lines]


def fit_single_line_px(text: str, max_width_px: float, font_size: float, bold: bool = False) -> Tuple[str, float]:
    """Shrinks font size modestly (down to 78%) before word-boundary ellipsis so labels NEVER chop mid-word."""
    clean = strip_md(text)
    if not clean:
        return "", font_size
    if est_text_width_px(clean, font_size, bold=bold) <= max_width_px:
        return clean, font_size
    for scale in (0.94, 0.88, 0.82, 0.76, 0.70, 0.65):
        fs = round(font_size * scale, 1)
        if est_text_width_px(clean, fs, bold=bold) <= max_width_px:
            return clean, fs
    fs = round(font_size * 0.68, 1)
    words = clean.split()
    kept: List[str] = []
    for w in words:
        trial = " ".join(kept + [w])
        if est_text_width_px(trial + "…", fs, bold=bold) <= max_width_px:
            kept.append(w)
        else:
            break
    if kept:
        return " ".join(kept).rstrip(".,;:/-") + "…", fs
    return clean[: max(4, int(max_width_px / max(1.0, fs * 0.56)))] + "…", fs


_ICON_ALIASES: List[Tuple[str, str]] = [
    ("spanner", "spanner"),
    ("alloydb", "alloydb"),
    ("cloud sql", "cloud_sql"),
    ("cloud_sql", "cloud_sql"),
    ("bigtable", "bigtable"),
    ("firestore", "firestore"),
    ("bigquery", "bigquery"),
    ("bq ", "bigquery"),
    ("model armor", "model_armor"),
    ("cloud armor", "cloud_armor"),
    ("armor", "cloud_armor"),
    ("waf", "cloud_armor"),
    ("ddos", "cloud_armor"),
    ("sensitive data protection", "cloud_dlp"),
    ("data loss prevention", "cloud_dlp"),
    ("cloud dlp", "cloud_dlp"),
    ("dlp", "cloud_dlp"),
    ("secret manager", "secret_manager"),
    ("secret_manager", "secret_manager"),
    ("iap", "iap"),
    ("identity-aware", "iap"),
    ("kms", "cloud_kms"),
    ("cmek", "cloud_kms"),
    ("hsm", "cloud_kms"),
    ("crypto", "cloud_kms"),
    ("iam", "cloud_iam"),
    ("wif", "cloud_iam"),
    ("sts", "cloud_iam"),
    ("oauth", "cloud_iam"),
    ("oidc", "cloud_iam"),
    ("load balanc", "cloud_load_balancing"),
    ("alb", "cloud_load_balancing"),
    ("cloud nat", "cloud_nat"),
    ("nat gateway", "cloud_nat"),
    ("apigee", "apigee"),
    ("api gateway", "api_gateway"),
    ("agent gateway", "agent_gateway"),
    ("pep", "agent_gateway"),
    ("cloud run", "cloud_run"),
    ("compute engine", "compute_engine"),
    ("gke", "gke"),
    ("kubernetes", "gke"),
    ("dataflow", "dataflow"),
    ("pub/sub", "pubsub"),
    ("pubsub", "pubsub"),
    ("eventarc", "eventarc"),
    ("workflows", "workflows"),
    ("cloud build", "cloud_build"),
    ("looker", "looker"),
    ("memorystore", "memorystore"),
    ("valkey", "memorystore"),
    ("redis", "memorystore"),
    ("vertex", "vertex_ai"),
    ("embedding", "vertex_ai"),
    ("gemini", "gemini"),
    ("llm", "gemini"),
    ("adk", "adk"),
    ("agent engine", "adk"),
    ("orchestrat", "adk"),
    ("artifact registry", "artifact_registry"),
    ("artifact", "artifact_registry"),
    ("agent registry", "agent_registry"),
    ("cloud storage", "cloud_storage"),
    ("gcs", "cloud_storage"),
    ("bucket", "cloud_storage"),
    ("logging", "cloud_logging"),
    ("audit", "cloud_logging"),
    ("monitoring", "cloud_monitoring"),
    ("observ", "cloud_monitoring"),
    ("telemetry", "cloud_monitoring"),
    ("otel", "cloud_monitoring"),
    ("scc", "scc"),
    ("security command", "scc"),
    ("vpc-sc", "vpc_sc"),
    ("vpc service", "vpc_sc"),
    ("perimeter", "vpc_sc"),
    ("psc", "psc"),
    ("private service", "psc"),
    ("finops", "finops"),
    ("cost", "finops"),
    ("rate limit", "finops"),
    ("bulkhead", "finops"),
    ("quota", "finops"),
    ("mcp", "mcp_tools"),
    ("a2a", "a2a_agents"),
    ("client", "saas_globe"),
    ("external", "saas_globe"),
    ("browser", "saas_globe"),
    ("saas", "saas_globe"),
]


def resolve_icon_key(*hints: str, default: str = "gcp_cloud") -> str:
    icons = load_gcp_icons()
    for h in hints:
        raw_h = str(h or "").strip().lower()
        k = re.sub(r"[^a-z0-9]+", "_", raw_h).strip("_")
        if k in icons:
            return k
        k_noslash = raw_h.replace("/", "").replace("-", "_").replace(" ", "_")
        if k_noslash in icons:
            return k_noslash
        if k.startswith("cloud_") and k[6:] in icons:
            return k[6:]
    blob = " ".join(str(h or "").lower() for h in hints)
    for needle, key in _ICON_ALIASES:
        if needle in blob and key in icons:
            return key
    return default if default in icons else (next(iter(icons.keys())) if icons else "gcp_cloud")


def get_drawio_icon_style(icon_key: str) -> str:
    """Official Draw.io data:image/svg+xml style (un-encoded base64-free format matching diagram_spec_compiler.mjs)."""
    icons = load_gcp_icons()
    ic = icons.get(icon_key) or icons.get("gcp_cloud")
    if not ic:
        return "shape=hexagon;fillColor=#E8F0FE;strokeColor=#1A73E8;"
    vb = ic.get("viewBox", "0 0 24 24")
    inner = ic.get("inner", "")
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}">{inner}</svg>'
    enc = urllib.parse.quote(svg, safe="").replace("%20", "%20")
    return (
        "shape=image;html=1;verticalLabelPosition=bottom;verticalAlign=top;"
        "imageAspect=1;aspect=fixed;pointerEvents=0;strokeColor=none;fillColor=none;"
        f"image=data:image/svg+xml,{enc};"
    )


def render_inline_svg_icon(icon_key: str, x: float, y: float, size: float) -> str:
    icons = load_gcp_icons()
    ic = icons.get(icon_key) or icons.get("gcp_cloud")
    if not ic:
        return f'<rect x="{x:.1f}" y="{y:.1f}" width="{size:.1f}" height="{size:.1f}" rx="4" fill="#E8F0FE" stroke="#1A73E8"/>'
    vb = str(ic.get("viewBox", "0 0 24 24")).strip()
    parts = [float(p) for p in re.split(r"[\s,]+", vb) if p]
    if len(parts) == 4 and parts[2] > 0 and parts[3] > 0:
        vx, vy, vw, vh = parts
    else:
        vx, vy, vw, vh = 0.0, 0.0, 24.0, 24.0
    sx = size / vw
    sy = size / vh
    tx = x - vx * sx
    ty = y - vy * sy
    inner = ic.get("inner", "")
    return f'<g transform="translate({tx:.2f},{ty:.2f}) scale({sx:.4f},{sy:.4f})">{inner}</g>'


def make_diagram_public_id(slug: str, kind: str) -> str:
    """Stable 12-char opaque alphanumeric diagram ID (e.g. 'd9a4c7e2b108') for URLs without exposing clear names."""
    digest = hashlib.sha256(f"cb1:diag:v1:{slug}:{kind}".encode("utf-8")).hexdigest()
    return "d" + digest[:11]


def build_viewer_url(drawio_xml: str, slug_tag: str, title: str = "diagram.drawio") -> str:
    """Compact raw-DEFLATE viewer.diagrams.net `#R` URL with `&edit=_blank` so the Edit (pencil) button is always enabled."""
    comp = zlib.compressobj(level=9, wbits=-15)
    raw_z = comp.compress(urllib.parse.quote(drawio_xml, safe="").encode("utf-8")) + comp.flush()
    b64 = base64.b64encode(raw_z).decode("ascii")
    return f"https://viewer.diagrams.net/?tags=%7B%7D&lightbox=1&highlight=0000ff&edit=_blank&layers=1&nav=1&title={urllib.parse.quote(title)}#R{urllib.parse.quote(b64, safe='')}"


def _measure_lines(lines: List[Dict[str, Any]]) -> float:
    total = 0.0
    for i, ln in enumerate(lines or []):
        fs = float(ln.get("size") or 11)
        lh = float(ln.get("lineHeight") or round(fs * 1.32))
        total += lh + (float(ln.get("gapTop") or 0) if i > 0 else 0.0)
    return total


def _build_boxes_map(spec: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    mp: Dict[str, Dict[str, Any]] = {}
    for z in spec.get("zones") or []:
        mp[str(z["id"])] = z
    for c in spec.get("cards") or []:
        mp[str(c["id"])] = c
    for b in spec.get("bars") or []:
        mp[str(b["id"])] = b
    return mp


def resolve_edge_polyline(edge: Dict[str, Any], boxes: Dict[str, Dict[str, Any]]) -> List[Tuple[float, float]]:
    if "rawPoints" in edge and edge["rawPoints"]:
        return [(float(p[0]), float(p[1])) for p in edge["rawPoints"]]
    src = boxes.get(str(edge.get("source", "")))
    tgt = boxes.get(str(edge.get("target", "")))
    if not src or not tgt:
        return []
    ex = float(edge.get("exitX", 1.0))
    ey = float(edge.get("exitY", 0.5))
    nx = float(edge.get("entryX", 0.0))
    ny = float(edge.get("entryY", 0.5))
    p1 = (round(float(src["x"]) + float(src["w"]) * ex, 1), round(float(src["y"]) + float(src["h"]) * ey, 1))
    p2 = (round(float(tgt["x"]) + float(tgt["w"]) * nx, 1), round(float(tgt["y"]) + float(tgt["h"]) * ny, 1))
    mid = [(round(float(pt["x"]), 1), round(float(pt["y"]), 1)) for pt in (edge.get("points") or [])]
    return [p1] + mid + [p2]


def _rounded_ortho_svg_path(pts: List[Tuple[float, float]], radius: float = 6.0) -> str:
    if not pts:
        return ""
    if len(pts) <= 2:
        return " ".join(f"{'M' if i == 0 else 'L'} {p[0]:.1f} {p[1]:.1f}" for i, p in enumerate(pts))
    d = [f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"]
    for i in range(1, len(pts) - 1):
        prev, curr, nxt = pts[i - 1], pts[i], pts[i + 1]
        dx1, dy1 = curr[0] - prev[0], curr[1] - prev[1]
        dx2, dy2 = nxt[0] - curr[0], nxt[1] - curr[1]
        len1, len2 = math.hypot(dx1, dy1), math.hypot(dx2, dy2)
        if len1 < 1e-3 or len2 < 1e-3:
            d.append(f"L {curr[0]:.1f} {curr[1]:.1f}")
            continue
        r = min(radius, len1 / 2.0, len2 / 2.0)
        if r < 1.0:
            d.append(f"L {curr[0]:.1f} {curr[1]:.1f}")
            continue
        ax, ay = curr[0] - (dx1 / len1) * r, curr[1] - (dy1 / len1) * r
        bx, by = curr[0] + (dx2 / len2) * r, curr[1] + (dy2 / len2) * r
        d.append(f"L {ax:.1f} {ay:.1f} Q {curr[0]:.1f} {curr[1]:.1f} {bx:.1f} {by:.1f}")
    d.append(f"L {pts[-1][0]:.1f} {pts[-1][1]:.1f}")
    return " ".join(d)


# ===========================================================================
# FAIL-CLOSED GEOMETRY & TEXT-FIT VALIDATOR (port of drawioValidator.ts)
# ===========================================================================

def validate_spec_geometry(spec: Dict[str, Any]) -> Dict[str, Any]:
    """Checks bounds, endpoint integrity, pill collisions, non-container card overlap & text overflow."""
    errors: List[str] = []
    warnings: List[str] = []
    cw = float(spec.get("canvasW") or CANVAS_W)
    ch = float(spec.get("canvasH") or CANVAS_H)

    def _chk_box(kind: str, bid: str, x: float, y: float, w: float, h: float) -> None:
        if x < -1 or y < -1 or x + w > cw + 1 or y + h > ch + 1:
            errors.append(f"OUT_OF_BOUNDS:{kind}:{bid} ({x},{y} {w}x{h} > {cw}x{ch})")
        if w <= 0 or h <= 0:
            errors.append(f"ZERO_SIZE:{kind}:{bid} ({w}x{h})")

    for z in spec.get("zones") or []:
        _chk_box("zone", z["id"], z["x"], z["y"], z["w"], z["h"])
    for c in spec.get("cards") or []:
        _chk_box("card", c["id"], c["x"], c["y"], c["w"], c["h"])
    for p in spec.get("pills") or []:
        _chk_box("pill", p["id"], p["x"], p["y"], p["w"], p["h"])

    # Sibling pill intersection check
    pills = spec.get("pills") or []
    for i in range(len(pills)):
        a = pills[i]
        for j in range(i + 1, len(pills)):
            b = pills[j]
            if not (a["x"] + a["w"] <= b["x"] + 0.5 or b["x"] + b["w"] <= a["x"] + 0.5 or
                    a["y"] + a["h"] <= b["y"] + 0.5 or b["y"] + b["h"] <= a["y"] + 0.5):
                errors.append(f"PILL_OVERLAP:{a['id']}<->{b['id']}")

    # Non-container leaf card intersection check (skip intentional nested overlay headers/tiles inside containers)
    leafs = [c for c in (spec.get("cards") or []) if not c.get("isContainer") and not c.get("allowOverlap")]
    for i in range(len(leafs)):
        a = leafs[i]
        for j in range(i + 1, len(leafs)):
            b = leafs[j]
            ax1, ay1, ax2, ay2 = a["x"], a["y"], a["x"] + a["w"], a["y"] + a["h"]
            bx1, by1, bx2, by2 = b["x"], b["y"], b["x"] + b["w"], b["y"] + b["h"]
            ix = min(ax2, bx2) - max(ax1, bx1)
            iy = min(ay2, by2) - max(ay1, by1)
            if ix > 3 and iy > 3:
                # Permit complete containment (e.g., nested tile box inside container card)
                a_in_b = (ax1 >= bx1 - 1 and ay1 >= by1 - 1 and ax2 <= bx2 + 1 and ay2 <= by2 + 1)
                b_in_a = (bx1 >= ax1 - 1 and by1 >= ay1 - 1 and bx2 <= ax2 + 1 and by2 <= ay2 + 1)
                if not (a_in_b or b_in_a):
                    errors.append(f"CARD_OVERLAP:{a['id']}<->{b['id']} ({ix:.0f}x{iy:.0f}px)")

    # Edge endpoint verification
    boxes = _build_boxes_map(spec)
    for e in spec.get("edges") or []:
        if e.get("rawPoints"):
            continue
        if str(e.get("source", "")) not in boxes or str(e.get("target", "")) not in boxes:
            errors.append(f"MISSING_EDGE_ENDPOINT:{e.get('id')}:{e.get('source')}->{e.get('target')}")

    # Text width overflow audit on every card
    for c in spec.get("cards") or []:
        icon_pos = c.get("iconPos", "left") if c.get("icon") else "none"
        icon_sz = float(c.get("iconSize") or 20)
        pad_l = float(c.get("padL") if c.get("padL") is not None else (8 if c.get("align") == "center" else 12))
        pad_r = float(c.get("padR") if c.get("padR") is not None else (8 if c.get("align") == "center" else 12))
        if icon_pos in ("left", "header-left"):
            pad_l = max(pad_l, icon_sz + 18)
        avail_w = max(20.0, float(c["w"]) - pad_l - pad_r)
        for ln in c.get("lines") or []:
            txt = str(ln.get("text") or "")
            fs = float(ln.get("size") or 11)
            w_est = est_text_width_px(txt, fs, bold=bool(ln.get("bold")), mono=bool(ln.get("mono")))
            if w_est > avail_w + 18:
                warnings.append(f"TEXT_WIDE:{c['id']}:'{txt[:28]}' ({w_est:.0f}px>{avail_w:.0f}px)")

    icon_count = sum(1 for c in (spec.get("cards") or []) if c.get("icon"))
    icon_count += sum(len(c.get("tiles") or []) for c in (spec.get("cards") or []))
    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings[:20],
        "zoneCount": len(spec.get("zones") or []),
        "cardCount": len(spec.get("cards") or []),
        "edgeCount": len(spec.get("edges") or []),
        "pillCount": len(pills),
        "iconCount": icon_count,
    }


# ===========================================================================
# TARGET 1: DRAW.IO XML EMITTER
# ===========================================================================

def _card_lines_to_drawio_html(card: Dict[str, Any]) -> str:
    align = card.get("align") or "left"
    lines = card.get("lines") or []
    parts: List[str] = []
    for i, ln in enumerate(lines):
        fs = ln.get("size") or 11
        fw = "700" if ln.get("bold") else "400"
        ff = "Roboto Mono,Consolas,monospace" if ln.get("mono") else "Arial,Helvetica,sans-serif"
        clr = ln.get("color") or ("#202124" if ln.get("bold") else "#5F6368")
        mt = f"margin-top:{ln['gapTop']}px;" if (i > 0 and ln.get("gapTop")) else ""
        lh = f"{ln['lineHeight']}px" if ln.get("lineHeight") else "1.26"
        parts.append(
            f'<div style="font-family:{ff};font-size:{fs}px;font-weight:{fw};line-height:{lh};'
            f'color:{clr};text-align:{align};{mt}">{esc_html(ln.get("text", ""))}</div>'
        )
    return "".join(parts)


def compile_spec_to_drawio_xml(spec: Dict[str, Any]) -> str:
    cw = int(spec.get("canvasW") or CANVAS_W)
    ch = int(spec.get("canvasH") or CANVAS_H)
    cells: List[str] = [
        '<mxCell id="0"/>',
        '<mxCell id="1" parent="0"/>',
    ]

    # Optional thin 4-color top Google accent rule (used in Sequence Swimlane matching WS1 L3)
    if spec.get("quadTopBar"):
        seg_w = cw // 4
        for idx, clr in enumerate(("#4285F4", "#EA4335", "#FBBC04", "#34A853")):
            cells.append(
                f'<mxCell id="top_bar_{idx}" value="" style="rounded=0;strokeColor=none;fillColor={clr};" '
                f'vertex="1" parent="1"><mxGeometry x="{idx * seg_w}" y="0" width="{seg_w}" height="6" as="geometry"/></mxCell>'
            )

    # Outer Cloud bezel header (Cloud Architecture Center diagram style)
    if spec.get("gcpBezel"):
        bz = spec["gcpBezel"]
        cells.append(
            f'<mxCell id="gcp_bezel_outer" value="" style="rounded=1;absoluteArcSize=1;arcSize=22;fillColor=#1A73E8;'
            f'strokeColor=#1A73E8;container=1;collapsible=0;pointerEvents=0;" vertex="1" parent="1">'
            f'<mxGeometry x="{bz["x"]}" y="{bz["y"]}" width="{bz["w"]}" height="{bz["h"]}" as="geometry"/></mxCell>'
        )
        cells.append(
            f'<mxCell id="gcp_bezel_lbl" value="{esc_xml(bz.get("label", "Google Cloud"))}" '
            f'style="text;html=1;align=left;verticalAlign=middle;fontFamily=Arial;fontSize=15;fontStyle=1;fontColor=#FFFFFF;strokeColor=none;fillColor=none;" '
            f'vertex="1" parent="1"><mxGeometry x="{bz["x"] + 20}" y="{bz["y"] + 7}" width="420" height="24" as="geometry"/></mxCell>'
        )
        cells.append(
            f'<mxCell id="gcp_bezel_inner" value="" style="rounded=1;absoluteArcSize=1;arcSize=16;fillColor=#FFFFFF;'
            f'strokeColor=#1E293B;strokeWidth=1.2;container=1;collapsible=0;pointerEvents=0;" vertex="1" parent="1">'
            f'<mxGeometry x="{bz["x"] + 12}" y="{bz["y"] + 38}" width="{bz["w"] - 24}" height="{bz["h"] - 50}" as="geometry"/></mxCell>'
        )

    # 1. Title & top hairline divider (reserve width before any top-right badge pills!)
    top_right_xs = [float(p["x"]) for p in (spec.get("pills") or []) if float(p.get("y", 999)) < 60 and float(p.get("x", 0)) > cw * 0.45]
    title_max_w = (min(top_right_xs) - 48.0) if top_right_xs else float(cw - 64)
    t_text = str(spec.get("title") or "")
    if t_text:
        t_y = int(spec.get("titleY", 14))
        t_sz = float(spec.get("titleSize", 20))
        t_clr = spec.get("titleColor", "#202124")
        t_fit, t_fs = fit_single_line_px(t_text, title_max_w, t_sz, bold=True)
        t_html = f'<div style="font-family:Arial,Helvetica,sans-serif;font-size:{t_fs}px;font-weight:700;color:{t_clr};">{esc_html(t_fit)}</div>'
        cells.append(
            f'<mxCell id="title_main" value="{esc_xml(t_html)}" '
            f'style="text;html=1;align=left;verticalAlign=middle;whiteSpace=wrap;strokeColor=none;fillColor=none;" '
            f'vertex="1" parent="1"><mxGeometry x="32" y="{t_y}" width="{int(title_max_w)}" height="30" as="geometry"/></mxCell>'
        )
    if spec.get("subtitle"):
        _sub_fit, _sub_fs = fit_single_line_px(spec["subtitle"], cw - 64, 11.0, bold=False)
        _sub_h = f'<div style="font-family:Arial,Helvetica,sans-serif;font-size:{_sub_fs}px;color:#5F6368;">' + esc_html(_sub_fit) + '</div>'
        cells.append(f'<mxCell id="title_sub" value="{esc_xml(_sub_h)}" '
            f'style="text;html=1;align=left;verticalAlign=middle;whiteSpace=wrap;strokeColor=none;fillColor=none;" '
            f'vertex="1" parent="1"><mxGeometry x="32" y="{int(spec.get("titleY", 14)) + 26}" width="{cw - 64}" height="18" as="geometry"/></mxCell>'
        )
    if spec.get("dividerY") is not None:
        dy = int(spec["dividerY"])
        cells.append(
            f'<mxCell id="bar_div_line" value="" style="rounded=0;fillColor=#DADCE0;strokeColor=none;" '
            f'vertex="1" parent="1"><mxGeometry x="32" y="{dy}" width="{cw - 64}" height="1.5" as="geometry"/></mxCell>'
        )

    # 2. Style-only dashed/solid container zones
    for z in spec.get("zones") or []:
        dashed = "dashed=1;dashPattern=6 4;" if z.get("dashed") else ""
        stroke = z.get("stroke") or "#DADCE0"
        fill = z.get("fill") or "#F8F9FA"
        sw = z.get("strokeWidth", 1.2)
        rx = z.get("rx", 14)
        zt = z.get("title") or ""
        t_align = z.get("titleAlign") or "left"
        val = ""
        if zt:
            tsz = z.get("titleSize", 12)
            tclr = z.get("titleColor", "#1967D2")
            sub_html = (
                f'<div style="font-size:10px;font-weight:400;color:#475569;margin-top:1px;">{esc_html(z["subtitle"])}</div>'
                if z.get("subtitle") else ""
            )
            val = esc_xml(
                f'<div style="font-family:Arial,Helvetica,sans-serif;font-size:{tsz}px;font-weight:700;'
                f'color:{tclr};text-align:{t_align};">{esc_html(zt)}{sub_html}</div>'
            )
        valign = "verticalAlign=top;spacingTop=6;spacingLeft=12;spacingRight=12;" if zt else "verticalAlign=middle;"
        halign = "align=center;" if t_align == "center" else "align=left;"
        fill_attr = "none" if fill == "none" else fill
        cells.append(
            f'<mxCell id="{esc_xml(z["id"])}" value="{val}" '
            f'style="rounded=1;absoluteArcSize=1;arcSize={rx};whiteSpace=wrap;html=1;fillColor={fill_attr};'
            f'strokeColor={stroke};strokeWidth={sw};{dashed}container=1;collapsible=0;pointerEvents=0;{halign}{valign}shadow=0;" '
            f'vertex="1" parent="1"><mxGeometry x="{z["x"]}" y="{z["y"]}" width="{z["w"]}" height="{z["h"]}" as="geometry"/></mxCell>'
        )

    # Optional vertical lifelines / guide hairlines (sequence diagrams)
    for ll in spec.get("lifelines") or []:
        st = "dashed=1;dashPattern=6 4;" if ll.get("dashed", True) else ""
        clr = ll.get("stroke", "#94A3B8")
        cells.append(
            f'<mxCell id="{esc_xml(ll["id"])}" value="" style="endArrow=none;html=1;strokeColor={clr};strokeWidth={ll.get("strokeWidth", 1.2)};{st}" '
            f'edge="1" parent="1"><mxGeometry relative="1" as="geometry">'
            f'<mxPoint x="{ll["x1"]}" y="{ll["y1"]}" as="sourcePoint"/>'
            f'<mxPoint x="{ll["x2"]}" y="{ll["y2"]}" as="targetPoint"/></mxGeometry></mxCell>'
        )

    # Standalone labels
    for lbl in spec.get("labels") or []:
        align = lbl.get("align") or "left"
        fw = "400" if lbl.get("bold") is False else "700"
        html = (
            f'<div style="font-family:Arial,Helvetica,sans-serif;font-size:{lbl.get("size", 13)}px;'
            f'font-weight:{fw};color:{lbl.get("color", "#202124")};text-align:{align};">{esc_html(lbl["text"])}</div>'
        )
        cells.append(
            f'<mxCell id="{esc_xml(lbl["id"])}" value="{esc_xml(html)}" '
            f'style="text;html=1;align={align};verticalAlign=middle;whiteSpace=wrap;strokeColor=none;fillColor=none;" '
            f'vertex="1" parent="1"><mxGeometry x="{lbl["x"]}" y="{lbl["y"]}" width="{lbl["w"]}" height="{lbl["h"]}" as="geometry"/></mxCell>'
        )

    # Activation bars (sequence diagrams)
    for b in spec.get("bars") or []:
        cells.append(
            f'<mxCell id="{esc_xml(b["id"])}" value="" '
            f'style="rounded=1;arcSize=40;fillColor={b.get("fill", "#0F172A")};strokeColor=none;shadow=0;" '
            f'vertex="1" parent="1"><mxGeometry x="{b["x"]}" y="{b["y"]}" width="{b["w"]}" height="{b["h"]}" as="geometry"/></mxCell>'
        )

    # Cards
    for c in spec.get("cards") or []:
        is_ctr = bool(c.get("isContainer"))
        fill = c.get("fill") or "#FFFFFF"
        stroke = "none" if c.get("stroke") == "none" else (c.get("stroke") or "#DADCE0")
        sw = c.get("strokeWidth", 1.2)
        rx = c.get("rx", 12)
        shadow = "shadow=1;" if c.get("shadow") else "shadow=0;"
        align = c.get("align") or "left"
        valign = "top" if is_ctr else "middle"
        il = (c.get("iconPos") or "left") if c.get("icon") else "none"
        isz = int(c.get("iconSize") or 20)
        pad_l = c.get("padL") if c.get("padL") is not None else (8 if align == "center" else 12)
        pad_r = c.get("padR") if c.get("padR") is not None else (8 if align == "center" else 12)
        pad_t = c.get("padT") if c.get("padT") is not None else (8 if is_ctr else 6)
        pad_b = c.get("padB") if c.get("padB") is not None else 6
        if il in ("left", "header-left"):
            pad_l = max(pad_l, isz + 18)
        elif il == "top":
            pad_t = isz + 10
        cattr = "container=1;collapsible=0;pointerEvents=0;" if is_ctr else ""
        html = _card_lines_to_drawio_html(c)
        dash_c = "dashed=1;dashPattern=5 4;" if c.get("dashed") else ""
        cells.append(
            f'<mxCell id="{esc_xml(c["id"])}" value="{esc_xml(html)}" '
            f'style="rounded=1;absoluteArcSize=1;arcSize={rx};whiteSpace=wrap;html=1;fillColor={fill};'
            f'strokeColor={stroke};strokeWidth={sw};{dash_c}align={align};verticalAlign={valign};'
            f'spacingLeft={pad_l};spacingRight={pad_r};spacingTop={pad_t};spacingBottom={pad_b};{cattr}{shadow}" '
            f'vertex="1" parent="1"><mxGeometry x="{c["x"]}" y="{c["y"]}" width="{c["w"]}" height="{c["h"]}" as="geometry"/></mxCell>'
        )
        if c.get("topAccent"):
            cells.append(
                f'<mxCell id="{esc_xml(c["id"])}_topaccent" value="" '
                f'style="rounded=1;absoluteArcSize=1;arcSize=3;strokeColor=none;fillColor={c["topAccent"]};" '
                f'vertex="1" parent="1"><mxGeometry x="{c["x"] + 2}" y="{c["y"]}" width="{c["w"] - 4}" height="5" as="geometry"/></mxCell>'
            )
        if c.get("icon"):
            ix = c["x"] + 12
            iy = c["y"] + round((c["h"] - isz) / 2)
            if il == "top":
                th = _measure_lines(c.get("lines") or [])
                ix = c["x"] + round((c["w"] - isz) / 2)
                iy = max(c["y"] + 10, round(c["y"] + (c["h"] - (isz + 8 + th)) / 2))
            elif il == "top-left":
                iy = c["y"] + 10
            if il == "header-left" and str(fill).upper() in ("#1A73E8", "#1967D2", "#174EA6", "#0F172A", "#188038", "#0D253F", "#155E75", "#0A2540"):
                hr = isz + 8
                cells.append(
                    f'<mxCell id="pic_halo_{esc_xml(c["id"])}" value="" '
                    f'style="ellipse;whiteSpace=wrap;html=1;aspect=fixed;fillColor=#FFFFFF;strokeColor=none;" '
                    f'vertex="1" parent="1"><mxGeometry x="{ix - 4}" y="{iy - 4}" width="{hr}" height="{hr}" as="geometry"/></mxCell>'
                )
            cells.append(
                f'<mxCell id="pic_icon_{esc_xml(c["id"])}" value="" style="{get_drawio_icon_style(c["icon"])}" '
                f'vertex="1" parent="1"><mxGeometry x="{ix}" y="{iy}" width="{isz}" height="{isz}" as="geometry"/></mxCell>'
            )
        for tile in c.get("tiles") or []:
            cells.append(
                f'<mxCell id="{esc_xml(tile["id"])}" value="" style="rounded=1;whiteSpace=wrap;html=1;arcSize=18;'
                f'fillColor={tile.get("fill", "#F8FAFC")};strokeColor={tile.get("stroke", "#CBD5E1")};strokeWidth=1.1;shadow=0;" '
                f'vertex="1" parent="1"><mxGeometry x="{tile["x"]}" y="{tile["y"]}" width="{tile["w"]}" height="{tile["h"]}" as="geometry"/></mxCell>'
            )
            tisz = int(tile.get("iconSize") or 24)
            tix = tile["x"] + round((tile["w"] - tisz) / 2)
            tiy = tile["y"] + (6 if tile.get("label") else round((tile["h"] - tisz) / 2))
            cells.append(
                f'<mxCell id="pic_icon_{esc_xml(tile["id"])}" value="" style="{get_drawio_icon_style(tile["icon"])}" '
                f'vertex="1" parent="1"><mxGeometry x="{tix}" y="{tiy}" width="{tisz}" height="{tisz}" as="geometry"/></mxCell>'
            )
            if tile.get("label"):
                lhtml = f'<div style="font-family:Arial,Helvetica,sans-serif;font-size:{tile.get("labelSize", 9)}px;font-weight:700;color:{tile.get("labelColor", "#1F2937")};text-align:center;">{esc_html(tile["label"])}</div>'
                cells.append(
                    f'<mxCell id="{esc_xml(tile["id"])}_lbl" value="{esc_xml(lhtml)}" style="text;html=1;align=center;verticalAlign=middle;strokeColor=none;fillColor=none;" '
                    f'vertex="1" parent="1"><mxGeometry x="{tile["x"]}" y="{tile["y"] + tile["h"] - 16}" width="{tile["w"]}" height="14" as="geometry"/></mxCell>'
                )

    # Plane Guide card (`WHO RUNS WHAT`)
    g = spec.get("planeGuide")
    if g:
        cells.append(
            f'<mxCell id="{esc_xml(g["id"])}" value="" style="rounded=1;whiteSpace=wrap;html=1;arcSize=8;'
            f'fillColor=#F8FAFC;strokeColor=#CBD5E1;strokeWidth=1.2;container=1;collapsible=0;pointerEvents=0;shadow=0;" '
            f'vertex="1" parent="1"><mxGeometry x="{g["x"]}" y="{g["y"]}" width="{g["w"]}" height="{g["h"]}" as="geometry"/></mxCell>'
        )
        thtml = f'<div style="font-family:Arial,Helvetica,sans-serif;font-size:10.5px;font-weight:700;color:#0F172A;letter-spacing:0.2px;">{esc_html(g["title"])}</div>'
        cells.append(
            f'<mxCell id="{esc_xml(g["id"])}_hdr" value="{esc_xml(thtml)}" style="text;html=1;align=left;verticalAlign=middle;strokeColor=none;fillColor=none;spacingLeft=4;" '
            f'vertex="1" parent="1"><mxGeometry x="{g["x"] + 10}" y="{g["y"] + 6}" width="{g["w"] - 20}" height="18" as="geometry"/></mxCell>'
        )
        rows = g.get("rows") or []
        foot_h = 26 if g.get("footnote") else 0
        avail_h = g["h"] - 34 - foot_h
        rgap = 6
        rh = int((avail_h - rgap * max(0, len(rows) - 1)) / max(1, len(rows)))
        for idx, r in enumerate(rows):
            pal = PLANE_PALETTE.get(r["plane"], PLANE_PALETTE["CONTROL"])
            ry = g["y"] + 28 + idx * (rh + rgap)
            bhtml = (
                f'<div style="font-family:Arial,Helvetica,sans-serif;font-size:10px;line-height:1.25;color:#0F172A;text-align:left;">'
                f'<b style="color:{pal["text"]};">{esc_html(r["plane"])} PLANE</b>&nbsp;&nbsp;<b>{esc_html(r["headline"])}</b>'
                f'<div style="font-size:9.3px;font-weight:400;color:#475569;margin-top:2px;">{esc_html(r["detail"])}</div></div>'
            )
            cells.append(
                f'<mxCell id="legend_{esc_xml(g["id"])}_{idx}" value="{esc_xml(bhtml)}" '
                f'style="rounded=1;whiteSpace=wrap;html=1;arcSize=12;fillColor={pal["bg"]};strokeColor={pal["border"]};'
                f'strokeWidth=1;align=left;verticalAlign=middle;spacingLeft=8;spacingRight=8;spacingTop=3;spacingBottom=3;" '
                f'vertex="1" parent="1"><mxGeometry x="{g["x"] + 10}" y="{ry}" width="{g["w"] - 20}" height="{rh}" as="geometry"/></mxCell>'
            )
        if g.get("footnote"):
            fhtml = f'<div style="font-family:Arial,Helvetica,sans-serif;font-size:8.8px;color:#64748B;line-height:1.2;">{esc_html(g["footnote"])}</div>'
            cells.append(
                f'<mxCell id="{esc_xml(g["id"])}_note" value="{esc_xml(fhtml)}" style="text;html=1;align=left;verticalAlign=middle;whiteSpace=wrap;strokeColor=none;fillColor=none;spacingLeft=4;" '
                f'vertex="1" parent="1"><mxGeometry x="{g["x"] + 10}" y="{g["y"] + g["h"] - foot_h - 2}" width="{g["w"] - 20}" height="{foot_h}" as="geometry"/></mxCell>'
            )

    # Plane legend strip (bottom colored pill bars)
    for leg in spec.get("planeLegend") or []:
        pal = PLANE_PALETTE.get(leg["plane"], PLANE_PALETTE["CONTROL"])
        html = f'<div style="font-family:Arial,Helvetica,sans-serif;font-size:9.5px;color:#1F2937;text-align:left;"><b style="color:{pal["text"]};">{esc_html(leg["plane"])}</b>&nbsp;&nbsp;{esc_html(leg["text"])}</div>'
        cells.append(
            f'<mxCell id="{esc_xml(leg["id"])}" value="{esc_xml(html)}" style="rounded=1;whiteSpace=wrap;html=1;arcSize=20;'
            f'fillColor={pal["bg"]};strokeColor={pal["border"]};strokeWidth=1;align=left;verticalAlign=middle;spacingLeft=10;spacingRight=8;" '
            f'vertex="1" parent="1"><mxGeometry x="{leg["x"]}" y="{leg["y"]}" width="{leg["w"]}" height="{leg["h"]}" as="geometry"/></mxCell>'
        )

    # Edges
    for e in spec.get("edges") or []:
        stroke = e.get("stroke") or "#595959"
        sw = e.get("strokeWidth", 1.5)
        dashed = "dashed=1;dashPattern=6 4;" if e.get("dashed") else ""
        s_arr = "startArrow=classic;startFill=1;startSize=6;" if e.get("bidirectional") else "startArrow=none;"
        e_arr = "endArrow=none;" if e.get("noArrow") else "endArrow=classic;endFill=1;endSize=6;"
        if e.get("rawPoints"):
            rp = e["rawPoints"]
            lbl_txt = str(e.get("label") or "").strip()
            lbl_css = (
                "labelBackgroundColor=#FFFFFF;labelBorderColor=#CBD5E1;fontFamily=Arial;fontColor=#0F172A;fontSize=9;fontStyle=1;spacing=2;"
                if lbl_txt
                else ""
            )
            style = f"edgeStyle=none;rounded=1;html=1;strokeColor={stroke};strokeWidth={sw};{dashed}{s_arr}{e_arr}{lbl_css}"
            pts_inner = f'<mxPoint x="{rp[0][0]}" y="{rp[0][1]}" as="sourcePoint"/><mxPoint x="{rp[-1][0]}" y="{rp[-1][1]}" as="targetPoint"/>'
            if len(rp) > 2:
                pts_inner += '<Array as="points">' + "".join(f'<mxPoint x="{p[0]}" y="{p[1]}"/>' for p in rp[1:-1]) + "</Array>"
            if lbl_txt and len(rp) == 2 and abs(float(rp[0][1]) - float(rp[1][1])) <= 6:
                pts_inner += '<mxPoint y="-12" as="offset"/>'
            lbl_val = esc_xml(lbl_txt)
            cells.append(
                f'<mxCell id="{esc_xml(e["id"])}" value="{lbl_val}" style="{style}" edge="1" parent="1"><mxGeometry relative="1" as="geometry">{pts_inner}</mxGeometry></mxCell>'
            )
            continue
        ex = e.get("exitX", 1)
        ey = e.get("exitY", 0.5)
        nx = e.get("entryX", 0)
        ny = e.get("entryY", 0.5)
        style = (
            f"edgeStyle=orthogonalEdgeStyle;rounded=1;orthogonalLoop=1;jettySize=auto;html=1;"
            f"strokeColor={stroke};strokeWidth={sw};{dashed}{s_arr}{e_arr}"
            f"exitX={ex};exitY={ey};exitDx=0;exitDy=0;entryX={nx};entryY={ny};entryDx=0;entryDy=0;"
            + ("labelBackgroundColor=#FFFFFF;labelBorderColor=#CBD5E1;fontColor=#334155;fontSize=9;fontStyle=1;" if e.get("label") else "")
        )
        pts = e.get("points") or []
        _pts_parts = ['<mxPoint x="%d" y="%d"/>' % (round(pt["x"]), round(pt["y"])) for pt in pts]
        pxml = ("<Array as=\"points\">" + "".join(_pts_parts) + "</Array>") if pts else ""
        cells.append(
            f'<mxCell id="{esc_xml(e["id"])}" value="{esc_xml(e.get("label") or "")}" style="{style}" '
            f'edge="1" parent="1" source="{esc_xml(e["source"])}" target="{esc_xml(e["target"])}">'
            f'<mxGeometry relative="1" as="geometry">{pxml}</mxGeometry></mxCell>'
        )

    # Numbered circular step badges (Cloud Architecture Center + Sequence Swimlane)
    for cb in spec.get("circleBadges") or []:
        r = cb.get("r", 13)
        fill = cb.get("fill", "#1967D2")
        txt = str(cb.get("text", ""))
        cells.append(
            f'<mxCell id="{esc_xml(cb["id"])}" value="{esc_xml(txt)}" '
            f'style="ellipse;whiteSpace=wrap;html=1;aspect=fixed;fillColor={fill};strokeColor=none;'
            f'fontFamily=Arial;fontSize={cb.get("fontSize", 11)};fontStyle=1;fontColor=#FFFFFF;verticalAlign=middle;align=center;" '
            f'vertex="1" parent="1"><mxGeometry x="{cb["cx"] - r}" y="{cb["cy"] - r}" width="{r * 2}" height="{r * 2}" as="geometry"/></mxCell>'
        )

    # Top-edge plane badge pills
    for p in spec.get("pills") or []:
        pal = PLANE_PALETTE.get(p.get("plane", "CONTROL"), PLANE_PALETTE["CONTROL"])
        bg = p.get("bg") or pal["bg"]
        bd = p.get("border") or pal["border"]
        tc = p.get("textColor") or pal["text"]
        phtml = f'<div style="font-family:Arial,Helvetica,sans-serif;font-size:8.5px;font-weight:700;color:{tc};letter-spacing:0.2px;white-space:nowrap;">{esc_html(p["text"])}</div>'
        cells.append(
            f'<mxCell id="{esc_xml(p["id"])}" value="{esc_xml(phtml)}" style="rounded=1;whiteSpace=wrap;html=1;arcSize=50;'
            f'fillColor={bg};strokeColor={bd};strokeWidth=1;align=center;verticalAlign=middle;spacingLeft=4;spacingRight=4;" '
            f'vertex="1" parent="1"><mxGeometry x="{p["x"]}" y="{p["y"]}" width="{p["w"]}" height="{p["h"]}" as="geometry"/></mxCell>'
        )

    did = esc_xml(spec.get("id") or "diagram")
    dname = esc_xml(spec.get("diagramName") or did)
    joined = "\n        ".join(cells)
    return (
        f'<mxfile host="app.diagrams.net" modified="2026-11-24T00:00:00.000Z" agent="ge-blogs-canonical-compiler-py" version="24.7.17">'
        f'<diagram id="{did}" name="{dname}">'
        f'<mxGraphModel dx="1420" dy="820" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" '
        f'fold="1" page="1" pageScale="1" pageWidth="{cw}" pageHeight="{ch}" math="0" shadow="0">\n'
        f'      <root>\n        {joined}\n      </root>\n'
        f'    </mxGraphModel></diagram></mxfile>\n'
    )


# ===========================================================================
# TARGET 2: PURE STANDALONE VECTOR SVG EMITTER
# ===========================================================================

def _svg_text_block(x: float, y: float, w: float, h: float, lines: List[Dict[str, Any]], *, align: str, valign: str, pad_l: float, pad_r: float, pad_t: float) -> str:
    if not lines:
        return ""
    anchor = "middle" if align == "center" else ("end" if align == "right" else "start")
    tx = (x + w / 2.0) if align == "center" else ((x + w - pad_r) if align == "right" else (x + pad_l))
    total_h = _measure_lines(lines)
    if valign == "top":
        cur_y = y + pad_t
    else:
        cur_y = max(y + 4.0, y + (h - total_h) / 2.0)
    out: List[str] = []
    for i, ln in enumerate(lines):
        fs = float(ln.get("size") or 11)
        lh = float(ln.get("lineHeight") or round(fs * 1.30))
        if i > 0 and ln.get("gapTop"):
            cur_y += float(ln["gapTop"])
        by = cur_y + fs * 0.82
        fw = "700" if ln.get("bold") else "400"
        ff = "Roboto Mono, Consolas, monospace" if ln.get("mono") else "Arial, Helvetica, sans-serif"
        fill = ln.get("color") or ("#202124" if ln.get("bold") else "#5F6368")
        out.append(
            f'<text x="{tx:.1f}" y="{by:.1f}" text-anchor="{anchor}" font-family="{ff}" '
            f'font-size="{fs}" font-weight="{fw}" fill="{fill}"><tspan>{esc_xml(ln.get("text", ""))}</tspan></text>'
        )
        cur_y += lh
    return "".join(out)


def compile_spec_to_svg(spec: Dict[str, Any]) -> str:
    cw = int(spec.get("canvasW") or CANVAS_W)
    ch = int(spec.get("canvasH") or CANVAS_H)
    uid = re.sub(r"[^a-zA-Z0-9_]", "_", str(spec.get("id") or "diag"))
    boxes = _build_boxes_map(spec)

    marker_colors = {"#595959", "#1A73E8", "#5F6368", "#1E8E3E", "#0D7377", "#0F172A", "#137333", "#7C3AED", "#94A3B8", "#B45309", "#DC2626"}
    for e in spec.get("edges") or []:
        if e.get("stroke"):
            marker_colors.add(str(e["stroke"]))

    def _mid(clr: str) -> str:
        return f"arr_{uid}_{clr.lstrip('#')}"

    defs = [
        f'<filter id="cardShadow_{uid}" x="-8%" y="-8%" width="120%" height="122%">'
        f'<feDropShadow dx="1.5" dy="2.5" stdDeviation="2.6" flood-color="#0F172A" flood-opacity="0.10"/></filter>',
    ]
    for clr in sorted(marker_colors):
        m = _mid(clr)
        defs.append(
            f'<marker id="{m}_end" viewBox="0 0 10 10" refX="8.4" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">'
            f'<path d="M 0 1.2 L 8.8 5 L 0 8.8 L 1.8 5 z" fill="{clr}"/></marker>'
        )
        defs.append(
            f'<marker id="{m}_start" viewBox="0 0 10 10" refX="1.6" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">'
            f'<path d="M 10 1.2 L 1.2 5 L 10 8.8 L 8.2 5 z" fill="{clr}"/></marker>'
        )

    body: List[str] = [f'<rect width="{cw}" height="{ch}" fill="#FFFFFF"/>']

    if spec.get("quadTopBar"):
        seg_w = cw / 4.0
        for idx, clr in enumerate(("#4285F4", "#EA4335", "#FBBC04", "#34A853")):
            body.append(f'<rect x="{idx * seg_w:.1f}" y="0" width="{seg_w:.1f}" height="6" fill="{clr}"/>')

    if spec.get("gcpBezel"):
        bz = spec["gcpBezel"]
        bx, by, bw, bh = bz["x"], bz["y"], bz["w"], bz["h"]
        body.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="18" fill="#1A73E8"/>')
        body.append(
            f'<text x="{bx + 22}" y="{by + 25}" font-family="Arial, Helvetica, sans-serif" font-size="16" font-weight="700" fill="#FFFFFF">'
            f'{esc_xml(bz.get("label", "Google Cloud"))}</text>'
        )
        body.append(
            f'<rect x="{bx + 12}" y="{by + 38}" width="{bw - 24}" height="{bh - 50}" rx="12" fill="#FFFFFF" stroke="#1E293B" stroke-width="1.2"/>'
        )

    top_right_xs = [float(p["x"]) for p in (spec.get("pills") or []) if float(p.get("y", 999)) < 60 and float(p.get("x", 0)) > cw * 0.45]
    title_max_w = (min(top_right_xs) - 48.0) if top_right_xs else float(cw - 64)
    if spec.get("title"):
        t_y = float(spec.get("titleY", 14))
        t_sz = float(spec.get("titleSize", 20))
        t_clr = spec.get("titleColor", "#202124")
        t_txt, t_fs = fit_single_line_px(spec["title"], title_max_w, t_sz, bold=True)
        body.append(
            f'<text data-node-id="t_main" x="32" y="{t_y + t_fs * 1.15:.1f}" text-anchor="start" '
            f'font-family="Arial, Helvetica, sans-serif" font-size="{t_fs}" font-weight="700" fill="{t_clr}">'
            f'<tspan>{esc_xml(t_txt)}</tspan></text>'
        )
    if spec.get("subtitle"):
        sub_txt, sub_fs = fit_single_line_px(spec["subtitle"], cw - 90, 11.0, bold=False)
        sy = float(spec.get("titleY", 14)) + 39
        body.append(
            f'<text x="32" y="{sy:.1f}" font-family="Arial, Helvetica, sans-serif" font-size="{sub_fs}" fill="#5F6368">'
            f'<tspan>{esc_xml(sub_txt)}</tspan></text>'
        )
    if spec.get("dividerY") is not None:
        body.append(f'<rect data-node-id="mc_div_line" x="32" y="{spec["dividerY"]}" width="{cw - 64}" height="1.5" fill="#DADCE0"/>')

    # Zones
    for z in spec.get("zones") or []:
        dash = ' stroke-dasharray="6,4"' if z.get("dashed") else ""
        rx = z.get("rx", 14)
        fill = z.get("fill") or "#F8F9FA"
        body.append(
            f'<rect data-node-id="{esc_xml(z["id"])}" x="{z["x"]}" y="{z["y"]}" width="{z["w"]}" height="{z["h"]}" '
            f'rx="{rx}" fill="{fill}" stroke="{z.get("stroke", "#DADCE0")}" stroke-width="{z.get("strokeWidth", 1.2)}"{dash}/>'
        )
        if z.get("title"):
            ta = z.get("titleAlign") or "left"
            anchor = "middle" if ta == "center" else "start"
            tx = (z["x"] + z["w"] / 2.0) if ta == "center" else (z["x"] + 14)
            fs = float(z.get("titleSize", 12))
            zt_txt, zt_fs = fit_single_line_px(z["title"], max(80.0, z["w"] - 32), fs, bold=True)
            body.append(
                f'<text x="{tx:.1f}" y="{z["y"] + 9 + zt_fs * 0.85:.1f}" text-anchor="{anchor}" '
                f'font-family="Arial, Helvetica, sans-serif" font-size="{zt_fs}" font-weight="700" '
                f'fill="{z.get("titleColor", "#1967D2")}"><tspan>{esc_xml(zt_txt)}</tspan></text>'
            )
            if z.get("subtitle"):
                zs_txt, zs_fs = fit_single_line_px(z["subtitle"], max(80.0, z["w"] - 32), 9.8, bold=False)
                body.append(
                    f'<text x="{tx:.1f}" y="{z["y"] + 23 + zt_fs * 0.85:.1f}" text-anchor="{anchor}" '
                    f'font-family="Arial, Helvetica, sans-serif" font-size="{zs_fs}" fill="#475569">'
                    f'<tspan>{esc_xml(zs_txt)}</tspan></text>'
                )

    # Vertical/horizontal guide lifelines (sequence swimlane)
    for ll in spec.get("lifelines") or []:
        dash = ' stroke-dasharray="5,5"' if ll.get("dashed", True) else ""
        mk = f' marker-end="url(#{_mid(ll.get("stroke", "#94A3B8"))}_end)"' if ll.get("arrowEnd") else ""
        body.append(
            f'<line x1="{ll["x1"]}" y1="{ll["y1"]}" x2="{ll["x2"]}" y2="{ll["y2"]}" '
            f'stroke="{ll.get("stroke", "#94A3B8")}" stroke-width="{ll.get("strokeWidth", 1.2)}"{dash}{mk}/>'
        )

    # Standalone labels
    for lbl in spec.get("labels") or []:
        align = lbl.get("align") or "left"
        anchor = "middle" if align == "center" else ("end" if align == "right" else "start")
        tx = (lbl["x"] + lbl["w"] / 2.0) if align == "center" else (lbl["x"] + lbl["w"] if align == "right" else lbl["x"])
        fs = float(lbl.get("size", 13))
        ty = lbl["y"] + lbl["h"] / 2.0 + fs * 0.35
        fw = "400" if lbl.get("bold") is False else "700"
        body.append(
            f'<text data-node-id="{esc_xml(lbl["id"])}" x="{tx:.1f}" y="{ty:.1f}" text-anchor="{anchor}" '
            f'font-family="Arial, Helvetica, sans-serif" font-size="{fs}" font-weight="{fw}" '
            f'fill="{lbl.get("color", "#202124")}"><tspan>{esc_xml(lbl["text"])}</tspan></text>'
        )

    # Cards
    for c in spec.get("cards") or []:
        rx = c.get("rx", 12)
        filt = f' filter="url(#cardShadow_{uid})"' if c.get("shadow") else ""
        stroke = "none" if c.get("stroke") == "none" else (c.get("stroke") or "#DADCE0")
        sw = 0 if stroke == "none" else c.get("strokeWidth", 1.2)
        dash_c = ' stroke-dasharray="5,4"' if c.get("dashed") else ""
        body.append(
            f'<rect data-node-id="{esc_xml(c["id"])}" x="{c["x"]}" y="{c["y"]}" width="{c["w"]}" height="{c["h"]}" '
            f'rx="{rx}" fill="{c.get("fill", "#FFFFFF")}" stroke="{stroke}" stroke-width="{sw}"{dash_c}{filt}/>'
        )
        if c.get("topAccent"):
            body.append(
                f'<rect x="{c["x"] + 1}" y="{c["y"]}" width="{c["w"] - 2}" height="5" rx="2.5" fill="{c["topAccent"]}"/>'
            )
        is_ctr = bool(c.get("isContainer"))
        align = c.get("align") or "left"
        il = (c.get("iconPos") or "left") if c.get("icon") else "none"
        isz = float(c.get("iconSize") or 20)
        pad_l = float(c.get("padL") if c.get("padL") is not None else (8 if align == "center" else 12))
        pad_r = float(c.get("padR") if c.get("padR") is not None else (8 if align == "center" else 12))
        if c.get("icon") and il == "top":
            th = _measure_lines(c.get("lines") or [])
            total_b = isz + 8 + th
            top_y = max(c["y"] + 10.0, c["y"] + (c["h"] - total_b) / 2.0)
            ix = c["x"] + (c["w"] - isz) / 2.0
            body.append(render_inline_svg_icon(c["icon"], ix, top_y, isz))
            body.append(_svg_text_block(c["x"], top_y + isz + 6, c["w"], th + 4, c.get("lines") or [], align=align, valign="top", pad_l=pad_l, pad_r=pad_r, pad_t=0))
        else:
            if c.get("icon"):
                ix = c["x"] + 12.0
                iy = (c["y"] + 10.0) if il == "top-left" else (c["y"] + (c["h"] - isz) / 2.0)
                if il == "header-left" and str(c.get("fill", "")).upper() in ("#1A73E8", "#0F172A", "#174EA6", "#188038", "#0D253F", "#155E75", "#0A2540"):
                    body.append(f'<circle cx="{ix + isz/2:.1f}" cy="{iy + isz/2:.1f}" r="{isz/2 + 3.0:.1f}" fill="#FFFFFF"/>')
                body.append(render_inline_svg_icon(c["icon"], ix, iy, isz))
                if il in ("left", "header-left"):
                    pad_l = max(pad_l, isz + 20.0)
            body.append(_svg_text_block(
                c["x"], c["y"], c["w"], c["h"], c.get("lines") or [],
                align=align, valign=("top" if is_ctr else "middle"),
                pad_l=pad_l, pad_r=pad_r, pad_t=float(c.get("padT") or 10),
            ))
        for tile in c.get("tiles") or []:
            body.append(
                f'<rect data-node-id="{esc_xml(tile["id"])}" x="{tile["x"]}" y="{tile["y"]}" width="{tile["w"]}" height="{tile["h"]}" '
                f'rx="10" fill="{tile.get("fill", "#F8FAFC")}" stroke="{tile.get("stroke", "#CBD5E1")}" stroke-width="1.1"/>'
            )
            tisz = float(tile.get("iconSize") or 24)
            tix = tile["x"] + (tile["w"] - tisz) / 2.0
            tiy = tile["y"] + (6.0 if tile.get("label") else (tile["h"] - tisz) / 2.0)
            body.append(render_inline_svg_icon(tile["icon"], tix, tiy, tisz))
            if tile.get("label"):
                body.append(
                    f'<text x="{tile["x"] + tile["w"] / 2.0:.1f}" y="{tile["y"] + tile["h"] - 6:.1f}" text-anchor="middle" '
                    f'font-family="Arial, Helvetica, sans-serif" font-size="{tile.get("labelSize", 9)}" font-weight="700" '
                    f'fill="{tile.get("labelColor", "#1F2937")}"><tspan>{esc_xml(tile["label"])}</tspan></text>'
                )

    # Activation bars (sequence diagrams)
    for b in spec.get("bars") or []:
        body.append(
            f'<rect data-node-id="{esc_xml(b["id"])}" x="{b["x"]}" y="{b["y"]}" width="{b["w"]}" height="{b["h"]}" '
            f'rx="4" fill="{b.get("fill", "#0F172A")}"/>'
        )

    # Plane Guide card (`WHO RUNS WHAT` bottom-left, word-wrapped deterministically!)
    g = spec.get("planeGuide")
    if g:
        body.append(
            f'<rect data-node-id="{esc_xml(g["id"])}" x="{g["x"]}" y="{g["y"]}" width="{g["w"]}" height="{g["h"]}" '
            f'rx="12" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.2"/>'
        )
        gt_txt, gt_fs = fit_single_line_px(g["title"], g["w"] - 28, 10.5, bold=True)
        body.append(
            f'<text x="{g["x"] + 14}" y="{g["y"] + 19}" font-family="Arial, Helvetica, sans-serif" '
            f'font-size="{gt_fs}" font-weight="700" fill="#0F172A"><tspan>{esc_xml(gt_txt)}</tspan></text>'
        )
        rows = g.get("rows") or []
        foot_h = 28 if g.get("footnote") else 0
        avail_h = g["h"] - 34 - foot_h
        rgap = 6
        rh = int((avail_h - rgap * max(0, len(rows) - 1)) / max(1, len(rows)))
        rw = g["w"] - 20
        for idx, r in enumerate(rows):
            pal = PLANE_PALETTE.get(r["plane"], PLANE_PALETTE["CONTROL"])
            ry = g["y"] + 28 + idx * (rh + rgap)
            rx = g["x"] + 10
            body.append(
                f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" rx="8" fill="{pal["bg"]}" stroke="{pal["border"]}" stroke-width="1"/>'
            )
            prefix_w = est_text_width_px(f'{r["plane"]} PLANE  ', 9.6, bold=True)
            hl_lines = wrap_px(r["headline"], rw - 20 - prefix_w, 9.6, bold=True, max_lines=1)
            hl = hl_lines[0] if hl_lines else r["headline"]
            det_lines = wrap_px(r["detail"], rw - 18, 9.2, max_lines=3)
            lh = 13.0
            total_l = 1 + len(det_lines)
            cy = ry + max(6.0, (rh - total_l * lh) / 2.0)
            body.append(
                f'<text x="{rx + 10}" y="{cy + 9.5:.1f}" font-family="Arial, Helvetica, sans-serif" font-size="9.6" font-weight="700">'
                f'<tspan fill="{pal["text"]}">{esc_xml(r["plane"])} PLANE</tspan>'
                f'<tspan fill="#0F172A">&#160;&#160;{esc_xml(hl)}</tspan></text>'
            )
            cy += lh + 2.0
            for dl in det_lines:
                body.append(
                    f'<text x="{rx + 10}" y="{cy + 9.0:.1f}" font-family="Arial, Helvetica, sans-serif" font-size="9.2" fill="#475569">'
                    f'<tspan>{esc_xml(dl)}</tspan></text>'
                )
                cy += lh
        if g.get("footnote"):
            flines = wrap_px(g["footnote"], g["w"] - 28, 8.8, max_lines=2)
            ftop = g["y"] + g["h"] - foot_h + 2
            for fi, fl in enumerate(flines):
                body.append(
                    f'<text x="{g["x"] + 14}" y="{ftop + 9 + fi * 11:.1f}" font-family="Arial, Helvetica, sans-serif" font-size="8.8" fill="#64748B">'
                    f'<tspan>{esc_xml(fl)}</tspan></text>'
                )

    # Plane legend strips
    for leg in spec.get("planeLegend") or []:
        pal = PLANE_PALETTE.get(leg["plane"], PLANE_PALETTE["CONTROL"])
        body.append(
            f'<rect x="{leg["x"]}" y="{leg["y"]}" width="{leg["w"]}" height="{leg["h"]}" rx="8" fill="{pal["bg"]}" stroke="{pal["border"]}" stroke-width="1"/>'
        )
        prefix = f'{leg["plane"]}  '
        ltxt, lfs = fit_single_line_px(leg["text"], leg["w"] - 24 - est_text_width_px(prefix, 9.5, bold=True), 9.4, bold=False)
        body.append(
            f'<text x="{leg["x"] + 10}" y="{leg["y"] + leg["h"] / 2.0 + 3.2:.1f}" font-family="Arial, Helvetica, sans-serif" font-size="{lfs}">'
            f'<tspan font-weight="700" fill="{pal["text"]}">{esc_xml(leg["plane"])}</tspan>'
            f'<tspan fill="#1F2937">&#160;&#160;{esc_xml(ltxt)}</tspan></text>'
        )

    # Connectors (drawn before pills & circular badges so badges sit crisply on top)
    for e in spec.get("edges") or []:
        pts = resolve_edge_polyline(e, boxes)
        if len(pts) < 2:
            continue
        clr = str(e.get("stroke") or "#595959")
        sw = float(e.get("strokeWidth", 1.5))
        dash = ' stroke-dasharray="6,4"' if e.get("dashed") else ""
        mid = _mid(clr)
        m_start = f' marker-start="url(#{mid}_start)"' if e.get("bidirectional") else ""
        m_end = "" if e.get("noArrow") else f' marker-end="url(#{mid}_end)"'
        d = _rounded_ortho_svg_path(pts, float(e.get("cornerRadius", 6.0)))
        body.append(
            f'<path data-edge-id="{esc_xml(e["id"])}" d="{d}" fill="none" stroke="{clr}" stroke-width="{sw}" '
            f'stroke-linejoin="round" stroke-linecap="round"{dash}{m_start}{m_end}/>'
        )
        if e.get("label"):
            lx = e.get("labelX")
            ly = e.get("labelY")
            if lx is None or ly is None:
                mid_idx = len(pts) // 2
                p_a, p_b = pts[max(0, mid_idx - 1)], pts[mid_idx]
                lx, ly = (p_a[0] + p_b[0]) / 2.0, (p_a[1] + p_b[1]) / 2.0
            ltxt = str(e["label"])
            if e.get("labelBg", True):
                bw = max(40.0, est_text_width_px(ltxt, 9.0, bold=True) + 14.0)
                body.append(
                    f'<rect x="{lx - bw / 2.0:.1f}" y="{ly - 9.0:.1f}" width="{bw:.1f}" height="18" rx="9" '
                    f'fill="#FFFFFF" stroke="#CBD5E1" stroke-width="0.9"/>'
                )
            body.append(
                f'<text x="{lx:.1f}" y="{ly + 3.1:.1f}" text-anchor="middle" font-family="Arial, Helvetica, sans-serif" '
                f'font-size="{e.get("labelSize", 9.0)}" font-weight="700" fill="{e.get("labelColor", "#334155")}">'
                f'<tspan>{esc_xml(ltxt)}</tspan></text>'
            )

    # Numbered circle step badges
    for cb in spec.get("circleBadges") or []:
        r = float(cb.get("r", 13))
        body.append(
            f'<circle cx="{cb["cx"]:.1f}" cy="{cb["cy"]:.1f}" r="{r:.1f}" fill="{cb.get("fill", "#1967D2")}"/>'
        )
        if cb.get("text"):
            fs = float(cb.get("fontSize", 11))
            body.append(
                f'<text x="{cb["cx"]:.1f}" y="{cb["cy"] + fs * 0.35:.1f}" text-anchor="middle" '
                f'font-family="Arial, Helvetica, sans-serif" font-size="{fs}" font-weight="700" fill="#FFFFFF">'
                f'{esc_xml(cb["text"])}</text>'
            )

    # Floating top-border plane badge pills (width always fits text!)
    for p in spec.get("pills") or []:
        pal = PLANE_PALETTE.get(p.get("plane", "CONTROL"), PLANE_PALETTE["CONTROL"])
        bg = p.get("bg") or pal["bg"]
        bd = p.get("border") or pal["border"]
        tc = p.get("textColor") or pal["text"]
        ptxt = str(p["text"])
        body.append(
            f'<rect data-node-id="{esc_xml(p["id"])}" x="{p["x"]}" y="{p["y"]}" width="{p["w"]}" height="{p["h"]}" '
            f'rx="{p["h"] / 2.0:.1f}" fill="{bg}" stroke="{bd}" stroke-width="1"/>'
        )
        body.append(
            f'<text x="{p["x"] + p["w"] / 2.0:.1f}" y="{p["y"] + p["h"] / 2.0 + 3.0:.1f}" text-anchor="middle" '
            f'font-family="Arial, Helvetica, sans-serif" font-size="8.5" font-weight="700" fill="{tc}">'
            f'<tspan>{esc_xml(ptxt)}</tspan></text>'
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {cw} {ch}" '
        f'style="width:100%;height:auto;display:block;background:#FFFFFF;">\n'
        f'  <defs>{"".join(defs)}</defs>\n'
        f'  ' + "\n  ".join(body) + "\n</svg>\n"
    )


# ===========================================================================
# TARGET 3: 100% NATIVE EDITABLE DRAWINGML SLIDE EMITTER (pic=0)
# ===========================================================================

def _ox_ln(color: Optional[str], width_pt: float = 1.0, dashed: bool = False, head_arrow: bool = False, tail_arrow: bool = False) -> str:
    if not color or color == "none":
        return "<a:ln><a:noFill/></a:ln>"
    w_emu = max(9525, round(width_pt * 12700))
    dash_xml = '<a:prstDash val="dash"/>' if dashed else '<a:prstDash val="solid"/>'
    head_xml = '<a:headEnd type="triangle" w="med" len="med"/>' if head_arrow else '<a:headEnd type="none"/>'
    tail_xml = '<a:tailEnd type="triangle" w="med" len="med"/>' if tail_arrow else '<a:tailEnd type="none"/>'
    return (
        f'<a:ln w="{w_emu}" cap="flat" cmpd="sng"><a:solidFill><a:srgbClr val="{hex6(color)}"/></a:solidFill>'
        f'{dash_xml}<a:round/>{head_xml}{tail_xml}</a:ln>'
    )


def _ox_p(runs: List[Dict[str, Any]], algn: str = "l", spc_bef_pt: float = 0.0, ln_spc_pct: int = 112000) -> str:
    rxml = []
    for r in runs:
        sz = max(400, round(float(r.get("pt", 8.5)) * 100))
        b = ' b="1"' if r.get("bold") else ' b="0"'
        clr = hex6(r.get("color", "#202124"))
        face = "Courier New" if r.get("mono") else "Arial"
        hlink = f'<a:hlinkClick r:id="{esc_xml(r["hlinkRId"])}"/>' if r.get("hlinkRId") else ""
        rxml.append(
            f'<a:r><a:rPr lang="en-US" sz="{sz}"{b} dirty="0"><a:solidFill><a:srgbClr val="{clr}"/></a:solidFill>'
            f'<a:latin typeface="{face}"/>{hlink}</a:rPr><a:t>{esc_xml(r.get("text", ""))}</a:t></a:r>'
        )
    sb = round(spc_bef_pt * 100)
    return (
        f'<a:p><a:pPr algn="{algn}"><a:lnSpc><a:spcPct val="{ln_spc_pct}"/></a:lnSpc>'
        f'<a:spcBef><a:spcPts val="{sb}"/></a:spcBef><a:spcAft><a:spcPts val="0"/></a:spcAft><a:buNone/></a:pPr>'
        f'{"".join(rxml)}</a:p>'
    )


def _ox_rect(
    sid: int,
    name: str,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    prst: str = "roundRect",
    adj: int = 12000,
    fill: Optional[str] = "#FFFFFF",
    stroke: Optional[str] = "none",
    stroke_pt: float = 0.9,
    dashed: bool = False,
    anchor: str = "ctr",
    wrap: str = "square",
    l_ins: int = 53340,
    r_ins: int = 53340,
    t_ins: int = 30480,
    b_ins: int = 30480,
    paragraphs: Optional[List[str]] = None,
    emu_scale: float = EMU_PER_PX,
    ox_emu: int = 0,
    oy_emu: int = 0,
) -> str:
    fill_xml = "<a:noFill/>" if (not fill or fill == "none") else f'<a:solidFill><a:srgbClr val="{hex6(fill)}"/></a:solidFill>'
    av = f'<a:avLst><a:gd name="adj" fmla="val {adj}"/></a:avLst>' if prst == "roundRect" else "<a:avLst/>"
    if paragraphs:
        body = f'<p:txBody><a:bodyPr wrap="{wrap}" lIns="{l_ins}" tIns="{t_ins}" rIns="{r_ins}" bIns="{b_ins}" anchor="{anchor}"><a:noAutofit/></a:bodyPr><a:lstStyle/>{"".join(paragraphs)}</p:txBody>'
    else:
        body = '<p:txBody><a:bodyPr wrap="square" anchor="ctr"/><a:lstStyle/><a:p><a:endParaRPr lang="en-US"/></a:p></p:txBody>'
    x_e = ox_emu + int(round(float(x) * emu_scale))
    y_e = oy_emu + int(round(float(y) * emu_scale))
    w_e = max(12700, int(round(float(w) * emu_scale)))
    h_e = max(12700, int(round(float(h) * emu_scale)))
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{sid}" name="{esc_xml(name)}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{x_e}" y="{y_e}"/>'
        f'<a:ext cx="{w_e}" cy="{h_e}"/></a:xfrm>'
        f'<a:prstGeom prst="{prst}">{av}</a:prstGeom>{fill_xml}{_ox_ln(stroke, stroke_pt, dashed)}</p:spPr>{body}</p:sp>'
    )


def _ox_conn(
    edge: Dict[str, Any],
    pts: List[Tuple[float, float]],
    next_id,
    *,
    emu_scale: float = EMU_PER_PX,
    ox_emu: int = 0,
    oy_emu: int = 0,
) -> List[str]:
    xs = [ox_emu + int(round(float(p[0]) * emu_scale)) for p in pts]
    ys = [oy_emu + int(round(float(p[1]) * emu_scale)) for p in pts]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    bw = max(MIN_CUSTGEOM_EMU, max_x - min_x)
    bh = max(MIN_CUSTGEOM_EMU, max_y - min_y)
    cmds = []
    for i, p in enumerate(pts):
        rx = ox_emu + int(round(float(p[0]) * emu_scale)) - min_x
        ry = oy_emu + int(round(float(p[1]) * emu_scale)) - min_y
        cmds.append(f'<a:moveTo><a:pt x="{rx}" y="{ry}"/></a:moveTo>' if i == 0 else f'<a:lnTo><a:pt x="{rx}" y="{ry}"/></a:lnTo>')
    clr = edge.get("stroke") or "#595959"
    pt_scale = emu_scale / float(EMU_PER_PX)
    spt = float(edge.get("strokeWidth", 1.5)) * 0.72 * pt_scale
    no_arr = bool(edge.get("noArrow"))
    out = [
        f'<p:sp><p:nvSpPr><p:cNvPr id="{next_id()}" name="edge_{esc_xml(edge["id"])}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{min_x}" y="{min_y}"/><a:ext cx="{bw}" cy="{bh}"/></a:xfrm>'
        f'<a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/><a:rect l="l" t="t" r="r" b="b"/>'
        f'<a:pathLst><a:path w="{bw}" h="{bh}" extrusionOk="0">{"".join(cmds)}</a:path></a:pathLst></a:custGeom>'
        f'<a:noFill/>{_ox_ln(clr, spt, bool(edge.get("dashed")), bool(edge.get("bidirectional")), not no_arr)}</p:spPr></p:sp>'
    ]
    if edge.get("label"):
        mid_i = len(pts) // 2
        pa, pb = pts[max(0, mid_i - 1)], pts[mid_i]
        lx = float(edge["labelX"]) if edge.get("labelX") is not None else (pa[0] + pb[0]) / 2.0
        ly = float(edge["labelY"]) if edge.get("labelY") is not None else (pa[1] + pb[1]) / 2.0
        ltxt = str(edge["label"])
        lbl_w = max(50.0, est_text_width_px(ltxt, 9.0, bold=True) + 18.0)
        out.append(_ox_rect(
            next_id(), f"edge_lbl_{edge['id']}", lx - lbl_w / 2.0, ly - 9.0, lbl_w, 18.0,
            adj=50000, fill="#FFFFFF", stroke="#CBD5E1", stroke_pt=0.6 * pt_scale,
            wrap="none", l_ins=int(round(7620 * pt_scale)), r_ins=int(round(7620 * pt_scale)), t_ins=0, b_ins=0,
            paragraphs=[_ox_p([{"text": ltxt, "pt": max(4.5, 6.0 * pt_scale), "bold": True, "color": "#334155"}], "ctr", 0, 100000)],
            emu_scale=emu_scale, ox_emu=ox_emu, oy_emu=oy_emu,
        ))
    return out


_KAPPA = 0.5522847498


def _hex6_opt(c: Any) -> Optional[str]:
    s = str(c or "").strip().lstrip("#")
    if len(s) == 3 and re.fullmatch(r"[0-9a-fA-F]{3}", s):
        return (s[0] * 2 + s[1] * 2 + s[2] * 2).upper()
    if re.fullmatch(r"[0-9a-fA-F]{6}", s):
        return s.upper()
    return None


def _arc_to_cubic_beziers(
    x1: float, y1: float, rx_in: float, ry_in: float, phi_deg: float, laf: int, sf: int, x2: float, y2: float
) -> List[Tuple[float, float, float, float, float, float]]:
    if math.hypot(x2 - x1, y2 - y1) < 1e-9:
        return []
    rx, ry = abs(rx_in), abs(ry_in)
    if rx < 1e-9 or ry < 1e-9:
        return [(x1, y1, x2, y2, x2, y2)]
    phi = math.radians(phi_deg)
    cos_p, sin_p = math.cos(phi), math.sin(phi)
    dx2, dy2 = (x1 - x2) / 2.0, (y1 - y2) / 2.0
    x1p = cos_p * dx2 + sin_p * dy2
    y1p = -sin_p * dx2 + cos_p * dy2
    rx2, ry2 = rx * rx, ry * ry
    x1p2, y1p2 = x1p * x1p, y1p * y1p
    lam = x1p2 / rx2 + y1p2 / ry2
    if lam > 1.0:
        s = math.sqrt(lam)
        rx *= s
        ry *= s
        rx2, ry2 = rx * rx, ry * ry
    sign = -1.0 if (bool(laf) == bool(sf)) else 1.0
    num = max(0.0, rx2 * ry2 - rx2 * y1p2 - ry2 * x1p2)
    den = rx2 * y1p2 + ry2 * x1p2
    coef = 0.0 if den < 1e-12 else sign * math.sqrt(num / den)
    cxp = coef * ((rx * y1p) / ry)
    cyp = coef * (-(ry * x1p) / rx)
    cx = cos_p * cxp - sin_p * cyp + (x1 + x2) / 2.0
    cy = sin_p * cxp + cos_p * cyp + (y1 + y2) / 2.0

    def _vec_ang(ux: float, uy: float, vx: float, vy: float) -> float:
        dot = ux * vx + uy * vy
        ln = math.hypot(ux, uy) * math.hypot(vx, vy)
        cos_a = max(-1.0, min(1.0, (dot / ln) if ln else 1.0))
        ang = math.acos(cos_a)
        return -ang if (ux * vy - uy * vx < 0) else ang

    theta1 = _vec_ang(1.0, 0.0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    d_theta = _vec_ang((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    if not sf and d_theta > 0:
        d_theta -= 2.0 * math.pi
    if sf and d_theta < 0:
        d_theta += 2.0 * math.pi

    segs = max(1, math.ceil(abs(d_theta) / (math.pi / 2.0)))
    delta = d_theta / segs
    alpha = (4.0 / 3.0) * math.tan(delta / 4.0)
    out: List[Tuple[float, float, float, float, float, float]] = []
    for i in range(segs):
        t1 = theta1 + i * delta
        t2 = t1 + delta
        c1, s1 = math.cos(t1), math.sin(t1)
        c2, s2 = math.cos(t2), math.sin(t2)
        raw_pts = [
            (c1 - alpha * s1, s1 + alpha * c1),
            (c2 + alpha * s2, s2 - alpha * c2),
            (c2, s2),
        ]
        pts = [(cos_p * rx * px - sin_p * ry * py + cx, sin_p * rx * px + cos_p * ry * py + cy) for px, py in raw_pts]
        out.append((pts[0][0], pts[0][1], pts[1][0], pts[1][1], pts[2][0], pts[2][1]))
    return out


def _parse_svg_path_data(d: str) -> List[Dict[str, Any]]:
    tokens: List[Tuple[str, Any]] = []
    for m in re.finditer(r"([MmLlHhVvCcSsQqTtAaZz])|([+-]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?)", d or ""):
        if m.group(1):
            tokens.append(("cmd", m.group(1)))
        else:
            tokens.append(("num", float(m.group(2))))
    cmds: List[Dict[str, Any]] = []
    i = 0
    cx = cy = sx = sy = prev_c2x = prev_c2y = prev_qx = prev_qy = 0.0
    prev_cmd = cur_cmd = ""

    def _read_num() -> float:
        nonlocal i
        if i < len(tokens) and tokens[i][0] == "num":
            v = float(tokens[i][1])
            i += 1
            return v
        return 0.0

    while i < len(tokens):
        if tokens[i][0] == "cmd":
            cur_cmd = str(tokens[i][1])
            i += 1
        elif cur_cmd == "M":
            cur_cmd = "L"
        elif cur_cmd == "m":
            cur_cmd = "l"

        if cur_cmd in ("Z", "z"):
            cmds.append({"op": "Z"})
            cx, cy = sx, sy
            prev_cmd, cur_cmd = cur_cmd, ""
        elif cur_cmd in ("M", "m"):
            x, y = _read_num(), _read_num()
            cx = cx + x if cur_cmd == "m" else x
            cy = cy + y if cur_cmd == "m" else y
            sx, sy = cx, cy
            cmds.append({"op": "M", "x": cx, "y": cy})
            prev_cmd = cur_cmd
        elif cur_cmd in ("L", "l"):
            x, y = _read_num(), _read_num()
            cx = cx + x if cur_cmd == "l" else x
            cy = cy + y if cur_cmd == "l" else y
            cmds.append({"op": "L", "x": cx, "y": cy})
            prev_cmd = cur_cmd
        elif cur_cmd in ("H", "h"):
            x = _read_num()
            cx = cx + x if cur_cmd == "h" else x
            cmds.append({"op": "L", "x": cx, "y": cy})
            prev_cmd = cur_cmd
        elif cur_cmd in ("V", "v"):
            y = _read_num()
            cy = cy + y if cur_cmd == "v" else y
            cmds.append({"op": "L", "x": cx, "y": cy})
            prev_cmd = cur_cmd
        elif cur_cmd in ("C", "c"):
            x1, y1, x2, y2, x, y = _read_num(), _read_num(), _read_num(), _read_num(), _read_num(), _read_num()
            rel = cur_cmd == "c"
            ax1, ay1 = (cx + x1, cy + y1) if rel else (x1, y1)
            ax2, ay2 = (cx + x2, cy + y2) if rel else (x2, y2)
            ax, ay = (cx + x, cy + y) if rel else (x, y)
            cmds.append({"op": "C", "x1": ax1, "y1": ay1, "x2": ax2, "y2": ay2, "x": ax, "y": ay})
            prev_c2x, prev_c2y, cx, cy, prev_cmd = ax2, ay2, ax, ay, cur_cmd
        elif cur_cmd in ("S", "s"):
            x2, y2, x, y = _read_num(), _read_num(), _read_num(), _read_num()
            rel = cur_cmd == "s"
            has_c = prev_cmd in ("C", "c", "S", "s")
            ax1 = (2.0 * cx - prev_c2x) if has_c else cx
            ay1 = (2.0 * cy - prev_c2y) if has_c else cy
            ax2, ay2 = (cx + x2, cy + y2) if rel else (x2, y2)
            ax, ay = (cx + x, cy + y) if rel else (x, y)
            cmds.append({"op": "C", "x1": ax1, "y1": ay1, "x2": ax2, "y2": ay2, "x": ax, "y": ay})
            prev_c2x, prev_c2y, cx, cy, prev_cmd = ax2, ay2, ax, ay, cur_cmd
        elif cur_cmd in ("Q", "q"):
            qx, qy, x, y = _read_num(), _read_num(), _read_num(), _read_num()
            rel = cur_cmd == "q"
            aqx, aqy = (cx + qx, cy + qy) if rel else (qx, qy)
            ax, ay = (cx + x, cy + y) if rel else (x, y)
            ax1, ay1 = cx + (2.0 / 3.0) * (aqx - cx), cy + (2.0 / 3.0) * (aqy - cy)
            ax2, ay2 = ax + (2.0 / 3.0) * (aqx - ax), ay + (2.0 / 3.0) * (aqy - ay)
            cmds.append({"op": "C", "x1": ax1, "y1": ay1, "x2": ax2, "y2": ay2, "x": ax, "y": ay})
            prev_qx, prev_qy, cx, cy, prev_cmd = aqx, aqy, ax, ay, cur_cmd
        elif cur_cmd in ("T", "t"):
            x, y = _read_num(), _read_num()
            rel = cur_cmd == "t"
            has_q = prev_cmd in ("Q", "q", "T", "t")
            aqx = (2.0 * cx - prev_qx) if has_q else cx
            aqy = (2.0 * cy - prev_qy) if has_q else cy
            ax, ay = (cx + x, cy + y) if rel else (x, y)
            ax1, ay1 = cx + (2.0 / 3.0) * (aqx - cx), cy + (2.0 / 3.0) * (aqy - cy)
            ax2, ay2 = ax + (2.0 / 3.0) * (aqx - ax), ay + (2.0 / 3.0) * (aqy - ay)
            cmds.append({"op": "C", "x1": ax1, "y1": ay1, "x2": ax2, "y2": ay2, "x": ax, "y": ay})
            prev_qx, prev_qy, cx, cy, prev_cmd = aqx, aqy, ax, ay, cur_cmd
        elif cur_cmd in ("A", "a"):
            rx, ry, rot, laf, sf, x, y = (
                _read_num(), _read_num(), _read_num(), _read_num(), _read_num(), _read_num(), _read_num()
            )
            rel = cur_cmd == "a"
            ax, ay = (cx + x, cy + y) if rel else (x, y)
            for seg in _arc_to_cubic_beziers(cx, cy, rx, ry, rot, 1 if laf else 0, 1 if sf else 0, ax, ay):
                cmds.append({"op": "C", "x1": seg[0], "y1": seg[1], "x2": seg[2], "y2": seg[3], "x": seg[4], "y": seg[5]})
            cx, cy, prev_cmd = ax, ay, cur_cmd
        else:
            i += 1
    return cmds


def _ellipse_cmds(cx: float, cy: float, rx: float, ry: float) -> List[Dict[str, Any]]:
    kx, ky = rx * _KAPPA, ry * _KAPPA
    return [
        {"op": "M", "x": cx, "y": cy - ry},
        {"op": "C", "x1": cx + kx, "y1": cy - ry, "x2": cx + rx, "y2": cy - ky, "x": cx + rx, "y": cy},
        {"op": "C", "x1": cx + rx, "y1": cy + ky, "x2": cx + kx, "y2": cy + ry, "x": cx, "y": cy + ry},
        {"op": "C", "x1": cx - kx, "y1": cy + ry, "x2": cx - rx, "y2": cy + ky, "x": cx - rx, "y": cy},
        {"op": "C", "x1": cx - rx, "y1": cy - ky, "x2": cx - kx, "y2": cy - ry, "x": cx, "y": cy - ry},
        {"op": "Z"},
    ]


def _round_rect_cmds(x: float, y: float, w: float, h: float, r_in: float) -> List[Dict[str, Any]]:
    r = max(0.0, min(r_in or 0.0, w / 2.0, h / 2.0))
    if r < 1e-6:
        return [{"op": "M", "x": x, "y": y}, {"op": "L", "x": x + w, "y": y}, {"op": "L", "x": x + w, "y": y + h}, {"op": "L", "x": x, "y": y + h}, {"op": "Z"}]
    k = r * _KAPPA
    return [
        {"op": "M", "x": x + r, "y": y},
        {"op": "L", "x": x + w - r, "y": y},
        {"op": "C", "x1": x + w - r + k, "y1": y, "x2": x + w, "y2": y + r - k, "x": x + w, "y": y + r},
        {"op": "L", "x": x + w, "y": y + h - r},
        {"op": "C", "x1": x + w, "y1": y + h - r + k, "x2": x + w - r + k, "y2": y + h, "x": x + w - r, "y": y + h},
        {"op": "L", "x": x + r, "y": y + h},
        {"op": "C", "x1": x + r - k, "y1": y + h, "x2": x, "y2": y + h - r + k, "x": x, "y": y + h - r},
        {"op": "L", "x": x, "y": y + r},
        {"op": "C", "x1": x, "y1": y + r - k, "x2": x + r - k, "y2": y, "x": x + r, "y": y},
        {"op": "Z"},
    ]


def compile_icon_to_ooxml_shapes(
    icon_key: str,
    px_x: float,
    px_y: float,
    px_size: float,
    next_id,
    *,
    emu_scale: float = EMU_PER_PX,
    ox_emu: int = 0,
    oy_emu: int = 0,
) -> List[str]:
    """Compiles an official GCP SVG icon into pure native DrawingML <a:custGeom> shapes (pic=0, 1:1 SVG parity)."""
    icons = load_gcp_icons()
    rec = icons.get(icon_key) or icons.get("gcp_cloud")
    if not rec:
        return []
    vb_parts = [float(v) for v in str(rec.get("viewBox") or "0 0 24 24").split()]
    vb_w = vb_parts[2] if len(vb_parts) >= 3 and vb_parts[2] > 0 else 24.0
    vb_h = vb_parts[3] if len(vb_parts) >= 4 and vb_parts[3] > 0 else 24.0
    scale_emu = (float(px_size) * emu_scale) / vb_w
    base_off_x = ox_emu + int(round(float(px_x) * emu_scale))
    base_off_y = oy_emu + int(round(float(px_y) * emu_scale))

    primitives: List[Dict[str, Any]] = []
    stack: List[Tuple[float, float]] = [(0.0, 0.0)]
    tag_re = re.compile(r"</g>|<g\b([^>]*)>|<(path|rect|circle|ellipse|polygon|line|polyline)\b([^>]*?)/?>")
    attr_re = re.compile(r'([a-zA-Z0-9_-]+)\s*=\s*"([^"]*)"')
    for m in tag_re.finditer(str(rec.get("inner") or "")):
        raw = m.group(0)
        if raw == "</g>":
            if len(stack) > 1:
                stack.pop()
            continue
        if raw.startswith("<g"):
            tx, ty = stack[-1]
            tm = re.search(r"translate\(\s*([+-]?[\d.]+)(?:[\s,]+([+-]?[\d.]+))?\s*\)", m.group(1) or "")
            if tm:
                tx += float(tm.group(1) or 0.0)
                ty += float(tm.group(2) or 0.0)
            stack.append((tx, ty))
            continue
        attrs = {am.group(1): am.group(2) for am in attr_re.finditer(m.group(3) or "")}
        primitives.append({"tag": m.group(2), "attrs": attrs, "tx": stack[-1][0], "ty": stack[-1][1]})

    shapes: List[str] = []
    safe_key = re.sub(r"[^a-zA-Z0-9_]", "_", str(icon_key or "gcp_cloud"))
    for p in primitives:
        attrs = p["attrs"]
        f_raw = attrs.get("fill")
        f_hex = None if f_raw == "none" else (_hex6_opt(f_raw) if f_raw else None)
        s_raw = attrs.get("stroke")
        s_hex = _hex6_opt(s_raw) if (s_raw and s_raw != "none") else None
        if not f_hex and not s_hex:
            continue
        fill_xml = f'<a:solidFill><a:srgbClr val="{f_hex}"/></a:solidFill>' if f_hex else "<a:noFill/>"
        if s_hex:
            sw_px = float(attrs.get("stroke-width") or 1.5) * (float(px_size) / vb_w)
            sw_emu = max(6350, int(round(sw_px * emu_scale)))
            cap = ' cap="rnd"' if attrs.get("stroke-linecap") == "round" else ""
            dash = '<a:prstDash val="sysDash"/>' if attrs.get("stroke-dasharray") else ""
            join = "<a:round/>" if attrs.get("stroke-linejoin") == "round" else ""
            ln_xml = f'<a:ln w="{sw_emu}"{cap}><a:solidFill><a:srgbClr val="{s_hex}"/></a:solidFill>{dash}{join}</a:ln>'
        else:
            ln_xml = "<a:ln><a:noFill/></a:ln>"

        tag = p["tag"]
        cmds: List[Dict[str, Any]] = []
        if tag == "rect":
            w, h = float(attrs.get("width") or 0), float(attrs.get("height") or 0)
            if w <= 0 or h <= 0:
                continue
            cmds = _round_rect_cmds(float(attrs.get("x") or 0), float(attrs.get("y") or 0), w, h, float(attrs.get("rx") or 0))
        elif tag == "circle":
            r = float(attrs.get("r") or 0)
            if r <= 0:
                continue
            cmds = _ellipse_cmds(float(attrs.get("cx") or 0), float(attrs.get("cy") or 0), r, r)
        elif tag == "ellipse":
            rx, ry = float(attrs.get("rx") or 0), float(attrs.get("ry") or 0)
            if rx <= 0 or ry <= 0:
                continue
            cmds = _ellipse_cmds(float(attrs.get("cx") or 0), float(attrs.get("cy") or 0), rx, ry)
        elif tag in ("polygon", "polyline"):
            nums = [float(n) for n in re.split(r"[\s,]+", (attrs.get("points") or "").strip()) if n]
            for k in range(0, len(nums) - 1, 2):
                cmds.append({"op": "M" if k == 0 else "L", "x": nums[k], "y": nums[k + 1]})
            if tag == "polygon" and len(cmds) >= 2:
                cmds.append({"op": "Z"})
        elif tag == "line":
            cmds = [
                {"op": "M", "x": float(attrs.get("x1") or 0), "y": float(attrs.get("y1") or 0)},
                {"op": "L", "x": float(attrs.get("x2") or 0), "y": float(attrs.get("y2") or 0)},
            ]
        elif tag == "path":
            cmds = _parse_svg_path_data(attrs.get("d") or "")
        if not cmds:
            continue

        t_cmds: List[Dict[str, Any]] = []
        min_x = 0
        min_y = 0
        max_x = int(round(vb_w * scale_emu))
        max_y = int(round(vb_h * scale_emu))
        tx, ty = p["tx"], p["ty"]
        for c in cmds:
            op = c["op"]
            if op == "Z":
                t_cmds.append(c)
            elif op in ("M", "L"):
                x = int(round((c["x"] + tx) * scale_emu))
                y = int(round((c["y"] + ty) * scale_emu))
                min_x, min_y = min(min_x, x), min(min_y, y)
                max_x, max_y = max(max_x, x), max(max_y, y)
                t_cmds.append({"op": op, "x": x, "y": y})
            elif op == "C":
                x1, y1 = int(round((c["x1"] + tx) * scale_emu)), int(round((c["y1"] + ty) * scale_emu))
                x2, y2 = int(round((c["x2"] + tx) * scale_emu)), int(round((c["y2"] + ty) * scale_emu))
                x, y = int(round((c["x"] + tx) * scale_emu)), int(round((c["y"] + ty) * scale_emu))
                for px_v, py_v in ((x1, y1), (x2, y2), (x, y)):
                    min_x, min_y = min(min_x, px_v), min(min_y, py_v)
                    max_x, max_y = max(max_x, px_v), max(max_y, py_v)
                t_cmds.append({"op": "C", "x1": x1, "y1": y1, "x2": x2, "y2": y2, "x": x, "y": y})
        box_w = max(MIN_CUSTGEOM_EMU, max_x - min_x)
        box_h = max(MIN_CUSTGEOM_EMU, max_y - min_y)
        path_parts = []
        for c in t_cmds:
            if c["op"] == "Z":
                path_parts.append("<a:close/>")
            elif c["op"] == "M":
                path_parts.append(f'<a:moveTo><a:pt x="{c["x"] - min_x}" y="{c["y"] - min_y}"/></a:moveTo>')
            elif c["op"] == "L":
                path_parts.append(f'<a:lnTo><a:pt x="{c["x"] - min_x}" y="{c["y"] - min_y}"/></a:lnTo>')
            else:
                path_parts.append(
                    f'<a:cubicBezTo><a:pt x="{c["x1"] - min_x}" y="{c["y1"] - min_y}"/>'
                    f'<a:pt x="{c["x2"] - min_x}" y="{c["y2"] - min_y}"/>'
                    f'<a:pt x="{c["x"] - min_x}" y="{c["y"] - min_y}"/></a:cubicBezTo>'
                )
        fill_attr = '' if f_hex else ' fill="none"'
        stroke_attr = '' if s_hex else ' stroke="0"'
        p_attrs = f'w="{box_w}" h="{box_h}"{fill_attr}{stroke_attr} extrusionOk="0"'
        shapes.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{next_id()}" name="ico_{safe_key}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{base_off_x + min_x}" y="{base_off_y + min_y}"/><a:ext cx="{box_w}" cy="{box_h}"/></a:xfrm>'
            f'<a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/><a:rect l="l" t="t" r="r" b="b"/>'
            f'<a:pathLst><a:path {p_attrs}>{"".join(path_parts)}</a:path></a:pathLst></a:custGeom>'
            f'{fill_xml}{ln_xml}</p:spPr></p:sp>'
        )
    return shapes


def compile_spec_to_ooxml_slide(spec: Dict[str, Any], footer_prefix: str, hlink_rid: str = "rId1") -> str:
    """Compiles a canonical diagram spec (16:9 or slim portrait) into native editable PPTX slide XML (pic=0, full SVG icon parity)."""
    counter = [2]

    def _nid() -> int:
        v = counter[0]
        counter[0] += 1
        return v

    cw = float(spec.get("canvasW") or CANVAS_W)
    ch = float(spec.get("canvasH") or CANVAS_H)
    if abs(cw - CANVAS_W) < 1.0 and abs(ch - CANVAS_H) < 1.0:
        emu_scale = float(EMU_PER_PX)
        ox_emu = 0
        oy_emu = 0
    else:
        slide_w_emu = 12192000.0
        avail_h_emu = 6610000.0  # reserve dedicated bottom footer band at y=6660000
        avail_w_emu = 11960000.0
        emu_scale = min(avail_w_emu / max(1.0, cw), avail_h_emu / max(1.0, ch))
        ox_emu = int(round((slide_w_emu - cw * emu_scale) / 2.0))
        oy_emu = int(round(max(0.0, (avail_h_emu - ch * emu_scale) / 2.0)))
    pt_scale = emu_scale / float(EMU_PER_PX)

    def _s_pt(v: float) -> float:
        return max(4.4, float(v) * pt_scale)

    def _s_ins(v: int) -> int:
        return int(round(float(v) * pt_scale))

    def _s_emu(px: float) -> int:
        return int(round(float(px) * emu_scale))

    def _r(sid: int, name: str, x: float, y: float, w: float, h: float, **kw: Any) -> str:
        if "stroke_pt" in kw:
            kw["stroke_pt"] = float(kw["stroke_pt"]) * pt_scale
        return _ox_rect(sid, name, x, y, w, h, emu_scale=emu_scale, ox_emu=ox_emu, oy_emu=oy_emu, **kw)

    def _ico(icon_key: str, px_x: float, px_y: float, px_size: float) -> List[str]:
        return compile_icon_to_ooxml_shapes(icon_key, px_x, px_y, px_size, _nid, emu_scale=emu_scale, ox_emu=ox_emu, oy_emu=oy_emu)

    boxes = _build_boxes_map(spec)
    shapes: List[str] = []

    if spec.get("quadTopBar"):
        sw = cw / 4.0
        for idx, clr in enumerate(("#4285F4", "#EA4335", "#FBBC04", "#34A853")):
            shapes.append(_r(_nid(), f"top_bar_{idx}", idx * sw, 0, sw, 6, prst="rect", fill=clr, stroke="none"))

    if spec.get("gcpBezel"):
        bz = spec["gcpBezel"]
        shapes.append(_r(
            _nid(), "gcp_bezel_outer", bz["x"], bz["y"], bz["w"], bz["h"],
            adj=3500, fill="#1A73E8", stroke="#1A73E8", stroke_pt=0.75, anchor="t",
            l_ins=_s_ins(152400), t_ins=_s_ins(30480),
            paragraphs=[_ox_p([{"text": bz.get("label", "Google Cloud"), "pt": _s_pt(11.6), "bold": True, "color": "#FFFFFF"}], "l")],
        ))
        shapes.append(_r(
            _nid(), "gcp_bezel_inner", bz["x"] + 12, bz["y"] + 38, bz["w"] - 24, bz["h"] - 50,
            adj=2800, fill="#FFFFFF", stroke="#1E293B", stroke_pt=0.85,
        ))

    top_right_xs = [float(p["x"]) for p in (spec.get("pills") or []) if float(p.get("y", 999)) < 60 and float(p.get("x", 0)) > cw * 0.45]
    title_max_w = (min(top_right_xs) - 56.0) if top_right_xs else float(cw - 64)
    if spec.get("title"):
        ty = float(spec.get("titleY", 12))
        t_sz = float(spec.get("titleSize", 20))
        # Apply conservative width margin for Google Slides bold Arial metrics so long titles NEVER wrap onto dividerY
        t_fit, t_fs = fit_single_line_px(spec["title"], title_max_w * 0.88, t_sz, bold=True)
        shapes.append(_r(
            _nid(), "t_main", 32, ty, title_max_w, 34, prst="rect", fill="none", stroke="none",
            wrap="none", l_ins=0, r_ins=0, t_ins=0, b_ins=0,
            paragraphs=[_ox_p([{"text": t_fit, "pt": _s_pt(t_fs * 0.68), "bold": True, "color": spec.get("titleColor", "#202124")}], "l")],
        ))
    if spec.get("subtitle"):
        sub_fit, sub_fs = fit_single_line_px(spec["subtitle"], title_max_w * 0.92, 11.0, bold=False)
        shapes.append(_r(
            _nid(), "t_sub", 32, float(spec.get("titleY", 12)) + 28, title_max_w, 18, prst="rect", fill="none", stroke="none",
            wrap="none", l_ins=0, r_ins=0, t_ins=0, b_ins=0,
            paragraphs=[_ox_p([{"text": sub_fit, "pt": _s_pt(sub_fs * 0.70), "color": "#5F6368"}], "l")],
        ))
    if spec.get("dividerY") is not None:
        shapes.append(_r(_nid(), "mc_div_line", 32, float(spec["dividerY"]), cw - 64, 2, prst="rect", fill="#DADCE0", stroke="none"))

    for z in spec.get("zones") or []:
        algn = "ctr" if z.get("titleAlign") == "center" else "l"
        paras = None
        if z.get("title"):
            paras = [_ox_p([{"text": z["title"], "pt": _s_pt(float(z.get("titleSize", 12)) * 0.66), "bold": True, "color": z.get("titleColor", "#1967D2")}], algn)]
            if z.get("subtitle"):
                paras.append(_ox_p([{"text": z["subtitle"], "pt": _s_pt(6.8), "color": "#475569"}], algn, 1.0 * pt_scale))
        shapes.append(_r(
            _nid(), z["id"], z["x"], z["y"], z["w"], z["h"],
            adj=min(18000, round((z.get("rx", 14) / max(1, min(z["w"], z["h"]))) * 100000)),
            fill=z.get("fill") or "#F8F9FA", stroke=z.get("stroke") or "#DADCE0",
            stroke_pt=float(z.get("strokeWidth", 1.2)) * 0.8, dashed=bool(z.get("dashed")),
            anchor="t", l_ins=_s_ins(68580), r_ins=_s_ins(68580), t_ins=_s_ins(45720), b_ins=_s_ins(22860), paragraphs=paras,
        ))

    for ll in spec.get("lifelines") or []:
        shapes.extend(_ox_conn({"id": ll["id"], "stroke": ll.get("stroke", "#94A3B8"), "strokeWidth": ll.get("strokeWidth", 1.1), "dashed": ll.get("dashed", True), "noArrow": not ll.get("arrowEnd")}, [(ll["x1"], ll["y1"]), (ll["x2"], ll["y2"])], _nid, emu_scale=emu_scale, ox_emu=ox_emu, oy_emu=oy_emu))

    for lbl in spec.get("labels") or []:
        algn = "ctr" if lbl.get("align") == "center" else ("r" if lbl.get("align") == "right" else "l")
        shapes.append(_r(
            _nid(), lbl["id"], lbl["x"], lbl["y"], lbl["w"], lbl["h"], prst="rect", fill="none", stroke="none",
            l_ins=0, r_ins=0, t_ins=0, b_ins=0,
            paragraphs=[_ox_p([{"text": lbl["text"], "pt": _s_pt(float(lbl.get("size", 13)) * 0.68), "bold": lbl.get("bold") is not False, "color": lbl.get("color", "#202124")}], algn)],
        ))

    for c in spec.get("cards") or []:
        is_ctr = bool(c.get("isContainer"))
        algn = "ctr" if c.get("align") == "center" else ("r" if c.get("align") == "right" else "l")
        il = (c.get("iconPos") or "left") if c.get("icon") else "none"
        isz = float(c.get("iconSize") or 20)
        pad_l = float(c.get("padL") if c.get("padL") is not None else 10)
        pad_r = float(c.get("padR") if c.get("padR") is not None else 8)
        pad_t = float(c.get("padT") or (8 if is_ctr else 4))
        if c.get("icon") and il in ("left", "header-left"):
            pad_l = max(pad_l, isz + 20.0)
        elif c.get("icon") and il == "top-left":
            pad_l = max(pad_l, isz + 20.0)
        paras = [
            _ox_p([{
                "text": ln.get("text", ""),
                "pt": _s_pt(float(ln.get("size") or 11) * 0.65),
                "bold": bool(ln.get("bold")),
                "mono": bool(ln.get("mono")),
                "color": ln.get("color") or ("#202124" if ln.get("bold") else "#5F6368"),
            }], algn, float(ln.get("gapTop") or 0) * 0.45 * pt_scale if li > 0 else 0.0, 108000)
            for li, ln in enumerate(c.get("lines") or [])
        ] or None

        # When icon sits on top, place card shell + native vector icon + dedicated text frame below icon (exact SVG parity)
        if c.get("icon") and il == "top":
            th = _measure_lines(c.get("lines") or [])
            total_b = isz + 8.0 + th
            top_y = max(float(c["y"]) + 10.0, float(c["y"]) + (float(c["h"]) - total_b) / 2.0)
            ix = float(c["x"]) + (float(c["w"]) - isz) / 2.0
            shapes.append(_r(
                _nid(), c["id"], c["x"], c["y"], c["w"], c["h"],
                adj=min(22000, round((c.get("rx", 12) / max(1, min(c["w"], c["h"]))) * 100000)),
                fill=c.get("fill") or "#FFFFFF",
                stroke=("none" if c.get("stroke") == "none" else (c.get("stroke") or "#DADCE0")),
                stroke_pt=float(c.get("strokeWidth", 1.2)) * 0.8, dashed=bool(c.get("dashed")),
                paragraphs=None,
            ))
            shapes.extend(_ico(c["icon"], ix, top_y, isz))
            if paras:
                shapes.append(_r(
                    _nid(), f"{c['id']}_txt", c["x"], top_y + isz + 6.0, c["w"], max(20.0, float(c["y"]) + float(c["h"]) - (top_y + isz + 10.0)),
                    prst="rect", fill="none", stroke="none", anchor="t",
                    l_ins=_s_emu(max(8, pad_l)), r_ins=_s_emu(max(6, pad_r)), t_ins=0, b_ins=0,
                    paragraphs=paras,
                ))
        else:
            shapes.append(_r(
                _nid(), c["id"], c["x"], c["y"], c["w"], c["h"],
                adj=min(22000, round((c.get("rx", 12) / max(1, min(c["w"], c["h"]))) * 100000)),
                fill=c.get("fill") or "#FFFFFF",
                stroke=("none" if c.get("stroke") == "none" else (c.get("stroke") or "#DADCE0")),
                stroke_pt=float(c.get("strokeWidth", 1.2)) * 0.8, dashed=bool(c.get("dashed")),
                anchor="t" if is_ctr else "ctr",
                l_ins=_s_emu(max(8, pad_l)),
                r_ins=_s_emu(max(6, pad_r)),
                t_ins=_s_emu(pad_t),
                b_ins=_s_emu(c.get("padB") or 4),
                paragraphs=paras,
            ))
            if c.get("icon"):
                ix = float(c["x"]) + 12.0
                iy = (float(c["y"]) + 10.0) if il == "top-left" else (float(c["y"]) + (float(c["h"]) - isz) / 2.0)
                if il == "header-left" and str(c.get("fill", "")).upper() in ("#1A73E8", "#0F172A", "#174EA6", "#188038", "#0D253F", "#155E75"):
                    r_halo = isz / 2.0 + 3.0
                    shapes.append(_r(
                        _nid(), f"{c['id']}_halo", ix + isz / 2.0 - r_halo, iy + isz / 2.0 - r_halo,
                        r_halo * 2.0, r_halo * 2.0, prst="ellipse", fill="#FFFFFF", stroke="none",
                    ))
                shapes.extend(_ico(c["icon"], ix, iy, isz))

        if c.get("topAccent"):
            shapes.append(_r(_nid(), f"{c['id']}_acc", float(c["x"]) + 1, c["y"], float(c["w"]) - 2, 5, adj=25000, fill=c["topAccent"], stroke="none"))

        for tile in c.get("tiles") or []:
            shapes.append(_r(
                _nid(), tile["id"], tile["x"], tile["y"], tile["w"], tile["h"],
                adj=20000, fill=tile.get("fill", "#F8FAFC"), stroke=tile.get("stroke", "#CBD5E1"), stroke_pt=0.75,
                paragraphs=None,
            ))
            tisz = float(tile.get("iconSize") or 24)
            tix = float(tile["x"]) + (float(tile["w"]) - tisz) / 2.0
            tiy = float(tile["y"]) + (6.0 if tile.get("label") else (float(tile["h"]) - tisz) / 2.0)
            if tile.get("icon"):
                shapes.extend(_ico(tile["icon"], tix, tiy, tisz))
            if tile.get("label"):
                tl_txt, tl_fs = fit_single_line_px(str(tile["label"]), max(28.0, float(tile["w"]) - 6.0), 8.6, bold=True)
                shapes.append(_r(
                    _nid(), f"{tile['id']}_lbl", tile["x"], float(tile["y"]) + float(tile["h"]) - 18.0, tile["w"], 16.0,
                    prst="rect", fill="none", stroke="none", wrap="none", l_ins=0, r_ins=0, t_ins=0, b_ins=0,
                    paragraphs=[_ox_p([{"text": tl_txt, "pt": _s_pt(tl_fs * 0.68), "bold": True, "color": tile.get("labelColor", "#1F2937")}], "ctr", 0, 100000)],
                ))

    for b in spec.get("bars") or []:
        shapes.append(_r(_nid(), b["id"], b["x"], b["y"], b["w"], b["h"], adj=20000, fill=b.get("fill", "#0F172A"), stroke="none"))

    g = spec.get("planeGuide")
    if g:
        shapes.append(_r(
            _nid(), g["id"], g["x"], g["y"], g["w"], g["h"], adj=6000,
            fill="#F8FAFC", stroke="#CBD5E1", stroke_pt=0.85, anchor="t", l_ins=_s_ins(91440), t_ins=_s_ins(45720),
            paragraphs=[_ox_p([{"text": g["title"], "pt": _s_pt(7.0), "bold": True, "color": "#0F172A"}], "l")],
        ))
        rows = g.get("rows") or []
        foot_h = 26 if g.get("footnote") else 0
        rh = int((g["h"] - 34 - foot_h - 6 * max(0, len(rows) - 1)) / max(1, len(rows)))
        for idx, r in enumerate(rows):
            pal = PLANE_PALETTE.get(r["plane"], PLANE_PALETTE["CONTROL"])
            ry = g["y"] + 28 + idx * (rh + 6)
            shapes.append(_r(
                _nid(), f"{g['id']}_r{idx}", g["x"] + 10, ry, g["w"] - 20, rh, adj=12000,
                fill=pal["bg"], stroke=pal["border"], stroke_pt=0.7, anchor="ctr",
                paragraphs=[
                    _ox_p([{"text": f'{r["plane"]} PLANE  ', "pt": _s_pt(6.8), "bold": True, "color": pal["text"]}, {"text": r["headline"], "pt": _s_pt(6.8), "bold": True, "color": "#0F172A"}], "l"),
                    _ox_p([{"text": r["detail"], "pt": _s_pt(6.3), "color": "#475569"}], "l", 1.5 * pt_scale),
                ],
            ))
        if g.get("footnote"):
            shapes.append(_r(
                _nid(), f"{g['id']}_foot", g["x"] + 10, g["y"] + g["h"] - foot_h + 1, g["w"] - 20, foot_h - 2,
                prst="rect", fill="none", stroke="none", anchor="t",
                l_ins=_s_ins(30480), r_ins=_s_ins(30480), t_ins=0, b_ins=0,
                paragraphs=[_ox_p([{"text": g["footnote"], "pt": _s_pt(5.6), "color": "#64748B"}], "l", 0.0, 108000)],
            ))

    for leg in spec.get("planeLegend") or []:
        pal = PLANE_PALETTE.get(leg["plane"], PLANE_PALETTE["CONTROL"])
        shapes.append(_r(
            _nid(), leg["id"], leg["x"], leg["y"], leg["w"], leg["h"], adj=18000,
            fill=pal["bg"], stroke=pal["border"], stroke_pt=0.7,
            paragraphs=[_ox_p([{"text": f'{leg["plane"]}  ', "pt": _s_pt(6.8), "bold": True, "color": pal["text"]}, {"text": leg["text"], "pt": _s_pt(6.4), "color": "#1F2937"}], "l")],
        ))

    for e in spec.get("edges") or []:
        pts = resolve_edge_polyline(e, boxes)
        if len(pts) >= 2:
            shapes.extend(_ox_conn(e, pts, _nid, emu_scale=emu_scale, ox_emu=ox_emu, oy_emu=oy_emu))

    for cb in spec.get("circleBadges") or []:
        r = cb.get("r", 13)
        shapes.append(_r(
            _nid(), cb["id"], cb["cx"] - r, cb["cy"] - r, r * 2, r * 2, prst="ellipse",
            fill=cb.get("fill", "#1967D2"), stroke="none", l_ins=0, r_ins=0, t_ins=0, b_ins=0,
            paragraphs=[_ox_p([{"text": str(cb.get("text", "")), "pt": _s_pt(float(cb.get("fontSize", 11)) * 0.68), "bold": True, "color": "#FFFFFF"}], "ctr")],
        ))

    for p in spec.get("pills") or []:
        pal = PLANE_PALETTE.get(p.get("plane", "CONTROL"), PLANE_PALETTE["CONTROL"])
        shapes.append(_r(
            _nid(), p["id"], p["x"] - 2, p["y"], p["w"] + 4, p["h"], adj=50000,
            fill=p.get("bg") or pal["bg"], stroke=p.get("border") or pal["border"], stroke_pt=0.7,
            wrap="none", l_ins=_s_ins(7620), r_ins=_s_ins(7620), t_ins=0, b_ins=0,
            paragraphs=[_ox_p([{"text": p["text"], "pt": _s_pt(5.6), "bold": True, "color": p.get("textColor") or pal["text"]}], "ctr", 0, 100000)],
        ))

    # Footer with clickable Draw.io link — positioned cleanly in dedicated bottom margin (y=874px, zero overlap!)
    shapes.append(
        f'<p:sp><p:nvSpPr><p:cNvPr id="{_nid()}" name="canonical_drawio_footer"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="518160" y="6660000"/><a:ext cx="11155680" cy="167640"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/><a:ln><a:noFill/></a:ln></p:spPr>'
        f'<p:txBody><a:bodyPr wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" anchor="ctr"><a:noAutofit/></a:bodyPr><a:lstStyle/>'
        f'{_ox_p([{"text": f"{footer_prefix}  •  ", "pt": 8.0, "bold": True, "color": "#5F6368"}, {"text": "Edit in Draw.io ↗", "pt": 8.0, "bold": True, "color": "#1A73E8", "hlinkRId": hlink_rid}], "r", 0, 100000)}'
        f'</p:txBody></p:sp>'
    )

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>'
        '<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" y="0"/></a:xfrm></p:grpSpPr>'
        + "".join(shapes)
        + '</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>'
    )
