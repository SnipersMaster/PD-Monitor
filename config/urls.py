from django.conf import settings
from django.urls import include, path
from django.views.generic import TemplateView
from drf_spectacular.views import SpectacularAPIView

from accounts import web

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
    path("", web.home, name="home"),
    path("sign-in", web.sign_in, name="sign-in"),
    path("sign-out", web.sign_out, name="sign-out"),
    path("register", web.register, name="register"),
    path("verify", web.verify, name="verify"),
    path("forgot", web.forgot, name="forgot"),
    path("reset", web.reset, name="reset"),
    path("account", web.account, name="account"),
    path("account/two-step", web.mfa, name="mfa"),
    path("language/", include("django.conf.urls.i18n")),
    path("doctor/", include("dashboard.urls")),
    path("console/", include("console.urls")),
]

if settings.TEST_PAGE:
    urlpatterns.append(path("try", TemplateView.as_view(
        template_name="web/try.html", extra_context={"urgent": settings.URGENT_CONTACT}), name="try"))
