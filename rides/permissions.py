from rest_framework.permissions import BasePermission

from .models import User


class IsAdminRole(BasePermission):
    """
    Grants access only to authenticated users with role=admin.
    """

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and isinstance(user, User)
            and user.role == User.Roles.ADMIN
        )
