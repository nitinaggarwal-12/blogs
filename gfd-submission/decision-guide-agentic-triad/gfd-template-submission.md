# Google for Developers Blog Submission — Companion Guide: Topology Decision Guide and Multi-Agent A2A Catalog

*Template alignment: `go/devblog-template` (`go/gds-social-request-template`) · Submit via `go/gfd-form` or `go/gds-request` >= 10 business days before target publish date (includes 5-business-day 6-language localization freeze).*

## Section 1: Approvals

- Engineering / PM: Pending LGTM (set >= 2 business days review deadline)
- Marketing: Pending LGTM (Cloud AI DevRel / PMM Editor)
- Legal: Pending LGTM (go/whichlawyer or go/cloudlegalbypass via Cloud North Star)
- PR: Pending LGTM (Cloud PA Comms via go/dev-pr-review)

## Section 2: Metadata and Assets

- Publish Date: TBD (Target Q1 2027 / staggered 1–2 weeks after Part 4 of 4)
- Title: Choose a multi-tenant AI agent topology and scale with A2A
- Authors: Nitin Aggarwal, Staff Technical Solutions Consultant (max 2 authors)
- Product Stack: Cloud, AI
- Developer Focus: Solve
- Content Type: How-To
- Proposed Permalink (unpublished): https://developers.googleblog.com/en/choose-multi-tenant-ai-agent-topology-and-scale-with-a2a/
- Word Count: 1897
- Summary: Platform teams need an objective rule to map enterprise contracts across Pool, Hybrid, and Silo topologies plus a safe way for shared catalog agents to delegate to private specialist agents over A2A. This companion guide codifies a three-axis topology decision model, A2A v0.3.0 discovery with signed ctx+jwt and SPIFFE mTLS delegation, Agent Registry SkillRevision (SKILL.md, Preview) governance, and keyless cross-cloud federation with Zero-PII BigQuery telemetry.
- Meta Description: Map SaaS contracts to Pool, Hybrid, or Silo across three governance axes, enforce monotonic A2A locks, and federate across clouds without static keys.
- Companion Public Code: https://github.com/GoogleCloudPlatform/generative-ai (target PR pending before publish; confirm exact subdirectory URL at intake)
- Drive Assets Folder: https://drive.google.com/drive/folders/1gIAa4xFMSfQyFCeCAUgUS12PbUhiuCEr?resourcekey=0-EtclxYm0EYVFs2NsvS3uaQ
- Required Drive Sharing Before Intake: Share this Google Doc and the Drive Assets Folder above with `googlefordevelopers-all@google.com` and `gds-dml@google.com`.
- Media Checklist: Hero Banner `hero-banner-1600x900.png` (1600x900), Meta/Social Share Card `social-card-1200x630.png` (1200x630), 3 inline 1600x900 PNGs (zero raw SVGs, zero GIFs, zero Markdown tables), captioned demo clip `decision-guide-agentic-triad-demo.mp4` (<32 MB, 1280x720) + `decision-guide-agentic-triad-demo.srt`.

## Section 3: Blog Post Body

# Choose a multi-tenant AI agent topology and scale with A2A

*Companion guide in the Multi-Tenant AI Agents on Google Cloud series.*

![Hero banner for the multi-tenant AI agent topology decision guide covering three-axis selection and A2A delegation.](assets/hero-banner-1600x900.png)

Across the core posts of this series, we cover three distinct deployment topologies for multi-tenant AI agents on Google Cloud: a shared pool with forced row-level security (Pattern A, Part 2), a hybrid hub-and-spoke bridge over Private Service Connect with online live tier promotion (Pattern C, Part 3), and a dedicated single-tenant enclave with VPC Service Controls and a Cloud HSM kill-switch (Pattern B, Part 4).

In production, platform teams quickly run into three operational questions that span all three patterns. First, how do architects assign every incoming customer contract to Pool, Layer Hybrid (C1), Tier Hybrid (C2), or Silo without arguing case by case or forking the codebase? Second, how does a shared catalog agent delegate a specialized sub-task over the Agent-to-Agent (A2A) protocol to a tenant-restricted specialist agent without creating a confused-deputy privilege escalation path? Third, how do delegated agents resolve versioned customer runbooks via Agent Registry and reach SaaS or lakehouse tools across clouds without static IAM keys or container rebuilds?

This companion guide answers all three questions. You will learn how to apply a three-axis topology decision model across your portfolio, enforce `Tenant`, `User`, and `Agent` locks across A2A hops using spec-valid A2A v0.3.0 `/.well-known/agent-card.json` and authenticated extended Agent Card retrieval (`agent/getAuthenticatedExtendedCard` or `GET /v1/card` in v0.3; `GetExtendedAgentCard` in v1.0), resolve scanned `SKILL.md` revisions via Agent Registry (Preview) inside ephemeral gVisor sandboxes, and design Zero-PII OpenTelemetry attribution spans to BigQuery.

