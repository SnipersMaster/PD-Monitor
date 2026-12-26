from django.urls import path

from . import views as v

urlpatterns = [
    path("patients/<int:pk>/trends", v.TrendsView.as_view()),
    path("patients/<int:pk>/export", v.ExportView.as_view()),
]
