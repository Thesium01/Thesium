resource "aws_instance" "db" {
  ami                    = var.ami
  instance_type          = var.db_instance_type
  key_name               = var.pvkey_name
  vpc_security_group_ids = var.security_groups
  subnet_id              = var.db_subnet_id
  iam_instance_profile   = var.iam_instance_profile != "" ? var.iam_instance_profile : null

  root_block_device {
    volume_size = 30
    volume_type = "gp3"
  }

  tags = { Name = "thesium-sqlserver" }
}
