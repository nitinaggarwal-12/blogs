"""Universal Repo-Wide Cross-Surface Quality, Domain-Physics & Anti-Drift Gates (U-01 .. U-06).

Closes the 6 structural blindspots that previously allowed defects to survive across
secondary diagrams, auxiliary PPTX decks, Cloud Shell starters, Terraform blueprints,
K8s manifests, server.py path aliases, and generator scripts:

  - Gate U-01: Real `terraform validate` + zero orphaned security/network resources +
               Regional Endpoint (`*.rep.googleapis.com`) DNS/PSC completeness across ALL TF dirs.
  - Gate U-02: `gcloud` CLI flag/parent schema validity, K8s multi-replica `ReadOnlyMany` &
               `.svc.cluster.local` Service DNS parity, and 100% `server.py` alias existence.
  - Gate U-03: GCP Domain Physics & Capability Matrix (`AMD SEV-SNP` CPU vs `Intel TDX + H100`
               Confidential GPU, `4x L4` vs `2x L4` BF16 27B VRAM, `cryptoKeyVersion` disablement
               vs IAM `cryptoKeyDecrypter`, `<=30s` KMS polling for `<60s` halt SLA, regional KMS).
  - Gate U-04: All 60+ `.drawio` & `.svg` diagrams (root + `compendium/drawio/`) checked for
               compact `<diagram><mxGraphModel>` headers, zero `viewBox` text overflows, and
               zero mid-word 115-char truncations.
  - Gate U-05: All 28 `slides/*.pptx` decks (unique `cNvPr` IDs, `0` `<a:tr h="0">`, `0` retired
               product names) + all 5 `examples/blog-01..05` starters (`0` `x-cloud-trace-context`
               auth bypasses).
  - Gate U-06: Generator-to-Artifact Anti-Drift Gate across `scripts/*.ts` & `scripts/*.mjs` so
               rerunning deck/diagram builders never resurrects retired terms or physics bugs.
"""
from __future__ import annotations

import ast
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
TERRAFORM_BIN = Path("/usr/local/google/home/nitinagga/bin/terraform")


def _find_cached_tf_plugin_dir() -> Path | None:
    """Locate an already-initialized local `.terraform/providers` tree for offline `terraform init`."""
    candidates = [
        ROOT_DIR / "examples/blog-01-5hop-baseline/terraform/.terraform/providers",
        ROOT_DIR / "workstream-3-pattern-b-siloed/3.6-terraform-silo-blueprint/.terraform/providers",
    ]
    for c in candidates:
        if c.is_dir():
            return c
    for p in ROOT_DIR.rglob("providers"):
        if p.parent.name == ".terraform" and p.is_dir():
            return p
    return None


