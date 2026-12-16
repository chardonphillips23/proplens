variable "name" {
  description = "Prefix for resource names, e.g. proplens-prod"
  type        = string
}

variable "cidr_block" {
  description = "VPC address range"
  type        = string
  default     = "10.40.0.0/16"
}

variable "api_port" {
  description = "Port the API container listens on"
  type        = number
  default     = 8000
}
