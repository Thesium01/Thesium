variable "ami" {
  type = string
}

variable "private_instance_type" {
  type = string
}

variable "pvkey_name" {
  type = string
}

variable "security_groups" {
  type = list(string)
}

variable "private_subnet_id" {
  type = string
}

variable "iam_instance_profile" {
  type    = string
  default = ""
}

variable "volume_size" {
  description = "Tamanho do root EBS da API (GB). Precisa de folga para os modelos Ollama."
  type        = number
  default     = 40
}
