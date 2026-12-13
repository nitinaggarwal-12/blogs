output "service_url" {
  description = "Authenticated Cloud Run URL for Pattern B Sovereign Silo service."
  value       = google_cloud_run_v2_service.silo_service.uri
}

output "kms_keyring" {
  description = "Cloud KMS Keyring name."
  value       = google_kms_key_ring.silo_kr.name
}

output "kms_key_name" {
  description = "Cloud KMS CMEK CryptoKey name."
  value       = google_kms_crypto_key.tenant_cmek.name
}

output "bq_dataset" {
  description = "CMEK-encrypted BigQuery vault dataset ID."
  value       = google_bigquery_dataset.sovereign_vault.dataset_id
}

output "bq_table" {
  description = "CMEK-encrypted BigQuery vault table ID."
  value       = google_bigquery_table.vault_records.table_id
}

output "gcs_bucket" {
  description = "CMEK-encrypted sovereign GCS bucket name."
  value       = google_storage_bucket.sovereign_gcs.name
}

output "service_name" {
  description = "Cloud Run sovereign silo service name."
  value       = google_cloud_run_v2_service.silo_service.name
}

output "monitoring_alert_policy" {
  description = "Cloud Monitoring alert policy resource name when enable_monitoring_alerts = true."
  value       = var.enable_monitoring_alerts ? google_monitoring_alert_policy.silo_5xx_alert[0].name : ""
}

output "monitoring_notification_channel" {
  description = "Cloud Monitoring Email notification channel attached to the 5xx alert policy."
  value       = length(google_monitoring_notification_channel.ops_email) > 0 ? google_monitoring_notification_channel.ops_email[0].name : ""
}

output "tenant_caller_service_accounts" {
  description = "Map of tenant_id -> verified caller Service Account email when strict_jwt_tenant_binding = true."
  value       = { for t, sa in google_service_account.tenant_caller : t => sa.email }
}
