FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev curl && \
    rm -rf /var/lib/apt/lists/*

COPY requirements/prod.txt /app/requirements/prod.txt
COPY requirements/base.txt /app/requirements/base.txt
RUN pip install --no-cache-dir -r requirements/prod.txt

COPY . /app

RUN mkdir -p /app/media /app/staticfiles && \
    chmod -R 777 /app/media /app/staticfiles && \
    chmod +x /app/deploy/scripts/koyeb_start.sh && \
    python manage.py collectstatic --noinput --settings=config.settings.prod || true

EXPOSE 8000
CMD ["/app/deploy/scripts/koyeb_start.sh"]
