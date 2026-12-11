# =============================================================================
# Part 3: Issuer-Bound Hub WIF & Spoke Memory Bank IAM CEL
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
  description = "Catalog agent IDs authorized to access this tenant's dedicated Spoke Memory Bank (1 dedicated 2LO workload SA per agent prevents IAM OR-union bleed)"
  type        = list(string)
  default = [
    "cymbal_shared_diagnostic_agent",
    "cymbal_regulatory_compliance_agent",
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
    "google.groups"       = "assertion.groups"
    "attribute.tenant_id" = "'${var.enterprise_tenant_id}'"
  }

  attribute_condition = "assertion.iss == '${var.enterprise_oidc_issuer}'"

  oidc {
    issuer_uri        = var.enterprise_oidc_issuer
    allowed_audiences = [var.enterprise_oidc_audience]
  }
}

# Deterministic SHA-256 per-agent 2LO Spoke Workload SAs (1 SA per agent enforces cross-agent isolation)
resource "google_service_account" "spoke_2lo_workload" {
  provider     = google.spoke
  for_each     = toset(var.enterprise_entitled_agents)
  project      = var.enterprise_spoke_project_id
  account_id   = "ct-${substr(sha256("${var.enterprise_tenant_id}:${each.value}"), 0, 12)}"
  display_name = substr("Hybrid Spoke 2LO SA ${var.enterprise_tenant_id}/${each.value}", 0, 100)
}

# Control 2 + Control 3B: Spoke Memory Bank IAM memoryScope CEL isolated per agent SA
resource "google_project_iam_member" "spoke_memory_bank_cel_scope" {
  provider = google.spoke
  for_each = toset(var.enterprise_entitled_agents)
  project  = var.enterprise_spoke_project_id
  role     = "roles/aiplatform.memoryUser"
  member   = "serviceAccount:${google_service_account.spoke_2lo_workload[each.value].email}"

  condition {
    title       = substr("spoke-mb-${substr(sha256("${var.enterprise_tenant_id}:${each.value}"), 0, 10)}", 0, 64)
    description = "Locks tenant_id and agent_id on the tenant's dedicated CMEK Spoke Memory Bank (ListMemories/PurgeMemories unsupported by memoryScope conditions)."
    expression  = "api.getAttribute('aiplatform.googleapis.com/memoryScope', {})['tenant_id'] == '${var.enterprise_tenant_id}' && api.getAttribute('aiplatform.googleapis.com/memoryScope', {})['agent_id'] == '${each.value}'"
  }
}

output "hub_wif_provider_name" {
  description = "Issuer-locked Hub WIF provider resource name for the enterprise hybrid tenant"
  value       = google_iam_workload_identity_pool_provider.enterprise_tenant_oidc.name
}

output "spoke_2lo_workload_sa_emails" {
  description = "Deterministic SHA-256 hybrid spoke 2LO workload service account emails (1 SA per entitled agent)"
  value       = { for k, sa in google_service_account.spoke_2lo_workload : k => sa.email }
}
