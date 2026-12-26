from django.urls import path

from . import views as v

urlpatterns = [
    path("fields", v.FieldsView.as_view()),
    path("submissions", v.SubmissionsView.as_view()),
    path("submissions/<uuid:pk>", v.SubmissionView.as_view()),
    path("submissions/<uuid:pk>/photos", v.PhotosView.as_view()),
    path("submissions/<uuid:pk>/read", v.ReadView.as_view()),
    path("submissions/<uuid:pk>/values", v.ValuesView.as_view()),
    path("submissions/<uuid:pk>/confirm", v.ConfirmView.as_view()),
    path("submissions/<uuid:pk>/answer", v.AnswerView.as_view()),
    path("submissions/<uuid:pk>/review", v.ReviewView.as_view()),
    path("submissions/<uuid:pk>/question", v.QuestionView.as_view()),
    path("photos/<uuid:pk>", v.PhotoFileView.as_view()),
    path("patients/<int:pk>/notes", v.NotesView.as_view()),
    path("patients/<int:pk>/plans", v.PlansView.as_view()),
    path("notes/<int:pk>", v.NoteView.as_view()),
]
