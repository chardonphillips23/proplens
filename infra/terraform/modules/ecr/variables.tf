variable "name" {
  type = string
}

variable "keep_images" {
  type    = number
  default = 15
}

variable "force_delete" {
  description = "Allow terraform destroy to delete the repository even if it still holds images"
  type        = bool
  default     = false
}
