from django.urls import path

from . import views as v

urlpatterns = [
    path("reading/<uuid:pk>/start", v.StartView.as_view()),
    path("reading/<uuid:pk>/photo", v.JobPhotoView.as_view()),
    path("reading/<uuid:pk>/result", v.ResultView.as_view()),
    path("reading/<uuid:pk>/failure", v.FailureView.as_view()),
]
