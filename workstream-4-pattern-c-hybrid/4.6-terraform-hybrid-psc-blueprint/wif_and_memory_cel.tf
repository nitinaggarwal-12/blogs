# =============================================================================
# Workstream 4.6: Issuer-Bound Hub WIF & Spoke Memory Bank IAM CEL
# Pattern C — Hybrid Bridge (Shared Hub Ingress -> Dedicated Enterprise Spoke)
# Uses deterministic SHA-256 identifiers (never MD5) and binds the tenant's
# spoke 2LO workload service account to per-agent memoryScope IAM CEL.
# =============================================================================

variable "enterprise_oidc_issuer" {
  description = "Corporate OIDC issuer URI bound 1:1 to this hybrid enterprise tenant inside the Hub WIF pool"
  type        = string
  default     = "https://finvault.okta.com/oauth2/default"
}

variable "enterprise_oidc_audience" {
  description = "Expected OIDC client audience URI for the Cymbal Hub Ingress Gateway"
  type        = string
  default     = "https://cymbal.example.com/agents"
}

variable "hub_wif_pool_id" {
  description = "Workload Identity Federation pool ID hosted in the shared Hub project"
  type        = string
  default     = "cymbal-hybrid-hub-oidc-pool"
}

variable "enterprise_entitled_agents" {
  description = "Catalog agent IDs authorized to access this tenant's dedicated Spoke Memory Bank"
  type        = list(string)
  default = [
    "cymbal_shared_diagnostic_agent",
    "finvault_regulatory_compliance_agent",
  ]
}

# Shared Hub WIF Pool + Issuer-Locked Provider for the Enterprise Hybrid Tenant
resource "google_iam_workload_identity_pool" "hub_oidc_pool" {
  provider                  = google.hub
  project                   = var.hub_project_id
  workload_identity_pool_id = var.hub_wif_pool_id
  display_name              = "Cymbal Hybrid Hub Pool"
  description               = "Shared Hub corporate OIDC federation pool with strict 1:1 issuer-locked tenant providers."
}

resource "google_iam_workload_identity_pool_provider" "enterprise_tenant_oidc" {
  provider                           = google.hub
  project                            = var.hub_project_id
  workload_identity_pool_id          = google_iam_workload_identity_pool.hub_oidc_pool.workload_identity_pool_id
  workload_identity_pool_provider_id = "idp-${substr(sha256(var.enterprise_tenant_id), 0, 10)}"
  display_name                       = substr("OIDC ${var.enterprise_tenant_id}", 0, 32)

  attribute_mapping = {
    "google.subject"      = "assertion.sub"
    "attribute.tenant_id" = "'${var.enterprise_tenant_id}'"
    "attribute.user_role" = "assertion.groups"
  }

  attribute_condition = "assertion.iss == '${var.enterprise_oidc_issuer}'"

  oidc {
    issuer_uri        = var.enterprise_oidc_issuer
    allowed_audiences = [var.enterprise_oidc_audience]
  }
}

# Deterministic SHA-256 2LO Spoke Workload Service Account (zero shared standing creds)
resource "google_service_account" "spoke_2lo_workload" {
  provider     = google.spoke
  project      = var.enterprise_spoke_project_id
  account_id   = "ct-${substr(sha256(var.enterprise_tenant_id), 0, 12)}"
  display_name = "Hybrid Spoke 2LO Workload SA for ${var.enterprise_tenant_id}"
}

# Control 2 + Control 3B: Spoke Memory Bank IAM memoryScope CEL per entitled agent
resource "google_project_iam_member" "spoke_memory_bank_cel_scope" {
  provider = google.spoke
  for_each = toset(var.enterprise_entitled_agents)
  project  = var.enterprise_spoke_project_id
  role     = "roles/aiplatform.memoryUser"
  member   = "serviceAccount:${google_service_account.spoke_2lo_workload.email}"

  condition {
    title       = "spoke-memory-scope-${var.enterprise_tenant_id}-${each.value}"
    description = "Locks tenant_id and agent_id on the tenant's dedicated CMEK Spoke Memory Bank."
    expression  = "api.getAttribute('aiplatform.googleapis.com/memoryScope', {})['tenant_id'] == '${var.enterprise_tenant_id}' && api.getAttribute('aiplatform.googleapis.com/memoryScope', {})['agent_id'] == '${each.value}'"
  }
}

output "hub_wif_provider_name" {
  description = "Issuer-locked Hub WIF provider resource name for the enterprise hybrid tenant"
  value       = google_iam_workload_identity_pool_provider.enterprise_tenant_oidc.name
}

output "spoke_2lo_workload_sa_email" {
  description = "Deterministic SHA-256 hybrid spoke 2LO workload service account email"
  value       = google_service_account.spoke_2lo_workload.email
}
