output "staging_bucket" { value = google_storage_bucket.staging.name }
output "image_base" { value = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.images.repository_id}/app" }
output "service_accounts" { value = { for k, v in google_service_account.sa : k => v.email } }
output "urls" {
  value = local.run == 0 ? {} : merge(
    { for k, v in google_cloud_run_v2_service.service : k => v.uri },
    { issuer = google_cloud_run_v2_service.issuer[0].uri, mcp = google_cloud_run_v2_service.mcp[0].uri },
    { for v in google_cloud_run_v2_service.relay : "relay" => v.uri },
  )
}
