terraform {
  # 1.11+ for write-only attributes, so passwords never reach the state file.
  required_version = ">= 1.11"

  required_providers {
    aws    = { source = "hashicorp/aws", version = "~> 6.20" }
    random = { source = "hashicorp/random", version = "~> 3.7" }
  }

  # The bucket comes from the bootstrap stack:
  #   terraform init -backend-config="bucket=proplens-tfstate-<account id>"
  backend "s3" {
    key          = "prod/terraform.tfstate"
    region       = "us-east-1"
    encrypt      = true
    use_lockfile = true
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      project     = "proplens"
      environment = "prod"
      managed_by  = "terraform"
      repository  = var.github_repository
    }
  }
}
