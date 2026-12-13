# Route 53 calls the website's health address every 30 seconds from the internet.
# The request goes CloudFront -> frontend -> backend, so it tests the whole chain.
resource "aws_route53_health_check" "app" {
  type              = "HTTPS"
  fqdn              = var.domain_name
  port              = 443
  resource_path     = "/api/health"
  request_interval  = 30
  failure_threshold = 3

  tags = {
    Name = "skinsight-health"
  }
}

# The topic the alarm publishes to; each subscriber gets the message
resource "aws_sns_topic" "alerts" {
  name = "skinsight-alerts"
}

# Email subscription (AWS sends a confirmation email that must be clicked once).
# Skipped when no address is given.
resource "aws_sns_topic_subscription" "email" {
  count     = var.alert_email == "" ? 0 : 1
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

# Goes to ALARM when the health check reports unhealthy (status 0).
# No data also counts as unhealthy, so a silent failure still alerts.
resource "aws_cloudwatch_metric_alarm" "unhealthy" {
  alarm_name          = "skinsight-unhealthy"
  alarm_description   = "The SkinSight health check at /api/health is failing"
  namespace           = "AWS/Route53"
  metric_name         = "HealthCheckStatus"
  dimensions          = { HealthCheckId = aws_route53_health_check.app.id }
  statistic           = "Minimum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "LessThanThreshold"
  treat_missing_data  = "breaching"

  alarm_actions = [aws_sns_topic.alerts.arn]
  ok_actions    = [aws_sns_topic.alerts.arn]
}

data "aws_region" "current" {}

# One page with the app's vital signs. Widgets are laid out on a 24-column grid.
# CloudFront and Route 53 metrics are always stored in us-east-1, which is also our region.
resource "aws_cloudwatch_dashboard" "app" {
  dashboard_name = "skinsight"

  dashboard_body = jsonencode({
    widgets = [
      {
        type = "alarm", x = 0, y = 0, width = 6, height = 4
        properties = {
          title  = "Alarm"
          alarms = [aws_cloudwatch_metric_alarm.unhealthy.arn]
        }
      },
      {
        type = "metric", x = 6, y = 0, width = 18, height = 4
        properties = {
          title   = "Health check (1 = healthy, 0 = failing)"
          region  = data.aws_region.current.region
          view    = "timeSeries"
          stat    = "Minimum"
          period  = 60
          metrics = [["AWS/Route53", "HealthCheckStatus", "HealthCheckId", aws_route53_health_check.app.id]]
          yAxis   = { left = { min = 0, max = 1 } }
        }
      },
      {
        type = "metric", x = 0, y = 4, width = 12, height = 6
        properties = {
          title   = "Website requests (CloudFront)"
          region  = data.aws_region.current.region
          view    = "timeSeries"
          stat    = "Sum"
          period  = 300
          metrics = [["AWS/CloudFront", "Requests", "DistributionId", var.cloudfront_distribution_id, "Region", "Global"]]
        }
      },
      {
        type = "metric", x = 12, y = 4, width = 12, height = 6
        properties = {
          title  = "Error rate % (CloudFront)"
          region = data.aws_region.current.region
          view   = "timeSeries"
          stat   = "Average"
          period = 300
          metrics = [
            ["AWS/CloudFront", "4xxErrorRate", "DistributionId", var.cloudfront_distribution_id, "Region", "Global", { label = "4xx (bad requests)" }],
            ["AWS/CloudFront", "5xxErrorRate", "DistributionId", var.cloudfront_distribution_id, "Region", "Global", { label = "5xx (server errors)" }]
          ]
        }
      },
      {
        type = "metric", x = 0, y = 10, width = 12, height = 6
        properties = {
          title  = "CPU % (servers)"
          region = data.aws_region.current.region
          view   = "timeSeries"
          stat   = "Average"
          period = 300
          metrics = [
            ["AWS/EC2", "CPUUtilization", "InstanceId", var.frontend_instance_id, { label = "Frontend" }],
            ["AWS/EC2", "CPUUtilization", "InstanceId", var.backend_instance_id, { label = "Backend" }]
          ]
        }
      },
      {
        type = "metric", x = 12, y = 10, width = 12, height = 6
        properties = {
          title  = "Server status checks failed (0 = fine)"
          region = data.aws_region.current.region
          view   = "timeSeries"
          stat   = "Maximum"
          period = 60
          metrics = [
            ["AWS/EC2", "StatusCheckFailed", "InstanceId", var.frontend_instance_id, { label = "Frontend" }],
            ["AWS/EC2", "StatusCheckFailed", "InstanceId", var.backend_instance_id, { label = "Backend" }]
          ]
        }
      }
    ]
  })
}
