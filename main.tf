# main.tf — Demo: AI Self-Healing Terraform Pipeline
# This file intentionally contains a bug that will cause `terraform plan` to fail.
# The self-healer will detect it, fix it, and raise a PR automatically.

terraform {
  required_version = ">= 1.7.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

# ──────────────────────────────────────────────────────────────
# S3 Bucket — intentional bug: referencing a variable that does
# not exist yet (var.environment_tag is not declared in variables.tf).
# This will cause: Error: Reference to undeclared input variable
# ──────────────────────────────────────────────────────────────
resource "aws_s3_bucket" "demo_bucket" {
  bucket = "${var.project_name}-${var.environment}-demo-bucket"

  tags = {
    Name        = "${var.project_name}-demo"
    Environment = var.environment_tag   # <-- BUG: var.environment_tag is not declared
    ManagedBy   = "Terraform"
    Project     = var.project_name
  }
}

resource "aws_s3_bucket_versioning" "demo_bucket" {
  bucket = aws_s3_bucket.demo_bucket.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "demo_bucket" {
  bucket = aws_s3_bucket.demo_bucket.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}
