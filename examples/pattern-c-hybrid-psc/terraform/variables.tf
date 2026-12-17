variable "project_id" {
  description = "Customer Hub GCP project ID (auto-populated by deploy.sh)."
  type        = string
}

variable "spoke_project_id" {
  description = "Optional separate GCP project ID for the Enterprise Spoke (defaults to project_id so single-project sandboxes work with zero edits)."
  type        = string
  default     = ""
}

variable "region" {
  description = "GCP region for Hub VPC, Spoke VPC, PSC, Cloud KMS, Firestore, and Cloud Run."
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
  description = "Hub Router & Shared Pool ingress policy (INGRESS_TRAFFIC_ALL for Cloud Shell sandbox; INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER in production)."
  type        = string
  default     = "INGRESS_TRAFFIC_ALL"

  validation {
    condition     = contains(["INGRESS_TRAFFIC_ALL", "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER", "INGRESS_TRAFFIC_INTERNAL_ONLY"], var.cloud_run_ingress)
    error_message = "cloud_run_ingress must be INGRESS_TRAFFIC_ALL, INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER, or INGRESS_TRAFFIC_INTERNAL_ONLY."
  }
}

variable "spoke_ingress" {
  description = "Dedicated Enterprise Spoke ingress policy (defaults to INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER, which blocks direct public run.app calls while allowing internal and external ALBs; set INGRESS_TRAFFIC_INTERNAL_ONLY in production to restrict to internal/VPC-SC and Regional Internal ALB traffic only)."
  type        = string
  default     = "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"

  validation {
    condition     = contains(["INGRESS_TRAFFIC_ALL", "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER", "INGRESS_TRAFFIC_INTERNAL_ONLY"], var.spoke_ingress)
    error_message = "spoke_ingress must be INGRESS_TRAFFIC_ALL, INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER, or INGRESS_TRAFFIC_INTERNAL_ONLY."
  }
}

variable "route_spoke_via_psc" {
  description = "When true, Hub Router sends Enterprise Spoke traffic directly over Direct VPC Egress -> Hub PSC consumer IP -> Spoke Regional ILB."
  type        = bool
  default     = true
}

variable "strict_jwt_tenant_binding" {
  description = "When true (production), derive tenant_id strictly from verified OIDC/BYO IdP claims."
  type        = bool
  default     = false
}

variable "idp_issuer_tenant_map_json" {
  description = "Optional JSON map of verified IdP issuer or hd domain -> tenant_id."
  type        = string
  default     = "{}"
}

variable "enable_live_gemini" {
  description = "When true, grants roles/aiplatform.user and enables grounded live Vertex AI Gemini inference on Pool & Spoke backends."
  type        = bool
  default     = false
}

variable "vertex_model" {
  description = "Vertex AI Gemini model ID used when enable_live_gemini = true."
  type        = string
  default     = "gemini-3.5-flash"
}

variable "enable_monitoring_alerts" {
  description = "When true, provisions a Cloud Monitoring Alert Policy tracking Hub Router 5xx error rates."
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

variable "expected_oidc_audience" {
  description = "Optional expected OIDC `aud` claim enforced by hub_router (e.g., Hub Router URL or custom ingress domain). Leave empty in sandbox mode so user-credential `gcloud auth print-identity-token` works in verify.sh."
  type        = string
  default     = ""
}
