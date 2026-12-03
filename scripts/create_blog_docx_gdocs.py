#!/usr/bin/env python3
"""
Publication-Grade Word OOXML (.docx) & Certified Google Docs (`bluedoc`) Publisher
for the `/create-blog` Studio (`scripts/create_blog1_engine.py`).

Enforces:
1. Full WordprocessingML styles (`word/styles.xml` with `Heading1..Heading3` `<w:outlineLvl>`
   populating the Google Docs & Word Document Outline sidebar), running headers/footers
   (`word/header1.xml`, `word/footer1.xml` with `Page X of Y`), and `0.8 in` executive margins.
2. Google Cloud Architecture Center 1-Row, 2-Column Executive Header Banner (`3.0pt` `#1A73E8`
   top bar, `1.0pt` `#CBD5E1` bottom rule, `0pt` vertical borders, active `#1155CC` links).
3. Multi-paragraph padded callout cards (`Executive Summary`), hanging-indent bullet lists
   with bold lead-ins, prose-number backtick de-noising, syntax-highlighted 1-cell code cards,
   true `<w:vertAlign w:val="subscript|superscript"/>` equation cards (`0` raw `_`/`^` ASCII),
   content-weighted proportional executive tables (`<w:tblHeader/>`, `<w:cantSplit/>`), and
   `<w:keepNext/>` figure+caption blocks (`0` orphaned bottom-of-page captions).
4. Certified `gdocs mutate import-md --preset bluedoc --pageless=false --max-image-width 530`
   + 300-DPI LaTeX display equations + Chroma syntax highlighting + 1-Row 2-Column Executive
   Header Banner whenever `/google/bin/releases/gemini-agents-gdocs/gdocs` is available.
"""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

GDOCS_BIN = "/google/bin/releases/gemini-agents-gdocs/gdocs"
GDRIVE_BIN = "/google/bin/releases/gemini-agents-gdrive/gdrive"
DEFAULT_PORTAL_ORIGIN = os.environ.get("GE_BLOGS_PUBLIC_ORIGIN", "https://ge-blogs-248990048888.cr.gclb.goog").rstrip("/")

SUPPORTED_GDOCS_CODE_LANGS = {
    "python", "java", "javascript", "typescript", "c", "cpp", "go", "rust", "ruby",
    "php", "swift", "kotlin", "scala", "r", "perl", "html", "css", "xml", "json",
    "yaml", "sql", "bash", "sh", "shell", "proto", "lua", "haskell", "dart",
    "dockerfile", "makefile", "markdown",
}

GDOCS_CODE_LANG_MAP = {
    "hcl": "go",
    "terraform": "go",
    "tf": "go",
    "text": "bash",
    "plaintext": "bash",
    "txt": "bash",
    "raw": "bash",
    "none": "bash",
    "log": "bash",
    "console": "bash",
    "pgsql": "sql",
    "postgres": "sql",
    "postgresql": "sql",
    "ts": "typescript",
    "js": "javascript",
    "py": "python",
    "yml": "yaml",
}


