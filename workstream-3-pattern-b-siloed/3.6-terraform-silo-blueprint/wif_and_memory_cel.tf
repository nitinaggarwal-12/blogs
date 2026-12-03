# =============================================================================
# Workstream 3.6: Single-Tenant Issuer-Bound WIF & Memory Bank IAM CEL
# Pattern B — Dedicated Sovereign Silo (0 peer tenants in pool)
# Uses SHA-256 deterministic identifiers (never MD5) and binds the silo 2LO SA
# to both the customer-held Cloud HSM CMEK kill-switch key and per-agent CEL.
# =============================================================================

variable "tenant_oidc_issuer" {
  description = "Corporate OIDC issuer URI bound 1:1 to this dedicated single-tenant silo (0 peer tenants)"
  type        = string
  default     = "https://finvault.okta.com/oauth2/default"
}

variable "tenant_oidc_audience" {
  description = "Expected OIDC client audience URI for this dedicated silo"
  type        = string
  default     = "https://cymbal.example.com/agents"
}

variable "tenant_entitled_agents" {
  description = "Catalog agent IDs authorized inside this dedicated sovereign silo (enforces intra-tenant isolation)"
  type        = list(string)
  default = [
    "cymbal_shared_diagnostic_agent",
    "finvault_regulatory_escalation_agent",
  ]
}

# Dedicated Single-Tenant Workload Identity Federation (WIF) Pool (0 peer tenant issuers)
resource "google_iam_workload_identity_pool" "silo_tenant_pool" {
  project                   = var.tenant_silo_project_id
  workload_identity_pool_id = "${var.tenant_id}-silo-oidc-pool"
  display_name              = substr("${var.tenant_id} Sovereign Pool", 0, 32)
  description               = "Single-tenant corporate OIDC federation pool for ${var.tenant_id} (zero peer tenants)."
  depends_on                = [google_project_service.silo_services]
}

resource "google_iam_workload_identity_pool_provider" "silo_tenant_oidc" {
  project                            = var.tenant_silo_project_id
  workload_identity_pool_id          = google_iam_workload_identity_pool.silo_tenant_pool.workload_identity_pool_id
  workload_identity_pool_provider_id = "idp-${substr(sha256(var.tenant_id), 0, 10)}"
  display_name                       = substr("OIDC ${var.tenant_id}", 0, 32)

  attribute_mapping = {
    "google.subject"      = "assertion.sub"
    "attribute.tenant_id" = "'${var.tenant_id}'"
    "attribute.user_role" = "assertion.groups"
  }

  attribute_condition = "assertion.iss == '${var.tenant_oidc_issuer}'"

  oidc {
    issuer_uri        = var.tenant_oidc_issuer
    allowed_audiences = [var.tenant_oidc_audience]
  }
}

# Deterministic SHA-256 single-tenant 2LO workload SA bound to customer-held Cloud HSM CMEK
resource "google_service_account" "tenant_silo_2lo_workload" {
  project      = var.tenant_silo_project_id
  account_id   = "ct-${substr(sha256(var.tenant_id), 0, 12)}"
  display_name = "Sovereign 2LO Workload SA for ${var.tenant_id}"
  depends_on   = [google_project_service.silo_services]
}

resource "google_kms_crypto_key_iam_member" "silo_2lo_cmek_user" {
  crypto_key_id = google_kms_crypto_key.tenant_agent_cmek.id
  role          = "roles/cloudkms.cryptoKeyEncrypterDecrypter"
  member        = "serviceAccount:${google_service_account.tenant_silo_2lo_workload.email}"
}

# Control 2 + Control 3B: Dedicated Memory Bank IAM memoryScope CEL per entitled agent
resource "google_project_iam_member" "silo_memory_bank_cel_scope" {
  for_each = toset(var.tenant_entitled_agents)
  project  = var.tenant_silo_project_id
  role     = "roles/aiplatform.memoryUser"
  member   = "serviceAccount:${google_service_account.tenant_silo_2lo_workload.email}"

  condition {
    title       = "silo-memory-scope-${var.tenant_id}-${each.value}"
    description = "Enforces intra-tenant agent_id and tenant_id lock on dedicated Memory Bank instance."
    expression  = "api.getAttribute('aiplatform.googleapis.com/memoryScope', {})['tenant_id'] == '${var.tenant_id}' && api.getAttribute('aiplatform.googleapis.com/memoryScope', {})['agent_id'] == '${each.value}'"
  }
}

output "silo_2lo_workload_sa_email" {
  description = "Deterministic SHA-256 sovereign 2LO workload service account email"
  value       = google_service_account.tenant_silo_2lo_workload.email
}
