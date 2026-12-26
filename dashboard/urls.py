from django.urls import path

from . import views as v

app_name = "doctor"
urlpatterns = [
    path("", v.patients, name="patients"),
    path("ask", v.ask_access, name="ask"),
    path("access/<int:pk>/leave", v.leave, name="leave"),
    path("patients/<int:pk>", v.patient, name="patient"),
    path("patients/<int:pk>/trends", v.trends, name="patient-trends"),
    path("patients/<int:pk>/export", v.export, name="export"),
    path("trends", v.trends, name="trends"),
    path("review", v.review_list, name="review"),
    path("submissions/<uuid:pk>", v.submission, name="submission"),
    path("photos/<uuid:pk>", v.photo, name="photo"),
    path("notes/<int:pk>", v.amend_note, name="note"),
    path("verification", v.verification, name="verification"),
    path("messages", v.notifications, name="notifications"),
]