## Why ad-hoc tier selection and naive A2A break at scale

Without an explicit decision gate, multi-tenant platforms drift in two expensive directions. Sales-driven exceptions push ordinary commercial accounts into single-tenant projects that duplicate idle control planes, while hurried onboarding places a regulated banking or healthcare account onto shared infrastructure that fails its first security audit.

Scaling from a single generalist agent to a catalog of specialist agents exposes a second failure mode. On Cymbal CloudOps, RetailStream (Standard tier) is entitled only to the shared SRE Diagnostic Agent, whereas FinVault Bank (Enterprise tier) is entitled to both the SRE Diagnostic Agent and its private Regulatory Compliance Agent. If the shared diagnostic orchestrator invokes the compliance specialist using its own broad service account instead of forwarding a cryptographically bound caller context, a prompt injection from RetailStream can trigger FinVault's restricted compliance workflows.

Point-to-point external connectors add a third failure mode. Embedding static third-party API keys or cross-cloud IAM credentials inside agent containers complicates secret rotation and expands the blast radius of any runtime compromise.

## Apply the three-axis topology decision model

You can map any enterprise contract deterministically across Pattern A, Pattern C1, Pattern C2, and Pattern B by evaluating three independent governance axes in sequence while keeping your shared orchestrator, guardrail, and data-access architecture consistent.

![Three-axis topology selector linked to the multi-agent A2A catalog plane and multi-cloud SaaS federation plane.](assets/decision-guide-selector-a2a-1600x900.png)

- Axis 1 (Full project and control-plane sovereignty): Does a banking, healthcare, or defense regulator prohibit a shared Google Cloud project or shared control plane, mandate confidential compute enclaves, or require a unilateral project-level Cloud HSM kill-switch inside a dedicated VPC Service Controls perimeter? If yes, provision Pattern B (Dedicated Silo) regardless of Axes 2 and 3.
- Axis 2 (Data, CMEK, and private network residency, when Axis 1 is no): Does the contract require customer-managed encryption keys (CMEK) on isolated databases or private Model Context Protocol (MCP) servers inside a dedicated or customer-hosted VPC reachable over unidirectional Private Service Connect (Hub `/32` endpoint to Spoke `/28` producer NAT subnet)? Simple regional data pinning alone works inside a regional Pattern A Pool. If yes and shared Hub compute is acceptable, deploy Pattern C1 (Layer-Decoupled Hybrid).
- Axis 3 (Dedicated compute, Provisioned Throughput, and noisy-neighbor SLA, when Axis 1 is no): Does an Enterprise contract mandate dedicated compute instances or reserved Gemini Provisioned Throughput (PT) under your unified control plane? If yes, deploy Pattern C2 (Tier-Based Hybrid, paired with dedicated CMEK data spokes when Axis 2 is also yes). If all three axes are no, onboard the customer into Pattern A (The Governed Pool) in their contracted region.

Because all three topologies share the same six request-flow subsystems (API Ingress Gateway with BYO IdP Federation as a sidecar, Agent Registry, stateless Cloud Run Brain and gVisor Hands, Gemini platform Sessions or Cloud Firestore active sessions and Gemini platform Memory Bank, AI Gateway to Model Garden, and governed storage or MCP targets), new commercial accounts can start in Pattern A and graduate online to Pattern C through an atomic Cloud Firestore Compare-And-Swap cutover with zero code rewrites.

![Pattern selector mapping tenant tiers across three governance axes to Patterns A, C, and B with three shared invariants.](assets/decision-guide-invariants-1600x900.png)

## Enforce monotonic Tenant, User, and Agent locks over A2A

When FinVault SRE Priya investigates a payment latency spike that touches settlement reporting, the shared SRE Diagnostic Agent delegates compliance assessment over A2A to FinVault's Regulatory Compliance Agent. Rather than trusting the parent orchestrator implicitly, every A2A transition enforces three independent gates.

