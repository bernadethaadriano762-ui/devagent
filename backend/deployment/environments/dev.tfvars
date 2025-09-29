# DevAgent Development Environment Configuration
# Terraform variables for dev environment

# General
environment = "dev"
aws_region = "us-east-1"

# VPC
vpc_cidr = "10.0.0.0/16"
availability_zones = ["us-east-1a", "us-east-1b"]
private_subnets = ["10.0.1.0/24", "10.0.2.0/24"]
public_subnets = ["10.0.101.0/24", "10.0.102.0/24"]
database_subnets = ["10.0.201.0/24", "10.0.202.0/24"]

# EKS
cluster_version = "1.28"
node_groups = {
  general = {
    instance_types = ["t3.medium"]
    min_size       = 1
    max_size       = 3
    desired_size   = 2
    disk_size      = 50
  }
}

# Database
database_instance_class = "db.t3.micro"
database_allocated_storage = 20

# Redis
redis_node_type = "cache.t3.micro"
redis_num_cache_nodes = 1

# S3
s3_bucket_name = "devagent-dev-storage"

# Domain
domain_name = "dev.devagent.io"
enable_external_dns = true

# Monitoring
log_retention_days = 7

# Feature flags
enable_monitoring = true
enable_backup = false
enable_external_dns = true