variable "key_name" {
  description = "Name of an existing EC2 key pair in us-east-1."
  type        = string
  default     = "depi-tasks"
}

variable "alert_email" {
  description = "Email that receives health alerts. Empty means no email."
  type        = string
  default     = ""
}
