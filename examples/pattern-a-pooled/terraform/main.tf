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
    "firestore.googleapis.com",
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
    globex       = "gx"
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

# 1. Least-Privilege Service Account for Pattern A Pooled Cloud Run Service
resource "google_service_account" "pooled_sa" {
  account_id   = "cymbal-pool-sa-${local.suffix}"
  display_name = "Cymbal Part 1 Pattern A Pooled Runtime SA"
  depends_on   = [google_project_service.required]
}

resource "google_project_iam_member" "pooled_bq_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.pooled_sa.email}"
}

resource "google_project_iam_member" "pooled_vertex_user" {
  count   = var.enable_live_gemini ? 1 : 0
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.pooled_sa.email}"
}

resource "google_project_iam_member" "pooled_firestore_user" {
  project = var.project_id
  role    = "roles/datastore.user"
  member  = "serviceAccount:${google_service_account.pooled_sa.email}"

  condition {
    title       = "scoped-ratelimit-db-only"
    description = "Restrict Firestore access strictly to this starter's named RPM bulkhead database."
    expression  = "resource.name.startsWith(\"projects/${var.project_id}/databases/cymbal-pool-limiter-${local.suffix}\")"
  }
}

# 1b. Optional Verified Per-Tenant Caller Service Accounts (for Live STRICT_JWT_TENANT_BINDING=1 Proofs)
resource "google_service_account" "tenant_caller" {
  for_each     = var.strict_jwt_tenant_binding && var.provision_demo_tenant_identities ? local.demo_tenant_sa_specs : {}
  account_id   = "cymbal-pa-${each.value}-${local.suffix}"
  display_name = "Cymbal Pattern A Verified Tenant Caller (${each.key})"
  depends_on   = [google_project_service.required]
}

resource "google_service_account_iam_member" "operator_impersonate_tenant" {
  for_each           = var.strict_jwt_tenant_binding && var.provision_demo_tenant_identities && var.operator_member != "" ? local.demo_tenant_sa_specs : {}
  service_account_id = google_service_account.tenant_caller[each.key].name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = var.operator_member
}

# 2. Shared Multi-Tenant BigQuery Dataset + Table + Native Row-Level Access Policy
resource "google_bigquery_dataset" "pooled_dataset" {
  dataset_id                 = "cymbal_pattern_a_pooled_${local.suffix}"
  location                   = "US"
  description                = "Pattern A High-Density Pooled multi-tenant store with Row-Level Access Policy"
  delete_contents_on_destroy = true
  depends_on                 = [google_project_service.required]
}

resource "google_bigquery_dataset_iam_member" "pooled_sa_viewer" {
  dataset_id = google_bigquery_dataset.pooled_dataset.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${google_service_account.pooled_sa.email}"
}

resource "google_bigquery_table" "pooled_entities" {
  dataset_id          = google_bigquery_dataset.pooled_dataset.dataset_id
  table_id            = "pooled_rls_entities"
  deletion_protection = false

  schema = jsonencode([
    { name = "entity_id", type = "STRING", mode = "REQUIRED" },
    { name = "tenant_id", type = "STRING", mode = "REQUIRED" },
    { name = "domain", type = "STRING", mode = "REQUIRED" },
    { name = "record_summary", type = "STRING", mode = "REQUIRED" },
    { name = "classification", type = "STRING", mode = "REQUIRED" },
  ])
}

# Minimal starter policy pinning pooled_sa to 'finvault'.
# At 1,000+ tenants, replace per-tenant policies with ONE entitlement lookup-table
# ROW ACCESS POLICY to stay under BigQuery's 400 row-access policies per table hard cap.
resource "google_bigquery_row_access_policy" "finvault_rls" {
  dataset_id       = google_bigquery_dataset.pooled_dataset.dataset_id
  table_id         = google_bigquery_table.pooled_entities.table_id
  policy_id        = "finvault_tenant_rls_policy"
  filter_predicate = "tenant_id = 'finvault'"
  grantees         = ["serviceAccount:${google_service_account.pooled_sa.email}"]
}

# Unscoped operator baseline policy so deploy.sh can seed rows & verify.sh can prove BEFORE (7 rows) vs AFTER (2 rows)
resource "google_bigquery_row_access_policy" "operator_unscoped_baseline" {
  count            = var.operator_member != "" ? 1 : 0
  dataset_id       = google_bigquery_dataset.pooled_dataset.dataset_id
  table_id         = google_bigquery_table.pooled_entities.table_id
  policy_id        = "operator_unscoped_baseline_policy"
  filter_predicate = "TRUE"
  grantees         = [var.operator_member]
}

