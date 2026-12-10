variable "ami" {
  type = string
}

variable "db_instance_type" {
  type = string
}

variable "pvkey_name" {
  type = string
}

variable "security_groups" {
  type = list(string)
}

variable "db_subnet_id" {
  type = string
}

variable "iam_instance_profile" {
  type    = string
  default = ""
}
