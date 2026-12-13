variable "project_id" {
  description = "Customer GCP project ID (auto-populated by deploy.sh)."
  type        = string
}

variable "region" {
  description = "GCP region for Cloud KMS, BigQuery, GCS, VPC, and Cloud Run (must match KMS + BQ/GCS region)."
  type        = string
  default     = "us-central1"
}

variable "image_uri" {
  description = "Container image URI built in the customer's Artifact Registry."
  type        = string
}

variable "kms_protection_level" {
  description = "Cloud KMS key protection level (SOFTWARE for zero-HSM-fee sandboxes; HSM for FIPS 140-2 Level 3 production)."
  type        = string
  default     = "SOFTWARE"

  validation {
    condition     = contains(["SOFTWARE", "HSM"], var.kms_protection_level)
    error_message = "kms_protection_level must be SOFTWARE or HSM."
  }
}

variable "enable_vpc_sc" {
  description = "Set true only if you hold Org-level Access Context Manager permissions and supply access_context_policy_id."
  type        = bool
  default     = false
}

variable "access_context_policy_id" {
  description = "Optional Organization Access Context Policy ID (required only when enable_vpc_sc = true)."
  type        = string
  default     = ""
}

variable "cloud_run_ingress" {
  description = "Cloud Run ingress policy (INGRESS_TRAFFIC_ALL for Cloud Shell sandbox; INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER in production)."
  type        = string
  default     = "INGRESS_TRAFFIC_ALL"

  validation {
    condition     = contains(["INGRESS_TRAFFIC_ALL", "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER", "INGRESS_TRAFFIC_INTERNAL_ONLY"], var.cloud_run_ingress)
    error_message = "cloud_run_ingress must be INGRESS_TRAFFIC_ALL, INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER, or INGRESS_TRAFFIC_INTERNAL_ONLY."
  }
}

variable "sovereign_tenant_id" {
  description = "Dedicated single tenant ID bound to this sovereign silo."
  type        = string
  default     = "finvault"
}

variable "strict_jwt_tenant_binding" {
  description = "When true (production), require verified IdP tenant claim matching sovereign_tenant_id."
  type        = bool
  default     = false
}

variable "idp_issuer_tenant_map_json" {
  description = "Optional JSON map of verified IdP issuer or hd domain -> tenant_id."
  type        = string
  default     = "{}"
}

variable "enable_live_gemini" {
  description = "When true, enables regional Vertex AI Gemini inference pinned to var.region."
  type        = bool
  default     = false
}

variable "vertex_model" {
  description = "Regional Vertex AI Gemini model ID used when enable_live_gemini = true."
  type        = string
  default     = "gemini-3.5-flash"
}

variable "enable_monitoring_alerts" {
  description = "When true, provisions a Cloud Monitoring Alert Policy tracking sovereign silo 5xx error rates."
  type        = bool
  default     = false
}

variable "alert_notification_email" {
  description = "Optional email address for an automatically provisioned Cloud Monitoring Email Notification Channel attached to the 5xx alert policy."
  type        = string
  default     = ""
}

variable "notification_channel_ids" {
  description = "Optional list of pre-existing Cloud Monitoring notification channel resource names attached to the 5xx alert policy."
  type        = list(string)
  default     = []
}

variable "operator_member" {
  description = "Optional IAM member (user:<email> or serviceAccount:<email>) granted roles/iam.serviceAccountTokenCreator on demo tenant caller SAs when strict_jwt_tenant_binding = true."
  type        = string
  default     = ""
}

variable "provision_demo_tenant_identities" {
  description = "When strict_jwt_tenant_binding = true, provision least-privilege per-tenant caller Service Accounts mapped in IDP_ISSUER_TENANT_MAP_JSON for live OIDC impersonation proofs."
  type        = bool
  default     = true
}
