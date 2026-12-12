variable "project_id" {
  description = "Customer GCP project ID (auto-populated by deploy.sh)."
  type        = string
}

variable "region" {
  description = "GCP region for the 3 Agentic Triad Cloud Run services, Cloud KMS ES256 key, and BigQuery FinOps ledger."
  type        = string
  default     = "us-central1"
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
  description = "Cloud Run ingress policy for Orchestrator (INGRESS_TRAFFIC_ALL for Cloud Shell sandbox; INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER in production)."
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

variable "idp_issuer_tenant_map_json" {
  description = "Optional JSON map of verified IdP issuer or hd domain -> tenant_id."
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
