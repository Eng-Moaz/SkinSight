output "alarm_name" {
  value = aws_cloudwatch_metric_alarm.unhealthy.alarm_name
}

output "dashboard_url" {
  value = "https://${data.aws_region.current.region}.console.aws.amazon.com/cloudwatch/home?region=${data.aws_region.current.region}#dashboards:name=${aws_cloudwatch_dashboard.app.dashboard_name}"
}