- Catalog pruning in Agent Registry: Never hardcode customer tenant allowlists inside a discoverable Agent Card. Agent Registry indexes each agent's A2A Agent Card (`A2A_AGENT_CARD`) and enforces tenant visibility and invocation denials with Agent Gateway / IAM policies (returning HTTP 403 on RetailStream discovery or invocation), while authenticated extended Agent Card retrieval (`agent/getAuthenticatedExtendedCard` or `GET /v1/card` in v0.3; `GetExtendedAgentCard` in v1.0) returns tenant-entitled skills only after caller verification.
- Audience-scoped context token verification: The shared diagnostic agent forwards Priya's Cloud KMS-signed `ctx+jwt` envelope (`X-Tenant-Context`) binding `finvault`, Priya's verified identity, and the target agent audience. The receiving specialist validates the ES256 signature using Cloud KMS public keys only, never trusting raw `tenant_id` body fields.
- SPIFFE mTLS brokerage in Auth Manager: Before releasing compliance-scoped 2LO Cloud STS or 3LO SaaS tokens, the out-of-process Auth Manager (GA; Google-managed vault, no CMEK) checks the specialist's Cloud Run Agent Identity (Preview; core Agent Identity is GA) SPIFFE workload identity so privileges can only narrow, never widen, across hops.

Each specialist service publishes a spec-valid A2A v0.3.0 Agent Card at `/.well-known/agent-card.json` using OpenAPI-style `securitySchemes`, `security`, and top-level `supportsAuthenticatedExtendedCard: true` with zero tenant names leaked pre-auth (in A2A v1.0, this moves to `capabilities.extendedAgentCard` alongside `supportedInterfaces` and `securityRequirements`):

```python
# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0
"""Publish a spec-valid A2A Agent Card without leaking tenant allowlists."""


def build_a2a_agent_card(base_url: str) -> dict:
    return {
        "protocolVersion": "0.3.0",
        "name": "regulatory-compliance-agent",
        "description": "Enterprise compliance specialist enforcing verified ctx+jwt delegation.",
        "url": f"{base_url.rstrip('/')}/a2a/v1",
        "version": "1.0.0",
        "capabilities": {"streaming": False, "pushNotifications": False},
        "supportsAuthenticatedExtendedCard": True,
        "securitySchemes": {
            "googleOidc": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"},
            "spiffeMtls": {"type": "mutualTLS"},
            "tenantContextJwt": {"type": "apiKey", "in": "header", "name": "X-Tenant-Context"},
        },
        "security": [
            {"googleOidc": [], "tenantContextJwt": []},
            {"spiffeMtls": [], "tenantContextJwt": []},
        ],
        "defaultInputModes": ["application/json", "text/plain"],
        "defaultOutputModes": ["application/json", "text/plain"],
        "skills": [{
            "id": "regulatory-impact-assessment",
            "name": "Regulatory Impact Assessment",
            "description": "Evaluate incident impact against caller-entitled compliance controls.",
            "tags": ["compliance", "sre"],
        }],
    }
```

## Govern versioned Agent Registry skills (`SKILL.md`) without rebuilds

Enterprise customers frequently customize regulatory checklists and remediation scripts. Baking tenant playbooks into container images forces provider CI rebuilds on every policy edit and fragments immutable system prompt prefixes.

Instead, keep shared diagnostic instructions inside the immutable prompt prefix for Gemini context caching, and register tenant-specific skills as top-level Agent Registry `Skill` and immutable `SkillRevision` resources (Preview, `v1alpha`; core Agent Registry is GA) packaging `SKILL.md` instructions plus optional scripts (automatically scanned on upload via `scanningConfig.policy`, defaulting to `ENABLED_BLOCKING`). For custom app-level runbooks stored in Cloud Storage, bind a tenant-scoped Cloud Storage Credential Access Boundary (CAB) prefix and verify both tenant scope and a pinned SHA-256 digest before sandbox launch. The following illustrative helper shows constant-time digest verification:

```python
# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0
"""Verify tenant-scoped Cloud Storage skill integrity before sandbox hydration."""

import hashlib
import hmac
from dataclasses import dataclass


@dataclass(frozen=True)
class SkillManifest:
    skill_id: str
    tenant_scope: str
    allowed_agents: tuple[str, ...]
    pinned_sha256: str


def verify_and_authorize_skill(
    raw_bytes: bytes,
    manifest: SkillManifest,
    caller_tenant: str,
    target_agent: str,
) -> str:
    """Fail closed on tenant mismatch, agent mismatch, or digest tampering."""
    if caller_tenant != manifest.tenant_scope:
        raise PermissionError("HTTP 403: skill tenant scope mismatch")
    if target_agent not in manifest.allowed_agents:
        raise PermissionError("HTTP 403: target agent not entitled to skill")
    actual_digest = hashlib.sha256(raw_bytes).hexdigest()
    if not hmac.compare_digest(actual_digest, manifest.pinned_sha256.lower()):
        raise ValueError("HTTP 422: skill SHA-256 digest verification failed")
    return raw_bytes.decode("utf-8")
```

Executing any bundled parser inside a zero-credential gVisor sandbox with blocked metadata endpoints keeps custom logic isolated from host memory and tokens.

