variable "ami" {
  type = string
}

variable "bastion_instance_type" {
  type = string
}

variable "pbkey_name" {
  type = string
}

variable "security_groups" {
  type = list(string)
}

variable "public_subnet_id" {
  type = string
}

variable "iam_instance_profile" {
  type    = string
  default = ""
}