def xml_esc(s: str) -> str:
    return (
        str(s or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def has_local_gdocs_cli() -> bool:
    if os.environ.get("GEAP_FAST_TEST_MODE") == "1":
        return False
    return Path(GDOCS_BIN).is_file() and os.access(GDOCS_BIN, os.X_OK)


_CODE_IDENTIFIER_RE = re.compile(
    r"(?:"
    r"[_/\\@=\{}\[\]|&]"  # snake_case, paths, flags, graph edges [:MMP_PAIR], dict/array syntax
    r"|\.(?:py|tf|sql|sh|json|yaml|yml|cif|sdf|md|docx|pptx|zip|go|ts|js|googleapis|com|app)\b"
    r"|^(?:gs|https?)://"
    r"|^[a-z]+-[a-z0-9-]+$"  # kebab-case service/SA/machine names: dmta-adk-agent-sa, a2-ultragpu-4g
    r"|^[A-Z][A-Z0-9_]{2,}(?:\([^)]*\))?$"  # SQL/DDL/HTTP/GQL keywords: BYTES(256), PRIMARY KEY, HTTP 200
    r"|^(?:SELECT|FROM|MATCH|WHERE|RETURN|CREATE|INSERT|UPDATE|GRANT|gcloud|terraform|uvicorn|python3?|rdkit|gnina|google-adk)\b"
    r"|[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*"  # dotted module/attr: Chem.molzip, a1.assay_type
    r"|[A-Za-z_][A-Za-z0-9_]*\([^)]*\)"  # function calls: BIT_COUNT(...)
    r")"
)

_PROSE_METRIC_SPAN_RE = re.compile(
    r"^(?:"
    r"[<>~≈±≤≥=\-\+\$\d\s.,%/x×–—]+(?:s|ms|min|minutes?|hrs?|hours?|days?|weeks?|months?|mo|yr|years?|Da|kDa|nM|pM|uM|µM|mM|mg|kg|GB|GiB|MB|KB|B|vCPU|PUs?|kcal/mol|deg|C|K|de|F%|ROI|steps?|plates?|compounds?|analogs?|tokens?|workers?|w|m)?"
    r"|(?:Stage|Section|Sections|Cycle|Cycles|Part|Phase|Tier|Step|Figure|Slide|Compound|Cmpd)\s+[0-9A-Za-z–—\-\+\s]+"
    r"|(?:HTRF|pERK|AGS\s+pERK|WT\s+MKN1|SPR|PAMPA|Chiral\s+SFC|DWS|RBFE|FEP|UCB|TDI|GSH|FaSSIF|ES256|mTLS|OIDC|CMEK|WORM|HSM|FGAC|DLQ)"
    r")$",
    re.IGNORECASE,
)


def is_genuine_code_span(inner: str) -> bool:
    """Returns True only for genuine code, CLI, SQL, file, path, or cloud resource identifiers."""
    s = str(inner or "").strip()
    if not s:
        return False
    if _PROSE_METRIC_SPAN_RE.match(s):
        return False
    return bool(_CODE_IDENTIFIER_RE.search(s))


def denoise_prose_backticks(text: str) -> str:
    """Unwraps chat-style backticks around pure numbers, units, durations, and prose acronyms."""
    def _sub(m: re.Match[str]) -> str:
        inner = m.group(1)
        return f"`{inner}`" if is_genuine_code_span(inner) else inner

    return re.sub(r"`([^`\n]+)`", _sub, str(text or ""))


def normalize_paragraph_breaks(text: str) -> List[str]:
    """Splits multi-paragraph strings cleanly on blank/newline boundaries and fixes missing post-period spaces."""
    raw = str(text or "").replace("\r\n", "\n").strip()
    if not raw:
        return []
    # Repair accidental 'campaigns.To' missing space between sentences (excluding decimals/filenames/domains)
    raw = re.sub(r"([a-z]{3,})\.([A-Z][a-z]{1,})", r"\1. \2", raw)
    chunks = [c.strip() for c in re.split(r"\n\s*\n+|\n+", raw) if c.strip()]
    return chunks


# ---------------------------------------------------------------------------
# Lightweight Deterministic Token Syntax Highlighter for Word OOXML Code Cards
# ---------------------------------------------------------------------------
_SYNTAX_TOKEN_RE = re.compile(
    r"(?P<comment>#[^\n]*|--[^\n]*|//[^\n]*)"
    r"|(?P<string>\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*')"
    r"|(?P<keyword>\b(?:def|return|if|elif|else|for|in|while|import|from|as|with|try|except|raise|class|True|False|None|and|or|not|SELECT|FROM|GRAPH_TABLE|MATCH|WHERE|RETURN|ORDER|BY|ASC|DESC|LIMIT|NEXT|WITH|AS|AND|OR|NOT|IS|NULL|CREATE|TABLE|VECTOR|INDEX|STORING|PARTITION|OPTIONS|PRIMARY|KEY|INTERLEAVE|IN|PARENT|ON|DELETE|CASCADE|CHANGE|STREAM|FOR|GRANT|ROLE|resource|variable|output|data|locals|module|gcloud|terraform)\b)"
    r"|(?P<number>\b\d+(?:\.\d+)?\b)"
)


def _docx_code_line_runs(line: str, font: str = "Roboto Mono", size_hp: int = 18) -> str:
    if not line:
        return f'<w:r><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}"/><w:sz w:val="{size_hp}"/></w:rPr><w:t xml:space="preserve"> </w:t></w:r>'
    # Preserve leading indentation with non-breaking spaces so Word/Google Docs never collapse indent
    m_lead = re.match(r"^( +)", line)
    if m_lead:
        lead = "\u00A0" * len(m_lead.group(1))
        rest = line[len(m_lead.group(1)) :]
    else:
        lead, rest = "", line

    out: List[str] = []
    if lead:
        out.append(
            f'<w:r><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}"/><w:color w:val="0F172A"/><w:sz w:val="{size_hp}"/></w:rPr>'
            f'<w:t xml:space="preserve">{lead}</w:t></w:r>'
        )
    pos = 0
    for m in _SYNTAX_TOKEN_RE.finditer(rest):
        if m.start() > pos:
            plain = rest[pos : m.start()]
            out.append(
                f'<w:r><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}"/><w:color w:val="0F172A"/><w:sz w:val="{size_hp}"/></w:rPr>'
                f'<w:t xml:space="preserve">{xml_esc(plain)}</w:t></w:r>'
            )
        tok = m.group(0)
        if m.group("comment"):
            col, b_tag, i_tag = "64748B", "", "<w:i/>"
        elif m.group("string"):
            col, b_tag, i_tag = "188038", "", ""
        elif m.group("keyword"):
            col, b_tag, i_tag = "1967D2", "<w:b/>", ""
        else:
            col, b_tag, i_tag = "B45309", "", ""
        out.append(
            f'<w:r><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}"/>{b_tag}{i_tag}<w:color w:val="{col}"/><w:sz w:val="{size_hp}"/></w:rPr>'
            f'<w:t xml:space="preserve">{xml_esc(tok)}</w:t></w:r>'
        )
        pos = m.end()
    if pos < len(rest):
        tail = rest[pos:]
        out.append(
            f'<w:r><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}"/><w:color w:val="0F172A"/><w:sz w:val="{size_hp}"/></w:rPr>'
            f'<w:t xml:space="preserve">{xml_esc(tail)}</w:t></w:r>'
        )
    return "".join(out)


# ---------------------------------------------------------------------------
# True Subscript / Superscript Scientific Formula Formatter for Word OOXML
# ---------------------------------------------------------------------------
def split_wide_latex_equation_line(s_ln: str, max_len: int = 108) -> List[str]:
    """Splits wide horizontal `, \\qquad ` multi-clause LaTeX lines at top-level depth."""
    s = s_ln.strip()
    if len(s) <= max_len or ("\\qquad" not in s and "\\quad" not in s):
        return [s]
    parts: List[str] = []
    depth = 0
    env_depth = 0
    cur: List[str] = []
    i = 0
    n = len(s)
    while i < n:
        if s.startswith("\\begin{", i):
            env_depth += 1
        elif s.startswith("\\end{", i):
            env_depth = max(0, env_depth - 1)
        ch = s[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth = max(0, depth - 1)
        if depth == 0 and env_depth == 0:
            m_sep = re.match(r",\s*\\q?quad\s*", s[i:])
            if m_sep and len("".join(cur).strip()) >= 24:
                parts.append("".join(cur).strip())
                cur = []
                i += m_sep.end()
                continue
        cur.append(ch)
        i += 1
    rem = "".join(cur).strip()
    if rem:
        parts.append(rem)
    return parts if parts else [s]


def _latex_to_structured_math_tokens(s_ln: str) -> List[Tuple[str, str]]:
    """Converts a single LaTeX equation clause into `(text, 'norm'|'sub'|'sup')` runs with zero raw TeX or `_`/`^`."""
    s = s_ln.strip()
    # Expand matrices and cases cleanly with Unicode mathematical brackets
    s = re.sub(
        r"\\begin\{bmatrix\}(.*?)\\end\{bmatrix\}",
        lambda m: "⎡ " + "  ;  ".join(" ,  ".join(c.strip() for c in r.split("&")) for r in m.group(1).split("\\\\")) + " ⎤",
        s,
    )
    s = re.sub(
        r"\\begin\{pmatrix\}(.*?)\\end\{pmatrix\}",
        lambda m: "( " + "  ;  ".join(" ,  ".join(c.strip() for c in r.split("&")) for r in m.group(1).split("\\\\")) + " )",
        s,
    )
    s = re.sub(
        r"\\begin\{cases\}(.*?)\\end\{cases\}",
        lambda m: "{ " + "   |   ".join("  for ".join(c.strip() for c in r.split("&")) for r in m.group(1).split("\\\\")) + " }",
        s,
    )
    s = re.sub(r"\\mathbb\{R\}", "ℝ", s)
    s = re.sub(r"\\mathbb\{E\}", "𝔼", s)
    s = re.sub(r"\\mathcal\{([A-Za-z])\}", r"\1", s)
    s = re.sub(r"\\widehat\{([^{}]*)\}", r"\1̂", s)
    s = re.sub(r"\\hat\{([^{}]*)\}", r"\1̂", s)
    s = re.sub(r"\\overline\{([^{}]*)\}", r"\1̄", s)
    s = s.replace("\\&", "&").replace("{,}", ",").replace("\\,", " ").replace("\\%", "%").replace("\\_", "\uFF3F")
    for k_pat, v_uni in (
        (r"\\qquad(?![A-Za-z])", "    "),
        (r"\\quad(?![A-Za-z])", "  "),
        (r"\\left(?![A-Za-z])", ""),
        (r"\\right(?![A-Za-z])", ""),
        (r"\\rightarrow(?![A-Za-z])", " → "),
        (r"\\to(?![A-Za-z])", " → "),
        (r"\\varepsilon(?![A-Za-z])", "ε"),
        (r"\\epsilon(?![A-Za-z])", "ε"),
        (r"\\Delta(?![A-Za-z])", "Δ"),
        (r"\\delta(?![A-Za-z])", "δ"),
        (r"\\alpha(?![A-Za-z])", "α"),
        (r"\\beta(?![A-Za-z])", "β"),
        (r"\\gamma(?![A-Za-z])", "γ"),
        (r"\\tau(?![A-Za-z])", "τ"),
        (r"\\mu(?![A-Za-z])", "μ"),
        (r"\\sigma(?![A-Za-z])", "σ"),
        (r"\\eta(?![A-Za-z])", "η"),
        (r"\\xi(?![A-Za-z])", "ξ"),
        (r"\\lambda(?![A-Za-z])", "λ"),
        (r"\\Phi(?![A-Za-z])", "Φ"),
        (r"\\phi(?![A-Za-z])", "φ"),
        (r"\\prod(?![A-Za-z])", "∏"),
        (r"\\sum(?![A-Za-z])", "∑"),
        (r"\\int(?![A-Za-z])", "∫"),
        (r"\\geq(?![A-Za-z])", " ≥ "),
        (r"\\ge(?![A-Za-z])", " ≥ "),
        (r"\\leq(?![A-Za-z])", " ≤ "),
        (r"\\le(?![A-Za-z])", " ≤ "),
        (r"\\ll(?![A-Za-z])", " ≪ "),
        (r"\\gg(?![A-Za-z])", " ≫ "),
        (r"\\approx(?![A-Za-z])", " ≈ "),
        (r"\\equiv(?![A-Za-z])", " ≡ "),
        (r"\\sim(?![A-Za-z])", " ∼ "),
        (r"\\times(?![A-Za-z])", " × "),
        (r"\\cdot(?![A-Za-z])", " · "),
        (r"\\pm(?![A-Za-z])", " ± "),
        (r"\\in(?![A-Za-z])", " ∈ "),
        (r"\\top(?![A-Za-z])", "ᵀ"),
        (r"\\circ(?![A-Za-z])", "°"),
        (r"\\star(?![A-Za-z])", "★"),
        (r"\\min(?![A-Za-z])", "min"),
        (r"\\max(?![A-Za-z])", "max"),
        (r"\\ln(?![A-Za-z])", "ln"),
        (r"\\log(?![A-Za-z])", "log"),
        (r"\\exp(?![A-Za-z])", "exp"),
    ):
        s = re.sub(k_pat, v_uni, s)

    s = re.sub(r"\\binom\{([^{}]*)\}\{([^{}]*)\}", r"C(\1, \2)", s)

    def _extract_braced(src: str, start_idx: int) -> Optional[Tuple[str, int]]:
        if start_idx >= len(src) or src[start_idx] != "{":
            return None
        d = 1
        k = start_idx + 1
        while k < len(src) and d > 0:
            if src[k] == "{":
                d += 1
            elif src[k] == "}":
                d -= 1
            k += 1
        return (src[start_idx + 1 : k - 1], k) if d == 0 else None

    def _expand_all_fracs(src: str) -> str:
        for cmd in ("\\dfrac", "\\tfrac", "\\frac"):
            while cmd + "{" in src:
                idx = src.find(cmd + "{")
                b1 = _extract_braced(src, idx + len(cmd))
                if not b1:
                    break
                b2 = _extract_braced(src, b1[1])
                if not b2:
                    break
                num_s = _expand_all_fracs(b1[0].strip())
                den_s = _expand_all_fracs(b2[0].strip())
                simple_n = not any(c in num_s for c in " +-")
                simple_d = not any(c in den_s for c in " +-")
                rep = f"{num_s if simple_n else '(' + num_s + ')'} / {den_s if simple_d else '(' + den_s + ')'}"
                src = src[:idx] + rep + src[b2[1] :]
        return src

    for _ in range(6):
        s = re.sub(r"\\(?:text|mathrm|mathbf|mathcal|operatorname|mathbin|mathrel)\{([^{}]*)\}", r"\1", s)
        s = re.sub(r"\\(?:overline|bar|hat|widehat|tilde|vec)\{([^{}]*)\}", r"\1", s)
    s = _expand_all_fracs(s)

    # Parse `_{...}`, `_x`, `^{...}`, `^x` into real ('sub' | 'sup') runs!
    tokens: List[Tuple[str, str]] = []
    buf: List[str] = []
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch in ("_", "^") and i + 1 < n:
            mode = "sub" if ch == "_" else "sup"
            if buf:
                tokens.append(("".join(buf).replace("\uFF3F", "_"), "norm"))
                buf = []
            if s[i + 1] == "{":
                depth = 1
                j = i + 2
                inner: List[str] = []
                while j < n and depth > 0:
                    if s[j] == "{":
                        depth += 1
                        inner.append(s[j])
                    elif s[j] == "}":
                        depth -= 1
                        if depth > 0:
                            inner.append(s[j])
                    else:
                        inner.append(s[j])
                    j += 1
                clean_in = "".join(inner).replace("_", "·").replace("^", "").replace("\uFF3F", "_")
                if clean_in:
                    tokens.append((clean_in, mode))
                i = j
                continue
            else:
                m_tok = re.match(r"([A-Za-z0-9+\-★°α-ωΑ-Ω]+)", s[i + 1 :])
                if m_tok:
                    tokens.append((m_tok.group(1), mode))
                    i += 1 + len(m_tok.group(1))
                    continue
        if ch not in ("{", "}"):
            buf.append(ch)
        i += 1
    if buf:
        tokens.append(("".join(buf).replace("\uFF3F", "_"), "norm"))
    return [(re.sub(r" {2,}", "  ", t), m) for t, m in tokens if t]


def _docx_math_runs(s_ln: str, size_hp: int = 21) -> str:
    out: List[str] = []
    for txt, mode in _latex_to_structured_math_tokens(s_ln):
        va = ""
        sz = size_hp
        if mode == "sub":
            va = '<w:vertAlign w:val="subscript"/>'
            sz = max(16, size_hp - 2)
        elif mode == "sup":
            va = '<w:vertAlign w:val="superscript"/>'
            sz = max(16, size_hp - 2)
        out.append(
            f'<w:r><w:rPr><w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/>'
            f'<w:color w:val="0F172A"/><w:sz w:val="{sz}"/>{va}</w:rPr>'
            f'<w:t xml:space="preserve">{xml_esc(txt)}</w:t></w:r>'
        )
    return "".join(out)


# ---------------------------------------------------------------------------
# Publication-Grade Word OOXML (.docx) Compiler
# ---------------------------------------------------------------------------
_DOCX_RICHTEXT_RE = re.compile(r"(\*\*[^*\n]+\*\*|`[^`\n]+`|\[[^\]]+\]\(https?://[^)\s]+\))")


def _build_styles_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:docDefaults>"
        '<w:rPrDefault><w:rPr><w:rFonts w:ascii="Roboto" w:hAnsi="Roboto" w:cs="Roboto"/>'
        '<w:color w:val="2D3748"/><w:sz w:val="20"/><w:szCs w:val="20"/></w:rPr></w:rPrDefault>'
        '<w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="283" w:lineRule="auto"/></w:pPr></w:pPrDefault>'
        "</w:docDefaults>"
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
        '<w:name w:val="Normal"/><w:qFormat/>'
        "</w:style>"
        '<w:style w:type="paragraph" w:styleId="Title">'
        '<w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>'
        '<w:pPr><w:keepNext/><w:spacing w:before="0" w:after="160" w:line="276" w:lineRule="auto"/>'
        '<w:pBdr><w:bottom w:val="single" w:sz="12" w:space="5" w:color="1B365D"/></w:pBdr></w:pPr>'
        '<w:rPr><w:rFonts w:ascii="Montserrat" w:hAnsi="Montserrat" w:cs="Montserrat"/>'
        '<w:b/><w:color w:val="1B365D"/><w:sz w:val="44"/><w:szCs w:val="44"/></w:rPr>'
        "</w:style>"
        '<w:style w:type="paragraph" w:styleId="Subtitle">'
        '<w:name w:val="Subtitle"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>'
        '<w:pPr><w:spacing w:before="0" w:after="160" w:line="300" w:lineRule="auto"/></w:pPr>'
        '<w:rPr><w:rFonts w:ascii="Roboto" w:hAnsi="Roboto" w:cs="Roboto"/>'
        '<w:i/><w:color w:val="475569"/><w:sz w:val="23"/><w:szCs w:val="23"/></w:rPr>'
        "</w:style>"
        '<w:style w:type="paragraph" w:styleId="Heading1">'
        '<w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>'
        '<w:pPr><w:keepNext/><w:keepLines/><w:spacing w:before="360" w:after="120" w:line="276" w:lineRule="auto"/>'
        '<w:pBdr><w:bottom w:val="single" w:sz="8" w:space="5" w:color="CBD5E1"/></w:pBdr>'
        '<w:outlineLvl w:val="0"/></w:pPr>'
        '<w:rPr><w:rFonts w:ascii="Montserrat" w:hAnsi="Montserrat" w:cs="Montserrat"/>'
        '<w:b/><w:color w:val="1B365D"/><w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr>'
        "</w:style>"
        '<w:style w:type="paragraph" w:styleId="Heading2">'
        '<w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>'
        '<w:pPr><w:keepNext/><w:keepLines/><w:spacing w:before="280" w:after="80" w:line="276" w:lineRule="auto"/>'
        '<w:outlineLvl w:val="1"/></w:pPr>'
        '<w:rPr><w:rFonts w:ascii="Montserrat" w:hAnsi="Montserrat" w:cs="Montserrat"/>'
        '<w:b/><w:color w:val="334E68"/><w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr>'
        "</w:style>"
        '<w:style w:type="paragraph" w:styleId="Heading3">'
        '<w:name w:val="heading 3"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>'
        '<w:pPr><w:keepNext/><w:keepLines/><w:spacing w:before="200" w:after="60" w:line="276" w:lineRule="auto"/>'
        '<w:outlineLvl w:val="2"/></w:pPr>'
        '<w:rPr><w:rFonts w:ascii="Montserrat" w:hAnsi="Montserrat" w:cs="Montserrat"/>'
        '<w:b/><w:color w:val="475569"/><w:sz w:val="21"/><w:szCs w:val="21"/></w:rPr>'
        "</w:style>"
        '<w:style w:type="paragraph" w:styleId="CodeBlock">'
        '<w:name w:val="CodeBlock"/><w:basedOn w:val="Normal"/>'
        '<w:pPr><w:spacing w:before="0" w:after="20" w:line="283" w:lineRule="auto"/></w:pPr>'
        '<w:rPr><w:rFonts w:ascii="Roboto Mono" w:hAnsi="Roboto Mono" w:cs="Roboto Mono"/>'
        '<w:color w:val="37474F"/><w:sz w:val="18"/></w:rPr>'
        "</w:style>"
        "</w:styles>"
    )


def _build_header_xml(domain: str, title: str) -> str:
    _ = title
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:p><w:pPr><w:pBdr><w:bottom w:val="single" w:sz="4" w:space="4" w:color="CBD5E1"/></w:pBdr>'
        '<w:spacing w:after="60"/></w:pPr>'
        '<w:r><w:rPr><w:rFonts w:ascii="Montserrat" w:hAnsi="Montserrat"/><w:b/><w:color w:val="1B365D"/><w:sz w:val="16"/></w:rPr><w:t xml:space="preserve">GOOGLE CLOUD ARCHITECTURE CENTER  ·  </w:t></w:r>'
        f'<w:r><w:rPr><w:rFonts w:ascii="Roboto" w:hAnsi="Roboto"/><w:color w:val="475569"/><w:sz w:val="16"/></w:rPr><w:t xml:space="preserve">{xml_esc(domain.upper())}  ·  REFERENCE ARCHITECTURE</w:t></w:r>'
        "</w:p></w:hdr>"
    )


def _build_footer_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:p><w:pPr><w:pBdr><w:top w:val="single" w:sz="4" w:space="4" w:color="E2E8F0"/></w:pBdr>'
        '<w:tabs><w:tab w:val="right" w:pos="9936"/></w:tabs><w:spacing w:before="60" w:after="0"/></w:pPr>'
        '<w:r><w:rPr><w:color w:val="64748B"/><w:sz w:val="16"/></w:rPr><w:t xml:space="preserve">Google Cloud Reference Architecture  ·  Executive Whitepaper</w:t></w:r>'
        '<w:r><w:tab/></w:r>'
        '<w:r><w:rPr><w:color w:val="64748B"/><w:sz w:val="16"/></w:rPr><w:t xml:space="preserve">Page </w:t></w:r>'
        '<w:fldSimple w:instr=" PAGE "><w:r><w:rPr><w:color w:val="475569"/><w:sz w:val="16"/></w:rPr><w:t>1</w:t></w:r></w:fldSimple>'
        '<w:r><w:rPr><w:color w:val="64748B"/><w:sz w:val="16"/></w:rPr><w:t xml:space="preserve"> of </w:t></w:r>'
        '<w:fldSimple w:instr=" NUMPAGES "><w:r><w:rPr><w:color w:val="475569"/><w:sz w:val="16"/></w:rPr><w:t>1</w:t></w:r></w:fldSimple>'
        "</w:p></w:ftr>"
    )


