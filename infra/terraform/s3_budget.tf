# =============================================================================
# Buckets S3 privados (recibos Vision + backups Postgres) + Alerta AWS Budget
# =============================================================================

resource "random_id" "bucket_suffix" {
  byte_length = 4
}

# --- Bucket #1: Documentos de clientes (PDFs/fotos de recibos para Vision + HITL) ---
resource "aws_s3_bucket" "vision_docs" {
  bucket        = "${local.name_prefix}-vision-docs-${random_id.bucket_suffix.hex}"
  force_destroy = var.environment != "prod"
}

resource "aws_s3_bucket_public_access_block" "vision_docs" {
  bucket                  = aws_s3_bucket.vision_docs.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "vision_docs" {
  bucket = aws_s3_bucket.vision_docs.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "vision_docs" {
  bucket = aws_s3_bucket.vision_docs.id
  rule {
    id     = "expire-old-receipts-90d"
    status = "Enabled"
    filter {}
    expiration {
      days = 90
    }
  }
}

# --- Bucket #2: Backups diarios cifrados de las 3 bases PostgreSQL ---
resource "aws_s3_bucket" "backups" {
  bucket        = "${local.name_prefix}-pg-backups-${random_id.bucket_suffix.hex}"
  force_destroy = var.environment != "prod"
}

resource "aws_s3_bucket_public_access_block" "backups" {
  bucket                  = aws_s3_bucket.backups.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "backups" {
  bucket = aws_s3_bucket.backups.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "backups" {
  bucket = aws_s3_bucket.backups.id
  rule {
    id     = "expire-old-dumps-30d"
    status = "Enabled"
    filter {}
    expiration {
      days = 30
    }
  }
}

# --- AWS Budgets: red de seguridad para tu billetera (avisa al 80% y 100%) ---
resource "aws_budgets_budget" "monthly_guard" {
  name         = "${local.name_prefix}-monthly-budget"
  budget_type  = "COST"
  limit_amount = tostring(var.budget_limit_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.alert_email]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = [var.alert_email]
  }
}
