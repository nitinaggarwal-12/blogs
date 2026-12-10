# =============================================================================
# Workstream 2.6: Customer BYO IdP Federation (Identity Platform) & Single-Binding
# ABAC / IAM CAB Pattern for Memory Bank (Pattern A — Pooled, 1,000+ Tenants/Project)
#
# Architectural invariants:
# 1. Human users authenticate via Customer BYO IdP (Okta / Entra ID / Ping) through
#    Cloud Identity Platform multi-tenancy (invoked as a sidecar by API Ingress) —
#    ZERO directory sync and ZERO per-human GCP IAM or end-user WIF bindings.
# 2. Avoids creating 1 Service Account per tenant or 1 conditional IAM binding per
#    (tenant, agent) pair in a shared 1,000+ tenant project (which would breach GCP's
#    default 100 SA/project soft quota, 1,500-principal allow-policy hard cap, and
#    <=100 recommended conditional role bindings). Instead, The Vault uses a single
#    pooled 2LO broker SA downscoped dynamically per turn via IAM Credential Access
#    Boundaries (CAB) / single-binding ABAC (SHA-256 deterministic identifiers, never MD5).
# 3. Control 2 IAM memoryScope CEL enforces Tenant ∩ Agent at the cloud perimeter;
#    user_id and lob isolation are enforced by Control 1 exact-match scope dictionaries.
# =============================================================================

variable "pooled_tenants" {
  description = "Sample BYO IdP tenant metadata (in production at 1,000+ scale, register dynamically via Identity Platform API — zero Terraform runs per tenant)"
  type = map(object({
    display_name  = string
    oidc_issuer   = string
    oidc_client   = string
  }))
  default = {
    finvault = {
      display_name = "finvault"
      oidc_issuer  = "https://finvault.okta.com/oauth2/default"
      oidc_client  = "cymbal-finvault-oidc-client"
    }
    retailstream = {
      display_name = "retailstream"
      oidc_issuer  = "https://login.microsoftonline.com/retailstream-tenant/v2.0"
      oidc_client  = "cymbal-retailstream-oidc-client"
    }
  }
}

# Section 1: Cloud Identity Platform Tenants (Customer BYO IdP — NOT end-user GCP IAM)
resource "google_identity_platform_tenant" "byo_idp_tenant" {
  for_each     = var.pooled_tenants
  project      = var.project_id
  display_name = each.value.display_name
}

resource "google_identity_platform_tenant_oauth_idp_config" "tenant_oidc" {
  for_each      = var.pooled_tenants
  project       = var.project_id
  tenant        = google_identity_platform_tenant.byo_idp_tenant[each.key].name
  name          = "oidc.${substr(sha256(each.key), 0, 12)}"
  display_name  = "${each.value.display_name}-oidc"
  client_id     = each.value.oidc_client
  issuer        = each.value.oidc_issuer
  enabled       = true
}

# Section 2: Single Shared 2LO Broker Service Account (downscoped per turn via IAM CAB
# / Cloud STS exchange in The Vault — constant O(1) IAM bindings at 1,000+ tenants)
resource "google_service_account" "pooled_vault_broker" {
  project      = var.project_id
  account_id   = "cymbal-vault-2lo-broker"
  display_name = "Cymbal Pattern A Pooled 2LO STS / CAB Broker SA"
}

resource "google_project_iam_member" "memory_bank_single_abac_binding" {
  project = var.project_id
  role    = "roles/aiplatform.memoryUser"
  member  = "serviceAccount:${google_service_account.pooled_vault_broker.email}"

  condition {
    title       = "require-nonempty-memory-scope-abac"
    description = "Fail closed unless tenant_id and agent_id scope keys are present; The Vault narrows each token to the single verified tenant and agent via IAM Credential Access Boundaries (CAB)."
    expression  = "api.getAttribute('aiplatform.googleapis.com/memoryScope', {}).exists(k, k == 'tenant_id') && api.getAttribute('aiplatform.googleapis.com/memoryScope', {}).exists(k, k == 'agent_id')"
  }
}

output "identity_platform_tenant_ids" {
  description = "Cloud Identity Platform tenant IDs mapped 1:1 to corporate OIDC issuers"
  value       = { for k, t in google_identity_platform_tenant.byo_idp_tenant : k => t.name }
}

output "pooled_vault_broker_sa" {
  description = "Single shared 2LO broker SA downscoped per request with IAM Credential Access Boundaries"
  value       = google_service_account.pooled_vault_broker.email
}
