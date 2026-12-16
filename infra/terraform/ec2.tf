# =============================================================================
# Instancia EC2 única (Ubuntu 24.04 + Docker + Caddy + Observabilidad)
# =============================================================================

locals {
  name_prefix = "${var.project_name}-${var.environment}"
}

data "aws_ami" "ubuntu_2404" {
  most_recent = true
  owners      = ["099720109477"] # Canonical oficial

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

resource "aws_key_pair" "deployer" {
  key_name   = "${local.name_prefix}-deployer-key"
  public_key = var.ssh_public_key
}

resource "aws_instance" "vps" {
  ami                         = data.aws_ami.ubuntu_2404.id
  instance_type               = var.instance_type
  key_name                    = aws_key_pair.deployer.key_name
  vpc_security_group_ids      = [aws_security_group.ec2.id]
  iam_instance_profile        = aws_iam_instance_profile.ec2.name
  associate_public_ip_address = true

  # IMDSv2 obligatorio (endurecimiento AWS: previene robo de IAM credentials vía SSRF)
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 2 # 2 permite que los contenedores Docker accedan al IAM Role de EC2
  }

  root_block_device {
    volume_type           = "gp3"
    volume_size           = var.root_volume_gb
    encrypted             = true
    delete_on_termination = true
  }

  user_data = templatefile("${path.module}/user_data.sh.tftpl", {
    github_repo = var.github_repo
  })

  tags = {
    Name = "${local.name_prefix}-vps"
  }
}

resource "aws_eip" "vps" {
  count    = var.use_elastic_ip ? 1 : 0
  instance = aws_instance.vps.id
  domain   = "vpc"

  tags = {
    Name = "${local.name_prefix}-eip"
  }
}
