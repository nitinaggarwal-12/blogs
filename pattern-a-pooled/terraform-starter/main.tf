# =============================================================================
# Pattern A (Part 1): Reference Terraform Starter — Pooled Core Primitives
# Deploys Cloud Armor WAF policy (attach to your External HTTPS LB backend service),
# TLS + AUTH-enabled Memorystore for Redis, shared platform Cloud KMS KEK (wraps per-tenant
# app-layer AEAD DEKs), least-privilege Cloud Run Gen2 microVM gateway (concurrency=1,
# Direct VPC Egress to Redis), and BigQuery OTel audit dataset.
# NOTE: IAP + Identity Platform, External HTTPS LB attachment, and AlloyDB RLS DDL
# (see ../solution-implementation/pooled_gateway_and_rls.sql) are deployed separately.
# =============================================================================

terraform {
  required_version = ">= 1.5.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 5.30.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

# 1. Cloud Armor Edge WAF Policy (Layer 4 DDoS + Layer 7 SQLi/XSS Protection)
# Attach this policy's self_link to your External Application Load Balancer backend_service.
resource "google_compute_security_policy" "cymbal_pooled_waf" {
  name        = "cymbal-pooled-edge-waf"
  description = "Hop 1 Edge WAF protecting shared Cymbal multi-tenant agent gateway"

  rule {
    action   = "deny(403)"
    priority = 1000
    match {
      expr {
        expression = "has(request.headers['x-tenant-id']) && !has(request.headers['authorization'])"
      }
    }
    description = "Reject unauthenticated X-Tenant-ID header smuggling at Google Cloud edge"
  }

  rule {
    action   = "deny(403)"
    priority = 1100
    match {
      expr {
        expression = "evaluatePreconfiguredWaf('sqli-v33-stable') || evaluatePreconfiguredWaf('xss-v33-stable')"
      }
    }
    description = "Block SQLi and XSS payloads at edge"
  }

  rule {
    action   = "allow"
    priority = 2147483647
    match {
      versioned_expr = "SRC_IPS_V1"
      config {
        src_ip_ranges = ["*"]
      }
    }
    description = "Default allow authenticated traffic to IAP & Hop 1 PEP"
  }
}

# 2. Memorystore for Redis — Hop 3 Per-Tenant Rate & Output-Budget Bulkhead (AUTH + TLS)
resource "google_redis_instance" "tenant_token_bulkhead" {
  name                    = "cymbal-tenant-bulkhead-redis"
  tier                    = "STANDARD_HA"
  memory_size_gb          = 5
  region                  = var.region
  redis_version           = "REDIS_7_0"
  authorized_network      = var.vpc_network
  auth_enabled            = true
  transit_encryption_mode = "SERVER_AUTHENTICATION"
  labels = {
    architecture_pattern = "pattern-a-pooled"
    governance_hop       = "hop-3-finops-bulkhead"
  }
}

# 3. Shared Platform Cloud KMS Key-Encryption Key (wraps per-tenant app-layer AEAD DEKs;
#    regulated tenants needing dedicated HSM CMEK graduate to Pattern B or C)
resource "google_kms_key_ring" "cymbal_tenant_keyring" {
  name     = "cymbal-pooled-tenant-kr"
  location = var.region
}

resource "google_kms_crypto_key" "platform_dek_kek" {
  name            = "cymbal-pooled-platform-dek-kek"
  key_ring        = google_kms_key_ring.cymbal_tenant_keyring.id
  rotation_period = "7776000s" # 90 days
}

# 4. Dedicated Least-Privilege Service Account for Shared Pooled Gateway (never default SA)
resource "google_service_account" "pooled_gateway_sa" {
  account_id   = "cymbal-pooled-gw-sa"
  display_name = "Cymbal Pattern A Pooled Gateway Runtime SA"
}

# 5. Shared Cloud Run Gen2 Gateway Service (full-Linux microVM, concurrency=1, Direct VPC Egress)
resource "google_cloud_run_v2_service" "cymbal_pooled_gateway" {
  name     = "cymbal-pooled-agent-gateway"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"

  template {
    service_account                  = google_service_account.pooled_gateway_sa.email
    execution_environment            = "EXECUTION_ENVIRONMENT_GEN2" # full-Linux microVM (distinct from gVisor Agent Sandboxes / Gen1)
    max_instance_request_concurrency = 1

    vpc_access {
      egress = "PRIVATE_RANGES_ONLY"
      network_interfaces {
        network    = var.vpc_network
        subnetwork = var.vpc_subnet
      }
    }

    containers {
      image = var.gateway_container_image
      env {
        name  = "CYMBAL_TOPOLOGY_MODE"
        value = "PATTERN_A_POOLED"
      }
      env {
        name  = "REDIS_BULKHEAD_HOST"
        value = google_redis_instance.tenant_token_bulkhead.host
      }
      env {
        name  = "SHARED_CONTEXT_CACHE_NAME"
        value = var.shared_context_cache_name
      }
      env {
        name  = "PLATFORM_DEK_KEK_KEY"
        value = google_kms_crypto_key.platform_dek_kek.id
      }
    }
  }
}

# 6. BigQuery Dataset for Hop 5 OpenTelemetry Audit & Proportional FinOps Chargeback
resource "google_bigquery_dataset" "cymbal_otel_audit" {
  dataset_id  = "cymbal_agentic_finops_otel"
  location    = var.region
  description = "Hop 5 OpenTelemetry trace, token consumption, and RLS audit ledger"
}
