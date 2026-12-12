resource "aws_vpc" "this" {
  cidr_block = var.cidr
  # gives instances DNS names, needed for the Elastic IP's public DNS used by CloudFront
  enable_dns_hostnames = true

  tags = {
    Name = "skinsight-vpc"
  }
}

# The door between the VPC and the internet
resource "aws_internet_gateway" "this" {
  vpc_id = aws_vpc.this.id

  tags = {
    Name = "skinsight-igw"
  }
}

# Public route table: internet traffic goes out through the internet gateway
resource "aws_route_table" "public" {
  vpc_id = aws_vpc.this.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.this.id
  }

  tags = {
    Name = "skinsight-public-rt"
  }
}
