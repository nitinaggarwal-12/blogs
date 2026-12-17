terraform {
  required_version = ">= 1.5.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 6.0.0"
    }
    random = {
      source  = "hashicorp/random"
      version = ">= 3.6.0"
    }
    time = {
      source  = "hashicorp/time"
      version = ">= 0.11.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

resource "random_id" "suffix" {
  byte_length = 3
}

locals {
  suffix = random_id.suffix.hex
  base_apis = toset([
    "artifactregistry.googleapis.com",
    "bigquery.googleapis.com",
    "cloudbuild.googleapis.com",
    "cloudkms.googleapis.com",
    "cloudresourcemanager.googleapis.com",
    "iam.googleapis.com",
    "run.googleapis.com",
  ])
  optional_apis = toset(compact([
    var.enable_live_gemini ? "aiplatform.googleapis.com" : "",
    var.enable_monitoring_alerts ? "monitoring.googleapis.com" : "",
    var.strict_jwt_tenant_binding ? "iamcredentials.googleapis.com" : "",
  ]))
  apis = setunion(local.base_apis, local.optional_apis)
  demo_tenant_sa_specs = {
    finvault     = "fv"
    retailstream = "rs"
  }
  demo_tenant_sa_map = {
    for tenant, sa in google_service_account.tenant_caller : lower(sa.email) => tenant
  }
  effective_idp_tenant_map_json = jsonencode(merge(
    local.demo_tenant_sa_map,
    jsondecode(var.idp_issuer_tenant_map_json),
  ))
}

resource "google_project_service" "required" {
  for_each           = local.apis
  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

# 1. Three Distinct Least-Privilege Service Accounts (Orchestrator -> Specialist -> MCP Gateway)
resource "google_service_account" "orchestrator_sa" {
  account_id   = "cymbal-a2a-orc-${local.suffix}"
  display_name = "Cymbal Part 4 A2A Orchestrator SA"
  depends_on   = [google_project_service.required]
}

resource "google_service_account" "specialist_sa" {
  account_id   = "cymbal-a2a-spc-${local.suffix}"
  display_name = "Cymbal Part 4 A2A Specialist SA"
  depends_on   = [google_project_service.required]
}

resource "google_service_account" "mcp_sa" {
  account_id   = "cymbal-mcp-gw-${local.suffix}"
  display_name = "Cymbal Part 4 MCP Tool Gateway SA"
  depends_on   = [google_project_service.required]
}

resource "google_project_iam_member" "specialist_vertex_user" {
  count   = var.enable_live_gemini ? 1 : 0
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.specialist_sa.email}"
}

# 1a. Optional Verified Per-Tenant Caller Service Accounts (for Live STRICT_JWT_TENANT_BINDING=1 Proofs)
resource "google_service_account" "tenant_caller" {
  for_each     = var.strict_jwt_tenant_binding && var.provision_demo_tenant_identities ? local.demo_tenant_sa_specs : {}
  account_id   = "cymbal-p4-${each.value}-${local.suffix}"
  display_name = "Cymbal Part 4 Verified Tenant Caller (${each.key})"
  depends_on   = [google_project_service.required]
}

resource "google_service_account_iam_member" "operator_impersonate_tenant" {
  for_each           = var.strict_jwt_tenant_binding && var.provision_demo_tenant_identities && var.operator_member != "" ? local.demo_tenant_sa_specs : {}
  service_account_id = google_service_account.tenant_caller[each.key].name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = var.operator_member
}

# 1b. Asymmetric Cloud KMS ES256 Signing Key (Zero Shared Secrets; MCP Gateway gets publicKeyViewer ONLY)
resource "google_kms_key_ring" "triad_ctx_kr" {
  name       = "cymbal-p4-ctx-kr-${local.suffix}"
  location   = var.region
  depends_on = [google_project_service.required]
}

resource "google_kms_crypto_key" "triad_ctx_signer" {
  name     = var.kms_protection_level == "HSM" ? "triad-ctx-es256-hsm" : "triad-ctx-es256-signer"
  key_ring = google_kms_key_ring.triad_ctx_kr.id
  purpose  = "ASYMMETRIC_SIGN"

  version_template {
    algorithm        = "EC_SIGN_P256_SHA256"
    protection_level = var.kms_protection_level
  }
}

resource "google_kms_crypto_key_iam_member" "orc_kms_signer" {
  crypto_key_id = google_kms_crypto_key.triad_ctx_signer.id
  role          = "roles/cloudkms.signerVerifier"
  member        = "serviceAccount:${google_service_account.orchestrator_sa.email}"
}

resource "google_kms_crypto_key_iam_member" "spec_kms_signer" {
  crypto_key_id = google_kms_crypto_key.triad_ctx_signer.id
  role          = "roles/cloudkms.signerVerifier"
  member        = "serviceAccount:${google_service_account.specialist_sa.email}"
}

resource "google_kms_crypto_key_iam_member" "mcp_kms_public_viewer" {
  crypto_key_id = google_kms_crypto_key.triad_ctx_signer.id
  role          = "roles/cloudkms.publicKeyViewer"
  member        = "serviceAccount:${google_service_account.mcp_sa.email}"
}

resource "time_sleep" "wait_for_kms_iam" {
  create_duration = "20s"
  depends_on = [
    google_kms_crypto_key_iam_member.orc_kms_signer,
    google_kms_crypto_key_iam_member.spec_kms_signer,
    google_kms_crypto_key_iam_member.mcp_kms_public_viewer,
  ]
}

# 2. Zero-PII BigQuery FinOps & OTel Chargeback Dataset + Table
resource "google_bigquery_dataset" "finops_dataset" {
  dataset_id                 = "cymbal_triad_finops_${local.suffix}"
  location                   = var.bq_location
  description                = "Zero-PII per-tenant token chargeback and A2A/MCP audit ledger"
  delete_contents_on_destroy = true
  depends_on                 = [google_project_service.required]
}

resource "google_bigquery_dataset_iam_member" "orc_bq_editor" {
  dataset_id = google_bigquery_dataset.finops_dataset.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.orchestrator_sa.email}"
}

