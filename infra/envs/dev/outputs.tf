# The address to open in the browser
output "app_url" {
  value = "https://${module.cloudfront.domain_name}"
}

# The workflow uses this to open SSH for the GitHub runner temporarily
output "frontend_sg_id" {
  value = module.security.frontend_sg_id
}

# The list of servers Ansible should configure, written as a ready-made inventory file.
# The backend has no public IP, so Ansible reaches it by jumping through the frontend (ProxyCommand).
output "ansible_inventory" {
  value = <<-INVENTORY
    [frontend]
    frontend-server ansible_host=${aws_eip.frontend.public_ip}

    [backend]
    backend-server ansible_host=${module.backend.private_ip}

    [backend:vars]
    ansible_ssh_common_args='-o ProxyCommand="ssh -o StrictHostKeyChecking=no -W %h:%p ec2-user@${aws_eip.frontend.public_ip}"'

    [all:vars]
    ansible_user=ec2-user
    backend_private_ip=${module.backend.private_ip}
  INVENTORY
}

# CloudWatch dashboard with health, traffic, errors and CPU
output "dashboard_url" {
  value = module.monitoring.dashboard_url
}