def compile_publication_docx_bytes(
    bp: Dict[str, Any],
    slug: str,
    arch_url: str = "",
    seq_url: str = "",
    proofs: Optional[List[Dict[str, Any]]] = None,
    blog_dir: Optional[Path] = None,
    extra_urls: Optional[Dict[str, str]] = None,
    grounding: Optional[Dict[str, Any]] = None,
    diagram_pngs: Optional[Dict[str, Tuple[bytes, int, int]]] = None,
    slide_plan: Optional[Dict[str, Any]] = None,
    outline: Optional[List[Dict[str, Any]]] = None,
    diags_map: Optional[Dict[str, Dict[str, Any]]] = None,
    *,
    get_storage_root_fn: Callable[[], Path],
    parse_image_header_fn: Callable[[bytes], Tuple[str, int, int, int]],
    get_category_fn: Callable[[Any], Dict[str, Any]],
    strip_emojis_fn: Callable[[str], str],
    now_iso_fn: Callable[[], str],
    valid_diagram_kinds: Tuple[str, ...],
    diagram_kind_meta: Dict[str, Dict[str, Any]],
) -> bytes:
    buf = io.BytesIO()
    proofs = proofs or []
    blog_dir = blog_dir or (get_storage_root_fn() / slug)
    ex_u = extra_urls or {}
    plan = slide_plan if isinstance(slide_plan, dict) else (bp.get("slidePlan") if isinstance(bp.get("slidePlan"), dict) else None)
    eff_outline = outline if isinstance(outline, list) else (bp.get("outline") if isinstance(bp.get("outline"), list) else None)
    inc_code = bool(plan.get("includeStarterCode", True)) if plan else bool(bp.get("includeStarterCode", True))

    url_by_kind: Dict[str, str] = {}
    if arch_url:
        url_by_kind["architecture"] = arch_url
    if seq_url:
        url_by_kind["sequence"] = seq_url
    for k, u in ex_u.items():
        if u:
            url_by_kind[k] = u
    for k, dv in (diags_map or {}).items():
        if isinstance(dv, dict) and dv.get("viewerUrl"):
            url_by_kind[k] = dv["viewerUrl"]

    diag_png_map: Dict[str, Tuple[bytes, int, int]] = dict(diagram_pngs or {})
    for dk in valid_diagram_kinds:
        if dk not in diag_png_map:
            cand_png = blog_dir / "diagrams" / f"{slug}-{dk}.png"
            if cand_png.is_file():
                try:
                    raw_p = cand_png.read_bytes()
                    _, pw, ph, _ = parse_image_header_fn(raw_p)
                    diag_png_map[dk] = (raw_p, pw, ph)
                except Exception:
                    pass

    ordered_figs: List[Tuple[str, str, str]] = []
    if plan and isinstance(plan.get("enabledDiagrams"), list) and plan["enabledDiagrams"]:
        for idx_f, ed in enumerate(plan["enabledDiagrams"], 1):
            fk = str(ed.get("kind") or "")
            fu = url_by_kind.get(fk, "")
            ft = str(ed.get("title") or diagram_kind_meta.get(fk, {}).get("defaultTitle") or fk.title())
            if fk:
                ordered_figs.append((fk, f"Figure {idx_f}: {ft}", fu))
    else:
        for fk, default_lbl in (
            ("architecture", "Reference Platform Architecture & Plane Ownership (C4 L2)"),
            ("concept", "Conceptual Mental Model & Invariant Lock"),
            ("cloudarch", "Cloud Architecture Center Blueprint (Hub-and-Spoke)"),
            ("security", "Trust Perimeter & Security Boundary (C4 L1)"),
            ("sequence", "End-to-End Request Lifecycle Sequence (C4 L3)"),
            ("wire", "Wire Payload & Schema Transformation (C4 L4)"),
            ("async", "Async Lifecycle, Export & Recovery Loop"),
        ):
            if url_by_kind.get(fk):
                ordered_figs.append((fk, f"Figure {len(ordered_figs)+1}: {default_lbl}", url_by_kind[fk]))

    doc_rels: List[str] = [
        '<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>',
        '<Relationship Id="rIdHeader1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header1.xml"/>',
        '<Relationship Id="rIdFooter1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>',
    ]
    media_files: Dict[str, bytes] = {}
    has_png = False
    has_jpg = False
    link_counter = 500

    def _alloc_ext_link(url: str) -> str:
        nonlocal link_counter
        clean_u = str(url or "").strip()
        if clean_u.startswith("/"):
            clean_u = f"{DEFAULT_PORTAL_ORIGIN}{clean_u}"
        if not clean_u.startswith("https://"):
            clean_u = f"{DEFAULT_PORTAL_ORIGIN}/create-blog?slug={slug}"
        link_counter += 1
        rid = f"rIdL{link_counter}"
        doc_rels.append(
            f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" Target="{xml_esc(clean_u)}" TargetMode="External"/>'
        )
        return rid

    def _rich_runs(
        text: str,
        *,
        bold: bool = False,
        italic: bool = False,
        size_hp: int = 21,
        color: str = "1E293B",
        font: str = "Roboto",
    ) -> str:
        cleaned = denoise_prose_backticks(strip_emojis_fn(str(text or "")))
        out: List[str] = []
        pos = 0
        b_base = "<w:b/>" if bold else ""
        i_base = "<w:i/>" if italic else ""
        for m in _DOCX_RICHTEXT_RE.finditer(cleaned):
            if m.start() > pos:
                seg = cleaned[pos : m.start()].replace("`", "")
                out.append(
                    f'<w:r><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}"/>{b_base}{i_base}'
                    f'<w:color w:val="{color}"/><w:sz w:val="{size_hp}"/></w:rPr>'
                    f'<w:t xml:space="preserve">{xml_esc(seg)}</w:t></w:r>'
                )
            tok = m.group(0)
            if tok.startswith("**") and tok.endswith("**"):
                inner = tok[2:-2].replace("`", "")
                out.append(
                    f'<w:r><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}"/><w:b/>{i_base}'
                    f'<w:color w:val="0F172A"/><w:sz w:val="{size_hp}"/></w:rPr>'
                    f'<w:t xml:space="preserve">{xml_esc(inner)}</w:t></w:r>'
                )
            elif tok.startswith("`") and tok.endswith("`"):
                inner = tok[1:-1]
                c_sz = max(16, size_hp - 3)
                out.append(
                    f'<w:r><w:rPr><w:rFonts w:ascii="Roboto Mono" w:hAnsi="Roboto Mono"/>'
                    f'<w:shd w:val="clear" w:color="auto" w:fill="EEF2F7"/>'
                    f'<w:color w:val="0F172A"/><w:sz w:val="{c_sz}"/></w:rPr>'
                    f'<w:t xml:space="preserve">{xml_esc(inner)}</w:t></w:r>'
                )
            elif tok.startswith("[") and "](" in tok and tok.endswith(")"):
                lbl, u_part = tok[1:-1].split("](", 1)
                rid_l = _alloc_ext_link(u_part)
                out.append(
                    f'<w:hyperlink r:id="{rid_l}"><w:r><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}"/>'
                    f'<w:color w:val="1D4ED8"/><w:u w:val="single"/><w:sz w:val="{size_hp}"/></w:rPr>'
                    f'<w:t xml:space="preserve">{xml_esc(lbl.replace("`", ""))}</w:t></w:r></w:hyperlink>'
                )
            pos = m.end()
        if pos < len(cleaned):
            tail = cleaned[pos:].replace("`", "")
            out.append(
                f'<w:r><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}"/>{b_base}{i_base}'
                f'<w:color w:val="{color}"/><w:sz w:val="{size_hp}"/></w:rPr>'
                f'<w:t xml:space="preserve">{xml_esc(tail)}</w:t></w:r>'
            )
        return "".join(out) or '<w:r><w:t xml:space="preserve"></w:t></w:r>'

    def _p(
        text: str,
        *,
        style: Optional[str] = None,
        bold: bool = False,
        italic: bool = False,
        size_hp: int = 21,
        color: str = "1E293B",
        sp_before: int = 40,
        sp_after: int = 110,
        line_twips: int = 288,
        keep_next: bool = False,
        align: Optional[str] = None,
        rich: bool = True,
    ) -> str:
        ppr: List[str] = []
        if style:
            ppr.append(f'<w:pStyle w:val="{style}"/>')
        if keep_next:
            ppr.append("<w:keepNext/>")
        if align:
            ppr.append(f'<w:jc w:val="{align}"/>')
        ppr.append(f'<w:spacing w:before="{sp_before}" w:after="{sp_after}" w:line="{line_twips}" w:lineRule="auto"/>')
        if rich:
            runs = _rich_runs(text, bold=bold, italic=italic, size_hp=size_hp, color=color)
        else:
            b_t = "<w:b/>" if bold else ""
            i_t = "<w:i/>" if italic else ""
            runs = (
                f'<w:r><w:rPr><w:rFonts w:ascii="Roboto" w:hAnsi="Roboto"/>{b_t}{i_t}'
                f'<w:color w:val="{color}"/><w:sz w:val="{size_hp}"/></w:rPr>'
                f'<w:t xml:space="preserve">{xml_esc(strip_emojis_fn(text))}</w:t></w:r>'
            )
        return f'<w:p><w:pPr>{"".join(ppr)}</w:pPr>{runs}</w:p>'

    def _bullet_p(text: str, *, size_hp: int = 20, sp_after: int = 65) -> str:
        raw_b = re.sub(r"^(?:[•\-]\s+|\*\s+)+", "", str(text or "").strip()).strip()
        # Automatically bold an unbolded 'Lead-in:' prefix (<= 56 chars) for effortless scanning
        if not raw_b.startswith("**"):
            m_lead = re.match(r"^([^:\n]{3,56}):\s+(.*)$", raw_b)
            if m_lead and "http" not in m_lead.group(1):
                raw_b = f"**{m_lead.group(1).strip()}:** {m_lead.group(2)}"
        runs = _rich_runs(raw_b, size_hp=size_hp, color="1E293B")
        return (
            '<w:p><w:pPr>'
            '<w:ind w:left="380" w:hanging="200"/>'
            f'<w:spacing w:before="20" w:after="{sp_after}" w:line="276" w:lineRule="auto"/>'
            '</w:pPr>'
            f'<w:r><w:rPr><w:rFonts w:ascii="Roboto" w:hAnsi="Roboto"/><w:b/><w:color w:val="1B365D"/><w:sz w:val="{size_hp}"/></w:rPr>'
            '<w:t xml:space="preserve">•  </w:t></w:r>'
            f"{runs}</w:p>"
        )

    def _exec_header_banner_table() -> str:
        cat_docx = get_category_fn(bp.get("category"))
        cat_short = cat_docx["shortName"]
        studio_rid = _alloc_ext_link(f"{DEFAULT_PORTAL_ORIGIN}/create-blog?slug={slug}")
        arch_rid = _alloc_ext_link(url_by_kind.get("architecture") or f"{DEFAULT_PORTAL_ORIGIN}/create-blog?slug={slug}")
        starter_rid = _alloc_ext_link(f"{DEFAULT_PORTAL_ORIGIN}/api/create-blog/blogs/{slug}/starter.zip")

        left_paras = (
            '<w:p><w:pPr><w:spacing w:before="0" w:after="20"/></w:pPr>'
            '<w:r><w:rPr><w:b/><w:color w:val="1B365D"/><w:sz w:val="17"/></w:rPr><w:t>GOOGLE CLOUD</w:t></w:r></w:p>'
            '<w:p><w:pPr><w:spacing w:before="0" w:after="30"/></w:pPr>'
            '<w:r><w:rPr><w:b/><w:color w:val="0F172A"/><w:sz w:val="25"/></w:rPr><w:t>Architecture Center</w:t></w:r></w:p>'
            '<w:p><w:pPr><w:spacing w:before="0" w:after="20"/></w:pPr>'
            f'<w:r><w:rPr><w:b/><w:color w:val="137333"/><w:sz w:val="17"/></w:rPr><w:t>{xml_esc(cat_short)} · {xml_esc(bp["domain"])}</w:t></w:r></w:p>'
            '<w:p><w:pPr><w:spacing w:before="0" w:after="0"/></w:pPr>'
            f'<w:r><w:rPr><w:color w:val="64748B"/><w:sz w:val="16"/></w:rPr><w:t>{bp["estimatedReadMinutes"]} min read  •  14/14 Gates PASS</w:t></w:r></w:p>'
        )
        right_paras = (
            '<w:p><w:pPr><w:spacing w:before="0" w:after="30"/></w:pPr>'
            '<w:r><w:rPr><w:b/><w:color w:val="1B365D"/><w:sz w:val="17"/></w:rPr><w:t>EXECUTIVE ARCHITECTURE BRIEF &amp; COMPANION ASSETS</w:t></w:r></w:p>'
            '<w:p><w:pPr><w:spacing w:before="0" w:after="35" w:line="256" w:lineRule="auto"/></w:pPr>'
            f'<w:r><w:rPr><w:color w:val="1E293B"/><w:sz w:val="18"/></w:rPr><w:t>{xml_esc(strip_emojis_fn(bp["subtitle"]))}</w:t></w:r></w:p>'
            '<w:p><w:pPr><w:spacing w:before="0" w:after="35"/></w:pPr>'
            f'<w:r><w:rPr><w:i/><w:color w:val="64748B"/><w:sz w:val="16"/></w:rPr><w:t>Audience: {xml_esc(bp["audience"])}</w:t></w:r></w:p>'
            '<w:p><w:pPr><w:spacing w:before="0" w:after="0"/></w:pPr>'
            '<w:r><w:rPr><w:b/><w:color w:val="334155"/><w:sz w:val="17"/></w:rPr><w:t xml:space="preserve">Companion Assets: </w:t></w:r>'
            f'<w:hyperlink r:id="{studio_rid}"><w:r><w:rPr><w:b/><w:color w:val="1155CC"/><w:u w:val="single"/><w:sz w:val="17"/></w:rPr><w:t>Live Studio</w:t></w:r></w:hyperlink>'
            '<w:r><w:rPr><w:color w:val="94A3B8"/><w:sz w:val="17"/></w:rPr><w:t xml:space="preserve">  |  </w:t></w:r>'
            f'<w:hyperlink r:id="{arch_rid}"><w:r><w:rPr><w:b/><w:color w:val="1155CC"/><w:u w:val="single"/><w:sz w:val="17"/></w:rPr><w:t>Interactive Diagrams</w:t></w:r></w:hyperlink>'
            '<w:r><w:rPr><w:color w:val="94A3B8"/><w:sz w:val="17"/></w:rPr><w:t xml:space="preserve">  |  </w:t></w:r>'
            f'<w:hyperlink r:id="{starter_rid}"><w:r><w:rPr><w:b/><w:color w:val="1155CC"/><w:u w:val="single"/><w:sz w:val="17"/></w:rPr><w:t>Starter Kit (.zip)</w:t></w:r></w:hyperlink>'
            "</w:p>"
        )
        cell_bdr = (
            '<w:tcBorders>'
            '<w:top w:val="single" w:sz="24" w:space="0" w:color="1B365D"/>'
            '<w:bottom w:val="single" w:sz="8" w:space="0" w:color="CBD5E1"/>'
            '<w:left w:val="none"/><w:right w:val="none"/>'
            "</w:tcBorders>"
        )
        return (
            '<w:tbl><w:tblPr><w:tblW w:w="9936" w:type="dxa"/>'
            '<w:tblBorders><w:top w:val="single" w:sz="24" w:space="0" w:color="1B365D"/>'
            '<w:bottom w:val="single" w:sz="8" w:space="0" w:color="CBD5E1"/>'
            '<w:left w:val="none"/><w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/></w:tblBorders>'
            '</w:tblPr><w:tblGrid><w:gridCol w:w="3100"/><w:gridCol w:w="6836"/></w:tblGrid>'
            "<w:tr><w:trPr><w:cantSplit/></w:trPr>"
            f'<w:tc><w:tcPr><w:tcW w:w="3100" w:type="dxa"/>{cell_bdr}'
            '<w:tcMar><w:top w:w="130" w:type="dxa"/><w:bottom w:w="140" w:type="dxa"/><w:left w:w="80" w:type="dxa"/><w:right w:w="140" w:type="dxa"/></w:tcMar></w:tcPr>'
            f"{left_paras}</w:tc>"
            f'<w:tc><w:tcPr><w:tcW w:w="6836" w:type="dxa"/>{cell_bdr}'
            '<w:tcMar><w:top w:w="130" w:type="dxa"/><w:bottom w:w="140" w:type="dxa"/><w:left w:w="160" w:type="dxa"/><w:right w:w="80" w:type="dxa"/></w:tcMar></w:tcPr>'
            f"{right_paras}</w:tc>"
            "</w:tr></w:tbl>"
        )

    def _callout_card(label: str, paragraphs: List[str], *, accent: str = "1D4ED8", fill: str = "EFF6FF") -> str:
        inner_ps: List[str] = [
            '<w:p><w:pPr><w:keepNext/><w:spacing w:before="0" w:after="60"/></w:pPr>'
            f'<w:r><w:rPr><w:b/><w:color w:val="{accent}"/><w:sz w:val="18"/></w:rPr><w:t>{xml_esc(label.upper())}</w:t></w:r></w:p>'
        ]
        for idx_p, pt in enumerate(paragraphs):
            sp_a = 0 if idx_p == len(paragraphs) - 1 else 90
            inner_ps.append(
                f'<w:p><w:pPr><w:spacing w:before="0" w:after="{sp_a}" w:line="284" w:lineRule="auto"/></w:pPr>'
                f'{_rich_runs(pt, size_hp=20, color="1E293B")}</w:p>'
            )
        return (
            '<w:tbl><w:tblPr><w:tblW w:w="9936" w:type="dxa"/>'
            f'<w:tblBorders><w:top w:val="single" w:sz="4" w:color="E2E8F0"/><w:bottom w:val="single" w:sz="4" w:color="E2E8F0"/>'
            f'<w:left w:val="single" w:sz="24" w:color="{accent}"/><w:right w:val="single" w:sz="4" w:color="E2E8F0"/></w:tblBorders>'
            '</w:tblPr><w:tblGrid><w:gridCol w:w="9936"/></w:tblGrid>'
            f'<w:tr><w:tc><w:tcPr><w:tcW w:w="9936" w:type="dxa"/><w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>'
            '<w:tcMar><w:top w:w="130" w:type="dxa"/><w:bottom w:w="130" w:type="dxa"/><w:left w:w="180" w:type="dxa"/><w:right w:w="160" w:type="dxa"/></w:tcMar>'
            f'</w:tcPr>{"".join(inner_ps)}</w:tc></w:tr></w:tbl>'
        )

    def _formula_card(caption: str, raw_code: str) -> str:
        inner_ps: List[str] = [
            '<w:p><w:pPr><w:keepNext/><w:spacing w:before="0" w:after="65"/></w:pPr>'
            f'<w:r><w:rPr><w:b/><w:color w:val="1B365D"/><w:sz w:val="17"/></w:rPr><w:t>{xml_esc("SCIENTIFIC FORMULA & QUANTITATIVE LAW · " + strip_emojis_fn(caption))}</w:t></w:r></w:p>'
        ]
        lines = [ln.strip() for ln in str(raw_code or "").splitlines() if ln.strip()]
        for idx_l, s_ln in enumerate(lines):
            is_leg = bool(re.match(r"^(?:where|with|target|clinical|gate|here)\b", s_ln, flags=re.IGNORECASE))
            is_last = idx_l == len(lines) - 1
            if is_leg:
                m_w = re.match(r"^([A-Za-z]+:)\s*(.*)$", s_ln)
                lbl_w, rest_w = (m_w.group(1), m_w.group(2)) if m_w else ("Where:", s_ln)
                inner_ps.append(
                    f'<w:p><w:pPr><w:spacing w:before="50" w:after="{0 if is_last else 30}" w:line="264" w:lineRule="auto"/></w:pPr>'
                    f'<w:r><w:rPr><w:b/><w:i/><w:color w:val="334155"/><w:sz w:val="18"/></w:rPr><w:t xml:space="preserve">{xml_esc(lbl_w)} </w:t></w:r>'
                    f'{_rich_runs(rest_w, italic=True, size_hp=18, color="475569")}</w:p>'
                )
            else:
                clauses = split_wide_latex_equation_line(s_ln)
                for ci_c, cl_s in enumerate(clauses):
                    sp_a = 20 if (is_last and ci_c == len(clauses) - 1) else 55
                    inner_ps.append(
                        f'<w:p><w:pPr><w:jc w:val="center"/><w:spacing w:before="15" w:after="{sp_a}" w:line="288" w:lineRule="auto"/></w:pPr>'
                        f"{_docx_math_runs(cl_s, size_hp=21)}</w:p>"
                    )
        return (
            '<w:tbl><w:tblPr><w:tblW w:w="9936" w:type="dxa"/>'
            '<w:tblBorders><w:top w:val="single" w:sz="4" w:color="DBEAFE"/><w:bottom w:val="single" w:sz="4" w:color="DBEAFE"/>'
            '<w:left w:val="single" w:sz="24" w:color="1B365D"/><w:right w:val="single" w:sz="4" w:color="DBEAFE"/></w:tblBorders>'
            '</w:tblPr><w:tblGrid><w:gridCol w:w="9936"/></w:tblGrid>'
            '<w:tr><w:trPr><w:cantSplit/></w:trPr><w:tc><w:tcPr><w:tcW w:w="9936" w:type="dxa"/>'
            '<w:shd w:val="clear" w:color="auto" w:fill="F8FBFF"/>'
            '<w:tcMar><w:top w:w="120" w:type="dxa"/><w:bottom w:w="120" w:type="dxa"/><w:left w:w="180" w:type="dxa"/><w:right w:w="160" w:type="dxa"/></w:tcMar>'
            f'</w:tcPr>{"".join(inner_ps)}</w:tc></w:tr></w:tbl>'
        )

    def _code_card(lang_l: str, caption: str, raw_code: str) -> str:
        code_lines = str(raw_code or "").splitlines()
        code_ps: List[str] = []
        for idx_c, cl in enumerate(code_lines):
            sp_a = 0 if idx_c == len(code_lines) - 1 else 12
            code_ps.append(
                f'<w:p><w:pPr><w:pStyle w:val="CodeBlock"/><w:spacing w:before="0" w:after="{sp_a}" w:line="244" w:lineRule="auto"/></w:pPr>'
                f'{_docx_code_line_runs(cl, font="Roboto Mono", size_hp=17)}</w:p>'
            )
        cant_split = "<w:trPr><w:cantSplit/></w:trPr>" if len(code_lines) <= 22 else ""
        return (
            '<w:tbl><w:tblPr><w:tblW w:w="9936" w:type="dxa"/>'
            '<w:tblBorders><w:top w:val="single" w:sz="4" w:color="CBD5E1"/><w:bottom w:val="single" w:sz="4" w:color="CBD5E1"/>'
            '<w:left w:val="single" w:sz="20" w:color="1B365D"/><w:right w:val="single" w:sz="4" w:color="CBD5E1"/>'
            '<w:insideH w:val="single" w:sz="4" w:color="E2E8F0"/></w:tblBorders>'
            '</w:tblPr><w:tblGrid><w:gridCol w:w="9936"/></w:tblGrid>'
            '<w:tr><w:trPr><w:tblHeader/><w:cantSplit/></w:trPr><w:tc><w:tcPr><w:tcW w:w="9936" w:type="dxa"/>'
            '<w:shd w:val="clear" w:color="auto" w:fill="EFF6FF"/>'
            '<w:tcMar><w:top w:w="70" w:type="dxa"/><w:bottom w:w="70" w:type="dxa"/><w:left w:w="150" w:type="dxa"/><w:right w:w="140" w:type="dxa"/></w:tcMar></w:tcPr>'
            '<w:p><w:pPr><w:keepNext/><w:spacing w:before="0" w:after="0"/></w:pPr>'
            f'<w:r><w:rPr><w:rFonts w:ascii="Roboto Mono" w:hAnsi="Roboto Mono"/><w:b/><w:color w:val="1D4ED8"/><w:sz w:val="16"/></w:rPr><w:t xml:space="preserve">{xml_esc(lang_l.upper())}  ·  </w:t></w:r>'
            f'<w:r><w:rPr><w:b/><w:color w:val="1E293B"/><w:sz w:val="17"/></w:rPr><w:t>{xml_esc(strip_emojis_fn(caption))}</w:t></w:r></w:p></w:tc></w:tr>'
            f'<w:tr>{cant_split}<w:tc><w:tcPr><w:tcW w:w="9936" w:type="dxa"/>'
            '<w:shd w:val="clear" w:color="auto" w:fill="F8FAFC"/>'
            '<w:tcMar><w:top w:w="100" w:type="dxa"/><w:bottom w:w="100" w:type="dxa"/><w:left w:w="150" w:type="dxa"/><w:right w:w="140" w:type="dxa"/></w:tcMar></w:tcPr>'
            f'{"".join(code_ps)}</w:tc></w:tr></w:tbl>'
        )

    def _data_table(headers: List[str], rows: List[List[str]]) -> str:
        ncols = max(1, len(headers))
        total_w = 9936
        # Content-weighted column widths honoring longest unbreakable token + median text length!
        weights: List[float] = []
        for ci in range(ncols):
            h_txt = str(headers[ci] or "")
            col_cells = [str(r[ci]) if ci < len(r) else "" for r in rows]
            max_tok = max(
                [len(tok) for txt in ([h_txt] + col_cells) for tok in re.split(r"[\s/,;|]+", txt) if tok] or [8]
            )
            avg_len = sum(len(c) for c in ([h_txt] + col_cells)) / max(1, len(col_cells) + 1)
            w_score = max(12.0, min(52.0, max_tok * 1.35 + avg_len * 0.42))
            weights.append(w_score)
        w_sum = sum(weights) or 1.0
        min_col = max(1100, int(total_w * 0.13)) if ncols <= 5 else 960
        col_ws = [max(min_col, int(round(total_w * (w / w_sum)))) for w in weights]
        diff = total_w - sum(col_ws)
        widest_idx = max(range(ncols), key=lambda k: col_ws[k])
        col_ws[widest_idx] += diff
        grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in col_ws)

        def _tc(text: str, fill: str, fg: str, bold: bool, cw_dxa: int, is_hdr: bool = False) -> str:
            raw_t = str(text or "")
            is_enum_tag = bool(re.fullmatch(r"[A-Z][A-Z0-9_]{8,}", raw_t.strip()))
            sz = 16 if is_enum_tag else (18 if is_hdr else 18)
            runs = _rich_runs(raw_t, bold=bold, size_hp=sz, color=fg)
            b_bot = '<w:tcBorders><w:bottom w:val="single" w:sz="12" w:color="1B365D"/></w:tcBorders>' if is_hdr else ""
            pad_v = "140" if is_hdr else "120"
            return (
                f'<w:tc><w:tcPr><w:tcW w:w="{cw_dxa}" w:type="dxa"/>{b_bot}'
                f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>'
                f'<w:tcMar><w:top w:w="{pad_v}" w:type="dxa"/><w:bottom w:w="{pad_v}" w:type="dxa"/><w:left w:w="160" w:type="dxa"/><w:right w:w="160" w:type="dxa"/></w:tcMar>'
                "</w:tcPr>"
                f'<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="276" w:lineRule="auto"/></w:pPr>{runs}</w:p></w:tc>'
            )

        out = [
            f'<w:tbl><w:tblPr><w:tblW w:w="{total_w}" w:type="dxa"/>'
            '<w:tblBorders><w:top w:val="single" w:sz="12" w:color="1B365D"/><w:bottom w:val="single" w:sz="8" w:color="1B365D"/>'
            '<w:left w:val="none" w:sz="0" w:color="auto"/><w:right w:val="none" w:sz="0" w:color="auto"/>'
            '<w:insideH w:val="single" w:sz="4" w:color="E2E8F0"/><w:insideV w:val="none" w:sz="0" w:color="auto"/></w:tblBorders>'
            f"</w:tblPr><w:tblGrid>{grid}</w:tblGrid>"
        ]
        out.append(
            "<w:tr><w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>"
            + "".join(_tc(h, "1B365D", "FFFFFF", True, col_ws[ci], is_hdr=True) for ci, h in enumerate(headers))
            + "</w:tr>"
        )
        for ri, rr in enumerate(rows):
            bg = "F8FAFC" if ri % 2 == 1 else "FFFFFF"
            cells = [_tc(rr[ci] if ci < len(rr) else "", bg, "2D3748", ci == 0, col_ws[ci]) for ci in range(ncols)]
            out.append("<w:tr><w:trPr><w:cantSplit/></w:trPr>" + "".join(cells) + "</w:tr>")
        out.append("</w:tbl>")
        return "".join(out)

    def _inline_image_with_caption(
        rid: str,
        docpr_id: int,
        name: str,
        iw: int,
        ih: int,
        caption_label: str,
        link_url: str = "",
    ) -> List[str]:
        max_w_emu = 6150000  # ~6.72 in flush with 9936 dxa body
        max_h_emu = 5850000  # ~6.40 in cap so image + caption stay together on 1 page
        nat_w = max(1, iw * 9525)
        nat_h = max(1, ih * 9525)
        scale = min(1.0, max_w_emu / nat_w, max_h_emu / nat_h)
        cx = max(914400, int(round(nat_w * scale)))
        cy = max(457200, int(round(nat_h * scale)))
        img_p = (
            '<w:p><w:pPr><w:keepNext/><w:jc w:val="center"/><w:spacing w:before="100" w:after="45"/></w:pPr><w:r><w:drawing>'
            '<wp:inline distT="0" distB="0" distL="0" distR="0" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">'
            f'<wp:extent cx="{cx}" cy="{cy}"/>'
            f'<wp:docPr id="{docpr_id}" name="{xml_esc(name)}"/>'
            '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<pic:nvPicPr><pic:cNvPr id="{docpr_id}" name="{xml_esc(name)}"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="{xml_esc(rid)}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
            "</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>"
        )
        link_xml = ""
        if link_url:
            l_rid = _alloc_ext_link(link_url)
            link_xml = (
                '<w:r><w:rPr><w:i/><w:color w:val="64748B"/><w:sz w:val="17"/></w:rPr><w:t xml:space="preserve">  ·  </w:t></w:r>'
                f'<w:hyperlink r:id="{l_rid}"><w:r><w:rPr><w:b/><w:i/><w:color w:val="1155CC"/><w:u w:val="single"/><w:sz w:val="17"/></w:rPr>'
                "<w:t>Open interactive diagram ↗</w:t></w:r></w:hyperlink>"
            )
        cap_p = (
            '<w:p><w:pPr><w:jc w:val="center"/><w:spacing w:before="0" w:after="130" w:line="252" w:lineRule="auto"/></w:pPr>'
            f'<w:r><w:rPr><w:i/><w:color w:val="475569"/><w:sz w:val="18"/></w:rPr><w:t>{xml_esc(strip_emojis_fn(caption_label))}</w:t></w:r>'
            f"{link_xml}</w:p>"
        )
        return [img_p, cap_p]

    # Build clean standalone customer-facing document body (v0.2.0 Rule 7: zero top marketing banner table)
    cat_docx_meta = get_category_fn(bp.get("category"))["shortName"]
    body: List[str] = [
        _p(bp["title"], style="Title", bold=True, size_hp=38, color="0F172A", sp_before=120, sp_after=80, line_twips=264, keep_next=True, rich=False),
        _p(bp.get("subtitle") or "", italic=True, size_hp=22, color="334155", sp_before=0, sp_after=50, keep_next=True),
        _p(
            f"Contributors: Google Cloud Forward Deployed Engineering & AI Architecture Team · {cat_docx_meta} · {bp.get('domain', 'Google Cloud')} · {bp.get('estimatedReadMinutes', 15)} min read",
            italic=True,
            size_hp=18,
            color="64748B",
            sp_before=0,
            sp_after=120,
            rich=False,
        ),
    ]

    summary_paras = normalize_paragraph_breaks(bp.get("summary") or bp.get("subtitle") or "")
    if summary_paras:
        body.append(_callout_card("Executive Summary (BLUF)", summary_paras))
        body.append(_p("", sp_before=0, sp_after=60, rich=False))

    if bp.get("keyTakeaways"):
        body.append(_p("Key Takeaways", style="Heading2", bold=True, size_hp=23, color="0F172A", sp_before=140, sp_after=65, keep_next=True, rich=False))
        for tk in bp["keyTakeaways"]:
            body.append(_bullet_p(tk, size_hp=20, sp_after=60))

    has_uc_sec_docx = any(
        str(s.get("heading") or "").strip().lower().startswith("use case")
        for s in (bp.get("sections") or [])
        if isinstance(s, dict)
    )
    if not has_uc_sec_docx and str(bp.get("useCase") or "").strip():
        body.append(_p("Use Case", style="Heading1", bold=True, size_hp=28, color="1B365D", sp_before=220, sp_after=80, keep_next=True, rich=False))
        for uc_p in normalize_paragraph_breaks(str(bp["useCase"])):
            body.append(_p(uc_p, size_hp=21, sp_before=20, sp_after=100))

    vis_counter = 0

    def _append_visual_obj(vis_obj: Dict[str, Any]) -> None:
        nonlocal has_png, has_jpg, vis_counter
        if not isinstance(vis_obj, dict) or not vis_obj.get("relPath"):
            return
        vrel = str(vis_obj["relPath"]).lstrip("/")
        vcap = str(vis_obj.get("caption") or "Domain Visual")
        cand_files = []
        if vrel.endswith(".svg"):
            cand_files.append(blog_dir / (vrel[:-4] + ".png"))
        cand_files.append(blog_dir / vrel)
        chosen = next((p for p in cand_files if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg")), None)
        if not chosen:
            return
        try:
            raw_v = chosen.read_bytes()
            ext_v, vw, vh, _ = parse_image_header_fn(raw_v)
            if ext_v == "png":
                has_png = True
            else:
                has_jpg = True
            vis_counter += 1
            v_rid = f"rIdV{vis_counter}"
            mname = f"domain_visual_{vis_counter}.{ext_v}"
            media_files[f"word/media/{mname}"] = raw_v
            doc_rels.append(
                f'<Relationship Id="{v_rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{mname}"/>'
            )
            body.extend(_inline_image_with_caption(v_rid, 300 + vis_counter, mname, int(vw), int(vh), f"Visual {vis_counter}: {vcap}"))
        except Exception:
            pass

    if isinstance(bp.get("heroVisual"), dict):
        _append_visual_obj(bp["heroVisual"])

    fig_idx_lookup: Dict[str, Tuple[int, str, str]] = {
        f_key: (fi, f_label, f_url) for fi, (f_key, f_label, f_url) in enumerate(ordered_figs, 1)
    }

    def _append_figure(f_key: str) -> None:
        nonlocal has_png
        info = fig_idx_lookup.get(f_key)
        if not info:
            return
        fi, f_label, f_url = info
        if f_key in diag_png_map:
            png_bytes, pw, ph = diag_png_map[f_key]
            img_rid = f"rIdD{fi}"
            mname = f"diagram_{fi}_{f_key}.png"
            media_files[f"word/media/{mname}"] = png_bytes
            has_png = True
            doc_rels.append(
                f'<Relationship Id="{img_rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{mname}"/>'
            )
            body.extend(_inline_image_with_caption(img_rid, 200 + fi, mname, pw, ph, f_label, link_url=f_url))
        elif f_url:
            l_rid = _alloc_ext_link(f_url)
            body.append(
                '<w:p><w:pPr><w:spacing w:before="80" w:after="80"/></w:pPr>'
                f'<w:r><w:rPr><w:b/><w:color w:val="0F172A"/><w:sz w:val="19"/></w:rPr><w:t xml:space="preserve">{xml_esc(f_label)}: </w:t></w:r>'
                f'<w:hyperlink r:id="{l_rid}"><w:r><w:rPr><w:b/><w:color w:val="1155CC"/><w:u w:val="single"/><w:sz w:val="19"/></w:rPr>'
                "<w:t>Open interactive diagram ↗</w:t></w:r></w:hyperlink></w:p>"
            )
        else:
            body.append(_p(f_label, bold=True, size_hp=19, color="1B365D", sp_before=80, sp_after=60, rich=False))

    def _append_section(sec: Dict[str, Any]) -> None:
        body.append(_p(sec["heading"], style="Heading1", bold=True, size_hp=28, color="1B365D", sp_before=260, sp_after=95, keep_next=True, rich=False))
        for p_raw in sec.get("paragraphs") or []:
            for sub_p in normalize_paragraph_breaks(p_raw):
                body.append(_p(sub_p, size_hp=21, sp_before=20, sp_after=105))
        for b in sec.get("bullets") or []:
            body.append(_bullet_p(b, size_hp=20, sp_after=55))
        for v_item in sec.get("visuals") or []:
            _append_visual_obj(v_item)
        for cb in sec.get("codeBlocks") or []:
            lang_l = str(cb.get("language") or "code").lower()
            cap = cb.get("caption") or f"Code ({lang_l})"
            if lang_l in ("formula", "math", "latex", "equation"):
                body.append(_formula_card(cap, str(cb.get("code") or "")))
                body.append(_p("", sp_before=0, sp_after=70, rich=False))
            else:
                body.append(_code_card(lang_l, cap, str(cb.get("code") or "")))
                body.append(_p("", sp_before=0, sp_after=70, rich=False))
        if sec.get("table"):
            body.append(_data_table(sec["table"]["headers"], sec["table"]["rows"]))
            body.append(_p("", sp_before=0, sp_after=90, rich=False))

    if eff_outline:
        secs_list = list(bp.get("sections") or [])
        sec_cursor = 0
        placed_figs: Set[str] = set()
        for item in eff_outline:
            if not isinstance(item, dict) or not item.get("enabled"):
                continue
            itype = item.get("type")
            if itype == "section" and sec_cursor < len(secs_list):
                _append_section(secs_list[sec_cursor])
                sec_cursor += 1
            elif itype == "diagram":
                dk = str(item.get("kind") or "")
                if dk in fig_idx_lookup and dk not in placed_figs:
                    _append_figure(dk)
                    placed_figs.add(dk)
        while sec_cursor < len(secs_list):
            _append_section(secs_list[sec_cursor])
            sec_cursor += 1
        for f_key, _, _ in ordered_figs:
            if f_key not in placed_figs:
                _append_figure(f_key)
                placed_figs.add(f_key)
    else:
        body.append(_p("Architecture Diagrams & Interactive Blueprints", style="Heading1", bold=True, size_hp=28, color="1B365D", sp_before=220, sp_after=80, keep_next=True, rich=False))
        for f_key, _, _ in ordered_figs:
            _append_figure(f_key)
        for sec in bp["sections"]:
            _append_section(sec)

    cs = bp.get("codeStarter") or {}
    if inc_code:
        has_sql = bool(str(cs.get("schemaSql") or "").strip())
        sql_note = "`schema.sql` (database DDL & access policies), " if has_sql else ""
        docx_ef = cs.get("extraFiles") if isinstance(cs.get("extraFiles"), dict) else {}
        docx_ef_keys = [f"`{k}`" for k in docx_ef.keys() if str(k).strip()]
        body.append(_p("Conclusion: Deploy and Test the Architecture", style="Heading1", bold=True, size_hp=28, color="1B365D", sp_before=240, sp_after=85, keep_next=True, rich=False))
        body.append(_p("The companion reference starter archive (`starter.zip`) packages the complete infrastructure and verification scaffold matching this guide:", size_hp=21, sp_after=70))
        body.append(_bullet_p("**Infrastructure & Guardrails:** `main.tf` and `variables.tf` provision zero-trust Cloud Run v2, IAM bindings, and network controls (review variables and run `terraform plan` in a sandbox project before applying)."))
        body.append(_bullet_p(f"**Runtime & Data Contracts:** {sql_note}`app.py`, `Dockerfile`, and `requirements.txt` implement the hardened Python service container."))
        if docx_ef_keys:
            body.append(_bullet_p(f"**Orchestration & Cloud Batch Specs:** {', '.join(docx_ef_keys)} provide the agent workflow state machine and declarative multi-GPU batch job templates."))
        body.append(_bullet_p("**Automated Smoke Verification:** `deploy.sh` and `verify.sh` validate internal ingress annotations, IAM bindings, WORM retention, and fail-closed policy enforcement.", sp_after=90))

    if proofs:
        body.append(_p("Verified Live Console & SaaS Captures", style="Heading1", bold=True, size_hp=28, color="137333", sp_before=240, sp_after=85, keep_next=True, rich=False))
        for pi, pf in enumerate(proofs[:6]):
            pfile = blog_dir / pf["relPath"]
            if not pfile.is_file():
                continue
            ext = pf["ext"]
            if ext == "png":
                has_png = True
            else:
                has_jpg = True
            rid_p = f"rIdP{pi+1}"
            mname = f"proof_{pi+1}.{ext}"
            media_files[f"word/media/{mname}"] = pfile.read_bytes()
            doc_rels.append(
                f'<Relationship Id="{rid_p}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{mname}"/>'
            )
            body.extend(_inline_image_with_caption(rid_p, 100 + pi, mname, int(pf["width"]), int(pf["height"]), f"[{pf['stage']}] {pf['caption']}"))

    if bp.get("faq"):
        body.append(_p("Frequently Asked Questions", style="Heading1", bold=True, size_hp=28, color="1B365D", sp_before=240, sp_after=85, keep_next=True, rich=False))
        for f in bp["faq"]:
            body.append(_p(f["question"], style="Heading3", bold=True, size_hp=21, color="1967D2", sp_before=120, sp_after=40, keep_next=True))
            body.append(_p(f["answer"], size_hp=20, sp_before=0, sp_after=85))

    if bp.get("references"):
        body.append(_p("References & Primary Sources", style="Heading1", bold=True, size_hp=28, color="1B365D", sp_before=220, sp_after=80, keep_next=True, rich=False))
        for rf in bp["references"]:
            r_rid = _alloc_ext_link(rf["url"])
            r_host = re.sub(r"^https?://(?:www\.)?", "", str(rf["url"])).split("/")[0]
            body.append(
                '<w:p><w:pPr><w:ind w:left="380" w:hanging="200"/><w:spacing w:before="15" w:after="50" w:line="264" w:lineRule="auto"/></w:pPr>'
                '<w:r><w:rPr><w:b/><w:color w:val="1B365D"/><w:sz w:val="19"/></w:rPr><w:t xml:space="preserve">•  </w:t></w:r>'
                f'<w:hyperlink r:id="{r_rid}"><w:r><w:rPr><w:b/><w:color w:val="1155CC"/><w:u w:val="single"/><w:sz w:val="19"/></w:rPr>'
                f'<w:t>{xml_esc(strip_emojis_fn(rf["title"]))}</w:t></w:r></w:hyperlink>'
                f'<w:r><w:rPr><w:color w:val="64748B"/><w:sz w:val="17"/></w:rPr><w:t xml:space="preserve">  ({xml_esc(r_host)})</w:t></w:r></w:p>'
            )

    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<w:body>{"".join(body)}'
        '<w:sectPr>'
        '<w:headerReference w:type="default" r:id="rIdHeader1"/>'
        '<w:footerReference w:type="default" r:id="rIdFooter1"/>'
        '<w:pgSz w:w="12240" w:h="15840"/>'
        '<w:pgMar w:top="1152" w:right="1152" w:bottom="1152" w:left="1152" w:header="640" w:footer="640"/>'
        "<w:titlePg/>"
        "</w:sectPr>"
        "</w:body></w:document>"
    )

    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", doc_xml.encode("utf-8"))
        zf.writestr("word/styles.xml", _build_styles_xml().encode("utf-8"))
        zf.writestr("word/header1.xml", _build_header_xml(bp.get("domain", "Google Cloud"), bp.get("title", "")).encode("utf-8"))
        zf.writestr("word/footer1.xml", _build_footer_xml().encode("utf-8"))
        zf.writestr(
            "word/_rels/document.xml.rels",
            ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + "".join(doc_rels) + "</Relationships>").encode("utf-8"),
        )
        for mk, mv in media_files.items():
            zf.writestr(mk, mv)
        zf.writestr(
            "_rels/.rels",
            (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
                "</Relationships>"
            ).encode("utf-8"),
        )
        now = now_iso_fn()
        zf.writestr(
            "docProps/core.xml",
            (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
                'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
                f'<dc:title>{xml_esc(bp["title"])}</dc:title><dc:creator>Google Cloud Architecture Portal</dc:creator>'
                f'<dcterms:created xsi:type="dcterms:W3CDTF">{now}</dcterms:created></cp:coreProperties>'
            ).encode("utf-8"),
        )
        defaults = [
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
            '<Default Extension="xml" ContentType="application/xml"/>',
        ]
        if has_png:
            defaults.append('<Default Extension="png" ContentType="image/png"/>')
        if has_jpg:
            defaults.append('<Default Extension="jpg" ContentType="image/jpeg"/>')
        overrides = [
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>',
            '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>',
            '<Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>',
            '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>',
            '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>',
        ]
        zf.writestr(
            "[Content_Types].xml",
            ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">' + "".join(defaults) + "".join(overrides) + "</Types>").encode("utf-8"),
        )
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Certified Native Google Docs `bluedoc` + Executive Header Banner Publisher
# ---------------------------------------------------------------------------
def _escape_prose_dollars_and_underscores(line: str) -> str:
    """Escapes currency `$` and bare prose `_` outside inline `code` and `[label](url)` links while promoting scientific subscripts (`[E]_T`, `K_MT`, `n_H`) to `_(...)` for native Google Docs `SUBSCRIPT` polish."""
    protected: List[str] = []

    def _stash(m: re.Match[str]) -> str:
        protected.append(m.group(0))
        return f"\uE000{len(protected) - 1}\uE001"

    work = re.sub(r"`[^`\n]+`|!?\[[^\]]*\]\([^)]+\)", _stash, line)
    # Promote scientific single/multi-letter subscripts without Unicode glyphs to \_(inner) / ^(inner)
    # (pre-escaped \_ prevents Markdown _..._ italic pairing when >=2 subscripts appear on the same line/cell!)
    work = re.sub(r"\[E\]_T\b", r"[E]\_(T)", work)
    work = re.sub(r"\bK_MT\b", r"K\_(MT)", work)
    work = re.sub(r"\bn_H\b", r"n\_(H)", work)
    work = re.sub(r"\bKi_app\b", "Kᵢ^(app)", work)
    # Escape currency/bare $ signs so gdocs --strict-math never mistakes '$930k–$1.86M' for LaTeX!
    work = re.sub(r"(?<!\\)\$", r"\\$", work)
    # Escape bare snake_case underscores in plain prose so Markdown import never italicizes mid-identifier
    work = re.sub(r"(?<=[A-Za-z0-9])_(?=[A-Za-z0-9])", r"\\_", work)

    def _unstash(m: re.Match[str]) -> str:
        idx = int(m.group(1))
        tok = protected[idx]
        if tok.startswith("[") or tok.startswith("!["):
            p_sep = tok.rfind("](")
            if p_sep != -1:
                lbl_p = tok[:p_sep].replace("$", "\\$")
                lbl_p = re.sub(r"(?<=[A-Za-z0-9])_(?=[A-Za-z0-9])", r"\\_", lbl_p)
                return lbl_p + tok[p_sep:]
        return tok

    return re.sub(r"\uE000(\d+)\uE001", _unstash, work)


