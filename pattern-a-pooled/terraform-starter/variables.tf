variable "project_id" {
  description = "Google Cloud Project ID hosting the Cymbal Pattern A (Pooled) environment"
  type        = string
}

variable "region" {
  description = "Primary Google Cloud region for Agent Runtime, Cloud Run, and Memorystore"
  type        = string
  default     = "us-central1"
}

variable "gateway_container_image" {
  description = "Container image URI for the Cymbal 5-Hop Pooled Agent Gateway"
  type        = string
  default     = "us-central1-docker.pkg.dev/cymbal-pooled-saas-prod/containers/cymbal-agent-gateway:v2.0"
}

variable "vpc_network" {
  description = "VPC network self_link or name shared by Memorystore for Redis and Cloud Run Direct VPC Egress"
  type        = string
  default     = "default"
}

variable "vpc_subnet" {
  description = "Regional subnetwork name for Cloud Run Direct VPC Egress"
  type        = string
  default     = "default"
}

variable "shared_context_cache_name" {
  description = "Optional Gemini cachedContents resource name (projects/{project}/locations/{region}/cachedContents/{id})"
  type        = string
  default     = ""
}

output "pooled_gateway_uri" {
  description = "Internal URL of the Cymbal Pooled Agent Gateway"
  value       = google_cloud_run_v2_service.cymbal_pooled_gateway.uri
}

output "redis_bulkhead_host" {
  description = "Memorystore for Redis host used for per-tenant token & rate bulkheads"
  value       = google_redis_instance.tenant_token_bulkhead.host
}

output "platform_dek_kek_id" {
  description = "Shared platform Cloud KMS KEK resource ID wrapping per-tenant app-layer AEAD DEKs"
  value       = google_kms_crypto_key.platform_dek_kek.id
}
