resource "aws_instance" "gitlab_testing" {

  ami                    = var.ami_id

  instance_type          = var.instance_type

  subnet_id              = "subnet-05219001f6b8ea949"

  key_name               = "prod-oa-key"

  associate_public_ip_address = false

  vpc_security_group_ids = [

    "sg-0753b64df243decd2",
    "sg-052cdf5591145e617",
    "sg-0020d3bea3ff34e0e",
    "sg-0b6f115ab293bc607",
    "sg-031608748da7555c4",
    "sg-024def1bff8e5b17d"
  ]

  root_block_device {

    volume_size = var.root_volume_size

    volume_type = "gp3"

    encrypted   = true
  }

  tags = {

    Name = var.instance_name
  }
}

resource "aws_route53_record" "gitlab_dns" {

  zone_id = "Z02712551COLKADHLF5P0"

  name    = "newgitlab.oneassist.in"

  type    = "A"

  ttl     = 300

  allow_overwrite = true

  records = [
    aws_instance.gitlab_testing.private_ip
  ]
}