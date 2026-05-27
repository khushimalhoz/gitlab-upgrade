output "instance_id" {

  value = aws_instance.gitlab_testing.id
}

output "instance_private_ip" {

  value = aws_instance.gitlab_testing.private_ip
}