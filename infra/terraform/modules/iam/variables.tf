variable "project" {
  type = string
}

variable "env" {
  type = string
}

variable "region" {
  type = string
}

variable "account_id" {
  type = string
}

variable "lake_bucket_arn" {
  type = string
}

variable "athena_results_bucket_arn" {
  type = string
}

variable "glue_database_name" {
  type = string
}

variable "athena_workgroup_name" {
  type = string
}

variable "ecr_repository_arn" {
  type = string
}

variable "github_repository" {
  type        = string
  description = "owner/repo allowed to assume the CI role, e.g. tiago/FootballPrediction"
}

variable "create_github_oidc_provider" {
  type        = bool
  description = "Create the account-wide GitHub OIDC provider (only in one environment)"
  default     = false
}

variable "tags" {
  type    = map(string)
  default = {}
}