# 3. Named Firestore Database for Per-Tenant RPM Noisy-Neighbor Bulkheads (Collision-Free)
resource "google_firestore_database" "ratelimit_db" {
  project                 = var.project_id
  name                    = "cymbal-pool-limiter-${local.suffix}"
  location_id             = var.region
  type                    = "FIRESTORE_NATIVE"
  deletion_policy         = "DELETE"
  delete_protection_state = "DELETE_PROTECTION_DISABLED"
  depends_on              = [google_project_service.required]
}

# 4. Authenticated Cloud Run Gen2 Pooled Runtime (concurrency=1 full-Linux microVM)
resource "google_cloud_run_v2_service" "pooled_service" {
  name                = "cymbal-ws2-pooled-${local.suffix}"
  location            = var.region
  ingress             = var.cloud_run_ingress
  deletion_protection = false
  depends_on          = [google_project_service.required, google_bigquery_row_access_policy.finvault_rls]

  template {
    service_account                  = google_service_account.pooled_sa.email
    execution_environment            = "EXECUTION_ENVIRONMENT_GEN2"
    max_instance_request_concurrency = 1

    containers {
      image = var.image_uri

      env {
        name  = "GCP_PROJECT_ID"
        value = var.project_id
      }
      env {
        name  = "GCP_REGION"
        value = var.region
      }
      env {
        name  = "BQ_DATASET"
        value = google_bigquery_dataset.pooled_dataset.dataset_id
      }
      env {
        name  = "BQ_TABLE"
        value = google_bigquery_table.pooled_entities.table_id
      }
      env {
        name  = "FIRESTORE_DB"
        value = google_firestore_database.ratelimit_db.name
      }
      env {
        name  = "RPM_LIMIT_PER_TENANT"
        value = tostring(var.rpm_limit_per_tenant)
      }
      env {
        name  = "STRICT_JWT_TENANT_BINDING"
        value = var.strict_jwt_tenant_binding ? "1" : "0"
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
      env {
        name  = "CLOUD_RUN_INGRESS"
        value = var.cloud_run_ingress
      }
      env {
        name  = "REDIS_HOST"
        value = var.redis_host
      }
      env {
        name  = "REDIS_PORT"
        value = tostring(var.redis_port)
      }

      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
      }
    }
  }
}

resource "google_cloud_run_v2_service_iam_member" "tenant_caller_invoker" {
  for_each = var.strict_jwt_tenant_binding && var.provision_demo_tenant_identities ? local.demo_tenant_sa_specs : {}
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.pooled_service.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.tenant_caller[each.key].email}"
}

# 5. Optional Production Cloud Monitoring Notification Channel & Alert Policy (5xx Error Rate SLO)
resource "google_monitoring_notification_channel" "ops_email" {
  count        = var.enable_monitoring_alerts && trimspace(var.alert_notification_email) != "" ? 1 : 0
  project      = var.project_id
  display_name = "Cymbal Pattern A Ops Alerts (${local.suffix})"
  type         = "email"
  labels = {
    email_address = trimspace(var.alert_notification_email)
  }
  depends_on = [google_project_service.required]
}

resource "google_monitoring_alert_policy" "pooled_5xx_alert" {
  count        = var.enable_monitoring_alerts ? 1 : 0
  project      = var.project_id
  display_name = "Cymbal Pattern A Pooled 5xx Alert (${local.suffix})"
  combiner     = "OR"
  notification_channels = concat(
    var.notification_channel_ids,
    [for ch in google_monitoring_notification_channel.ops_email : ch.name],
  )
  depends_on = [google_cloud_run_v2_service.pooled_service]

  conditions {
    display_name = "Cloud Run 5xx responses > 1/min"
    condition_threshold {
      filter          = "resource.type = \"cloud_run_revision\" AND resource.labels.service_name = \"${google_cloud_run_v2_service.pooled_service.name}\" AND metric.type = \"run.googleapis.com/request_count\" AND metric.labels.response_code_class = \"5xx\""
      duration        = "60s"
      comparison      = "COMPARISON_GT"
      threshold_value = 1
      aggregations {
        alignment_period   = "60s"
        per_series_aligner = "ALIGN_RATE"
      }
    }
  }
}
