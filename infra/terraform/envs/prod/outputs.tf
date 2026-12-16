output "site_url" {
  description = "The live app"
  value       = module.web.site_url
}

output "api_docs_url" {
  value = "${module.web.site_url}/api/docs"
}

# Everything the GitHub workflows need, as repository variables (none of these are secrets).
# infra/scripts/set-github-variables.sh copies them into GitHub with the gh CLI.
output "github_variables" {
  value = {
    AWS_REGION                 = data.aws_region.current.region
    AWS_DEPLOY_ROLE_ARN        = module.github_oidc.deploy_role_arn
    AWS_PREVIEW_ROLE_ARN       = module.github_oidc.preview_role_arn
    ECR_REPOSITORY_URL         = module.ecr.repository_url
    ECS_CLUSTER                = module.app.cluster_name
    ECS_API_SERVICE            = module.app.api_service_name
    ECS_API_TASK_FAMILY        = module.app.api_task_family
    ECS_WORKER_TASK_FAMILY     = module.app.worker_task_family
    ECS_SUBNETS                = join(",", module.network.public_subnet_ids)
    ECS_SECURITY_GROUP         = module.network.api_security_group_id
    ECS_LOG_GROUP              = module.app.log_group_name
    SITE_BUCKET                = module.web.bucket_name
    CLOUDFRONT_DISTRIBUTION_ID = module.web.distribution_id
    SITE_URL                   = module.web.site_url
  }
}

output "github_repository" {
  value = var.github_repository
}

output "anthropic_key_parameter_name" {
  description = "Empty when Deal Scout runs in mock mode"
  value       = var.anthropic_key_parameter_name
}
