# Part 3.9: `examples/README.md` Submission Package & 5-Minute Video Script (Pattern C — Dynamic Hybrid)

> **Workstream**: Part 3 — Hybrid Architecture (Pattern C)  
> **Milestone**: Milestone 3 • Week 10 Release

---

## 1. `examples/README.md` Catalog Metadata Entry

* **Demo Title**: Cymbal Multi-Tenant Agentic AI — Pattern C: Dynamic Hybrid Routing, Private Service Connect Spokes & Zero-Downtime Tier Upgrades
* **Demo Slug**: `cymbal-agent-multi-tenant-pattern-c-hybrid`
* **Primary Products**: Gemini on Google Cloud, Private Service Connect (PSC), Cloud Firestore, AlloyDB for PostgreSQL, Cloud KMS (CMEK), Model Armor, BigQuery OpenTelemetry
* **GitHub Blueprint**: `pattern-c-hybrid-psc/terraform-hybrid-psc-blueprint/`
* **Codelab Link**: `pattern-c-hybrid-psc/codelab-and-workshop/codelab-90min-multi-pattern-master-lab.md`

---

## 2. 5-Minute Demo Video Script & Run-of-Show

| Timestamp | Visual / Screen Cue | Speaker Narration (165 WPM Keynote Pace) |
| :--- | :--- | :--- |
| **`00:00–00:50`** | **Pattern C Dynamic Hybrid Topology Diagram**: Showing Cymbal's Central Ingress Hub routing RetailStream to the Shared Pool and FinVault over PSC to its Sovereign Spoke. | "In Parts 1 and 2, we built Pattern A for high-density pooled multi-tenancy and Pattern B for air-gapped sovereign silos. Today in Part 3, we bring them together in Pattern C: Dynamic Hybrid Architecture. Watch how Cymbal operates a single control plane that serves Standard-tier tenants from a shared pool while connecting Enterprise tenants over Private Service Connect to dedicated VPC-SC spokes—and upgrades live tenants between tiers with zero downtime." |
| **`00:50–02:10`** | **Pre-Upgrade Live Traffic View (Test 1A & 1B)**: RetailStream session `sess-rs-live-upgrade-01` hits `https://pooled-mcp.internal.cymbal.example/...` (clamped to `4,000` reasoning output tokens) while FinVault hits `https://finvault-spoke.internal.cymbal.example/...` (`8,000` reasoning output tokens). | "Let's inspect initial routing. When RetailStream sends a diagnostic prompt on session `sess-rs-live-upgrade-01`, the Tenant-Aware Ingress Router dispatches it to the shared pooled runtime and clamps reasoning output tokens to 4,000. Simultaneously, FinVault's request is routed over Private Service Connect to `10.10.0.50`, executing `Regulatory Compliance Agent` inside FinVault's dedicated spoke project with an 8,000 `thinkingLevel`/`maxOutputTokens` budget." |
| **`02:10–03:40`** | **Live Tier Migration Execution (`execute_zero_downtime_tier_upgrade`)**: Showing Phase 1 (`SHADOW_SYNC`), Phase 2 (`ATOMIC_CUTOVER`), and Phase 3 (`DRAIN_AND_VERIFY`). | "Now, RetailStream signs an Enterprise contract mid-business-day. We trigger `execute_zero_downtime_tier_upgrade`. In Phase 1, the migrator replicates RetailStream's AlloyDB RLS rows and Memory Bank Controls 1–3 to a newly provisioned PSC spoke project until replication lag hits zero milliseconds. In Phase 2, an atomic Firestore transaction flips RetailStream's route to `https://retailstream-spoke.internal.cymbal.example` and promotes their thinkingLevel to HIGH (8,000 maxOutputTokens). In Phase 3, in-flight pooled turns drain cleanly with zero dropped requests." |
| **`03:40–04:30`** | **Post-Upgrade Session Continuity (Test 3)**: The very next turn on `sess-rs-live-upgrade-01` executes on the dedicated PSC Spoke with CMEK encryption. | "Watch the very next turn on RetailStream's active session `sess-rs-live-upgrade-01`: without re-authenticating or losing conversation history, the turn lands on RetailStream's dedicated Private Service Connect spoke with full 8,000 reasoning output tokens and CMEK encryption." |
| **`04:30–05:00`** | **Terminal Summary (`ALL 4 PATTERN C TESTS PASSED`)** | "That completes our three-pattern multi-tenant agentic AI roadmap on Google Cloud. Grab the Terraform blueprints, run the 90-minute Master Codelab, and read our capstone blog on the Multi-Tenant Agentic Triad." |
