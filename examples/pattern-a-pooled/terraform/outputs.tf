output "service_url" {
  description = "Authenticated Cloud Run URL for Pattern A Pooled service."
  value       = google_cloud_run_v2_service.pooled_service.uri
}

output "service_name" {
  description = "Cloud Run service name."
  value       = google_cloud_run_v2_service.pooled_service.name
}

output "bq_dataset" {
  description = "Multi-tenant BigQuery dataset ID."
  value       = google_bigquery_dataset.pooled_dataset.dataset_id
}

output "bq_table" {
  description = "Multi-tenant BigQuery table ID."
  value       = google_bigquery_table.pooled_entities.table_id
}

output "firestore_db" {
  description = "Named Firestore database for per-tenant RPM rate limiting."
  value       = google_firestore_database.ratelimit_db.name
}

output "monitoring_alert_policy" {
  description = "Cloud Monitoring alert policy resource name when enable_monitoring_alerts = true."
  value       = var.enable_monitoring_alerts ? google_monitoring_alert_policy.pooled_5xx_alert[0].name : ""
}

output "monitoring_notification_channel" {
  description = "Cloud Monitoring Email notification channel attached to the 5xx alert policy."
  value       = length(google_monitoring_notification_channel.ops_email) > 0 ? google_monitoring_notification_channel.ops_email[0].name : ""
}

output "tenant_caller_service_accounts" {
  description = "Map of tenant_id -> verified caller Service Account email when strict_jwt_tenant_binding = true."
  value       = { for t, sa in google_service_account.tenant_caller : t => sa.email }
}
