# Cost guardrail: monthly budget per environment, filtered by the `env` cost-allocation tag.
# Activate the `env` tag under Billing > Cost allocation tags for the filter to work.

resource "aws_budgets_budget" "this" {
  name         = "${var.project}-${var.env}-monthly"
  budget_type  = "COST"
  limit_amount = var.monthly_limit_usd
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  cost_filter {
    name   = "TagKeyValue"
    values = [format("user:env$%s", var.env)]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = var.alert_emails
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = var.alert_emails
  }
}

variable "project" {
  type = string
}

variable "env" {
  type = string
}

variable "monthly_limit_usd" {
  type = string
}

variable "alert_emails" {
  type = list(string)
}
