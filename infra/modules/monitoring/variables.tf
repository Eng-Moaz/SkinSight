variable "domain_name" {
  description = "Address to check, without https://"
  type        = string
}

variable "alert_email" {
  description = "Email that receives the alerts. Empty means no email."
  type        = string
  default     = ""
}
