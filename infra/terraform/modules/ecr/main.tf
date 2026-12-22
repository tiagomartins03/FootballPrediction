# Container registry for the pipeline image (built by CI from docker/airflow/Dockerfile)

resource "aws_ecr_repository" "this" {
  name                 = "${var.project}-${var.env}-pipeline"
  image_tag_mutability = "IMMUTABLE"
  force_delete         = var.env != "prd"

  image_scanning_configuration {
    scan_on_push = true
  }

  encryption_configuration {
    encryption_type = "AES256"
  }

  tags = var.tags
}

resource "aws_ecr_lifecycle_policy" "this" {
  repository = aws_ecr_repository.this.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep the last ${var.images_to_keep} images"
      selection = {
        tagStatus   = "any"
        countType   = "imageCountMoreThan"
        countNumber = var.images_to_keep
      }
      action = { type = "expire" }
    }]
  })
}

variable "project" {
  type = string
}

variable "env" {
  type = string
}

variable "images_to_keep" {
  type    = number
  default = 10
}

variable "tags" {
  type    = map(string)
  default = {}
}

output "repository_url" {
  value = aws_ecr_repository.this.repository_url
}

output "repository_arn" {
  value = aws_ecr_repository.this.arn
}
