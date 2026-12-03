# =============================================================================
# Workstream 2.6: Issuer-Bound WIF & Memory Bank IAM CEL (Pattern A — Pooled)
# Uses SHA-256 deterministic identifiers (never MD5) for per-tenant 2LO SAs and
# Workload Identity Federation OIDC pool providers.
# =============================================================================

variable "pooled_tenants" {
  description = "Map of pooled enterprise tenants with corporate OIDC issuer locks and entitled catalog agents"
  type = map(object({
    oidc_issuer     = string
    oidc_audience   = string
    entitled_agents = list(string)
  }))
  default = {
    finvault = {
      oidc_issuer   = "https://finvault.okta.com/oauth2/default"
      oidc_audience = "https://cymbal.example.com/agents"
      entitled_agents = [
        "cymbal_shared_diagnostic_agent",
        "finvault_regulatory_escalation_agent",
      ]
    }
    retailstream = {
      oidc_issuer   = "https://login.microsoftonline.com/retailstream-tenant/v2.0"
      oidc_audience = "https://cymbal.example.com/agents"
      entitled_agents = [
        "cymbal_shared_diagnostic_agent",
      ]
    }
  }
}

# Section 1: Issuer-Bound Workload Identity Federation (WIF) Pool & Per-Tenant OIDC Providers
resource "google_iam_workload_identity_pool" "cymbal_pooled_tenants" {
  workload_identity_pool_id = "cymbal-pooled-tenants"
  display_name              = "Cymbal Pooled Tenant Pool"
  description               = "Multi-tenant OIDC federation pool enforcing 1:1 issuer-to-tenant_id attribute locking."
}

resource "google_iam_workload_identity_pool_provider" "tenant_oidc" {
  for_each                           = var.pooled_tenants
  workload_identity_pool_id          = google_iam_workload_identity_pool.cymbal_pooled_tenants.workload_identity_pool_id
  workload_identity_pool_provider_id = "idp-${substr(sha256(each.key), 0, 10)}"
  display_name                       = substr("OIDC ${each.key}", 0, 32)

  attribute_mapping = {
    "google.subject"      = "assertion.sub"
    "attribute.tenant_id" = "'${each.key}'"
    "attribute.user_role" = "assertion.groups"
  }

  attribute_condition = "assertion.iss == '${each.value.oidc_issuer}'"

  oidc {
    issuer_uri        = each.value.oidc_issuer
    allowed_audiences = [each.value.oidc_audience]
  }
}

# Deterministic per-tenant 2LO workload service account (ct-<sha256[:12]>)
resource "google_service_account" "tenant_workload" {
  for_each     = var.pooled_tenants
  account_id   = "ct-${substr(sha256(each.key), 0, 12)}"
  display_name = "Pooled 2LO Service Account for ${each.key}"
}

# Section 3 (Control 2): Cloud IAM memoryScope CEL Condition on Memory Bank in Gemini
locals {
  pooled_tenant_agent_pairs = merge([
    for tenant_id, cfg in var.pooled_tenants : {
      for agent_id in cfg.entitled_agents :
      "${tenant_id}:${agent_id}" => {
        tenant_id = tenant_id
        agent_id  = agent_id
      }
    }
  ]...)
}

resource "google_project_iam_member" "memory_bank_cel_scope" {
  for_each = local.pooled_tenant_agent_pairs
  project  = var.project_id
  role     = "roles/aiplatform.memoryUser"
  member   = "serviceAccount:${google_service_account.tenant_workload[each.value.tenant_id].email}"

  condition {
    title       = "memory-scope-${each.value.tenant_id}-${each.value.agent_id}"
    description = "Locks tenant 2LO SA strictly to its own tenant_id and agent_id in Memory Bank."
    expression  = "api.getAttribute('aiplatform.googleapis.com/memoryScope', {})['tenant_id'] == '${each.value.tenant_id}' && api.getAttribute('aiplatform.googleapis.com/memoryScope', {})['agent_id'] == '${each.value.agent_id}'"
  }
}

output "tenant_2lo_service_accounts" {
  description = "Deterministic SHA-256 per-tenant 2LO workload service account emails"
  value       = { for k, sa in google_service_account.tenant_workload : k => sa.email }
}
