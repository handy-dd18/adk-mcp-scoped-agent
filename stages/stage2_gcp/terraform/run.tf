# All services require IAM. There is no allUsers binding.

locals {
  common_env = { PROJECT_ID = var.project_id, USER_PREFIX = local.user_prefix }
}

resource "google_cloud_run_v2_service" "service" {
  for_each            = local.run == 1 ? toset(["shop", "learn"]) : toset([])
  name                = "${var.prefix}-${each.key}"
  location            = var.region
  deletion_protection = false
  labels              = local.labels
  template {
    service_account = google_service_account.sa["service"].email
    scaling { max_instance_count = 1 }
    containers {
      image = var.image
      dynamic "env" {
        for_each = merge(local.common_env, {
          ROLE               = "service"
          SERVICE_TOKEN_MODE = var.token_mode == "issuer" ? "issuer" : "idp"
          ISSUER_PUBLIC_KEY  = data.google_kms_crypto_key_version.issuer.public_key[0].pem
        })
        content {
          name  = env.key
          value = env.value
        }
      }
    }
  }
}

resource "google_cloud_run_v2_service" "issuer" {
  count               = local.run
  name                = "${var.prefix}-issuer"
  location            = var.region
  deletion_protection = false
  labels              = local.labels
  template {
    service_account = google_service_account.sa["issuer"].email
    scaling { max_instance_count = 1 }
    containers {
      image = var.image
      dynamic "env" {
        for_each = merge(local.common_env, {
          ROLE            = "issuer"
          KMS_KEY_VERSION = trimprefix(data.google_kms_crypto_key_version.issuer.id, "//cloudkms.googleapis.com/v1/")
        })
        content {
          name  = env.key
          value = env.value
        }
      }
    }
  }
}

resource "google_cloud_run_v2_service" "mcp" {
  count               = local.run
  name                = "${var.prefix}-mcp"
  location            = var.region
  deletion_protection = false
  labels              = local.labels
  template {
    service_account = google_service_account.sa["mcp"].email
    scaling { max_instance_count = 2 }
    containers {
      image = var.image
      dynamic "env" {
        for_each = merge(local.common_env, {
          ROLE            = "mcp"
          DOWNSTREAM_MODE = var.token_mode
          SHOP_BASE       = google_cloud_run_v2_service.service["shop"].uri
          LEARN_BASE      = google_cloud_run_v2_service.service["learn"].uri
          ISSUER_URL      = google_cloud_run_v2_service.issuer[0].uri
        })
        content {
          name  = env.key
          value = env.value
        }
      }
    }
  }
}

resource "google_cloud_run_v2_service" "relay" {
  count               = var.engine == "" ? 0 : local.run
  name                = "${var.prefix}-relay"
  location            = var.region
  deletion_protection = false
  labels              = local.labels
  template {
    service_account = google_service_account.sa["relay"].email
    scaling { max_instance_count = 2 }
    containers {
      image = var.image
      dynamic "env" {
        for_each = merge(local.common_env, {
          ROLE       = "relay"
          ENGINE_URL = "https://${var.region}-aiplatform.googleapis.com/v1/${var.engine}"
        })
        content {
          name  = env.key
          value = env.value
        }
      }
    }
  }
}

# Who may call whom: agent -> mcp -> shop, learn, issuer
locals {
  invokers = local.run == 0 ? {} : {
    agent_mcp  = [google_cloud_run_v2_service.mcp[0].name, "agent"]
    gw_mcp     = [google_cloud_run_v2_service.mcp[0].name, "invoker"]
    mcp_shop   = [google_cloud_run_v2_service.service["shop"].name, "mcp"]
    mcp_learn  = [google_cloud_run_v2_service.service["learn"].name, "mcp"]
    mcp_issuer = [google_cloud_run_v2_service.issuer[0].name, "mcp"]
  }
}

resource "google_cloud_run_v2_service_iam_member" "invoker" {
  for_each = local.invokers
  name     = each.value[0]
  location = var.region
  role     = "roles/run.invoker"
  member   = google_service_account.sa[each.value[1]].member
}
