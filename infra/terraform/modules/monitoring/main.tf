# Alarms for the running app, plus a "still running" reminder.
# The email topic and the monthly budget live in the bootstrap stack, so they survive teardowns
# and the email subscription only has to be confirmed once.

data "aws_sns_topic" "alerts" {
  name = var.alerts_topic_name
}

resource "aws_cloudwatch_metric_alarm" "db_cpu" {
  alarm_name          = "${var.name}-db-cpu-high"
  alarm_description   = "Database CPU above 80% for 15 minutes. db.t4g.micro is burstable; sustained load drains its CPU credits."
  namespace           = "AWS/RDS"
  metric_name         = "CPUUtilization"
  dimensions          = { DBInstanceIdentifier = var.db_identifier }
  statistic           = "Average"
  period              = 300
  evaluation_periods  = 3
  threshold           = 80
  comparison_operator = "GreaterThanThreshold"
  alarm_actions       = [data.aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "db_storage" {
  alarm_name          = "${var.name}-db-storage-low"
  alarm_description   = "Less than 2 GB free on the database."
  namespace           = "AWS/RDS"
  metric_name         = "FreeStorageSpace"
  dimensions          = { DBInstanceIdentifier = var.db_identifier }
  statistic           = "Minimum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 2 * 1024 * 1024 * 1024
  comparison_operator = "LessThanThreshold"
  alarm_actions       = [data.aws_sns_topic.alerts.arn]
}

# ---------------------------------------------------------------------------------------------
# Still-running reminder. This schedule only exists while the stack does, so any email it sends
# means "PropLens is up and costing money". The first one arrives reminder_every_minutes after
# the stack is created; demo-down.sh deletes the schedule along with everything else.
# ---------------------------------------------------------------------------------------------

data "aws_iam_policy_document" "scheduler_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["scheduler.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [var.account_id]
    }
  }
}

resource "aws_iam_role" "reminder" {
  name               = "${var.name}-still-running-reminder"
  assume_role_policy = data.aws_iam_policy_document.scheduler_assume.json
}

data "aws_iam_policy_document" "reminder_publish" {
  statement {
    actions   = ["sns:Publish"]
    resources = [data.aws_sns_topic.alerts.arn]
  }
}

resource "aws_iam_role_policy" "reminder_publish" {
  name   = "publish-reminder"
  role   = aws_iam_role.reminder.id
  policy = data.aws_iam_policy_document.reminder_publish.json
}

resource "aws_scheduler_schedule" "still_running" {
  # checkov:skip=CKV_AWS_297:The schedule holds no sensitive data; the AWS-owned key is sufficient.
  name                = "${var.name}-still-running"
  schedule_expression = "rate(${var.reminder_every_minutes} minutes)"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = data.aws_sns_topic.alerts.arn
    role_arn = aws_iam_role.reminder.arn
    input    = "PropLens is still running on AWS and costs about $0.07 per hour. If your demo is over, run: infra/scripts/demo-down.sh"

    retry_policy {
      maximum_retry_attempts = 2
    }
  }
}
