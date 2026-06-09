variable "aws_region" {
  description = "AWS region to deploy resources"
  type        = string
  default     = "us-east-1"
}

variable "project_name" {
  description = "Name of the project, used as a prefix for resource names"
  type        = string
  default     = "ai-healer-demo"
}

variable "environment" {
  description = "Deployment environment (dev, staging, prod)"
  type        = string
  default     = "dev"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be one of: dev, staging, prod."
  }
}

# NOTE: var.environment_tag is intentionally NOT declared here.
# This is the bug the AI self-healer must detect and fix.
# The fix: add this variable block.
#
# variable "environment_tag" {
#   description = "Tag value for the Environment tag on resources"
#   type        = string
#   default     = "dev"
# }

variable "environment_tag" {
  description = "Tag value for the Environment tag on resources"
  type        = string
  default     = "dev"
}