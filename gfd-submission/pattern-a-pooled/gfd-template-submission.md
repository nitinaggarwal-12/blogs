# Google for Developers Blog Submission — Part 1 of 4: Pattern A Pooled Multi-Tenant AI Agents

*Template alignment: `go/devblog-template` (`go/gds-social-request-template`) · Submit via `go/gfd-form` or `go/gds-request` >= 10 business days before target publish date (includes 5-business-day 6-language localization freeze).*

## Section 1: Approvals

- Engineering / PM: Pending LGTM (set >= 2 business days review deadline)
- Marketing: Pending LGTM (Cloud AI DevRel / PMM Editor)
- Legal: Pending LGTM (go/whichlawyer or go/cloudlegalbypass via Cloud North Star)
- PR: Pending LGTM (Cloud PA Comms via go/dev-pr-review)

## Section 2: Metadata and Assets

- Publish Date: TBD (Target Q1 / staggered 1–2 weeks ahead of Part 2 of 4)
- Title: Build pooled multi-tenant AI agents on Google Cloud
- Authors: Nitin Aggarwal, Cloud AI Architect (max 2 authors)
- Product Stack: Cloud, AI
- Developer Focus: Solve
- Content Type: How-To
- Permalink: https://developers.googleblog.com/en/build-pooled-multi-tenant-ai-agents-on-google-cloud/
- Word Count: 1459
- Summary: Standard multi-tenant web pools expose shared heaps, temporary disks, and database connections when running stateful AI agents. Part 1 of 4 shows how to enforce deterministic tenant isolation outside the model on Google Cloud using Customer BYO IdP federation, Cloud Run single-concurrency workers, gVisor sandboxes, and storage-kernel row-level security.
- Meta Description: Isolate multi-tenant AI agents in a shared Google Cloud pool using Cloud Run, gVisor sandboxes, AlloyDB row-level security, and ADK. Part 1 of 4.
- Companion Public Code: https://github.com/GoogleCloudPlatform/generative-ai
- Drive Assets Folder: https://drive.google.com/drive/folders/1oQa_AuChHZFmItCyXutLNlVToYUkIzle
- Required Drive Sharing Before Intake: Share this Google Doc and the Drive Assets Folder above with `googlefordevelopers-all@google.com` and `gds-dml@google.com`.
- Media Checklist: Hero Banner `hero-banner-1600x900.png` (1600x900), Meta/Social Share Card `social-card-1200x630.png` (1200x630), 3 inline 1600x900 PNGs (zero raw SVGs, zero GIFs, zero Markdown tables), captioned demo clip `pattern-a-pooled-demo.mp4` (<32 MB, 1280x720) + `pattern-a-pooled-demo.srt`.

## Section 3: Blog Post Body

# Build pooled multi-tenant AI agents on Google Cloud

*Part 1 of 4 in the Multi-Tenant AI Agents on Google Cloud series.*

![Pooled multi-tenant AI agent hero architecture showing identity, Cloud Run compute isolation, and database row-level security](assets/hero-banner-1600x900.png)

Standard multi-tenant web applications pack dozens of customer requests into one container process and rely on application-level `WHERE tenant_id = ?` filters. That design breaks down once you run stateful AI agents. An agent executes multi-step reasoning, writes scratch files, calls Model Context Protocol (MCP) tools, queries long-term memory, and holds database sessions across turns. One unhandled out-of-memory error, leftover temporary file, or missed predicate can spill context across competing organizations in the same runtime pool.

