output "topic_arn" {
  value = data.aws_sns_topic.alerts.arn
}
