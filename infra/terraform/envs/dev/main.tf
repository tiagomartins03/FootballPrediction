# Environment root module. dev, qa and prd share this file; differences live in terraform.tfvars
# and the backend key, so the three environments are guaranteed to have the same shape.

terraform {
  required_version = ">= 1.6"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.40, < 7.0"
    }
  }

  # Remote state (create the bucket + lock table once, by hand or with a bootstrap stack).
  # Leave commented to use local state while experimenting.
  # backend "s3" {
  #   bucket         = "fp-terraform-state-<account_id>"
  #   key            = "football-prediction/dev/terraform.tfstate"
  #   region         = "us-east-1"
  #   dynamodb_table = "fp-terraform-locks"
  #   encrypt        = true
  # }
}

provider "aws" {
  region = var.region

  default_tags {
    tags = local.tags
  }
}

data "aws_caller_identity" "current" {}

locals {
  account_id = data.aws_caller_identity.current.account_id
  tags = {
    project    = var.project
    env        = var.env
    owner      = var.owner
    managed_by = "terraform"
    repository = var.github_repository
  }
}

module "data_lake" {
  source = "../../modules/data_lake"

  project                     = var.project
  env                         = var.env
  account_id                  = local.account_id
  owner                       = var.owner
  noncurrent_version_days     = var.noncurrent_version_days
  athena_bytes_scanned_cutoff = var.athena_bytes_scanned_cutoff
  tags                        = local.tags
}

module "ecr" {
  source = "../../modules/ecr"

  project = var.project
  env     = var.env
  tags    = local.tags
}

module "iam" {
  source = "../../modules/iam"

  project                     = var.project
  env                         = var.env
  region                      = var.region
  account_id                  = local.account_id
  lake_bucket_arn             = module.data_lake.lake_bucket_arn
  athena_results_bucket_arn   = module.data_lake.athena_results_bucket_arn
  glue_database_name          = module.data_lake.glue_database_name
  athena_workgroup_name       = module.data_lake.athena_workgroup_name
  ecr_repository_arn          = module.ecr.repository_arn
  github_repository           = var.github_repository
  create_github_oidc_provider = var.create_github_oidc_provider
  tags                        = local.tags
}

module "budget" {
  source = "../../modules/budget"

  project           = var.project
  env               = var.env
  monthly_limit_usd = var.monthly_budget_usd
  alert_emails      = var.budget_alert_emails
}

resource "aws_cloudwatch_log_group" "pipeline" {
  name              = "/${var.project}/${var.env}/pipeline"
  retention_in_days = var.log_retention_days
}
