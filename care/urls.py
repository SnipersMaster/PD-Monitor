from django.urls import path

from . import views as v

urlpatterns = [
    path("me/patient", v.MyPatientView.as_view()),
    path("patients", v.PatientsView.as_view()),
    path("patients/<int:pk>", v.PatientView.as_view()),
    path("invitations", v.InvitationsView.as_view()),
    path("invitations/use", v.UseInvitationView.as_view()),
    path("invitations/<int:pk>", v.InvitationView.as_view()),
    path("relationships", v.RelationshipsView.as_view()),
    path("relationships/<int:pk>", v.RelationshipView.as_view()),
    path("relationships/<int:pk>/approve", v.DecisionView.as_view(approve=True), name="approve"),
    path("relationships/<int:pk>/decline", v.DecisionView.as_view(approve=False), name="decline"),
]
