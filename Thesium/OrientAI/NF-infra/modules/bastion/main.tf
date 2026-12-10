resource "aws_instance" "frontend" {
  ami                         = var.ami
  instance_type               = var.bastion_instance_type
  associate_public_ip_address = true
  key_name                    = var.pbkey_name
  vpc_security_group_ids      = var.security_groups
  subnet_id                   = var.public_subnet_id
  iam_instance_profile        = var.iam_instance_profile != "" ? var.iam_instance_profile : null

  root_block_device {
    volume_size = 16
    volume_type = "gp3"
  }

  tags = { Name = "thesium-frontend" }
}

resource "aws_eip" "frontend" {
  instance = aws_instance.frontend.id
  domain   = "vpc"
  tags     = { Name = "thesium-frontend-eip" }
}
