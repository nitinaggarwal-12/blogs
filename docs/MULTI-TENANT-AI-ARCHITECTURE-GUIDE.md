---
title: "Building Multi-Tenant AI Agents on Google Cloud (v0.2.0) — End-to-End Master Compendium & 12 Approved Diagrams"
subtitle: "Parts 1–4, 4-Layer Disaggregated Brain, 4-Engine Database Portability, 12 Approved Simplified-Header Diagrams, and Verified Multi-Cloud 10-SaaS Proofs"
series: "Multi-Tenant Agentic AI on Google Cloud"
canonical_architecture: "https://docs.cloud.google.com/architecture/multi-tenant-agentic-ai-system"
generated_by: "scripts/build_end_to_end_guide.py"
generated_on: "2026-12-10"
status: "PUBLISH_READY"
---

# Building Multi-Tenant AI Agents on Google Cloud (v0.2.0) — End-to-End Master Compendium & 12 Approved Diagrams

> **Anchor reference:** [Multi-tenant agentic AI system — Google Cloud Architecture Center](https://docs.cloud.google.com/architecture/multi-tenant-agentic-ai-system)
> **Scope:** The complete 4-part architecture series extending Google Cloud's Architecture Center reference into three production topologies for B2B ISVs on **Gemini Enterprise**, **Cloud Run**, and **ADK** — **Pattern A (Pooled)**, **Pattern B (Dedicated Silos)**, and **Pattern C (Hybrid Bridge)** — anchored on the **Cymbal CloudOps (`Priya`) / FinVault / RetailStream** case study, the **4-Layer Disaggregated Brain** (`Policy Gateways`, `The Brain`, `The Hands` [`Agent Sandboxes in Gemini`], and `The Vault`), and the **4-Engine Database Portability Matrix** (`AlloyDB`, `Cloud SQL`, `Spanner`, `BigQuery`).
> **Visual standard:** Every embedded figure in this master compendium uses the **12 Approved Simplified-Header `.svg` Diagrams** (`Slide 01/12` through `Slide 12/12`) with explicit `CONTROL`, `COMPUTE`, and `DATA` plane demarcation, synchronized 1:1 with the 4-part customer blog series ([`blogs/pattern-*.md & blogs/decision-guide-agentic-triad.md`](../blogs/pattern-a-pooled.md)) and internal engineering guides ([`docs/internal-guides/*-internal-guide.md`](internal-guides/pattern-a-pooled-internal-guide.md) + [`terminology-bible.md`](internal-guides/terminology-bible.md)).

## How to read this guide

| If you are… | Read… |
| :--- | :--- |
| An executive choosing a topology | §0.2–§0.3 (Patterns & Disaggregated Brain) → Part 4 (Decision Tree, Diagram 10) → Parts 1–3 summaries |
| A platform architect | §0 end to end, then L2 Physical Topologies (Diagrams 01, 03, 06, 08, 10, 11) + [`terminology-bible.md`](internal-guides/terminology-bible.md) |
| A security / compliance lead | Diagrams 02 (Token Wire), 04–05 (Mode A/B Pool Isolation), 07 (CMEK Kill-Switch `<60s` HTTP 423), and Appendix F (10-SaaS Verification) |
| An SRE / platform engineer standing it up | Companion internal guides (`docs/internal-guides/*-internal-guide.md`), Terraform starters (`main.tf`), and Diagram 09 (Live Cutover) |
| Someone editing the diagrams | Every diagram links directly to its live editable `.drawio` XML and crisp `.svg` vector asset under `diagrams/` |

---

## Table of contents

- [0. Program Foundations (applies to all 12 approved diagrams & Parts 1–4)](#0-program-foundations-applies-to-all-12-approved-diagrams--parts-15)
  - [0.1 Why multi-tenancy for autonomous agents differs from CRUD SaaS](#01-why-multi-tenancy-for-autonomous-agents-differs-from-crud-saas)
  - [0.2 The three production isolation patterns](#02-the-three-production-isolation-patterns)
  - [0.3 The v0.2.0 4-Layer Disaggregated Brain, 5-Hop Core & 4-Engine Portability](#03-the-v020-4-layer-disaggregated-brain-5-hop-core--4-engine-portability)
  - [0.4 Anchor B2B SaaS Case Study: Cymbal CloudOps & FinVault (`Priya`, SRE)](#04-anchor-b2b-saas-case-study-cymbal-cloudops--finvault-priya-sre)
  - [0.5 Master Map of All 12 Approved Simplified-Header Diagrams](#05-master-map-of-all-12-approved-simplified-header-diagrams)
  - [0.6 Verification & Regeneration Pipeline](#06-verification--regeneration-pipeline)
- [Part 1 Foundation — Reference Architecture, Taxonomy & Disaggregated Brain](#part-1--reference-architecture-taxonomy--disaggregated-brain-foundation)
  - [Diagram 01 (Slide 01/12) — Shared 5-Hop Multi-Tenant Agent Platform Architecture](#diagram-01-slide-0112--shared-5-hop-multi-tenant-agent-platform-architecture)
  - [Diagram 02 (Slide 02/12) — 5-Hop Cryptographic Request & Token Exchange Swimlane](#diagram-02-slide-0212--5-hop-cryptographic-request--token-exchange-swimlane)
- [Part 1 — Pattern A: The Pooled Architecture (Milestone 1, Week 4)](#part-2--pattern-a-the-pooled-architecture-milestone-1-week-4)
  - [Diagram 03 (Slide 03/12) — Pattern A: High-Density Pooled Multi-Tenant Architecture](#diagram-03-slide-0312--pattern-a-high-density-pooled-multi-tenant-architecture)
  - [Diagram 04 (Slide 04/12) — Pattern A Mode A — Stateless CoW Pre-Fork & 1-Turn Heap Wipe](#diagram-04-slide-0412--pattern-a-mode-a--stateless-cow-pre-fork--1-turn-heap-wipe)
  - [Diagram 05 (Slide 05/12) — Pattern A Mode B — Session-Sticky Sandbox & Tenant Latch](#diagram-05-slide-0512--pattern-a-mode-b--session-sticky-sandbox--tenant-latch)
- [Part 2 — Pattern B: Dedicated Sovereign Silos (Milestone 2, Week 7)](#part-3--pattern-b-dedicated-sovereign-silos-milestone-2-week-7)
  - [Diagram 06 (Slide 06/12) — Pattern B: Zero-Trust Sovereign Silos](#diagram-06-slide-0612--pattern-b-zero-trust-sovereign-silos)
  - [Diagram 07 (Slide 07/12) — Pattern B CMEK Kill-Switch & Immediate HTTP 423 Enforcement](#diagram-07-slide-0712--pattern-b-cmek-kill-switch--immediate-http-423-enforcement)
- [Part 3 — Pattern C: Hybrid Bridge & Zero-Downtime Tier Promotion (Milestone 3, Week 10)](#part-4--pattern-c-hybrid-bridge--zero-downtime-tier-promotion-milestone-3-week-10)
  - [Diagram 08 (Slide 08/12) — Pattern C: Dynamic Hybrid Hub-and-Spoke & Cross-Project /28 PSC](#diagram-08-slide-0812--pattern-c-dynamic-hybrid-hub-and-spoke--cross-project-28-psc)
  - [Diagram 09 (Slide 09/12) — Pattern C 3-Phase Zero-Downtime Tier Promotion & Cutover](#diagram-09-slide-0912--pattern-c-3-phase-zero-downtime-tier-promotion--cutover)
- [Part 4 — Topology Decision Guide, Multi-Agent Catalog & Multi-Cloud Federation (Capstone)](#part-5--topology-decision-guide-multi-agent-catalog--multi-cloud-federation-capstone)
  - [Diagram 10 (Slide 10/12) — Executive Architecture Pattern Selector & Multi-Tenant Agentic Triad](#diagram-10-slide-1012--executive-architecture-pattern-selector--multi-tenant-agentic-triad)
  - [Diagram 11 (Slide 11/12) — Multi-Cloud Federation: Google Cloud Plane <-> AWS Bedrock AgentCore & 10 SaaS](#diagram-11-slide-1112--multi-cloud-federation-google-cloud-plane---aws-bedrock-agentcore--10-saas)
  - [Diagram 12 (Slide 12/12) — Shared + Private Agents, Dynamic GCS Skills & Zero-PII FinOps OTel](#diagram-12-slide-1212--shared--private-agents-dynamic-gcs-skills--zero-pii-finops-otel)
- [Appendix A — Approved 12-Slide Simplified-Header Diagram Index](#appendix-a--approved-12-slide-simplified-header-diagram-index)
- [Appendix B — Editable v0.2.0 Slide Decks, Internal Guides & Series Deliverables](#appendix-b--editable-v020-slide-decks-internal-guides--series-deliverables)
  - [B.1 Canonical Option A Unified Master Decks (`[12, 12, 12, 12]` = 48 total slides across Parts 1–4)](#b1-canonical-v020-lean-visual-decks-12-12-9-11-11--55-total-slides--executive-narrative-decks-13-13-12-12-12--62-total-slides)
  - [B.2 Tier-2 3-Act Blueprint & Master Synthesis Decks](#b2-tier-2-3-act-blueprint--master-synthesis-decks)
- [Appendix C — Glossary](#appendix-c--glossary)
- [Appendix D — Verification Status & Agentic Evaluation Certification](#appendix-d--verification-status--agentic-evaluation-certification)
- [Appendix E — Complete End-to-End Agentic & Technical Flows (12 Approved Diagrams, Parts 1–4)](#appendix-e--complete-end-to-end-agentic--technical-flows-12-approved-diagrams-parts-15)
- [Appendix F — Live Multi-Cloud (Google Cloud + AWS Bedrock AgentCore MCP) 10-SaaS Commercial Verification Matrix](#appendix-f--live-multi-cloud-google-cloud--aws-bedrock-agentcore-mcp-10-saas-commercial-verification-matrix)

---

## 0. Program Foundations (applies to all 12 approved diagrams & Parts 1–4)

### 0.1 Why multi-tenancy for autonomous agents differs from CRUD SaaS

Autonomous agents introduce four isolation surfaces that stateless CRUD web apps never had: **multi-turn reasoning state** whose intermediate memory must stay cryptographically tenant-scoped, **dynamic MCP tool invocations** reaching into third-party SaaS APIs with delegated 2LO/3LO credentials, **shared LLM prompt prefix caches** (`89.1%` net input token reduction when safely partitioned), and **tenant-authored private agents** running inside the ISV's managed runtime.

### 0.2 The three production isolation patterns

| Dimension | **Pattern A — Pooled (Part 1)** | **Pattern B — Dedicated Silos (Part 2)** | **Pattern C — Hybrid Bridge (Part 3)** |
| :--- | :--- | :--- | :--- |
| **Isolation model** | Shared GCP project & runtime pools; logical + cryptographic isolation via Disaggregated Brain | Dedicated GCP project, VPC-SC perimeter, IAM PAB & Cloud KMS HSM CMEK per tenant | Unified control plane routing Standard pool + `/28` PSC Enterprise spokes |
| **Compute plane** | Shared Cloud Run Gen2 / `Agent Sandboxes in Gemini` (Mode A CoW wipe & Mode B sticky latch) | Dedicated Cloud Run / `Agent Sandboxes in Gemini` or air-gapped **Gemma 3 (27B)** on private GKE | Shared Pool for 950 Standard tenants + Private Service Connect spokes for 50 Enterprise tenants |
| **Data & memory** | Shared `Memory Bank` (`memoryScope` CEL) + AlloyDB / Cloud SQL / Spanner / BigQuery RLS | Dedicated CMEK `Memory Bank`, AlloyDB, Memorystore for Redis & BigQuery with `<60s` kill-switch (`HTTP 423`) | Shared RLS Pool + live zero-downtime migration (atomic CAS cutover) to dedicated CMEK spokes |
| **Operational profile** | **High Density (Shared Pool)** · 89.1% net input token savings via 32k shared prefix cache | **Dedicated Enclave (Sovereign Silo)** · dedicated quotas, regional residency & zero noisy neighbors | **Tiered Portfolio (Hybrid Bridge)** · pooled efficiency for Standard + sovereign SLA for Enterprise |
| **Verification** | **Part 1** (`10/10` breach defense PASS) | **Part 2** (`6/6` sovereign tests PASS) | **Part 3** (`4/4` live migration tests PASS) |

### 0.3 The v0.2.0 4-Layer Disaggregated Brain, 5-Hop Core & 4-Engine Portability

Every turn across Patterns A, B, and C separates execution into four operational layers (`Policy Gateways`, `The Brain`, `The Hands` [`Agent Sandboxes in Gemini`], and `The Vault` [Out-of-Process Credential Broker]), backed by the reusable governance modules in [`core-cymbal-agent/governance/`](../core-cymbal-agent/governance/hop1_edge_identity_pep.py) and portable across all four Google Cloud database engines (`AlloyDB`, `Cloud SQL`, `Spanner`, and `BigQuery` via `FORCE ROW LEVEL SECURITY` / `SESSION_USER()` Row Access Policies):

| Stage / Hop | Module | Control Enforced | Fail-Closed Signal |
| :--- | :--- | :--- | :--- |
| **1. Identity (`Policy Gateways` & `The Vault`)** | [`hop1_edge_identity_pep.py`](../core-cymbal-agent/governance/hop1_edge_identity_pep.py) | Cloud Armor / External ALB strips caller-forged `X-Tenant-Id`; RFC 8693 3LO OAuth + RFC 9449 DPoP (cached public JWKS) enforces Three-Layer Lock (`Tenant ∩ User ∩ Agent`) | `HTTP 401` / `403` |
| **2A. Catalog Pruning (`Policy Gateways`)** | [`hop2_registry_pdp_callbacks.py`](../core-cymbal-agent/governance/hop2_registry_pdp_callbacks.py) | Agent Registry tenant labels + ADK `before_agent_callback` dynamic tool pruning (`-94%` tool schema tokens) | Hidden agent / `HTTP 403` |
| **2B & 3. Compute & Session (`The Brain`, `The Hands` & `Memory Bank`)** | [`hop3_compute_finops_bulkhead.py`](../core-cymbal-agent/governance/hop3_compute_finops_bulkhead.py) | `Agent Sandboxes in Gemini`, Firestore checkpoints, `Memory Bank` exact scopes + Cloud IAM `memoryScope` CEL, Memorystore for Redis Tier RPM/TPM caps, Gemini prefix cache | Clamped budget / `HTTP 429` |
| **4A. AI Guardrails (`Model Armor`)** | [`hop4_model_armor_guardrails.py`](../core-cymbal-agent/governance/hop4_model_armor_guardrails.py) | Inline `Model Armor` prompt & egress screening (inline), tenant semantic NLC enforcement, SDP PII/PHI redaction | `HTTP 422` / Redacted |
| **4B. Governed Data (`4-Engine Portability`)** | [`hop5_data_rls_and_otel.py`](../core-cymbal-agent/governance/hop5_data_rls_and_otel.py) | AlloyDB / Cloud SQL `set_config('app.current_tenant_id', ..., true)` (`FORCE RLS`), Spanner FGAC, BigQuery `SESSION_USER()` RLS, 2LO/3LO MCP broker, zero-PII BigQuery OTel | `0` foreign rows / `HTTP 423` (CMEK) |

### 0.4 Anchor B2B SaaS Case Study: Cymbal CloudOps & FinVault (`Priya`, SRE)

- **ISV Operator (`Cymbal CloudOps`)**: Publishes the *Shared Incident Diagnostic Agent* powered by Gemini 2.5 Flash with 32k shared prefix caching (`89.1%` net input savings), dynamic Firestore/Memorystore for Redis tenant configuration, and 2LO core telemetry.
- **Enterprise Regulated Tenant (`FinVault` · Lead SRE `Priya`)**: Okta / Google Workspace OIDC identity, Workspace + Jira 3LO tools, `HIGH` `thinkingLevel` (`8,000 maxOutputTokens`) / `600 RPM`, OCC/FDIC semantic NLCs, CMEK encryption, and private self-service `Regulatory Compliance Agent` ([`finvault_compliance_agent.py`](../core-cymbal-agent/agents/finvault_compliance_agent.py)).
- **Standard Commercial Tenant (`RetailStream`)**: Microsoft Entra ID OIDC federation, SharePoint + ServiceNow 3LO tools, `MEDIUM` `thinkingLevel` (`4,000 maxOutputTokens`) / `120 RPM`, PCI PAN redaction, and strict isolation from FinVault's `Regulatory Compliance Agent` (`HTTP 403`).

### 0.5 Master Map of All 12 Approved Simplified-Header Diagrams

| Slide | Diagram ID | Workstream & Deliverable | Type | Live Files |
| :--- | :--- | :--- | :--- | :--- |
| **01** | `pattern-a-5hop-governance-baseline` | `WS1` `1.1 / 1.3` | L2 Physical Topology (Simplified Header) | [`SVG`](../diagrams/pattern-a-5hop-governance-baseline.svg) • [`.drawio`](../diagrams/pattern-a-5hop-governance-baseline.drawio) |
| **02** | `pattern-a-5hop-process-swimlane` | `WS1` `1.3` | L3 Chronological Sequence Swimlane | [`SVG`](../diagrams/pattern-a-5hop-process-swimlane.svg) • [`.drawio`](../diagrams/pattern-a-5hop-process-swimlane.drawio) |
| **03** | `pattern-a-pooled` | `WS2` `2.1 / 2.6` | L2 Physical Topology (Simplified Header) | [`SVG`](../diagrams/pattern-a-pooled.svg) • [`.drawio`](../diagrams/pattern-a-pooled.drawio) |
| **04** | `pattern-a-cow-prefork-swimlane` | `WS2` `2.3 / 2.5` | L3 Chronological Sequence Swimlane | [`SVG`](../diagrams/pattern-a-cow-prefork-swimlane.svg) • [`.drawio`](../diagrams/pattern-a-cow-prefork-swimlane.drawio) |
| **05** | `pattern-a-session-sandbox-swimlane` | `WS2` `2.3 / 2.5` | L3 Chronological Sequence Swimlane | [`SVG`](../diagrams/pattern-a-session-sandbox-swimlane.svg) • [`.drawio`](../diagrams/pattern-a-session-sandbox-swimlane.drawio) |
| **06** | `pattern-b-sovereign-silo` | `WS3` `3.1 / 3.2 / 3.6` | L2 Physical Topology (Simplified Header) | [`SVG`](../diagrams/pattern-b-sovereign-silo.svg) • [`.drawio`](../diagrams/pattern-b-sovereign-silo.drawio) |
| **07** | `pattern-b-cmek-killswitch-swimlane` | `WS3` `3.5` | L3 Chronological Sequence Swimlane | [`SVG`](../diagrams/pattern-b-cmek-killswitch-swimlane.svg) • [`.drawio`](../diagrams/pattern-b-cmek-killswitch-swimlane.drawio) |
| **08** | `pattern-c-hybrid-psc` | `WS4` `4.1 / 4.2 / 4.6` | L2 Physical Topology (Simplified Header) | [`SVG`](../diagrams/pattern-c-hybrid-psc.svg) • [`.drawio`](../diagrams/pattern-c-hybrid-psc.drawio) |
| **09** | `pattern-c-live-tier-promotion-swimlane` | `WS4` `4.5` | L3 Chronological Sequence Swimlane | [`SVG`](../diagrams/pattern-c-live-tier-promotion-swimlane.svg) • [`.drawio`](../diagrams/pattern-c-live-tier-promotion-swimlane.drawio) |
| **10** | `decision-guide-pattern-selector` | `WS5` `5.1 / 5.2` | Executive Decision Matrix (Simplified Header) | [`SVG`](../diagrams/decision-guide-pattern-selector.svg) • [`.drawio`](../diagrams/decision-guide-pattern-selector.drawio) |
| **11** | `saas10-multicloud-a2a-mcp-bridge` | `WS5` `Multi-Cloud` | Multi-Cloud Cross-Plane Topology (Simplified Header) | [`SVG`](../diagrams/saas10-multicloud-a2a-mcp-bridge.svg) • [`.drawio`](../diagrams/saas10-multicloud-a2a-mcp-bridge.drawio) |
| **12** | `decision-guide-dynamic-skill-delegation-swimlane` | `WS5` `5.2` | L3 Chronological Sequence Swimlane | [`SVG`](../diagrams/decision-guide-dynamic-skill-delegation-swimlane.svg) • [`.drawio`](../diagrams/decision-guide-dynamic-skill-delegation-swimlane.drawio) |

### 0.6 Verification & Regeneration Pipeline

```bash
python3 -B scripts/build_end_to_end_guide.py      # regenerate this compendium
python3 -B scripts/run_deep_forensic_audit.py     # 13/13 Forensic Gates • 107/107 Assertions
python3 -B -m unittest discover -s tests -p "test_*.py" -v
python3 -B scripts/run_agentic_eval_framework.py --mode full
```

---

## Part 1 Foundation — Reference Architecture, Taxonomy & Disaggregated Brain

- **Canonical v0.2.0 Customer Blog & Internal Guide:** [`pattern-a-pooled.md`](../blogs/pattern-a-pooled.md) • [`pattern-a-pooled-internal-guide.md`](internal-guides/pattern-a-pooled-internal-guide.md)
- **Objective & Outcome:** Define the 4-Layer Disaggregated Brain (`Policy Gateways`, `The Brain`, `The Hands`, `The Vault`) decoupling the invariant governance core from per-tenant data-plane topology, align the Cloud Architecture Center reference update, and catalog compensating controls for `GAP-01`..`GAP-05`.
- **Deliverables Map:**
  - [`1.1-architecture-taxonomy-and-diagrams.md`](../pattern-a-pooled/architecture-taxonomy-and-5hop-baseline.md) — Pattern A / B / C taxonomy & boundary matrix
  - [`1.2-product-team-review-pack.md`](../pattern-a-pooled/product-team-review-pack.md) — Gemini Enterprise & ADK product review pack
  - [`1.3-cloud-architecture-center-doc-update-pr.md`](../pattern-a-pooled/cloud-architecture-center-doc-update-pr.md) — Architecture Center canonical reference PR
  - [`1.4-eap-and-product-gap-tracker.md`](../pattern-a-pooled/eap-and-product-gap-tracker.md) — EAP product gaps (`GAP-01`..`GAP-05`) & compensating controls
  - [`core-cymbal-agent/runtime_pipeline.py`](../core-cymbal-agent/runtime_pipeline.py) — Shared 80% Python governance core

### Diagram 01 (Slide 01/12) — Shared 5-Hop Multi-Tenant Agent Platform Architecture

| Property | Value |
| :--- | :--- |
| **Diagram ID** | `pattern-a-5hop-governance-baseline` |
| **Workstream & Deliverable** | `WS1` • Deliverable `1.1 / 1.3` |
| **Diagram Type** | L2 Physical Topology (Simplified Header) |
| **Plane Demarcation** | CONTROL (Hops 1, 2, 4 + Memorystore for Redis caps + OTel) • COMPUTE (Front End + Hop 3 ADK gVisor + Gemini prefix cache) • DATA (Memorystore for Redis sessions + Hop 5 Pool / PSC / Silo stores) |
| **Editable Sources** | [`SVG`](../diagrams/pattern-a-5hop-governance-baseline.svg) • [`.drawio`](../diagrams/pattern-a-5hop-governance-baseline.drawio) (`94` vertices • `23` edges) |
| **Companion Slide Deck** | [`pattern-a-pooled-11slide-master-deck.pptx`](../slides/pattern-a-pooled-11slide-master-deck.pptx) |
| **Grounded Implementation** | [`runtime_pipeline.py`](../core-cymbal-agent/runtime_pipeline.py) • [`hop1_edge_identity_pep.py`](../core-cymbal-agent/governance/hop1_edge_identity_pep.py) • [`hop2_registry_pdp_callbacks.py`](../core-cymbal-agent/governance/hop2_registry_pdp_callbacks.py) • [`hop3_compute_finops_bulkhead.py`](../core-cymbal-agent/governance/hop3_compute_finops_bulkhead.py) • [`hop4_model_armor_guardrails.py`](../core-cymbal-agent/governance/hop4_model_armor_guardrails.py) • [`hop5_data_rls_and_otel.py`](../core-cymbal-agent/governance/hop5_data_rls_and_otel.py) |

![Diagram 01 (Slide 01/12) — Shared 5-Hop Multi-Tenant Agent Platform Architecture](../diagrams/pattern-a-5hop-governance-baseline.svg)

*Figure 01. Shared 5-Hop Multi-Tenant Agent Platform Architecture (`diagrams/pattern-a-5hop-governance-baseline.svg`).*

- **Architectural question answered:** *How does one 80% reusable 5-Hop agentic core serve Pooled, Hybrid, and Sovereign tenants without duplicating application code?*
- **Executive & technical summary:** Maps Caller Tiers into the shared 80% 5-Hop Control & Compute Plane (Edge PEP/STS, Agent Gateway, Agent Registry PDP, ADK Runtime gVisor, Model Armor DLP, Memorystore for Redis bulkheads) while isolating only the 20% Hop 5 target perimeter (AlloyDB FORCE RLS pool, /28 PSC spokes, or dedicated HSM CMEK silo project).

| Stage | End-to-End Execution Contract |
| :--- | :--- |
| **1. Edge PEP & STS** | Cloud Armor + External ALB strip forged X-Tenant-Id; IAM STS validates OIDC/DPoP (cached public JWKS) and mints ECDSA P-256 STS JWT. |
| **2. Registry PDP & Bulkhead** | Client-to-Agent Gateway filters Agent Registry catalog (-94% tool tokens), locks Memorystore for Redis namespace {tenant}:{user}, and enforces Tier RPM/TPM caps. |
| **3. Inference & DLP** | ADK Runtime reuses immutable 32k shared prompt prefix (89.1% net savings) under inline Model Armor DLP (inline). |
| **4. Hop 5 Routing & Audit** | Agent-to-Target Gateway routes to Pool RLS, /28 PSC Spoke, or Sovereign Silo with zero-PII BigQuery OTel chargeback. |

### Diagram 02 (Slide 02/12) — 5-Hop Cryptographic Request & Token Exchange Swimlane

| Property | Value |
| :--- | :--- |
| **Diagram ID** | `pattern-a-5hop-process-swimlane` |
| **Workstream & Deliverable** | `WS1` • Deliverable `1.3` |
| **Diagram Type** | L3 Chronological Sequence Swimlane |
| **Plane Demarcation** | CONTROL (Hop 1 STS, Hop 2 Agent Registry, Hop 3 RPM cap, Hop 4 Model Armor) • COMPUTE (LLM Gemini prefix cache + MCP dispatch) • DATA (Memorystore for Redis cache:{tenant}:* + AlloyDB FORCE RLS) |
| **Editable Sources** | [`SVG`](../diagrams/pattern-a-5hop-process-swimlane.svg) • [`.drawio`](../diagrams/pattern-a-5hop-process-swimlane.drawio) (`79` vertices • `12` edges) |
| **Companion Slide Deck** | [`pattern-a-pooled-11slide-master-deck.pptx`](../slides/pattern-a-pooled-11slide-master-deck.pptx) |
| **Grounded Implementation** | [`runtime_pipeline.py`](../core-cymbal-agent/runtime_pipeline.py) • [`hop1_edge_identity_pep.py`](../core-cymbal-agent/governance/hop1_edge_identity_pep.py) |

![Diagram 02 (Slide 02/12) — 5-Hop Cryptographic Request & Token Exchange Swimlane](../diagrams/pattern-a-5hop-process-swimlane.svg)

*Figure 02. 5-Hop Cryptographic Request & Token Exchange Swimlane (`diagrams/pattern-a-5hop-process-swimlane.svg`).*

- **Architectural question answered:** *What exact wire-level handshakes and fail-closed circuit breakers occur on every single agent turn?*
- **Executive & technical summary:** Chronological 6-step turn trace across Caller, Hop 1 Edge/STS, Hops 2-3 Agent Registry/Memorystore for Redis, Hop 4 Model Armor/LLM, and Hop 5 MCP/AlloyDB, highlighting deterministic HTTP 401/403/422/423/429 circuit breakers.

| Stage | End-to-End Execution Contract |
| :--- | :--- |
| **1. OIDC + DPoP Proof** | Tenant caller submits signed HTTPS + DPoP JWT; untrusted tenant headers are stripped unconditionally. |
| **2. 5-Min ECDSA P-256 STS** | Hop 1 validates 3LO OAuth + 0.4ms JTI replay cache and mints immutable signed TenantContext. |
| **3. ARD Filter + Memorystore for Redis Cap** | Hop 2 prunes unauthorized tools; Hop 3 enforces tenant RPM/token caps and single-flight cache lock. |
| **4. Model Armor + 32k Cache** | Hop 4 screens prompt (inline) and hits shared Gemini prefix cache (0.10x cached token rate). |
| **5. SET LOCAL RLS + 3LO** | Hop 5 binds set_config('app.current_tenant_id', ..., true) inside AlloyDB and attaches user-scoped 3LO MCP token. |
| **6. Zero Foreign Rows + OTel** | Parameterized SQL returns tenant-scoped rows only and emits zero-PII SHA-256 OTel telemetry. |


---

## Part 1 — Pattern A: The Pooled Architecture (Milestone 1, Week 4)

- **Canonical v0.2.0 Customer Blog & Internal Guide:** [`pattern-a-pooled.md`](../blogs/pattern-a-pooled.md) • [`pattern-a-pooled-internal-guide.md`](internal-guides/pattern-a-pooled-internal-guide.md)
- **Objective & Outcome:** Run 1,000+ competing B2B SaaS tenants inside one shared Google Cloud project (`cymbal-pooled-prod`) with up to `90%` cached input token discounts via immutable `>=4k` prefix caching on supported Gemini models, Disaggregated Brain & Hands compute isolation (Stateless CoW per-turn pre-fork on Cloud Run Gen2 microVM + per-session `Agent Sandboxes` gVisor latch), shared-role AlloyDB `FORCE ROW LEVEL SECURITY` (portable to Cloud SQL, Spanner views, and BigQuery lookup-table RAP), **AI Gateway (Apigee / LiteLLM) → Model Garden**, and **10/10 red-team breach simulations blocked**.
- **Deliverables Map:**
  - [`2.1-case-study-and-solution-architecture.md`](../pattern-a-pooled/case-study-and-solution-architecture.md) — Pattern A pooled architecture specification
  - [`2.2-demo-env-and-3p-auth-sandbox.md`](../pattern-a-pooled/demo-env-and-3p-auth-sandbox.md) — Federated OIDC (Google + Entra ID) & 2LO/3LO sandbox
  - [`pattern_a_pooled_service.py`](../pattern-a-pooled/solution-implementation/pattern_a_pooled_service.py) & [`pooled_gateway_and_rls.sql`](../pattern-a-pooled/solution-implementation/pooled_gateway_and_rls.sql) — Runtime + AlloyDB `FORCE RLS`
  - [`2.4-product-gaps-prioritization.md`](../pattern-a-pooled/product-gaps-prioritization.md) — Pattern A gap prioritization
  - [`run_breach_simulations.py`](../pattern-a-pooled/breach-simulation-suite/run_breach_simulations.py) — 10-point cross-tenant red-team breach suite (`10/10 PASS`)
  - [`2.6-terraform-starter/main.tf`](../pattern-a-pooled/terraform-starter/main.tf) — 1-click Terraform starter
  - [`codelab-90min-breach-sim.md`](../pattern-a-pooled/codelab-and-workshop/codelab-90min-breach-sim.md) & [`2.9-go-demos-and-video-script.md`](../pattern-a-pooled/demos-and-video-script.md)

### Diagram 03 (Slide 03/12) — Pattern A: High-Density Pooled Multi-Tenant Architecture

| Property | Value |
| :--- | :--- |
| **Diagram ID** | `pattern-a-pooled` |
| **Workstream & Deliverable** | `WS2` • Deliverable `2.1 / 2.6` |
| **Diagram Type** | L2 Physical Topology (Simplified Header) |
| **Plane Demarcation** | CONTROL (BYO IdP sidecar, API Ingress Gateway, Inline SaaS Service Endpoint PDP, Out-of-Band Admin Control Plane, Optional CTA, Egress Agent Gateway, AI Gateway, Auth Vault & Redis) • COMPUTE (Front End upstream of API Ingress, Cloud Run Gen2 microVM Brain + per-session gVisor Agent Sandboxes, Pooled MCP & Model Garden) • DATA (App-layer AEAD Cloud Firestore sessions, IAM CEL Memory Bank, GCS Skills & Shared-Role AlloyDB FORCE RLS) |
| **Editable Sources** | [`SVG`](../diagrams/pattern-a-pooled.svg) • [`.drawio`](../diagrams/pattern-a-pooled.drawio) (`92` vertices • `23` edges) |
| **Companion Slide Deck** | [`pattern-a-pooled-11slide-master-deck.pptx`](../slides/pattern-a-pooled-11slide-master-deck.pptx) |
| **Grounded Implementation** | [`pattern_a_pooled_service.py`](../pattern-a-pooled/solution-implementation/pattern_a_pooled_service.py) • [`pooled_gateway_and_rls.sql`](../pattern-a-pooled/solution-implementation/pooled_gateway_and_rls.sql) • [`run_breach_simulations.py`](../pattern-a-pooled/breach-simulation-suite/run_breach_simulations.py) • [`main.tf`](../pattern-a-pooled/terraform-starter/main.tf) |

![Diagram 03 (Slide 03/12) — Pattern A: High-Density Pooled Multi-Tenant Architecture](../diagrams/pattern-a-pooled.svg)

*Figure 03. Pattern A: High-Density Pooled Multi-Tenant Architecture (`diagrams/pattern-a-pooled.svg`).*

- **Architectural question answered:** *How do 1,000+ competing B2B SaaS tenants safely share one GCP project while achieving up to 90% cached input token discounts on supported Gemini models?*
- **Executive & technical summary:** Unifies competing commercial tenants (FinVault Bank and RetailStream Corp) inside one shared Google Cloud project with upstream Front End → API Ingress Gateway (invoking Customer BYO IdP Federation as a sidecar), Inline SaaS Service Endpoint PDP fed out-of-band by an Admin Control Plane, Disaggregated Brain (Cloud Run Gen2 microVM) & Hands (zero-credential per-session gVisor Agent Sandboxes), Memorystore for Redis token-bucket bulkheads, AI Gateway (Apigee / LiteLLM) → Model Garden, and shared-role AlloyDB FORCE ROW LEVEL SECURITY.

| Stage | End-to-End Execution Contract |
| :--- | :--- |
| **1. Shared Ingress & BYO IdP** | Browser users enter via Front End → API Ingress Gateway (headless APIs call API Ingress directly); middleware strips spoofed headers, invokes BYO IdP JWKS as a sidecar, and checks DPoP proofs before the inline SaaS Service Endpoint PDP signs KMS `ctx+jwt`. |
| **2. Bulkhead, Egress & AI Gateway** | Mandatory Egress Agent Gateway enforces Agent Registry CEL rules, per-tenant Memorystore for Redis RPM/TPM ceilings, Model Armor, and Cloud DLP, dispatching LLM traffic via AI Gateway (Apigee / LiteLLM) to Model Garden (with `>=4k` immutable prefix caching on supported Gemini models). |
| **3. Kernel RLS Enforcement** | Every pooled SQL transaction runs under a shared non-bypass PgBouncer role executing `set_config('app.current_tenant_id', ..., true)` under `FORCE ROW LEVEL SECURITY` (`0` foreign rows; portable to Spanner FGAC views and BigQuery lookup-table RAP). |
| **4. 10/10 Breach Defense** | Automated red-team suite verifies 10/10 cross-tenant spoofing, prompt injection, cache poisoning, and tool escape attempts fail closed. |

### Diagram 04 (Slide 04/12) — Pattern A Stateless CoW Pre-Fork & Per-Turn Worker Reclamation

| Property | Value |
| :--- | :--- |
| **Diagram ID** | `pattern-a-cow-prefork-swimlane` |
| **Workstream & Deliverable** | `WS2` • Deliverable `2.3 / 2.5` |
| **Diagram Type** | L3 Chronological Sequence Swimlane |
| **Plane Demarcation** | CONTROL (API Ingress + STS/CAB broker) • COMPUTE (Cloud Run Gen2 microVM CoW pre-fork worker, `post_fork()` clients, 1-turn lifecycle + 1-shot gVisor tool sandbox) • DATA (Unlink `TMPDIR` + `exit(0)` OS reclamation + Firestore/Redis/AlloyDB persisted state) |
| **Editable Sources** | [`SVG`](../diagrams/pattern-a-cow-prefork-swimlane.svg) • [`.drawio`](../diagrams/pattern-a-cow-prefork-swimlane.drawio) (`77` vertices • `12` edges) |
| **Companion Slide Deck** | [`pattern-a-pooled-11slide-master-deck.pptx`](../slides/pattern-a-pooled-11slide-master-deck.pptx) |
| **Grounded Implementation** | [`pattern_a_pooled_service.py`](../pattern-a-pooled/solution-implementation/pattern_a_pooled_service.py) |

![Diagram 04 (Slide 04/12) — Pattern A Stateless CoW Pre-Fork & Per-Turn Worker Reclamation](../diagrams/pattern-a-cow-prefork-swimlane.svg)

*Figure 04. Pattern A Stateless CoW Pre-Fork & Per-Turn Worker Reclamation (`diagrams/pattern-a-cow-prefork-swimlane.svg`).*

- **Architectural question answered:** *How does stateless CoW pre-forking eliminate cross-tenant heap/memory residue in shared serverless workers?*
- **Executive & technical summary:** Traces Copy-on-Write pre-forked worker dispatch (`post_fork()` gRPC/TLS client init) with `concurrency=1` and `--max-requests=1` hard exit so each worker executes exactly one tenant turn before unlinking its private `TMPDIR` and returning RAM to the OS via `exit(0)`.

| Stage | End-to-End Execution Contract |
| :--- | :--- |
| **1. Pre-Fork Warm Pool** | Cloud Run Gen2 microVM maintains warm CoW-initialized workers with read-only runtime imports (gRPC/TLS pools opened in `post_fork()`). |
| **2. Single-Turn Bind** | Dispatcher routes exactly 1 authenticated turn (`concurrency=1`) with signed KMS `ctx+jwt`. |
| **3. Isolated Execution** | Turn reads tenant-scoped Firestore/Memorystore for Redis/AlloyDB state, dispatches untrusted code to 1-shot gVisor sandboxes, and calls Model Garden via AI Gateway. |
| **4. Deterministic Reclamation** | Upon HTTP 200 response, worker unlinks `TMPDIR` and exits immediately (`--max-requests=1`, `exit(0)`), returning memory to the OS with zero heap carry-over. |

### Diagram 05 (Slide 05/12) — Pattern A Per-Session gVisor Sandbox & Tenant Latch

| Property | Value |
| :--- | :--- |
| **Diagram ID** | `pattern-a-session-sandbox-swimlane` |
| **Workstream & Deliverable** | `WS2` • Deliverable `2.3 / 2.5` |
| **Diagram Type** | L3 Chronological Sequence Swimlane |
| **Plane Demarcation** | CONTROL (Immutable tenant latch guard + STS verification) • COMPUTE (Zero-credential per-session gVisor sandbox) • DATA (Tenant-latched ephemeral workspace + scoped Firestore/Redis checkpoints) |
| **Editable Sources** | [`SVG`](../diagrams/pattern-a-session-sandbox-swimlane.svg) • [`.drawio`](../diagrams/pattern-a-session-sandbox-swimlane.drawio) (`78` vertices • `12` edges) |
| **Companion Slide Deck** | [`pattern-a-pooled-11slide-master-deck.pptx`](../slides/pattern-a-pooled-11slide-master-deck.pptx) |
| **Grounded Implementation** | [`pattern_a_pooled_service.py`](../pattern-a-pooled/solution-implementation/pattern_a_pooled_service.py) • [`run_breach_simulations.py`](../pattern-a-pooled/breach-simulation-suite/run_breach_simulations.py) |

![Diagram 05 (Slide 05/12) — Pattern A Per-Session gVisor Sandbox & Tenant Latch](../diagrams/pattern-a-session-sandbox-swimlane.svg)

*Figure 05. Pattern A Per-Session gVisor Sandbox & Tenant Latch (`diagrams/pattern-a-session-sandbox-swimlane.svg`).*

- **Architectural question answered:** *How do per-session gVisor sandboxes support multi-turn stateful code execution without cross-tenant reuse or standing credentials?*
- **Executive & technical summary:** Traces write-once immutable tenant latching on a zero-credential gVisor sandbox container so a second tenant attempting to bind the same session sandbox fails closed with HTTP 403 before execution and pods are one-way deleted on close or idle TTL.

| Stage | End-to-End Execution Contract |
| :--- | :--- |
| **1. First-Turn Tenant Latch** | Sandbox binds write-once immutable `temp:tenant_id` from signed KMS `ctx+jwt` on session creation with zero standing credentials. |
| **2. Multi-Turn Sticky Reuse** | Subsequent turns from the same `tenant_id` reuse warm sandbox state for low-latency tool loops. |
| **3. Cross-Tenant Rejection** | Any request presenting a mismatched `tenant_id` triggers immediate HTTP 403 latch violation. |
| **4. Idle TTL Teardown** | Idle timeout or explicit session close one-way destroys the sandbox pod (`deletePolicy: Delete`) and unlinks the Redis session lease. |


---

## Part 2 — Pattern B: Dedicated Sovereign Silos (Milestone 2, Week 7)

- **Canonical v0.2.0 Customer Blog & Internal Guide:** [`pattern-b-sovereign-silo.md`](../blogs/pattern-b-sovereign-silo.md) • [`pattern-b-sovereign-silo-internal-guide.md`](internal-guides/pattern-b-sovereign-silo-internal-guide.md)
- **Objective & Outcome:** Deploy the identical Disaggregated Brain inside dedicated per-tenant Google Cloud projects protected by VPC Service Controls, IAM Principal Access Boundaries (PAB), customer-controlled Cloud KMS HSM CMEK kill-switches (`<60s` total revocation SLA, `41.2s` measured, `HTTP 423 Locked`), optional air-gapped Gemma 3 (27B) on private GKE, and **6/6 sovereign exfiltration & revocation tests PASS**.
- **Deliverables Map:**
  - [`3.1-case-study-and-solution-architecture.md`](../pattern-b-sovereign-silo/case-study-and-solution-architecture.md) — Sovereign silo blueprint
  - [`3.2-multi-project-silo-and-cmek-setup.md`](../pattern-b-sovereign-silo/multi-project-silo-and-cmek-setup.md) — Multi-project VPC-SC & KMS provisioning runbook
  - [`pattern_b_siloed_service.py`](../pattern-b-sovereign-silo/solution-implementation/pattern_b_siloed_service.py) & [`gke_gemma3_airgapped_manifest.yaml`](../pattern-b-sovereign-silo/solution-implementation/gke_gemma3_airgapped_manifest.yaml)
  - [`3.4-product-collaboration-vpc-sc-signoff.md`](../pattern-b-sovereign-silo/product-collaboration-vpc-sc-signoff.md) — VPC-SC & PAB sign-off notes
  - [`run_silo_security_tests.py`](../pattern-b-sovereign-silo/exfiltration-and-cmek-revocation-tests/run_silo_security_tests.py) — 6-point sovereign security & CMEK kill-switch suite (`6/6 PASS`)
  - [`3.6-terraform-silo-blueprint/main.tf`](../pattern-b-sovereign-silo/terraform-silo-blueprint/main.tf) — Sovereign silo Terraform module
  - [`codelab-90min-regulated-airgapped.md`](../pattern-b-sovereign-silo/codelab-and-workshop/codelab-90min-regulated-airgapped.md) & [`3.9-go-demos-and-video-script.md`](../pattern-b-sovereign-silo/demos-and-video-script.md)

### Diagram 06 (Slide 06/12) — Pattern B: Zero-Trust Sovereign Silos

| Property | Value |
| :--- | :--- |
| **Diagram ID** | `pattern-b-sovereign-silo` |
| **Workstream & Deliverable** | `WS3` • Deliverable `3.1 / 3.2 / 3.6` |
| **Diagram Type** | L2 Physical Topology (Simplified Header) |
| **Plane Demarcation** | CONTROL (Per-silo IAM PAB, VPC-SC perimeter, Cloud KMS HSM CMEK) • COMPUTE (Dedicated Cloud Run / Private GKE Gemma 3 27B) • DATA (Dedicated CMEK AlloyDB, Memorystore for Redis & BigQuery per tenant) |
| **Editable Sources** | [`SVG`](../diagrams/pattern-b-sovereign-silo.svg) • [`.drawio`](../diagrams/pattern-b-sovereign-silo.drawio) (`95` vertices • `19` edges) |
| **Companion Slide Deck** | [`pattern-b-sovereign-silo-13slide-master-deck.pptx`](../slides/pattern-b-sovereign-silo-13slide-master-deck.pptx) |
| **Grounded Implementation** | [`pattern_b_siloed_service.py`](../pattern-b-sovereign-silo/solution-implementation/pattern_b_siloed_service.py) • [`gke_gemma3_airgapped_manifest.yaml`](../pattern-b-sovereign-silo/solution-implementation/gke_gemma3_airgapped_manifest.yaml) • [`run_silo_security_tests.py`](../pattern-b-sovereign-silo/exfiltration-and-cmek-revocation-tests/run_silo_security_tests.py) • [`main.tf`](../pattern-b-sovereign-silo/terraform-silo-blueprint/main.tf) |

![Diagram 06 (Slide 06/12) — Pattern B: Zero-Trust Sovereign Silos](../diagrams/pattern-b-sovereign-silo.svg)

*Figure 06. Pattern B: Zero-Trust Sovereign Silos (`diagrams/pattern-b-sovereign-silo.svg`).*

- **Architectural question answered:** *How do regulated banking, life-sciences, and sovereign tenants achieve hard project, network, and cryptographic blast-radius isolation?*
- **Executive & technical summary:** Wraps the unchanged 80% 5-Hop ADK codebase inside dedicated per-tenant Google Cloud projects bounded by VPC Service Controls, IAM Principal Access Boundaries (PAB), customer-held Cloud KMS HSM CMEK keys, and optional air-gapped Gemma 3 (27B) on private GKE.

| Stage | End-to-End Execution Contract |
| :--- | :--- |
| **1. Per-Tenant Project Boundary** | Each sovereign tenant runs in its own GCP project with IAM PAB preventing cross-project credential replay. |
| **2. VPC-SC Exfiltration Barrier** | VPC Service Controls blocks unauthorized data egress to external buckets, BigQuery datasets, or public endpoints. |
| **3. Air-Gapped / Dedicated Compute** | Runs unchanged 5-Hop ADK core against dedicated Gemini Provisioned Throughput or air-gapped Gemma 3 (27B) on private GKE. |
| **4. 6/6 Sovereign Verification** | Security test suite verifies VPC-SC denial, PAB confinement, and dual-tenant CMEK revocation parity. |

### Diagram 07 (Slide 07/12) — Pattern B CMEK Kill-Switch & Immediate HTTP 423 Enforcement

| Property | Value |
| :--- | :--- |
| **Diagram ID** | `pattern-b-cmek-killswitch-swimlane` |
| **Workstream & Deliverable** | `WS3` • Deliverable `3.5` |
| **Diagram Type** | L3 Chronological Sequence Swimlane |
| **Plane Demarcation** | CONTROL (Cloud KMS HSM + Audit Log / Eventarc kill-switch) • COMPUTE (Silo ADK Runtime fail-closed gate) • DATA (Memorystore for Redis SCAN+UNLINK purge + CMEK-locked AlloyDB/GCS) |
| **Editable Sources** | [`SVG`](../diagrams/pattern-b-cmek-killswitch-swimlane.svg) • [`.drawio`](../diagrams/pattern-b-cmek-killswitch-swimlane.drawio) (`77` vertices • `12` edges) |
| **Companion Slide Deck** | [`pattern-b-sovereign-silo-13slide-master-deck.pptx`](../slides/pattern-b-sovereign-silo-13slide-master-deck.pptx) |
| **Grounded Implementation** | [`pattern_b_siloed_service.py`](../pattern-b-sovereign-silo/solution-implementation/pattern_b_siloed_service.py) • [`run_silo_security_tests.py`](../pattern-b-sovereign-silo/exfiltration-and-cmek-revocation-tests/run_silo_security_tests.py) |

![Diagram 07 (Slide 07/12) — Pattern B CMEK Kill-Switch & Immediate HTTP 423 Enforcement](../diagrams/pattern-b-cmek-killswitch-swimlane.svg)

*Figure 07. Pattern B CMEK Kill-Switch & Immediate HTTP 423 Enforcement (`diagrams/pattern-b-cmek-killswitch-swimlane.svg`).*

- **Architectural question answered:** *How does a regulated customer cryptographically halt all agent execution and wipe hot memory in under 60 seconds?*
- **Executive & technical summary:** Traces customer Cloud KMS key-version disablement triggering Cloud Audit Log / Pub/Sub revocation fan-out, sub-5s Memorystore for Redis SCAN+UNLINK purge, and deterministic HTTP 423 Locked responses across all in-flight and new turns.

| Stage | End-to-End Execution Contract |
| :--- | :--- |
| **1. Customer Key Revocation** | Tenant CISO disables or destroys Cloud KMS CryptoKeyVersion in customer-controlled KMS ring. |
| **2. Revocation Event Fan-Out** | Cloud Audit Logs -> Pub/Sub / Eventarc broadcasts revocation signal to silo control plane. |
| **3. Hot-State Purge (<5s)** | Control plane executes scoped Memorystore for Redis SCAN + UNLINK and invalidates active KMS DEK cache. |
| **4. Deterministic HTTP 423** | Every subsequent turn fails closed with HTTP 423 KMS_KEY_DISABLED (verified 41.2s end-to-end SLA). |


---

## Part 3 — Pattern C: Hybrid Bridge & Zero-Downtime Tier Promotion (Milestone 3, Week 10)

- **Canonical v0.2.0 Customer Blog & Internal Guide:** [`pattern-c-hybrid-psc.md`](../blogs/pattern-c-hybrid-psc.md) • [`pattern-c-hybrid-psc-internal-guide.md`](internal-guides/pattern-c-hybrid-psc-internal-guide.md)
- **Objective & Outcome:** Operate a bimodal 1,000-tenant SaaS fleet (`950 Standard + 50 Enterprise`) behind one unified hub control plane, connecting Enterprise spokes over non-overlapping `/28` Private Service Connect (PSC) attachments and supporting live zero-downtime tenant graduation (`SHADOW_SYNC → ATOMIC_CUTOVER → DRAIN_AND_VERIFY`, **4/4 live migration assertions PASS**).
- **Deliverables Map:**
  - [`4.1-case-study-and-solution-architecture.md`](../pattern-c-hybrid-psc/case-study-and-solution-architecture.md) — Hybrid hub-and-spoke & PSC architecture
  - [`4.2-hub-and-spoke-demo-env-setup.md`](../pattern-c-hybrid-psc/hub-and-spoke-demo-env-setup.md) — Hub/spoke PSC setup guide
  - [`pattern_c_hybrid_router_and_migrator.py`](../pattern-c-hybrid-psc/solution-implementation/pattern_c_hybrid_router_and_migrator.py) — Dynamic tier router & 3-phase migrator
  - [`4.4-product-collaboration-psc-and-registry.md`](../pattern-c-hybrid-psc/product-collaboration-psc-and-registry.md) — PSC & Registry product notes
  - [`run_tier_migration_suite.py`](../pattern-c-hybrid-psc/zero-downtime-tier-upgrade-suite/run_tier_migration_suite.py) — 4-point live upgrade verification (`4/4 PASS`)
  - [`4.6-terraform-hybrid-psc-blueprint/main.tf`](../pattern-c-hybrid-psc/terraform-hybrid-psc-blueprint/main.tf) — Hybrid PSC Terraform module
  - [`codelab-90min-multi-pattern-master-lab.md`](../pattern-c-hybrid-psc/codelab-and-workshop/codelab-90min-multi-pattern-master-lab.md) & [`4.9-go-demos-and-video-script.md`](../pattern-c-hybrid-psc/demos-and-video-script.md)

### Diagram 08 (Slide 08/12) — Pattern C: Dynamic Hybrid Hub-and-Spoke & Cross-Project /28 PSC

| Property | Value |
| :--- | :--- |
| **Diagram ID** | `pattern-c-hybrid-psc` |
| **Workstream & Deliverable** | `WS4` • Deliverable `4.1 / 4.2 / 4.6` |
| **Diagram Type** | L2 Physical Topology (Simplified Header) |
| **Plane Demarcation** | CONTROL (Unified Hub Edge PEP, Dynamic Tier Router, ARD & Model Armor) • COMPUTE (Shared Hub Pool + PSC-bridged Enterprise Spoke Runtimes) • DATA (Shared RLS Pool + Dedicated CMEK Spoke DBs) |
| **Editable Sources** | [`SVG`](../diagrams/pattern-c-hybrid-psc.svg) • [`.drawio`](../diagrams/pattern-c-hybrid-psc.drawio) (`91` vertices • `24` edges) |
| **Companion Slide Deck** | [`pattern-c-hybrid-psc-14slide-master-deck.pptx`](../slides/pattern-c-hybrid-psc-14slide-master-deck.pptx) |
| **Grounded Implementation** | [`pattern_c_hybrid_router_and_migrator.py`](../pattern-c-hybrid-psc/solution-implementation/pattern_c_hybrid_router_and_migrator.py) • [`run_tier_migration_suite.py`](../pattern-c-hybrid-psc/zero-downtime-tier-upgrade-suite/run_tier_migration_suite.py) • [`main.tf`](../pattern-c-hybrid-psc/terraform-hybrid-psc-blueprint/main.tf) |

![Diagram 08 (Slide 08/12) — Pattern C: Dynamic Hybrid Hub-and-Spoke & Cross-Project /28 PSC](../diagrams/pattern-c-hybrid-psc.svg)

*Figure 08. Pattern C: Dynamic Hybrid Hub-and-Spoke & Cross-Project /28 PSC (`diagrams/pattern-c-hybrid-psc.svg`).*

- **Architectural question answered:** *How does a tiered SaaS ISV serve 950 Standard pooled tenants and 50 Enterprise sovereign spokes from one unified control plane?*
- **Executive & technical summary:** Connects a unified Central Routing & Governance Hub to both the Shared Pattern A Pool (950 Standard tenants) and isolated Pattern B Enterprise Spokes (50 Enterprise tenants) over non-overlapping /28 Private Service Connect (PSC) producer/consumer endpoints.

| Stage | End-to-End Execution Contract |
| :--- | :--- |
| **1. Unified Control Plane Ingress** | All 1,000 tenants authenticate through one Hub External ALB, Cloud Armor, and Hop 1 STS PEP. |
| **2. Tier-Aware Routing Lookup** | Hub router reads tenant routing epoch from Firestore/Memorystore for Redis to select Pool vs. /28 PSC Spoke. |
| **3. Private Service Connect Hop** | Enterprise turns traverse consumer PSC endpoint -> producer ServiceAttachment with zero public IP exposure. |
| **4. Unified Chargeback & Ops** | Both pooled and spoke turns emit uniform zero-PII BigQuery OTel telemetry to one FinOps pipeline. |

### Diagram 09 (Slide 09/12) — Pattern C 3-Phase Zero-Downtime Tier Promotion & Cutover

| Property | Value |
| :--- | :--- |
| **Diagram ID** | `pattern-c-live-tier-promotion-swimlane` |
| **Workstream & Deliverable** | `WS4` • Deliverable `4.5` |
| **Diagram Type** | L3 Chronological Sequence Swimlane |
| **Plane Demarcation** | CONTROL (Migration Orchestrator + Atomic Epoch Pointer) • COMPUTE (Dual-path Hub Router + Target Spoke Warmup) • DATA (CDC Shadow Backfill + Checksum Verification + Pool Tombstone) |
| **Editable Sources** | [`SVG`](../diagrams/pattern-c-live-tier-promotion-swimlane.svg) • [`.drawio`](../diagrams/pattern-c-live-tier-promotion-swimlane.drawio) (`78` vertices • `12` edges) |
| **Companion Slide Deck** | [`pattern-c-hybrid-psc-14slide-master-deck.pptx`](../slides/pattern-c-hybrid-psc-14slide-master-deck.pptx) |
| **Grounded Implementation** | [`pattern_c_hybrid_router_and_migrator.py`](../pattern-c-hybrid-psc/solution-implementation/pattern_c_hybrid_router_and_migrator.py) • [`run_tier_migration_suite.py`](../pattern-c-hybrid-psc/zero-downtime-tier-upgrade-suite/run_tier_migration_suite.py) |

![Diagram 09 (Slide 09/12) — Pattern C 3-Phase Zero-Downtime Tier Promotion & Cutover](../diagrams/pattern-c-live-tier-promotion-swimlane.svg)

*Figure 09. Pattern C 3-Phase Zero-Downtime Tier Promotion & Cutover (`diagrams/pattern-c-live-tier-promotion-swimlane.svg`).*

- **Architectural question answered:** *How does a Standard pooled tenant graduate live to a dedicated CMEK Enterprise spoke with zero downtime and 0 dropped turns?*
- **Executive & technical summary:** Details the 3-phase state machine (SHADOW_SYNC -> ATOMIC_CUTOVER -> DRAIN_AND_VERIFY) migrating AlloyDB rows and Memorystore for Redis state while dual-writing and verifying checksum parity before flipping the hub routing pointer.

| Stage | End-to-End Execution Contract |
| :--- | :--- |
| **1. SHADOW_SYNC** | Provision /28 PSC spoke + CMEK DB; stream AlloyDB logical replication backfill while pool serves live traffic. |
| **2. Parity Verification** | Compare row counts and SHA-256 checksums across pool RLS slice and target CMEK spoke until lag == 0. |
| **3. ATOMIC_CUTOVER** | Flip tenant routing epoch atomically in hub router so new turns route over PSC to spoke (zero downtime). |
| **4. DRAIN_AND_VERIFY** | Drain in-flight pool turns, confirm 4/4 migration assertions pass, and purge legacy pool rows/keys. |


---

## Part 4 — Topology Decision Guide, Multi-Agent Catalog & Multi-Cloud Federation (Capstone)

- **Canonical v0.2.0 Customer Blog & Internal Guide:** [`decision-guide-agentic-triad.md`](../blogs/decision-guide-agentic-triad.md) • [`decision-guide-agentic-triad-internal-guide.md`](internal-guides/decision-guide-agentic-triad-internal-guide.md) • [`terminology-bible.md`](internal-guides/terminology-bible.md)
- **Objective & Outcome:** Synthesize all three isolation topologies into a 3-Axis Topology Decision Model (Project Silo, Data/PSC Spoke, Compute/GSU SLA), the Multi-Agent Catalog (`Shared + Private A2A` with spec-valid `AgentCard` + `GetExtendedAgentCard`), versioned Agent Registry `Skill`/`SkillRevision` (`SKILL.md`) delegation, multi-cloud AWS Bedrock AgentCore MCP federation across 10 enterprise SaaS systems, and the 10-Week GA Capstone Backlog.
- **Deliverables Map:**
  - [`5.1-pattern-comparison-and-decision-guide.md`](../decision-guide-agentic-triad/pattern-comparison-and-decision-guide.md) — 12-dimension Pattern A/B/C decision guide
  - [`5.2-capstone-backlog-and-ga-roadmap.md`](../decision-guide-agentic-triad/capstone-backlog-and-ga-roadmap.md) — Consolidated EAP-to-GA capstone backlog
  - [`10-THIRD-PARTY-SAAS-3-PATTERN-MANUAL-TESTING-PLAYBOOK.md`](10-THIRD-PARTY-SAAS-3-PATTERN-MANUAL-TESTING-PLAYBOOK.md) — 10-SaaS × 3-Pattern testing playbook

### Diagram 10 (Slide 10/12) — Executive Architecture Pattern Selector & Multi-Tenant Agentic Triad

| Property | Value |
| :--- | :--- |
| **Diagram ID** | `decision-guide-pattern-selector` |
| **Workstream & Deliverable** | `WS5` • Deliverable `5.1 / 5.2` |
| **Diagram Type** | Executive Decision Matrix (Simplified Header) |
| **Plane Demarcation** | CONTROL (Agentic Triad Pillar 1: Cryptographic Identity) • COMPUTE (Pillar 2: Tiered Compute & Memory Bulkheads) • DATA (Pillar 3: Zero-PII FinOps & RLS/CMEK Persistence) |
| **Editable Sources** | [`SVG`](../diagrams/decision-guide-pattern-selector.svg) • [`.drawio`](../diagrams/decision-guide-pattern-selector.drawio) (`34` vertices • `14` edges) |
| **Companion Slide Deck** | [`decision-guide-agentic-triad-15slide-master-deck.pptx`](../slides/decision-guide-agentic-triad-15slide-master-deck.pptx) |
| **Grounded Implementation** | [`5.1-pattern-comparison-and-decision-guide.md`](../decision-guide-agentic-triad/pattern-comparison-and-decision-guide.md) • [`5.2-capstone-backlog-and-ga-roadmap.md`](../decision-guide-agentic-triad/capstone-backlog-and-ga-roadmap.md) |

![Diagram 10 (Slide 10/12) — Executive Architecture Pattern Selector & Multi-Tenant Agentic Triad](../diagrams/decision-guide-pattern-selector.svg)

*Figure 10. Executive Architecture Pattern Selector & Multi-Tenant Agentic Triad (`diagrams/decision-guide-pattern-selector.svg`).*

- **Architectural question answered:** *Which isolation pattern should an executive or principal architect choose given regulatory, tiering, and margin constraints?*
- **Executive & technical summary:** Combines a deterministic 3-Axis Topology Decision Model (Axis 1 Project Sovereignty → Axis 2 CMEK/PSC Data Spoke → Axis 3 Dedicated Compute/GSU SLA) with the Multi-Tenant Agentic Triad (Cryptographic Identity x Tiered Bulkheads x Zero-PII FinOps Telemetry).

| Stage | End-to-End Execution Contract |
| :--- | :--- |
| **1. Q1 Compliance Gate** | If 100% of tenants mandate dedicated projects, VPC-SC, and customer CMEK kill-switches -> Select Pattern B (Sovereign Silos). |
| **2. Q2 Bimodal Tier Gate** | If serving mixed Standard SMB + Regulated Enterprise tiers with live upgrade path -> Select Pattern C (Dynamic Hybrid PSC). |
| **3. Default High-Density Pool** | Otherwise, maximize gross margin with 89.1% net prefix cache savings -> Select Pattern A (Pooled). |
| **4. 80/20 Triad Reuse** | All three outcomes share the exact same 80% 5-Hop core, minimizing maintenance debt across the 10-week GA roadmap. |

### Diagram 11 (Slide 11/12) — Multi-Cloud Federation: Google Cloud Plane <-> AWS Bedrock AgentCore & 10 SaaS

| Property | Value |
| :--- | :--- |
| **Diagram ID** | `saas10-multicloud-a2a-mcp-bridge` |
| **Workstream & Deliverable** | `WS5` • Deliverable `Multi-Cloud` |
| **Diagram Type** | Multi-Cloud Cross-Plane Topology (Simplified Header) |
| **Plane Demarcation** | CONTROL (GCP STS OBO/DPoP <-> AWS AgentCore Gateway IAM/SigV4) • COMPUTE (Cloud Run ADK + 10 AgentCore MCP Targets) • DATA (Tenant-scoped 10 Commercial SaaS APIs + S3 Audit Ledgers) |
| **Editable Sources** | [`SVG`](../diagrams/saas10-multicloud-a2a-mcp-bridge.svg) • [`.drawio`](../diagrams/saas10-multicloud-a2a-mcp-bridge.drawio) (`52` vertices • `13` edges) |
| **Companion Slide Deck** | [`decision-guide-agentic-triad-15slide-master-deck.pptx`](../slides/decision-guide-agentic-triad-15slide-master-deck.pptx) |
| **Grounded Implementation** | [`10-THIRD-PARTY-SAAS-3-PATTERN-MANUAL-TESTING-PLAYBOOK.md`](../docs/10-THIRD-PARTY-SAAS-3-PATTERN-MANUAL-TESTING-PLAYBOOK.md) • [`third_party_5_saas_verification_receipt.json`](../docs/third_party_5_saas_verification_receipt.json) • [`enterprise_5_saas_bi_mcp.py`](../core-cymbal-agent/mcp_servers/enterprise_5_saas_bi_mcp.py) |

![Diagram 11 (Slide 11/12) — Multi-Cloud Federation: Google Cloud Plane <-> AWS Bedrock AgentCore & 10 SaaS](../diagrams/saas10-multicloud-a2a-mcp-bridge.svg)

*Figure 11. Multi-Cloud Federation: Google Cloud Plane <-> AWS Bedrock AgentCore & 10 SaaS (`diagrams/saas10-multicloud-a2a-mcp-bridge.svg`).*

- **Architectural question answered:** *How does the Google Cloud 5-Hop agent plane securely invoke external AWS Bedrock AgentCore MCP targets across 10 enterprise SaaS systems?*
- **Executive & technical summary:** Illustrates bidirectional OIDC/WIF federation from Google Cloud Run / ADK Runtime to AWS Bedrock AgentCore Gateway (cymbal-a2a-mcp-gateway-suyxm3caof, 10 READY targets HXGGFMZBKE..C7EYM614F2) with immutable Amazon S3 audit ledgers across Patterns A, B, and C.

| Stage | End-to-End Execution Contract |
| :--- | :--- |
| **1. Outbound Hop 4/5 Gate** | GCP Agent-to-Target Gateway validates tenant entitlement and attaches DPoP-bound 3LO/WIF token. |
| **2. AWS AgentCore Gateway** | cymbal-a2a-mcp-gateway-suyxm3caof routes authorized MCP tool call to the matching READY target (SAAS-01..SAAS-10). |
| **3. Cross-Tenant Rejection** | Negative probes confirm cross-tenant SaaS scopes fail closed across all 30 Pattern x SaaS flows (60/60 assertions). |
| **4. S3 Immutable Audit Ledger** | Every execution writes a unique S3 ETag audit receipt in s3://cymbal-aws-federation-393036065405-us-east-1/. |

### Diagram 12 (Slide 12/12) — Shared + Private Agents, Dynamic GCS Skills & Zero-PII FinOps OTel

| Property | Value |
| :--- | :--- |
| **Diagram ID** | `decision-guide-dynamic-skill-delegation-swimlane` |
| **Workstream & Deliverable** | `WS5` • Deliverable `5.2` |
| **Diagram Type** | L3 Chronological Sequence Swimlane |
| **Plane Demarcation** | CONTROL (Tenant ownership guard + ARD dynamic routing) • COMPUTE (Shared Diagnostic Agent -> Private Regulatory Compliance Agent + GCS Skills) • DATA (Firestore tenant config + GCS skill buckets + BigQuery OTel) |
| **Editable Sources** | [`SVG`](../diagrams/decision-guide-dynamic-skill-delegation-swimlane.svg) • [`.drawio`](../diagrams/decision-guide-dynamic-skill-delegation-swimlane.drawio) (`76` vertices • `12` edges) |
| **Companion Slide Deck** | [`decision-guide-agentic-triad-15slide-master-deck.pptx`](../slides/decision-guide-agentic-triad-15slide-master-deck.pptx) |
| **Grounded Implementation** | [`finvault_compliance_agent.py`](../core-cymbal-agent/agents/finvault_compliance_agent.py) • [`hop2_registry_pdp_callbacks.py`](../core-cymbal-agent/governance/hop2_registry_pdp_callbacks.py) • [`hop5_data_rls_and_otel.py`](../core-cymbal-agent/governance/hop5_data_rls_and_otel.py) |

![Diagram 12 (Slide 12/12) — Shared + Private Agents, Dynamic GCS Skills & Zero-PII FinOps OTel](../diagrams/decision-guide-dynamic-skill-delegation-swimlane.svg)

*Figure 12. Shared + Private Agents, Dynamic GCS Skills & Zero-PII FinOps OTel (`diagrams/decision-guide-dynamic-skill-delegation-swimlane.svg`).*

- **Architectural question answered:** *How do enterprise tenants safely layer private self-service agents and dynamic GCS skill bundles on top of the shared diagnostic agent?*
- **Executive & technical summary:** Traces dynamic Firestore/Memorystore prompt loading, tenant-scoped GCS Skill URI verification, private Regulatory Compliance Agent A2A delegation with tenant ownership guard, and zero-PII BigQuery FinOps attribution.

| Stage | End-to-End Execution Contract |
| :--- | :--- |
| **1. Dynamic Config Load** | Shared Diagnostic Agent fetches tenant prompt template, model cap, and signed GCS skill URIs from Firestore/Memorystore for Redis. |
| **2. Private A2A Delegation** | For FinVault escalations, ARD authorizes A2A delegation to private Regulatory Compliance Agent (HTTP 403 for RetailStream). |
| **3. Model Hot-Swap Guard** | Enterprise tenant can hot-swap dedicated Gemma 3 or Gemini endpoint under ownership verification. |
| **4. Zero-PII FinOps Emit** | Structured OTel span records hashed prompt digest, cached token ratio, and tenant_id in BigQuery. |


---

## Appendix A — Approved 12-Slide Simplified-Header Diagram Index

| Slide | Workstream | Title | Geometry (`Draw.io`) | Live Files | Companion Deck |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **01** | `WS1` `1.1 / 1.3` | Shared 5-Hop Multi-Tenant Agent Platform Architecture | `94v / 23e` | [`SVG`](../diagrams/pattern-a-5hop-governance-baseline.svg) • [`.drawio`](../diagrams/pattern-a-5hop-governance-baseline.drawio) | [`pattern-a-pooled-11slide-master-deck.pptx`](../slides/pattern-a-pooled-11slide-master-deck.pptx) |
| **02** | `WS1` `1.3` | 5-Hop Cryptographic Request & Token Exchange Swimlane | `79v / 12e` | [`SVG`](../diagrams/pattern-a-5hop-process-swimlane.svg) • [`.drawio`](../diagrams/pattern-a-5hop-process-swimlane.drawio) | [`pattern-a-pooled-11slide-master-deck.pptx`](../slides/pattern-a-pooled-11slide-master-deck.pptx) |
| **03** | `WS2` `2.1 / 2.6` | Pattern A: High-Density Pooled Multi-Tenant Architecture (BYO IdP & Plane Ownership) | `92v / 23e` | [`SVG`](../diagrams/pattern-a-pooled.svg) • [`.drawio`](../diagrams/pattern-a-pooled.drawio) | [`pattern-a-pooled-11slide-master-deck.pptx`](../slides/pattern-a-pooled-11slide-master-deck.pptx) |
| **04** | `WS2` `2.1 / 2.6` | Pattern A: End-to-End Request, BYO IdP Control Plane & 4-Target Egress Topology (v7) | `v7 Native` | [`SVG`](../diagrams/pattern-a-pooled-v7-topology.svg) • [`.drawio`](../diagrams/pattern-a-pooled-v7-topology.drawio) | [`pattern-a-pooled-11slide-master-deck.pptx`](../slides/pattern-a-pooled-11slide-master-deck.pptx) |
| **05** | `WS2` `2.3 / 2.5` | Pattern A Mode A — Stateless CoW Pre-Fork & 1-Turn Heap Wipe | `77v / 12e` | [`SVG`](../diagrams/pattern-a-cow-prefork-swimlane.svg) • [`.drawio`](../diagrams/pattern-a-cow-prefork-swimlane.drawio) | [`pattern-a-pooled-11slide-master-deck.pptx`](../slides/pattern-a-pooled-11slide-master-deck.pptx) |
| **06** | `WS2` `2.3 / 2.5` | Pattern A Mode B — Session-Sticky Sandbox & Tenant Latch | `78v / 12e` | [`SVG`](../diagrams/pattern-a-session-sandbox-swimlane.svg) • [`.drawio`](../diagrams/pattern-a-session-sandbox-swimlane.drawio) | [`pattern-a-pooled-11slide-master-deck.pptx`](../slides/pattern-a-pooled-11slide-master-deck.pptx) |
| **07** | `WS3` `3.1 / 3.2 / 3.6` | Pattern B: Zero-Trust Sovereign Silos | `95v / 19e` | [`SVG`](../diagrams/pattern-b-sovereign-silo.svg) • [`.drawio`](../diagrams/pattern-b-sovereign-silo.drawio) | [`pattern-b-sovereign-silo-13slide-master-deck.pptx`](../slides/pattern-b-sovereign-silo-13slide-master-deck.pptx) |
| **08** | `WS3` `3.5` | Pattern B CMEK Kill-Switch & Immediate HTTP 423 Enforcement | `77v / 12e` | [`SVG`](../diagrams/pattern-b-cmek-killswitch-swimlane.svg) • [`.drawio`](../diagrams/pattern-b-cmek-killswitch-swimlane.drawio) | [`pattern-b-sovereign-silo-13slide-master-deck.pptx`](../slides/pattern-b-sovereign-silo-13slide-master-deck.pptx) |
| **09** | `WS4` `4.1 / 4.2 / 4.6` | Pattern C: Dynamic Hybrid Hub-and-Spoke & Cross-Project /28 PSC | `91v / 24e` | [`SVG`](../diagrams/pattern-c-hybrid-psc.svg) • [`.drawio`](../diagrams/pattern-c-hybrid-psc.drawio) | [`pattern-c-hybrid-psc-14slide-master-deck.pptx`](../slides/pattern-c-hybrid-psc-14slide-master-deck.pptx) |
| **10** | `WS4` `4.5` | Pattern C 3-Phase Zero-Downtime Tier Promotion & Cutover | `78v / 12e` | [`SVG`](../diagrams/pattern-c-live-tier-promotion-swimlane.svg) • [`.drawio`](../diagrams/pattern-c-live-tier-promotion-swimlane.drawio) | [`pattern-c-hybrid-psc-14slide-master-deck.pptx`](../slides/pattern-c-hybrid-psc-14slide-master-deck.pptx) |
| **11** | `WS5` `5.1 / 5.2` | Executive Architecture Pattern Selector & Multi-Tenant Agentic Triad | `34v / 14e` | [`SVG`](../diagrams/decision-guide-pattern-selector.svg) • [`.drawio`](../diagrams/decision-guide-pattern-selector.drawio) | [`decision-guide-agentic-triad-15slide-master-deck.pptx`](../slides/decision-guide-agentic-triad-15slide-master-deck.pptx) |
| **12** | `WS5` `Multi-Cloud` | Multi-Cloud Federation: Google Cloud Plane <-> AWS Bedrock AgentCore & 10 SaaS | `52v / 13e` | [`SVG`](../diagrams/saas10-multicloud-a2a-mcp-bridge.svg) • [`.drawio`](../diagrams/saas10-multicloud-a2a-mcp-bridge.drawio) | [`decision-guide-agentic-triad-15slide-master-deck.pptx`](../slides/decision-guide-agentic-triad-15slide-master-deck.pptx) |
| **13** | `WS5` `5.2` | Shared + Private Agents, Dynamic GCS Skills & Zero-PII FinOps OTel | `76v / 12e` | [`SVG`](../diagrams/decision-guide-dynamic-skill-delegation-swimlane.svg) • [`.drawio`](../diagrams/decision-guide-dynamic-skill-delegation-swimlane.drawio) | [`decision-guide-agentic-triad-15slide-master-deck.pptx`](../slides/decision-guide-agentic-triad-15slide-master-deck.pptx) |

## Appendix B — Editable v0.2.0 Slide Decks, Internal Guides & Series Deliverables

### B.1 Canonical v0.2.0 Unified Master Decks (`[11, 13, 14, 15]` unique decks) & Zero-to-Hero Live Runbooks (`[22, 25, 23, 24]`)

| Part | Unified Master Deck (`.pptx` & Google Slides) | Zero-to-Hero Live Runbook | Companion Customer Blog & Internal Guide |
| :--- | :--- | :--- | :--- |
| **Part 1 (`PATTERN_A`)** | **11 Slides (Unified Master)** · [`pattern-a-pooled-11slide-master-deck.pptx`](../slides/pattern-a-pooled-11slide-master-deck.pptx) ([Google Slides ↗](https://docs.google.com/presentation/d/1iDisKsFsqbgxX5lFh3KHd4vI7fWQlRDf8iph74kJdRQ/edit)) | **22 Slides (Zero-to-Hero Live Runbook)** · [`pattern-a-pooled-22slide-live-runbook.pptx`](../slides/pattern-a-pooled-22slide-live-runbook.pptx) ([Google Slides ↗](https://docs.google.com/presentation/d/1i8a7l_quhPrwWAnEFVoTIvdFeCKaGUryd7ILgIav06s/edit)) | [`pattern-a-pooled.md`](../blogs/pattern-a-pooled.md) • [`pattern-a-pooled-internal-guide.md`](internal-guides/pattern-a-pooled-internal-guide.md) |
| **Part 2 (`PATTERN_B`)** | **13 Slides (Unified Master)** · [`pattern-b-sovereign-silo-13slide-master-deck.pptx`](../slides/pattern-b-sovereign-silo-13slide-master-deck.pptx) ([Google Slides ↗](https://docs.google.com/presentation/d/1UKBJ1JNisUi0LRDyz7JXl_bJ4BJBWK1gaREdw5SDtac/edit)) | **25 Slides (Zero-to-Hero Live Runbook)** · [`pattern-b-sovereign-silo-25slide-live-runbook.pptx`](../slides/pattern-b-sovereign-silo-25slide-live-runbook.pptx) ([Google Slides ↗](https://docs.google.com/presentation/d/1NeBMSYdX8ieeOs51CQ9pyatmmsm4AZVAcZWh7e65kkA/edit?resourcekey=0-3ZHzoR7KF3cDFk4lNTlbug)) | [`pattern-b-sovereign-silo.md`](../blogs/pattern-b-sovereign-silo.md) • [`pattern-b-sovereign-silo-internal-guide.md`](internal-guides/pattern-b-sovereign-silo-internal-guide.md) |
| **Part 3 (`PATTERN_C`)** | **14 Slides (Unified Master)** · [`pattern-c-hybrid-psc-14slide-master-deck.pptx`](../slides/pattern-c-hybrid-psc-14slide-master-deck.pptx) ([Google Slides ↗](https://docs.google.com/presentation/d/1pMbcBaIa3XajlphcWjif_4ylrmGoNBiCOqqUEJhz46c/edit?resourcekey=0-nfE6x8lGqVjWoF7MRHA2IQ)) | **23 Slides (Zero-to-Hero Live Runbook)** · [`pattern-c-hybrid-psc-23slide-live-runbook.pptx`](../slides/pattern-c-hybrid-psc-23slide-live-runbook.pptx) ([Google Slides ↗](https://docs.google.com/presentation/d/1piL3lTsyaAZWIQWDvj1t70vJCJGE6P73tvuYXt-lEk4/edit)) | [`pattern-c-hybrid-psc.md`](../blogs/pattern-c-hybrid-psc.md) • [`pattern-c-hybrid-psc-internal-guide.md`](internal-guides/pattern-c-hybrid-psc-internal-guide.md) |
| **Part 4 (`DECISION_GUIDE`)** | **15 Slides (Unified Master)** · [`decision-guide-agentic-triad-15slide-master-deck.pptx`](../slides/decision-guide-agentic-triad-15slide-master-deck.pptx) ([Google Slides ↗](https://docs.google.com/presentation/d/1zg6g3ZuASSc68bw04ec9UOPFCBuRkpGq9l6x3A7gy8A/edit)) | **24 Slides (Zero-to-Hero Live Runbook)** · [`decision-guide-agentic-triad-24slide-live-runbook.pptx`](../slides/decision-guide-agentic-triad-24slide-live-runbook.pptx) ([Google Slides ↗](https://docs.google.com/presentation/d/1xAnybTGjigt8ssNVzrjcBt4KrakQ1mItON3-i_4uMEM/edit?resourcekey=0-X7u1xww9BpBlxBaieUIzmQ)) | [`decision-guide-agentic-triad.md`](../blogs/decision-guide-agentic-triad.md) • [`decision-guide-agentic-triad-internal-guide.md`](internal-guides/decision-guide-agentic-triad-internal-guide.md) • [`terminology-bible.md`](internal-guides/terminology-bible.md) |

### B.2 Program Compendium & Master Synthesis Decks

| Key | Editable Deck (`.pptx`) | Slides | Companion Blog |
| :--- | :--- | :--- | :--- |
| **PATTERN_A** | [`pattern-a-pooled-11slide-master-deck.pptx`](../slides/pattern-a-pooled-11slide-master-deck.pptx) | 11 | [pattern-a-pooled.md](../blogs/pattern-a-pooled.md) |
| **PATTERN_B** | [`pattern-b-sovereign-silo-13slide-master-deck.pptx`](../slides/pattern-b-sovereign-silo-13slide-master-deck.pptx) | 13 | [pattern-b-sovereign-silo.md](../blogs/pattern-b-sovereign-silo.md) |
| **PATTERN_C** | [`pattern-c-hybrid-psc-14slide-master-deck.pptx`](../slides/pattern-c-hybrid-psc-14slide-master-deck.pptx) | 14 | [pattern-c-hybrid-psc.md](../blogs/pattern-c-hybrid-psc.md) |
| **DECISION_GUIDE** | [`decision-guide-agentic-triad-15slide-master-deck.pptx`](../slides/decision-guide-agentic-triad-15slide-master-deck.pptx) | 15 | [decision-guide-agentic-triad.md](../blogs/decision-guide-agentic-triad.md) |
| **ALL** | [`multi-tenant-ai-master-deck.pptx`](../slides/multi-tenant-ai-master-deck.pptx) | 26 | All four parts |

## Appendix C — Glossary

| Term | Meaning in this program |
| :--- | :--- |
| **Gemini Enterprise, ADK & Auth Manager** | Managed Google Cloud agent runtime, `Agent Sandboxes in Gemini`, Agent Catalog (ARD), `Memory Bank`, and Out-of-Process Credential Broker (`The Vault`) |
| **ADK** | Agent Development Kit; `before_agent_callback` enforces tenant-scoped tool pruning (Hop 2) |
| **5-Hop Cryptographic Context Chain** | The 80% reusable governance core in [`core-cymbal-agent/governance/`](../core-cymbal-agent/governance/hop1_edge_identity_pep.py) |
| **3LO OAuth / DPoP** | RFC 8693 On-Behalf-Of token exchange and RFC 9449 Demonstration of Proof-of-Possession sender-constrained JWTs (Hop 1) |
| **2LO / 3LO** | Two-legged service vs. three-legged user-delegated OAuth for MCP tool servers |
| **ARD** | Agent Resource Descriptor — catalog driving Hop 2 tenant visibility and schema pruning |
| **Model Armor / SDP** | Inline prompt/response guardrails and Sensitive Data Protection PII/PHI redaction (Hop 4) |
| **NLC** | Natural-language constraint — tenant-specific semantic compliance rule (e.g. OCC/FDIC) |
| **FORCE RLS** | AlloyDB Row-Level Security keyed by `set_config('app.current_tenant_id', ..., true)` (Hop 5) |
| **VPC-SC / PAB / CMEK** | VPC Service Controls perimeter, IAM Principal Access Boundary, Customer-Managed HSM Encryption Keys (Pattern B) |
| **PSC (`/28`)** | Private Service Connect producer *ServiceAttachment* in an Enterprise spoke, consumer endpoint in the Hub (Pattern C) |
| **HTTP 423 `KMS_KEY_DISABLED`** | Fail-closed lock response triggered in `<60s` when a regulated tenant revokes its Cloud KMS CMEK key |
| **SHADOW_SYNC → ATOMIC_CUTOVER → DRAIN_AND_VERIFY** | 3-phase Pattern C zero-downtime live tenant graduation workflow |

## Appendix D — Verification Status & Agentic Evaluation Certification

- **8-Pillar Agentic Evaluation Framework (`AEF v2.0`):** Certified across 120 multi-turn trajectories, 22 MITRE ATLAS/OWASP red-team probes, live API CRUD SLOs, Draw.io/SVG XML structural checks, full unit tests + `tsc --noEmit` + `13/13` Deep Forensic Audit + PPTX/DOCX/Blog integrity gates, cryptographic UI capture provenance (`verify_slide_screenshots.mjs --audience external`), 12 cross-viewport Puppeteer visual UX tests, and live orthogonal Gemini dual-model LLM-as-a-Judge (`docs/agentic_eval_report.json`).
- **Live Cloud Console & Runtime Receipt:** Verified in [`cloud_console_verification_receipt.json`](cloud_console_verification_receipt.json) covering live GCP APIs (`12/12`), live Cloud KMS & BigQuery OTel telemetry, `3/3` Terraform HCL modules, and `20/20` Python simulation assertions.

---

<!-- E2E_FLOW_START -->
## Appendix E — Complete End-to-End Agentic & Technical Flows (12 Approved Diagrams, Parts 1–4)

Every approved diagram across Parts 1–4 maps directly to the shared 80% 5-Hop control plane and its 20% per-pattern perimeter delta (`diagrams/diagram_e2e_flows.json` retains the full 14-blueprint Draw.io lineage metadata for historical traceability):

| Slide | Workstream | Approved Diagram | End-to-End Execution Chain |
| :--- | :--- | :--- | :--- |
| **Slide 01** | `WS1` | [`pattern-a-5hop-governance-baseline.svg`](../diagrams/pattern-a-5hop-governance-baseline.svg) | **1. Edge PEP & STS** → **2. Registry PDP & Bulkhead** → **3. Inference & DLP** → **4. Hop 5 Routing & Audit** |
| **Slide 02** | `WS1` | [`pattern-a-5hop-process-swimlane.svg`](../diagrams/pattern-a-5hop-process-swimlane.svg) | **1. OIDC + DPoP Proof** → **2. 5-Min ECDSA P-256 STS** → **3. ARD Filter + Memorystore for Redis Cap** → **4. Model Armor + 32k Cache** → **5. SET LOCAL RLS + 3LO** → **6. Zero Foreign Rows + OTel** |
| **Slide 03** | `WS2` | [`pattern-a-pooled.svg`](../diagrams/pattern-a-pooled.svg) | **1. Front End → API Ingress (BYO IdP Sidecar)** → **2. Inline Service Endpoint PDP & Egress/AI GW** → **3. Shared-Role Kernel RLS** → **4. 10/10 Breach Defense** |
| **Slide 04** | `WS2` | [`pattern-a-cow-prefork-swimlane.svg`](../diagrams/pattern-a-cow-prefork-swimlane.svg) | **1. Pre-Fork Warm Pool (`post_fork`)** → **2. Single-Turn Bind** → **3. Isolated Execution** → **4. Unlink `TMPDIR` + `exit(0)` Reclaim** |
| **Slide 05** | `WS2` | [`pattern-a-session-sandbox-swimlane.svg`](../diagrams/pattern-a-session-sandbox-swimlane.svg) | **1. First-Turn Tenant Latch (`0` Creds)** → **2. Multi-Turn Sticky Reuse** → **3. Cross-Tenant Rejection (403)** → **4. One-Way Pod Delete** |
| **Slide 06** | `WS3` | [`pattern-b-sovereign-silo.svg`](../diagrams/pattern-b-sovereign-silo.svg) | **1. Per-Tenant Project Boundary** → **2. VPC-SC Exfiltration Barrier** → **3. Air-Gapped / Dedicated Compute** → **4. 6/6 Sovereign Verification** |
| **Slide 07** | `WS3` | [`pattern-b-cmek-killswitch-swimlane.svg`](../diagrams/pattern-b-cmek-killswitch-swimlane.svg) | **1. Customer Key Revocation** → **2. Revocation Event Fan-Out** → **3. Hot-State Purge (<5s)** → **4. Deterministic HTTP 423** |
| **Slide 08** | `WS4` | [`pattern-c-hybrid-psc.svg`](../diagrams/pattern-c-hybrid-psc.svg) | **1. Unified Control Plane Ingress** → **2. Tier-Aware Routing Lookup** → **3. Private Service Connect Hop** → **4. Unified Chargeback & Ops** |
| **Slide 09** | `WS4` | [`pattern-c-live-tier-promotion-swimlane.svg`](../diagrams/pattern-c-live-tier-promotion-swimlane.svg) | **1. SHADOW_SYNC** → **2. Parity Verification** → **3. ATOMIC_CUTOVER** → **4. DRAIN_AND_VERIFY** |
| **Slide 10** | `WS5` | [`decision-guide-pattern-selector.svg`](../diagrams/decision-guide-pattern-selector.svg) | **1. Q1 Compliance Gate** → **2. Q2 Bimodal Tier Gate** → **3. Default High-Density Pool** → **4. 80/20 Triad Reuse** |
| **Slide 11** | `WS5` | [`saas10-multicloud-a2a-mcp-bridge.svg`](../diagrams/saas10-multicloud-a2a-mcp-bridge.svg) | **1. Outbound Hop 4/5 Gate** → **2. AWS AgentCore Gateway** → **3. Cross-Tenant Rejection** → **4. S3 Immutable Audit Ledger** |
| **Slide 12** | `WS5` | [`decision-guide-dynamic-skill-delegation-swimlane.svg`](../diagrams/decision-guide-dynamic-skill-delegation-swimlane.svg) | **1. Dynamic Config Load** → **2. Private A2A Delegation** → **3. Model Hot-Swap Guard** → **4. Zero-PII FinOps Emit** |
<!-- E2E_FLOW_END -->

---

## Appendix F — Live Multi-Cloud (Google Cloud + AWS Bedrock AgentCore MCP) 10-SaaS Commercial Verification Matrix

Every architectural invariant across Parts 1–4 (`Pattern A`, `Pattern B`, `Pattern C`) is verified end-to-end against **10 live AWS Bedrock AgentCore MCP targets** (`HXGGFMZBKE`..`C7EYM614F2` on `cymbal-a2a-mcp-gateway-suyxm3caof`, AWS Account `393036065405`, `us-east-1`) with immutable **Amazon S3 Audit Ledgers** (`?format=json`, `30/30` flows • `60/60` assertions PASS in [`third_party_5_saas_verification_receipt.json`](third_party_5_saas_verification_receipt.json)).

> **Verified Live Retina Capture Status (Fail-Closed `verify_slide_screenshots.mjs --audience external`):**
> - **Commercial 3P SaaS Retina Captures (`6/6` Verified `2880x1620`):** Live ThoughtSpot Cloud (`team2.thoughtspot.cloud`) Liveboard ([`saas_01_thoughtspot_liveboard.png`](../screenshots/verified-cloud-console/saas_01_thoughtspot_liveboard.png), SHA-256 `fd5cb15c0902...`), Saved Answer ([`saas_02_thoughtspot_saved_answer.png`](../screenshots/verified-cloud-console/saas_02_thoughtspot_saved_answer.png), SHA-256 `3fcab795d1e5...`), Spotter before/after pair, and Atlassian Jira Cloud 3LO before/after pair. Zero open-source stand-ins or unattested UIs.
> - **Google Cloud Console Captures (`19/19` Verified Live `2880x1620`, `0` Pending):** Live captures across `cymbal-hub-prod` and `cymbal-silo-prod` covering Model Armor, Cloud Armor WAF, BigQuery `SESSION_USER()` RLS, Cloud KMS CMEK kill-switch, Hub/Spoke VPCs, and Cloud Run A2A/MCP Federation Hub.

| SaaS ID & Enterprise Domain | AWS AgentCore Target ID | Commercial SaaS Integration Scope | Persisted Amazon S3 Audit Ledger JSON (`?format=json`) |
| :--- | :--- | :--- | :--- |
| **`SAAS-01` ThoughtSpot Cloud (Spotter Agentic BI v2.0)** | **`HXGGFMZBKE`** (`READY`) | `ThoughtSpot Cloud Spotter BI` (2 Live `2880x1620` Retina Captures Verified) | [Live S3 Ledger JSON (`thoughtspot-spotter`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/thoughtspot-spotter?format=json) |
| **`SAAS-02` Sigma Computing (Workbooks API v2)** | **`IZVODT083Q`** (`READY`) | `Sigma Computing Cloud BI` (`sigma-computing-cloud`) | [Live S3 Ledger JSON (`sigma-computing`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/sigma-computing?format=json) |
| **`SAAS-03` ServiceNow ITSM & ITOM (`CHG0049218`)** | **`ZS9VGYHBQL`** (`READY`) | `ServiceNow ITSM & ITOM` (`servicenow-pdi-itsm`) | [Live S3 Ledger JSON (`servicenow-itsm`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/servicenow-itsm?format=json) |
| **`SAAS-04` Veeva Vault RIM & Muse Clinical EDC** | **`TWQU0KSRVF`** (`READY`) | `Veeva Vault RIM` (`veeva-vault-rim`) | [Live S3 Ledger JSON (`muse-poc`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/muse-poc?format=json) |
| **`SAAS-05` Salesforce CRM (`NA224`) & Jira Cloud** | **`K5JAEFCQ6E`** (`READY`) | `Atlassian Jira & Salesforce CRM` (`atlassian-jira-salesforce`) | [Live S3 Ledger JSON (`salesforce-jira`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/salesforce-jira?format=json) |
| **`SAAS-06` Databricks Unity Catalog & Genie SQL** | **`TERCK8SLBP`** (`READY`) | `Databricks Unity Catalog SQL` (`databricks-unity-catalog`) | [Live S3 Ledger JSON (`databricks-unity`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/databricks-unity?format=json) |
| **`SAAS-07` Snowflake AI Data Cloud (Cortex SQL v2)** | **`CCMDEVZV2S`** (`READY`) | `Snowflake AI Data Cloud` (`snowflake-ai-data-cloud`) | [Live S3 Ledger JSON (`snowflake-cortex`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/snowflake-cortex?format=json) |
| **`SAAS-08` Workday Enterprise HCM & Financials RaaS** | **`RAOTMUMJTZ`** (`READY`) | `Workday Enterprise HCM RaaS` (`workday-enterprise-hcm`) | [Live S3 Ledger JSON (`workday-raas`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/workday-raas?format=json) |
| **`SAAS-09` Datadog Cloud Observability & Bits AI SRE** | **`G767QR3TQZ`** (`READY`) | `Datadog Cloud Observability & APM` (`datadog-cloud-observability`) | [Live S3 Ledger JSON (`datadog-sre`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/datadog-sre?format=json) |
| **`SAAS-10` CrowdStrike Falcon XDR & Okta DPoP** | **`C7EYM614F2`** (`READY`) | `Okta Workforce Identity & CrowdStrike XDR` (`okta-crowdstrike-enterprise`) | [Live S3 Ledger JSON (`crowdstrike-okta`)](https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/crowdstrike-okta?format=json) |

![Verified Live Commercial ThoughtSpot Cloud Liveboard (2880x1620 Retina)](../screenshots/verified-cloud-console/saas_01_thoughtspot_liveboard.png)

*Figure 13. Verified Live Commercial ThoughtSpot Cloud Liveboard (`team2.thoughtspot.cloud`, `2880x1620` Retina, SHA-256 `fd5cb15c0902...`).*

![Verified Live Commercial ThoughtSpot Cloud Saved Answer (2880x1620 Retina)](../screenshots/verified-cloud-console/saas_02_thoughtspot_saved_answer.png)

*Figure 14. Verified Live Commercial ThoughtSpot Cloud Saved Answer (`team2.thoughtspot.cloud`, `2880x1620` Retina, SHA-256 `3fcab795d1e5...`).*

*End of guide.*
