output "hub_router_url" {
  description = "Single SaaS Hub Router URL (routes dynamically to Pool or Enterprise PSC Spoke)."
  value       = google_cloud_run_v2_service.hub_router.uri
}

output "hub_router_service_name" {
  description = "Cloud Run Hub Router service name."
  value       = google_cloud_run_v2_service.hub_router.name
}

output "psc_service_attachment" {
  description = "Enterprise Spoke Private Service Connect Producer Service Attachment."
  value       = google_compute_service_attachment.spoke_psc_attachment.id
}

output "hub_psc_consumer_ip" {
  description = "Private Service Connect Consumer IP inside Hub VPC."
  value       = google_compute_address.hub_psc_ip.address
}

output "firestore_routing_db" {
  description = "Named Firestore database holding live tenant routing documents."
  value       = google_firestore_database.routing_db.name
}

output "kms_signing_key_version" {
  description = "Asymmetric Cloud KMS ES256 signing CryptoKeyVersion for ctx+jwt."
  value       = "${google_kms_crypto_key.ctx_signer.id}/cryptoKeyVersions/1"
}

output "monitoring_alert_policy" {
  description = "Cloud Monitoring alert policy resource name when enable_monitoring_alerts = true."
  value       = var.enable_monitoring_alerts ? google_monitoring_alert_policy.hybrid_5xx_alert[0].name : ""
}

output "monitoring_notification_channel" {
  description = "Cloud Monitoring Email notification channel attached to the 5xx alert policy."
  value       = length(google_monitoring_notification_channel.ops_email) > 0 ? google_monitoring_notification_channel.ops_email[0].name : ""
}

output "tenant_caller_service_accounts" {
  description = "Map of tenant_id -> verified caller Service Account email when strict_jwt_tenant_binding = true."
  value       = { for t, sa in google_service_account.tenant_caller : t => sa.email }
}
