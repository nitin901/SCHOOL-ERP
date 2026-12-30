# Cloudflare & Production Deployment Guide

## Architecture
`Internet -> Cloudflare DNS / CDN / WAF / SSL -> Cloudflare Tunnel (cloudflared) -> Nginx -> Gunicorn -> Django -> PostgreSQL + Redis + Celery`

> **Note:** Cloudflare Pages hosts static/edge assets only and does not run conventional stateful Django + PostgreSQL applications. Django runs on an Ubuntu LTS VPS/VM or Docker host, exposed securely via **Cloudflare Tunnel** with **zero inbound ports open** on the origin firewall.

## Development Quick Tunnel
For temporary local previews:
```bash
cloudflared tunnel --url http://127.0.0.1:8000
```
*Warning: Quick Tunnels (`*.trycloudflare.com`) are temporary and unsuitable for production uptime.*

## Production Named Tunnel Setup
1. Authenticate: `cloudflared tunnel login`
2. Create named tunnel: `cloudflared tunnel create school-erp`
3. Map DNS: `cloudflared tunnel route dns school-erp erp.yourschool.edu`
4. Configure `/etc/cloudflared/config.yml` using `deploy/cloudflare/cloudflared-config.yml`
5. Enable systemd services:
   - `sudo systemctl enable --now gunicorn cloudflared`
6. Enable Cloudflare Access Zero-Trust policy on `/django-admin/*` and `/erp/cms/*` for staff emails.
7. Enable Cloudflare R2 in `.env` (`USE_R2_STORAGE=True`) for scalable media storage.
8. Configure Cloudflare Cache Rules:
   - **Cache**: `/static/*`
   - **Bypass Cache**: `/erp/*`, `/accounts/*`, `/api/*`, `/django-admin/*`
