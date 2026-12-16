output "deploy_role_arn" {
  value = aws_iam_role.deploy.arn
}

output "preview_role_arn" {
  value = aws_iam_role.preview.arn
}
