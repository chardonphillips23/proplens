variable "name" {
  type = string
}

variable "account_id" {
  description = "Keeps the bucket name globally unique"
  type        = string
}

variable "alb_dns_name" {
  type = string
}

variable "origin_verify_secret" {
  type      = string
  sensitive = true
}

variable "map_hosts" {
  description = "Hosts the map loads styles, tiles, fonts and sprites from (allowed by the Content-Security-Policy)"
  type        = list(string)
  default     = ["https://tiles.openfreemap.org"]
}
