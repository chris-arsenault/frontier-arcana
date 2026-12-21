terraform {
  required_version = ">= 1.12"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.0"
    }
  }
  backend "s3" {
    region       = "us-east-1"
    key          = "projects/frontier-arcana.tfstate"
    encrypt      = true
    use_lockfile = true
  }
}

provider "aws" {
  region = local.region
  default_tags {
    tags = {
      Project   = local.prefix
      ManagedBy = "Terraform"
    }
  }
}

locals {
  prefix   = "frontier-arcana"
  region   = "us-east-1"
  hostname = "frontierarcana.com"
}

data "aws_caller_identity" "current" {}
