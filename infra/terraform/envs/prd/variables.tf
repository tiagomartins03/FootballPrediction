variable "project" {
  type    = string
  default = "fp"
}

variable "env" {
  type = string
}

variable "region" {
  type    = string
  default = "us-east-1"
}

variable "owner" {
  type    = string
  default = "data-engineering"
}

variable "github_repository" {
  type        = string
  description = "owner/repo, e.g. tiago/FootballPrediction"
}

variable "create_github_oidc_provider" {
  type    = bool
  default = false
}

variable "noncurrent_version_days" {
  type    = number
  default = 30
}

variable "athena_bytes_scanned_cutoff" {
  type    = number
  default = 1073741824
}

variable "monthly_budget_usd" {
  type    = string
  default = "10"
}

variable "budget_alert_emails" {
  type = list(string)
}

variable "log_retention_days" {
  type    = number
  default = 30
}
