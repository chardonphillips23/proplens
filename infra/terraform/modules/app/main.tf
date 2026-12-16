# The running app: ECS cluster, load balancer, API service (blue/green), scheduled alerts worker.

data "aws_region" "current" {}
data "aws_caller_identity" "current" {}

locals {
  region     = data.aws_region.current.region
  account_id = data.aws_caller_identity.current.account_id
  image      = "${var.repository_url}:${var.image_tag}"

  # Deal Scout uses Claude when an API key parameter is configured, otherwise its free mock mode.
  agents_use_claude = var.anthropic_key_parameter_name != ""
  anthropic_key_parameter_arn = (
    local.agents_use_claude
    ? "arn:aws:ssm:${local.region}:${local.account_id}:parameter/${trimprefix(var.anthropic_key_parameter_name, "/")}"
    : ""
  )

  # Settings shared by the API and the worker. Secrets come from Secrets Manager, never from here.
  common_environment = [
    { name = "API_PREFIX", value = "/api" },
    { name = "DB_HOST", value = var.db_host },
    { name = "DB_PORT", value = tostring(var.db_port) },
    { name = "DB_NAME", value = var.db_name },
    { name = "DB_USER", value = var.db_user },
    { name = "CORS_ORIGINS", value = "" }, # browser and API share one origin through CloudFront
    { name = "CLIENT_IP_HEADER", value = "cloudfront-viewer-address" },
    { name = "DEMO_LOGIN_ENABLED", value = tostring(var.demo_login_enabled) },
    { name = "EMAIL_BACKEND", value = var.email_backend },
    { name = "EMAIL_FROM", value = var.email_from },
    { name = "AWS_REGION", value = local.region },
    { name = "AGENT_PROVIDER", value = local.agents_use_claude ? "anthropic" : "mock" },
    { name = "AGENT_MODEL", value = var.agent_model },
  ]

  common_secrets = concat([
    { name = "DB_PASSWORD", valueFrom = "${aws_secretsmanager_secret.app.arn}:db_password::" },
    { name = "JWT_SECRET", valueFrom = "${aws_secretsmanager_secret.app.arn}:jwt_secret::" },
    { name = "DEMO_PASSWORD", valueFrom = "${aws_secretsmanager_secret.app.arn}:demo_password::" },
    ], local.agents_use_claude ? [
    # Read from SSM Parameter Store at task start; never in Terraform state or the task definition.
    { name = "ANTHROPIC_API_KEY", valueFrom = local.anthropic_key_parameter_arn },
  ] : [])
}

resource "aws_cloudwatch_log_group" "app" {
  # checkov:skip=CKV_AWS_158:Logs are encrypted with the CloudWatch-managed key; a customer KMS key costs extra.
  # checkov:skip=CKV_AWS_338:Two weeks of logs is enough for a portfolio app and keeps storage near zero.
  name              = "/ecs/${var.name}"
  retention_in_days = var.log_retention_days
}

resource "aws_ecs_cluster" "this" {
  # checkov:skip=CKV_AWS_65:Container Insights is billed per metric; basic ECS and ALB metrics are enough here.
  name = var.name
  setting {
    name  = "containerInsights"
    value = "disabled"
  }
}

resource "aws_ecs_cluster_capacity_providers" "this" {
  cluster_name       = aws_ecs_cluster.this.name
  capacity_providers = ["FARGATE"]
  default_capacity_provider_strategy {
    capacity_provider = "FARGATE"
    weight            = 1
  }
}

# ---------------------------------------------------------------------------------------------
# Load balancer. Only CloudFront can reach it (security group), and only requests carrying the
# secret X-Origin-Verify header that CloudFront adds are forwarded; anything else gets a 403.
# ---------------------------------------------------------------------------------------------

resource "aws_lb" "this" {
  # checkov:skip=CKV_AWS_91:ALB access logs need a log bucket; CloudFront and app logs cover request tracing here.
  # checkov:skip=CKV2_AWS_28:WAF costs $5+/month; CloudFront plus the origin header check guard the ALB instead.
  # checkov:skip=CKV2_AWS_20:HTTP only between CloudFront and the ALB because there is no custom domain for a certificate yet. See ADR 0004.
  # checkov:skip=CKV_AWS_150:Deletion protection is off so the stack can be torn down between interviews.
  name                       = var.name
  load_balancer_type         = "application"
  internal                   = false
  security_groups            = [var.alb_security_group_id]
  subnets                    = var.public_subnet_ids
  drop_invalid_header_fields = true
  idle_timeout               = 30
}