resource "google_project_iam_member" "orc_bq_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.orchestrator_sa.email}"
}

resource "google_bigquery_table" "finops_chargeback" {
  dataset_id          = google_bigquery_dataset.finops_dataset.dataset_id
  table_id            = "otel_finops_chargeback"
  deletion_protection = false

  schema = jsonencode([
    { name = "trace_id", type = "STRING", mode = "REQUIRED" },
    { name = "tenant_id", type = "STRING", mode = "REQUIRED" },
    { name = "agent_id", type = "STRING", mode = "REQUIRED" },
    { name = "prompt_sha256", type = "STRING", mode = "REQUIRED" },
    { name = "input_tokens", type = "INTEGER", mode = "REQUIRED" },
    { name = "cached_tokens", type = "INTEGER", mode = "REQUIRED" },
    { name = "mcp_tool", type = "STRING", mode = "REQUIRED" },
    { name = "http_status", type = "INTEGER", mode = "REQUIRED" },
    { name = "recorded_at", type = "TIMESTAMP", mode = "REQUIRED" },
  ])
}

# 3. Tier 3: Tenant-Scoped MCP Tool Gateway (verifies OIDC + KMS ES256 public key ONLY)
resource "google_cloud_run_v2_service" "mcp_gateway" {
  name                = "cymbal-p4-mcp-gw-${local.suffix}"
  location            = var.region
  ingress             = var.cloud_run_ingress
  deletion_protection = false
  depends_on          = [time_sleep.wait_for_kms_iam]

  template {
    service_account       = google_service_account.mcp_sa.email
    execution_environment = "EXECUTION_ENVIRONMENT_GEN2"
    containers {
      image = var.image_uri
      env {
        name  = "TRIAD_ROLE"
        value = "mcp_tool_gateway"
      }
      env {
        name  = "GCP_PROJECT_ID"
        value = var.project_id
      }
      env {
        name  = "GCP_REGION"
        value = var.region
      }
      env {
        name  = "KMS_SIGNING_KEY_VERSION"
        value = "${google_kms_crypto_key.triad_ctx_signer.id}/cryptoKeyVersions/1"
      }
      env {
        name  = "KMS_PROTECTION_LEVEL"
        value = var.kms_protection_level
      }
      env {
        name  = "CLOUD_RUN_INGRESS"
        value = var.cloud_run_ingress
      }
    }
  }
}

# 4. Tier 2: A2A Specialist Agent (Spec-valid /.well-known/agent-card.json + authenticated /v1/a2a/extended-card)
resource "google_cloud_run_v2_service" "a2a_specialist" {
  name                = "cymbal-p4-a2a-spec-${local.suffix}"
  location            = var.region
  ingress             = var.cloud_run_ingress
  deletion_protection = false
  depends_on          = [google_cloud_run_v2_service.mcp_gateway]

  template {
    service_account       = google_service_account.specialist_sa.email
    execution_environment = "EXECUTION_ENVIRONMENT_GEN2"
    containers {
      image = var.image_uri
      env {
        name  = "TRIAD_ROLE"
        value = "a2a_specialist"
      }
      env {
        name  = "GCP_PROJECT_ID"
        value = var.project_id
      }
      env {
        name  = "GCP_REGION"
        value = var.region
      }
      env {
        name  = "MCP_GATEWAY_URL"
        value = google_cloud_run_v2_service.mcp_gateway.uri
      }
      env {
        name  = "KMS_SIGNING_KEY_VERSION"
        value = "${google_kms_crypto_key.triad_ctx_signer.id}/cryptoKeyVersions/1"
      }
      env {
        name  = "KMS_PROTECTION_LEVEL"
        value = var.kms_protection_level
      }
      env {
        name  = "CLOUD_RUN_INGRESS"
        value = var.cloud_run_ingress
      }
      env {
        name  = "ENABLE_LIVE_GEMINI"
        value = var.enable_live_gemini ? "1" : "0"
      }
      env {
        name  = "VERTEX_MODEL"
        value = var.vertex_model
      }
    }
  }
}

