resource "aws_instance" "api" {
  ami                    = var.ami
  instance_type          = var.private_instance_type
  key_name               = var.pvkey_name
  vpc_security_group_ids = var.security_groups
  subnet_id              = var.private_subnet_id
  iam_instance_profile   = var.iam_instance_profile != "" ? var.iam_instance_profile : null

  root_block_device {
    volume_size = var.volume_size
    volume_type = "gp3"
  }

  tags = { Name = "thesium-api" }
}
