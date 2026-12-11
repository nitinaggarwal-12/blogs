# =============================================================================
# Part 2: Terraform Blueprint - Pattern B (Dedicated Silos)
# Provisions Dedicated Tenant Silo Project Infrastructure:
# - Separate Cloud HSM CMEK keys (`gke-etcd-cmek` vs. `${var.tenant_id}-silo-cmek` kill-switch)
# - Service Agent Identities + KMS IAM bindings + propagation sleep
# - VPC-SC Service Perimeter (20 restricted APIs + optional access levels & REP ingress)
# - Private VPC + 0.0.0.0/0 Egress Deny + restricted.googleapis.com (199.36.153.4/30)
#   + Private Cloud DNS + Regional PSC Endpoint for Model Armor REP
# - Standard Private GKE Cluster (`n2d` AMD SEV-SNP CPU Brain pool + optional
#   `a3-highgpu-1g` Intel TDX / NVIDIA H100 80GB Confidential GPU Gemma 3 pool)
# - Opt-In Org IAM Principal Access Boundary (PAB) & Cloud Access Approval
# =============================================================================

terraform {
  required_version = ">= 1.5.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 6.18.0"
    }
    google-beta = {
      source  = "hashicorp/google-beta"
      version = ">= 6.18.0"
    }
    time = {
      source  = "hashicorp/time"
      version = ">= 0.11.0"
    }
  }
}

provider "google" {
  project = var.tenant_silo_project_id
  region  = var.region
}

provider "google-beta" {
  project = var.tenant_silo_project_id
  region  = var.region
}

locals {
  silo_apis = toset([
    "accessapproval.googleapis.com",
    "aiplatform.googleapis.com",
    "alloydb.googleapis.com",
    "artifactregistry.googleapis.com",
    "bigquery.googleapis.com",
    "cloudkms.googleapis.com",
    "compute.googleapis.com",
    "container.googleapis.com",
    "discoveryengine.googleapis.com",
    "dlp.googleapis.com",
    "dns.googleapis.com",
    "file.googleapis.com",
    "firestore.googleapis.com",
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
    "logging.googleapis.com",
    "memorystore.googleapis.com",
    "modelarmor.googleapis.com",
    "networkconnectivity.googleapis.com",
    "redis.googleapis.com",
    "run.googleapis.com",
    "secretmanager.googleapis.com",
    "spanner.googleapis.com",
    "sqladmin.googleapis.com",
    "storage.googleapis.com",
    "sts.googleapis.com",
  ])
}

resource "google_project_service" "silo_services" {
  for_each           = local.silo_apis
  project            = var.tenant_silo_project_id
  service            = each.value
  disable_on_destroy = false
}

# Mint Google-managed Service Agent identities upfront before binding KMS IAM
resource "google_project_service_identity" "aiplatform_sa" {
  provider   = google-beta
  project    = var.tenant_silo_project_id
  service    = "aiplatform.googleapis.com"
  depends_on = [google_project_service.silo_services]
}

resource "google_project_service_identity" "alloydb_sa" {
  provider   = google-beta
  project    = var.tenant_silo_project_id
  service    = "alloydb.googleapis.com"
  depends_on = [google_project_service.silo_services]
}

resource "google_project_service_identity" "container_sa" {
  provider   = google-beta
  project    = var.tenant_silo_project_id
  service    = "container.googleapis.com"
  depends_on = [google_project_service.silo_services]
}

# 1. Dedicated Tenant Cloud KMS Key Ring & Separated Cloud HSM FIPS 140-2 Level 3 Keys
resource "google_kms_key_ring" "tenant_silo_keyring" {
  name       = "${var.tenant_id}-sovereign-kr"
  location   = var.region
  depends_on = [google_project_service.silo_services]
}

# Data-Plane & Agent Memory Customer Kill-Switch Key (Revocable on incident -> <60s runtime HTTP 423)
resource "google_kms_crypto_key" "tenant_agent_cmek" {
  name            = "${var.tenant_id}-silo-cmek"
  key_ring        = google_kms_key_ring.tenant_silo_keyring.id
  rotation_period = "7776000s" # 90 days
  purpose         = "ENCRYPT_DECRYPT"

  version_template {
    algorithm        = "GOOGLE_SYMMETRIC_ENCRYPTION"
    # Default production tier: protection_level = "HSM" (FIPS 140-2 Level 3)
    protection_level = var.kms_protection_level
  }
}

