# Free Deployment Guide: Koyeb + Neon.tech PostgreSQL

## Step 1: Create Free PostgreSQL on Neon.tech
1. Sign up at https://neon.tech (free forever tier, no card needed).
2. Create a new project (e.g. `school-erp`).
3. Copy the **Connection String** (looks like):
   `postgresql://neondb_owner:PASSWORD@ep-xxxx.us-east-2.aws.neon.tech/neondb?sslmode=require`

## Step 2: Push `school_erp` to GitHub
Push the `school_erp` folder to a GitHub repository (public or private).
*(Make sure `.env` and `db.sqlite3` are NOT pushed — `.gitignore` already excludes them.)*

## Step 3: Deploy on Koyeb.com
1. Sign up at https://app.koyeb.com and click **Create Service → Web Service**.
2. Select **GitHub** and choose your repository.
3. Under **Builder**, select **Dockerfile** (Koyeb auto-detects `/Dockerfile`).
4. Choose the **Free** instance type.
5. Under **Environment Variables**, add:
   - `DJANGO_SETTINGS_MODULE` = `config.settings.prod`
   - `DEBUG` = `False`
   - `SECRET_KEY` = `<paste-a-random-50-char-secret>`
   - `DATABASE_URL` = `<your-neon-postgresql-connection-string>`
   - `ALLOWED_HOSTS` = `.koyeb.app,localhost,127.0.0.1`
   - `CSRF_TRUSTED_ORIGINS` = `https://*.koyeb.app`
   - `RAZORPAY_KEY_ID` = `rzp_test_demo_key` (or your Razorpay test/live key)
   - `RAZORPAY_KEY_SECRET` = `rzp_test_demo_secret`
   - `RAZORPAY_WEBHOOK_SECRET` = `rzp_test_webhook_secret`
6. Click **Deploy**. Koyeb will build the Docker image, run `migrate` automatically via `deploy/scripts/koyeb_start.sh`, and give you a live HTTPS URL like `https://school-erp-xxxx.koyeb.app`.

## Step 4: Seed Demo Data (One-Time)
In Koyeb Dashboard → your service → **Console** tab, run:
```bash
python manage.py seed_school_erp --settings=config.settings.prod
```
Now log in at `/accounts/login/` with `superadmin@aureliaacademy.edu` / `SchoolERP@2026!` (and change the password in production).
