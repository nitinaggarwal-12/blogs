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

locals {
  spoke_project    = var.spoke_project_id != "" ? var.spoke_project_id : var.project_id
  is_cross_project = local.spoke_project != var.project_id
}

provider "google" {
  project = var.project_id
  region  = var.region
}

provider "google" {
  alias   = "spoke"
  project = local.spoke_project
  region  = var.region
}

resource "random_id" "suffix" {
  byte_length = 3
}

locals {
  suffix = random_id.suffix.hex
  base_apis = toset([
    "artifactregistry.googleapis.com",
    "cloudbuild.googleapis.com",
    "cloudkms.googleapis.com",
    "compute.googleapis.com",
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
  spoke_apis = toset(compact([
    "compute.googleapis.com",
    "iam.googleapis.com",
    "run.googleapis.com",
    var.enable_live_gemini ? "aiplatform.googleapis.com" : "",
  ]))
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

resource "google_project_service" "hub_apis" {
  for_each           = local.apis
  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

resource "google_project_service" "spoke_apis" {
  provider           = google.spoke
  for_each           = local.is_cross_project ? local.spoke_apis : toset([])
  project            = local.spoke_project
  service            = each.value
  disable_on_destroy = false
}

data "google_project" "spoke" {
  count      = local.is_cross_project ? 1 : 0
  provider   = google.spoke
  project_id = local.spoke_project
}

# 1. Least-Privilege Service Accounts (Hub Router, Shared Pool, Enterprise Spoke)
resource "google_service_account" "hub_router_sa" {
  account_id   = "cymbal-hub-rtr-${local.suffix}"
  display_name = "Cymbal Part 3 Pattern C Hub Router SA"
  depends_on   = [google_project_service.hub_apis]
}

resource "google_service_account" "backend_sa" {
  account_id   = "cymbal-hyb-bkn-${local.suffix}"
  display_name = "Cymbal Part 3 Pattern C Pool/Spoke Backend SA"
  depends_on   = [google_project_service.hub_apis]
}

resource "google_project_iam_member" "hub_firestore_user" {
  project = var.project_id
  role    = "roles/datastore.user"
  member  = "serviceAccount:${google_service_account.hub_router_sa.email}"
}

resource "google_project_iam_member" "backend_vertex_user" {
  count   = var.enable_live_gemini ? 1 : 0
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.backend_sa.email}"
}

# Cross-project spoke identity & IAM (no-op when spoke_project_id is empty / equals project_id)
resource "google_service_account" "spoke_backend_sa" {
  count        = local.is_cross_project ? 1 : 0
  provider     = google.spoke
  project      = local.spoke_project
  account_id   = "cymbal-hyb-spk-${local.suffix}"
  display_name = "Cymbal Part 3 Pattern C Cross-Project Spoke Backend SA"
  depends_on   = [google_project_service.spoke_apis]
}

resource "google_project_iam_member" "spoke_backend_vertex_user" {
  count    = local.is_cross_project && var.enable_live_gemini ? 1 : 0
  provider = google.spoke
  project  = local.spoke_project
  role     = "roles/aiplatform.user"
  member   = "serviceAccount:${google_service_account.spoke_backend_sa[0].email}"
}

resource "google_project_iam_member" "spoke_run_agent_ar_reader" {
  count      = local.is_cross_project ? 1 : 0
  project    = var.project_id
  role       = "roles/artifactregistry.reader"
  member     = "serviceAccount:service-${data.google_project.spoke[0].number}@serverless-robot-prod.iam.gserviceaccount.com"
  depends_on = [google_project_service.spoke_apis]
}

# 1a. Optional Verified Per-Tenant Caller Service Accounts (for Live STRICT_JWT_TENANT_BINDING=1 Proofs)
resource "google_service_account" "tenant_caller" {
  for_each     = var.strict_jwt_tenant_binding && var.provision_demo_tenant_identities ? local.demo_tenant_sa_specs : {}
  account_id   = "cymbal-pc-${each.value}-${local.suffix}"
  display_name = "Cymbal Pattern C Verified Tenant Caller (${each.key})"
  depends_on   = [google_project_service.hub_apis]
}

resource "google_service_account_iam_member" "operator_impersonate_tenant" {
  for_each           = var.strict_jwt_tenant_binding && var.provision_demo_tenant_identities && var.operator_member != "" ? local.demo_tenant_sa_specs : {}
  service_account_id = google_service_account.tenant_caller[each.key].name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = var.operator_member
}

# 1b. Asymmetric Cloud KMS ES256 Signing Key (Zero Shared Secrets on Downstream Backends)
resource "google_kms_key_ring" "ctx_kr" {
  name       = "cymbal-patc-ctx-kr-${local.suffix}"
  location   = var.region
  depends_on = [google_project_service.hub_apis]
}

resource "google_kms_crypto_key" "ctx_signer" {
  name     = var.kms_protection_level == "HSM" ? "ctx-jwt-es256-hsm" : "ctx-jwt-es256-signer"
  key_ring = google_kms_key_ring.ctx_kr.id
  purpose  = "ASYMMETRIC_SIGN"

  version_template {
    algorithm        = "EC_SIGN_P256_SHA256"
    protection_level = var.kms_protection_level
  }
}

resource "google_kms_crypto_key_iam_member" "hub_kms_signer" {
  crypto_key_id = google_kms_crypto_key.ctx_signer.id
  role          = "roles/cloudkms.signerVerifier"
  member        = "serviceAccount:${google_service_account.hub_router_sa.email}"
}

resource "google_kms_crypto_key_iam_member" "backend_kms_public_viewer" {
  crypto_key_id = google_kms_crypto_key.ctx_signer.id
  role          = "roles/cloudkms.publicKeyViewer"
  member        = "serviceAccount:${google_service_account.backend_sa.email}"
}

resource "google_kms_crypto_key_iam_member" "spoke_backend_kms_public_viewer" {
  count         = local.is_cross_project ? 1 : 0
  crypto_key_id = google_kms_crypto_key.ctx_signer.id
  role          = "roles/cloudkms.publicKeyViewer"
  member        = "serviceAccount:${google_service_account.spoke_backend_sa[0].email}"
}

resource "time_sleep" "wait_for_kms_iam" {
  create_duration = "20s"
  depends_on = [
    google_kms_crypto_key_iam_member.hub_kms_signer,
    google_kms_crypto_key_iam_member.backend_kms_public_viewer,
    google_kms_crypto_key_iam_member.spoke_backend_kms_public_viewer,
  ]
}

# 2. Isolated Hub VPC (10.10.0.0/20) & Enterprise Spoke VPC (10.140.0.0/24) — Zero VPC Peering
resource "google_compute_network" "hub_vpc" {
  name                    = "cymbal-patc-hub-vpc-${local.suffix}"
  auto_create_subnetworks = false
  depends_on              = [google_project_service.hub_apis]
}

resource "google_compute_subnetwork" "hub_subnet" {
  name                     = "cymbal-patc-hub-sub-${local.suffix}"
  ip_cidr_range            = "10.10.0.0/20"
  region                   = var.region
  network                  = google_compute_network.hub_vpc.id
  private_ip_google_access = true
}

resource "google_compute_network" "spoke_vpc" {
  provider                = google.spoke
  name                    = "cymbal-patc-spoke-vpc-${local.suffix}"
  auto_create_subnetworks = false
  depends_on              = [google_project_service.hub_apis, google_project_service.spoke_apis]
}

resource "google_compute_subnetwork" "spoke_app_subnet" {
  provider                 = google.spoke
  name                     = "cymbal-patc-spoke-app-${local.suffix}"
  ip_cidr_range            = "10.140.0.0/24"
  region                   = var.region
  network                  = google_compute_network.spoke_vpc.id
  private_ip_google_access = true
}

resource "google_compute_subnetwork" "spoke_proxy_only" {
  provider      = google.spoke
  name          = "cymbal-patc-spoke-proxy-${local.suffix}"
  ip_cidr_range = "10.140.2.0/24"
  region        = var.region
  network       = google_compute_network.spoke_vpc.id
  purpose       = "REGIONAL_MANAGED_PROXY"
  role          = "ACTIVE"
}

resource "google_compute_subnetwork" "spoke_psc_nat" {
  provider      = google.spoke
  name          = "cymbal-patc-spoke-psc-nat-${local.suffix}"
  ip_cidr_range = "10.140.10.0/28"
  region        = var.region
  network       = google_compute_network.spoke_vpc.id
  purpose       = "PRIVATE_SERVICE_CONNECT"
}

# 3. Shared Pool & Private Enterprise Spoke Cloud Run Gen2 Backends
resource "google_cloud_run_v2_service" "shared_pool" {
  name                = "cymbal-ws4-pool-${local.suffix}"
  location            = var.region
  ingress             = var.cloud_run_ingress
  deletion_protection = false
  depends_on          = [time_sleep.wait_for_kms_iam]

  template {
    service_account       = google_service_account.backend_sa.email
    execution_environment = "EXECUTION_ENVIRONMENT_GEN2"
    containers {
      image = var.image_uri
      env {
        name  = "SERVICE_ROLE"
        value = "shared_pool"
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
        value = "${google_kms_crypto_key.ctx_signer.id}/cryptoKeyVersions/1"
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

resource "google_cloud_run_v2_service" "enterprise_spoke" {
  provider            = google.spoke
  name                = "cymbal-ws4-spoke-${local.suffix}"
  location            = var.region
  ingress             = var.spoke_ingress
  deletion_protection = false
  depends_on = [
    time_sleep.wait_for_kms_iam,
    google_project_service.spoke_apis,
    google_project_iam_member.spoke_run_agent_ar_reader,
  ]

  template {
    service_account                  = local.is_cross_project ? google_service_account.spoke_backend_sa[0].email : google_service_account.backend_sa.email
    execution_environment            = "EXECUTION_ENVIRONMENT_GEN2"
    max_instance_request_concurrency = 1
    containers {
      image = var.image_uri
      env {
        name  = "SERVICE_ROLE"
        value = "enterprise_spoke"
      }
      env {
        name  = "GCP_PROJECT_ID"
        value = local.spoke_project
      }
      env {
        name  = "GCP_REGION"
        value = var.region
      }
      env {
        name  = "KMS_SIGNING_KEY_VERSION"
        value = "${google_kms_crypto_key.ctx_signer.id}/cryptoKeyVersions/1"
      }
      env {
        name  = "KMS_PROTECTION_LEVEL"
        value = var.kms_protection_level
      }
      env {
        name  = "CLOUD_RUN_INGRESS"
        value = var.spoke_ingress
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

# Grant Hub Router SA least-privilege Cloud Run Invoker on Pool & Spoke backends
resource "google_cloud_run_v2_service_iam_member" "hub_invoke_pool" {
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.shared_pool.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.hub_router_sa.email}"
}

resource "google_cloud_run_v2_service_iam_member" "hub_invoke_spoke" {
  provider = google.spoke
  project  = local.spoke_project
  location = var.region
  name     = google_cloud_run_v2_service.enterprise_spoke.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.hub_router_sa.email}"
}

# 4. Real Unidirectional Private Service Connect (Spoke Serverless NEG -> Regional ILB -> PSC Attachment -> Hub Endpoint)
resource "google_compute_region_network_endpoint_group" "spoke_neg" {
  provider              = google.spoke
  name                  = "cymbal-patc-spoke-neg-${local.suffix}"
  region                = var.region
  network_endpoint_type = "SERVERLESS"

  cloud_run {
    service = google_cloud_run_v2_service.enterprise_spoke.name
  }
}

resource "google_compute_region_backend_service" "spoke_backend" {
  provider              = google.spoke
  name                  = "cymbal-patc-spoke-bs-${local.suffix}"
  region                = var.region
  protocol              = "HTTP"
  load_balancing_scheme = "INTERNAL_MANAGED"

  backend {
    group = google_compute_region_network_endpoint_group.spoke_neg.id
  }
}

resource "google_compute_region_url_map" "spoke_url_map" {
  provider        = google.spoke
  name            = "cymbal-patc-spoke-um-${local.suffix}"
  region          = var.region
  default_service = google_compute_region_backend_service.spoke_backend.id
}

resource "google_compute_region_target_http_proxy" "spoke_proxy" {
  provider = google.spoke
  name     = "cymbal-patc-spoke-tp-${local.suffix}"
  region   = var.region
  url_map  = google_compute_region_url_map.spoke_url_map.id
}

resource "google_compute_forwarding_rule" "spoke_ilb_fr" {
  provider              = google.spoke
  name                  = "cymbal-patc-spoke-ilb-${local.suffix}"
  region                = var.region
  ip_protocol           = "TCP"
  port_range            = "80"
  load_balancing_scheme = "INTERNAL_MANAGED"
  network               = google_compute_network.spoke_vpc.id
  subnetwork            = google_compute_subnetwork.spoke_app_subnet.id
  target                = google_compute_region_target_http_proxy.spoke_proxy.id
  depends_on            = [google_compute_subnetwork.spoke_proxy_only]
}

resource "google_compute_service_attachment" "spoke_psc_attachment" {
  provider              = google.spoke
  name                  = "cymbal-patc-spoke-psc-${local.suffix}"
  region                = var.region
  description           = "Unidirectional PSC producer exposing Enterprise Spoke to Hub (zero VPC peering)"
  enable_proxy_protocol = false
  connection_preference = "ACCEPT_MANUAL"
  nat_subnets           = [google_compute_subnetwork.spoke_psc_nat.id]
  target_service        = google_compute_forwarding_rule.spoke_ilb_fr.id

  consumer_accept_lists {
    project_id_or_num = var.project_id
    connection_limit  = 10
  }
}

resource "google_compute_address" "hub_psc_ip" {
  name         = "cymbal-patc-hub-psc-ip-${local.suffix}"
  region       = var.region
  subnetwork   = google_compute_subnetwork.hub_subnet.id
  address_type = "INTERNAL"
  purpose      = "GCE_ENDPOINT"
}

resource "google_compute_forwarding_rule" "hub_psc_endpoint" {
  name                  = "cymbal-patc-hub-psc-ep-${local.suffix}"
  region                = var.region
  network               = google_compute_network.hub_vpc.id
  ip_address            = google_compute_address.hub_psc_ip.id
  load_balancing_scheme = ""
  target                = google_compute_service_attachment.spoke_psc_attachment.id
}

# 5. Named Firestore Dynamic Tenant Routing Table (Atomic Pool -> Spoke Cutover)
resource "google_firestore_database" "routing_db" {
  project                 = var.project_id
  name                    = "cymbal-hybrid-router-${local.suffix}"
  location_id             = var.region
  type                    = "FIRESTORE_NATIVE"
  deletion_policy         = "DELETE"
  delete_protection_state = "DELETE_PROTECTION_DISABLED"
  depends_on              = [google_project_service.hub_apis]
}

resource "google_firestore_document" "retailstream_initial_pool" {
  project     = var.project_id
  database    = google_firestore_database.routing_db.name
  collection  = "tenant_routes"
  document_id = "retailstream"
  fields = jsonencode({
    tenant_id      = { stringValue = "retailstream" }
    tier           = { stringValue = "STANDARD" }
    topology       = { stringValue = "PATTERN_A_POOLED" }
    target_url     = { stringValue = google_cloud_run_v2_service.shared_pool.uri }
    psc_endpoint   = { stringValue = "" }
    route_version  = { integerValue = "1" }
    cutover_status = { stringValue = "ACTIVE_POOL" }
  })
}

resource "google_firestore_document" "finvault_enterprise_spoke" {
  project     = var.project_id
  database    = google_firestore_database.routing_db.name
  collection  = "tenant_routes"
  document_id = "finvault"
  fields = jsonencode({
    tenant_id      = { stringValue = "finvault" }
    tier           = { stringValue = "ENTERPRISE" }
    topology       = { stringValue = "PATTERN_C_HYBRID_PSC_SPOKE" }
    target_url     = { stringValue = google_cloud_run_v2_service.enterprise_spoke.uri }
    psc_endpoint   = { stringValue = google_compute_address.hub_psc_ip.address }
    route_version  = { integerValue = "1" }
    cutover_status = { stringValue = "ACTIVE_SPOKE" }
  })
}

# 6. Central Hub Dynamic Router Cloud Run Gen2 Service (Direct VPC Egress -> Hub PSC Consumer IP)
resource "google_cloud_run_v2_service" "hub_router" {
  name                = "cymbal-ws4-hub-router-${local.suffix}"
  location            = var.region
  ingress             = var.cloud_run_ingress
  deletion_protection = false
  depends_on          = [google_firestore_document.retailstream_initial_pool, google_compute_forwarding_rule.hub_psc_endpoint, time_sleep.wait_for_kms_iam]

  template {
    service_account       = google_service_account.hub_router_sa.email
    execution_environment = "EXECUTION_ENVIRONMENT_GEN2"

    vpc_access {
      # When cloud_run_ingress restricts shared_pool away from ALL, route
      # hub_router -> shared_pool (*.run.app) through the VPC (PGA enabled) so
      # Cloud Run recognizes the call as internal (private-networking).
      egress = var.cloud_run_ingress == "INGRESS_TRAFFIC_ALL" ? "PRIVATE_RANGES_ONLY" : "ALL_TRAFFIC"
      network_interfaces {
        network    = google_compute_network.hub_vpc.name
        subnetwork = google_compute_subnetwork.hub_subnet.name
      }
    }

    containers {
      image = var.image_uri
      env {
        name  = "SERVICE_ROLE"
        value = "hub_router"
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
        name  = "FIRESTORE_DB"
        value = google_firestore_database.routing_db.name
      }
      env {
        name  = "POOL_SERVICE_URL"
        value = google_cloud_run_v2_service.shared_pool.uri
      }
      env {
        name  = "SPOKE_SERVICE_URL"
        value = google_cloud_run_v2_service.enterprise_spoke.uri
      }
      env {
        name  = "PSC_CONSUMER_IP"
        value = google_compute_address.hub_psc_ip.address
      }
      env {
        name  = "PSC_ATTACHMENT_URI"
        value = google_compute_service_attachment.spoke_psc_attachment.id
      }
      env {
        name  = "ROUTE_SPOKE_VIA_PSC"
        value = var.route_spoke_via_psc ? "1" : "0"
      }
      env {
        name  = "KMS_SIGNING_KEY_VERSION"
        value = "${google_kms_crypto_key.ctx_signer.id}/cryptoKeyVersions/1"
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
        name  = "IDP_ISSUER_TENANT_MAP_JSON"
        value = local.effective_idp_tenant_map_json
      }
      env {
        name  = "EXPECTED_OIDC_AUDIENCE"
        value = var.expected_oidc_audience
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

resource "google_cloud_run_v2_service_iam_member" "tenant_caller_invoker" {
  for_each = var.strict_jwt_tenant_binding && var.provision_demo_tenant_identities ? local.demo_tenant_sa_specs : {}
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.hub_router.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.tenant_caller[each.key].email}"
}

# 7. Optional Production Cloud Monitoring Notification Channel & Alert Policy (Hub Router 5xx SLO)
resource "google_monitoring_notification_channel" "ops_email" {
  count        = var.enable_monitoring_alerts && trimspace(var.alert_notification_email) != "" ? 1 : 0
  project      = var.project_id
  display_name = "Cymbal Pattern C Ops Alerts (${local.suffix})"
  type         = "email"
  labels = {
    email_address = trimspace(var.alert_notification_email)
  }
  depends_on = [google_project_service.hub_apis]
}

resource "google_monitoring_alert_policy" "hybrid_5xx_alert" {
  count        = var.enable_monitoring_alerts ? 1 : 0
  project      = var.project_id
  display_name = "Cymbal Pattern C Hub Router 5xx Alert (${local.suffix})"
  combiner     = "OR"
  notification_channels = concat(
    var.notification_channel_ids,
    [for ch in google_monitoring_notification_channel.ops_email : ch.name],
  )
  depends_on = [google_cloud_run_v2_service.hub_router]

  conditions {
    display_name = "Hub Router 5xx responses > 1/min"
    condition_threshold {
      filter          = "resource.type = \"cloud_run_revision\" AND resource.labels.service_name = \"${google_cloud_run_v2_service.hub_router.name}\" AND metric.type = \"run.googleapis.com/request_count\" AND metric.labels.response_code_class = \"5xx\""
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
