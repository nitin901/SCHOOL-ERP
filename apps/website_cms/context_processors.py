from django.core.cache import cache
from .models import SchoolSiteSettings


def school_site_context(request):
    """Provide cached SchoolSiteSettings to all templates."""
    settings_obj = cache.get("school_site_settings")
    if settings_obj is None:
        try:
            settings_obj = SchoolSiteSettings.get_solo()
            cache.set("school_site_settings", settings_obj, 300)
        except Exception:
            settings_obj = None
    return {"site_settings": settings_obj}
