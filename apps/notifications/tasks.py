from django.conf import settings
from django.core.mail import send_mail
from config.celery import app as celery_app


@celery_app.task
def send_async_email_notification(subject: str, message: str, recipients: list[str]):
    """Send school email notifications asynchronously via Celery."""
    if not recipients:
        return 0
    return send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=recipients,
        fail_silently=True,
    )
