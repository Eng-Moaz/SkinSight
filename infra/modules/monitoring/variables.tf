variable "domain_name" {
  description = "Address to check, without https://"
  type        = string
}

variable "alert_email" {
  description = "Email that receives the alerts. Empty means no email."
  type        = string
  default     = ""
}

variable "cloudfront_distribution_id" {
  type = string
}

variable "frontend_instance_id" {
  type = string
}

variable "backend_instance_id" {
  type = string
}