resource "aws_lb_target_group" "api" {
  # checkov:skip=CKV_AWS_378:TLS ends at CloudFront; ALB-to-task traffic stays inside the VPC on the task's private IP.
  for_each = toset(["blue", "green"])

  name                 = "${var.name}-api-${each.key}"
  port                 = var.api_port
  protocol             = "HTTP"
  target_type          = "ip"
  vpc_id               = var.vpc_id
  deregistration_delay = 15

  health_check {
    path                = "/api/health"
    matcher             = "200"
    interval            = 15
    timeout             = 5
    healthy_threshold   = 2
    unhealthy_threshold = 3
  }
}

resource "aws_lb_listener" "http" {
  # checkov:skip=CKV_AWS_2:See CKV2_AWS_20 above; viewers always use HTTPS to CloudFront.
  # checkov:skip=CKV_AWS_103:TLS policy applies to HTTPS listeners only.
  load_balancer_arn = aws_lb.this.arn
  port              = 80
  protocol          = "HTTP"

  default_action {
    type = "fixed-response"
    fixed_response {
      content_type = "text/plain"
      message_body = "Forbidden"
      status_code  = "403"
    }
  }
}

# The production rule. ECS moves the weights between blue and green during each deployment.
resource "aws_lb_listener_rule" "api" {
  listener_arn = aws_lb_listener.http.arn
  priority     = 10

  condition {
    http_header {
      http_header_name = "X-Origin-Verify"
      values           = [var.origin_verify_secret]
    }
  }

  action {
    type = "forward"
    forward {
      target_group {
        arn    = aws_lb_target_group.api["blue"].arn
        weight = 100
      }
      target_group {
        arn    = aws_lb_target_group.api["green"].arn
        weight = 0
      }
    }
  }

  lifecycle {
    ignore_changes = [action] # ECS owns the weights after the first deployment
  }
}

# ---------------------------------------------------------------------------------------------
# Task definitions. Terraform creates the first revision; the deploy workflow registers a new
# revision with the new image on every release (and picks up any setting changed here).
# ---------------------------------------------------------------------------------------------

resource "aws_ecs_task_definition" "api" {
  family                   = "${var.name}-api"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.api_cpu
  memory                   = var.api_memory
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.api_task.arn

  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "ARM64" # Graviton: about 20% cheaper than x86 on Fargate
  }

  container_definitions = jsonencode([{
    name                   = "api"
    image                  = local.image
    essential              = true
    readonlyRootFilesystem = true
    user                   = "10001"
    portMappings           = [{ containerPort = var.api_port, protocol = "tcp" }]
    # Trust X-Forwarded-Proto from the load balancer so FastAPI builds correct URLs.
    command = [
      "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", tostring(var.api_port),
      "--proxy-headers", "--forwarded-allow-ips", "*",
    ]
    environment = local.common_environment
    secrets     = local.common_secrets
    healthCheck = {
      command     = ["CMD", "python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:${var.api_port}/api/health', timeout=3).status == 200 else 1)"]
      interval    = 30
      timeout     = 5
      retries     = 3
      startPeriod = 20
    }
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        awslogs-group         = aws_cloudwatch_log_group.app.name
        awslogs-region        = local.region
        awslogs-stream-prefix = "api"
      }
    }
  }])
}

resource "aws_ecs_task_definition" "worker" {
  family                   = "${var.name}-worker"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 256
  memory                   = 512
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.worker_task.arn

  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "ARM64"
  }

  container_definitions = jsonencode([{
    name                   = "worker"
    image                  = local.image
    essential              = true
    readonlyRootFilesystem = true
    user                   = "10001"
    command                = ["python", "-m", "app.jobs.worker"] # alerts + Deal Scout, one pass, then exit
    environment            = local.common_environment
    secrets                = local.common_secrets
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        awslogs-group         = aws_cloudwatch_log_group.app.name
        awslogs-region        = local.region
        awslogs-stream-prefix = "worker"
      }
    }
  }])
}

# ---------------------------------------------------------------------------------------------
# API service with ECS-native blue/green: the new revision starts in the green target group, ECS
# shifts all traffic to it, watches the 5xx alarm for the bake time, then retires blue. If the alarm
# fires or the tasks fail health checks, ECS shifts traffic straight back to blue.
# ---------------------------------------------------------------------------------------------