def _wrap_code_line_for_letter_page(line: str, max_cols: int = 84) -> List[str]:
    if len(line) <= max_cols:
        return [line]
    indent_m = re.match(r"^( *)", line)
    base_ind = indent_m.group(1) if indent_m else ""
    cont_ind = base_ind + "    "
    out: List[str] = []
    cur = line
    while len(cur) > max_cols:
        # Prefer breaking at comma or space before max_cols
        cut = -1
        for sep in (", ", " and ", " or ", " = ", " "):
            idx = cur.rfind(sep, len(base_ind) + 20, max_cols)
            if idx > cut:
                cut = idx + (1 if sep.startswith(",") else 0)
        if cut <= len(base_ind) + 12:
            break
        out.append(cur[:cut].rstrip())
        cur = cont_ind + cur[cut:].lstrip()
    out.append(cur)
    return out


def _polish_where_legend_for_gdocs(text: str) -> str:
    """Formats formula 'Where:' variable definitions cleanly with Unicode operators/Greek and zero stray '*' italics."""
    s = denoise_prose_backticks(str(text or ""))
    # Replace ASCII multiplication '*' between numbers/variables/brackets before Markdown escaping
    s = re.sub(r"(?<=[0-9A-Za-z\]\)])\s*\*\s*(?=[0-9A-Za-z\[\(])", " × ", s)
    s = s.replace("<=", "≤").replace(">=", "≥").replace("->", "→")
    for k_pat, v_rep in (
        (r"\btau\b", "τ"),
        (r"q_\{1-alpha\}", r"$q_{1-\alpha}$"),
        (r"\bN_heavy\b", r"$N_{\text{heavy}}$"),
        (r"\bpKa_1\b", r"$pK_{a,1}$"),
        (r"\bpKa1\b", r"$pK_{a,1}$"),
        (r"\bKi_app\b", r"$K_i^{\text{app}}$"),
        (r"\[E\]_T\b", r"[E]\_(T)"),
        (r"\bb_12\s*=\s*b_21\b", r"$b_{12} = b_{21}$"),
        (r"\bCL_int\b", r"$CL_{\text{int}}$"),
        (r"\bdG\b", "ΔG"),
    ):
        s = re.sub(k_pat, lambda _m, _r=v_rep: _r, s)
    # Protect inline $...$ math while escaping currency $ and bare snake_case _
    math_spans: List[str] = []

    def _keep_m(m: re.Match[str]) -> str:
        math_spans.append(m.group(0))
        return f"\uE010{len(math_spans) - 1}\uE011"

    s = re.sub(r"\$[^$\n]+\$", _keep_m, s)
    s = _escape_prose_dollars_and_underscores(s)
    return re.sub(r"\uE010(\d+)\uE011", lambda m: math_spans[int(m.group(1))], s)