# Separate GKE Control-Plane etcd Key (Isolated from data-plane kill-switch drills so GKE API stays reachable)
resource "google_kms_crypto_key" "tenant_gke_etcd_cmek" {
  name            = "${var.tenant_id}-gke-etcd-cmek"
  key_ring        = google_kms_key_ring.tenant_silo_keyring.id
  rotation_period = "7776000s"
  purpose         = "ENCRYPT_DECRYPT"

  version_template {
    algorithm        = "GOOGLE_SYMMETRIC_ENCRYPTION"
    # Default production tier: protection_level = "HSM" (FIPS 140-2 Level 3)
    protection_level = var.kms_protection_level
  }
}

resource "google_kms_crypto_key_iam_member" "aiplatform_cmek_binding" {
  crypto_key_id = google_kms_crypto_key.tenant_agent_cmek.id
  role          = "roles/cloudkms.cryptoKeyEncrypterDecrypter"
  member        = "serviceAccount:${google_project_service_identity.aiplatform_sa.email}"
}

resource "google_kms_crypto_key_iam_member" "reasoning_engine_cmek_binding" {
  crypto_key_id = google_kms_crypto_key.tenant_agent_cmek.id
  role          = "roles/cloudkms.cryptoKeyEncrypterDecrypter"
  member        = "serviceAccount:service-${var.tenant_silo_project_number}@gcp-sa-aiplatform-re.iam.gserviceaccount.com"
  depends_on    = [google_project_service_identity.aiplatform_sa]
}

resource "google_kms_crypto_key_iam_member" "alloydb_cmek_binding" {
  crypto_key_id = google_kms_crypto_key.tenant_agent_cmek.id
  role          = "roles/cloudkms.cryptoKeyEncrypterDecrypter"
  member        = "serviceAccount:${google_project_service_identity.alloydb_sa.email}"
}

resource "google_kms_crypto_key_iam_member" "compute_system_disk_cmek_binding" {
  crypto_key_id = google_kms_crypto_key.tenant_agent_cmek.id
  role          = "roles/cloudkms.cryptoKeyEncrypterDecrypter"
  member        = "serviceAccount:service-${var.tenant_silo_project_number}@compute-system.iam.gserviceaccount.com"
  depends_on    = [google_project_service_identity.container_sa]
}

resource "google_kms_crypto_key_iam_member" "gke_etcd_cmek_binding" {
  crypto_key_id = google_kms_crypto_key.tenant_gke_etcd_cmek.id
  role          = "roles/cloudkms.cryptoKeyEncrypterDecrypter"
  member        = "serviceAccount:${google_project_service_identity.container_sa.email}"
}

resource "time_sleep" "wait_for_kms_iam" {
  create_duration = "30s"
  depends_on = [
    google_kms_crypto_key_iam_member.aiplatform_cmek_binding,
    google_kms_crypto_key_iam_member.alloydb_cmek_binding,
    google_kms_crypto_key_iam_member.compute_system_disk_cmek_binding,
    google_kms_crypto_key_iam_member.gke_etcd_cmek_binding,
  ]
}

# 2. Private Silo VPC, Default Internet Egress Deny, restricted.googleapis.com DNS & Regional PSC
resource "google_compute_network" "tenant_silo_vpc" {
  name                    = "${var.tenant_id}-sovereign-vpc"
  auto_create_subnetworks = false
  depends_on              = [google_project_service.silo_services]
}

resource "google_compute_subnetwork" "tenant_silo_subnet" {
  name                     = "${var.tenant_id}-sovereign-subnet"
  ip_cidr_range            = "10.40.0.0/20"
  region                   = var.region
  network                  = google_compute_network.tenant_silo_vpc.id
  private_ip_google_access = true
}

resource "google_compute_firewall" "deny_all_internet_egress" {
  name               = "${var.tenant_id}-deny-all-egress"
  network            = google_compute_network.tenant_silo_vpc.name
  direction          = "EGRESS"
  priority           = 65534
  destination_ranges = ["0.0.0.0/0"]

  deny {
    protocol = "all"
  }
}

