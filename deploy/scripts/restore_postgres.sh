#!/usr/bin/env bash
set -euo pipefail

if [ $# -lt 1 ]; then
    echo "Usage: $0 /path/to/school_erp_backup.sql.gz"
    exit 1
fi

gunzip -c "$1" | psql -U school_erp_user -h 127.0.0.1 school_erp_db
echo "Restore completed from $1"
