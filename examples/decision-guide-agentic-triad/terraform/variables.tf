variable "project_id" {
  description = "Customer GCP project ID (auto-populated by deploy.sh)."
  type        = string
}

variable "region" {
  description = "GCP region for the 3 Agentic Triad Cloud Run services and Cloud KMS ES256 key (set bq_location separately for the BigQuery dataset)."
  type        = string
  default     = "us-central1"
}

variable "bq_location" {
  description = "BigQuery dataset location for the Zero-PII telemetry ledger (defaults to US multi-region; set to EU or a matching region such as europe-west1 for regional residency)."
  type        = string
  default     = "US"
}

variable "image_uri" {
  description = "Container image URI built in the customer's Artifact Registry."
  type        = string
}

variable "kms_protection_level" {
  description = "Cloud KMS asymmetric ES256 signing key protection level (SOFTWARE for sandbox; HSM for production)."
  type        = string
  default     = "SOFTWARE"

  validation {
    condition     = contains(["SOFTWARE", "HSM"], var.kms_protection_level)
    error_message = "kms_protection_level must be SOFTWARE or HSM."
  }
}

variable "cloud_run_ingress" {
  description = "Cloud Run ingress policy applied to all 3 Triad services (INGRESS_TRAFFIC_ALL for Cloud Shell sandbox). Note: INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER also permits external ALBs, and restricting Specialist/MCP ingress requires adding VPC egress (ALL_TRAFFIC + Private Google Access) or an internal ALB/PSC on calling services."
  type        = string
  default     = "INGRESS_TRAFFIC_ALL"

  validation {
    condition     = contains(["INGRESS_TRAFFIC_ALL", "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER", "INGRESS_TRAFFIC_INTERNAL_ONLY"], var.cloud_run_ingress)
    error_message = "cloud_run_ingress must be INGRESS_TRAFFIC_ALL, INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER, or INGRESS_TRAFFIC_INTERNAL_ONLY."
  }
}

variable "strict_jwt_tenant_binding" {
  description = "When true (production), require verified X-Tenant-Context ES256 or BYO IdP tenant claim on /v1/triad/execute."
  type        = bool
  default     = false
}

variable "expected_oidc_audience" {
  description = "Optional expected OIDC `aud` claim enforced by a2a_orchestrator (e.g., Orchestrator URL or custom ingress domain). Leave empty in sandbox mode so user-credential `gcloud auth print-identity-token` works in verify.sh."
  type        = string
  default     = ""
}

variable "idp_issuer_tenant_map_json" {
  description = "Optional JSON map of verified Google-signed OIDC email, sub, iss, or hd domain -> tenant_id (external IdPs such as Entra ID or Okta require Identity Platform / custom JWKS verification at ingress)."
  type        = string
  default     = "{}"
}

variable "enable_live_gemini" {
  description = "When true, grants roles/aiplatform.user to Specialist SA and logs real Vertex AI Gemini token counts to BigQuery."
  type        = bool
  default     = false
}

variable "vertex_model" {
  description = "Vertex AI Gemini model ID used when enable_live_gemini = true."
  type        = string
  default     = "gemini-3.5-flash"
}

variable "enable_monitoring_alerts" {
  description = "When true, provisions a Cloud Monitoring Alert Policy tracking A2A Orchestrator 5xx error rates."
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
