import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

try:
    from celery import Celery

    app = Celery("school_erp")
    app.config_from_object("django.conf:settings", namespace="CELERY")
    app.autodiscover_tasks()
except ImportError:
    # Allows local development/testing when Celery is not installed in the active environment.
    class _NoOpCeleryApp:
        def task(self, *args, **kwargs):
            def decorator(func):
                func.delay = lambda *a, **kw: func(*a, **kw)
                return func
            return decorator

    app = _NoOpCeleryApp()
