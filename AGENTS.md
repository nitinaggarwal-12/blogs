# `ge-blogs` Repository Engineering Guardrails

Single source of truth for `the `ge-blogs` repository root`.

## 1. Architecture & Runtime Invariants
- **Python hygiene**: Always run Python with `PYTHONDONTWRITEBYTECODE=1 python3 -B` (zero `__pycache__` / `.pyc` artifacts in repo).
- **Live Vertex AI models**: Use global Gemini 4 & Gemini 3 endpoints (`gemini-4-neon`, `gemini-4-carbon`, `gemini-4-argon`, `gemini-4-hydrogen`, `gemini-3-pro-image`, `gemini-3.1-flash-image`). Do **not** hardcode retired regional `us-central1/gemini-2.5-*` models.
- **Environment-driven GCP project**: Never hardcode `ramp-portal-dev` without `os.environ.get("GOOGLE_CLOUD_PROJECT", ...)`. Local Cloudtop dev can target `bbar-138hf0` via env vars without altering global `gcloud` config.
- **Security (fail-closed)**:
  - Verify `X-Goog-IAP-JWT-Assertion` cryptographically using ES256 JWKS (`_verify_iap_jwt_es256`) — never accept forged/unsigned `.sig` assertions.
  - Validate `X-Portal-CSRF` on all state-mutating POST routes; return `HTTP 400` on malformed JSON POST bodies.
  - Mask personal personal corporate emails in `/api/telemetry/clickstream` for unverified read-only viewers.
  - Keep `js/create_blog1.js`, `templates/blogs_catalog_page.html`, `js/telemetry.js`, and `js/navigation.js` strictly zero-`.innerHTML`; validate external `.href` schemes (`https://`, `http://`, `/`); pin explicit `postMessage` `targetOrigin` (never `'*'`).
  - HTTP `HEAD` interceptors (`_HeadWriter`) partition on `b"\r\n\r\n"`.

## 2. Frontend UX & `/create-blog` Studio Rules (`Gate U-12..U-14`)
- **Context-aware header & zero SSR flash**: Update `#studio-brand-mark`, `#studio-brand-title`, `#studio-brand-badge`, `#studio-brand-sub`, and `document.title` on every mode transition (`Create / Read / Edit`) and pre-render SSR headers for `?slug=` (& `&edit=1`).
- **History & race isolation**: Sync `?edit=1` via `history.replaceState`; push navigation via `history.pushState` + `popstate`; guard async `selectBlog` with monotonic `state._selectReqSeq`; guard `pollIterationJob` with `state.activeSlug === slug`.
- **Non-destructive manual edits**: Metadata-only edits send only edited fields (short-circuit no-ops); `apply_manual_edit_patch()` preserves existing section metadata keys and rejects path traversal (`..`, leading dots/slashes) in `extraFiles`.
- **Zero falsy numeric coercion**: Use explicit `is not None` (Python) and `!= null` (JS) for numeric counts where `0` is valid.
- **Diagrams Atlas**: Load `/api/diagrams-atlas` dynamically on demand (never duplicate into `data/slide_diagrams_atlas.json`). Compute extended ordinal badges dynamically (`Ext #01/<N>`).

## 3. Factual Accuracy & Confidentiality (`Gate U-08`, `U-16`, `F-13`)
- Cloud HSM is **`FIPS 140-2 Level 3`** (never `FIPS 140-3 HSM`).
- PostgreSQL RLS GUC is `app.current_tenant_id` (`set_config('app.current_tenant_id', ..., true)`). Every table with `AS RESTRICTIVE` policy must also have a `PERMISSIVE` base policy under a `NOBYPASSRLS` role.
- WIF/2LO SA IDs use `sha256(...)` (never `md5(...)`).
- Zero unverified inline latency claims (`0 ms`, `<0.15 ms`, `<8 ms`), zero `gVisor VM` (use `gVisor sandbox`), zero prose em-dashes in `blogs/ws1..ws5*.md`.
- Public deliverables (`.md`, `.docx`, `.pptx` including `docProps/core.xml`, `.drawio`, `.svg`, UI templates) must contain zero personal emails, personal home paths, internal private load-balancer URLs, or synthetic fixtures.
- Word (`.docx`) exports use canonical **Executive Navy Slate** (`Montserrat` / `Roboto` / `Roboto Mono`, `#1B365D`).
- **Mandatory Per-Deck Visual & Structural Uniqueness**: Every Master Architecture Deck AND every Live Implementation Runbook MUST have its own unique slide count, primary accent palette, and zero duplicate screenshots; Master Decks and Runbooks also use distinct cover/chrome/layout geometry except where the user explicitly standardizes a runbook layout (Pattern C's 26-slide runbook in Teal `#0F766E` and Decision Guide's 27-slide runbook in Amber `#B45309` adopt Pattern B's Dossier/Gate-Divider layout vs. `#6D28D9`), verified fail-closed via `default-demo-slide-template/.../audit_cross_deck_uniqueness.mjs` in `tests/test_canvas_and_deck_parity.py`.

## 4. Verification & Deploy
- Run `python3 -B scripts/run_deep_forensic_audit.py` and `python3 -B -m unittest discover -s tests` (assert dynamic manifest↔disk consistency — do not hardcode legacy file counts).
- Verify UI changes in headless Chrome (`scripts/test_combinatorial_ui_and_network_gates.mjs`).
- Deploy via `python3 -B scripts/deploy_ge_blogs_cloudrun.py` and keep `origin/main` + `fde/main` synchronized.
