#!/usr/bin/env bash
# Backup diario cifrado de las 3 bases PostgreSQL hacia AWS S3 (usa IAM Role de EC2, sin keys fijas).
# Cron recomendado en EC2:
#   0 3 * * * /opt/motobike/infra/scripts/backup-postgres.sh >> /var/log/motobike-backup.log 2>&1

set -euo pipefail

ENV_FILE="${ENV_FILE:-/opt/motobike/.env.prod}"
if [[ -f "$ENV_FILE" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "$ENV_FILE"
  set +a
fi

: "${BACKUP_S3_BUCKET:?BACKUP_S3_BUCKET requerido en .env.prod}"
AWS_REGION="${AWS_REGION:-us-east-2}"
DATE_STAMP="$(date -u +%Y-%m-%d_%H%M%SZ)"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

backup_db() {
  local container="$1"
  local user="$2"
  local db="$3"
  local out="${TMP_DIR}/${db}_${DATE_STAMP}.sql.gz"

  echo "[$(date -u +%FT%TZ)] Dumping ${db} desde ${container}..."
  docker exec "$container" pg_dump -U "$user" "$db" | gzip -9 > "$out"

  aws s3 cp "$out" "s3://${BACKUP_S3_BUCKET}/postgres-backups/${db}/${db}_${DATE_STAMP}.sql.gz" \
    --region "$AWS_REGION" \
    --sse AES256
}

backup_db "motobike_database" "${MAIN_DB_USER:-moto-admin}" "${MAIN_DB_NAME:-motobike_db}"
backup_db "motobike_clients_auth_db" "${CLIENTS_AUTH_DB_USER:-clients_auth_admin}" "${CLIENTS_AUTH_DB_NAME:-clients_auth_db}"
backup_db "motobike_closers_auth_db" "${CLOSERS_AUTH_DB_USER:-closers_auth_admin}" "${CLOSERS_AUTH_DB_NAME:-closers_auth_db}"

echo "[$(date -u +%FT%TZ)] Backup completo subido a s3://${BACKUP_S3_BUCKET}/postgres-backups/"
