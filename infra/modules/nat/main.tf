# The NAT gateway needs its own fixed public IP
resource "aws_eip" "this" {
  domain = "vpc"

  tags = {
    Name = "skinsight-nat-eip"
  }
}

# Sits in the public subnet and translates private traffic to its public IP
resource "aws_nat_gateway" "this" {
  allocation_id = aws_eip.this.id
  subnet_id     = var.public_subnet_id

  tags = {
    Name = "skinsight-nat"
  }
}

# Private subnet route table: all internet traffic goes through the NAT
resource "aws_route_table" "private" {
  vpc_id = var.vpc_id

  route {
    cidr_block     = "0.0.0.0/0"
    nat_gateway_id = aws_nat_gateway.this.id
  }

  tags = {
    Name = "skinsight-private-rt"
  }
}
