output "lake_bucket" {
  value = module.data_lake.lake_bucket_name
}

output "glue_database" {
  value = module.data_lake.glue_database_name
}

output "athena_workgroup" {
  value = module.data_lake.athena_workgroup_name
}

output "ecr_repository_url" {
  value = module.ecr.repository_url
}

output "ci_role_arn" {
  description = "Set as the AWS_ROLE_ARN secret of the matching GitHub environment"
  value       = module.iam.ci_role_arn
}

output "pipeline_role_arn" {
  value = module.iam.pipeline_role_arn
}
