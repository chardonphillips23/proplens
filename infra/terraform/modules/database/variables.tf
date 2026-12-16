variable "name" {
  type = string
}

variable "subnet_ids" {
  description = "Database subnets (no internet route)"
  type        = list(string)
}

variable "security_group_id" {
  type = string
}

variable "engine_version" {
  description = "Major version only; RDS picks the newest minor version and keeps it patched"
  type        = string
  default     = "16"
}

variable "instance_class" {
  description = "db.t4g.micro is the cheapest current-generation class (Graviton, 2 vCPU burst, 1 GiB)"
  type        = string
  default     = "db.t4g.micro"
}

variable "db_name" {
  type    = string
  default = "proplens"
}

variable "username" {
  type    = string
  default = "proplens"
}

variable "password" {
  description = "Master password. Write-only: never stored in Terraform state."
  type        = string
  sensitive   = true
  ephemeral   = true
}

variable "password_version" {
  description = "Increase by one to push a new password to RDS"
  type        = number
  default     = 1
}

variable "backup_retention_days" {
  type    = number
  default = 7
}

variable "deletion_protection" {
  description = "Turn off only when you intend to tear the stack down"
  type        = bool
  default     = true
}

variable "skip_final_snapshot" {
  type    = bool
  default = false
}
