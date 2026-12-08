# IAM is additive (*_iam_member) and every name has the prefix. APIs are enabled outside.

locals {
  labels      = { purpose = var.prefix }
  user_prefix = "${var.prefix}-"
  run         = var.image == "" ? 0 : 1
}

resource "google_service_account" "sa" {
  for_each     = toset(["agent", "mcp", "service", "issuer", "relay", "build", "invoker"])
  account_id   = "${var.prefix}-${each.key}"
  display_name = "Scoped agent ${each.key}"
}

resource "google_project_iam_member" "role" {
  for_each = {
    agent_model   = ["agent", "roles/aiplatform.user"]
    agent_session = ["agent", "roles/aiplatform.sessionUser"]
    agent_trace   = ["agent", "roles/cloudtrace.agent"]
    agent_log     = ["agent", "roles/logging.logWriter"]
    relay_agent   = ["relay", "roles/aiplatform.user"]
    build_log     = ["build", "roles/logging.logWriter"]
  }
  project = var.project_id
  role    = each.value[1]
  member  = google_service_account.sa[each.value[0]].member
}

resource "random_id" "suffix" {
  byte_length = 3
}

resource "google_storage_bucket" "staging" {
  name                        = "${var.prefix}-staging-${random_id.suffix.hex}"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true
  labels                      = local.labels
}

resource "google_storage_bucket_iam_member" "build_reads_source" {
  bucket = google_storage_bucket.staging.name
  role   = "roles/storage.objectViewer"
  member = google_service_account.sa["build"].member
}

resource "google_artifact_registry_repository" "images" {
  repository_id = "${var.prefix}-images"
  location      = var.region
  format        = "DOCKER"
  labels        = local.labels
}

resource "google_artifact_registry_repository_iam_member" "build_pushes" {
  repository = google_artifact_registry_repository.images.name
  location   = var.region
  role       = "roles/artifactregistry.writer"
  member     = google_service_account.sa["build"].member
}

# Signing key of the token issuer. The private key cannot be exported.
resource "google_kms_key_ring" "issuer" {
  name     = "${var.prefix}-${random_id.suffix.hex}"
  location = var.region
}

resource "google_kms_crypto_key" "issuer" {
  name                       = "issuer"
  key_ring                   = google_kms_key_ring.issuer.id
  purpose                    = "ASYMMETRIC_SIGN"
  destroy_scheduled_duration = "86400s"
  labels                     = local.labels
  version_template {
    algorithm        = "EC_SIGN_P256_SHA256"
    protection_level = "SOFTWARE"
  }
}

data "google_kms_crypto_key_version" "issuer" {
  crypto_key = google_kms_crypto_key.issuer.id
}

resource "google_kms_crypto_key_iam_member" "issuer_signs" {
  crypto_key_id = google_kms_crypto_key.issuer.id
  role          = "roles/cloudkms.signer"
  member        = google_service_account.sa["issuer"].member
}

# Only for agent_reach.py: lets one person act as the agent account, and as nothing else.
resource "google_service_account_iam_member" "impersonate_agent" {
  count              = var.impersonator == "" ? 0 : 1
  service_account_id = google_service_account.sa["agent"].name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = var.impersonator
}

# The agent behind Agent Gateway runs as its Agent Identity. It may get ID tokens of the invoker
# account, whose only permission is calling the MCP server.
resource "google_service_account_iam_member" "gw_agent_uses_invoker" {
  count              = var.gw_principal == "" ? 0 : 1
  service_account_id = google_service_account.sa["invoker"].name
  role               = "roles/iam.serviceAccountOpenIdTokenCreator"
  member             = var.gw_principal
}

resource "google_project_iam_member" "gw_agent" {
  for_each = var.gw_principal == "" ? toset([]) : toset([
    "roles/aiplatform.user", "roles/aiplatform.sessionUser", "roles/cloudtrace.agent",
    "roles/logging.logWriter", "roles/serviceusage.serviceUsageConsumer",
  ])
  project = var.project_id
  role    = each.value
  member  = var.gw_principal
}
