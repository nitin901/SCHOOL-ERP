#!/usr/bin/env bash
set -euo pipefail

curl -fsS http://127.0.0.1:8000/health/ | grep -q '"status": "ok"'
systemctl is-active --quiet cloudflared
echo "Health check passed: Django + Cloudflared active."