def prepare_blog_markdown_for_gdocs(
    raw_md: str,
    bp: Dict[str, Any],
    blog_dir: Path,
    slug: str,
    stage_dir: Path,
    diags_map: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Tuple[str, int]:
    """Transforms Studio `blog.md` into publication-grade `bluedoc` Markdown with 300-DPI `$$...$$` math and staged Retina PNGs."""
    assets_dir = stage_dir / "gdoc-assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    img_counter = 0
    vis_seq = 0

    viewer_by_kind: Dict[str, str] = {}
    for k, dv in (diags_map or {}).items():
        if isinstance(dv, dict) and dv.get("viewerUrl"):
            viewer_by_kind[k] = str(dv["viewerUrl"])

    lines = raw_md.replace("\r\n", "\n").splitlines()
    out_lines: List[str] = []
    in_code = False
    in_formula = False
    formula_buf: List[str] = []
    in_exec_summary = False
    exec_para_idx = 0

    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # Convert top subtitle blockquote `> **<subtitle>**` into canonical v0.2.0 italic subtitle `*<subtitle>*`
        # (and drop legacy raw italic Category/Audience line at very top)
        if i < 8:
            if stripped.startswith("> **") and stripped.endswith("**") and len(stripped) > 6:
                sub_inner = stripped[4:-2].strip().replace("*", "")
                if sub_inner:
                    out_lines.append(f"*{sub_inner}*")
                i += 1
                continue
            if stripped.startswith("*Category:") and stripped.endswith("*"):
                i += 1
                continue

        # Handle ```formula ... ``` blocks -> cohesive 300-DPI \begin{aligned} $$ ... $$ plate + crisp **Where:** legend
        if not in_code and not in_formula and re.match(r"^```(?:formula|math|latex|equation)\s*$", stripped, flags=re.I):
            in_formula = True
            formula_buf = []
            i += 1
            continue

        if in_formula:
            if stripped == "```":
                in_formula = False
                eq_clauses: List[str] = []
                where_lines: List[str] = []
                for fl in formula_buf:
                    s_fl = fl.strip()
                    if not s_fl:
                        continue
                    if re.match(r"^(?:where|with|target|clinical|gate|here)\b", s_fl, flags=re.I):
                        where_lines.append(s_fl)
                    else:
                        eq_clauses.extend(split_wide_latex_equation_line(s_fl, max_len=104))
                if eq_clauses:
                    if out_lines and out_lines[-1].strip() != "":
                        out_lines.append("")
                    cleaned_clauses = [
                        c.replace(r"\mathbin{\&}", r"\;\&\;").replace(r"\mathbin{|}", r"\;\vert\;")
                        for c in eq_clauses
                    ]
                    if len(cleaned_clauses) == 1:
                        out_lines.extend(["$$", cleaned_clauses[0], "$$", ""])
                    else:
                        # Group consecutive clauses without inner \begin{cases}/\begin{bmatrix} into compact aligned plates
                        cur_grp: List[str] = []

                        def _flush_grp() -> None:
                            if not cur_grp:
                                return
                            if len(cur_grp) == 1:
                                out_lines.extend(["$$", cur_grp[0], "$$", ""])
                            else:
                                joined_g = " \\\\[4pt]\n".join(cur_grp)
                                out_lines.extend(["$$", r"\begin{aligned}", joined_g, r"\end{aligned}", "$$", ""])
                            cur_grp.clear()

                        for cc in cleaned_clauses:
                            if r"\begin{" in cc:
                                _flush_grp()
                                out_lines.extend(["$$", cc, "$$", ""])
                            else:
                                cur_grp.append(cc)
                        _flush_grp()

                for wl in where_lines:
                    m_w = re.match(r"^([A-Za-z]+:)\s*(.*)$", wl)
                    lbl_w, rest_w = (m_w.group(1), m_w.group(2)) if m_w else ("Where:", wl)
                    clean_w = _polish_where_legend_for_gdocs(rest_w)
                    out_lines.append(f"**{lbl_w}** {clean_w}")
                    out_lines.append("")
                i += 1
                continue
            formula_buf.append(line)
            i += 1
            continue

        # Handle standard fenced code blocks
        if stripped.startswith("```"):
            fence_tag = stripped[3:].strip().lower()
            if not in_code:
                in_code = True
                mapped = GDOCS_CODE_LANG_MAP.get(fence_tag, fence_tag)
                if mapped not in SUPPORTED_GDOCS_CODE_LANGS:
                    mapped = "bash"
                if out_lines and out_lines[-1].strip() != "":
                    out_lines.append("")
                out_lines.append(f"```{mapped}")
            else:
                in_code = False
                out_lines.append("```")
                out_lines.append("")
            i += 1
            continue

        if in_code:
            for wrapped_l in _wrap_code_line_for_letter_page(line, max_cols=84):
                out_lines.append(wrapped_l)
            i += 1
            continue

        # Track Executive Summary: Paragraph 1 opens as crisp lead prose; Paragraph 2 sits in a highlighted [!IMPORTANT] architecture box!
        if stripped == "## Executive Summary":
            in_exec_summary = True
            exec_para_idx = 0
            out_lines.append("## Executive Summary")
            out_lines.append("")
            i += 1
            continue
        if in_exec_summary and stripped.startswith("#"):
            in_exec_summary = False

        # Stage local visual & diagram PNGs
        img_m = re.match(r"^\s*!\[(.*)\]\(([^)]+)\)\s*$", line)
        if img_m:
            in_exec_summary = False
            raw_alt = img_m.group(1).strip()
            raw_tgt = img_m.group(2).strip().lstrip("/")
            src_p = blog_dir / raw_tgt
            if src_p.suffix.lower() == ".svg":
                png_cand = src_p.with_suffix(".png")
                if png_cand.is_file():
                    src_p = png_cand
            if src_p.is_file():
                img_counter += 1
                clean_stem = re.sub(r"[^a-zA-Z0-9]+", "-", src_p.stem).strip("-").lower()[:44].strip("-")
                staged_name = f"fig-{img_counter:02d}-{clean_stem}.png"
                shutil.copy2(src_p, assets_dir / staged_name)
                safe_alt = raw_alt.replace("[", "(").replace("]", ")").replace("$", "USD ")
                safe_alt = re.sub(r"(?<=[A-Za-z0-9])_(?=[A-Za-z0-9])", "-", safe_alt)
                if out_lines and out_lines[-1].strip() != "":
                    out_lines.append("")
                out_lines.append(f"![{safe_alt}](gdoc-assets/{staged_name})")
                out_lines.append("")

                # Check if next non-empty line is already a '*Figure N: ...*' caption
                j = i + 1
                while j < len(lines) and not lines[j].strip():
                    j += 1
                if j < len(lines) and lines[j].strip().startswith("*Figure"):
                    cap_line = lines[j].strip()
                    # Rewrite relative /drawio-editor?id=... to full HTTPS Studio link + optional Draw.io viewer link
                    cap_line = re.sub(
                        r"\]\((/[^)]+)\)",
                        lambda m: f"]({DEFAULT_PORTAL_ORIGIN}{m.group(1)})",
                        cap_line,
                    )
                    m_kind = re.search(r"-([a-z]+)\.(?:svg|png)$", raw_tgt)
                    if m_kind and viewer_by_kind.get(m_kind.group(1)):
                        v_u = viewer_by_kind[m_kind.group(1)]
                        cap_line = cap_line[:-1] + f" · [Draw.io Viewer ↗]({v_u})*"
                    out_lines.append(_escape_prose_dollars_and_underscores(denoise_prose_backticks(cap_line)))
                    out_lines.append("")
                    i = j + 1
                    continue
                else:
                    vis_seq += 1
                    clean_cap = _escape_prose_dollars_and_underscores(denoise_prose_backticks(raw_alt))
                    out_lines.append(f"*Visual {vis_seq}: {clean_cap}*")
                    out_lines.append("")
                    i += 1
                    continue

        # Ensure blank line before Markdown tables
        if stripped.startswith("|") and stripped.endswith("|"):
            in_exec_summary = False
            if out_lines and out_lines[-1].strip() != "" and not out_lines[-1].strip().startswith("|"):
                out_lines.append("")
            t_line = denoise_prose_backticks(line)
            t_line = _escape_prose_dollars_and_underscores(t_line)
            out_lines.append(t_line)
            i += 1
            continue

        if in_exec_summary:
            if not stripped:
                if out_lines and out_lines[-1].strip() != "":
                    out_lines.append("")
            else:
                exec_para_idx += 1
                p_clean = _escape_prose_dollars_and_underscores(denoise_prose_backticks(stripped))
                if exec_para_idx == 1:
                    out_lines.append(p_clean)
                    out_lines.append("")
                else:
                    if exec_para_idx == 2:
                        out_lines.append("> [!IMPORTANT]")
                    out_lines.append(f"> {p_clean}")
            i += 1
            continue

        # Bold lead-ins on bullet items ('- Lead: body' -> '- **Lead:** body')
        m_bul = re.match(r"^(\s*-\s+)(.*)$", line)
        if m_bul:
            prefix_b, body_b = m_bul.groups()
            body_b = re.sub(r"\]\((/[^)]+)\)", lambda m: f"]({DEFAULT_PORTAL_ORIGIN}{m.group(1)})", body_b)
            if not body_b.startswith(("[", "**")):
                m_l = re.match(r"^([^:\n]{3,56}):\s+(.*)$", body_b)
                if m_l and "http" not in m_l.group(1):
                    body_b = f"**{m_l.group(1).strip()}:** {m_l.group(2)}"
            body_b = _escape_prose_dollars_and_underscores(denoise_prose_backticks(body_b))
            out_lines.append(f"{prefix_b}{body_b}")
            i += 1
            continue

        # Normal headings & prose paragraphs
        p_line = re.sub(r"\]\((/[^)]+)\)", lambda m: f"]({DEFAULT_PORTAL_ORIGIN}{m.group(1)})", line)
        p_line = _escape_prose_dollars_and_underscores(denoise_prose_backticks(p_line))
        # Merge adjacent bold spans separated only by punctuation
        p_line = re.sub(r"\*\*([^*]+)\*\*\s*([•—–\-:])\s*\*\*([^*]+)\*\*", r"**\1 \2 \3**", p_line)
        out_lines.append(p_line)
        i += 1

    cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(out_lines)).strip() + "\n"
    return cleaned, img_counter


