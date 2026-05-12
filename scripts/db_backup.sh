#!/bin/bash
set -euo pipefail
DB_PATH="/var/scansift_saas/scansift_saas.db"
BACKUP_DIR="/var/scansift_saas/backups"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="${BACKUP_DIR}/scansift_${TIMESTAMP}.db"
mkdir -p "$BACKUP_DIR"
sqlite3 "$DB_PATH" ".backup ${BACKUP_FILE}"
if sqlite3 "$BACKUP_FILE" "PRAGMA integrity_check;" | grep -q "ok"; then
    echo "[$(date)] Backup OK: ${BACKUP_FILE} ($(du -sh "$BACKUP_FILE" | cut -f1))"
else
    echo "[$(date)] CORRUPT backup — deleting"; rm -f "$BACKUP_FILE"; exit 1
fi
find "$BACKUP_DIR" -name "scansift_*.db" -mtime +30 -delete
