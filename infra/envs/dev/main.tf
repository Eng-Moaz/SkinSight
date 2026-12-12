terraform {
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
}

# Everything is created in us-east-1
provider "aws" {
  region = "us-east-1"
}

# Our AWS account id, used to make the S3 bucket name unique worldwide
data "aws_caller_identity" "current" {}

# Always use the latest Amazon Linux 2023 image (AWS publishes its id in SSM)
data "aws_ssm_parameter" "ami" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

# The network: VPC + internet gateway + public route table
module "vpc" {
  source = "../../modules/vpc"
}

# Public subnet: has a route to the internet gateway, holds the frontend and the NAT
module "public_subnet" {
  source         = "../../modules/subnet"
  name           = "skinsight-public"
  vpc_id         = module.vpc.id
  cidr           = "10.0.1.0/24"
  az             = "us-east-1a"
  route_table_id = module.vpc.public_route_table_id
}

# NAT gateway lets the private backend reach the internet (to pull its image), but nobody can reach it
module "nat" {
  source           = "../../modules/nat"
  vpc_id           = module.vpc.id
  public_subnet_id = module.public_subnet.id

  # the NAT needs the internet gateway to exist first
  depends_on = [module.vpc]
}

# Private subnet: its route table sends internet traffic through the NAT
module "private_subnet" {
  source         = "../../modules/subnet"
  name           = "skinsight-private"
  vpc_id         = module.vpc.id
  cidr           = "10.0.2.0/24"
  az             = "us-east-1a"
  route_table_id = module.nat.private_route_table_id
}

# Firewall rules for both servers
module "security" {
  source = "../../modules/security"
  vpc_id = module.vpc.id
}

# Frontend server (Nginx + React), in the public subnet
module "frontend" {
  source            = "../../modules/ec2"
  name              = "skinsight-frontend"
  ami               = data.aws_ssm_parameter.ami.value
  instance_type     = "t3.micro"
  subnet_id         = module.public_subnet.id
  security_group_id = module.security.frontend_sg_id
  key_name          = var.key_name
}

# Backend server (FastAPI + model), in the private subnet; needs more memory for the model
module "backend" {
  source            = "../../modules/ec2"
  name              = "skinsight-backend"
  ami               = data.aws_ssm_parameter.ami.value
  instance_type     = "t3.small"
  subnet_id         = module.private_subnet.id
  security_group_id = module.security.backend_sg_id
  key_name          = var.key_name
}

# Fixed public IP for the frontend, so its address does not change on restart
resource "aws_eip" "frontend" {
  domain   = "vpc"
  instance = module.frontend.id

  # an Elastic IP needs the internet gateway to exist first
  depends_on = [module.vpc]
}

# CloudFront gives users an https address and forwards their requests to the frontend
module "cloudfront" {
  source        = "../../modules/cloudfront"
  origin_domain = aws_eip.frontend.public_dns
}

# S3 bucket holding the sample photos zip for the website's Download samples button
module "samples" {
  source      = "../../modules/s3"
  bucket_name = "skinsight-samples-${data.aws_caller_identity.current.account_id}"
  samples_dir = "${path.root}/../../samples"
}
