variable "vpc_cidr_block" {
  type = string
}

variable "public_subnet_cidr" {
  type = list(string)
}

variable "private_subnet_cidr" {
  type = string
}

variable "private_subnet_cidr_db" {
  type = string
}

variable "aws_region" {
  type = string
}
