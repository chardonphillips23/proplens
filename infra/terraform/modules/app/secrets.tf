# One Secrets Manager secret holds the app's three secrets as JSON keys. ECS reads each key into an
# environment variable when a task starts. The value is write-only, so it never lands in state.

resource "aws_secretsmanager_secret" "app" {
  # checkov:skip=CKV2_AWS_57:Rotation would need a Lambda and a coordinated RDS password change; rotate by bumping secrets_version.
  # checkov:skip=CKV_AWS_149:Encrypted with the AWS-managed key; a customer KMS key costs $1/month.
  name                    = "${var.name}/app"
  description             = "PropLens runtime secrets: db_password, jwt_secret, demo_password"
  recovery_window_in_days = var.secret_recovery_window_days
}

resource "aws_secretsmanager_secret_version" "app" {
  secret_id                = aws_secretsmanager_secret.app.id
  secret_string_wo         = var.secret_json
  secret_string_wo_version = var.secrets_version
}
