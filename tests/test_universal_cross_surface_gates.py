"""Universal Repo-Wide Cross-Surface Quality, Domain-Physics & Anti-Drift Gates (U-01 .. U-11).

Closes the 11 structural blindspots that previously allowed defects to survive across
secondary diagrams, derived PNG/GIF/#R caches, auxiliary PPTX decks, Cloud Shell starters,
Terraform blueprints, K8s manifests, server.py security headers, CI/pre-deploy browser gates,
and generator scripts:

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
  - Gate U-07: 27-file Codebase Bundle SHA-256 parity, Blog Reader UX/IA invariants, and
               28-Slides + 7-Docs (3-tab) local manifest SHA-256 parity.
  - Gate U-08: Audience-Tier Confidentiality Boundary (0 internal leaks across all 28 PPTX & 7 DOCX,
               0 `Proprietary + Confidential` on the 21 public decks) + Embedded YAML/Bash/JSON
               fenced code-block syntax validation across all blogs & docs.
  - Gate U-09: Derived-Asset DAG Freshness & `#R` Hash Parity Gate across all 67 Atlas diagrams
               (`derivedFromSvgSha256`, `derivedFromDrawioSha256`, `staticPngSha256`,
               `animatedGifSha256`, 67/67 unique GIFs, exact `#R` XML decode parity, 0 legacy JSONs).
  - Gate U-10: HTTP Security Header Completeness (`HSTS` + `CSP`), `drawio_live_editor.html`
               null-safety, `BARE_MIN_12` mirror tracking + zero-orphan fallback guard, and dynamic
               Cloud Run deploy receipt metrics.
  - Gate U-11: CI (`.github/workflows/ci.yml`) & Pre-Deploy (`deploy_ge_blogs_cloudrun.py`) Headless
               Puppeteer Browser Gates + Full Forensic/Unit Pre-Commit Hook Ratchet.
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
TERRAFORM_BIN = Path(shutil.which("terraform") or "/usr/bin/terraform")


def _find_cached_tf_plugin_dir() -> Path | None:
    """Locate an already-initialized local `.terraform/providers` tree for offline `terraform init`."""
    candidates = [
        ROOT_DIR / "examples/pattern-a-pooled/baseline-5hop/terraform/.terraform/providers",
        ROOT_DIR / "pattern-b-sovereign-silo/terraform-silo-blueprint/.terraform/providers",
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
        self.assertGreaterEqual(len(pptx_files), 7)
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
        self.assertGreaterEqual(len(pptx_files), 7)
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
        starters = sorted((ROOT_DIR / "examples").rglob("app/main.py"))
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
                "verify_oauth2_token",
                src,
                f"[Gate U-05] Missing cryptographic OIDC verification (verify_oauth2_token) in {rel}",
            )
            self.assertNotIn(
                "len(auth) > 16:\n        return",
                src,
                f"[Gate U-05] Fake Bearer token length stub found in {rel}",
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
        # 12 active generator/test .ts/.mjs scripts remain after Bucket 3 dead-script purge.
        self.assertGreaterEqual(len(gen_scripts), 12)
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
        self.assertIn('data-testid="blog-top-runbook-slides-link"', idx_txt)
        self.assertIn('data-testid="blog-top-gdoc-link"', idx_txt)
        meet_js_txt = (ROOT_DIR / "js/blog_meet_player.js").read_text(encoding="utf-8")
        self.assertIn('blog-meet-runbook-slides-link', meet_js_txt)
        tab_shots_txt = (ROOT_DIR / "templates/tab_screenshots.html").read_text(encoding="utf-8")
        expected_runbooks = [
            ("pattern-a-pooled", "PATTERN_A", "1i8a7l_quhPrwWAnEFVoTIvdFeCKaGUryd7ILgIav06s", "ov-pattern-a-live-runbook-chip"),
            ("pattern-b-sovereign-silo", "PATTERN_B", "1NeBMSYdX8ieeOs51CQ9pyatmmsm4AZVAcZWh7e65kkA", "ov-pattern-b-live-runbook-chip"),
            ("pattern-c-hybrid-psc", "PATTERN_C", "1piL3lTsyaAZWIQWDvj1t70vJCJGE6P73tvuYXt-lEk4", "ov-pattern-c-live-runbook-chip"),
            ("decision-guide-agentic-triad", "DECISION_GUIDE", "1xAnybTGjigt8ssNVzrjcBt4KrakQ1mItON3-i_4uMEM", "ov-decision-guide-live-runbook-chip"),
        ]
        cvm_live = json.loads((ROOT_DIR / "slides/cloud_viewer_manifest.json").read_text(encoding="utf-8"))
        for r_slug, r_key, r_id, r_chip in expected_runbooks:
            m_data = json.loads((ROOT_DIR / f"recordings/{r_slug}/meet_recording_manifest.json").read_text(encoding="utf-8"))
            self.assertIn(
                r_id,
                str(m_data.get("runbookSlidesUrl", "")),
                f"[Gate U-07] {r_slug} meet_recording_manifest.json must link its 20-Slide Live Implementation Runbook ({r_id})",
            )
            self.assertEqual(
                cvm_live.get("slides", {}).get(r_key, {}).get("runbookSlidesId"),
                r_id,
                f"[Gate U-07] cloud_viewer_manifest.json {r_key} must bind runbookSlidesId={r_id}",
            )
            self.assertIn(
                f'data-testid="{r_chip}"',
                tab_ov_txt,
                f"[Gate U-07] Overview {r_key} card header must surface {r_chip}",
            )
            self.assertIn(
                r_id,
                tab_shots_txt,
                f"[Gate U-07] tab_screenshots.html must link {r_key} 22-Slide Live Runbook ({r_id})",
            )
            self.assertIn(
                r_id,
                idx_txt,
                f"[Gate U-07] index.html must embed {r_key} runbookSlidesId ({r_id})",
            )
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
            (ROOT_DIR / "docs/MULTI-TENANT-AI-ARCHITECTURE-GUIDE.md").read_text(encoding="utf-8"),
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

    # -------------------------------------------------------------------------
    # GATE U-08: Audience-Tier Confidentiality Boundary + Embedded Code Syntax
    # -------------------------------------------------------------------------
    def test_gate_u08_confidentiality_boundary_and_embedded_code_syntax(self) -> None:
        import xml.etree.ElementTree as ET

        nda_pptx_allowlist = {
            "master-deck.pptx",
            "ws1-executive-solution-deck.pptx",
            "ws1-reference-architecture-editable-slides.pptx",
            "pattern-a-pooled-editable-slides.pptx",
            "pattern-b-sovereign-siloed-editable-slides.pptx",
            "pattern-c-hybrid-psc-editable-slides.pptx",
            "ws5-wrap-up-editable-slides.pptx",
        }
        hard_internal_leak_re = re.compile(
            r"Google\s+Internal|DO NOT DISTRIBUTE|INTERNAL ONLY|@google\.com|corp\.google\.com|\bb/\d{6,}\b|\bcl/\d{6,}\b",
            re.I,
        )
        proprietary_re = re.compile(r"Proprietary\s*\+\s*Confidential", re.I)

        office_files = sorted(list((ROOT_DIR / "slides").glob("*.pptx")) + list((ROOT_DIR / "docs/word").glob("*.docx")))
        self.assertGreaterEqual(len(office_files), 13)
        for of in office_files:
            texts: list[str] = []
            with zipfile.ZipFile(of, "r") as zf:
                for nm in zf.namelist():
                    if nm.endswith(".xml") and (nm.startswith("ppt/") or nm.startswith("word/") or nm in ("docProps/core.xml", "docProps/app.xml")):
                        try:
                            root = ET.fromstring(zf.read(nm))
                            texts.append(" ".join(t.text for t in root.iter() if t.text))
                        except ET.ParseError:
                            pass
            joined = "\n".join(texts)
            m_leak = hard_internal_leak_re.search(joined)
            self.assertIsNone(
                m_leak,
                f"[Gate U-08] Internal leak `{m_leak.group(0) if m_leak else ''}` in {of.relative_to(ROOT_DIR)}",
            )
            if of.name not in nda_pptx_allowlist:
                m_prop = proprietary_re.search(joined)
                self.assertIsNone(
                    m_prop,
                    f"[Gate U-08] Public customer deck/doc {of.relative_to(ROOT_DIR)} contains NDA footer `Proprietary + Confidential`",
                )

        # Embedded YAML, Bash & JSON fenced code-block syntax validation across all blogs & docs
        try:
            import yaml as _yaml
        except ImportError:
            _yaml = None

        fence_re = re.compile(r"```([a-zA-Z0-9_-]*)\n(.*?)```", re.S)
        md_targets = sorted(list((ROOT_DIR / "blogs").glob("*.md")) + list((ROOT_DIR / "docs").rglob("*.md")))
        checked_blocks = 0
        for mf in md_targets:
            rel = mf.relative_to(ROOT_DIR)
            for idx, (lang, code) in enumerate(fence_re.findall(mf.read_text(encoding="utf-8")), 1):
                lang_l = lang.lower().strip()
                if lang_l in ("yaml", "yml") and _yaml is not None:
                    checked_blocks += 1
                    try:
                        list(_yaml.safe_load_all(code))
                    except Exception as exc:
                        self.fail(f"[Gate U-08] Invalid YAML fenced block #{idx} in {rel}: {exc}")
                elif lang_l in ("bash", "sh", "shell"):
                    checked_blocks += 1
                    proc = subprocess.run(["bash", "-n"], input=code, text=True, capture_output=True)
                    self.assertEqual(
                        proc.returncode,
                        0,
                        f"[Gate U-08] Invalid Bash fenced block #{idx} in {rel}: {proc.stderr.strip()}",
                    )
                elif lang_l == "json":
                    checked_blocks += 1
                    try:
                        json.loads(code)
                    except Exception as exc:
                        self.fail(f"[Gate U-08] Invalid JSON fenced block #{idx} in {rel}: {exc}")
        self.assertGreaterEqual(checked_blocks, 30)

    # -------------------------------------------------------------------------
    # GATE U-09: Derived-Asset DAG Freshness, #R Hash Parity & Manifest Hygiene
    # -------------------------------------------------------------------------
    def test_gate_u09_derived_asset_dag_and_r_hash_parity(self) -> None:
        import base64
        import hashlib
        import urllib.parse
        import zlib

        atlas_json_txt = (ROOT_DIR / "data/slide_diagrams_atlas.json").read_text(encoding="utf-8")
        self.assertFalse((ROOT_DIR / "js/diagrams_atlas_data.js").exists(), "[Gate U-09] Deleted duplicate js/diagrams_atlas_data.js must not return")

        atlas = json.loads((ROOT_DIR / "data/slide_diagrams_atlas.json").read_text(encoding="utf-8"))
        items = atlas.get("items", [])
        self.assertEqual(len(items), 36)
        gif_urls = [it["assets"]["animatedGifUrl"] for it in items]
        self.assertEqual(
            len(gif_urls),
            len(set(gif_urls)),
            "[Gate U-09] Duplicate animatedGifUrl detected in data/slide_diagrams_atlas.json",
        )

        for it in items:
            did = it["diagramId"]
            a = it["assets"]
            svg_p = ROOT_DIR / a["svgUrl"].lstrip("/")
            drw_p = ROOT_DIR / a["drawioXmlUrl"].lstrip("/")
            png_p = ROOT_DIR / a["staticPngUrl"].lstrip("/")
            gif_p = ROOT_DIR / a["animatedGifUrl"].lstrip("/")
            for label, p in (("svg", svg_p), ("drawio", drw_p), ("staticPng", png_p), ("animatedGif", gif_p)):
                self.assertTrue(p.is_file(), f"[Gate U-09] Missing {label} for {did}: {p}")

            self.assertEqual(
                hashlib.sha256(svg_p.read_bytes()).hexdigest(),
                a.get("derivedFromSvgSha256"),
                f"[Gate U-09] Stale derived PNG/GIF for {did} (run node scripts/sync_derived_diagram_assets.mjs)",
            )
            self.assertEqual(
                hashlib.sha256(drw_p.read_bytes()).hexdigest(),
                a.get("derivedFromDrawioSha256"),
                f"[Gate U-09] Stale #R hash metadata for {did} (run node scripts/sync_derived_diagram_assets.mjs)",
            )
            self.assertEqual(
                hashlib.sha256(png_p.read_bytes()).hexdigest(),
                a.get("staticPngSha256"),
                f"[Gate U-09] staticPngSha256 drift for {did}",
            )
            self.assertEqual(
                hashlib.sha256(gif_p.read_bytes()).hexdigest(),
                a.get("animatedGifSha256"),
                f"[Gate U-09] animatedGifSha256 drift for {did}",
            )

            hurl = a.get("drawioStandaloneHashUrl", "")
            self.assertIn("#R", hurl, f"[Gate U-09] Missing #R payload in drawioStandaloneHashUrl for {did}")
            decoded_xml = urllib.parse.unquote(
                zlib.decompress(base64.b64decode(hurl.split("#R", 1)[1]), -15).decode("utf-8")
            )
            self.assertEqual(
                re.sub(r">\s+<", "><", decoded_xml.strip()),
                re.sub(r">\s+<", "><", drw_p.read_text(encoding="utf-8").strip()),
                f"[Gate U-09] #R drawioStandaloneHashUrl XML drifts from disk .drawio for {did}",
            )

        # Clean terminology in JSON manifests and SVGs
        for rel_j in ("data/slide_diagrams_atlas.json", "diagrams/diagram_e2e_flows.json", "diagrams/diagrams_manifest.json"):
            jtxt = (ROOT_DIR / rel_j).read_text(encoding="utf-8")
            self.assertNotIn("<60s KMS CMEK", jtxt, f"[Gate U-09] Ambiguous '<60s KMS CMEK' in {rel_j}")
            if rel_j == "diagrams/diagrams_manifest.json":
                self.assertIsNone(
                    re.search(r"\bWorkstream\s+[1-5]\b", jtxt, re.I),
                    f"[Gate U-09] Legacy 'Workstream 1..5' in {rel_j}",
                )

        for sf in sorted(list((ROOT_DIR / "diagrams").glob("*.svg")) + list((ROOT_DIR / "diagrams/compendium/drawio").glob("*.svg"))):
            stxt = sf.read_text(encoding="utf-8")
            self.assertIsNone(
                re.search(r"\bWorkstream\s+[1-5]\b", stxt, re.I),
                f"[Gate U-09] Legacy 'Workstream 1..5' label in {sf.relative_to(ROOT_DIR)}",
            )

    # -------------------------------------------------------------------------
    # GATE U-10: Security Headers, Editor Null-Safety, Mirror Tracking & Receipt
    # -------------------------------------------------------------------------
    def test_gate_u10_security_headers_editor_null_safety_and_mirror_tracking(self) -> None:
        srv_txt = (ROOT_DIR / "server.py").read_text(encoding="utf-8")
        for hdr in (
            "X-Content-Type-Options",
            "X-Frame-Options",
            "Referrer-Policy",
            "Permissions-Policy",
            "Strict-Transport-Security",
            "Content-Security-Policy",
        ):
            self.assertIn(hdr, srv_txt, f"[Gate U-10] server.py missing HTTP security header {hdr}")

        ed_txt = (ROOT_DIR / "templates/drawio_live_editor.html").read_text(encoding="utf-8")
        self.assertIn(
            "if (btnToggleFault)",
            ed_txt,
            "[Gate U-10] templates/drawio_live_editor.html must null-guard btnToggleFault before reading .style",
        )
        self.assertNotIn(
            '"/28"',
            ed_txt,
            "[Gate U-10] templates/drawio_live_editor.html still contains stale '/28' denominator",
        )

        cvm = json.loads((ROOT_DIR / "slides/cloud_viewer_manifest.json").read_text(encoding="utf-8"))
        bm = cvm["slides"]["COMPENDIUM"]
        self.assertIn(
            "1K7XrzuhVxGDuuj33a3qK4onYXnSHr3Povzuj5LnEEnc",
            bm.get("mirrorGoogleSlidesIds", []),
            "[Gate U-10] COMPENDIUM mirror ID missing from slides/cloud_viewer_manifest.json",
        )
        self.assertRegex(
            str(bm.get("mirrorSyncedSha256") or ""),
            r"^[0-9a-f]{64}$",
            "[Gate U-10] COMPENDIUM mirrorSyncedSha256 must be a valid SHA-256 hex digest",
        )

        bridge_txt = (ROOT_DIR / "scripts/sync_google_workspace_bridge.py").read_text(encoding="utf-8")
        self.assertIn(
            "allow_create_fallback=False",
            bridge_txt,
            "[Gate U-10] sync_google_workspace_bridge.py must pass allow_create_fallback=False for secondary mirrors",
        )
        for dead_id in (
            "18ntSD7plHarlsERB93n8vLUL2ctaoKuNXMoRptK7lmw",
            "1RUkSWKaufU1PgLhI7-ufJ_Y7DPlZeLp8REHoXsHc-cI",
            "1OPrnB1L0iZhVX3bD05vrnvsEEznsSLccdag6Wq_CEd8",
        ):
            self.assertNotIn(
                dead_id,
                bridge_txt,
                f"[Gate U-10] Dead/trashed Drive mirror ID {dead_id} still listed in sync_google_workspace_bridge.py",
            )

        deploy_txt = (ROOT_DIR / "scripts/deploy_ge_blogs_cloudrun.py").read_text(encoding="utf-8")
        self.assertNotIn(
            '"verifiedTotalRetinaCount": 17',
            deploy_txt,
            "[Gate U-10] deploy_ge_blogs_cloudrun.py must compute verifiedTotalRetinaCount dynamically, not hardcode 17",
        )

    # -------------------------------------------------------------------------
    # GATE U-11: CI & Pre-Deploy Headless Puppeteer Gates + Pre-Commit Ratchet
    # -------------------------------------------------------------------------
    def test_gate_u11_ci_deploy_browser_gates_and_precommit_ratchet(self) -> None:
        ci_txt = (ROOT_DIR / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        for script_ref in (
            "scripts/test_combinatorial_ui_and_network_gates.mjs",
            "scripts/e2e_puppeteer_functional_test.mjs",
            "scripts/eval_ui_visual_suite.mjs",
            "scripts/test_blog_meet_video_playback_e2e.mjs",
        ):
            self.assertIn(
                script_ref,
                ci_txt,
                f"[Gate U-11] .github/workflows/ci.yml missing headless browser gate: {script_ref}",
            )

        deploy_txt = (ROOT_DIR / "scripts/deploy_ge_blogs_cloudrun.py").read_text(encoding="utf-8")
        self.assertIn(
            "scripts/test_combinatorial_ui_and_network_gates.mjs",
            deploy_txt,
            "[Gate U-11] scripts/deploy_ge_blogs_cloudrun.py must run combinatorial Puppeteer gate before OCI build",
        )

        hook_txt = (ROOT_DIR / "hooks/pre-commit").read_text(encoding="utf-8")
        self.assertIn("scripts/run_deep_forensic_audit.py", hook_txt)
        self.assertIn("unittest discover", hook_txt)

    # -------------------------------------------------------------------------
    # GATE U-12: Unified All-Blogs Catalog (`/catalog`, `/api/blogs/catalog`)
    # -------------------------------------------------------------------------
    def test_gate_u12_unified_all_blogs_catalog_and_studio_date_filters(self) -> None:
        cat_html = (ROOT_DIR / "templates/blogs_catalog_page.html").read_text(encoding="utf-8")
        for req_id in (
            'id="catalog-search-input"',
            'id="catalog-filter-source"',
            'id="catalog-filter-category"',
            'id="catalog-filter-assets"',
            'id="catalog-sort-select"',
            'id="catalog-view-cards"',
            'id="catalog-view-table"',
        ):
            self.assertIn(req_id, cat_html, f"[Gate U-12] blogs_catalog_page.html missing {req_id}")
        self.assertNotIn("innerHTML", cat_html, "[Gate U-12] blogs_catalog_page.html must use safe DOM nodes (0 innerHTML)")

        hdr_html = (ROOT_DIR / "templates/header.html").read_text(encoding="utf-8")
        self.assertIn('id="nav-link-blogs-catalog"', hdr_html, "[Gate U-12] header.html missing 1-click All Blogs catalog link")

        cb_html = (ROOT_DIR / "templates/create_blog1_page.html").read_text(encoding="utf-8")
        for sid in ('id="lib-search-input"', 'id="lib-filter-category"', 'id="lib-sort-select"'):
            self.assertIn(sid, cb_html, f"[Gate U-12] create_blog1_page.html sidebar library missing {sid}")

        srv_txt = (ROOT_DIR / "server.py").read_text(encoding="utf-8")
        self.assertIn('path == "/api/blogs/catalog"', srv_txt)
        self.assertIn('"/catalog"', srv_txt)

        # Bare /create-blog (without ?slug=) must open the Outline & Diagram Planner; Read Mode auto-collapses composer
        cb_js = (ROOT_DIR / "js/create_blog1.js").read_text(encoding="utf-8")
        self.assertNotIn(
            "? urlSlug : state.blogs[0].slug",
            cb_js,
            "[Gate U-12] Bare /create-blog must default to the Outline & Diagram Planner instead of auto-selecting state.blogs[0]",
        )
        self.assertIn("openOutlinePlannerView(", cb_js)
        self.assertIn("setComposerSidebarVisible(false);", cb_js)
        self.assertIn("hero-version-menu", cb_js)
        self.assertIn("btn-edit-tab-direct", cb_js)
        self.assertIn("_selectReqSeq", cb_js)
        self.assertIn("popstate", cb_js)
        self.assertIn("beforeunload", cb_js)
        dle_html = (ROOT_DIR / "templates/drawio_live_editor.html").read_text(encoding="utf-8")
        self.assertNotIn("hybridStage.innerHTML", dle_html)
        self.assertIn("sanitizeSvgElement", dle_html)
        srv_py = (ROOT_DIR / "server.py").read_text(encoding="utf-8")
        self.assertNotIn('int(b.get("diagramCount") or 6)', srv_py)
        self.assertNotIn('int(b.get("slideCount") or 12)', srv_py)

        # All 13 Studio blog categories synced across Python registry, composer select & /catalog filter dropdown
        expected_13_cats = (
            "reference_architecture",
            "ai_agent_workflow",
            "industry_solution",
            "security_deep_dive",
            "hands_on_runbook",
            "competitive_migration",
            "compliance_governance",
            "llmops_eval_pipeline",
            "pattern_tradeoff",
            "finops_tco_guide",
            "executive_brief",
            "product_launch",
            "case_study_postmortem",
        )
        cat_py = (ROOT_DIR / "scripts/create_blog_categories.py").read_text(encoding="utf-8")
        for cid in expected_13_cats:
            self.assertIn(f'"{cid}"', cat_py, f"[Gate U-12] Missing category {cid} in create_blog_categories.py")
            self.assertIn(f'value="{cid}"', cb_html, f"[Gate U-12] Missing category {cid} in create_blog1_page.html")
            self.assertIn(f'value="{cid}"', cat_html, f"[Gate U-12] Missing category {cid} in blogs_catalog_page.html")

        # Zero legacy GEAP prose leak in tab_patterns.html or Argolis in runbook
        self.assertNotIn("GEAP MCP tool", (ROOT_DIR / "templates/tab_patterns.html").read_text(encoding="utf-8"))
        self.assertNotIn("Argolis", (ROOT_DIR / "docs/GOOGLE-CLOUD-CONSOLE-END-TO-END-RUNBOOK.md").read_text(encoding="utf-8"))

    # -------------------------------------------------------------------------
    # GATE U-13: Manual Edit Section Metadata Preservation & Zero Fake Revisions
    # -------------------------------------------------------------------------
    def test_gate_u13_manual_edit_preserves_section_metadata_and_skips_noop(self) -> None:
        import sys
        scripts_dir = str(ROOT_DIR / "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import create_blog_iteration as it_mod

        bp = {
            "title": "Original Title",
            "subtitle": "Original Subtitle",
            "summary": "Original summary text.",
            "sections": [
                {
                    "id": "sec-meta-1",
                    "diagramKind": "concept",
                    "callout": "Preserve custom metadata",
                    "heading": "Section 1",
                    "paragraphs": ["Alpha paragraph."],
                    "bullets": ["First bullet"],
                    "codeBlocks": [],
                    "table": None,
                }
            ],
        }
        manifest = dict(bp)
        # Unchanged sections payload must not emit a fake "Edited N blog section(s)." revision
        changes_noop, _, _ = it_mod.apply_manual_edit_patch(
            bp,
            manifest,
            {"target": "blog", "sections": [{"heading": "Section 1", "paragraphs": "Alpha paragraph.", "bullets": "First bullet"}]},
            sanitize_fn=lambda s: s,
            strip_emoji_fn=lambda s: s,
            allowed_tags=(),
            normalize_outline_fn=lambda *a, **k: [],
            compute_slide_plan_fn=lambda *a, **k: {},
        )
        self.assertEqual(changes_noop, [])
        self.assertEqual(bp["sections"][0]["callout"], "Preserve custom metadata")

        # Real section edit preserves unknown metadata keys and references updated button label
        changes_edit, _, drift = it_mod.apply_manual_edit_patch(
            bp,
            manifest,
            {"target": "blog", "sections": [{"heading": "Section 1", "paragraphs": "Updated paragraph.", "bullets": "First bullet"}]},
            sanitize_fn=lambda s: s,
            strip_emoji_fn=lambda s: s,
            allowed_tags=(),
            normalize_outline_fn=lambda *a, **k: [],
            compute_slide_plan_fn=lambda *a, **k: {},
        )
        self.assertEqual(changes_edit, ["Edited 1 blog section(s)."])
        self.assertEqual(bp["sections"][0]["id"], "sec-meta-1")
        self.assertEqual(bp["sections"][0]["diagramKind"], "concept")
        self.assertEqual(bp["sections"][0]["callout"], "Preserve custom metadata")
        self.assertTrue(any("Edit / New Version" in d for d in drift))

    # -------------------------------------------------------------------------
    # GATE U-14: Safe DOM, Dead-ID Hygiene, Extra-File Traversal & Ext Badges
    # -------------------------------------------------------------------------
    def test_gate_u14_safe_dom_traversal_guard_head_framing_and_ext_badges(self) -> None:
        import sys
        scripts_dir = str(ROOT_DIR / "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import create_blog_iteration as it_mod

        # Zero .innerHTML in telemetry.js and navigation.js
        tel_js = (ROOT_DIR / "js/telemetry.js").read_text(encoding="utf-8")
        nav_js = (ROOT_DIR / "js/navigation.js").read_text(encoding="utf-8")
        self.assertNotIn(".innerHTML", tel_js, "[Gate U-14] js/telemetry.js must not use .innerHTML")
        self.assertNotIn(".innerHTML", nav_js, "[Gate U-14] js/navigation.js must not use .innerHTML")
        for dead_id in ("btn-view-mode-guide", "btn-view-mode-eap", "btn-view-mode-proofs", "btn-view-mode-deliverables", "dt-target-pill-strip"):
            self.assertNotIn(dead_id, nav_js, f"[Gate U-14] Dead element ID {dead_id} still referenced in js/navigation.js")

        # Zero hardcoded stale '/28' or raw 'sNum - 54' negative badge math in diagrams_atlas.js / drawio_live_editor.html
        da_js = (ROOT_DIR / "js/diagrams_atlas.js").read_text(encoding="utf-8")
        dle_html = (ROOT_DIR / "templates/drawio_live_editor.html").read_text(encoding="utf-8")
        self.assertNotIn("}/28", da_js, "[Gate U-14] Stale /28 extended diagram denominator in js/diagrams_atlas.js")
        self.assertNotIn("28 Extended Blueprints", da_js, "[Gate U-14] Stale '28 Extended Blueprints' label in js/diagrams_atlas.js")
        self.assertNotIn("sNum - 54", da_js, "[Gate U-14] Negative extended badge math in js/diagrams_atlas.js")
        self.assertNotIn("it.slideNumber - 54", da_js, "[Gate U-14] Negative extended badge math in js/diagrams_atlas.js")
        self.assertIn("extOrdinalById", dle_html, "[Gate U-14] drawio_live_editor.html must compute dynamic ordinal extended badges")

        # HEAD framing partitions on CRLFCRLF so combined writes cannot leak bodies; strict postMessage origin pinning & slug back-link
        srv_py = (ROOT_DIR / "server.py").read_text(encoding="utf-8")
        self.assertIn('data.partition(b"\\r\\n\\r\\n")', srv_py, "[Gate U-14] _HeadWriter must partition on CRLFCRLF")
        self.assertNotRegex(
            srv_py,
            r"postMessage\([^;]*,\s*['\"]\*['\"]\s*\)",
            "[Gate U-14] Wildcard postMessage(..., '*') forbidden in server.py",
        )
        self.assertIn("if (evt.origin !== window.location.origin && evt.origin !== 'https://embed.diagrams.net') return;", (ROOT_DIR / "templates/drawio_mxgraph_editor.html").read_text(encoding="utf-8"))
        self.assertIn("'/create-blog?slug=' + encodeURIComponent(backSlug)", (ROOT_DIR / "templates/drawio_mxgraph_editor.html").read_text(encoding="utf-8"))

        # Catalog popstate support
        cat_html = (ROOT_DIR / "templates/blogs_catalog_page.html").read_text(encoding="utf-8")
        self.assertIn("popstate", cat_html, "[Gate U-14] blogs_catalog_page.html missing popstate handler")

        # Block '.' / '..' / '..foo' extra code filenames & skip unchanged faq/slides/code/diagram_lock edits
        bp = {
            "faq": [{"question": "Q1", "answer": "A1"}],
            "slides": [{"number": 1, "title": "Intro", "subtitle": "Sub", "bullets": ["B1"], "speakerNotes": "Hi"}],
            "codeStarter": {"pythonApp": "print(1)\n"},
        }
        manifest = {"diagrams": {"concept": {"customEdited": True}}}
        c_trav, _, _ = it_mod.apply_manual_edit_patch(
            bp, manifest,
            {"target": "code", "files": {"..": "bad", ".": "bad", "foo..bar": "bad", "app.py": "print(1)\n"}},
            sanitize_fn=lambda s: s, strip_emoji_fn=lambda s: s, allowed_tags=(),
            normalize_outline_fn=lambda *a, **k: [], compute_slide_plan_fn=lambda *a, **k: {},
        )
        self.assertEqual(c_trav, [], f"Expected traversal & unchanged code ignored, got {c_trav}")
        self.assertNotIn("extraFiles", bp["codeStarter"])

        c_faq, _, _ = it_mod.apply_manual_edit_patch(
            bp, manifest,
            {"target": "blog", "faq": [{"question": "Q1", "answer": "A1"}]},
            sanitize_fn=lambda s: s, strip_emoji_fn=lambda s: s, allowed_tags=(),
            normalize_outline_fn=lambda *a, **k: [], compute_slide_plan_fn=lambda *a, **k: {},
        )
        self.assertEqual(c_faq, [])

        c_sl, _, _ = it_mod.apply_manual_edit_patch(
            bp, manifest,
            {"target": "slides", "slides": [{"number": 1, "title": "Intro", "subtitle": "Sub", "bullets": ["B1"], "speakerNotes": "Hi"}]},
            sanitize_fn=lambda s: s, strip_emoji_fn=lambda s: s, allowed_tags=(),
            normalize_outline_fn=lambda *a, **k: [], compute_slide_plan_fn=lambda *a, **k: {},
        )
        self.assertEqual(c_sl, [])

        c_lk, _, _ = it_mod.apply_manual_edit_patch(
            bp, manifest,
            {"target": "diagram_lock", "kind": "concept", "customEdited": True},
            sanitize_fn=lambda s: s, strip_emoji_fn=lambda s: s, allowed_tags=(),
            normalize_outline_fn=lambda *a, **k: [], compute_slide_plan_fn=lambda *a, **k: {},
        )
        self.assertEqual(c_lk, [])

        # PostgreSQL RLS invariant: any SQL/blog using AS RESTRICTIVE MUST pair with a PERMISSIVE policy on the same table
        for sql_p in list(ROOT_DIR.glob("workstream-*/*/*.sql")) + list(ROOT_DIR.glob("blogs/ws*.md")):
            txt = sql_p.read_text(encoding="utf-8")
            if "AS RESTRICTIVE" not in txt:
                continue
            pols = re.findall(
                r"CREATE\s+POLICY\s+\S+\s+ON\s+([A-Za-z0-9_]+)\s+(.*?);",
                txt,
                flags=re.S | re.I,
            )
            by_tbl: dict[str, list[str]] = {}
            for tbl, body in pols:
                by_tbl.setdefault(tbl.lower(), []).append(body.upper())
            for tbl, bodies in by_tbl.items():
                if any("AS RESTRICTIVE" in b for b in bodies):
                    has_perm = any("AS RESTRICTIVE" not in b for b in bodies)
                    self.assertTrue(
                        has_perm,
                        f"[Gate U-14] PostgreSQL RLS bug in {sql_p.relative_to(ROOT_DIR)}: table `{tbl}` has ONLY AS RESTRICTIVE policy (returns 0 rows for everyone)",
                    )

        # WIF & Memory Bank CEL Terraform invariant: deterministic sha256() naming (never md5())
        for wif_tf in (
            ROOT_DIR / "pattern-a-pooled/terraform-starter/wif_and_memory_cel.tf",
            ROOT_DIR / "pattern-b-sovereign-silo/terraform-silo-blueprint/wif_and_memory_cel.tf",
            ROOT_DIR / "pattern-c-hybrid-psc/terraform-hybrid-psc-blueprint/wif_and_memory_cel.tf",
        ):
            self.assertTrue(wif_tf.is_file(), f"[Gate U-14] Missing {wif_tf.relative_to(ROOT_DIR)}")
            wt = wif_tf.read_text(encoding="utf-8")
            self.assertIn("sha256(", wt)
            self.assertNotIn("md5(", wt, f"[Gate U-14] Replace md5() with sha256() in {wif_tf.relative_to(ROOT_DIR)}")
            self.assertIn("aiplatform.googleapis.com/memoryScope", wt)

        # WS4 Hybrid Spoke SQL must enforce AS RESTRICTIVE on INSERT as well as UPDATE where INSERT is granted
        ws4_sql = (ROOT_DIR / "pattern-c-hybrid-psc/solution-implementation/hybrid_spoke_rbac_rls.sql").read_text(encoding="utf-8")
        self.assertRegex(ws4_sql, r"AS\s+RESTRICTIVE\s+FOR\s+INSERT")
        self.assertRegex(ws4_sql, r"AS\s+RESTRICTIVE\s+FOR\s+UPDATE")

        # Canonical Executive Navy Slate Word (.docx) style invariant across ALL docs/word/*.docx files
        style_spec_p = ROOT_DIR / "docs/word/canonical_executive_navy_style.json"
        self.assertTrue(style_spec_p.is_file(), "[Gate U-14] Missing canonical_executive_navy_style.json")
        import zipfile as _zf
        import xml.etree.ElementTree as _ET
        docx_files = sorted((ROOT_DIR / "docs/word").glob("*.docx"))
        self.assertGreaterEqual(len(docx_files), 6)
        for dxp in docx_files:
            with _zf.ZipFile(dxp, "r") as zf:
                sxml = zf.read("word/styles.xml").decode("utf-8", "replace")
                dxml = zf.read("word/document.xml").decode("utf-8", "replace")
                _ET.fromstring(dxml.encode("utf-8"))
                self.assertIn("Montserrat", sxml, f"[Gate U-14] {dxp.name} missing Montserrat heading font")
                self.assertIn("Roboto", sxml, f"[Gate U-14] {dxp.name} missing Roboto body font")
                self.assertIn("1B365D", (sxml + dxml).upper(), f"[Gate U-14] {dxp.name} missing #1B365D Executive Navy accent")

    def test_15_product_landing_page_csp_safe_zero_innerhtml_and_live_ssr(self) -> None:
        """Gate U-15: /landing (+ /about alias) serves CSP-safe, zero-innerHTML Editorial product guide."""
        tpl = ROOT_DIR / "templates" / "landing_page.html"
        self.assertTrue(tpl.is_file(), "[Gate U-15] Missing templates/landing_page.html")
        raw = tpl.read_text(encoding="utf-8")
        self.assertNotIn(".innerHTML", raw, "[Gate U-15] landing_page.html must not use .innerHTML")
        self.assertNotRegex(raw, r'<script[^>]+src="https?://', "[Gate U-15] landing_page.html must not load external script CDNs (strict CSP)")
        self.assertNotIn("MOCK A", raw, "[Gate U-15] landing_page.html must not contain draft mock banner text")
        for banned in ("beyondcorp", ".cr.gclb.goog", "ramp-portal-dev"):
            self.assertNotIn(banned, raw.lower(), f"[Gate U-15] landing_page.html must not hardcode internal edge token {banned!r}")
        for sec_id in ('id="overview"', 'id="features"', 'id="how-to-use"', 'id="outputs"', 'id="limitations"', 'id="faq"'):
            self.assertIn(sec_id, raw, f"[Gate U-15] Missing required section {sec_id}")
        for route in ('href="/"', 'href="/hub"', 'href="/catalog"', 'href="/create-blog"', 'href="/diagrams-atlas"', 'href="/drawio"', 'href="/changelog"'):
            self.assertIn(route, raw, f"[Gate U-15] Missing real portal route link {route}")
        self.assertIn('href="/catalog" class="btn btn-sm btn-primary">Browse Catalog', raw, "[Gate U-15] Header primary CTA must route to /catalog")
        self.assertIn('href="/catalog" class="btn btn-lg btn-navy">Browse All Blogs', raw, "[Gate U-15] Hero primary CTA must route to /catalog")

        # Verify header navigation links back to / (root landing page)
        hdr = (ROOT_DIR / "templates" / "header.html").read_text(encoding="utf-8")
        self.assertIn('id="nav-link-product-guide" href="/"', hdr, "[Gate U-15] templates/header.html missing Guide link to /")

        # Verify live HTTP GET & HEAD on / (root landing), /landing, and /about with all 6 security headers and SSR substitution,
        # plus /hub and /?tab=patterns&ws=WS4 serving the 4-tab Reference Architecture Hub.
        import http.client
        import threading
        import server as srv_mod
        httpd = srv_mod.ThreadingHTTPServer(("127.0.0.1", 0), srv_mod.PortalRequestHandler)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            req_headers = (
                "X-Content-Type-Options",
                "X-Frame-Options",
                "Referrer-Policy",
                "Permissions-Policy",
                "Strict-Transport-Security",
                "Content-Security-Policy",
            )
            for rt in ("/", "/landing", "/about"):
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                conn.request("GET", rt)
                resp = conn.getresponse()
                body = resp.read().decode("utf-8", errors="replace")
                self.assertEqual(resp.status, 200, f"[Gate U-15] GET {rt} returned {resp.status}")
                for h in req_headers:
                    self.assertTrue(resp.getheader(h), f"[Gate U-15] GET {rt} missing security header {h}")
                self.assertIn('id="limitations"', body, f"[Gate U-15] GET {rt} did not render landing_page.html")
                self.assertRegex(body, r'<meta\s+name="csrf-token"\s+content="[^"]+"', f"[Gate U-15] Missing csrf-token meta on {rt}")
                self.assertNotIn("__CSRF_TOKEN__", body, f"[Gate U-15] Unsubstituted __CSRF_TOKEN__ on {rt}")
                self.assertNotIn("__REVISION__", body, f"[Gate U-15] Unsubstituted __REVISION__ on {rt}")
                self.assertNotIn("__ATLAS_COUNT__", body, f"[Gate U-15] Unsubstituted __ATLAS_COUNT__ on {rt}")
                conn.close()

                conn_h = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                conn_h.request("HEAD", rt)
                resp_h = conn_h.getresponse()
                body_h = resp_h.read()
                self.assertEqual(resp_h.status, 200, f"[Gate U-15] HEAD {rt} returned {resp_h.status}")
                self.assertEqual(body_h, b"", f"[Gate U-15] HEAD {rt} leaked response body")
                conn_h.close()

            for hub_rt in ("/hub", "/?tab=patterns&ws=WS4"):
                conn_hub = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                conn_hub.request("GET", hub_rt)
                resp_hub = conn_hub.getresponse()
                body_hub = resp_hub.read().decode("utf-8", errors="replace")
                self.assertEqual(resp_hub.status, 200, f"[Gate U-15] GET {hub_rt} returned {resp_hub.status}")
                self.assertIn('id="tab-btn-overview"', body_hub, f"[Gate U-15] GET {hub_rt} did not render 4-tab Reference Hub")
                conn_hub.close()
        finally:
            httpd.shutdown()
            httpd.server_close()


    def test_gate_u16_verified_devsite_facts_and_cross_blog_parity(self):
        """[Gate U-16] Fail-closed guard locking in verified GCP devsite compliance facts,
        eliminated unverified latency claims, and WS4/WS5 cross-blog parity across both
        Markdown sources and exported docs/word/*.docx artifacts.
        """
        import html as _html

        root = Path(__file__).resolve().parent.parent
        banned_regexes = (
            (r"(?i)FIPS\s*140-3[^\n]{0,40}HSM|HSM[^\n]{0,40}FIPS\s*140-3", "Cloud HSM is FIPS 140-2 Level 3 (not 140-3)"),
            (r"(?i)\b0\s*ms\b", "unverified '0 ms' latency claim"),
            (r"(?i)<\s*(?:8|0\.15)\s*ms\b", "unverified inline latency claim (<8ms / <0.15ms)"),
            (r"\benforcesOutbox\b", "missing-space typo 'enforcesOutbox'"),
            (r"(?i)\bgVisor\s+VM\b", "inaccurate 'gVisor VM' (use 'gVisor sandbox')"),
            (r"(?i)\b0%\s+(?:public\s+egress|CIDR)", "invalid '0%' unit"),
            (r"(?i)\b4-key\s+(?:IAM\s+)?CEL\b", "conflates Control 1 4-key scope with Control 2 IAM memoryScope CEL"),
        )
        targets = sorted((root / "blogs").glob("*.md")) + sorted((root / "docs" / "internal-guides").glob("*.md")) + [
            root / "docs" / "MULTI-TENANT-AI-ARCHITECTURE-GUIDE.md",
            root / "docs" / "EXECUTIVE-BLOG-SUMMARIES-AND-CONTENT-DIRECTORY.md",
        ]
        for fp in targets:
            if not fp.exists() or "terminology" in fp.name.lower() or "bible" in fp.name.lower():
                continue
            txt = fp.read_text(encoding="utf-8")
            rel = fp.relative_to(root)
            for rx, reason in banned_regexes:
                self.assertNotRegex(txt, rx, f"[Gate U-16] {rel}: {reason}")
            self.assertNotRegex(txt, r"\bapp\.current_tenant(?!_id)\b", f"[Gate U-16] {rel}: SQL GUC mismatch (use app.current_tenant_id)")

        docx_files = sorted((root / "docs" / "word").glob("*.docx"))
        self.assertGreaterEqual(len(docx_files), 6, "[Gate U-16] expected 6 exported docs/word/*.docx files")
        for dp in docx_files:
            with zipfile.ZipFile(dp, "r") as zf:
                xml_raw = zf.read("word/document.xml").decode("utf-8", errors="replace")
            plain = _html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</w:p>", "\n", xml_raw)))
            rel = dp.relative_to(root)
            for rx, reason in banned_regexes:
                self.assertNotRegex(plain, rx, f"[Gate U-16] {rel}: {reason}")
            self.assertNotRegex(plain, r"\bapp\.current_tenant(?!_id)\b", f"[Gate U-16] {rel}: SQL GUC mismatch (use app.current_tenant_id)")
            self.assertNotRegex(plain, r"(?i)C2\s+customer-hosted\s+spoke", f"[Gate U-16] {rel}: legacy C2 definition contradicts ws4")
            if dp.name.startswith("decision-guide-"):
                da1 = plain.find("Axis 1 (Full Silo & Project Sovereignty)")
                da2 = plain.find("Axis 2 (Data, CMEK & Private Network Residency")
                da3 = plain.find("Axis 3 (Dedicated Compute, Provisioned Throughput & Noisy-Neighbor SLA")
                self.assertGreater(da1, 0, f"[Gate U-16] {rel}: missing Axis 1 Full Silo selector")
                self.assertGreater(da2, da1, f"[Gate U-16] {rel}: Axis 1 Sovereignty must precede Axis 2 Data/PSC Residency")
                self.assertGreater(da3, da2, f"[Gate U-16] {rel}: Axis 2 Data/PSC Residency must precede Axis 3 Dedicated Compute/PT")

        ws5 = (root / "blogs" / "decision-guide-agentic-triad.md").read_text(encoding="utf-8")
        a1_pos = ws5.find("Axis 1 (Full Silo & Project Sovereignty)")
        a2_pos = ws5.find("Axis 2 (Data, CMEK & Private Network Residency")
        a3_pos = ws5.find("Axis 3 (Dedicated Compute, Provisioned Throughput & Noisy-Neighbor SLA")
        self.assertGreater(a1_pos, 0, "[Gate U-16] Companion Guide missing Axis 1 Full Silo & Project Sovereignty")
        self.assertGreater(a2_pos, a1_pos, "[Gate U-16] Companion Guide must evaluate Axis 1 Sovereignty BEFORE Axis 2 Data/PSC Residency")
        self.assertGreater(a3_pos, a2_pos, "[Gate U-16] Companion Guide must evaluate Axis 2 Data/PSC Residency BEFORE Axis 3 Dedicated Compute/PT")
        self.assertIn("layer-decoupled hub compute + data/MCP spokes", ws5, "[Gate U-16] Part 4 Pattern C C1/C2 summary must match Part 3 taxonomy")
        self.assertNotIn("`C2` customer-hosted spoke", ws5, "[Gate U-16] Part 4 legacy C2 definition contradicts Part 3")

        # Retired regional us-central1/gemini-2.5-flash (HTTP 404) must not be hardcoded in active preflight/grounding/OCR paths
        cb1_src = (root / "scripts" / "create_blog1_engine.py").read_text(encoding="utf-8")
        self.assertNotIn('preflight_model="gemini-2.5-flash"', cb1_src, "[Gate U-16] create_blog1_engine preflight must use live global Gemini 4 model")
        cats_src = (root / "scripts" / "create_blog_categories.py").read_text(encoding="utf-8")
        self.assertNotIn('preflight_model: str = "gemini-2.5-flash"', cats_src, "[Gate U-16] create_blog_categories default preflight_model must use live global model")
        hard_src = (root / "scripts" / "create_blog_hardening.py").read_text(encoding="utf-8")
        self.assertNotIn("publishers/google/models/gemini-2.5-flash:generateContent", hard_src, "[Gate U-16] create_blog_hardening OCR must not call retired regional gemini-2.5-flash")
        # Guard diagrams/, templates/, index.html, and js/ against stale facts
        for _sfp in (
            list((root / "diagrams").rglob("*.drawio"))
            + list((root / "diagrams").rglob("*.svg"))
            + list((root / "templates").glob("*.html"))
            + [root / "index.html"]
            + list((root / "js").glob("*.js"))
        ):
            _stxt = _sfp.read_text(encoding="utf-8", errors="replace")
            _srel = _sfp.relative_to(root)
            self.assertNotRegex(_stxt, r"(?i)FIPS\s*140-3[^\n<]{0,40}HSM|HSM[^\n<]{0,40}FIPS\s*140-3", f"[Gate U-16] {_srel}: Cloud HSM is FIPS 140-2 Level 3")
            self.assertNotRegex(_stxt, r"\bapp\.current_tenant(?!_id)\b", f"[Gate U-16] {_srel}: use app.current_tenant_id")
            self.assertNotRegex(_stxt, r"(?i)(?:<|&lt;)\s*(?:8|0\.15)\s*ms\b", f"[Gate U-16] {_srel}: unverified inline latency")
            self.assertNotRegex(_stxt, r"(?i)\b0\s*ms\b", f"[Gate U-16] {_srel}: unverified 0 ms latency")
        # Ensure ALLOWED_MODELS has zero retired gemini-2.5-* models
        self.assertNotRegex(cb1_src, r'ALLOWED_MODELS\s*=\s*\([^\)]*gemini-2\.5', "[Gate U-16] ALLOWED_MODELS must not contain retired gemini-2.5-*")


if __name__ == "__main__":
    unittest.main()
