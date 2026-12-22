output "lake_bucket_name" {
  value = aws_s3_bucket.lake.bucket
}

output "lake_bucket_arn" {
  value = aws_s3_bucket.lake.arn
}

output "athena_results_bucket_name" {
  value = aws_s3_bucket.athena_results.bucket
}

output "athena_results_bucket_arn" {
  value = aws_s3_bucket.athena_results.arn
}

output "glue_database_name" {
  value = aws_glue_catalog_database.this.name
}

output "athena_workgroup_name" {
  value = aws_athena_workgroup.this.name
}