## Federate keyless across clouds and verify live proofs

Multi-agent workflows frequently query analytics platforms, ticketing suites, and lakehouses outside the host VPC. In the target architecture, route every outbound tool call through the Egress Agent Gateway (GA on Agent Runtime; early preview on Cloud Run) so Model Armor screens prompts and logs, Sensitive Data Protection scrubs sensitive identifiers, and the credential broker exchanges short-lived Google Cloud OIDC workload tokens with the remote cloud's STS (such as AWS STS `AssumeRoleWithWebIdentity`) instead of storing static cloud keys.

Across all four Google Cloud database engines, keep isolation inside the data layer: AlloyDB for PostgreSQL or Cloud SQL forced row-level security, Spanner fine-grained access control views, Cloud Firestore composite session paths with per-tenant AEAD encryption (enforced by the backend service for IAM callers), and BigQuery per-tenant datasets or parameterized queries in single-SA pools (or `SESSION_USER()` Row Access Policies in per-tenant SA silos). In Gemini platform Memory Bank, the exact-match four-key scope (`tenant_id`, `lob`, `user_id`, `agent_id`) paired with Cloud IAM CEL conditions (for dedicated per-agent service accounts) keeps compliance takeaways separate from shared diagnostic recall.

![Google Cloud Console comparison of the Integration Connectors wizard and four authenticated Cloud Run services.](assets/decision-guide-a2a-before-after-1600x900.png)

In our sandbox project, the Cloud Run Services list shows four authenticated Cloud Run services (`a2a-gateway`, `a2a-ge-orchestrator`, `cymbal-multi-tenant-patterns`, and legacy-named `mcp-oauth21-obo-gateway`) enforcing `Require authentication` on each service (with sandbox `Ingress` set to `All`; restrict to internal or load-balancer ingress with VPC egress in production). In the target observability schema, each parent and child hop emits a linked Zero-PII OpenTelemetry span (`tenant_id`, `agent_id`, `skill_sha256`, keyed `prompt_sha256`, `cached_input_tokens`, and `raw_pii_logged = FALSE`) to BigQuery for per-tenant FinOps attribution.

## Know the limits and launch your pilot in two weeks

Before adopting multi-agent A2A graphs in production, enforce three engineering guardrails:

- Bound synchronous delegation depth: Each synchronous A2A hop adds network latency, signature validation, and model reasoning tokens. As a rule of thumb, cap synchronous chains at three hops and move longer compliance sagas to asynchronous task queues.
- Pin immutable skill generations: Never hydrate mutable Cloud Storage objects without object-generation pinning and SHA-256 verification prior to sandbox launch.
- Avoid unnecessary agent splits: If one user role uses three to five MCP tools under identical tenant and RBAC rules, a single Disaggregated Brain with Agent Registry tool pruning delivers lower latency and simpler operations than an A2A graph.

To validate this architecture in two weeks, score your active customer contracts across the three-axis decision model in days one through four, deploy a three-service Cloud Run A2A triad with spec-valid Agent Cards and signed `ctx+jwt` propagation in days five through nine, and wire Agent Registry `SkillRevision` packages plus Zero-PII BigQuery OpenTelemetry spans in days ten through fourteen. Explore Google Cloud generative AI samples on [GitHub (`GoogleCloudPlatform/generative-ai`)](https://github.com/GoogleCloudPlatform/generative-ai), review the [Google Cloud Architecture Center guide for multi-tenant agentic AI systems](https://docs.cloud.google.com/architecture/multi-tenant-agentic-ai-system), and consult the [outbound agent identity authentication documentation](https://docs.cloud.google.com/iam/docs/auth-agent-own-identity-external) (Preview) and [inbound Workload Identity Federation guide](https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-other-clouds) to eliminate static cross-cloud keys.

## Section 4: Social Copy

### X (Twitter)

Choose between Pooled, Hybrid PSC, and Dedicated Silo AI agent topologies across three governance axes, then scale across shared and private A2A agents with zero static cloud keys. Read the companion guide on Google Cloud: #GoogleCloud #AIAgents #CloudRun

### LinkedIn

How do SaaS engineering teams classify every enterprise contract across Pooled, Hybrid, and Dedicated Silo AI agent topologies without forking their codebase? This companion guide in our multi-tenant AI agent series introduces a three-axis topology decision model, Tenant-User-Agent locks across Agent-to-Agent (A2A) v0.3.0 hops, versioned Agent Registry SKILL.md revisions (Preview) inside gVisor sandboxes, and keyless OIDC cross-cloud federation with Zero-PII BigQuery telemetry. #GoogleCloud #AIAgents #CloudRun #MultiTenant
