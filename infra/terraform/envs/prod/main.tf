# PropLens production on AWS: the "lean ECS" design (about $0.07/hour while running).
# Built for demo-only use: infra/scripts/demo-up.sh creates it, demo-down.sh removes it.
# See docs/adr/0004-aws-hosting-design.md for the choices and their trade-offs.

data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

locals {
  name       = "proplens-prod"
  account_id = data.aws_caller_identity.current.account_id
}

# Secrets are generated fresh during each plan and apply, but only *written* when
# secrets_version changes, and they're never saved in state (ephemeral + write-only).
ephemeral "random_password" "db" {
  length           = 32
  override_special = "-_.~" # characters that need no escaping in a connection URL
}

ephemeral "random_password" "jwt" {
  length  = 64
  special = false
}

ephemeral "random_password" "demo" {
  length  = 24
  special = false
}

# Shared secret CloudFront sends to the load balancer. Stored in state (it has to be: CloudFront and
# the ALB rule both need it); it only proves "this request came through our CloudFront".
resource "random_password" "origin_verify" {
  length  = 40
  special = false
}

module "network" {
  source = "../../modules/network"
  name   = local.name
}

module "ecr" {
  source       = "../../modules/ecr"
  name         = "proplens-api"
  force_delete = var.allow_teardown
}

module "database" {
  source              = "../../modules/database"
  name                = local.name
  subnet_ids          = module.network.database_subnet_ids
  security_group_id   = module.network.db_security_group_id
  password            = ephemeral.random_password.db.result
  password_version    = var.secrets_version
  deletion_protection = !var.allow_teardown
  skip_final_snapshot = var.allow_teardown
}

module "monitoring" {
  source                 = "../../modules/monitoring"
  name                   = local.name
  account_id             = local.account_id
  db_identifier          = module.database.identifier
  reminder_every_minutes = var.reminder_every_minutes
}

module "app" {
  source = "../../modules/app"
  name   = local.name

  vpc_id                = module.network.vpc_id
  public_subnet_ids     = module.network.public_subnet_ids
  alb_security_group_id = module.network.alb_security_group_id
  api_security_group_id = module.network.api_security_group_id

  repository_url    = module.ecr.repository_url
  api_desired_count = var.api_desired_count

  db_host = module.database.address
  db_port = module.database.port
  db_name = module.database.db_name
  db_user = module.database.username

  secret_json = jsonencode({
    db_password   = ephemeral.random_password.db.result
    jwt_secret    = ephemeral.random_password.jwt.result
    demo_password = ephemeral.random_password.demo.result
  })
  secrets_version      = var.secrets_version
  origin_verify_secret = random_password.origin_verify.result

  demo_login_enabled = true
  email_backend      = var.email_backend
  email_from         = var.email_from
  alarm_topic_arn    = module.monitoring.topic_arn

  anthropic_key_parameter_name = var.anthropic_key_parameter_name
}

module "web" {
  source               = "../../modules/web"
  name                 = local.name
  account_id           = local.account_id
  alb_dns_name         = module.app.alb_dns_name
  origin_verify_secret = random_password.origin_verify.result
}

module "github_oidc" {
  source               = "../../modules/github_oidc"
  name                 = local.name
  github_repository    = var.github_repository
  create_oidc_provider = var.create_github_oidc_provider
  region               = data.aws_region.current.region
  account_id           = local.account_id

  ecr_repository_arn          = module.ecr.repository_arn
  ecs_cluster_name            = module.app.cluster_name
  ecs_cluster_arn             = module.app.cluster_arn
  ecs_service_arn             = module.app.api_service_arn
  task_definition_family_arns = module.app.task_definition_family_arns
  task_role_arns              = module.app.task_role_arns
  log_group_arn               = module.app.log_group_arn
  site_bucket_arn             = module.web.bucket_arn
  distribution_arn            = module.web.distribution_arn
}
