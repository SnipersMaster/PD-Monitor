from django.urls import path

from . import views as v

app_name = "console"
urlpatterns = [
    path("", v.overview, name="overview"),
    path("doctors", v.doctors, name="doctors"),
    path("doctors/<int:pk>", v.doctor, name="doctor"),
    path("documents/<int:pk>", v.document, name="document"),
    path("accounts", v.account_list, name="accounts"),
    path("accounts/<int:pk>", v.account, name="account"),
    path("audit", v.audit, name="audit"),
    path("events", v.events, name="events"),
    path("reading", v.reading, name="reading"),
    path("reading/<int:pk>", v.profile, name="profile"),
    path("settings", v.settings_page, name="settings"),
    path("settings/fields/<int:pk>", v.field, name="field"),
    path("settings/retention/<int:pk>", v.retention, name="retention"),
]
