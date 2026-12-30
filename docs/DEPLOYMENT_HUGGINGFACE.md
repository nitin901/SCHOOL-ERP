# Deploy on Hugging Face Spaces (Docker) + Neon.tech

1. **Create Neon.tech PostgreSQL**:
   - Sign up at https://neon.tech, create a project, and copy the `DATABASE_URL` (`postgresql://...?sslmode=require`).
2. **Create Hugging Face Space**:
   - Go to https://huggingface.co/spaces → **Create new Space**.
   - **Space SDK**: **Docker** (Blank).
   - **Hardware**: **CPU basic · 2 vCPU · 16 GB RAM (Free)**.
3. **Add Space Variables & Secrets** (Space **Settings → Variables and secrets**):
   - **Secrets**:
     - `SECRET_KEY` = `<50-char-random-secret>`
     - `DATABASE_URL` = `<your-neon-postgresql-url>`
   - **Variables**:
     - `DJANGO_SETTINGS_MODULE` = `config.settings.prod`
     - `DEBUG` = `False`
     - `PORT` = `7860`
     - `ALLOWED_HOSTS` = `.hf.space,localhost,127.0.0.1`
     - `CSRF_TRUSTED_ORIGINS` = `https://*.hf.space`
     - `SEED_DEMO_DATA` = `True` *(auto-seeds demo users & school data on first boot)*
4. **Push `school_erp` files to the Space Git repo**:
   ```bash
   git clone https://huggingface.co/spaces/<YOUR_USERNAME>/<YOUR_SPACE_NAME>
   # Copy contents of school_erp/ into the cloned folder (excluding .env and db.sqlite3)
   git add .
   git commit -m "Deploy Aurelia School ERP"
   git push
   ```
5. Once the Space status shows **Running**, open `https://<YOUR_USERNAME>-<YOUR_SPACE_NAME>.hf.space`!
   *(Optional: After first boot, set `SEED_DEMO_DATA` to `False` in Space Variables.)*
