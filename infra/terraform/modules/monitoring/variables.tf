variable "name" {
  type = string
}

variable "account_id" {
  type = string
}

variable "alerts_topic_name" {
  description = "SNS topic created by the bootstrap stack"
  type        = string
  default     = "proplens-alerts"
}

variable "db_identifier" {
  type = string
}

variable "reminder_every_minutes" {
  description = "How often to email while the stack exists"
  type        = number
  default     = 120
}
