variable "name" {
  type = string
}

variable "account_id" {
  type = string
}

variable "alert_email" {
  description = "Receives budget warnings and alarms"
  type        = string
}

variable "monthly_budget_usd" {
  type = number
}

variable "db_identifier" {
  type = string
}
