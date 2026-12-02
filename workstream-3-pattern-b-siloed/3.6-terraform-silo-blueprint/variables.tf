variable "tenant_id" {
  description = "Short identifier for the regulated corporate tenant (e.g., finvault)"
  type        = string
  default     = "finvault"

  validation {
    condition     = can(regex("^[a-z][a-z0-9_]{0,20}$", var.tenant_id))
    error_message = "tenant_id must match ^[a-z][a-z0-9_]{0,20}$ so VPC-SC perimeter and KMS resource names remain valid."
  }
}

variable "tenant_silo_project_id" {
  description = "Dedicated Google Cloud Project ID for the tenant's Dedicated Silo"
  type        = string
}

variable "tenant_silo_project_number" {
  description = "Numeric Google Cloud Project Number for VPC-SC perimeter binding"
  type        = string
}

variable "access_context_policy_id" {
  description = "Organization Access Context Manager Policy ID"
  type        = string
}

variable "region" {
  description = "Primary region for the Dedicated Silo"
  type        = string
  default     = "us-central1"
}

variable "kms_protection_level" {
  description = "Cloud KMS protection level: HSM (FIPS 140-3 Level 3 production default) or SOFTWARE (non-production sandbox)"
  type        = string
  default     = "HSM"
}

variable "enable_confidential_gpu_pool" {
  description = "Set true to provision the 2-node a3-highgpu-1g (Intel TDX + NVIDIA H100 80GB Confidential GPU) pool for Gemma 3 27B IT"
  type        = bool
  default     = false
}

variable "vpc_sc_access_levels" {
  description = "Optional Access Context Manager access level names allowing CI/CD Terraform runner ingress into the perimeter"
  type        = list(string)
  default     = []
}

variable "model_armor_rep_project_number" {
  description = "Optional regional Model Armor REP service project number for VPC-SC template read ingress rule"
  type        = string
  default     = ""
}

variable "enable_pab" {
  description = "Set true to create an Org-level IAM Principal Access Boundary (PAB) policy (requires organization_id)"
  type        = bool
  default     = false
}

variable "organization_id" {
  description = "Numeric Google Cloud Organization ID (used when enable_pab = true)"
  type        = string
  default     = ""
}

variable "enable_access_approval" {
  description = "Set true to enroll all services in Cloud Access Approval (requires security_contact_email)"
  type        = bool
  default     = false
}

variable "security_contact_email" {
  description = "Tenant CISO/SOC notification email for Cloud Access Approval requests"
  type        = string
  default     = ""
}

output "cmek_crypto_key_id" {
  description = "Cloud KMS CMEK key URI governing the tenant's cryptographic kill-switch"
  value       = google_kms_crypto_key.tenant_agent_cmek.id
}

output "gke_etcd_cmek_key_id" {
  description = "Isolated Cloud KMS CMEK key URI encrypting GKE control-plane etcd"
  value       = google_kms_crypto_key.tenant_gke_etcd_cmek.id
}

output "vpc_sc_perimeter_name" {
  description = "Enforced VPC Service Controls perimeter name"
  value       = google_access_context_manager_service_perimeter.tenant_sovereign_perimeter.name
}
