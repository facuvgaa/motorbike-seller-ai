locals {
  public_ip = var.use_elastic_ip ? aws_eip.vps[0].public_ip : aws_instance.vps.public_ip
  nip_ip    = replace(local.public_ip, ".", "-")
}

output "ec2_public_ip" {
  description = "IP pública de la EC2 (usar como secret VPS_HOST en GitHub Actions)"
  value       = local.public_ip
}

output "ssh_command" {
  description = "Comando directo para entrar por SSH a la instancia"
  value       = "ssh ubuntu@${local.public_ip}"
}

output "nip_io_domains" {
  description = "Dominios HTTPS gratis listos para pegar en /opt/motobike/.env.prod"
  value = {
    CLIENT_DOMAIN = "app.${local.nip_ip}.nip.io"
    CLOSER_DOMAIN = "closer.${local.nip_ip}.nip.io"
    OPS_DOMAIN    = "ops.${local.nip_ip}.nip.io"
  }
}

output "s3_vision_bucket" {
  description = "Pegar como S3_BUCKET en /opt/motobike/.env.prod"
  value       = aws_s3_bucket.vision_docs.bucket
}

output "s3_backups_bucket" {
  description = "Pegar como BACKUP_S3_BUCKET en /opt/motobike/.env.prod"
  value       = aws_s3_bucket.backups.bucket
}
