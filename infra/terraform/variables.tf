variable "project_name" {
  description = "Prefix for all starter-module resource names."
  type        = string
  default     = "internal-systems-agent"
}

variable "aws_region" {
  description = "Region the starter module would deploy into."
  type        = string
  default     = "us-east-1"
}

variable "reindex_schedule" {
  description = "EventBridge schedule expression for the nightly corpus re-index."
  type        = string
  default     = "cron(0 6 * * ? *)"
}
