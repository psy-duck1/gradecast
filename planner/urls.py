from django.conf import settings
from django.http import FileResponse, JsonResponse
from django.urls import path
from django.views.decorators.http import require_GET

from .providers import ProviderError
from .trips import plan


@require_GET
def trip(request):
    try:
        return JsonResponse(plan(request.GET))
    except (ValueError, KeyError, OverflowError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except ProviderError as exc:
        return JsonResponse({"error": str(exc)}, status=503)


def index(request):
    return FileResponse(
        (settings.BASE_DIR / "dist/index.html").open("rb"), content_type="text/html"
    )


urlpatterns = [
    path("", index),
    path("api/trip", trip),
    path("health", lambda _: JsonResponse({"status": "ok"})),
]
