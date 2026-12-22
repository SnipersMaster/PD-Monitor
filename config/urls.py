from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView

from . import health

api = [
    path("", include("accounts.urls")),
    path("", include("care.urls")),
    path("", include("records.urls")),
    path("", include("reports.urls")),
    path("", include("notifications.urls")),
    path("schema", SpectacularAPIView.as_view(authentication_classes=[], permission_classes=[])),
]

urlpatterns = [
    path("api/v1/", include(api)),
    path("internal/", include("reading.urls")),  # for the photo-reading worker only
    path("health/live", health.live),
    path("health/ready", health.ready),
    path("metrics", health.metrics),
]
