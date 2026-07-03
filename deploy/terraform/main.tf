# Phase 4 production infrastructure (Terraform stub)
# Extend with RDS, ElastiCache, S3, EKS modules

variable "environment" {
  default = "production"
}

variable "aws_region" {
  default = "us-east-1"
}

# TODO: Add modules for:
# - EKS cluster
# - RDS PostgreSQL 16
# - ElastiCache Redis
# - S3 bucket (rules snapshots + audit archival)
# - IAM roles for service accounts
