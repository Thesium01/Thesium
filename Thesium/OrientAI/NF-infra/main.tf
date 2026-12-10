terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    local = {
      source  = "hashicorp/local"
      version = "~> 2.4"
    }
  }
}

module "keys" {
  source = "./modules/keys"
}

module "vpc" {
  source                 = "./modules/vpc"
  aws_region             = var.aws_region
  vpc_cidr_block         = var.vpc_cidr_block
  public_subnet_cidr     = var.public_subnet_cidr
  private_subnet_cidr    = var.private_subnet_cidr
  private_subnet_cidr_db = var.private_subnet_cidr_db
}

module "frontend" {
  source                = "./modules/bastion"
  ami                   = var.ami
  bastion_instance_type = var.bastion_instance_type
  pbkey_name            = var.pbkey_name
  security_groups       = [module.vpc.web_security_group_id]
  public_subnet_id      = module.vpc.public_subnet_ids[0]
  iam_instance_profile  = var.iam_instance_profile
}

module "api_instance" {
  source                = "./modules/private_instance"
  ami                   = var.ami
  private_instance_type = var.private_instance_type
  pvkey_name            = var.pvkey_name
  security_groups       = [module.vpc.api_security_group_id]
  private_subnet_id     = module.vpc.private_subnet_id
  iam_instance_profile  = var.iam_instance_profile
  volume_size           = var.api_volume_size
}

module "db_instance" {
  source               = "./modules/db_instance"
  ami                  = var.ami
  db_instance_type     = var.db_instance_type
  pvkey_name           = var.pvkey_name
  security_groups      = [module.vpc.db_security_group_id]
  db_subnet_id         = module.vpc.db_subnet_id
  iam_instance_profile = var.iam_instance_profile
}

module "lb" {
  source               = "./modules/lb"
  vpc_id               = module.vpc.vpc_id
  security_groups      = [module.vpc.alb_security_group_id]
  subnets              = module.vpc.public_subnet_ids
  frontend_instance_id = module.frontend.instance_id
  environment          = var.environment
}

resource "local_file" "inventory_ini" {
  filename = "${path.module}/inventory.ini"
  content  = <<-EOT
[frontend]
${module.frontend.public_ip} ansible_user=ubuntu ansible_ssh_private_key_file=~/.ssh/${var.pbkey_name} backend_ip=${module.api_instance.private_ip}

[backend]
${module.api_instance.private_ip} ansible_user=ubuntu ansible_ssh_private_key_file=~/.ssh/${var.pvkey_name} ansible_ssh_common_args='-o ProxyCommand="ssh -i ~/.ssh/${var.pbkey_name} -W %h:%p ubuntu@${module.frontend.public_ip}"'

[database]
${module.db_instance.private_ip} ansible_user=ubuntu ansible_ssh_private_key_file=~/.ssh/${var.pvkey_name} ansible_ssh_common_args='-o ProxyCommand="ssh -i ~/.ssh/${var.pbkey_name} -W %h:%p ubuntu@${module.frontend.public_ip}"'

[all:vars]
ansible_python_interpreter=/usr/bin/python3
thesium_db_host=${module.db_instance.private_ip}
thesium_api_host=${module.api_instance.private_ip}
thesium_public_ip=${module.frontend.public_ip}
thesium_alb_dns=${module.lb.alb_dns_name}
EOT
}

output "frontend_public_ip" {
  value = module.frontend.public_ip
}

output "api_private_ip" {
  value = module.api_instance.private_ip
}

output "db_private_ip" {
  value = module.db_instance.private_ip
}

output "alb_dns_name" {
  value = module.lb.alb_dns_name
}

output "vpc_id" {
  value = module.vpc.vpc_id
}

output "app_url" {
  value = "http://${module.lb.alb_dns_name}"
}

output "ollama_tunnel" {
  description = "Ollama :11434 e Qdrant :6333 só em localhost na API privada. Use ./tunnel-ollama.sh"
  value       = "ssh -i ~/.ssh/${var.pvkey_name} -o ProxyCommand='ssh -i ~/.ssh/${var.pbkey_name} -W %h:%p ubuntu@${module.frontend.public_ip}' -N -L 11434:127.0.0.1:11434 -L 6333:127.0.0.1:6333 ubuntu@${module.api_instance.private_ip}"
}
