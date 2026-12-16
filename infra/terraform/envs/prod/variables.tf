variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "github_repository" {
  description = "owner/repo that may deploy"
  type        = string
  default     = "chardonphillips23/proplens"
}

variable "reminder_every_minutes" {
  description = "Email a still-running reminder this often while the stack exists"
  type        = number
  default     = 120
}

variable "api_desired_count" {
  description = "0 for the very first apply (no image pushed yet), then 1"
  type        = number
  default     = 1
}

variable "secrets_version" {
  description = "Increase by one to generate and write new database, JWT and demo passwords"
  type        = number
  default     = 1
}

variable "email_backend" {
  description = "console logs alert emails; ses sends them (SES sandbox: verified recipients only)"
  type        = string
  default     = "console"
}

variable "email_from" {
  description = "Sender address for alert emails. With email_backend = ses, AWS emails it a verification link."
  type        = string
  default     = "alerts@proplens.dev"
}

variable "create_github_oidc_provider" {
  description = "Set false if this AWS account already has the token.actions.githubusercontent.com provider"
  type        = bool
  default     = true
}

variable "allow_teardown" {
  description = "true lets terraform destroy remove the database (no final snapshot) and a non-empty image repository"
  type        = bool
  default     = false
}

variable "anthropic_key_parameter_name" {
  description = "SSM SecureString with the Anthropic API key (demo-up.sh sets it when the parameter exists). Empty: Deal Scout uses mock mode."
  type        = string
  default     = ""
}
