# Data lake: S3 bucket (bronze/silver/gold prefixes), Athena results bucket and Glue catalog database.

locals {
  lake_bucket   = "${var.project}-${var.env}-lake-${var.account_id}"
  athena_bucket = "${var.project}-${var.env}-athena-results-${var.account_id}"
}

resource "aws_s3_bucket" "lake" {
  bucket        = local.lake_bucket
  force_destroy = var.env != "prd" # never auto-delete production data
  tags          = merge(var.tags, { data_classification = "public-sports-data" })
}

resource "aws_s3_bucket_versioning" "lake" {
  bucket = aws_s3_bucket.lake.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "lake" {
  bucket = aws_s3_bucket.lake.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "lake" {
  bucket                  = aws_s3_bucket.lake.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "lake" {
  bucket = aws_s3_bucket.lake.id

  rule {
    id     = "expire-old-versions"
    status = "Enabled"
    filter {}
    noncurrent_version_expiration {
      noncurrent_days = var.noncurrent_version_days
    }
  }

  rule {
    id     = "bronze-to-infrequent-access"
    status = "Enabled"
    filter {
      prefix = "bronze/"
    }
    transition {
      days          = 30
      storage_class = "STANDARD_IA"
    }
  }
}

# Athena query results (temporary, expire quickly)
resource "aws_s3_bucket" "athena_results" {
  bucket        = local.athena_bucket
  force_destroy = true
  tags          = var.tags
}

resource "aws_s3_bucket_public_access_block" "athena_results" {
  bucket                  = aws_s3_bucket.athena_results.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "athena_results" {
  bucket = aws_s3_bucket.athena_results.id
  rule {
    id     = "expire-results"
    status = "Enabled"
    filter {}
    expiration {
      days = 7
    }
  }
}

# Glue Data Catalog database: one per environment (governance: discoverable, owned, tagged)
resource "aws_glue_catalog_database" "this" {
  name        = "${var.project}_${var.env}"
  description = "Premier League prediction lakehouse (${var.env})"
  parameters = {
    owner               = var.owner
    data_classification = "public-sports-data"
    contains_pii        = "false"
  }
}

resource "aws_athena_workgroup" "this" {
  name          = "${var.project}-${var.env}"
  force_destroy = true

  configuration {
    enforce_workgroup_configuration = true
    bytes_scanned_cutoff_per_query  = var.athena_bytes_scanned_cutoff

    result_configuration {
      output_location = "s3://${aws_s3_bucket.athena_results.bucket}/results/"
      encryption_configuration {
        encryption_option = "SSE_S3"
      }
    }
  }

  tags = var.tags
}
