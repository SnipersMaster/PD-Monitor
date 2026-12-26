from django.urls import path

from . import views as v

urlpatterns = [
    path("account/register", v.RegisterView.as_view()),
    path("account/resend-code", v.ResendCodeView.as_view()),
    path("account/verify", v.VerifyView.as_view()),
    path("account/sign-in", v.SignInView.as_view()),
    path("account/refresh", v.RefreshView.as_view()),
    path("account/request-reset", v.RequestResetView.as_view()),
    path("account/reset", v.ResetView.as_view()),
    path("account/sign-out", v.SignOutView.as_view()),
    path("me", v.MeView.as_view()),
    path("me/sessions", v.SessionsView.as_view()),
    path("me/sessions/<int:pk>", v.SessionView.as_view()),
    path("me/password", v.ChangePasswordView.as_view()),
    path("me/contact", v.ChangeContactView.as_view()),
    path("me/contact/confirm", v.ConfirmContactView.as_view()),
    path("me/mfa", v.MfaView.as_view()),
    path("me/mfa/confirm", v.ConfirmMfaView.as_view()),
    path("me/close", v.CloseAccountView.as_view()),
    path("me/doctor", v.DoctorProfileView.as_view()),
    path("me/doctor/documents", v.DoctorDocumentsView.as_view()),
]
