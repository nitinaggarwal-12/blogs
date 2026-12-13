variable "project_id" {
  description = "Customer GCP project ID (auto-populated by deploy.sh)."
  type        = string
}

variable "region" {
  description = "GCP region for Cloud Run, BigQuery, and Firestore."
  type        = string
  default     = "us-central1"
}

variable "image_uri" {
  description = "Container image URI built in the customer's Artifact Registry."
  type        = string
}

variable "rpm_limit_per_tenant" {
  description = "Per-tenant requests-per-minute bulkhead limit (low default makes HTTP 429 easy to test in verify.sh)."
  type        = number
  default     = 5
}

variable "operator_member" {
  description = "Optional IAM member (user:<email> or serviceAccount:<email>) granted unscoped TRUE row-access policy to seed data and run BEFORE baseline comparison."
  type        = string
  default     = ""
}

variable "cloud_run_ingress" {
  description = "Cloud Run ingress policy (INGRESS_TRAFFIC_ALL for zero-edit Cloud Shell sandbox; INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER in production behind ALB + Cloud Armor)."
  type        = string
  default     = "INGRESS_TRAFFIC_ALL"

  validation {
    condition     = contains(["INGRESS_TRAFFIC_ALL", "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER", "INGRESS_TRAFFIC_INTERNAL_ONLY"], var.cloud_run_ingress)
    error_message = "cloud_run_ingress must be INGRESS_TRAFFIC_ALL, INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER, or INGRESS_TRAFFIC_INTERNAL_ONLY."
  }
}

variable "strict_jwt_tenant_binding" {
  description = "When true (production), derive tenant_id strictly from verified OIDC/BYO IdP claims and reject raw request body tenant_id."
  type        = bool
  default     = false
}

variable "idp_issuer_tenant_map_json" {
  description = "Optional JSON map of verified IdP issuer or hd domain -> tenant_id for BYO IdP federation."
  type        = string
  default     = "{}"
}

variable "enable_live_gemini" {
  description = "When true, grants roles/aiplatform.user and enables grounded live Vertex AI Gemini inference on /v1/pooled/query."
  type        = bool
  default     = false
}

variable "vertex_model" {
  description = "Vertex AI Gemini model ID used when enable_live_gemini = true."
  type        = string
  default     = "gemini-3.5-flash"
}

variable "enable_monitoring_alerts" {
  description = "When true, provisions a Cloud Monitoring Alert Policy tracking Cloud Run 5xx error rate and p95 latency."
  type        = bool
  default     = false
}

variable "alert_notification_email" {
  description = "Optional email address for an automatically provisioned Cloud Monitoring Email Notification Channel attached to the 5xx alert policy."
  type        = string
  default     = ""
}

variable "notification_channel_ids" {
  description = "Optional list of pre-existing Cloud Monitoring notification channel resource names (e.g. PagerDuty, Slack, Email) attached to the 5xx alert policy."
  type        = list(string)
  default     = []
}

variable "provision_demo_tenant_identities" {
  description = "When strict_jwt_tenant_binding = true, provision least-privilege per-tenant caller Service Accounts mapped in IDP_ISSUER_TENANT_MAP_JSON for live OIDC impersonation proofs."
  type        = bool
  default     = true
}

variable "redis_host" {
  description = "Optional Memorystore for Redis private IP for high-RPS production bulkheads (leaves Firestore fallback when empty)."
  type        = string
  default     = ""
}

variable "redis_port" {
  description = "Memorystore for Redis TCP port."
  type        = number
  default     = 6379
}
