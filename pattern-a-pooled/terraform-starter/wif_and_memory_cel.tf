# =============================================================================
# Pattern A (Part 1): Customer BYO IdP Federation (Cloud Identity Platform),
# GCS-Only Credential Access Boundaries (CAB), & Memory Bank IAM CEL
#
# Architectural invariants (verified against Google Cloud IAM):
# 1. Human users authenticate via Customer BYO IdP (Okta / Entra ID / Ping) through
#    Cloud Identity Platform multi-tenancy (invoked as a sidecar by API Ingress) —
#    ZERO directory sync and ZERO per-human GCP IAM or end-user WIF bindings.
# 2. IAM Credential Access Boundaries (CAB) are supported ONLY for Cloud Storage
#    (GCS) — never for Memory Bank, Firestore, KMS, AlloyDB, or BigQuery. In
#    Pattern A, the Vault downscopes short-lived 2LO Cloud STS tokens via CAB
#    strictly for per-tenant custom skill folders (`gs://<bucket>/tenants/<tid>/*`).
# 3. GCP IAM Allow Policy CEL disables comprehension macros (`exists`/`all`/`map`)
#    and does not expose `principal.*` or `request.auth.claims` for dynamic ABAC.
#    - At 1,000+ tenants in one shared Memory Bank instance, a single trusted
#      Memory proxy SA enforces Control 1 exact-match scopes server-side while
#      a presence-check IAM CEL condition (`'tenant_id' in ... && 'agent_id' in ...`)
#      fails closed on unscoped requests (note: `ListMemories`/`PurgeMemories`
#      do not support `memoryScope` conditions).
#    - For smaller tenant cells (staying within GCP IAM's 100 recommended
#      conditional bindings & 1,500-principal allow-policy limit) or Enterprise
#      tenants requiring hard cloud-perimeter isolation per `(tenant, agent)`,
#      enable `per_cell_memory_sa_bindings` below (1 SA per `(tenant, agent)`)
#      or graduate to a dedicated Memory Bank instance (Control 3B).
# =============================================================================