class TestUniversalCrossSurfaceGates(unittest.TestCase):
    """Enforces repo-wide structural, compiler, domain-physics, and visual invariants across WS1..WS5."""

    # -------------------------------------------------------------------------
    # GATE U-01: Real `terraform validate` + Zero Orphan Resources + REP PSC/DNS
    # -------------------------------------------------------------------------
    def test_gate_u01_terraform_validate_and_zero_orphan_resources(self) -> None:
        tf_dirs = sorted(
            p.parent
            for p in ROOT_DIR.rglob("main.tf")
            if ".terraform" not in p.parts and "node_modules" not in p.parts
        )
        self.assertGreaterEqual(len(tf_dirs), 8, f"Expected >= 8 Terraform dirs, found {len(tf_dirs)}")

        tracked_resource_types = {
            "google_compute_address",
            "google_kms_crypto_key",
            "google_service_account",
            "google_vpc_access_connector",
            "google_compute_network",
        }
        plugin_dir = _find_cached_tf_plugin_dir()

        for tdir in tf_dirs:
            rel_dir = tdir.relative_to(ROOT_DIR)
            combined_tf = "\n".join(
                f.read_text(encoding="utf-8") for f in sorted(tdir.glob("*.tf"))
            )

            # 1A. Orphaned security/network resource check
            for rtype, rname in re.findall(r'resource\s+"([a-z0-9_]+)"\s+"([a-z0-9_]+)"', combined_tf):
                if rtype in tracked_resource_types:
                    ref_token = f"{rtype}.{rname}"
                    self.assertIn(
                        ref_token,
                        combined_tf,
                        f"[Gate U-01] Orphaned Terraform resource `{ref_token}` has 0 references in {rel_dir}",
                    )

            # 1B. Restricted VIP (`199.36.153.4/30`) + Regional Endpoint (`*.rep.googleapis.com`) TLS/PSC physics
            if "199.36.153.4" in combined_tf and ".rep.googleapis.com" in combined_tf:
                self.assertIn(
                    "google_network_connectivity_regional_endpoint",
                    combined_tf,
                    f"[Gate U-01] {rel_dir} routes to *.rep.googleapis.com alongside restricted VIP without google_network_connectivity_regional_endpoint",
                )
                self.assertIn(
                    'purpose      = "GCE_ENDPOINT"',
                    combined_tf.replace('purpose = "GCE_ENDPOINT"', 'purpose      = "GCE_ENDPOINT"'),
                    f"[Gate U-01] {rel_dir} regional PSC IP reservation missing purpose = \"GCE_ENDPOINT\"",
                )

            # 1C. Real `terraform validate -json` execution (offline using local provider cache)
            if TERRAFORM_BIN.is_file() and ((tdir / ".terraform").is_dir() or plugin_dir is not None):
                if (tdir / ".terraform").is_dir():
                    proc = subprocess.run(
                        [str(TERRAFORM_BIN), f"-chdir={tdir}", "validate", "-json"],
                        capture_output=True,
                        text=True,
                        timeout=45,
                    )
                else:
                    with tempfile.TemporaryDirectory() as tmp:
                        tmp_tf = Path(tmp) / "tf"
                        shutil.copytree(tdir, tmp_tf)
                        init_proc = subprocess.run(
                            [
                                str(TERRAFORM_BIN),
                                f"-chdir={tmp_tf}",
                                "init",
                                "-backend=false",
                                f"-plugin-dir={plugin_dir}",
                            ],
                            capture_output=True,
                            text=True,
                            timeout=45,
                        )
                        self.assertEqual(
                            init_proc.returncode,
                            0,
                            f"[Gate U-01] terraform init failed for {rel_dir}: {init_proc.stderr}",
                        )
                        proc = subprocess.run(
                            [str(TERRAFORM_BIN), f"-chdir={tmp_tf}", "validate", "-json"],
                            capture_output=True,
                            text=True,
                            timeout=45,
                        )
                verdict = json.loads(proc.stdout or "{}")
                self.assertTrue(
                    verdict.get("valid") is True and verdict.get("error_count", 1) == 0,
                    f"[Gate U-01] terraform validate failed in {rel_dir}: {proc.stdout} {proc.stderr}",
                )

    # -------------------------------------------------------------------------
    # GATE U-02: CLI Flag Schemas, K8s Multi-Replica/DNS Parity & Server Aliases
    # -------------------------------------------------------------------------
    def test_gate_u02_cli_flags_k8s_manifests_and_server_path_integrity(self) -> None:
        # 2A. gcloud flag / parent schema checks across all Markdown & shell scripts
        md_and_sh = sorted(
            set(
                list(ROOT_DIR.glob("blogs/*.md"))
                + list(ROOT_DIR.glob("docs/**/*.md"))
                + list(ROOT_DIR.glob("workstream-*/**/*.md"))
                + list(ROOT_DIR.glob("examples/**/*.md"))
                + list(ROOT_DIR.glob("examples/**/*.sh"))
            )
        )
        for fp in md_and_sh:
            txt = fp.read_text(encoding="utf-8")
            rel = fp.relative_to(ROOT_DIR)
            for m in re.finditer(
                r"gcloud\s+[a-z0-9\-]+(?:\s+[a-z0-9\-]+)*(?:\s*\\\n[^\n]*|\s+--[a-z0-9\-]+=[^\s\\]+)*",
                txt,
            ):
                cmd = m.group(0)
                if "principal-access-boundary-policies" in cmd:
                    self.assertNotIn(
                        "--file=",
                        cmd,
                        f"[Gate U-02] Invalid `--file=` flag on PAB policy command in {rel} (use `--details-rules=`)",
                    )
                if "policy-bindings" in cmd and "principalSet://cloudresourcemanager.googleapis.com/projects/" in cmd:
                    self.assertNotIn(
                        "--organization=",
                        cmd,
                        f"[Gate U-02] Project principalSet bound with `--organization=` instead of `--project=` in {rel}",
                    )

        # Customer-facing series blogs ws1..ws5 must have zero literal `$` (neither pricing nor `${VAR}`)
        for ws_blog in sorted((ROOT_DIR / "blogs").glob("ws*.md")):
            self.assertNotIn(
                "$",
                ws_blog.read_text(encoding="utf-8"),
                f"[Gate U-02] Literal `$` found in customer series blog {ws_blog.name}",
            )

        # 2B. K8s multi-replica PVC accessMode & Service DNS FQDN parity
        declared_services: set[tuple[str, str]] = set()
        yaml_files = sorted(
            list(ROOT_DIR.glob("workstream-*/**/*.yaml")) + list(ROOT_DIR.glob("examples/**/*.yaml"))
        )
        for yf in yaml_files:
            yt = yf.read_text(encoding="utf-8")
            pvc_modes: dict[str, str] = {}
            for doc in yt.split("---"):
                if "kind: PersistentVolumeClaim" in doc:
                    nm = re.search(r"name:\s*([a-z0-9\-]+)", doc)
                    if nm:
                        pvc_modes[nm.group(1)] = "ReadWriteOnce" if "ReadWriteOnce" in doc else "ReadOnlyMany"
                if "kind: Service" in doc:
                    nm = re.search(r"metadata:.*?name:\s*([a-z0-9\-]+)", doc, re.S)
                    nsm = re.search(r"namespace:\s*([a-z0-9\-]+)", doc)
                    if nm:
                        declared_services.add((nm.group(1), nsm.group(1) if nsm else "default"))
            for doc in yt.split("---"):
                if "kind: Deployment" in doc:
                    rm = re.search(r"replicas:\s*(\d+)", doc)
                    cm = re.search(r"claimName:\s*([a-z0-9\-]+)", doc)
                    if rm and int(rm.group(1)) > 1 and cm:
                        claim = cm.group(1)
                        self.assertNotEqual(
                            pvc_modes.get(claim),
                            "ReadWriteOnce",
                            f"[Gate U-02] Multi-replica Deployment in {yf.relative_to(ROOT_DIR)} mounts ReadWriteOnce PVC {claim}",
                        )

        for pyf in sorted(
            list(ROOT_DIR.glob("workstream-*/**/*.py")) + list(ROOT_DIR.glob("examples/**/*.py"))
        ):
            pt = pyf.read_text(encoding="utf-8")
            for svc, ns in re.findall(r"([a-z0-9\-]+)\.([a-z0-9\-]+)\.svc\.cluster\.local", pt):
                self.assertIn(
                    (svc, ns),
                    declared_services,
                    f"[Gate U-02] Python FQDN `{svc}.{ns}.svc.cluster.local` in {pyf.relative_to(ROOT_DIR)} has no matching K8s Service in YAML",
                )

        # 2C. server.py static path & directory artifact alias existence
        srv_tree = ast.parse((ROOT_DIR / "server.py").read_text(encoding="utf-8"))
        checked_aliases = 0
        for node in ast.walk(srv_tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id in {"DOC_SHORT_ALIASES", "DIR_ARTIFACT_ALIASES"}:
                        if isinstance(node.value, ast.Dict):
                            for val in node.value.values:
                                if isinstance(val, ast.Constant) and isinstance(val.value, str):
                                    checked_aliases += 1
                                    self.assertTrue(
                                        (ROOT_DIR / val.value).exists(),
                                        f"[Gate U-02] server.py {target.id} references missing file: {val.value}",
                                    )
        self.assertGreaterEqual(checked_aliases, 15)

    # -------------------------------------------------------------------------
    # GATE U-03: GCP Domain Physics & Capability Matrix Across All Text & Decks
    # -------------------------------------------------------------------------
    def test_gate_u03_gcp_domain_physics_and_capability_matrix(self) -> None:
        forbidden_physics_patterns: list[tuple[str, re.Pattern[str]]] = [
            (
                "Retired 'Vertex AI Agent Engine' product name",
                re.compile(r"Vertex AI Agent Engine", re.I),
            ),
            (
                "Misnamed 'Vertex AI Model Armor' (use Google Cloud Model Armor / Model Armor)",
                re.compile(r"Vertex AI Model Armor", re.I),
            ),
            (
                "Hallucinated 'Sovereign Agent Engine' product name",
                re.compile(r"Sovereign Agent Engine", re.I),
            ),
            (
                "CPU-only AMD SEV-SNP attributed directly to Gemma 3 GPU weights without Intel TDX/H100",
                re.compile(
                    r"SEV-SNP\s*\(Gemma\s*3|SEV-SNP[`\s]+\*{0,2}Gemma\s*3|SEV-SNP\s+encrypted\s+RAM\s*•\s*Gemma\s*3|AMD\s+EPYC\s+SEV-SNP\s+encrypts\s+model\s+weights|AMD\s+SEV-SNP\s+Confidential\s+VMs\s+running\s+Gemma",
                    re.I,
                ),
            ),
            (
                "2x L4 (g2-standard-24 = 48GB VRAM) paired with unquantized BF16 27B (~54GB)",
                re.compile(r"g2-standard-24[^.\n]{0,120}(?:bfloat16|bf16)", re.I),
            ),
            (
                "IAM cryptoKeyDecrypter revocation confused with Cloud KMS cryptoKeyVersion disablement",
                re.compile(r"cryptoKeyDecrypter\s+across\s+silo|Revoke\s+Key\s+Binding\s*→\s*Emit\s+KMS", re.I),
            ),
            (
                "60s KMS polling interval violating <60s worst-case halt SLA",
                re.compile(r"every\s+60\s*s\b|60s\s+KMS\s+probe|5\.\s*Continuous\s+(?:&lt;|<)?60s\s+Cloud\s+KMS\s+key", re.I),
            ),
            (
                "Single-region sovereign CMEK key placed in multi-region locations/global",
                re.compile(r"locations/global/keyRings", re.I),
            ),
            (
                "Hallucinated / retired frontier model identifier",
                re.compile(r"gemini-2\.5-pro-exp|gemini-1\.5-(?:pro|flash)|text-bison|chat-bison", re.I),
            ),
        ]

        text_targets = sorted(
            set(
                list(ROOT_DIR.glob("blogs/*.md"))
                + list(ROOT_DIR.glob("docs/**/*.md"))
                + list(ROOT_DIR.glob("workstream-*/**/*.md"))
                + list(ROOT_DIR.glob("workstream-*/**/*.py"))
                + list(ROOT_DIR.glob("workstream-*/**/*.tf"))
                + list(ROOT_DIR.glob("diagrams/**/*.drawio"))
                + list(ROOT_DIR.glob("diagrams/**/*.svg"))
                + [ROOT_DIR / "diagrams/diagram_e2e_flows.json"]
                + list(ROOT_DIR.glob("examples/**/*.md"))
                + list(ROOT_DIR.glob("examples/**/*.py"))
                + list(ROOT_DIR.glob("examples/**/*.tf"))
            )
        )
        for fp in text_targets:
            if not fp.is_file():
                continue
            txt = fp.read_text(encoding="utf-8")
            rel = fp.relative_to(ROOT_DIR)
            for desc, rgx in forbidden_physics_patterns:
                m = rgx.search(txt)
                self.assertIsNone(
                    m,
                    f"[Gate U-03] Domain physics / naming violation ({desc}) in {rel}: `{m.group(0) if m else ''}`",
                )

        # Also enforce across ALL 28 PPTX slide decks
        pptx_files = sorted((ROOT_DIR / "slides").glob("*.pptx"))
        self.assertGreaterEqual(len(pptx_files), 28)
        for pptx in pptx_files:
            with zipfile.ZipFile(pptx, "r") as zf:
                for sn in sorted(zf.namelist()):
                    if sn.startswith("ppt/slides/slide") and sn.endswith(".xml"):
                        xml = zf.read(sn).decode("utf-8")
                        slide_text = " ".join(re.findall(r"<a:t>([^<]*)</a:t>", xml))
                        for desc, rgx in forbidden_physics_patterns:
                            m = rgx.search(slide_text)
                            self.assertIsNone(
                                m,
                                f"[Gate U-03] Domain physics / naming violation ({desc}) in {pptx.name} ({sn}): `{m.group(0) if m else ''}`",
                            )

    # -------------------------------------------------------------------------
    # GATE U-04: All 60+ Draw.io & SVG Diagrams (Compact XML + Zero Overflow)
    # -------------------------------------------------------------------------
    def test_gate_u04_all_diagrams_xml_and_svg_bounding_box_gate(self) -> None:
        drawio_files = sorted(
            list((ROOT_DIR / "diagrams").glob("*.drawio"))
            + list((ROOT_DIR / "diagrams/compendium/drawio").glob("*.drawio"))
        )
        self.assertGreaterEqual(len(drawio_files), 60)
        for df in drawio_files:
            dt = df.read_text(encoding="utf-8")
            self.assertRegex(
                dt,
                r"<diagram\b[^>]*><mxGraphModel\b",
                f"[Gate U-04] Whitespace between <diagram> and <mxGraphModel> crashes Draw.io GraphViewer in {df.relative_to(ROOT_DIR)}",
            )
            self.assertNotRegex(
                dt,
                r"Slide\s+\d+\s+of\s+54|Compendium\s+S\d+/54|54\s+Compendium",
                f"[Gate U-04] Stale '54-slide Compendium' watermark found in {df.relative_to(ROOT_DIR)}",
            )

        svg_files = sorted(
            list((ROOT_DIR / "diagrams").glob("*.svg"))
            + list((ROOT_DIR / "diagrams/compendium/drawio").glob("*.svg"))
        )
        self.assertGreaterEqual(len(svg_files), 60)
        for sf in svg_files:
            st = sf.read_text(encoding="utf-8")
            rel = sf.relative_to(ROOT_DIR)
            self.assertNotRegex(
                st,
                r"Slide\s+\d+\s+of\s+54|Compendium\s+S\d+/54|54[\s-]+(?:Slide|Compendium)|Argolis|/diagrams/compendium/static/",
                f"[Gate U-04] Stale '54-slide / Argolis' watermark or legacy static-PNG wrapper found in {rel}",
            )
            vw_m = re.search(r'viewBox="0 0 ([0-9.]+) ([0-9.]+)"', st)
            if not vw_m:
                continue
            vw = float(vw_m.group(1))
            for tm in re.finditer(r"<text\b([^>]*)>(.*?)</text>", st, re.S):
                attrs, inner = tm.group(1), tm.group(2)
                if "textLength=" in attrs:
                    continue
                xm = re.search(r'\bx="([0-9.]+)"', attrs)
                fsm = re.search(r'font-size="([0-9.]+)"', attrs)
                tam = re.search(r'text-anchor="([^"]+)"', attrs)
                if not xm:
                    continue
                x = float(xm.group(1))
                default_fs = float(fsm.group(1)) if fsm else 11.0
                ta = tam.group(1) if tam else "start"
                if "<tspan" in inner:
                    span_pairs = re.findall(r"<tspan\b([^>]*)>(.*?)</tspan>", inner, re.S)
                else:
                    span_pairs = [("", inner)]
                for sp_attrs, ln in span_pairs:
                    sp_fsm = re.search(r'font-size="([0-9.]+)"', sp_attrs)
                    fs = float(sp_fsm.group(1)) if sp_fsm else default_fs
                    plain = (
                        re.sub(r"<[^>]+>", "", ln)
                        .replace("&amp;", "&")
                        .replace("&lt;", "<")
                        .replace("&gt;", ">")
                        .replace("&quot;", '"')
                        .replace("&#x27;", "'")
                        .strip()
                    )
                    # Check legacy 115-char mid-word truncation (`...around t`)
                    self.assertFalse(
                        len(plain) >= 110 and bool(re.search(r"\.\.\.[A-Za-z0-9(/\-]{1,15}$", plain)),
                        f"[Gate U-04] Mid-word 115-char truncation in {rel}: `{plain[-40:]}`",
                    )
                    est_w = len(plain) * fs * 0.54
                    right = x + (est_w / 2 if ta == "middle" else (0 if ta == "end" else est_w))
                    self.assertLessEqual(
                        right,
                        vw + 8.0,
                        f"[Gate U-04] SVG text overflows viewBox width ({int(right)} > {int(vw)}) in {rel}: `{plain[:70]}`",
                    )

    # -------------------------------------------------------------------------
    # GATE U-05: All 28 PPTX Structural Hygiene + All 5 Cloud Shell Starters
    # -------------------------------------------------------------------------
    def test_gate_u05_all_28_pptx_decks_and_all_5_cloud_shell_starters(self) -> None:
        pptx_files = sorted((ROOT_DIR / "slides").glob("*.pptx"))
        self.assertGreaterEqual(len(pptx_files), 28)
        for pptx in pptx_files:
            with zipfile.ZipFile(pptx, "r") as zf:
                for sn in sorted(zf.namelist()):
                    if sn.startswith("ppt/slides/slide") and sn.endswith(".xml"):
                        xml = zf.read(sn).decode("utf-8")
                        self.assertNotIn(
                            '<a:tr h="0">',
                            xml,
                            f"[Gate U-05] Collapsed `<a:tr h=\"0\">` table row in {pptx.name} ({sn})",
                        )
                        ids = re.findall(r'<p:cNvPr\b[^>]*\bid="(\d+)"', xml)
                        self.assertEqual(
                            len(ids),
                            len(set(ids)),
                            f"[Gate U-05] Duplicate `<p:cNvPr id>` in {pptx.name} ({sn})",
                        )

        # All 5 Cloud Shell runnable starters must enforce strict Bearer auth with 0 trace-header bypasses
        starters = sorted((ROOT_DIR / "examples").glob("blog-*/app/main.py"))
        self.assertEqual(len(starters), 5)
        for mp in starters:
            src = mp.read_text(encoding="utf-8")
            rel = mp.relative_to(ROOT_DIR)
            self.assertNotIn(
                "x-cloud-trace-context",
                src,
                f"[Gate U-05] Spoofable `x-cloud-trace-context` auth bypass found in {rel}",
            )
            self.assertIn(
                "len(auth) > 16",
                src,
                f"[Gate U-05] Missing strict Bearer token length guard in {rel}",
            )

    # -------------------------------------------------------------------------
    # GATE U-06: Generator-to-Artifact Anti-Drift Gate (`scripts/*.ts`, `*.mjs`)
    # -------------------------------------------------------------------------
    def test_gate_u06_generator_source_anti_drift_gate(self) -> None:
        retired_generator_tokens = (
            "Vertex AI Agent Engine",
            "Vertex AI Model Armor",
            "Sovereign Agent Engine",
            "SEV-SNP (Gemma 3 27B)",
            "SEV-SNP Gemma 3 + HSM",
            "AMD EPYC SEV-SNP encrypts model weights",
            "AMD SEV-SNP Confidential VMs",
            "every 60s",
            "60s KMS probe",
        )
        gen_scripts = sorted(
            list((ROOT_DIR / "scripts").glob("*.ts")) + list((ROOT_DIR / "scripts").glob("*.mjs"))
        )
        # Exclude SHA-256 continuity-ledger locked scripts from mutation checks (read-only audit still runs)
        self.assertGreaterEqual(len(gen_scripts), 25)
        for gs in gen_scripts:
            src = gs.read_text(encoding="utf-8")
            rel = gs.relative_to(ROOT_DIR)
            for bad in retired_generator_tokens:
                self.assertNotIn(
                    bad,
                    src,
                    f"[Gate U-06] Generator script {rel} still contains retired/drifted string `{bad}`",
                )

    # -------------------------------------------------------------------------
    # GATE U-07: 27-File Codebase Bundle SHA-256 & Diagram Terminology Parity
    # -------------------------------------------------------------------------
    def test_gate_u07_codebase_bundle_sha256_and_diagram_terminology_parity(self) -> None:
        import hashlib

        bundle_path = ROOT_DIR / "docs/gcp_pattern_codebase_and_execution_bundle.json"
        bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
        files = bundle.get("codebaseFiles", [])
        self.assertEqual(len(files), 27)
        for entry in files:
            rel = entry["path"]
            fp = ROOT_DIR / rel
            self.assertTrue(fp.is_file(), f"[Gate U-07] Missing codebase bundle file: {rel}")
            actual_sha = hashlib.sha256(fp.read_bytes()).hexdigest()
            self.assertEqual(
                actual_sha,
                entry.get("sha256"),
                f"[Gate U-07] Stale SHA-256 in docs/gcp_pattern_codebase_and_execution_bundle.json for {rel}",
            )

        for df in sorted(
            list((ROOT_DIR / "diagrams").glob("*.drawio"))
            + list((ROOT_DIR / "diagrams").glob("*.svg"))
            + list((ROOT_DIR / "diagrams/compendium/drawio").glob("*.drawio"))
            + list((ROOT_DIR / "diagrams/compendium/drawio").glob("*.svg"))
        ):
            txt = df.read_text(encoding="utf-8")
            rel = df.relative_to(ROOT_DIR)
            self.assertIsNone(
                re.search(r"\bCOGS\b", txt),
                f"[Gate U-07] Legacy 'COGS' term (use 'Overhead') in {rel}",
            )
            self.assertIsNone(
                re.search(r"Vertex\s+(?:AI\s+)?ADK\s+[Rr]untime", txt),
                f"[Gate U-07] Legacy 'Vertex (AI) ADK Runtime' term in {rel}",
            )

        # Every blog reader page & Slides/Specs menu must expose direct 1-click Google Slides & Google Doc links,
        # keep the blog title/Figure 1 above `#blog-meet-recording-slot`, prune `#hub-gslides-menu` <= 15 items,
        # default Diagrams Atlas to pure `ARCH_DIAGRAM` + `svg`, and ban retired `Agent Engine` on Overview.
        idx_txt = (ROOT_DIR / "index.html").read_text(encoding="utf-8")
        tab_pat_txt = (ROOT_DIR / "templates/tab_patterns.html").read_text(encoding="utf-8")
        tab_ov_txt = (ROOT_DIR / "templates/tab_overview.html").read_text(encoding="utf-8")
        atlas_js_txt = (ROOT_DIR / "js/diagrams_atlas.js").read_text(encoding="utf-8")
        self.assertIn('data-testid="blog-top-slides-link"', idx_txt)
        self.assertIn('data-testid="blog-top-gdoc-link"', idx_txt)
        self.assertIn(
            "v.startsWith('VIEW:')",
            idx_txt,
            "[Gate U-07] handleOverviewConsolidatedSelect must handle VIEW:* options from tab_overview.html",
        )
        self.assertIn(
            "wrappedSections[0] + summaryCardHtml + meetRecordingSlotHtml",
            idx_txt,
            "[Gate U-07] Blog reader must render wrappedSections[0] (Title + Figure 1) BEFORE meetRecordingSlotHtml",
        )
        self.assertIn('id="hub-visual-deck-link"', tab_pat_txt)
        menu_items = re.findall(r'class="pc-dropdown-item"', tab_pat_txt)
        self.assertLessEqual(
            len(menu_items),
            15,
            f"[Gate U-07] #hub-gslides-menu has {len(menu_items)} items (must stay <= 15 per Rule 25)",
        )
        self.assertNotIn("Agent Engine", tab_ov_txt)
        self.assertNotIn("Agent Engine", idx_txt)
        self.assertNotIn("Agent Engine", (ROOT_DIR / "js/data.js").read_text(encoding="utf-8"))
        self.assertNotIn(
            "Agent Engine",
            (ROOT_DIR / "docs/END-TO-END-WORKSTREAM-AND-DIAGRAM-GUIDE.md").read_text(encoding="utf-8"),
        )
        self.assertNotIn(
            "Agent Engine",
            (ROOT_DIR / "docs/EXECUTIVE-BLOG-SUMMARIES-AND-CONTENT-DIRECTORY.md").read_text(encoding="utf-8"),
        )
        self.assertIn("let atlasScopeFilter = 'ARCH_DIAGRAM';", atlas_js_txt)
        self.assertIn("let atlasGlobalViewMode = 'svg';", atlas_js_txt)

        # All 28 .pptx slide entries and all 7 multi-tab Google Docs (Tab 1 + Tab 2 + Tab 3) must match SHA-256
        cvm = json.loads((ROOT_DIR / "slides/cloud_viewer_manifest.json").read_text(encoding="utf-8"))
        for skey, s_ent in cvm.get("slides", {}).items():
            sp = ROOT_DIR / s_ent["pptxPath"]
            self.assertTrue(sp.is_file(), f"[Gate U-07] Missing slide PPTX {s_ent['pptxPath']} for {skey}")
            self.assertEqual(
                hashlib.sha256(sp.read_bytes()).hexdigest(),
                s_ent.get("sha256"),
                f"[Gate U-07] Unsynced PPTX SHA-256 for {skey} ({s_ent['pptxPath']})",
            )
        for dkey, d_ent in cvm.get("docs", {}).items():
            for path_field, sha_field in (("mdPath", "sha256"), ("tab2Path", "tab2Sha256"), ("tab3Path", "tab3Sha256")):
                rel_p = d_ent.get(path_field) or ""
                if rel_p:
                    fp = ROOT_DIR / rel_p
                    self.assertTrue(fp.is_file(), f"[Gate U-07] Missing {path_field} {rel_p} for doc {dkey}")
                    self.assertEqual(
                        hashlib.sha256(fp.read_bytes()).hexdigest(),
                        d_ent.get(sha_field),
                        f"[Gate U-07] Unsynced {sha_field} for Google Doc {dkey} ({rel_p})",
                    )


if __name__ == "__main__":
    unittest.main()
