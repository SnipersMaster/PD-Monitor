from django.urls import path, re_path

from . import views

urlpatterns = [
    path("health", views.HealthView.as_view()),
    path("register", views.RegisterView.as_view()),
    path("login", views.LoginView.as_view()),
    path("logout", views.LogoutView.as_view()),
    path("me", views.MeView.as_view()),
    path("me/code", views.NewCodeView.as_view()),
    path("me/access-log", views.AccessLogView.as_view()),
    path("links", views.LinksView.as_view()),
    re_path(r"^links/(?P<pk>[0-9]+)/(?P<decision>allow|decline|stop)$", views.LinkDecisionView.as_view()),
    path("records", views.RecordsView.as_view()),
    path("records/<uuid:pk>", views.RecordView.as_view()),
    path("records/<uuid:pk>/photo", views.PhotoView.as_view()),
    path("records/<uuid:pk>/review", views.ReviewView.as_view()),
    path("records/<uuid:pk>/question", views.QuestionView.as_view()),
    path("records/<uuid:pk>/answer", views.AnswerView.as_view()),
    path("records/<uuid:pk>/ease", views.EaseView.as_view()),
    path("patients", views.PatientsView.as_view()),
    path("patients/<int:pk>/trends", views.TrendsView.as_view()),
    path("results", views.ResultsView.as_view()),
]
