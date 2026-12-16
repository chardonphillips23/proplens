variable "name" {
  type = string
}

variable "github_repository" {
  description = "owner/repo allowed to assume the roles"
  type        = string
}

variable "create_oidc_provider" {
  description = "An AWS account can hold only one GitHub OIDC provider. Set false if it already exists."
  type        = bool
  default     = true
}

variable "region" {
  type = string
}

variable "account_id" {
  type = string
}

variable "ecr_repository_arn" {
  type = string
}

variable "ecs_cluster_name" {
  type = string
}

variable "ecs_cluster_arn" {
  type = string
}

variable "ecs_service_arn" {
  type = string
}

variable "task_definition_family_arns" {
  type = list(string)
}

variable "task_role_arns" {
  type = list(string)
}

variable "log_group_arn" {
  type = string
}

variable "site_bucket_arn" {
  type = string
}

variable "distribution_arn" {
  type = string
}