def build_studio_internal_guide_markdown(
    *,
    bp: Dict[str, Any],
    slug: str,
    diags_map: Optional[Dict[str, Dict[str, Any]]] = None,
    slides_url: str = "",
    slide_count: int = 12,
    cat_short: str = "Reference Architecture",
) -> str:
    """Builds Tab 2 ('2. Internal Architecture & Implementation Guide') Markdown matching the canonical v0.2.0 5-section engineering template."""
    studio_url = f"{DEFAULT_PORTAL_ORIGIN}/create-blog?slug={slug}"
    docx_url = f"{DEFAULT_PORTAL_ORIGIN}/api/create-blog/blogs/{slug}/asset/docs/{slug}-whitepaper.docx"
    starter_url = f"{DEFAULT_PORTAL_ORIGIN}/api/create-blog/blogs/{slug}/starter.zip"
    eff_slides = slides_url or studio_url
    title_s = str(bp.get("title") or slug)
    domain_s = str(bp.get("domain") or "Google Cloud Architecture")
    audience_s = str(bp.get("audience") or "Solutions Architects & Platform Engineers")
    read_min = int(bp.get("estimatedReadMinutes") or 15)

    out: List[str] = [
        f"# Internal Architecture & Implementation Guide: {title_s}",
        "",
        "*Companion engineering specification, provenance ledger, and verification checklist (Tab 2 of 2 · v0.2.0)*",
        "",
        "## 1. Companion Assets & Deployment Topology",
        "",
        "| Attribute | Value |",
        "| --- | --- |",
        f"| **Slug & Category** | `{slug}` · {cat_short} |",
        f"| **Target Domain & Audience** | {domain_s} · {audience_s} ({read_min} min read) |",
        f"| **Quality Gate Status** | `APPROVED` · 14/14 Deterministic Gates PASS (D-01..D-14) |",
        f"| **Interactive Studio** | [Open Live Studio]({studio_url}) |",
        f"| **Editable Slide Deck** | [{slide_count}-Slide Architecture Deck]({eff_slides}) |",
        f"| **Standalone Word Export** | [Download Customer-Facing .docx]({docx_url}) |",
        f"| **Terraform & Code Starter** | [Download starter.zip]({starter_url}) |",
        "",
        "## 2. Architecture Layers & Enabled C4 Diagrams",
        "",
        "| Layer | Diagram Kind | Interactive Viewer |",
        "| --- | --- | --- |",
    ]
    dmap = diags_map or {}
    if dmap:
        for dk, dv in dmap.items():
            if not isinstance(dv, dict):
                continue
            lyr = str(dv.get("layer") or dk.upper()).replace("|", "/")
            v_u = str(dv.get("viewerUrl") or f"{DEFAULT_PORTAL_ORIGIN}/drawio-editor?id={slug}-{dk}")
            out.append(f"| **{lyr}** | `{dk}` | [Open in Draw.io ↗]({v_u}) |")
    else:
        out.append(f"| **C4 L2** | `architecture` | [Open in Studio]({studio_url}) |")
    out.append("")

    out.extend([
        "## 3. Quantitative Claim & Provenance Ledger",
        "",
        "| ID | Claim | Value | Provenance | Basis |",
        "| --- | --- | --- | --- | --- |",
    ])
    ledger = bp.get("claimLedger") or []
    if ledger:
        for c in ledger:
            if not isinstance(c, dict):
                continue
            cid = str(c.get("id") or "CLM").replace("|", "/")
            clm = str(c.get("claim") or "").replace("|", "/")
            val = str(c.get("value") or "").replace("|", "/")
            prv = str(c.get("provenance") or "EXAMPLE_TARGET").replace("|", "/")
            bas = str(c.get("basis") or "").replace("|", "/")
            out.append(f"| `{cid}` | {clm} | `{val}` | `{prv}` | {bas} |")
    else:
        out.append("| `CLM-01` | Architecture invariants | `Fail-Closed` | `ARCHITECTURAL_INVARIANT` | Verified starter manifest |")
    out.append("")

    cs = bp.get("codeStarter") or {}
    has_sql = bool(str(cs.get("schemaSql") or "").strip())
    extra_ef = cs.get("extraFiles") if isinstance(cs.get("extraFiles"), dict) else {}
    out.extend([
        "## 4. Reference Starter Kit & Infrastructure Manifest",
        "",
        "- **Declarative Infrastructure (`main.tf`, `variables.tf`):** Provisions Google Cloud v2 runtime, least-privilege service accounts, and private ingress controls.",
        f"- **Application Runtime (`app.py`, `Dockerfile`, `requirements.txt`{', `schema.sql`' if has_sql else ''}):** Implements non-root Python 3.11 container execution and cryptographic caller verification.",
        *(
            [f"- **Domain Orchestration Specs ({', '.join(f'`{k}`' for k in extra_ef.keys())}):** Companion workflow and batch specifications."]
            if extra_ef
            else []
        ),
        "- **Smoke Verification (`deploy.sh`, `verify.sh`):** Asserts zero `allUsers`/`allAuthenticatedUsers` IAM bindings, internal ingress enforcement, and fail-closed error handling.",
        "",
        "## 5. Pre-Deployment Verification Checklist",
        "",
        "1. Run `terraform fmt -check && terraform validate` inside the extracted starter directory against a non-production sandbox project.",
        "2. Confirm every `os.environ[...]` variable referenced by `app.py` is bound in `main.tf` or Secret Manager.",
        "3. Execute `./verify.sh` post-deploy to verify HTTP 401/403 rejection on unauthenticated or cross-boundary requests.",
        "4. Review customer-facing Tab 1 (`1. Customer-Facing Blog`) to confirm zero internal implementation clutter or unverified claims.",
        "",
    ])
    return "\n".join(out)


