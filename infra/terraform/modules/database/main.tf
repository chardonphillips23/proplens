# PostgreSQL 16 on RDS, with PostGIS enabled by the app's first Alembic migration.
#
# The master password is write-only: Terraform sends it to RDS (and to Secrets Manager, in the
# secrets module) but never stores it in the state file. To rotate it, bump password_version.

resource "aws_db_subnet_group" "this" {
  name       = var.name
  subnet_ids = var.subnet_ids
  tags       = { Name = var.name }
}

resource "aws_db_parameter_group" "this" {
  name   = "${var.name}-pg16"
  family = "postgres16"

  # Refuse unencrypted connections. The app connects with sslmode=require.
  parameter {
    name  = "rds.force_ssl"
    value = "1"
  }

  # Log any query slower than half a second, so slow map searches show up in CloudWatch.
  parameter {
    name  = "log_min_duration_statement"
    value = "500"
  }

  # checkov wants connections and disconnections logged.
  parameter {
    name  = "log_connections"
    value = "1"
  }

  parameter {
    name  = "log_disconnections"
    value = "1"
  }
}

resource "aws_db_instance" "this" {
  # checkov:skip=CKV_AWS_293:Deletion protection is on by default (var.deletion_protection) and only turned off for a planned teardown.
  # checkov:skip=CKV_AWS_157:Multi-AZ doubles the database cost; single-AZ is the documented trade-off for a portfolio stack.
  # checkov:skip=CKV_AWS_353:Performance Insights is off to stay within budget.
  # checkov:skip=CKV_AWS_118:Enhanced monitoring needs an extra role and costs extra; basic CloudWatch metrics are on.
  # checkov:skip=CKV2_AWS_30:Query logging is enabled through log_min_duration_statement instead of logging every statement.
  identifier     = var.name
  engine         = "postgres"
  engine_version = var.engine_version
  instance_class = var.instance_class

  allocated_storage     = 20
  max_allocated_storage = 50 # grows automatically if it fills up, up to this cap
  storage_type          = "gp3"
  storage_encrypted     = true

  db_name             = var.db_name
  username            = var.username
  password_wo         = var.password
  password_wo_version = var.password_version

  db_subnet_group_name   = aws_db_subnet_group.this.name
  vpc_security_group_ids = [var.security_group_id]
  parameter_group_name   = aws_db_parameter_group.this.name
  publicly_accessible    = false
  multi_az               = false

  iam_database_authentication_enabled = true
  auto_minor_version_upgrade          = true
  enabled_cloudwatch_logs_exports     = ["postgresql", "upgrade"]

  backup_retention_period   = var.backup_retention_days
  backup_window             = "07:00-08:00" # 1-2am in Austin
  maintenance_window        = "sun:08:00-sun:09:00"
  copy_tags_to_snapshot     = true
  deletion_protection       = var.deletion_protection
  skip_final_snapshot       = var.skip_final_snapshot
  final_snapshot_identifier = var.skip_final_snapshot ? null : "${var.name}-final"
  apply_immediately         = true
}
