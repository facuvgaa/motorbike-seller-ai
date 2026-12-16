variable "aws_region" {
  description = "Región AWS (usar la misma donde generaste tu API key de Bedrock Mantle)"
  type        = string
  default     = "us-east-2"
}

variable "project_name" {
  description = "Prefijo para nombrar todos los recursos AWS"
  type        = string
  default     = "motobike"
}

variable "environment" {
  description = "Entorno de despliegue (prod / staging)"
  type        = string
  default     = "prod"
}

variable "instance_type" {
  description = "Tipo de instancia EC2 x86_64 (t3.large = 2 vCPU, 8 GB RAM; compatible con imágenes amd64 de GHCR)"
  type        = string
  default     = "t3.large"
}

variable "root_volume_gb" {
  description = "Tamaño del disco SSD gp3 en GB (Docker images + Ollama + Postgres + Prometheus/Loki)"
  type        = number
  default     = 35
}

variable "ssh_public_key" {
  description = "Tu llave pública SSH (~/.ssh/id_ed25519.pub) para acceder a la EC2"
  type        = string
}

variable "allowed_ssh_cidrs" {
  description = "IPs autorizadas por SSH :22 (ej. [\"TU_IP/32\"]; sumar 0.0.0.0/0 solo si usás GitHub Actions runner público)"
  type        = list(string)
}

variable "github_repo" {
  description = "Repositorio GitHub a clonar en /opt/motobike"
  type        = string
  default     = "facuvgaa/motorbike-seller-ai"
}

variable "use_elastic_ip" {
  description = "Asignar IP pública fija (recomendado para que los dominios nip.io/DNS no cambien al reiniciar EC2)"
  type        = bool
  default     = true
}

variable "budget_limit_usd" {
  description = "Presupuesto mensual máximo en USD para alerta de AWS Budgets"
  type        = number
  default     = 20
}

variable "alert_email" {
  description = "Email para recibir alertas de presupuesto AWS Budgets (80% y 100%)"
  type        = string
}
