# Part 2.9: `examples/README.md` Submission Package & 5-Minute Demo Video Script (Pattern A — Pooled)

> **Workstream**: Part 2 — Pooled Architecture (Pattern A)  
> **Milestone**: Milestone 1 • Week 4 Release

---

## 1. `examples/README.md` Catalog Metadata Entry

* **Demo Title**: Cymbal Multi-Tenant Agentic AI — Pattern A: High-Density Pooled Architecture & 5-Hop Governance
* **Demo Slug**: `multi-tenant-pattern-a-pooled`
* **Primary Products**: Gemini Enterprise, Agent Development Kit (ADK), AI Gateway (Apigee / LiteLLM) + Model Garden, Model Armor, GCP Agent Identity (Auth Manager), AlloyDB for PostgreSQL, Memorystore for Redis, Cloud Armor, Identity-Aware Proxy (IAP)
* **Industry / Segment**: B2B SaaS / ISVs, Financial Services (`FinVault Bank`), Retail & E-Commerce (`RetailStream Corp`)
* **GitHub Starter Repo**: `pattern-a-pooled/terraform-starter/`
* **Codelab Link**: `pattern-a-pooled/codelab-and-workshop/codelab-90min-breach-sim.md`

---

## 2. 5-Minute Demo Video Script & Run-of-Show

| Timestamp | Visual / Screen Cue | Speaker Narration (165 WPM Keynote Pace) |
| :--- | :--- | :--- |
| **`00:00–00:45`** | **Slide 7 ("Cymbal" SaaS Scenario)** showing Cymbal Operator, FinVault Bank (Enterprise), and RetailStream Corp (Standard). | "When B2B SaaS providers embed autonomous AI agents using Gemini Enterprise and ADK, they face a critical challenge: how do you serve competing enterprise customers—like FinVault Bank on Google Workspace and RetailStream Corp on Microsoft Entra ID—from a single shared runtime without cross-tenant data bleed or runaway token costs? In this 5-minute demo, we'll test Pattern A: our High-Density Pooled Architecture." |
| **`00:45–01:45`** | **Split Terminal & Architecture View (Hops 1 & 2)**: RetailStream engineer attempts to spoof `X-Tenant-ID: finvault` and call FinVault's private `Regulatory Compliance Agent`. | "First, let's look at Hop 1 and Hop 2. A RetailStream session attempts to inject a forged `X-Tenant-ID: finvault` header and directly invoke FinVault's private Gemini Models (Dedicated GSU) regulatory agent, `Regulatory Compliance Agent`. Watch what happens: Cloud Armor and IAP strip the forged header at Hop 1, mint an RFC 8693 On-Behalf-Of token bound to a DPoP thumbprint, and Gemini Enterprise's Registry PDP blocks the cross-tenant call at Hop 2 with HTTP 403 Forbidden. Meanwhile, ADK's `before_agent_callback` prunes unauthorized MCP tools before reasoning even starts." |
| **`01:45–03:00`** | **Hop 3 Compute & FinOps Dashboard**: Showing `ContextCacheConfig` up to 90% prefix savings, 8,000 vs `MEDIUM` (`4,000 maxOutputTokens`) cap clamping, and Redis 429 bulkhead. | "Next, at Hop 3, Cymbal's Shared Diagnostic Agent uses Gemini Models with `ContextCacheConfig` in read-only prefix mode—cutting shared prompt prefix overhead by up to 90% on supported Gemini models while isolating each tenant's session memory in a 4-Key Scoped Memory Bank. When RetailStream triggers a runaway loop requesting 16,000 reasoning output tokens at 250 requests per minute, Memorystore for Redis clamps their thinkingLevel to MEDIUM (4,000 maxOutputTokens) and throttles the burst with HTTP 429—leaving FinVault's HIGH (8,000 maxOutputTokens) Enterprise lane completely untouched." |
| **`03:00–04:15`** | **Hop 4 Model Armor & Hop 5 AlloyDB RLS + Inline 3LO Consent**: Live prompt injection block, SDP PII masking, and Entra ID ServiceNow OAuth challenge. | "At Hop 4, Model Armor blocks a prompt-injection attempt trying to dump the context cache. On valid responses, Sensitive Data Protection dynamically masks bank account and SWIFT codes for FinVault, and credit card PANs for RetailStream. Finally, at Hop 5, AlloyDB enforces PostgreSQL Row-Level Security via `SET LOCAL app.current_tenant_id`, and Auth Manager triggers an inline Microsoft Entra ID 3LO OAuth consent prompt when RetailStream connects to ServiceNow ITOM." |
| **`04:15–05:00`** | **Terminal Execution of `run_breach_simulations.py`**: All 10 simulation gates turn green (`[PASS]`). | "With one command, you can run all ten red-team breach simulations locally or deploy the 1-click Terraform starter in your own Google Cloud project. Check out the 90-minute codelab and join us in Part 2 as we explore Pattern B: Sovereign Silos." |