resource "google_compute_firewall" "allow_restricted_googleapis_egress" {
  name               = "${var.tenant_id}-allow-restricted-vip-egress"
  network            = google_compute_network.tenant_silo_vpc.name
  direction          = "EGRESS"
  priority           = 1000
  destination_ranges = ["199.36.153.4/30", "10.40.0.0/20"]

  allow {
    protocol = "tcp"
    ports    = ["443", "8000"]
  }
}

resource "google_dns_managed_zone" "googleapis_private" {
  name       = "${var.tenant_id}-googleapis-private"
  dns_name   = "googleapis.com."
  visibility = "private"

  private_visibility_config {
    networks {
      network_url = google_compute_network.tenant_silo_vpc.id
    }
  }
}

resource "google_dns_record_set" "restricted_vip_a" {
  name         = "restricted.googleapis.com."
  managed_zone = google_dns_managed_zone.googleapis_private.name
  type         = "A"
  ttl          = 300
  rrdatas      = ["199.36.153.4", "199.36.153.5", "199.36.153.6", "199.36.153.7"]
}

resource "google_dns_record_set" "googleapis_wildcard_cname" {
  name         = "*.googleapis.com."
  managed_zone = google_dns_managed_zone.googleapis_private.name
  type         = "CNAME"
  ttl          = 300
  rrdatas      = ["restricted.googleapis.com."]
}

# Regional PSC endpoints + explicit Cloud DNS A-record overrides for multi-label Regional Endpoint (REP) APIs
# (`modelarmor.<region>.rep.googleapis.com`, `aiplatform.<region>.rep.googleapis.com`), preventing `*.googleapis.com.`
# wildcard CNAME capture onto `restricted.googleapis.com` (whose single-level wildcard TLS cert cannot match `*.rep.googleapis.com`).
resource "google_compute_address" "modelarmor_rep_psc_ip" {
  name         = "${replace(var.tenant_id, "_", "-")}-modelarmor-rep-psc-ip"
  region       = var.region
  subnetwork   = google_compute_subnetwork.tenant_silo_subnet.id
  address_type = "INTERNAL"
  purpose      = "GCE_ENDPOINT"
  address      = "10.40.15.250"
}

resource "google_network_connectivity_regional_endpoint" "modelarmor_rep_psc" {
  name              = "${replace(var.tenant_id, "_", "-")}-modelarmor-rep-psc"
  location          = var.region
  target_google_api = "modelarmor.${var.region}.rep.googleapis.com"
  access_type       = "REGIONAL"
  address           = google_compute_address.modelarmor_rep_psc_ip.address
  network           = google_compute_network.tenant_silo_vpc.id
  subnetwork        = google_compute_subnetwork.tenant_silo_subnet.id
  depends_on        = [google_project_service.silo_services]
}

resource "google_dns_record_set" "modelarmor_rep_a" {
  name         = "modelarmor.${var.region}.rep.googleapis.com."
  managed_zone = google_dns_managed_zone.googleapis_private.name
  type         = "A"
  ttl          = 300
  rrdatas      = [google_compute_address.modelarmor_rep_psc_ip.address]
}

resource "google_compute_address" "aiplatform_rep_psc_ip" {
  name         = "${replace(var.tenant_id, "_", "-")}-aiplatform-rep-psc-ip"
  region       = var.region
  subnetwork   = google_compute_subnetwork.tenant_silo_subnet.id
  address_type = "INTERNAL"
  purpose      = "GCE_ENDPOINT"
  address      = "10.40.15.251"
}

resource "google_network_connectivity_regional_endpoint" "aiplatform_rep_psc" {
  name              = "${replace(var.tenant_id, "_", "-")}-aiplatform-rep-psc"
  location          = var.region
  target_google_api = "aiplatform.${var.region}.rep.googleapis.com"
  access_type       = "REGIONAL"
  address           = google_compute_address.aiplatform_rep_psc_ip.address
  network           = google_compute_network.tenant_silo_vpc.id
  subnetwork        = google_compute_subnetwork.tenant_silo_subnet.id
  depends_on        = [google_project_service.silo_services]
}

