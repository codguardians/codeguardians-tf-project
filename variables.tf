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
    condition     = contains(["dev", "staging", "prod", "qa"], var.environment)
    error_message = "environment must be one of: dev, staging, prod."
  }
}

variable "environment_tag" {
  description = "Environment tag value to apply to resources"
  type        = string
  default     = "dev"
}