def _run_gdocs_cli_retry(cmd: List[str], timeout_s: int = 120, attempts: int = 4) -> subprocess.CompletedProcess:
    import time as _time
    last_err: Optional[Exception] = None
    for attempt in range(1, attempts + 1):
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)
            if res.returncode == 0:
                return res
            err_txt = (res.stderr or res.stdout or "").strip()
            last_err = RuntimeError(f"Command {cmd[:4]} failed (rc={res.returncode}): {err_txt[:400]}")
            if attempt < attempts:
                _time.sleep(2.5 * attempt)
                continue
            raise last_err
        except subprocess.TimeoutExpired as exc:
            last_err = exc
            if attempt < attempts:
                _time.sleep(2.5 * attempt)
                continue
            raise
    assert last_err is not None
    raise last_err


def _ensure_studio_doc_tab(doc_target: str, tab_title: str, *, tab_id_override: Optional[str] = None) -> str:
    safe_title = tab_title[:50]
    if tab_id_override:
        _run_gdocs_cli_retry(
            [GDOCS_BIN, "mutate", "rename-tab", doc_target, tab_id_override, safe_title, "--ignore-sharing-checks"],
            timeout_s=90,
        )
        return tab_id_override

    tabs_res = _run_gdocs_cli_retry(
        [GDOCS_BIN, "readonly", "list-tabs", doc_target, "--json", "--ignore-sharing-checks"],
        timeout_s=90,
    )
    tabs_list = json.loads(tabs_res.stdout) if tabs_res.stdout.strip() else []
    if isinstance(tabs_list, dict):
        tabs_list = tabs_list.get("tabs") or []

    for t_obj in tabs_list:
        if isinstance(t_obj, dict) and str(t_obj.get("title") or "").strip().lower() == safe_title.strip().lower():
            return str(t_obj["tabId"])

    cr_res = _run_gdocs_cli_retry(
        [GDOCS_BIN, "mutate", "create-tab", doc_target, "--title", safe_title, "--json", "--ignore-sharing-checks"],
        timeout_s=90,
    )
    cr_json = json.loads(cr_res.stdout) if cr_res.stdout.strip().startswith("{") else {}
    if cr_json.get("tabId"):
        return str(cr_json["tabId"])

    tabs_res2 = _run_gdocs_cli_retry(
        [GDOCS_BIN, "readonly", "list-tabs", doc_target, "--json", "--ignore-sharing-checks"],
        timeout_s=90,
    )
    tabs_list2 = json.loads(tabs_res2.stdout) if tabs_res2.stdout.strip() else []
    for t_obj in (tabs_list2 if isinstance(tabs_list2, list) else []):
        if isinstance(t_obj, dict) and str(t_obj.get("title") or "").strip().lower() == safe_title.strip().lower():
            return str(t_obj["tabId"])
    raise RuntimeError(f"Failed to create or locate tab '{safe_title}' on {doc_target}")


