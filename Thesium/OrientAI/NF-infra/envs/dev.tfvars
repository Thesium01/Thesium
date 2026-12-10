# Nomes das chaves SSH (~/.ssh e AWS key pairs)
pvkey_name = "pvkey-ges"
pbkey_name = "pbkey-ges"

# Ubuntu 22.04 LTS (us-east-1) — ajuste se a AMI expirar
ami = "ami-04b4f1a9cf54c11d0"

bastion_instance_type = "t3.small"
# t3.medium (4 GB) aguenta modelos 1B–1.5B + a API. Para qwen2.5:3b / llama3.2:3b suba para t3.large.
private_instance_type = "t3.medium"
db_instance_type      = "t3.medium"
api_volume_size       = 40

environment = "thesium"
aws_region  = "us-east-1"

# AWS Academy: LabInstanceProfile. Fora do Academy, use "" em um override.
iam_instance_profile = "LabInstanceProfile"

vpc_cidr_block         = "10.0.0.0/21"
public_subnet_cidr     = ["10.0.1.0/24", "10.0.2.0/24"]
private_subnet_cidr    = "10.0.3.0/24"
private_subnet_cidr_db = "10.0.5.0/24"
