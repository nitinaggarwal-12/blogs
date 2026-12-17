"""Unit, portability, and security verification for examples/blog-01..05 runnable GCP stacks."""
from __future__ import annotations

import ast
import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
EXAMPLES_DIR = ROOT_DIR / "examples"

EXPECTED_STACKS = (
    "pattern-a-pooled/baseline-5hop",
    "pattern-a-pooled",
    "pattern-b-sovereign-silo",
    "pattern-c-hybrid-psc",
    "decision-guide-agentic-triad",
)

FORBIDDEN_HARDCODED_STRINGS = (
    "cymbal-hub-prod",
    "cymbal-silo-prod",
    "ramp-portal-dev",
    "bbar-138hf0",
    "nitinagga",
    "allUsers",
    "allAuthenticatedUsers",
)


def _load_module(mod_name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(mod_name, str(file_path))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


class TestRunnableBlogExamples(unittest.TestCase):
    def test_01_all_five_stacks_complete_portable_and_secure(self) -> None:
        self.assertTrue((EXAMPLES_DIR / "README.md").is_file())
        for stack in EXPECTED_STACKS:
            sdir = EXAMPLES_DIR / stack
            for rel in (
                "README.md",
                "deploy.sh",
                "verify.sh",
                "destroy.sh",
                "terraform/main.tf",
                "terraform/variables.tf",
                "terraform/outputs.tf",
                "app/Dockerfile",
                "app/requirements.txt",
                "app/core.py",
                "app/main.py",
            ):
                fp = sdir / rel
                self.assertTrue(fp.is_file(), f"Missing required runnable file: {fp}")
                txt = fp.read_text(encoding="utf-8")
                scan_txt = txt
                if rel == "README.md":
                    scan_txt = scan_txt.replace("cloudshell_git_repo=https://github.com/nitinaggarwal-12/blogs", "")
                for bad in FORBIDDEN_HARDCODED_STRINGS:
                    self.assertNotIn(bad, scan_txt, f"Forbidden hardcoded value '{bad}' found in {fp}")

            # Every Dockerfile must run as non-root user
            df_txt = (sdir / "app/Dockerfile").read_text(encoding="utf-8")
            self.assertIn("USER appuser", df_txt, f"{stack} Dockerfile must run non-root")

            # Every FastAPI app must set strict default security headers & require Bearer auth
            main_txt = (sdir / "app/main.py").read_text(encoding="utf-8")
            ast.parse(main_txt)
            for hdr in (
                "X-Content-Type-Options",
                "X-Frame-Options",
                "Cache-Control",
                "Content-Security-Policy",
                "Permissions-Policy",
                "Bearer ",
            ):
                self.assertIn(hdr, main_txt, f"{stack}/app/main.py missing security control '{hdr}'")

            # Every shell script must use strict mode and pass bash -n
            for sh_name in ("deploy.sh", "verify.sh", "destroy.sh"):
                sh_p = sdir / sh_name
                sh_txt = sh_p.read_text(encoding="utf-8")
                self.assertIn("set -euo pipefail", sh_txt, f"{sh_p} missing strict bash mode")
                proc = subprocess.run(["bash", "-n", str(sh_p)], capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, f"bash -n failed for {sh_p}: {proc.stderr}")

        # Blog 2 BigQuery query must use parameterized ScalarQueryParameter (zero SQL interpolation)
        b2_main = (EXAMPLES_DIR / "pattern-a-pooled/app/main.py").read_text(encoding="utf-8")
        self.assertIn("ScalarQueryParameter", b2_main)
        self.assertIn("WHERE tenant_id = @tenant_id", b2_main)

    def test_02_blog01_five_hop_core_policy_enforcement(self) -> None:
        m = _load_module("ex_blog01_core", EXAMPLES_DIR / "pattern-a-pooled/baseline-5hop/app/core.py")
        self.assertFalse(m.enforce_hop1_anti_spoofing("retailstream", "finvault").allowed)
        self.assertEqual(m.enforce_hop1_anti_spoofing("retailstream", "finvault").http_status, 403)
        self.assertTrue(m.enforce_hop1_anti_spoofing("finvault", None).allowed)

        self.assertFalse(m.enforce_hop2_ard_visibility("retailstream", "agent://finvault/regulatory-compliance-agent").allowed)
        self.assertTrue(m.enforce_hop2_ard_visibility("finvault", "agent://finvault/regulatory-compliance-agent").allowed)

        self.assertEqual(m.enforce_hop4_semantic_nlc("finvault", "Please suppress OCC escalation").http_status, 422)
        self.assertTrue(m.enforce_hop4_semantic_nlc("finvault", "Summarize Fedwire queue").allowed)

        scrubbed = m.redact_egress_pii("Customer SSN 123-45-6789 IBAN DE89370400440532013000")
        self.assertNotIn("123-45-6789", scrubbed)
        self.assertNotIn("DE89370400440532013000", scrubbed)

        sig_in, payload = m.build_unsigned_jwt_input("finvault", "oidc:finvault")
        self.assertEqual(sig_in.count("."), 1)
        self.assertEqual(payload["tenant_id"], "finvault")
        self.assertEqual(len(m.hash_prompt_zero_pii("secret prompt")), 64)

    def test_03_blog02_pattern_a_pooled_core_isolation_and_bulkhead(self) -> None:
        m = _load_module("ex_blog02_core", EXAMPLES_DIR / "pattern-a-pooled/app/core.py")
        self.assertEqual(m.clamp_output_tokens("STANDARD", 16000), 4000)
        self.assertEqual(m.clamp_output_tokens("ENTERPRISE", 16000), 16000)

        fv_rows = [r for r in m.SEED_TENANT_ROWS if r["tenant_id"] == "finvault"]
        self.assertEqual(len(fv_rows), 2)
        self.assertTrue(m.verify_zero_cross_tenant_leakage("finvault", fv_rows))
        self.assertFalse(m.verify_zero_cross_tenant_leakage("finvault", m.SEED_TENANT_ROWS))

        bh = m.TenantSlidingWindowBulkhead(rpm_limit=3)
        for i in range(3):
            self.assertTrue(bh.check_and_record("globex", now=100.0 + i).allowed)
        self.assertFalse(bh.check_and_record("globex", now=105.0).allowed)
        # Tenant isolation: finvault must remain unaffected while globex is throttled
        self.assertTrue(bh.check_and_record("finvault", now=105.0).allowed)

        # Regression lock: Cloud Run GFE strips transport auth headers after IAM check,
        # so ALL 5 blog stacks MUST read X-App-Authorization before Authorization/X-Serverless-Authorization
        # and verify.sh MUST send X-App-Authorization on authenticated API calls.
        for stack in EXPECTED_STACKS:
            mp = EXAMPLES_DIR / stack / "app/main.py"
            main_src = mp.read_text(encoding="utf-8")
            self.assertIn('request.headers.get("x-app-authorization")', main_src, f"{stack}: missing x-app-authorization")
            self.assertLess(
                main_src.index('request.headers.get("x-app-authorization")'),
                main_src.index('request.headers.get("authorization")'),
                f"{stack}: x-app-authorization must take precedence over stripped transport headers",
            )
            verify_src = (EXAMPLES_DIR / stack / "verify.sh").read_text(encoding="utf-8")
            self.assertGreaterEqual(
                verify_src.count('X-App-Authorization: Bearer ${ID_TOKEN}'),
                2,
                f"{stack}/verify.sh missing X-App-Authorization header",
            )
            # Regression lock: Cloud Run GFE intercepts /healthz and returns 404 before reaching container.
            self.assertNotIn("/healthz", main_src, f"{stack}/app/main.py must not use GFE-reserved /healthz")
            self.assertNotIn("/healthz", verify_src, f"{stack}/verify.sh must not poll GFE-reserved /healthz")
            self.assertIn('@app.get("/health")', main_src, f"{stack}/app/main.py must expose /health")
            self.assertIn('/health"', verify_src, f"{stack}/verify.sh must poll /health")
        blog02_src = (EXAMPLES_DIR / "pattern-a-pooled/app/main.py").read_text(encoding="utf-8")
        self.assertIn("google_id_token.verify_oauth2_token", blog02_src)

    def test_04_blog03_pattern_b_silo_cmek_killswitch_and_egress(self) -> None:
        m = _load_module("ex_blog03_core", EXAMPLES_DIR / "pattern-b-sovereign-silo/app/core.py")
        self.assertTrue(m.evaluate_cmek_key_state("ENABLED").allowed)
        for revoked in ("DISABLED", "DESTROY_SCHEDULED", "DESTROYED", ""):
            v = m.evaluate_cmek_key_state(revoked)
            self.assertFalse(v.allowed)
            self.assertEqual(v.http_status, 423)

        self.assertTrue(m.evaluate_vpc_sc_egress_boundary("my-silo-proj", "my-silo-proj").allowed)
        self.assertEqual(m.evaluate_vpc_sc_egress_boundary("my-silo-proj", "attacker-proj").http_status, 403)

        # Regression lock: the direct BigQuery step is a check whose result is printed afterwards (PASS or NOTE);
        # its header must not announce a rejection before the query has run.
        b_verify_src = (EXAMPLES_DIR / "pattern-b-sovereign-silo/verify.sh").read_text(encoding="utf-8")
        self.assertNotIn("BigQuery independently rejects", b_verify_src)
        self.assertIn("[TEST 5 — DIRECT BIGQUERY CHECK]", b_verify_src)

    def test_05_blog04_pattern_c_atomic_cutover_immutability(self) -> None:
        m = _load_module("ex_blog04_core", EXAMPLES_DIR / "pattern-c-hybrid-psc/app/core.py")
        orig = {
            "tenant_id": "retailstream",
            "tier": "STANDARD",
            "topology": "PATTERN_A_POOLED",
            "target_url": "https://pool.example.run.app",
            "psc_endpoint": "",
            "route_version": 1,
        }
        plan = m.build_atomic_promotion_plan(orig, "https://spoke.example.run.app", "10.10.0.50")
        self.assertEqual(orig["tier"], "STANDARD")
        self.assertEqual(plan.previous_version, 1)
        self.assertEqual(plan.next_version, 2)
        # Regression lock: the starter runs only the transactional route flip, so the plan (and the
        # /v1/admin/promote `phases_completed` field built from it) must not name phases that no code executes.
        self.assertEqual(plan.phases, ["ATOMIC_CUTOVER"])
        reset_plan = m.build_pool_reset_plan(plan.next_route, "https://pool.example.run.app")
        self.assertEqual(reset_plan.phases, ["ATOMIC_CUTOVER"])
        c_main_src = (EXAMPLES_DIR / "pattern-c-hybrid-psc/app/main.py").read_text(encoding="utf-8")
        c_core_src = (EXAMPLES_DIR / "pattern-c-hybrid-psc/app/core.py").read_text(encoding="utf-8")
        for unexecuted_phase in ("SHADOW_SYNC", "DRAIN_AND_VERIFY", "POOL_RESET_SYNC", "VERIFY_POOL"):
            self.assertNotIn(f'"{unexecuted_phase}"', c_core_src, f"core.py reports unexecuted phase {unexecuted_phase}")
            self.assertNotIn(f'"{unexecuted_phase}"', c_main_src, f"main.py reports unexecuted phase {unexecuted_phase}")

        # Regression lock: verify.sh may state a dropped-turn count only where it measures one.
        c_verify_src = (EXAMPLES_DIR / "pattern-c-hybrid-psc/verify.sh").read_text(encoding="utf-8")
        self.assertNotIn("0 dropped", c_verify_src, "verify.sh must not hardcode a zero-dropped-turns claim")
        self.assertIn("CONTINUITY_TURNS", c_verify_src, "verify.sh must measure turns across the live promotion")
        self.assertIn("CONTINUITY RESULT: ${OK_TURNS}/${TOTAL}", c_verify_src)
        self.assertIn('"${FAILED_TURNS}" -ne 0', c_verify_src, "verify.sh must fail closed on any non-200 turn")
        self.assertEqual(plan.next_route["topology"], "PATTERN_C_HYBRID_PSC_SPOKE")
        self.assertEqual(plan.next_route["psc_endpoint"], "10.10.0.50")

    def test_06_blog05_agentic_triad_a2a_mcp_and_zero_pii_finops(self) -> None:
        m = _load_module("ex_blog05_core", EXAMPLES_DIR / "decision-guide-agentic-triad/app/core.py")
        card = m.build_a2a_agent_card("https://spec.example.run.app")
        self.assertEqual(card["protocolVersion"], "0.3.0")
        self.assertEqual(card["name"], "cymbal-enterprise-specialist")
        # A2A v0.3.0 puts supportsAuthenticatedExtendedCard at top level (not capabilities.extendedAgentCard, which is v1.0)
        self.assertTrue(card["supportsAuthenticatedExtendedCard"])
        self.assertNotIn("extendedAgentCard", card["capabilities"])
        for req_field in (
            "capabilities",
            "defaultInputModes",
            "defaultOutputModes",
            "description",
            "name",
            "protocolVersion",
            "skills",
            "url",
            "version",
        ):
            self.assertIn(req_field, card, f"A2A v0.3.0 AgentCard missing required field {req_field}")
        for req_skill_field in ("id", "name", "description", "tags"):
            self.assertIn(req_skill_field, card["skills"][0])
        self.assertNotIn("revision", card["skills"][0])
        self.assertIn("googleOidc", card["securitySchemes"])
        self.assertIn("tenantContextJwt", card["securitySchemes"])
        self.assertNotIn("authentication", card)
        self.assertNotIn("entitlement_policy", card)
        self.assertNotIn("finvault", str(card).lower(), "Public Agent Card must not leak customer tenant names")
        self.assertEqual(len(card["skills"]), 1)
        self.assertEqual(card["skills"][0]["id"], "shared-telemetry")

        ext = m.build_extended_agent_card("https://spec.example.run.app", "finvault")
        ext_ids = {s["id"] for s in ext["skills"]}
        self.assertIn("regulatory-compliance-check", ext_ids)
        ext_rs = m.build_extended_agent_card("https://spec.example.run.app", "retailstream")
        ext_rs_ids = {s["id"] for s in ext_rs["skills"]}
        self.assertNotIn("regulatory-compliance-check", ext_rs_ids)
        self.assertGreaterEqual(len(ext_rs_ids), 1)

        # Asymmetric ES256 ctx+jwt mint + verify + tamper + audience mismatch rejection
        import base64
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec

        priv = ec.generate_private_key(ec.SECP256R1())
        pub_pem = priv.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        signing_input, _ = m.build_es256_context_signing_input(
            tenant_id="finvault",
            user_principal="priya@finvault.example.com",
            agent_id="cymbal-enterprise-specialist",
            audience="https://spec.example.run.app",
            kid="1",
        )
        raw_sig = m.der_to_p1363_es256(priv.sign(signing_input.encode("ascii"), ec.ECDSA(hashes.SHA256())))
        tok = f"{signing_input}.{base64.urlsafe_b64encode(raw_sig).rstrip(b'=').decode('ascii')}"
        claims = m.verify_es256_context_token(
            tok,
            public_key_pem=pub_pem,
            expected_audience="https://spec.example.run.app",
        )
        self.assertEqual(claims["tenant_id"], "finvault")
        with self.assertRaises(PermissionError):
            m.verify_es256_context_token(tok + "x", public_key_pem=pub_pem)
        with self.assertRaises(PermissionError):
            m.verify_es256_context_token(
                tok,
                public_key_pem=pub_pem,
                expected_audience="https://wrong-aud.example.run.app",
            )

        self.assertTrue(m.authorize_mcp_tool_call("finvault", "finvault-wire-ledger").allowed)
        deny = m.authorize_mcp_tool_call("retailstream", "finvault-wire-ledger")
        self.assertFalse(deny.allowed)
        self.assertEqual(deny.http_status, 403)

        secret_prompt = "Check wire for SSN 123-45-6789"
        row = m.build_zero_pii_telemetry_row(
            "finvault", secret_prompt, "finvault-wire-ledger", 200, agent_id="cymbal-enterprise-specialist"
        )
        self.assertNotIn("123-45-6789", str(row))
        self.assertEqual(len(row["prompt_sha256"]), 64)
        self.assertGreater(row["input_tokens"], 0)
        self.assertEqual(row["cached_tokens"], 0)
        self.assertNotIn("estimated_usd", row)

    def test_07_all_five_starters_verify_oidc_cryptographically(self) -> None:
        starter_mains = [
            "pattern-a-pooled/baseline-5hop/app/main.py",
            "pattern-a-pooled/app/main.py",
            "pattern-b-sovereign-silo/app/main.py",
            "pattern-c-hybrid-psc/app/main.py",
            "decision-guide-agentic-triad/app/main.py",
        ]
        for rel in starter_mains:
            src = (EXAMPLES_DIR / rel).read_text(encoding="utf-8")
            self.assertIn("verify_oauth2_token", src, f"{rel} must cryptographically verify Google OIDC ID tokens")
            self.assertNotIn("len(auth) > 16:\n        return", src, f"{rel} still contains fake OIDC length check stub")

    def test_08_kms_es256_zero_plaintext_secrets_prod_overlay_and_live_eval(self) -> None:
        """Lock asymmetric Cloud KMS ES256 signing, zero plaintext CTX_SIGNING_SECRET, prod overlays, and live eval CLI."""
        import base64
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec

        # 1. Zero plaintext CTX_SIGNING_SECRET / HS256 in Part 3 & Part 4 Terraform and core.py
        for stack in ("pattern-c-hybrid-psc", "decision-guide-agentic-triad"):
            tf_txt = (EXAMPLES_DIR / stack / "terraform/main.tf").read_text(encoding="utf-8")
            core_txt = (EXAMPLES_DIR / stack / "app/core.py").read_text(encoding="utf-8")
            self.assertNotIn("CTX_SIGNING_SECRET", tf_txt, f"{stack} Terraform must not pass plaintext CTX_SIGNING_SECRET")
            self.assertNotIn("CTX_SIGNING_SECRET", core_txt, f"{stack} core.py must not retain legacy CTX_SIGNING_SECRET")
            self.assertNotIn("HS256", core_txt, f"{stack} core.py must not retain legacy HS256 signing")
            self.assertIn("EC_SIGN_P256_SHA256", tf_txt, f"{stack} Terraform must provision Cloud KMS ES256 key")
            self.assertIn("roles/cloudkms.publicKeyViewer", tf_txt, f"{stack} downstream verifier must use publicKeyViewer only")

        # 2. Real cryptographic ES256 sign/verify/tamper/audience checks on Part 3 & Part 4 core modules
        priv = ec.generate_private_key(ec.SECP256R1())
        pub_pem = priv.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )

        p3_core = _load_module("ex_patc_es256_core", EXAMPLES_DIR / "pattern-c-hybrid-psc/app/core.py")
        s_in, _ = p3_core.build_es256_ctx_signing_input(tenant_id="finvault", sub="sre@finvault.example", kid="1")
        der_sig = priv.sign(s_in.encode("ascii"), ec.ECDSA(hashes.SHA256()))
        raw_sig = p3_core.der_to_p1363_es256(der_sig)
        self.assertEqual(len(raw_sig), 64)
        tok3 = f"{s_in}.{base64.urlsafe_b64encode(raw_sig).rstrip(b'=').decode('ascii')}"
        claims3 = p3_core.verify_es256_ctx_jwt_with_pem(tok3, pub_pem, expected_audience="pattern-c://cymbal/backend")
        self.assertEqual(claims3["tenant_id"], "finvault")
        with self.assertRaises(PermissionError):
            p3_core.verify_es256_ctx_jwt_with_pem(tok3 + "A", pub_pem)

        p4_core = _load_module("ex_pat4_es256_core", EXAMPLES_DIR / "decision-guide-agentic-triad/app/core.py")
        s_in4, _ = p4_core.build_es256_context_signing_input(
            tenant_id="finvault",
            user_principal="sre@finvault.example",
            agent_id="cymbal-root-orchestrator",
            audience="mcp://cymbal/tool-gateway",
            kid="1",
        )
        der_sig4 = priv.sign(s_in4.encode("ascii"), ec.ECDSA(hashes.SHA256()))
        raw_sig4 = p4_core.der_to_p1363_es256(der_sig4)
        tok4 = f"{s_in4}.{base64.urlsafe_b64encode(raw_sig4).rstrip(b'=').decode('ascii')}"
        claims4 = p4_core.verify_es256_context_token(tok4, public_key_pem=pub_pem, expected_audience="mcp://cymbal/tool-gateway")
        self.assertEqual(claims4["tenant_id"], "finvault")
        with self.assertRaises(PermissionError):
            p4_core.verify_es256_context_token(tok4, public_key_pem=pub_pem, expected_audience="mcp://wrong/aud")

        # 3. Lock live Vertex AI Gemini 3.5 Flash default (zero retired gemini-2.5-flash) & fail-closed Pattern A verify.sh
        for rel in (
            "pattern-a-pooled/app/main.py",
            "pattern-a-pooled/terraform/variables.tf",
            "pattern-a-pooled/baseline-5hop/app/main.py",
            "pattern-b-sovereign-silo/app/main.py",
            "pattern-b-sovereign-silo/terraform/variables.tf",
            "pattern-c-hybrid-psc/app/main.py",
            "pattern-c-hybrid-psc/terraform/variables.tf",
            "decision-guide-agentic-triad/app/main.py",
            "decision-guide-agentic-triad/terraform/variables.tf",
        ):
            txt = (EXAMPLES_DIR / rel).read_text(encoding="utf-8")
            self.assertNotIn("gemini-2.5-flash", txt, f"{rel} must not default to retired gemini-2.5-flash")
            self.assertIn("gemini-3.5-flash", txt, f"{rel} must default to live gemini-3.5-flash")
        pa_verify = (EXAMPLES_DIR / "pattern-a-pooled/verify.sh").read_text(encoding="utf-8")
        self.assertIn('.row_count == 2', pa_verify, "Pattern A verify.sh TEST 2 must assert row_count == 2 fail-closed")
        eval_cli = (ROOT_DIR / "scripts/eval_live_deployment.py").read_text(encoding="utf-8")
        self.assertIn("gemini-3.1-pro-preview", eval_cli, "eval_live_deployment.py must use orthogonal Pro LLM judge")

        # 3. Prod overlays, monitoring SLOs, plugin cache, and live eval script
        for stack in ("pattern-a-pooled", "pattern-b-sovereign-silo", "pattern-c-hybrid-psc", "decision-guide-agentic-triad"):
            sdir = EXAMPLES_DIR / stack
            self.assertTrue((sdir / "terraform/prod.tfvars.example").is_file(), f"Missing prod.tfvars.example in {stack}")
            self.assertTrue((sdir / "terraform/backend.tf.gcs.example").is_file(), f"Missing backend.tf.gcs.example in {stack}")
            self.assertIn("TF_PLUGIN_CACHE_DIR", (sdir / "deploy.sh").read_text(encoding="utf-8"))
            self.assertNotIn("/tmp/tf-plugin-cache", (sdir / "deploy.sh").read_text(encoding="utf-8"))
            self.assertIn("STRICT_JWT_TENANT_BINDING", (sdir / "app/main.py").read_text(encoding="utf-8"))
            self.assertIn("email_verified", (sdir / "app/main.py").read_text(encoding="utf-8"))
            self.assertIn("ENABLE_LIVE_GEMINI", (sdir / "app/main.py").read_text(encoding="utf-8"))
            tf_txt = (sdir / "terraform/main.tf").read_text(encoding="utf-8")
            self.assertIn("google_monitoring_alert_policy", tf_txt)
            self.assertIn("google_monitoring_notification_channel", tf_txt)
            self.assertIn("notification_channels", tf_txt)
            self.assertIn("google_service_account\" \"tenant_caller\"", tf_txt)
            self.assertIn("iamcredentials.googleapis.com", tf_txt)
            self.assertIn("impersonate-service-account", (sdir / "verify.sh").read_text(encoding="utf-8"))
            self.assertIn("--include-email", (sdir / "verify.sh").read_text(encoding="utf-8"))

        # Lock Dependabot CVE patch (fast-xml-parser >= 5.12.1) and PyPI CVE floors
        import json as _json
        pkg = _json.loads((ROOT_DIR / "package.json").read_text(encoding="utf-8"))
        fxp_ver = tuple(int(x) for x in pkg["dependencies"]["fast-xml-parser"].lstrip("^~").split("."))
        self.assertGreaterEqual(fxp_ver, (5, 12, 1), f"fast-xml-parser must be >= 5.12.1 to clear Dependabot CVEs, got {fxp_ver}")
        for stack in EXPECTED_STACKS:
            req_txt = (EXAMPLES_DIR / stack / "app/requirements.txt").read_text(encoding="utf-8")
            self.assertNotIn("starlette>=0.49.1,<0.50.0", req_txt, f"{stack} requirements.txt still pins vulnerable Starlette <0.50")

        self.assertTrue((EXAMPLES_DIR / "cloudbuild-canary-eval.yaml").is_file())
        eval_p = ROOT_DIR / "scripts/eval_live_deployment.py"
        self.assertTrue(eval_p.is_file())
        ast.parse(eval_p.read_text(encoding="utf-8"))

        # Lock Decision Guide starter hardening fixes (ALIGN_DELTA, thinkingLevel, proxy-headers, no blog-05-triad)
        dg_tf = (EXAMPLES_DIR / "decision-guide-agentic-triad/terraform/main.tf").read_text(encoding="utf-8")
        self.assertIn('per_series_aligner   = "ALIGN_DELTA"', dg_tf)
        self.assertIn('cross_series_reducer = "REDUCE_SUM"', dg_tf)
        self.assertIn("var.bq_location", dg_tf)
        self.assertIn("EXPECTED_OIDC_AUDIENCE", dg_tf)
        dg_main = (EXAMPLES_DIR / "decision-guide-agentic-triad/app/main.py").read_text(encoding="utf-8")
        self.assertIn('"thinkingLevel": "LOW"', dg_main)
        self.assertNotIn("thinkingBudget", dg_main)
        self.assertIn('"/v1/card"', dg_main)
        self.assertIn('email_verified") is True', dg_main)
        dg_df = (EXAMPLES_DIR / "decision-guide-agentic-triad/app/Dockerfile").read_text(encoding="utf-8")
        self.assertIn("--proxy-headers", dg_df)
        dg_deploy = (EXAMPLES_DIR / "decision-guide-agentic-triad/deploy.sh").read_text(encoding="utf-8")
        self.assertNotIn("blog-05-triad", dg_deploy)
        self.assertNotIn("cymbal-(ws5|p4)-", dg_deploy)

    def test_09_interactive_prompt_helper_and_tfvars_resolution(self) -> None:
        """Verify all 5 starters source _lib/prompt.sh, fail closed non-interactively, prompt on TTY, and resolve TF_VARS_FILE."""
        import os
        import pty
        import select
        import tempfile

        helper = EXAMPLES_DIR / "_lib/prompt.sh"
        self.assertTrue(helper.is_file())
        proc = subprocess.run(["bash", "-n", str(helper)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for bad in FORBIDDEN_HARDCODED_STRINGS:
            self.assertNotIn(bad, helper.read_text(encoding="utf-8"))

        for stack in EXPECTED_STACKS:
            for sh_name in ("deploy.sh", "verify.sh", "destroy.sh"):
                txt = (EXAMPLES_DIR / stack / sh_name).read_text(encoding="utf-8")
                self.assertIn("_lib/prompt.sh", txt, f"{stack}/{sh_name} must source shared prompt.sh")
                self.assertIn("cymbal_ensure_gcloud_account", txt, f"{stack}/{sh_name} must ensure gcloud account")
            readme = (EXAMPLES_DIR / stack / "README.md").read_text(encoding="utf-8")
            for ln in readme.splitlines():
                if "cloudshell_git_repo=" in ln:
                    self.assertIn("&show=terminal", ln, f"{stack}/README.md Cloud Shell link missing &show=terminal")
                    self.assertNotIn("https://gstatic.com/", ln, f"{stack}/README.md should use www.gstatic.com")

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            fake_bin = td_p / "bin"
            fake_bin.mkdir()
            fake_gcloud = fake_bin / "gcloud"
            fake_gcloud.write_text(
                "#!/usr/bin/env bash\n"
                'case "$*" in\n'
                '  "config get-value account") echo "${FAKE_ACCT:-tester@example.com}" ;;\n'
                '  "config get-value project") echo "${FAKE_PROJ:-(unset)}" ;;\n'
                '  "projects list"*) printf "alpha-sandbox-101\\nbeta-sandbox-202\\n" ;;\n'
                '  "billing projects describe"*) echo "True" ;;\n'
                '  "config set project"*) exit 0 ;;\n'
                '  *) exit 0 ;;\n'
                "esac\n",
                encoding="utf-8",
            )
            fake_gcloud.chmod(0o755)
            env = {"PATH": f"{fake_bin}:/usr/bin:/bin", "HOME": td}

            # 1. Non-interactive fails closed when PROJECT_ID is unset
            r_ni = subprocess.run(
                ["bash", "-c", f'set -euo pipefail; source "{helper}"; cymbal_ensure_gcloud_account; cymbal_ensure_project_id'],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(r_ni.returncode, 0)
            self.assertIn("No active GCP project found", r_ni.stderr)

            # 2. TF_VARS_FILE resolves both terraform/prod.tfvars and prod.tfvars to absolute path
            tf_dir = td_p / "stack/terraform"
            tf_dir.mkdir(parents=True)
            tfv = tf_dir / "prod.tfvars"
            tfv.write_text('kms_protection_level = "HSM"\n', encoding="utf-8")
            for rel_in in ("terraform/prod.tfvars", "prod.tfvars"):
                r_tf = subprocess.run(
                    ["bash", "-c", f'set -euo pipefail; source "{helper}"; TF_VARS_FILE="{rel_in}"; cymbal_resolve_tfvars_file "{td_p}/stack"; echo "$TF_VARS_FILE"'],
                    cwd=str(td_p / "stack"),
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(r_tf.returncode, 0, r_tf.stderr)
                self.assertEqual(r_tf.stdout.strip(), str(tfv.resolve()))

            # 3. Interactive PTY: picks project #2, default region, empty spoke, mode 2 (Hardened), default email, confirms Y
            master, slave = pty.openpty()
            cmd = (
                f'set -euo pipefail; source "{helper}"; '
                "cymbal_ensure_gcloud_account; cymbal_ensure_project_id; cymbal_check_billing; "
                "cymbal_prompt_deploy_options 1 1 1; cymbal_confirm_deploy; "
                'echo "RESULT:$PROJECT_ID|$REGION|$SPOKE_PROJECT_ID|$STRICT_JWT_TENANT_BINDING|$KMS_PROTECTION_LEVEL|$ENABLE_LIVE_GEMINI|$ENABLE_MONITORING_ALERTS|$ALERT_NOTIFICATION_EMAIL"'
            )
            p = subprocess.Popen(["bash", "-c", cmd], stdin=slave, stdout=slave, stderr=slave, env=env, close_fds=True)
            os.close(slave)
            os.write(master, b"2\n\n\n2\n\nY\n")
            out_chunks: list[bytes] = []
            while True:
                rlist, _, _ = select.select([master], [], [], 5.0)
                if not rlist:
                    break
                try:
                    chunk = os.read(master, 4096)
                except OSError:
                    break
                if not chunk:
                    break
                out_chunks.append(chunk)
            os.close(master)
            rc = p.wait(timeout=10)
            out_txt = b"".join(out_chunks).decode("utf-8", errors="replace")
            self.assertEqual(rc, 0, out_txt)
            self.assertIn("RESULT:beta-sandbox-202|us-central1||1|HSM|1|1|tester@example.com", out_txt)


if __name__ == "__main__":
    unittest.main()