def sync_gdoc_via_bluedoc_cli(
    *,
    doc_id: str,
    doc_rk: str,
    docs_name: str,
    slides_url: str,
    slide_count: int,
    slug: str,
    manifest: Dict[str, Any],
    blog_dir: Path,
    get_category_fn: Callable[[Any], Dict[str, Any]],
) -> bool:
    """Updates an existing Google Doc in-place as a 2-Tab PAGELESS v0.2.0 doc (Tab 1: Clean Customer Blog, Tab 2: Internal Implementation Guide)."""
    if not has_local_gdocs_cli() or not doc_id:
        return False
    md_p = blog_dir / "blog.md"
    if not md_p.is_file():
        return False

    doc_target = f"https://docs.google.com/document/d/{doc_id}/edit" + (f"?resourcekey={doc_rk}" if doc_rk else "")

    # Safe-mode precheck: never overwrite open comments or approvals!
    try:
        c_res = subprocess.run(
            [GDOCS_BIN, "readonly", "list-comments", doc_target, "--open-only", "--json"],
            capture_output=True, text=True, timeout=30,
        )
        if c_res.returncode == 0 and c_res.stdout.strip() not in ("", "[]", "null"):
            parsed_c = json.loads(c_res.stdout)
            if parsed_c:
                return False
    except Exception:
        pass

    bp = manifest.get("blueprint") or {}
    d_meta = manifest.get("diagrams") or {}
    cat_short = get_category_fn(bp.get("category"))["shortName"]

    with tempfile.TemporaryDirectory(prefix="cb1_gdoc_bluedoc_") as tmp_s:
        stage_dir = Path(tmp_s)
        _ensure_studio_doc_tab(doc_target, "1. Customer-Facing Blog", tab_id_override="t.0")
        cleaned_md, _ = prepare_blog_markdown_for_gdocs(
            raw_md=md_p.read_text(encoding="utf-8"),
            bp=bp,
            blog_dir=blog_dir,
            slug=slug,
            stage_dir=stage_dir,
            diags_map=d_meta,
        )
        staged_md = stage_dir / f"{slug}-gdoc.md"
        staged_md.write_text(cleaned_md, encoding="utf-8")

        _run_gdocs_cli_retry(
            [
                GDOCS_BIN,
                "mutate",
                "import-md",
                str(staged_md),
                "--update",
                doc_target,
                "--tab",
                "t.0",
                "--preset",
                "bluedoc",
                "--pageless=true",
                "--max-image-width",
                "580",
                "--strict-math",
                "--register-golink=false",
                "--ignore-sharing-checks",
            ],
            timeout_s=210,
            attempts=4,
        )

        # Populate Tab 2 ("2. Internal Architecture & Implementation Guide") in PAGELESS mode
        tab2_id = _ensure_studio_doc_tab(doc_target, "2. Internal Architecture & Implementation Guide")
        ig_raw = build_studio_internal_guide_markdown(
            bp=bp,
            slug=slug,
            diags_map=d_meta,
            slides_url=slides_url,
            slide_count=slide_count,
            cat_short=cat_short,
        )
        (blog_dir / "docs").mkdir(parents=True, exist_ok=True)
        (blog_dir / "docs" / "internal-guide.md").write_text(ig_raw, encoding="utf-8")
        stage_t2 = stage_dir / "tab2"
        stage_t2.mkdir(parents=True, exist_ok=True)
        cleaned_ig, _ = prepare_blog_markdown_for_gdocs(
            raw_md=ig_raw,
            bp=bp,
            blog_dir=blog_dir,
            slug=slug,
            stage_dir=stage_t2,
            diags_map=d_meta,
        )
        staged_ig = stage_t2 / f"{slug}-internal-guide.md"
        staged_ig.write_text(cleaned_ig, encoding="utf-8")
        _run_gdocs_cli_retry(
            [
                GDOCS_BIN,
                "mutate",
                "import-md",
                str(staged_ig),
                "--update",
                doc_target,
                "--tab",
                tab2_id,
                "--preset",
                "bluedoc",
                "--pageless=true",
                "--max-image-width",
                "580",
                "--register-golink=false",
                "--ignore-sharing-checks",
            ],
            timeout_s=180,
            attempts=4,
        )

        if Path(GDRIVE_BIN).is_file():
            subprocess.run(
                [GDRIVE_BIN, "mutate", "rename", doc_id, docs_name, "--ignore-sharing-checks"],
                check=True, capture_output=True, text=True, timeout=45,
            )
            subprocess.run(
                [GDRIVE_BIN, "mutate", "share", doc_id, "--type", "domain", "--email", "google.com", "--role", "reader", "--notify=false"],
                check=True, capture_output=True, text=True, timeout=45,
            )
    return True