resource "google_dns_record_set" "aiplatform_rep_a" {
  name         = "aiplatform.${var.region}.rep.googleapis.com."
  managed_zone = google_dns_managed_zone.googleapis_private.name
  type         = "A"
  ttl          = 300
  rrdatas      = [google_compute_address.aiplatform_rep_psc_ip.address]
}

# 3. Standard Private GKE Cluster (`n2d` AMD SEV-SNP CPU Brain + Optional `a3-highgpu-1g` TDX H100 GPU)
resource "google_service_account" "gke_node_sa" {
  account_id   = "${var.tenant_id}-gke-nodes-sa"
  display_name = "Least-Privilege Private GKE Node SA (${var.tenant_id})"
  depends_on   = [google_project_service.silo_services]
}

resource "google_container_cluster" "airgapped_gemma3_cluster" {
  name                = "${var.tenant_id}-airgapped-gemma3-gke"
  location            = var.region
  network             = google_compute_network.tenant_silo_vpc.id
  subnetwork          = google_compute_subnetwork.tenant_silo_subnet.id
  remove_default_node_pool = true
  initial_node_count       = 1
  deletion_protection      = false

  workload_identity_config {
    workload_pool = "${var.tenant_silo_project_id}.svc.id.goog"
  }

  private_cluster_config {
    enable_private_nodes    = true
    enable_private_endpoint = true
    master_ipv4_cidr_block  = "172.16.0.0/28"
  }

  database_encryption {
    state    = "ENCRYPTED"
    key_name = google_kms_crypto_key.tenant_gke_etcd_cmek.id
  }

  depends_on = [time_sleep.wait_for_kms_iam]
}

# Confidential CPU Node Pool (`n2d-standard-8` AMD SEV-SNP) for ADK Orchestrator & gVisor Sandboxes
resource "google_container_node_pool" "confidential_cpu_brain_pool" {
  name       = "${var.tenant_id}-sev-snp-brain-pool"
  location   = var.region
  cluster    = google_container_cluster.airgapped_gemma3_cluster.name
  node_count = 1

  node_config {
    machine_type      = "n2d-standard-8"
    service_account   = google_service_account.gke_node_sa.email
    oauth_scopes      = ["https://www.googleapis.com/auth/cloud-platform"]
    boot_disk_kms_key = google_kms_crypto_key.tenant_agent_cmek.id

    confidential_nodes {
      enabled                    = true
      confidential_instance_type = "SEV_SNP"
    }

    shielded_instance_config {
      enable_secure_boot          = true
      enable_integrity_monitoring = true
    }
  }
}

# Optional Confidential GPU Node Pool (`a3-highgpu-1g`: Intel TDX + 1x NVIDIA H100 80GB Confidential GPU) for Gemma 3 27B IT
resource "google_container_node_pool" "confidential_gpu_gemma3_pool" {
  count      = var.enable_confidential_gpu_pool ? 1 : 0
  name       = "${var.tenant_id}-tdx-h100-gemma3-pool"
  location   = var.region
  cluster    = google_container_cluster.airgapped_gemma3_cluster.name
  node_count = 2

  node_config {
    machine_type      = "a3-highgpu-1g"
    spot              = true # Confidential GKE GPU nodes require Spot, preemptible, or DWS Flex-start provisioning
    service_account   = google_service_account.gke_node_sa.email
    oauth_scopes      = ["https://www.googleapis.com/auth/cloud-platform"]
    boot_disk_kms_key = google_kms_crypto_key.tenant_agent_cmek.id

    confidential_nodes {
      enabled                    = true
      confidential_instance_type = "TDX"
    }

    guest_accelerator {
      type  = "nvidia-h100-80gb"
      count = 1
      gpu_driver_installation_config {
        gpu_driver_version = "LATEST"
      }
    }

    shielded_instance_config {
      enable_secure_boot          = true
      enable_integrity_monitoring = true
    }
  }
}

