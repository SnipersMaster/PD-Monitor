from rest_framework.permissions import BasePermission


def role_permission(*roles):
    class HasRole(BasePermission):
        def has_permission(self, request, view):
            return request.user.is_authenticated and request.user.role in roles

    return HasRole


IsPatient = role_permission("patient")
IsDoctor = role_permission("doctor")
IsPatientOrCaregiver = role_permission("patient", "caregiver")