resource "aws_ecs_service" "api" {
  # checkov:skip=CKV_AWS_333:No NAT gateway in the lean design, so tasks need a public IP to pull images; the security group only admits the load balancer.
  name                              = "${var.name}-api"
  cluster                           = aws_ecs_cluster.this.id
  task_definition                   = aws_ecs_task_definition.api.arn
  desired_count                     = var.api_desired_count
  launch_type                       = "FARGATE"
  platform_version                  = "LATEST"
  health_check_grace_period_seconds = 30
  enable_execute_command            = false
  propagate_tags                    = "SERVICE"

  network_configuration {
    subnets          = var.public_subnet_ids
    security_groups  = [var.api_security_group_id]
    assign_public_ip = true # no NAT gateway; the security group still only admits the ALB
  }

  load_balancer {
    target_group_arn = aws_lb_target_group.api["blue"].arn
    container_name   = "api"
    container_port   = var.api_port

    advanced_configuration {
      alternate_target_group_arn = aws_lb_target_group.api["green"].arn
      production_listener_rule   = aws_lb_listener_rule.api.arn
      role_arn                   = aws_iam_role.ecs_infrastructure.arn
    }
  }

  deployment_configuration {
    strategy             = "BLUE_GREEN"
    bake_time_in_minutes = var.bake_time_minutes
  }

  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }

  alarms {
    alarm_names = [aws_cloudwatch_metric_alarm.api_5xx.alarm_name]
    enable      = true
    rollback    = true
  }

  lifecycle {
    # The deploy workflow rolls out new task definition revisions; Terraform shouldn't roll them back.
    ignore_changes = [task_definition, load_balancer]
  }

  depends_on = [aws_lb_listener_rule.api, aws_iam_role_policy_attachment.ecs_infrastructure]
}

# ---------------------------------------------------------------------------------------------
# Background worker (saved-search alerts + Deal Scout AI agent): a short task every few minutes instead of an always-on container (~80% cheaper).
# The schedule points at the task family without a revision, so RunTask always uses the newest one.
# ---------------------------------------------------------------------------------------------

resource "aws_scheduler_schedule" "alerts" {
  # checkov:skip=CKV_AWS_297:The schedule holds no sensitive data; the AWS-owned key is sufficient.
  name                         = "${var.name}-alerts"
  schedule_expression          = "rate(${var.alerts_every_minutes} minutes)"
  schedule_expression_timezone = "UTC"
  state                        = var.alerts_enabled ? "ENABLED" : "DISABLED"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = aws_ecs_cluster.this.arn
    role_arn = aws_iam_role.scheduler.arn

    ecs_parameters {
      task_definition_arn = aws_ecs_task_definition.worker.arn_without_revision
      launch_type         = "FARGATE"
      task_count          = 1

      network_configuration {
        subnets          = var.public_subnet_ids
        security_groups  = [var.api_security_group_id]
        assign_public_ip = true
      }
    }

    retry_policy {
      maximum_retry_attempts = 0 # the next run is only minutes away
    }
  }
}

# Sender address for alert email. SES emails a verification link that must be clicked once.
resource "aws_sesv2_email_identity" "sender" {
  count          = var.email_backend == "ses" ? 1 : 0
  email_identity = var.email_from
}

# ---------------------------------------------------------------------------------------------
# Alarms (notifications go to the SNS topic from the monitoring module)
# ---------------------------------------------------------------------------------------------

resource "aws_cloudwatch_metric_alarm" "api_5xx" {
  alarm_name          = "${var.name}-api-5xx"
  alarm_description   = "API returned 5 or more server errors in a minute. Also rolls back blue/green deployments."
  namespace           = "AWS/ApplicationELB"
  metric_name         = "HTTPCode_Target_5XX_Count"
  dimensions          = { LoadBalancer = aws_lb.this.arn_suffix }
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 5
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [var.alarm_topic_arn]
  ok_actions          = [var.alarm_topic_arn]
}

resource "aws_cloudwatch_metric_alarm" "api_no_healthy_targets" {
  for_each = aws_lb_target_group.api

  alarm_name          = "${var.name}-api-${each.key}-unhealthy"
  alarm_description   = "The ${each.key} target group is serving traffic but has unhealthy API tasks."
  namespace           = "AWS/ApplicationELB"
  metric_name         = "UnHealthyHostCount"
  dimensions          = { LoadBalancer = aws_lb.this.arn_suffix, TargetGroup = each.value.arn_suffix }
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 3
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [var.alarm_topic_arn]
}
