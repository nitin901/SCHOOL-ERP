#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="/var/backups/school_erp"
RETENTION_DAYS=30
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_FILE="${BACKUP_DIR}/school_erp_${TIMESTAMP}.sql.gz"

mkdir -p "${BACKUP_DIR}"
pg_dump -U school_erp_user -h 127.0.0.1 school_erp_db | gzip > "${BACKUP_FILE}"
chmod 600 "${BACKUP_FILE}"

# Prune backups older than retention policy
find "${BACKUP_DIR}" -type f -name "*.sql.gz" -mtime +${RETENTION_DAYS} -delete
echo "Backup completed: ${BACKUP_FILE}"
