output "private_ip" {
  value = aws_instance.api.private_ip
}

output "instance_id" {
  value = aws_instance.api.id
}
