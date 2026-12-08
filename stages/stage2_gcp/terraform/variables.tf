variable "project_id" {
  type        = string
  description = "Pass with TF_VAR_project_id. Never commit it."
}

variable "region" {
  type    = string
  default = "us-central1"
}

variable "prefix" {
  type    = string
  default = "lab-a07"
}

variable "image" {
  type        = string
  default     = ""
  description = "Container image. Empty: create everything except the Cloud Run services."
}

variable "engine" {
  type        = string
  default     = ""
  description = "Agent Runtime resource name. Empty: do not create the relay."
}

variable "token_mode" {
  type        = string
  default     = "issuer"
  description = "passthrough: the ID token goes to the services as is. issuer: swapped for a narrow token."
  validation {
    condition     = contains(["passthrough", "issuer"], var.token_mode)
    error_message = "token_mode must be passthrough or issuer."
  }
}

variable "gw_principal" {
  type        = string
  default     = ""
  description = "principal://... of the agent behind Agent Gateway (Agent Identity). Never commit it."
}

variable "impersonator" {
  type        = string
  default     = ""
  description = "Member (user:...) allowed to act as the agent account for the reach tests. Never commit it."
}
