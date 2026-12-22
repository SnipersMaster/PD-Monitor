from django.urls import path

from . import views as v

urlpatterns = [
    path("notifications", v.NotificationsView.as_view()),
    path("notifications/read", v.ReadView.as_view()),
    path("me/push", v.DeviceView.as_view()),
]
