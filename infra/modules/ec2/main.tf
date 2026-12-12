resource "aws_instance" "this" {
  ami                    = var.ami
  instance_type          = var.instance_type
  subnet_id              = var.subnet_id
  vpc_security_group_ids = [var.security_group_id]
  key_name               = var.key_name

  tags = {
    Name = var.name
  }

  # a newer AMI being published must not make Terraform replace the server
  lifecycle {
    ignore_changes = [ami]
  }
}
