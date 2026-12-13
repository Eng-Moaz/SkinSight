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
