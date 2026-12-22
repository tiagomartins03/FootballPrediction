variable "project" {
  type        = string
  description = "Short project name used in resource names"
}

variable "env" {
  type        = string
  description = "Environment: dev, qa or prd"
  validation {
    condition     = contains(["dev", "qa", "prd"], var.env)
    error_message = "env must be dev, qa or prd."
  }
}

variable "account_id" {
  type        = string
  description = "AWS account id (keeps bucket names globally unique)"
}

variable "owner" {
  type        = string
  description = "Owning team, recorded in the catalog"
}

variable "noncurrent_version_days" {
  type        = number
  description = "Days to keep previous object versions"
  default     = 30
}

variable "athena_bytes_scanned_cutoff" {
  type        = number
  description = "Per-query scan limit in bytes (cost guardrail)"
  default     = 1073741824 # 1 GB
}

variable "tags" {
  type    = map(string)
  default = {}
}
