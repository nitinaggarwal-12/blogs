output "orchestrator_url" {
  description = "Authenticated Cloud Run URL for the A2A Root Orchestrator."
  value       = google_cloud_run_v2_service.a2a_orchestrator.uri
}

output "orchestrator_service_name" {
  description = "Cloud Run service name for A2A Root Orchestrator."
  value       = google_cloud_run_v2_service.a2a_orchestrator.name
}

output "specialist_url" {
  description = "Authenticated Cloud Run URL for the A2A Specialist publishing /.well-known/agent-card.json."
  value       = google_cloud_run_v2_service.a2a_specialist.uri
}

output "mcp_gateway_url" {
  description = "Authenticated Cloud Run URL for the Governed MCP Tool Gateway."
  value       = google_cloud_run_v2_service.mcp_gateway.uri
}

output "bq_dataset" {
  description = "Zero-PII BigQuery FinOps dataset ID."
  value       = google_bigquery_dataset.finops_dataset.dataset_id
}

output "bq_table" {
  description = "Zero-PII BigQuery FinOps chargeback table ID."
  value       = google_bigquery_table.finops_chargeback.table_id
}

output "kms_signing_key_version" {
  description = "Asymmetric Cloud KMS ES256 signing CryptoKeyVersion for ctx+jwt propagation."
  value       = "${google_kms_crypto_key.triad_ctx_signer.id}/cryptoKeyVersions/1"
}

output "monitoring_alert_policy" {
  description = "Cloud Monitoring alert policy resource name when enable_monitoring_alerts = true."
  value       = var.enable_monitoring_alerts ? google_monitoring_alert_policy.triad_5xx_alert[0].name : ""
}

output "monitoring_notification_channel" {
  description = "Cloud Monitoring Email notification channel attached to the 5xx alert policy."
  value       = length(google_monitoring_notification_channel.ops_email) > 0 ? google_monitoring_notification_channel.ops_email[0].name : ""
}

output "tenant_caller_service_accounts" {
  description = "Map of tenant_id -> verified caller Service Account email when strict_jwt_tenant_binding = true."
  value       = { for t, sa in google_service_account.tenant_caller : t => sa.email }
}