In this guide, we build **Pattern A (The Governed Pool)**, a high-density architecture for serving hundreds or thousands of commercial B2B tenants inside one shared Google Cloud project while enforcing tenant isolation outside the model. We cover BYO identity federation, disaggregated compute on Cloud Run and gVisor sandboxes, portable storage-engine row filtering across AlloyDB, Cloud SQL, Spanner, and BigQuery, and the scaling limits you encounter past 1,000 tenants. Explore companion multi-tenant agent samples in the [Google Cloud generative AI repository](https://github.com/GoogleCloudPlatform/generative-ai) and build with the [Agent Development Kit (ADK) documentation](https://google.github.io/adk-docs/).

## Why shared web pools break for stateful agents

When eighty tenant requests share one Python heap and connection pool, five failure modes emerge in production. Prompt instructions alone cannot block them because user documents and tool outputs enter the model context as untrusted input.

- **Shared process heap and scratch disks:** Concurrent turns share RAM and `/tmp`, so one large document parse can crash peers or leave files behind.
- **Think-time session reuse:** Interactive code sessions pause for minutes between turns. Recycling a warm pod across tenants risks leaking filesystem or environment state.
- **Connection pool context carry-over:** Multiplexers like PgBouncer reuse backend sockets. Session-scoped database variables persist onto the next caller unless scoped strictly to the transaction and reset.
- **Global cache evictions:** Running `FLUSHALL` during tenant offboarding wipes cached state for every peer sharing the cluster.
- **Unbounded tool loops:** One runaway retry loop can exhaust shared model quotas or database connections without per-tenant bulkheads.

## End-to-end pooled request topology

Pattern A keeps single-fleet operational density while placing deterministic enforcement boundaries at ingress, runtime, credential brokerage, egress, and storage.

![End-to-end Pattern A pooled topology showing BYO IdP ingress, Brain and gVisor Hands, Auth Manager, and four egress targets](assets/pattern-a-pooled-topology-1600x900.png)

During browser sign-in, users authenticate with their organization's corporate identity provider (Okta, Microsoft Entra ID, or Ping). Runtime API calls hit the **API Ingress Gateway** (Cloud Run or Apigee, with optional Identity-Aware Proxy). Middleware strips spoofed headers like `X-Tenant-ID`, validates RFC 9449 Demonstrating Proof-of-Possession (DPoP) sender constraints, and invokes **Customer BYO IdP Federation** via Cloud Identity Platform or issuer-bound JWKS. Verifying against tenant issuer metadata avoids directory sync and per-human Google Cloud IAM bindings.

The inline **SaaS Service Endpoint** (policy decision point) reads cached entitlements written asynchronously by an out-of-band **Admin Control Plane**, keeping admin operations off the live path. Unauthorized callers fail closed before any model call. Authorized turns receive a short-lived Cloud KMS context token (`ctx+jwt`) carrying verified `tenant_id`, `user_id`, and `agent_id`. An optional **Client-to-Agent (CTA) Gateway** can run edge Model Armor screening after authentication, while the mandatory **Egress Agent Gateway** governs all four outbound targets: databases, pooled MCP servers, an **AI Gateway** (Apigee or LiteLLM) routing to Model Garden (Gemini, Claude, Llama, and open models), and three-legged OAuth (3LO) enterprise SaaS APIs.

## Separate the Brain, Hands, and credential vault

Pattern A splits orchestration from code execution and keeps long-lived secrets out of runtime memory.

- **Stateless Brain on Cloud Run:** Set `max_instance_request_concurrency = 1` on second-generation Cloud Run. Preload pure read-only modules in the parent worker, initialize gRPC, TLS, and database clients strictly after `fork()`, unlink per-turn temporary directories explicitly, and exit after one turn so Linux reclaims memory.
- **Per-session Hands in gVisor sandboxes:** Dispatch untrusted scripts to out-of-process gVisor Agent Sandboxes with no standing credentials and blocked metadata endpoints. Claim a pod on a 15-minute lease, latch `locked_tenant` once so peer calls return HTTP 403, and terminate via one-way `SIGKILL` on close.
- **Out-of-process Auth Manager (The Vault):** Broker credentials outside Brain and Hands. The Brain authenticates over SPIFFE mTLS; the Vault mints short-lived two-legged Cloud STS tokens downscoped with IAM Credential Access Boundaries (CAB) for Google Cloud targets, or retrieves user-consented 3LO OAuth tokens for SaaS tools.

```python
# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

from fastapi import HTTPException, Request

FORBIDDEN_HEADERS = ("x-tenant-id", "x-user-id", "x-agent-tier")

def bind_verified_context(request: Request, verified_claims: dict) -> dict:
    """Strip client-supplied tenant headers and bind KMS-verified claims."""
    headers = {
        k: v for k, v in request.headers.items()
        if k.lower() not in FORBIDDEN_HEADERS
    }
    tenant_id = verified_claims.get("tenant_id")
    user_id = verified_claims.get("sub")
    if not tenant_id or not user_id:
        raise HTTPException(status_code=401, detail="Missing verified context")
    return {
        "tenant_id": tenant_id,
        "user_id": user_id,
        "allowed_tools": set(verified_claims.get("allowed_tools", [])),
        "headers": headers,
    }
```

Before each model invocation, a `before_model_callback` hook prunes tool schemas against `allowed_tools` from Agent Registry so unauthorized tools never reach the prompt.

## Enforce isolation in the storage kernel

Application filters should never be the sole boundary. Pattern A pushes final row enforcement into the database kernel across all four Google Cloud engines behind one portable MCP contract.

```sql
-- Copyright 2026 Google LLC
-- SPDX-License-Identifier: Apache-2.0

ALTER TABLE tenant_incidents ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_incidents FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_read ON tenant_incidents
  AS PERMISSIVE FOR SELECT
  USING (tenant_id = current_setting('app.current_tenant_id', true));

CREATE POLICY tenant_isolation_write ON tenant_incidents
  AS RESTRICTIVE FOR INSERT
  WITH CHECK (tenant_id = current_setting('app.current_tenant_id', true));

BEGIN;
  SELECT set_config('app.current_tenant_id', 'finvault', true);
  SELECT entity_id, classification FROM tenant_incidents ORDER BY entity_id;
COMMIT;
```

Passing `true` to `set_config` scopes the tenant variable strictly to the current transaction, clearing it automatically on commit or rollback across pooled PgBouncer sockets. Even against an injected `WHERE 1=1`, PostgreSQL applies the `FORCE ROW LEVEL SECURITY` predicate inside the planner.

- **AlloyDB and Cloud SQL (PostgreSQL):** Pool connections under one shared `NOBYPASSRLS` IAM service role to preserve PgBouncer fan-in, pairing `AS PERMISSIVE` base policies with `AS RESTRICTIVE` write checks for `INSERT` and `UPDATE`.
- **Spanner:** Lead interleaved keys with `TenantId` for split locality and grant Fine-Grained Access Control (FGAC) roles strictly on `SQL SECURITY DEFINER` views.
- **BigQuery:** Attach one entitlement lookup-table `ROW ACCESS POLICY` rather than per-tenant policies, staying under the 400 row-access policies per table cap.
- **Sessions, memory, and skills:** Store active turn checkpoints in Cloud Firestore with composite `{tenant}:{user}:{session}` keys, native TTL, and application-layer AEAD envelope encryption (wrapped by a shared platform Cloud KMS key) to keep chatty checkpoint traffic off relational pools. Teams can swap in Managed Sessions or AlloyDB if preferred. Scope Memory Bank in Gemini with exact-match four-key boundaries plus IAM `memoryScope` CEL expressions, and store Runtime Skills in Cloud Storage.

![Control, compute, and data plane ownership diagram for Pattern A pooled multi-tenant architecture](assets/pattern-a-plane-ownership-1600x900.png)

## Verify engine-enforced row filtering

The same storage-kernel boundary extends to multi-cloud analytics targets reached over MCP. Below is a live comparison queried with no application `WHERE` clause: the unfiltered pool returns six mixed rows across four tenants, while activating a catalog row filter narrows the identical `SELECT` to two caller-tenant rows.

![Before and after SQL editor proof showing six mixed tenant rows narrowed to two isolated FinVault rows by a row filter](assets/pattern-a-rls-before-after-1600x900.png)

## Scaling guardrails and when not to pool

Serving 1,000+ tenants in one project requires designing around platform quotas early.

- **Avoid IAM sprawl:** Per-tenant service accounts or conditional bindings hit the default 100 service accounts per project quota and the 1,500-principal allow-policy limit. Use Cloud Identity Platform for human federation and one shared broker service account downscoped per turn with IAM Credential Access Boundaries.
- **Protect shared caches and quotas:** Enforce atomic per-tenant RPM and TPM buckets via Memorystore for Redis Lua scripts (returning HTTP 429 to bursty tenants without throttling peers), and replace `FLUSHALL` with cursor-based `SCAN` plus `UNLINK`. On supported Gemini models, explicit context caching reuses shared non-PII system prefixes across turns to reduce redundant tokenization.
- **Know the disqualifiers:** Shared pools cannot cryptographically shred one tenant's storage blocks with a customer-held Cloud HSM key without disrupting peers. When regulated contracts require a customer-controlled HSM revocation switch, a dedicated VPC Service Controls perimeter, or a customer-owned regional data spoke, graduate that tenant without code rewrites to **Pattern B (Dedicated Sovereign Silo)** or **Pattern C (Hybrid Hub-and-Spoke)**.

## Get started

Validate header anti-spoofing, transaction-local row-level security, and HTTP 429 bulkheads in your development project using the [Google Cloud generative AI repository](https://github.com/GoogleCloudPlatform/generative-ai) and the [Cloud Run documentation](https://cloud.google.com/run/docs). Review the [AlloyDB documentation](https://cloud.google.com/alloydb/docs) and [BigQuery row-level security guide](https://cloud.google.com/bigquery/docs/row-level-security-intro) to configure policies for your database engine.

In **Part 2 of 4**, we build Pattern B: dedicated single-tenant sovereign silos with VPC Service Controls, Confidential GKE, and customer-managed Cloud HSM keys for regulated workloads.

## Section 4: Social Copy

### LinkedIn

Running stateful AI agents for multiple B2B tenants on shared web containers introduces memory, sandbox, and connection-pool risks that prompt instructions alone cannot block. In Part 1 of 4 on Google for Developers Blog, we break down Pattern A (The Governed Pool) on Google Cloud: Customer BYO IdP ingress, Cloud Run single-concurrency workers, gVisor sandboxes, out-of-process credential brokerage, and storage-kernel row-level security across AlloyDB, Cloud SQL, Spanner, and BigQuery.

Read the full walkthrough: https://developers.googleblog.com/en/build-pooled-multi-tenant-ai-agents-on-google-cloud/

#GoogleCloud #AIAgents #MultiTenant #CloudRun #AlloyDB #AgentDevelopmentKit

### X (Twitter)

Serving multi-tenant AI agents in a shared pool? Enforce isolation outside the model with Cloud Run c=1, gVisor sandboxes, and AlloyDB FORCE RLS. Read Part 1 of 4: https://developers.googleblog.com/en/build-pooled-multi-tenant-ai-agents-on-google-cloud/ #GoogleCloud #AIAgents #MultiTenant
