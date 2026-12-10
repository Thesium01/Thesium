variable "pvkey_name" {
  description = "Key pair da API e do SQL Server (subnet privada)"
  type        = string
}

variable "pbkey_name" {
  description = "Key pair da instância pública (frontend / bastion)"
  type        = string
}

variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "environment" {
  type    = string
  default = "thesium"
}

variable "vpc_cidr_block" {
  description = "CIDR da VPC"
  type        = string
}

variable "public_subnet_cidr" {
  description = "CIDRs das subnets públicas (2 AZs — exigência do ALB)"
  type        = list(string)
}

variable "private_subnet_cidr" {
  description = "CIDR da subnet privada da API"
  type        = string
}

variable "private_subnet_cidr_db" {
  description = "CIDR da subnet privada do SQL Server"
  type        = string
}

variable "ami" {
  description = "AMI Ubuntu"
  type        = string
}

variable "bastion_instance_type" {
  type = string
}

variable "private_instance_type" {
  type = string
}

variable "api_volume_size" {
  description = "Disco gp3 da API privada (Ollama guarda os GGUF aqui). 40 GB cabe 1–3 modelos pequenos."
  type        = number
  default     = 40
}

variable "db_instance_type" {
  type = string
}

variable "iam_instance_profile" {
  description = "Perfil IAM (ex.: LabInstanceProfile no AWS Academy). Vazio desativa."
  type        = string
  default     = "LabInstanceProfile"
}
