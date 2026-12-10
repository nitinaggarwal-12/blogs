#!/usr/bin/env python3
"""
Blog Categories, Configurable Ordered Outline/Diagram Planner, Dynamic Slide Layout
Engine, and Fast Live Gemini Prompt Preflight (3-Option Triage) for Create Blog.
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone
import re
import sys
from typing import Any, Callable, Dict, List, Optional, Tuple

sys.dont_write_bytecode = True

VALID_DIAGRAM_KINDS: Tuple[str, ...] = (
    "architecture",
    "concept",
    "cloudarch",
    "security",
    "sequence",
    "wire",
    "async",
)

DIAGRAM_KIND_META: Dict[str, Dict[str, str]] = {
    "architecture": {
        "kind": "architecture",
        "layer": "Reference Architecture • Platform & Plane Ownership",
        "defaultTitle": "Reference Platform Architecture & Plane Ownership (C4 L2)",
        "shortLabel": "Reference Architecture",
        "blueprintKey": "platformDiagram",
    },
    "concept": {
        "kind": "concept",
        "layer": "Micro-Concept • Core Mental Model & Invariant Lock",
        "defaultTitle": "Conceptual Mental Model & Invariant Lock",
        "shortLabel": "Concept Micro-View",
        "blueprintKey": "conceptDiagram",
    },
    "cloudarch": {
        "kind": "cloudarch",
        "layer": "Google Cloud Architecture Center • Hub-and-Spoke",
        "defaultTitle": "Cloud Architecture Center Hub-and-Spoke Blueprint",
        "shortLabel": "Cloud Arch Hub-Spoke",
        "blueprintKey": "cloudArchDiagram",
    },
    "security": {
        "kind": "security",
        "layer": "C4 L1 • Trust & Security Boundary",
        "defaultTitle": "Trust Perimeter & Security Boundary (C4 L1)",
        "shortLabel": "Trust Perimeter L1",
        "blueprintKey": "securityDiagram",
    },
    "sequence": {
        "kind": "sequence",
        "layer": "C4 L3 • Request Lifecycle Sequence",
        "defaultTitle": "Request Lifecycle Sequence (C4 L3)",
        "shortLabel": "Sequence L3",
        "blueprintKey": "sequenceDiagram",
    },
    "wire": {
        "kind": "wire",
        "layer": "C4 L4 • Wire Payload & Schema Transformation",
        "defaultTitle": "Wire-Protocol & Schema Transformation (C4 L4)",
        "shortLabel": "Wire Protocol L4",
        "blueprintKey": "wireDiagram",
    },
    "async": {
        "kind": "async",
        "layer": "Async Lifecycle • Export, Recovery & Audit Loop",
        "defaultTitle": "Async Lifecycle, Export & Recovery Loop",
        "shortLabel": "Async / Recovery Loop",
        "blueprintKey": "asyncDiagram",
    },
}

BLOG_CATEGORIES: List[Dict[str, Any]] = [
    {
        "id": "reference_architecture",
        "name": "Reference Architecture (Full Stack)",
        "shortName": "Reference Architecture",
        "badge": "L300–L400 • Full Blueprint",
        "description": "End-to-end Google Cloud reference architecture opening with the 5-hop Reference Platform Architecture & Plane Ownership map, followed by core invariants, hub-and-spoke topology, trust perimeter, request trace, wire locks, and starter Terraform + Python kit.",
        "defaultDomain": "Multi-Tenant Agentic AI",
        "defaultAudience": "Solutions Architects & Platform Engineers",
        "includeStarterCode": True,
        "recommendedOutline": [
            {"id": "sec-1", "type": "section", "title": "Reference Platform Architecture & Plane Ownership", "enabled": True},
            {"id": "diag-architecture", "type": "diagram", "kind": "architecture", "title": "Reference Platform Architecture & Plane Ownership (C4 L2)", "enabled": True},
            {"id": "sec-2", "type": "section", "title": "Core Design Principle & Isolation Invariant Model", "enabled": True},
            {"id": "diag-concept", "type": "diagram", "kind": "concept", "title": "Conceptual Mental Model & Core Isolation Invariants", "enabled": True},
            {"id": "sec-3", "type": "section", "title": "Cloud Network Topology & Hub-and-Spoke Isolation", "enabled": True},
            {"id": "diag-cloudarch", "type": "diagram", "kind": "cloudarch", "title": "Google Cloud Reference Architecture (Hub-and-Spoke)", "enabled": True},
            {"id": "sec-4", "type": "section", "title": "Identity, Authorization & Three-Layer Trust Perimeter", "enabled": True},
            {"id": "diag-security", "type": "diagram", "kind": "security", "title": "Three-Layer Identity & Trust Perimeter (C4 L1)", "enabled": True},
            {"id": "sec-5", "type": "section", "title": "End-to-End Fail-Closed Request Lifecycle", "enabled": True},
            {"id": "diag-sequence", "type": "diagram", "kind": "sequence", "title": "End-to-End Fail-Closed Request Trace (C4 L3)", "enabled": True},
            {"id": "sec-6", "type": "section", "title": "Wire-Level Context, Memory & Schema Locks", "enabled": True},
            {"id": "diag-wire", "type": "diagram", "kind": "wire", "title": "Scoped Context, Memory & Wire Locks (C4 L4)", "enabled": True},
            {"id": "diag-async", "type": "diagram", "kind": "async", "title": "Async Lifecycle, Export & Recovery Loop", "enabled": False},
        ],
    },
    {
        "id": "pattern_tradeoff",
        "name": "Design Pattern & Trade-Off Guide",
        "shortName": "Pattern & Trade-Offs",
        "badge": "L200–L300 • Decision Guide",
        "description": "Structured comparison opening with the shared Reference Platform Architecture & Plane Ownership map, followed by selection criteria, cloud boundary delta, runtime sequence, and FinOps decision matrix.",
        "defaultDomain": "Multi-Tenant Agentic AI",
        "defaultAudience": "Solutions Architects & Platform Engineers",
        "includeStarterCode": False,
        "recommendedOutline": [
            {"id": "sec-1", "type": "section", "title": "Reference Platform Architecture & Plane Ownership", "enabled": True},
            {"id": "diag-architecture", "type": "diagram", "kind": "architecture", "title": "Reference Platform Architecture & Plane Ownership (C4 L2)", "enabled": True},
            {"id": "sec-2", "type": "section", "title": "Workload Context & Selection Mental Model", "enabled": True},
            {"id": "diag-concept", "type": "diagram", "kind": "concept", "title": "Pattern Trade-Off Mental Model & Selection Criteria", "enabled": True},
            {"id": "sec-3", "type": "section", "title": "Pattern Comparison Matrix & Cloud Boundary Delta", "enabled": True},
            {"id": "diag-cloudarch", "type": "diagram", "kind": "cloudarch", "title": "Target Cloud Topology & Boundary Delta", "enabled": True},
            {"id": "sec-4", "type": "section", "title": "Runtime Request Execution & Control-Plane Behavior", "enabled": True},
            {"id": "diag-sequence", "type": "diagram", "kind": "sequence", "title": "Control-Plane & Data Execution Comparison", "enabled": True},
            {"id": "sec-5", "type": "section", "title": "FinOps Economics, Quotas & Decision Matrix", "enabled": True},
            {"id": "diag-security", "type": "diagram", "kind": "security", "title": "Trust Perimeter & Security Boundary (C4 L1)", "enabled": False},
            {"id": "diag-wire", "type": "diagram", "kind": "wire", "title": "Wire-Protocol & Schema Transformation (C4 L4)", "enabled": False},
            {"id": "diag-async", "type": "diagram", "kind": "async", "title": "Async Lifecycle & Migration Cutover Loop", "enabled": False},
        ],
    },
    {
        "id": "hands_on_runbook",
        "name": "Hands-On Build / Migration Runbook",
        "shortName": "Hands-On Runbook",
        "badge": "L300–L400 • Builder Guide",
        "description": "Step-by-step production deployment and zero-downtime migration runbook opening with the Target Reference Platform Architecture, followed by cloud topology, cutover sequence, rollback loop, and Terraform + Python starter kit.",
        "defaultDomain": "Serverless & Platform Eng",
        "defaultAudience": "Cloud Infrastructure & SRE",
        "includeStarterCode": True,
        "recommendedOutline": [
            {"id": "sec-1", "type": "section", "title": "Target Reference Platform Architecture, Prerequisites & Quotas", "enabled": True},
            {"id": "diag-architecture", "type": "diagram", "kind": "architecture", "title": "Reference Platform Architecture & Plane Ownership (C4 L2)", "enabled": True},
            {"id": "sec-2", "type": "section", "title": "Cloud Network & VPC/PSC Deployment Topology", "enabled": True},
            {"id": "diag-cloudarch", "type": "diagram", "kind": "cloudarch", "title": "Target Production Deployment Topology", "enabled": True},
            {"id": "sec-3", "type": "section", "title": "Step-by-Step Build & Dual-Write Configuration", "enabled": True},
            {"id": "diag-sequence", "type": "diagram", "kind": "sequence", "title": "Cutover & Runtime Verification Sequence", "enabled": True},
            {"id": "sec-4", "type": "section", "title": "Security Guardrails, Smoke Tests & Parity Checks", "enabled": True},
            {"id": "sec-5", "type": "section", "title": "Deterministic Rollback & Day-2 Operations", "enabled": True},
            {"id": "diag-async", "type": "diagram", "kind": "async", "title": "Rollback, DLQ & Recovery Loop", "enabled": True},
            {"id": "diag-concept", "type": "diagram", "kind": "concept", "title": "Migration Safety Invariant Lock", "enabled": False},
            {"id": "diag-security", "type": "diagram", "kind": "security", "title": "Trust Perimeter & Security Boundary (C4 L1)", "enabled": False},
            {"id": "diag-wire", "type": "diagram", "kind": "wire", "title": "Wire-Protocol & Schema Transformation (C4 L4)", "enabled": False},
        ],
    },
    {
        "id": "executive_brief",
        "name": "Executive / CISO Architecture Brief",
        "shortName": "Executive / CISO Brief",
        "badge": "L100–L200 • Lean Deck",
        "description": "Concise leadership briefing opening with the Executive Reference Platform Architecture & Plane Ownership map, followed by business operating guardrails, defense-in-depth compliance perimeter, TCO drivers, and a 90-day roadmap.",
        "defaultDomain": "AI Governance & Compliance",
        "defaultAudience": "Engineering Executives (VP / CTO)",
        "includeStarterCode": False,
        "recommendedOutline": [
            {"id": "sec-1", "type": "section", "title": "Executive Reference Platform Architecture & Plane Ownership", "enabled": True},
            {"id": "diag-architecture", "type": "diagram", "kind": "architecture", "title": "Reference Platform Architecture & Plane Ownership (C4 L2)", "enabled": True},
            {"id": "sec-2", "type": "section", "title": "Business Imperative, Operating Model & Core Guardrails", "enabled": True},
            {"id": "diag-concept", "type": "diagram", "kind": "concept", "title": "Executive Operating Model & Core Guardrails", "enabled": True},
            {"id": "sec-3", "type": "section", "title": "Governance, Compliance & Sovereign Perimeter", "enabled": True},
            {"id": "diag-security", "type": "diagram", "kind": "security", "title": "Trust Perimeter & Defense-in-Depth Boundary", "enabled": True},
            {"id": "sec-4", "type": "section", "title": "TCO, FinOps & 30-60-90 Day Adoption Roadmap", "enabled": True},
            {"id": "diag-cloudarch", "type": "diagram", "kind": "cloudarch", "title": "Cloud Architecture Center Hub-and-Spoke Blueprint", "enabled": False},
            {"id": "diag-sequence", "type": "diagram", "kind": "sequence", "title": "Request Lifecycle Sequence (C4 L3)", "enabled": False},
            {"id": "diag-wire", "type": "diagram", "kind": "wire", "title": "Wire-Protocol & Schema Transformation (C4 L4)", "enabled": False},
            {"id": "diag-async", "type": "diagram", "kind": "async", "title": "Async Lifecycle, Export & Recovery Loop", "enabled": False},
        ],
    },
    {
        "id": "security_deep_dive",
        "name": "Security & Zero-Trust Deep-Dive",
        "shortName": "Security & Zero-Trust",
        "badge": "L300–L400 • Zero-Trust",
        "description": "Threat-driven security deep-dive opening with the Zero-Trust Reference Platform Architecture & Plane Ownership map, followed by disaggregated blast-radius invariants, layered perimeter controls, attack interception sequence, wire locks, and hardened IaC.",
        "defaultDomain": "Cloud Security & Zero Trust",
        "defaultAudience": "CISOs & Security Architects",
        "includeStarterCode": True,
        "recommendedOutline": [
            {"id": "sec-1", "type": "section", "title": "Zero-Trust Reference Platform Architecture & Plane Ownership", "enabled": True},
            {"id": "diag-architecture", "type": "diagram", "kind": "architecture", "title": "Reference Platform Architecture & Plane Ownership (C4 L2)", "enabled": True},
            {"id": "sec-2", "type": "section", "title": "Threat Scenario & Disaggregated Blast-Radius Model", "enabled": True},
            {"id": "diag-concept", "type": "diagram", "kind": "concept", "title": "Disaggregated Brain, Hands & Vault Invariant Lock", "enabled": True},
            {"id": "sec-3", "type": "section", "title": "Layered Trust Perimeter & Threat Matrix", "enabled": True},
            {"id": "diag-security", "type": "diagram", "kind": "security", "title": "Trust Perimeter & Threat Control Matrix (C4 L1)", "enabled": True},
            {"id": "sec-4", "type": "section", "title": "End-to-End Attack Interception Sequence", "enabled": True},
            {"id": "diag-sequence", "type": "diagram", "kind": "sequence", "title": "Failure & Enforcement Sequence (C4 L3)", "enabled": True},
            {"id": "sec-5", "type": "section", "title": "Wire-Level Token, Memory & IaC Kill-Switches", "enabled": True},
            {"id": "diag-wire", "type": "diagram", "kind": "wire", "title": "Wire-Protocol & Scope Enforcement (C4 L4)", "enabled": True},
            {"id": "diag-cloudarch", "type": "diagram", "kind": "cloudarch", "title": "Cloud Architecture Center Hub-and-Spoke Blueprint", "enabled": False},
            {"id": "diag-async", "type": "diagram", "kind": "async", "title": "Async Lifecycle, Export & Recovery Loop", "enabled": False},
        ],
    },
    {
        "id": "product_launch",
        "name": "Product Launch / What's New Guide",
        "shortName": "Product Launch",
        "badge": "L200 • Feature Launch",
        "description": "Crisp feature-announcement and developer quickstart opening with the Reference Platform Integration Architecture, followed by the core capability mental model and end-to-end execution flow.",
        "defaultDomain": "Multi-Tenant Agentic AI",
        "defaultAudience": "Solutions Architects & Platform Engineers",
        "includeStarterCode": False,
        "recommendedOutline": [
            {"id": "sec-1", "type": "section", "title": "Reference Platform Integration Architecture & Plane Ownership", "enabled": True},
            {"id": "diag-architecture", "type": "diagram", "kind": "architecture", "title": "Reference Platform Architecture & Plane Ownership (C4 L2)", "enabled": True},
            {"id": "sec-2", "type": "section", "title": "What's Launching & Core Developer Mental Model", "enabled": True},
            {"id": "diag-concept", "type": "diagram", "kind": "concept", "title": "Core Capability & Developer Mental Model", "enabled": True},
            {"id": "sec-3", "type": "section", "title": "How It Works Under the Hood on Google Cloud", "enabled": True},
            {"id": "diag-sequence", "type": "diagram", "kind": "sequence", "title": "End-to-End Quickstart Execution Flow", "enabled": True},
            {"id": "sec-4", "type": "section", "title": "Production Guardrails & Get Started Today", "enabled": True},
            {"id": "diag-cloudarch", "type": "diagram", "kind": "cloudarch", "title": "Cloud Reference Topology", "enabled": False},
            {"id": "diag-security", "type": "diagram", "kind": "security", "title": "Trust Perimeter & Security Boundary", "enabled": False},
            {"id": "diag-wire", "type": "diagram", "kind": "wire", "title": "Wire-Protocol & Schema Transformation", "enabled": False},
            {"id": "diag-async", "type": "diagram", "kind": "async", "title": "Async Lifecycle, Export & Recovery Loop", "enabled": False},
        ],
    },
    {
        "id": "case_study_postmortem",
        "name": "Benchmark, Case Study & Incident RCA",
        "shortName": "Benchmark & RCA",
        "badge": "L200–L300 • Engineering Story",
        "description": "Narrative engineering postmortem, benchmark deep-dive, or workload transformation story opening with the Remediated Reference Platform Architecture, followed by root-cause delta, hardened cloud topology, and measured impact.",
        "defaultDomain": "Serverless & Platform Eng",
        "defaultAudience": "Cloud Infrastructure & SRE",
        "includeStarterCode": False,
        "recommendedOutline": [
            {"id": "sec-1", "type": "section", "title": "Remediated Reference Platform Architecture & Plane Ownership", "enabled": True},
            {"id": "diag-architecture", "type": "diagram", "kind": "architecture", "title": "Reference Platform Architecture & Plane Ownership (C4 L2)", "enabled": True},
            {"id": "sec-2", "type": "section", "title": "Incident Timeline, Root-Cause Analysis & Architecture Delta", "enabled": True},
            {"id": "diag-concept", "type": "diagram", "kind": "concept", "title": "Root-Cause & Before-vs-After Architecture Delta", "enabled": True},
            {"id": "sec-3", "type": "section", "title": "Hardened Production Cloud Network & VPC Topology", "enabled": True},
            {"id": "diag-cloudarch", "type": "diagram", "kind": "cloudarch", "title": "Hardened Production Cloud Topology", "enabled": True},
            {"id": "sec-4", "type": "section", "title": "Failure Mechanics & Operational Guardrails", "enabled": True},
            {"id": "sec-5", "type": "section", "title": "Measured Latency, Reliability & Key Lessons Learned", "enabled": True},
            {"id": "diag-sequence", "type": "diagram", "kind": "sequence", "title": "Remediated Request Execution Sequence", "enabled": False},
            {"id": "diag-security", "type": "diagram", "kind": "security", "title": "Trust Perimeter & Security Boundary", "enabled": False},
            {"id": "diag-wire", "type": "diagram", "kind": "wire", "title": "Wire-Protocol & Schema Transformation", "enabled": False},
            {"id": "diag-async", "type": "diagram", "kind": "async", "title": "Async Lifecycle, Export & Recovery Loop", "enabled": False},
        ],
    },
    {
        "id": "ai_agent_workflow",
        "name": "Multi-Agent & AI Workflow Blueprint",
        "shortName": "Multi-Agent Workflow",
        "badge": "L300–L400 • ADK / MCP / A2A",
        "description": "End-to-end multi-agent orchestration blueprint opening with the Reference Platform Architecture, followed by planner/worker topology, MCP & A2A tool federation, human-in-the-loop approvals, memory scoping, and async evaluation loops.",
        "defaultDomain": "Multi-Tenant Agentic AI",
        "defaultAudience": "Solutions Architects & AI Engineers",
        "includeStarterCode": True,
        "recommendedOutline": [
            {"id": "sec-1", "type": "section", "title": "Multi-Agent Reference Platform Architecture & Plane Ownership", "enabled": True},
            {"id": "diag-architecture", "type": "diagram", "kind": "architecture", "title": "Reference Platform Architecture & Plane Ownership (C4 L2)", "enabled": True},
            {"id": "sec-2", "type": "section", "title": "Agent Roles, Planner-Worker Decomposition & Memory Model", "enabled": True},
            {"id": "diag-concept", "type": "diagram", "kind": "concept", "title": "Multi-Agent Decomposition, State & Guardrail Model", "enabled": True},
            {"id": "sec-3", "type": "section", "title": "Google Cloud MCP Tool Gateway & A2A Federation Topology", "enabled": True},
            {"id": "diag-cloudarch", "type": "diagram", "kind": "cloudarch", "title": "Hub-and-Spoke Agent & MCP Tool Federation Topology", "enabled": True},
            {"id": "sec-4", "type": "section", "title": "End-to-End Tool Invocation, OBO Auth & HITL Approval Trace", "enabled": True},
            {"id": "diag-sequence", "type": "diagram", "kind": "sequence", "title": "Agent-to-Tool Execution & HITL Sequence (C4 L3)", "enabled": True},
            {"id": "sec-5", "type": "section", "title": "Async Long-Running Workflows, Retries & Eval Feedback Loop", "enabled": True},
            {"id": "diag-async", "type": "diagram", "kind": "async", "title": "Async Orchestration, Checkpointing & Eval Loop", "enabled": True},
            {"id": "diag-security", "type": "diagram", "kind": "security", "title": "Trust Perimeter & Policy Boundary (C4 L1)", "enabled": False},
            {"id": "diag-wire", "type": "diagram", "kind": "wire", "title": "Wire-Protocol & JSON-RPC Payload Locks (C4 L4)", "enabled": False},
        ],
    },
    {
        "id": "finops_tco_guide",
        "name": "FinOps, TCO & Unit-Economics Guide",
        "shortName": "FinOps & TCO",
        "badge": "L200–L300 • Executive & FinOps",
        "description": "Quantitative cloud & AI unit-economics guide opening with the Cost-Attributed Reference Architecture, followed by token/prefix-cache levers, GPU & serverless capacity trade-offs, quota bulkheads, and chargeback telemetry pipelines.",
        "defaultDomain": "Cloud FinOps & Platform Economics",
        "defaultAudience": "VPs of Engineering, FinOps & Architects",
        "includeStarterCode": False,
        "recommendedOutline": [
            {"id": "sec-1", "type": "section", "title": "Cost-Attributed Reference Platform Architecture & Plane Ownership", "enabled": True},
            {"id": "diag-architecture", "type": "diagram", "kind": "architecture", "title": "Reference Platform Architecture & Plane Ownership (C4 L2)", "enabled": True},
            {"id": "sec-2", "type": "section", "title": "Unit-Economics Model, Prefix Caching & Model Routing Levers", "enabled": True},
            {"id": "diag-concept", "type": "diagram", "kind": "concept", "title": "Cost Drivers, Caching Tiers & Utilization Mental Model", "enabled": True},
            {"id": "sec-3", "type": "section", "title": "Capacity Pooling, GPU Elasticity & Quota Bulkhead Topology", "enabled": True},
            {"id": "diag-cloudarch", "type": "diagram", "kind": "cloudarch", "title": "Multi-Tier Capacity & Metering Cloud Topology", "enabled": True},
            {"id": "sec-4", "type": "section", "title": "Automated Usage Metering, Showback & Budget Alert Loop", "enabled": True},
            {"id": "diag-async", "type": "diagram", "kind": "async", "title": "Async Metering, Attribution & Anomaly Guardrail Loop", "enabled": True},
            {"id": "sec-5", "type": "section", "title": "Optimization Checklist & 90-Day FinOps Governance Roadmap", "enabled": True},
            {"id": "diag-security", "type": "diagram", "kind": "security", "title": "Trust Perimeter & Quota Boundary", "enabled": False},
            {"id": "diag-sequence", "type": "diagram", "kind": "sequence", "title": "Per-Request Token Budget Enforcement Trace", "enabled": False},
            {"id": "diag-wire", "type": "diagram", "kind": "wire", "title": "Billing Ledger Schema & Metadata Tags", "enabled": False},
        ],
    },
    {
        "id": "competitive_migration",
        "name": "Cross-Cloud & Competitive Migration",
        "shortName": "Cross-Cloud Migration",
        "badge": "L300 • AWS / Azure ↔ GCP",
        "description": "Side-by-side multi-cloud parity and migration blueprint opening with the Target Google Cloud Reference Architecture, followed by service mapping (AWS/Azure/Snowflake/Databricks ↔ GCP), dual-run network bridge, and zero-downtime cutover sequence.",
        "defaultDomain": "Multi-Cloud & Hybrid Architecture",
        "defaultAudience": "Enterprise Architects & Migration Leads",
        "includeStarterCode": True,
        "recommendedOutline": [
            {"id": "sec-1", "type": "section", "title": "Target Google Cloud Reference Architecture & Plane Ownership", "enabled": True},
            {"id": "diag-architecture", "type": "diagram", "kind": "architecture", "title": "Target Reference Platform Architecture (C4 L2)", "enabled": True},
            {"id": "sec-2", "type": "section", "title": "Capability Parity Matrix, Egress & Lock-In Trade-Offs", "enabled": True},
            {"id": "diag-concept", "type": "diagram", "kind": "concept", "title": "Source-vs-Target Architectural Parity & Delta Map", "enabled": True},
            {"id": "sec-3", "type": "section", "title": "Interconnect, Federation & Dual-Run Cloud Network Topology", "enabled": True},
            {"id": "diag-cloudarch", "type": "diagram", "kind": "cloudarch", "title": "Cross-Cloud Bridge & Federated Identity Topology", "enabled": True},
            {"id": "sec-4", "type": "section", "title": "Zero-Downtime Shadow Traffic, Validation & Cutover Sequence", "enabled": True},
            {"id": "diag-sequence", "type": "diagram", "kind": "sequence", "title": "Phased Migration, Cutover & Rollback Sequence (C4 L3)", "enabled": True},
            {"id": "sec-5", "type": "section", "title": "Decommissioning Checklist & Hardened Terraform Starter", "enabled": True},
            {"id": "diag-security", "type": "diagram", "kind": "security", "title": "Cross-Cloud Identity & Trust Boundary", "enabled": False},
            {"id": "diag-wire", "type": "diagram", "kind": "wire", "title": "Schema & Payload Translation Contract", "enabled": False},
            {"id": "diag-async", "type": "diagram", "kind": "async", "title": "Async CDC Backfill & Reconciliation Loop", "enabled": False},
        ],
    },
    {
        "id": "compliance_governance",
        "name": "Compliance & Regulatory Blueprint",
        "shortName": "Compliance & Reg",
        "badge": "L300 • HIPAA / SOC2 / EU AI Act",
        "description": "Audit-ready regulatory architecture blueprint opening with the Sovereign Reference Architecture, followed by control mapping (21 CFR Part 11, HIPAA, PCI-DSS, EU AI Act, DORA, DRZ), enforcement sequence, cryptographic evidence artifacts, and policy-as-code.",
        "defaultDomain": "Regulated Compliance & Sovereign AI",
        "defaultAudience": "CISOs, Risk/Compliance & Regulated Architects",
        "includeStarterCode": True,
        "recommendedOutline": [
            {"id": "sec-1", "type": "section", "title": "Sovereign Reference Platform Architecture & Plane Ownership", "enabled": True},
            {"id": "diag-architecture", "type": "diagram", "kind": "architecture", "title": "Sovereign Reference Platform Architecture (C4 L2)", "enabled": True},
            {"id": "sec-2", "type": "section", "title": "Regulatory Control Matrix & Sovereign Trust Boundaries", "enabled": True},
            {"id": "diag-security", "type": "diagram", "kind": "security", "title": "Multi-Layer Trust Perimeter & Control Boundary (C4 L1)", "enabled": True},
            {"id": "sec-3", "type": "section", "title": "CMEK Key Custody, Audit Logging & Access Attestation Trace", "enabled": True},
            {"id": "diag-sequence", "type": "diagram", "kind": "sequence", "title": "Policy Gate, CMEK Verification & Audit Sequence (C4 L3)", "enabled": True},
            {"id": "sec-4", "type": "section", "title": "Immutable Evidence Payloads, DLP Redaction & Schema Locks", "enabled": True},
            {"id": "diag-wire", "type": "diagram", "kind": "wire", "title": "Signed Audit Record & Wire-Level Redaction (C4 L4)", "enabled": True},
            {"id": "sec-5", "type": "section", "title": "Auditor Verification Runbook & Policy-as-Code Controls", "enabled": True},
            {"id": "diag-concept", "type": "diagram", "kind": "concept", "title": "Shared Responsibility & Governance Model", "enabled": False},
            {"id": "diag-cloudarch", "type": "diagram", "kind": "cloudarch", "title": "Assured Workloads & Regional VPC-SC Topology", "enabled": False},
            {"id": "diag-async", "type": "diagram", "kind": "async", "title": "Continuous Compliance Drift & Evidence Export Loop", "enabled": False},
        ],
    },
    {
        "id": "industry_solution",
        "name": "Industry / Vertical Solution Blueprint",
        "shortName": "Industry Solution",
        "badge": "L200–L400 • Vertical AI",
        "description": "Domain-native enterprise solution blueprint (Pharma/Life Sciences, FSI, Healthcare, Retail, Manufacturing) opening with the End-to-End Reference Platform Architecture, followed by domain value funnel, cloud stack topology, compliance boundary, and operational workflow.",
        "defaultDomain": "Industry Vertical AI Solutions",
        "defaultAudience": "Industry Architects, CXOs & Engineering Leads",
        "includeStarterCode": True,
        "recommendedOutline": [
            {"id": "sec-1", "type": "section", "title": "End-to-End Vertical Reference Architecture & Plane Ownership", "enabled": True},
            {"id": "diag-architecture", "type": "diagram", "kind": "architecture", "title": "Reference Platform Architecture & Plane Ownership (C4 L2)", "enabled": True},
            {"id": "sec-2", "type": "section", "title": "Domain Business Workflow, Impact Funnel & Target KPIs", "enabled": True},
            {"id": "diag-concept", "type": "diagram", "kind": "concept", "title": "Domain Workflow, Decision Stages & Value Model", "enabled": True},
            {"id": "sec-3", "type": "section", "title": "Google Cloud Data, AI & Integration Topology", "enabled": True},
            {"id": "diag-cloudarch", "type": "diagram", "kind": "cloudarch", "title": "Production Cloud & Domain System Integration Topology", "enabled": True},
            {"id": "sec-4", "type": "section", "title": "Industry Security, Data Residency & Governance Controls", "enabled": True},
            {"id": "diag-security", "type": "diagram", "kind": "security", "title": "Regulated Perimeter & Data Governance Boundary (C4 L1)", "enabled": True},
            {"id": "sec-5", "type": "section", "title": "End-to-End Closed-Loop Operational Execution Sequence", "enabled": True},
            {"id": "diag-sequence", "type": "diagram", "kind": "sequence", "title": "Closed-Loop Domain Execution Trace (C4 L3)", "enabled": True},
            {"id": "diag-wire", "type": "diagram", "kind": "wire", "title": "Domain Schema & Interop Payload Contract (C4 L4)", "enabled": False},
            {"id": "diag-async", "type": "diagram", "kind": "async", "title": "Async Batch Processing & Human Review Loop", "enabled": False},
        ],
    },
    {
        "id": "llmops_eval_pipeline",
        "name": "LLMOps & Evaluation Pipeline",
        "shortName": "LLMOps & Evals",
        "badge": "L300 • CI/CD & Quality Gates",
        "description": "Production AI quality engineering blueprint opening with the Reference LLMOps Platform Architecture, followed by golden-dataset curation, orthogonal LLM-as-a-Judge gates, online/offline evaluation flow, shadow rollouts, and continuous drift remediation.",
        "defaultDomain": "AI/MLOps & Evaluation Engineering",
        "defaultAudience": "ML/AI Engineers, SREs & Platform Leads",
        "includeStarterCode": True,
        "recommendedOutline": [
            {"id": "sec-1", "type": "section", "title": "Reference LLMOps & Evaluation Platform Architecture", "enabled": True},
            {"id": "diag-architecture", "type": "diagram", "kind": "architecture", "title": "Reference Platform Architecture & Plane Ownership (C4 L2)", "enabled": True},
            {"id": "sec-2", "type": "section", "title": "Golden Datasets, Rubric Design & Orthogonal Judge Model", "enabled": True},
            {"id": "diag-concept", "type": "diagram", "kind": "concept", "title": "Multi-Layer Evaluation Pyramid & Release Gate Model", "enabled": True},
            {"id": "sec-3", "type": "section", "title": "CI/CD Gate Execution, Canary & Shadow Rollout Trace", "enabled": True},
            {"id": "diag-sequence", "type": "diagram", "kind": "sequence", "title": "Automated Eval Gate & Progressive Rollout Sequence (C4 L3)", "enabled": True},
            {"id": "sec-4", "type": "section", "title": "Production Drift Telemetry, Red-Teaming & Regression Loop", "enabled": True},
            {"id": "diag-async", "type": "diagram", "kind": "async", "title": "Continuous Feedback, Labeling & Retraining Loop", "enabled": True},
            {"id": "sec-5", "type": "section", "title": "Pass/Fail Thresholds, SLOs & Reproducible Eval Harness", "enabled": True},
            {"id": "diag-cloudarch", "type": "diagram", "kind": "cloudarch", "title": "Vertex AI Eval & Artifact Registry Topology", "enabled": False},
            {"id": "diag-security", "type": "diagram", "kind": "security", "title": "PII Scrubbing & Model Safety Boundary", "enabled": False},
            {"id": "diag-wire", "type": "diagram", "kind": "wire", "title": "Trace Span & Judge Verdict JSON Contract", "enabled": False},
        ],
    },
]

CATEGORY_BY_ID: Dict[str, Dict[str, Any]] = {c["id"]: c for c in BLOG_CATEGORIES}
DEFAULT_CATEGORY_ID = "reference_architecture"


def get_category(category_id: Optional[str]) -> Dict[str, Any]:
    cid = str(category_id or DEFAULT_CATEGORY_ID).strip().lower()
    return copy.deepcopy(CATEGORY_BY_ID.get(cid) or CATEGORY_BY_ID[DEFAULT_CATEGORY_ID])


def get_categories_catalog() -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for cat in BLOG_CATEGORIES:
        item = copy.deepcopy(cat)
        plan = compute_dynamic_slide_plan(item["recommendedOutline"], bool(item["includeStarterCode"]))
        item["recommendedSlideCount"] = plan["totalSlides"]
        item["recommendedDiagramCount"] = len(plan["enabledDiagrams"])
        item["recommendedSectionCount"] = sum(
            1 for x in item["recommendedOutline"] if x.get("type") == "section" and x.get("enabled")
        )
        out.append(item)
    return out


def normalize_blog_outline(
    raw_outline: Any,
    *,
    category_id: str = DEFAULT_CATEGORY_ID,
) -> List[Dict[str, Any]]:
    """
    Validates & normalizes an ordered outline[] array of interleaved sections and diagrams.
    Guarantees >= 2 enabled sections, >= 1 enabled canonical diagram, and no duplicate diagram kinds.
    """
    cat = get_category(category_id)
    if not isinstance(raw_outline, list) or not raw_outline:
        return copy.deepcopy(cat["recommendedOutline"])

    cleaned: List[Dict[str, Any]] = []
    seen_diag_kinds: set[str] = set()
    sec_counter = 0
    vis_counter = 0

    for idx, item in enumerate(raw_outline[:32]):
        if not isinstance(item, dict):
            continue
        itype = str(item.get("type") or "").strip().lower()
        enabled = bool(item.get("enabled", True))
        if itype == "section":
            sec_counter += 1
            title = str(item.get("title") or f"Architecture Section {sec_counter}").strip()[:110]
            sid = re.sub(r"[^a-zA-Z0-9_-]", "", str(item.get("id") or f"sec-{sec_counter}"))[:40] or f"sec-{sec_counter}"
            sec_entry: Dict[str, Any] = {
                "id": sid,
                "type": "section",
                "title": title,
                "enabled": enabled,
            }
            brief = str(item.get("brief") or "").strip()[:420]
            if brief:
                sec_entry["brief"] = brief
            depth_val = str(item.get("depth") or "").strip().upper()
            if depth_val in ("L200", "L300", "L400"):
                sec_entry["depth"] = depth_val
            if "includeTable" in item and item.get("includeTable") is not None:
                sec_entry["includeTable"] = bool(item.get("includeTable"))
            if "includeCode" in item and item.get("includeCode") is not None:
                sec_entry["includeCode"] = bool(item.get("includeCode"))
            code_lang = str(item.get("codeLang") or "").strip().lower()
            if code_lang in ("auto", "hcl", "python", "sql", "bash", "yaml", "formula"):
                sec_entry["codeLang"] = code_lang
            if item.get("targetWords") is not None:
                try:
                    tw = max(150, min(1200, int(item.get("targetWords"))))
                    sec_entry["targetWords"] = tw
                except (TypeError, ValueError):
                    pass
            cleaned.append(sec_entry)
        elif itype == "diagram":
            kind = str(item.get("kind") or "").strip().lower()
            if kind not in VALID_DIAGRAM_KINDS or kind in seen_diag_kinds:
                continue
            seen_diag_kinds.add(kind)
            meta = DIAGRAM_KIND_META[kind]
            title = str(item.get("title") or meta["defaultTitle"]).strip()[:110]
            diag_entry: Dict[str, Any] = {
                "id": f"diag-{kind}",
                "type": "diagram",
                "kind": kind,
                "title": title,
                "enabled": enabled,
            }
            level_val = str(item.get("level") or "").strip()[:48]
            if level_val:
                diag_entry["level"] = level_val
            flow_val = str(item.get("flow") or "").strip()[:360]
            if flow_val:
                diag_entry["flow"] = flow_val
            focus_val = str(item.get("focus") or "").strip()[:220]
            if focus_val:
                diag_entry["focus"] = focus_val
            eng_val = str(item.get("engine") or "").strip().lower()
            if eng_val in ("inherit", "canonical", "hybrid", "promptcanvas_vision"):
                diag_entry["engine"] = eng_val
            cleaned.append(diag_entry)
        elif itype == "visual":
            vrel = str(item.get("relPath") or "").strip().lstrip("/")
            if not vrel or "\\" in vrel or ".." in vrel.split("/") or not (vrel.startswith("screenshots/") or vrel.startswith("visuals/")):
                continue
            vis_counter += 1
            vid = re.sub(r"[^a-zA-Z0-9_-]", "", str(item.get("id") or f"vis-{vis_counter}"))[:40] or f"vis-{vis_counter}"
            vis_entry: Dict[str, Any] = {
                "id": vid,
                "type": "visual",
                "relPath": vrel,
                "title": str(item.get("title") or f"Domain Visual {vis_counter}").strip()[:110],
                "kicker": str(item.get("kicker") or "VERIFIED EVIDENCE & PROOF").strip()[:44].upper(),
                "enabled": enabled,
            }
            cap_val = str(item.get("caption") or "").strip()[:280]
            if cap_val:
                vis_entry["caption"] = cap_val
            cleaned.append(vis_entry)

    enabled_secs = [x for x in cleaned if x["type"] == "section" and x["enabled"]]
    if len(enabled_secs) < 2:
        for d_item in cat["recommendedOutline"]:
            if d_item["type"] == "section" and d_item["enabled"]:
                if not any(x["type"] == "section" and x["title"].lower() == d_item["title"].lower() for x in cleaned):
                    cleaned.append(copy.deepcopy(d_item))
                else:
                    for x in cleaned:
                        if x["type"] == "section" and not x["enabled"]:
                            x["enabled"] = True
                            break
            if sum(1 for x in cleaned if x["type"] == "section" and x["enabled"]) >= 2:
                break

    enabled_diags = [x for x in cleaned if x["type"] == "diagram" and x["enabled"]]
    if len(enabled_diags) < 1:
        # Ensure at least one diagram is enabled (preferring category default first diagram)
        pref_kind = next(
            (x["kind"] for x in cat["recommendedOutline"] if x["type"] == "diagram" and x["enabled"]),
            "architecture",
        )
        found = False
        for x in cleaned:
            if x["type"] == "diagram" and x["kind"] == pref_kind:
                x["enabled"] = True
                found = True
                break
        if not found:
            meta = DIAGRAM_KIND_META[pref_kind]
            cleaned.insert(1 if len(cleaned) >= 1 else 0, {
                "id": f"diag-{pref_kind}",
                "type": "diagram",
                "kind": pref_kind,
                "title": meta["defaultTitle"],
                "enabled": True,
            })

    return cleaned


def compute_dynamic_slide_plan(
    outline: List[Dict[str, Any]],
    include_starter_code: bool = True,
) -> Dict[str, Any]:
    """
    Deterministically computes the exact slide layout from enabled outline diagrams & starter-code flag.
    For reference_architecture (6 diagrams + starter code), produces the exact canonical 12-slide layout:
      Slide 1: Cover | Slide 2: BLUF | Slides 3..8: 6 Diagrams | Slide 9: Code | Slide 10: Proofs | Slide 11: Table | Slide 12: Next Steps
    """
    ordered_media_items: List[Dict[str, Any]] = []
    fig_counter = 0
    vis_idx_counter = 0
    for item in outline:
        if not isinstance(item, dict) or not item.get("enabled"):
            continue
        if item.get("type") == "diagram" and item.get("kind") in VALID_DIAGRAM_KINDS:
            fig_counter += 1
            d_obj: Dict[str, Any] = {
                "_mtype": "diagram",
                "kind": item["kind"],
                "title": item.get("title") or DIAGRAM_KIND_META[item["kind"]]["defaultTitle"],
                "layer": item.get("level") or DIAGRAM_KIND_META[item["kind"]]["layer"],
                "figureNum": fig_counter,
            }
            if item.get("flow"):
                d_obj["flow"] = str(item["flow"])[:360]
            if item.get("focus"):
                d_obj["focus"] = str(item["focus"])[:220]
            if item.get("engine") and item.get("engine") != "inherit":
                d_obj["engine"] = str(item["engine"])
            ordered_media_items.append(d_obj)
        elif item.get("type") == "visual" and str(item.get("relPath") or "").strip():
            vis_idx_counter += 1
            v_obj: Dict[str, Any] = {
                "_mtype": "visual",
                "id": str(item.get("id") or f"vis-{vis_idx_counter}"),
                "relPath": str(item["relPath"]).strip().lstrip("/"),
                "title": str(item.get("title") or f"Verified Screenshot {vis_idx_counter}"),
                "kicker": str(item.get("kicker") or "VERIFIED EVIDENCE & PROOF").upper(),
                "visualNum": vis_idx_counter,
            }
            if item.get("caption"):
                v_obj["caption"] = str(item["caption"])[:280]
            ordered_media_items.append(v_obj)

    if fig_counter == 0:
        ordered_media_items.insert(0, {
            "_mtype": "diagram",
            "kind": "architecture",
            "title": DIAGRAM_KIND_META["architecture"]["defaultTitle"],
            "layer": DIAGRAM_KIND_META["architecture"]["layer"],
            "figureNum": 1,
        })

    enabled_diags: List[Dict[str, Any]] = []
    enabled_visuals: List[Dict[str, Any]] = []
    diagram_slide_map: Dict[str, int] = {}
    slide_to_diagram: Dict[int, str] = {}
    visual_slide_map: Dict[str, int] = {}
    cur = 3
    for m_item in ordered_media_items:
        if m_item["_mtype"] == "diagram":
            d = {k: v for k, v in m_item.items() if k != "_mtype"}
            diagram_slide_map[d["kind"]] = cur
            slide_to_diagram[cur] = d["kind"]
            d["slideNumber"] = cur
            enabled_diags.append(d)
            cur += 1
        else:
            v = {k: v for k, v in m_item.items() if k != "_mtype"}
            v["slideNumber"] = cur
            visual_slide_map[v["relPath"]] = cur
            enabled_visuals.append(v)
            cur += 1

    code_slide: Optional[int] = None
    if include_starter_code:
        code_slide = cur
        cur += 1

    proof_slide = cur
    cur += 1
    table_slide = cur
    cur += 1
    closing_slide = cur

    plan_out: Dict[str, Any] = {
        "totalSlides": closing_slide,
        "coverSlide": 1,
        "blufSlide": 2,
        "diagramSlides": [d["slideNumber"] for d in enabled_diags],
        "diagramSlideMap": diagram_slide_map,
        "slideToDiagram": {str(k): v for k, v in slide_to_diagram.items()},
        "enabledDiagrams": enabled_diags,
        "enabledDiagramKinds": [d["kind"] for d in enabled_diags],
        "includeStarterCode": bool(include_starter_code),
        "codeSlide": code_slide,
        "proofSlide": proof_slide,
        "tableSlide": table_slide,
        "closingSlide": closing_slide,
    }
    if enabled_visuals:
        plan_out["enabledVisuals"] = enabled_visuals
        plan_out["visualSlides"] = [v["slideNumber"] for v in enabled_visuals]
        plan_out["visualSlideMap"] = visual_slide_map
    return plan_out


def hydrate_legacy_manifest_plan(manifest: Dict[str, Any]) -> Dict[str, Any]:
    """Backwards-compat hydrator for older GCS manifests that predate category/outline/slidePlan."""
    if isinstance(manifest.get("slidePlan"), dict) and isinstance(manifest.get("outline"), list):
        return manifest
    cat_id = str(manifest.get("category") or DEFAULT_CATEGORY_ID)
    diags = manifest.get("diagrams") if isinstance(manifest.get("diagrams"), dict) else {}
    legacy_six = ["architecture", "cloudarch", "sequence", "security", "wire", "async"]
    enabled_kinds = [k for k in VALID_DIAGRAM_KINDS if k in diags] or legacy_six
    bp = manifest.get("blueprint") if isinstance(manifest.get("blueprint"), dict) else {}
    secs = bp.get("sections") if isinstance(bp.get("sections"), list) else []
    inc_code = bool((manifest.get("starterMeta") or {}).get("files"))
    outline: List[Dict[str, Any]] = []
    # Interleave existing sections with enabled diagrams cleanly
    if secs:
        for i, s in enumerate(secs):
            outline.append({
                "id": f"sec-{i + 1}",
                "type": "section",
                "title": str(s.get("heading") or f"Section {i + 1}")[:110],
                "enabled": True,
            })
            if i < len(enabled_kinds):
                dk = enabled_kinds[i]
                outline.append({
                    "id": f"diag-{dk}",
                    "type": "diagram",
                    "kind": dk,
                    "title": str((diags.get(dk) or {}).get("title") or DIAGRAM_KIND_META[dk]["defaultTitle"]),
                    "enabled": True,
                })
        for dk in enabled_kinds[len(secs):]:
            outline.append({
                "id": f"diag-{dk}",
                "type": "diagram",
                "kind": dk,
                "title": str((diags.get(dk) or {}).get("title") or DIAGRAM_KIND_META[dk]["defaultTitle"]),
                "enabled": True,
            })
    else:
        outline = get_category(cat_id)["recommendedOutline"]
    manifest["category"] = cat_id
    manifest["outline"] = outline
    slides_len = len(bp.get("slides") or [])
    if slides_len == 9:
        manifest["slidePlan"] = {
            "totalSlides": 9,
            "coverSlide": 1,
            "blufSlide": 2,
            "diagramSlides": [3, 5],
            "diagramSlideMap": {"architecture": 3, "sequence": 5},
            "slideToDiagram": {"3": "architecture", "5": "sequence"},
            "enabledDiagrams": [
                {"kind": "architecture", "title": DIAGRAM_KIND_META["architecture"]["defaultTitle"], "layer": DIAGRAM_KIND_META["architecture"]["layer"], "figureNum": 1, "slideNumber": 3},
                {"kind": "sequence", "title": DIAGRAM_KIND_META["sequence"]["defaultTitle"], "layer": DIAGRAM_KIND_META["sequence"]["layer"], "figureNum": 2, "slideNumber": 5},
            ],
            "enabledDiagramKinds": ["architecture", "sequence"],
            "includeStarterCode": inc_code,
            "codeSlide": 6 if inc_code else None,
            "proofSlide": 7,
            "tableSlide": 8,
            "closingSlide": 9,
        }
    else:
        manifest["slidePlan"] = compute_dynamic_slide_plan(outline, include_starter_code=inc_code)
    return manifest


def _is_gibberish_or_trivial(prompt: str) -> Optional[str]:
    s = str(prompt or "").strip()
    if len(s) < 12:
        return "Prompt is too short (< 12 characters). Describe the cloud architecture topic, components, or trade-offs."
    words = re.findall(r"[A-Za-z0-9][A-Za-z0-9_-]*", s)
    if len(words) < 3:
        return "Prompt needs at least 3 meaningful words describing a technical topic."
    if re.search(r"(.)\1{7,}", s):
        return "Prompt appears to contain repeated placeholder characters."
    alpha_ratio = sum(1 for c in s if c.isalpha()) / max(1, len(s))
    if alpha_ratio < 0.35:
        return "Prompt does not contain recognizable natural-language technical intent."
    return None


def _default_fallback_options(prompt: str, category_id: str) -> List[Dict[str, Any]]:
    topic = re.sub(r"\s+", " ", str(prompt or "").strip())[:90] or "Enterprise Agentic AI on Google Cloud"
    return [
        {
            "title": f"Zero-Trust Reference Architecture for {topic[:58]}",
            "category": "reference_architecture",
            "prompt": (
                f"Design a production Google Cloud Reference Architecture for {topic} using Cloud Run v2, "
                "Identity-Aware Proxy (IAP), Cloud Armor WAF, Private Service Connect, AlloyDB or Cloud Spanner "
                "tenant isolation, Cloud KMS CMEK, and OpenTelemetry audit logging with starter Terraform and Python."
            ),
            "angle": "Full-stack L300–L400 architecture with all 6 C4 diagrams and deployable starter kit.",
            "recommendedDiagrams": ["architecture", "cloudarch", "sequence", "security", "wire", "async"],
        },
        {
            "title": f"Design Patterns & FinOps Trade-Offs: {topic[:54]}",
            "category": "pattern_tradeoff",
            "prompt": (
                f"Compare pooled, hybrid, and dedicated-silo Google Cloud architecture patterns for {topic}, "
                "evaluating isolation boundaries, blast radius, quota caps, unit economics, and migration criteria "
                "for enterprise platform teams."
            ),
            "angle": "Decision-oriented L200–L300 comparison with 3 focused diagrams and zero boilerplate code.",
            "recommendedDiagrams": ["architecture", "cloudarch", "sequence"],
        },
        {
            "title": f"Executive & CISO Governance Brief: {topic[:54]}",
            "category": "executive_brief",
            "prompt": (
                f"Author an Executive and CISO briefing for {topic} on Google Cloud covering business value, "
                "zero-trust compliance controls (VPC-SC, IAM, CMEK, DLP), TCO drivers, and a 90-day phased rollout roadmap."
            ),
            "angle": "Crisp L100–L200 leadership brief with 2 executive diagrams and a 7-slide deck.",
            "recommendedDiagrams": ["architecture", "security"],
        },
    ]


def assess_prompt_preflight(
    *,
    prompt: str,
    category_id: str,
    domain: str,
    audience: str,
    enabled_diagrams: List[str],
    call_gemini_json_fn: Callable[..., Tuple[Dict[str, Any], Dict[str, Any]]],
    f13_scanner: Callable[[str], List[str]],
    sanitize_fn: Callable[[str], str],
    api_key_override: Optional[str] = None,
    preflight_model: str = "gemini-4-hydrogen",
) -> Dict[str, Any]:
    """
    Fast (<3s) live Gemini prompt assessment.
    - Immediately fails closed on F-13 secret/corp leaks.
    - Returns READY for clear, specific, well-scoped prompts (0 extra user clicks).
    - Returns 3 concrete, actionable sample options whenever prompt is vague, off-topic, or factually flawed.
    """
    clean_prompt = str(prompt or "").strip()
    cat = get_category(category_id)
    leaks = f13_scanner(clean_prompt)
    if leaks:
        return {
            "ok": True,
            "verdict": "OUT_OF_SCOPE",
            "score": 0,
            "canBypass": False,
            "reason": f"Prompt blocked by public-repo hygiene check ({', '.join(leaks[:4])}). Remove internal URLs, tokens, or personal emails.",
            "recommendedCategory": cat["id"],
            "options": _default_fallback_options("Multi-Tenant Agentic AI on Google Cloud", cat["id"]),
            "model": "static_hygiene_guard",
            "latencyMs": 0.0,
        }

    gib_reason = _is_gibberish_or_trivial(clean_prompt)
    if gib_reason:
        return {
            "ok": True,
            "verdict": "NEEDS_CLARIFICATION",
            "score": 15,
            "canBypass": False,
            "reason": gib_reason,
            "recommendedCategory": cat["id"],
            "options": _default_fallback_options("Zero-Trust Multi-Tenant AI Gateway on Google Cloud", cat["id"]),
            "model": "static_preflight_guard",
            "latencyMs": 0.0,
        }

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    cat_list = ", ".join(f"{c['id']} ({c['shortName']})" for c in BLOG_CATEGORIES)
    cat_pipe = "|".join(c["id"] for c in BLOG_CATEGORIES)
    sys_prompt = (
        f"Today is {today}. You are a fast Google Cloud Architecture Center prompt preflight assessor.\n"
        "GROUNDING FACTS (NEVER falsely reject these real 2026 GCP capabilities):\n"
        "- Gemini 4 (gemini-4-neon, gemini-4-carbon, gemini-4-argon, gemini-4-hydrogen) and Gemini 3.x (gemini-3.1-pro-preview, gemini-3-flash-preview, gemini-3-pro-image) "
        "are live global Vertex AI models; regional Gemini 2.5 (pro/flash) is retired — steer prompts referencing Gemini 2.5 to Gemini 4 or Gemini 3.x.\n"
        "- Cloud Spanner Graph (ISO GQL GRAPH_TABLE, CREATE PROPERTY GRAPH), Spanner vector search, Spanner FGAC (100 roles/db limit; NOT PostgreSQL CREATE POLICY RLS), "
        "AlloyDB for PostgreSQL (DOES support PostgreSQL FORCE ROW LEVEL SECURITY), Cloud Run v2, Identity-Aware Proxy (IAP), VPC Service Controls, Private Service Connect, "
        "Vertex AI Agent Engine, Model Armor, BigQuery RLS, and Cloud KMS CMEK are all real GA Google Cloud capabilities.\n\n"
        "TASK:\n"
        "Evaluate the user's blog prompt + selected filters and return ONLY strict RFC 8259 JSON:\n"
        '{"verdict":"READY|NEEDS_CLARIFICATION|FACTUALLY_FLAWED|OUT_OF_SCOPE",'
        '"score":0-100,'
        '"reason":"1-2 crisp sentences explaining the verdict",'
        f'"recommendedCategory":"one of: {cat_pipe}",'
        '"options":[{"title":"...","category":"...","prompt":"60-260 char complete ready-to-generate architecture prompt","angle":"1 crisp sentence","recommendedDiagrams":["concept","cloudarch"]}]}\n\n'
        "RULES:\n"
        "1. Mark READY (score >= 70) whenever the prompt clearly specifies a real cloud/AI/software architecture topic with reasonable scope — do NOT nitpick good prompts!\n"
        "2. Mark NEEDS_CLARIFICATION only if the prompt is overly generic/vague (e.g. 'write about AI' or 'cloud security') or massively overscoped.\n"
        "3. Mark FACTUALLY_FLAWED ONLY for clear technical impossibilities (e.g. 'PostgreSQL CREATE POLICY RLS on Cloud Spanner' or 'public unauthenticated allUsers for zero-trust banking').\n"
        "4. Mark OUT_OF_SCOPE for non-technical/non-cloud topics (recipes, poems, unrelated trivia).\n"
        "5. Whenever verdict != READY, ALWAYS provide EXACTLY 3 distinct, high-value options in `options` (each tailored to a concrete angle/category). "
        "When verdict == READY, `options` may be empty [].\n"
        f"Valid categories: {cat_list}.\n"
        f"Valid diagram kinds: {', '.join(VALID_DIAGRAM_KINDS)}."
    )
    user_prompt = (
        f"Selected Category: {cat['id']} ({cat['name']})\n"
        f"Selected Domain: {domain}\n"
        f"Selected Audience: {audience}\n"
        f"Selected Diagrams: {', '.join(enabled_diagrams) if enabled_diagrams else 'default'}\n"
        f"User Prompt:\n{clean_prompt}"
    )

    raw_obj, meta = call_gemini_json_fn(
        system_prompt=sys_prompt,
        user_prompt=user_prompt,
        model=preflight_model,
        api_key_override=api_key_override,
        max_output_tokens=1600,
        thinking_budget=0,
        thinking_level="LOW",
        temperature=0.15,
        timeout_s=22.0,
    )

    verdict = str(raw_obj.get("verdict") or "READY").strip().upper()
    if verdict not in ("READY", "NEEDS_CLARIFICATION", "FACTUALLY_FLAWED", "OUT_OF_SCOPE"):
        verdict = "READY"
    score_raw = raw_obj.get("score")
    score = int(score_raw) if isinstance(score_raw, (int, float)) else (85 if verdict == "READY" else 45)
    score = max(0, min(100, score))
    rec_cat = str(raw_obj.get("recommendedCategory") or cat["id"]).strip().lower()
    if rec_cat not in CATEGORY_BY_ID:
        rec_cat = cat["id"]
    reason = sanitize_fn(str(raw_obj.get("reason") or (
        "Prompt is clear, specific, and ready for full architecture generation."
        if verdict == "READY"
        else "Prompt can be sharpened — choose one of the 3 tailored architecture options below."
    )))[:280]

    parsed_opts: List[Dict[str, Any]] = []
    if verdict != "READY":
        for opt in (raw_obj.get("options") or [])[:3]:
            if not isinstance(opt, dict):
                continue
            oc = str(opt.get("category") or rec_cat).strip().lower()
            if oc not in CATEGORY_BY_ID:
                oc = rec_cat
            oprompt = sanitize_fn(str(opt.get("prompt") or "")).strip()[:800]
            otitle = sanitize_fn(str(opt.get("title") or "")).strip()[:110]
            oangle = sanitize_fn(str(opt.get("angle") or "")).strip()[:200]
            odiags = [
                str(d).strip().lower()
                for d in (opt.get("recommendedDiagrams") or [])
                if str(d).strip().lower() in VALID_DIAGRAM_KINDS
            ]
            if not odiags:
                odiags = [
                    x["kind"] for x in CATEGORY_BY_ID[oc]["recommendedOutline"]
                    if x["type"] == "diagram" and x["enabled"]
                ]
            if oprompt and len(oprompt) >= 20:
                parsed_opts.append({
                    "title": otitle or f"{CATEGORY_BY_ID[oc]['shortName']} Option",
                    "category": oc,
                    "prompt": oprompt,
                    "angle": oangle or CATEGORY_BY_ID[oc]["description"][:140],
                    "recommendedDiagrams": odiags[:7],
                })
        fb_opts = _default_fallback_options(clean_prompt, rec_cat)
        while len(parsed_opts) < 3:
            parsed_opts.append(fb_opts[len(parsed_opts) % len(fb_opts)])

    can_bypass = verdict != "OUT_OF_SCOPE"
    return {
        "ok": True,
        "verdict": verdict,
        "score": score,
        "canBypass": can_bypass,
        "reason": reason,
        "recommendedCategory": rec_cat,
        "options": parsed_opts[:3],
        "model": meta.get("model", preflight_model),
        "latencyMs": meta.get("latencyMs", 0.0),
    }