resource "google_cloud_run_v2_service_iam_member" "specialist_invoke_mcp" {
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.mcp_gateway.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.specialist_sa.email}"
}

# 5. Tier 1: A2A Root Orchestrator (Discovers Specialist Card, Mints KMS ES256 ctx+jwt, Writes Zero-PII BQ Telemetry)
resource "google_cloud_run_v2_service" "a2a_orchestrator" {
  name                = "cymbal-p4-a2a-orch-${local.suffix}"
  location            = var.region
  ingress             = var.cloud_run_ingress
  deletion_protection = false
  depends_on          = [google_cloud_run_v2_service.a2a_specialist, google_bigquery_table.finops_chargeback]

  template {
    service_account       = google_service_account.orchestrator_sa.email
    execution_environment = "EXECUTION_ENVIRONMENT_GEN2"
    containers {
      image = var.image_uri
      env {
        name  = "TRIAD_ROLE"
        value = "a2a_orchestrator"
      }
      env {
        name  = "GCP_PROJECT_ID"
        value = var.project_id
      }
      env {
        name  = "GCP_REGION"
        value = var.region
      }
      env {
        name  = "A2A_SPECIALIST_URL"
        value = google_cloud_run_v2_service.a2a_specialist.uri
      }
      env {
        name  = "BQ_DATASET"
        value = google_bigquery_dataset.finops_dataset.dataset_id
      }
      env {
        name  = "BQ_TABLE"
        value = google_bigquery_table.finops_chargeback.table_id
      }
      env {
        name  = "KMS_SIGNING_KEY_VERSION"
        value = "${google_kms_crypto_key.triad_ctx_signer.id}/cryptoKeyVersions/1"
      }
      env {
        name  = "KMS_PROTECTION_LEVEL"
        value = var.kms_protection_level
      }
      env {
        name  = "CLOUD_RUN_INGRESS"
        value = var.cloud_run_ingress
      }
      env {
        name  = "STRICT_JWT_TENANT_BINDING"
        value = var.strict_jwt_tenant_binding ? "1" : "0"
      }
      env {
        name  = "EXPECTED_OIDC_AUDIENCE"
        value = var.expected_oidc_audience
      }
      env {
        name  = "IDP_ISSUER_TENANT_MAP_JSON"
        value = local.effective_idp_tenant_map_json
      }
      env {
        name  = "ENABLE_LIVE_GEMINI"
        value = var.enable_live_gemini ? "1" : "0"
      }
      env {
        name  = "VERTEX_MODEL"
        value = var.vertex_model
      }
    }
  }
}

resource "google_cloud_run_v2_service_iam_member" "orchestrator_invoke_specialist" {
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.a2a_specialist.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.orchestrator_sa.email}"
}

resource "google_cloud_run_v2_service_iam_member" "tenant_caller_invoker" {
  for_each = var.strict_jwt_tenant_binding && var.provision_demo_tenant_identities ? local.demo_tenant_sa_specs : {}
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.a2a_orchestrator.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.tenant_caller[each.key].email}"
}

# 6. Optional Production Cloud Monitoring Notification Channel & Alert Policy (A2A Orchestrator 5xx SLO)
resource "google_monitoring_notification_channel" "ops_email" {
  count        = var.enable_monitoring_alerts && trimspace(var.alert_notification_email) != "" ? 1 : 0
  project      = var.project_id
  display_name = "Cymbal Part 4 Ops Alerts (${local.suffix})"
  type         = "email"
  labels = {
    email_address = trimspace(var.alert_notification_email)
  }
  depends_on = [google_project_service.required]
}

resource "google_monitoring_alert_policy" "triad_5xx_alert" {
  count        = var.enable_monitoring_alerts ? 1 : 0
  project      = var.project_id
  display_name = "Cymbal Part 4 Agentic Triad 5xx Alert (${local.suffix})"
  combiner     = "OR"
  notification_channels = concat(
    var.notification_channel_ids,
    [for ch in google_monitoring_notification_channel.ops_email : ch.name],
  )
  depends_on = [google_cloud_run_v2_service.a2a_orchestrator]

  conditions {
    display_name = "A2A Orchestrator 5xx responses > 1/min"
    condition_threshold {
      filter          = "resource.type = \"cloud_run_revision\" AND resource.labels.service_name = \"${google_cloud_run_v2_service.a2a_orchestrator.name}\" AND metric.type = \"run.googleapis.com/request_count\" AND metric.labels.response_code_class = \"5xx\""
      duration        = "60s"
      comparison      = "COMPARISON_GT"
      threshold_value = 1
      aggregations {
        alignment_period     = "60s"
        per_series_aligner   = "ALIGN_DELTA"
        cross_series_reducer = "REDUCE_SUM"
      }
    }
  }
}
