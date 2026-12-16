variable "name" {
  type = string
}

variable "vpc_id" {
  type = string
}

variable "public_subnet_ids" {
  type = list(string)
}

variable "alb_security_group_id" {
  type = string
}

variable "api_security_group_id" {
  type = string
}

variable "repository_url" {
  description = "ECR repository URL for the API image"
  type        = string
}

variable "image_tag" {
  description = "Image tag for the first task definition revision; later releases come from the deploy workflow"
  type        = string
  default     = "initial"
}

variable "api_port" {
  type    = number
  default = 8000
}

variable "api_cpu" {
  description = "Fargate CPU units (256 = 0.25 vCPU)"
  type        = number
  default     = 256
}

variable "api_memory" {
  description = "MiB of memory (512 is the minimum for 0.25 vCPU)"
  type        = number
  default     = 512
}

variable "api_desired_count" {
  description = "Running API tasks. Use 0 for the very first apply, before any image has been pushed."
  type        = number
  default     = 1
}

variable "bake_time_minutes" {
  description = "How long ECS keeps the old (blue) tasks after shifting traffic, ready for instant rollback"
  type        = number
  default     = 5
}

variable "db_host" {
  type = string
}

variable "db_port" {
  type    = number
  default = 5432
}

variable "db_name" {
  type = string
}

variable "db_user" {
  type = string
}

variable "secret_json" {
  description = "JSON with db_password, jwt_secret and demo_password. Write-only."
  type        = string
  sensitive   = true
  ephemeral   = true
}

variable "secrets_version" {
  description = "Increase by one to write new secret values"
  type        = number
  default     = 1
}

variable "secret_recovery_window_days" {
  description = "0 deletes the secret immediately on destroy, so the stack can be rebuilt with the same name"
  type        = number
  default     = 0
}

variable "origin_verify_secret" {
  description = "Header value CloudFront adds to API requests; the ALB rejects requests without it"
  type        = string
  sensitive   = true
}

variable "demo_login_enabled" {
  type    = bool
  default = true
}

variable "email_backend" {
  description = "console (alerts are only logged) or ses"
  type        = string
  default     = "console"
  validation {
    condition     = contains(["console", "ses"], var.email_backend)
    error_message = "email_backend must be console or ses."
  }
}

variable "email_from" {
  type = string
}

variable "alerts_enabled" {
  type    = bool
  default = true
}

variable "alerts_every_minutes" {
  type    = number
  default = 15
}

variable "log_retention_days" {
  type    = number
  default = 14
}

variable "alarm_topic_arn" {
  type = string
}

variable "anthropic_key_parameter_name" {
  description = "SSM SecureString holding the Anthropic API key for Deal Scout. Empty: the agent runs in free mock mode."
  type        = string
  default     = ""
}

variable "agent_model" {
  description = "Claude model for Deal Scout"
  type        = string
  default     = "claude-haiku-5-5"
}