# 4. VPC Service Controls (VPC-SC) Service Perimeter (Created AFTER in-project resources to avoid locking out Terraform)
resource "google_access_context_manager_service_perimeter" "tenant_sovereign_perimeter" {
  parent = "accessPolicies/${var.access_context_policy_id}"
  name   = "accessPolicies/${var.access_context_policy_id}/servicePerimeters/perimeter_${var.tenant_id}_sovereign"
  title  = "Dedicated Silo Perimeter for ${var.tenant_id}"

  status {
    resources    = ["projects/${var.tenant_silo_project_number}"]
    access_levels = var.vpc_sc_access_levels

    restricted_services = [
      "aiplatform.googleapis.com",
      "alloydb.googleapis.com",
      "artifactregistry.googleapis.com",
      "bigquery.googleapis.com",
      "cloudkms.googleapis.com",
      "container.googleapis.com",
      "discoveryengine.googleapis.com",
      "dlp.googleapis.com",
      "file.googleapis.com",
      "firestore.googleapis.com",
      "iamcredentials.googleapis.com",
      "logging.googleapis.com",
      "memorystore.googleapis.com",
      "modelarmor.googleapis.com",
      "redis.googleapis.com",
      "run.googleapis.com",
      "secretmanager.googleapis.com",
      "spanner.googleapis.com",
      "sqladmin.googleapis.com",
      "storage.googleapis.com",
      "sts.googleapis.com",
    ]

    dynamic "ingress_policies" {
      for_each = var.model_armor_rep_project_number != "" ? [var.model_armor_rep_project_number] : []
      content {
        ingress_from {
          identity_type = "ANY_SERVICE_ACCOUNT"
          sources {
            resource = "projects/${ingress_policies.value}"
          }
        }
        ingress_to {
          resources = ["projects/${var.tenant_silo_project_number}"]
          operations {
            service_name = "modelarmor.googleapis.com"
            method_selectors {
              method = "*"
            }
          }
        }
      }
    }
  }

  depends_on = [
    google_container_node_pool.confidential_cpu_brain_pool,
    google_dns_record_set.googleapis_wildcard_cname,
    google_dns_record_set.modelarmor_rep_a,
    google_dns_record_set.aiplatform_rep_a,
    google_network_connectivity_regional_endpoint.modelarmor_rep_psc,
    google_network_connectivity_regional_endpoint.aiplatform_rep_psc,
  ]
}

# 5. Opt-In Organization IAM Principal Access Boundary (PAB) Policy + Project-Parented Policy Binding
resource "google_iam_principal_access_boundary_policy" "tenant_silo_pab" {
  count                               = var.enable_pab && var.organization_id != "" ? 1 : 0
  organization                        = var.organization_id
  location                            = "global"
  principal_access_boundary_policy_id = "${replace(var.tenant_id, "_", "-")}-sovereign-pab"
  display_name                        = "Dedicated Silo PAB Allowlist Boundary (${var.tenant_id})"

  details {
    rules {
      description = "Restrict ${var.tenant_id} principals strictly to dedicated silo project ${var.tenant_silo_project_id}"
      resources   = ["//cloudresourcemanager.googleapis.com/projects/${var.tenant_silo_project_id}"]
      effect      = "ALLOW"
    }
  }
}

resource "google_iam_projects_policy_binding" "tenant_silo_pab_binding" {
  count             = var.enable_pab && var.organization_id != "" ? 1 : 0
  project           = var.tenant_silo_project_id
  location          = "global"
  policy_binding_id = "${replace(var.tenant_id, "_", "-")}-silo-pab-binding"
  policy_kind       = "PRINCIPAL_ACCESS_BOUNDARY"
  policy            = "organizations/${var.organization_id}/locations/global/principalAccessBoundaryPolicies/${google_iam_principal_access_boundary_policy.tenant_silo_pab[0].principal_access_boundary_policy_id}"

  target {
    principal_set = "//cloudresourcemanager.googleapis.com/projects/${var.tenant_silo_project_number}"
  }

  depends_on = [google_project_service.silo_services]
}

# 6. Opt-In Cloud Access Approval (Cryptographic Support Access Gate)
resource "google_project_access_approval_settings" "tenant_access_approval" {
  count               = var.enable_access_approval && var.security_contact_email != "" ? 1 : 0
  project_id          = var.tenant_silo_project_id
  notification_emails = [var.security_contact_email]

  enrolled_services {
    cloud_product = "all"
  }

  depends_on = [google_project_service.silo_services]
}
