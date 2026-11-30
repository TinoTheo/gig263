from django.conf import settings


def site(request):
    """Expose the brand name to every template as {{ SITE_NAME }}."""
    return {"SITE_NAME": settings.SITE_NAME}