variable "pooled_tenants" {
  description = "Sample BYO IdP tenant metadata (in production at 1,000+ scale, register dynamically via Identity Platform API — zero Terraform runs per tenant)"
  type = map(object({
    display_name = string
    oidc_issuer  = string
    oidc_client  = string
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

variable "skills_gcs_bucket" {
  description = "Shared GCS bucket storing per-tenant custom skills under tenants/<tenant_id>/* (downscoped per turn via GCS-only IAM CAB)"
  type        = string
  default     = "cymbal-skills-pool"
}

variable "enable_per_cell_memory_iam_cel" {
  description = "Optional hard cloud-perimeter IAM memoryScope bindings (1 dedicated SA per tenant+agent pair; suited for <=100-binding tenant cells)"
  type        = bool
  default     = false
}

# Section 1: Cloud Identity Platform Tenants (Customer BYO IdP — NOT end-user GCP IAM)
resource "google_identity_platform_tenant" "byo_idp_tenant" {
  for_each     = var.pooled_tenants
  project      = var.project_id
  display_name = each.value.display_name
}

resource "google_identity_platform_tenant_oauth_idp_config" "tenant_oidc" {
  for_each     = var.pooled_tenants
  project      = var.project_id
  tenant       = google_identity_platform_tenant.byo_idp_tenant[each.key].name
  name         = "oidc.${substr(sha256(each.key), 0, 12)}"
  display_name = "${each.value.display_name}-oidc"
  client_id    = each.value.oidc_client
  issuer       = each.value.oidc_issuer
  enabled      = true
}

# Section 2: Single Shared 2LO Broker SA for GCS-Only IAM Credential Access Boundaries (CAB)
# The Vault calls Cloud STS to downscope this SA's OAuth2 token strictly to
# `//storage.googleapis.com/projects/_/buckets/<skills_gcs_bucket>` with prefix
# `resource.name.startsWith('projects/_/buckets/<bucket>/objects/tenants/<tenant_id>/')`.
resource "google_service_account" "pooled_vault_broker" {
  project      = var.project_id
  account_id   = "cymbal-vault-2lo-broker"
  display_name = "Cymbal Pattern A Pooled 2LO GCS-CAB & Memory Proxy SA"
}

resource "google_storage_bucket_iam_member" "skills_gcs_cab_base" {
  bucket = var.skills_gcs_bucket
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.pooled_vault_broker.email}"
}

# Section 3: Memory Bank IAM Condition — Valid GCP IAM CEL (`in`, never illegal `exists()`)
# Enforces non-empty scope keys at the IAM layer; in a 1,000+-tenant shared instance,
# tenant_id/user_id/agent_id isolation is enforced by the trusted server-side Memory
# proxy injecting verified ctx+jwt claims into Control 1 exact-match scopes.
resource "google_project_iam_member" "memory_bank_require_scope_keys" {
  project = var.project_id
  role    = "roles/aiplatform.memoryUser"
  member  = "serviceAccount:${google_service_account.pooled_vault_broker.email}"

  condition {
    title       = "require-nonempty-memory-scope-keys"
    description = "Fail closed unless tenant_id and agent_id scope keys are present (valid IAM CEL `in` operator; ListMemories/PurgeMemories do not support memoryScope conditions)."
    expression  = "'tenant_id' in api.getAttribute('aiplatform.googleapis.com/memoryScope', {}) && 'agent_id' in api.getAttribute('aiplatform.googleapis.com/memoryScope', {})"
  }
}

# Optional Section 3B: Per-Cell Dedicated SAs with Exact tenant_id + agent_id IAM CEL
# Use for small tenant cells (<=100 conditional bindings) when hard IAM-perimeter
# enforcement per (tenant, agent) is required without graduating to a full Pattern B project.
locals {
  cell_pairs = var.enable_per_cell_memory_iam_cel ? {
    for p in flatten([
      for tid, _ in var.pooled_tenants : [
        for aid in ["cymbal_shared_diagnostic_agent", "cymbal_regulatory_compliance_agent"] : {
          key       = "${tid}--${aid}"
          tenant_id = tid
          agent_id  = aid
          sa_id     = "mb-${substr(sha256("${tid}:${aid}"), 0, 12)}"
        }
      ]
    ]) : p.key => p
  } : {}
}

resource "google_service_account" "cell_memory_workload" {
  for_each     = local.cell_pairs
  project      = var.project_id
  account_id   = each.value.sa_id
  display_name = substr("Memory Cell SA ${each.value.tenant_id}/${each.value.agent_id}", 0, 100)
}

resource "google_project_iam_member" "cell_memory_bank_cel" {
  for_each = local.cell_pairs
  project  = var.project_id
  role     = "roles/aiplatform.memoryUser"
  member   = "serviceAccount:${google_service_account.cell_memory_workload[each.key].email}"

  condition {
    title       = substr("mb-scope-${each.value.sa_id}", 0, 64)
    description = "Exact Tenant ∩ Agent IAM memoryScope lock for cell SA (${each.value.tenant_id}, ${each.value.agent_id})."
    expression  = "api.getAttribute('aiplatform.googleapis.com/memoryScope', {})['tenant_id'] == '${each.value.tenant_id}' && api.getAttribute('aiplatform.googleapis.com/memoryScope', {})['agent_id'] == '${each.value.agent_id}'"
  }
}

output "identity_platform_tenant_ids" {
  description = "Cloud Identity Platform tenant IDs mapped 1:1 to corporate OIDC issuers"
  value       = { for k, t in google_identity_platform_tenant.byo_idp_tenant : k => t.name }
}

output "pooled_vault_broker_sa" {
  description = "Shared 2LO broker SA (GCS-only IAM CAB for custom skills + server-side Memory proxy)"
  value       = google_service_account.pooled_vault_broker.email
}
