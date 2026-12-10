variable "security_groups" {
  type = list(string)
}

variable "subnets" {
  type = list(string)
}

variable "vpc_id" {
  type = string
}

variable "frontend_instance_id" {
  type = string
}

variable "environment" {
  type    = string
  default = "thesium"
}
